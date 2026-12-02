# -*- coding: utf-8 -*-
"""KAGGLE GPU'DA çalışır (telefonda değil). agent/selftrain.py bunu kernel olarak push eder.

Girdi : /kaggle/input/<dataset>/sft.jsonl   (tools.distill export_sft çıktısı)
        /kaggle/input/<dataset>/train_lora.py (repodaki aynı eğitim scripti)
Çıktı : /kaggle/working/los.gguf  + DONE.json   (kernel output olarak indirilir)

DENENMEDİ: gerçek Kaggle GPU'sunda henüz koşulmadı. TRL/PEFT/llama.cpp sürümleri hızlı değişir;
hata olursa selftrain log'una kernel çıktısı düşer, sorun neredeyse her zaman buradaki pip/convert adımıdır.
"""
import glob
import json
import os
import subprocess
import sys
import time

BASE = os.environ.get("LOS_BASE_MODEL", "Qwen/Qwen2.5-1.5B-Instruct")
OUT = os.environ.get("LOS_OUT", "/kaggle/working")
INPUT = os.environ.get("LOS_INPUT", "/kaggle/input")          # Actions smoke testi bunları değiştirir
TRAIN_ARGS = os.environ.get("LOS_TRAIN_ARGS", "")             # örn. "--epochs 1 --batch 1 --min-rows 1"
LLAMA_DIR = os.environ.get("LOS_LLAMA_DIR", "/tmp/llama.cpp")
# selftrain-smoke'ta uçtan uca doğrulanan llama.cpp commit'i (varsayılan dal kayınca dönüşüm sessizce bozulmasın).
# Güncellemek için: smoke'u yeni commit ile koştur, yeşilse burayı değiştir.
LLAMA_REF = os.environ.get("LOS_LLAMA_REF", "e8906e6b0c0af70a974b8d398117180aa22e0fa7")


def sh(cmd, check=True):
    print("+", cmd, flush=True)
    r = subprocess.run(cmd, shell=True)
    if check and r.returncode != 0:
        raise SystemExit(f"komut basarisiz ({r.returncode}): {cmd}")
    return r.returncode


def find(name):
    hits = glob.glob(f"{INPUT}/**/{name}", recursive=True)
    if not hits:
        raise SystemExit(f"girdi yok: {name}")
    return hits[0]


def main():
    t0 = time.time()
    data, trainer = find("sft.jsonl"), find("train_lora.py")
    # Sürümler Actions smoke testinde (selftrain-smoke) uçtan uca doğrulanan setle sabit; torch Kaggle'ınki kalır.
    # transformers BİLEREK sabitlenmedi: trl/peft'in izin verdiği aralıktan pip seçer (llama.cpp gereksinimleri
    # sonradan onu düşürebilir; bu yüzden aşağıdaki tokenizer yeniden kaydı şart).
    sh("pip install -q trl==1.18.2 peft==0.22.0 datasets==5.2.0 accelerate==1.16.0 gguf==0.19.0 sentencepiece==0.2.3")
    sh("pip freeze | grep -iE '^(transformers|trl|peft|torch)=='", check=False)
    sh(f"python {trainer} --data {data} --out {OUT}/m --base {BASE} {TRAIN_ARGS}")
    if not os.path.isdir(LLAMA_DIR):
        sh(f"git init -q {LLAMA_DIR} && cd {LLAMA_DIR} && git remote add origin https://github.com/ggml-org/llama.cpp "
           f"&& git fetch -q --depth 1 origin {LLAMA_REF} && git checkout -q FETCH_HEAD")
    sh(f"pip install -q -r {LLAMA_DIR}/requirements/requirements-convert_hf_to_gguf.txt", check=False)
    # Sürüm kayması: eğitimdeki (yeni) transformers tokenizer_config'e extra_special_tokens'ı LİSTE yazar,
    # llama.cpp gereksinimlerinin çektiği transformers DICT bekler -> dönüşüm AttributeError ile patlar
    # (Actions smoke testinde yakalandı). Tokenizer'ı temel modelden, şimdiki sürümle yeniden kaydet.
    sh(f"python -c \"from transformers import AutoTokenizer as T; "
       f"T.from_pretrained('{BASE}').save_pretrained('{OUT}/m/merged')\"")
    f16 = f"{OUT}/los-f16.gguf"
    sh(f"python {LLAMA_DIR}/convert_hf_to_gguf.py {OUT}/m/merged --outfile {f16} --outtype f16")
    final, quant = f"{OUT}/los.gguf", "f16"
    # Q4_K_M (telefon için ~4x küçük): llama-quantize derlenebilirse; olmazsa q8_0'a düş
    if sh(f"cd {LLAMA_DIR} && cmake -B build -DGGML_CUDA=OFF -DLLAMA_CURL=OFF >/dev/null "
          "&& cmake --build build --target llama-quantize -j4 >/dev/null", check=False) == 0:
        if sh(f"{LLAMA_DIR}/build/bin/llama-quantize {f16} {final} Q4_K_M", check=False) == 0:
            quant = "Q4_K_M"
    if quant == "f16":
        if sh(f"python {LLAMA_DIR}/convert_hf_to_gguf.py {OUT}/m/merged --outfile {final} --outtype q8_0",
              check=False) == 0:
            quant = "q8_0"
        else:
            os.replace(f16, final)
    for p in (f16,):
        if os.path.exists(p):
            os.remove(p)
    sh(f"rm -rf {OUT}/m")  # çıktıda sadece gguf + DONE kalsın
    json.dump({"base": BASE, "quant": quant, "seconds": round(time.time() - t0),
               "bytes": os.path.getsize(final)}, open(f"{OUT}/DONE.json", "w"))
    print("BITTI", quant)


if __name__ == "__main__":
    sys.exit(main())
