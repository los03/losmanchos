"""DeepSeek token on-kontrolu: LLM cagrisi YAPMAZ (yalniz oturum olusturur), token harcamaz.

python -m agent.tokencheck  -> cikis 0: gecerli | 3: gecersiz/suresi dolmus | 4: belirsiz (ag vb.)
Otopilot workflow'u 3'te isi baslatmaz (gorev 'fail' olmaz, pano kirlenmez) ve issue acar.
"""
import sys


def classify(msg: str) -> str:
    m = (msg or "").upper()
    if "INVALID_TOKEN" in m or "40003" in m or "TOKEN GEÇERSİZ" in m or "TOKEN GECERSIZ" in m:
        return "invalid"
    return "other"


def check() -> tuple:
    """('ok'|'invalid'|'other', mesaj)"""
    try:
        from agent.client import DeepSeekClient
        DeepSeekClient().create_session()
    except SystemExit as e:
        return "other", f"SystemExit: {e}"
    except Exception as e:                      # DeepSeekError dahil
        return classify(str(e)), f"{type(e).__name__}: {e}"
    return "ok", ""


def main() -> int:
    st, msg = check()
    print(f"tokencheck: {st}" + (f" — {msg[:200]}" if msg else ""))
    return {"ok": 0, "invalid": 3}.get(st, 4)


if __name__ == "__main__":
    sys.exit(main())
