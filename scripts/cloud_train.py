"""Bulutta (GitHub Actions + Kaggle) eğitim: durum makinesini TEK ADIM ilerletir (tick), beklemez.

  idle      -> veri yeterli mi? evet: dataset yükle + kernel'i Kaggle'a gönder  -> training
  training  -> bitti mi? complete: GGUF'u indir, model-out/los.gguf'a koy         -> idle (+ release)
               error/zaman aşımı: hatayı kaydet, geri çekilme süresi koy         -> idle
               sürüyor: bir şey yapma (Actions dakikası yakma)
Durum agent/selftrain.py ile aynı state.json (lineage/selftrain_state.json'a persist_data.sh taşır).
Cihazdaki yerel kurulum/kapı adımı BİLEREK yok: model release'e gider, kapı değerlendirmesi sonraki iş.
"""
from __future__ import annotations

import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from agent import selftrain as S  # noqa: E402

OUT = ROOT / "model-out"


def _fail(st: dict, why: str) -> str:
    fails = st.get("fails", 0) + 1
    st.update(stage="idle", fails=fails, last_error=str(why)[:300],
              next_try=time.time() + min(6 * 3600 * 2 ** (fails - 1), 4 * 86400))
    S.save_state(st)
    S.log(f"HATA: {why}")
    return f"hata: {why}"


def tick(force: bool = False) -> str:
    st = S.load_state()
    user = S.creds()
    if not user:
        return "Kaggle kimlik yok (KAGGLE_USERNAME/KAGGLE_KEY secret'larini kontrol et)"
    try:
        stage = st.get("stage", "idle")
        if stage in ("idle", "uploaded"):
            if stage == "idle":
                ok, why = (True, "zorla") if force else S.should_train(st)
                if not ok:
                    return f"beklemede: {why}"
                S.log(f"egitim basliyor: {why}")
                st = S.step_upload(st, user)
                S.save_state(st)
            st = S.step_push(st, user)
            S.save_state(st)
            return f"kernel Kaggle'a gonderildi ({st.get('examples', '?')} ornek); sonraki tick'te yoklanir"
        if stage == "training":
            s = S.kernel_state(st["kernel"])
            if s == "complete":
                st = S.step_download(st)
                OUT.mkdir(exist_ok=True)
                shutil.copy2(st["gguf"], OUT / "los.gguf")
                st.update(stage="idle", last_train_at=time.time(), last_train_examples=st.get("examples", 0),
                          fails=0, last_error="", installed="release")
                S.save_state(st)
                return "MODEL HAZIR: model-out/los.gguf"
            if s == "error":
                return _fail(st, "Kaggle kernel hata verdi (kaggle.com'da kernel logunu incele)")
            if time.time() - st.get("pushed_at", 0) > S.TRAIN_TIMEOUT:
                return _fail(st, "egitim zaman asimi")
            return "egitim suruyor"
        st["stage"] = "idle"            # bilinmeyen/artık anlamsız aşama (ör. 'downloaded'): temiz başla
        S.save_state(st)
        return "durum sifirlandi (idle)"
    except Exception as e:                # noqa: BLE001
        return _fail(st, e)


if __name__ == "__main__":
    msg = tick(force="--force" in sys.argv)
    print(msg)
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a", encoding="utf-8") as f:
            f.write(f"model_ready={'true' if (OUT / 'los.gguf').exists() and msg.startswith('MODEL HAZIR') else 'false'}\n")
            f.write("summary=" + msg.replace("\n", " ")[:300] + "\n")
