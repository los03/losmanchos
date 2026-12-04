"""tools/sfx_render: sayfanın window.__sfx kaydını (beyin_template.html'deki SFXSPEC ile aynı tablo) wav'a çevirir.
Kullanım: python -m tools.sfx_render sfx.json out.wav [--offset ms] [--dur sn]
Yalnız standart kütüphane (wave/math). Sayfadaki Web Audio ile aynı notalar/zarf (üstel yükselme+sönüm)."""
import json
import math
import re
import struct
import sys
import wave
from pathlib import Path

SR = 44100
TEMPLATE = Path(__file__).resolve().parent / "beyin_template.html"


def load_spec(path=TEMPLATE):
    m = re.search(r"/\*SFXSPEC\*/(.*?)/\*END\*/", Path(path).read_text(encoding="utf-8"), re.S)
    if not m:
        raise ValueError("SFXSPEC şablonda yok")
    return json.loads(m.group(1))


def _wave(ty, ph):
    x = ph % 1.0
    if ty == "square":
        return 1.0 if x < 0.5 else -1.0
    if ty == "triangle":
        return 4 * abs(x - 0.5) - 1
    return math.sin(2 * math.pi * x)


def render(events, dur, offset_ms=0, spec=None):
    spec = spec or load_spec()
    pa = spec.get("pa", {})
    buf = [0.0] * int(SR * dur)
    for ev in events:
        notes = spec.get(ev.get("k"))
        if not isinstance(notes, list):
            continue
        m = 1 + pa.get(ev["k"], 0) * ev.get("a", 0)
        t0 = (ev["t"] - offset_ms) / 1000.0
        for f, d, ty, g, dl in notes:
            s0 = int((t0 + dl) * SR)
            n = int((d + 0.02) * SR)
            for i in range(n):
                j = s0 + i
                if j < 0 or j >= len(buf):
                    continue
                u = i / SR
                if u < 0.005:
                    env = 0.0001 * (g / 0.0001) ** (u / 0.005)
                elif u < d:
                    env = g * (0.0001 / g) ** ((u - 0.005) / max(1e-6, d - 0.005))
                else:
                    break
                buf[j] += _wave(ty, f * m * u) * env
    return buf


def normalize(buf, peak=0.85, max_gain=8.0):
    """Video sesi çok kısıktı (ort. -48 dB, tepe -15 dB): tepeyi ~-1.4 dBFS'e çek (kazanç <= max_gain)."""
    m = max((abs(x) for x in buf), default=0.0)
    if m <= 0:
        return buf
    g = min(max_gain, peak / m)
    return buf if g <= 1.0 else [x * g for x in buf]


def compress(buf, k=2.5, peak=0.85):
    """Yumusak sikistirma (tanh): sessiz blip/tick'ler tepeyi artirmadan ~+6 dB yukselir
    (video ses ortalamasi -39 dB idi; seyrek sesler kisik duyuluyordu). Tepe = peak."""
    import math
    m = max((abs(x) for x in buf), default=0.0)
    if m <= 0:
        return buf
    d = math.tanh(k * m)
    return [math.tanh(k * x) / d * peak for x in buf]


def write_wav(buf, path):
    buf = compress(normalize(buf))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, x)) * 32000)) for x in buf))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) < 2:
        sys.exit(__doc__)
    off = float(a[a.index("--offset") + 1]) if "--offset" in a else 0.0
    dur = float(a[a.index("--dur") + 1]) if "--dur" in a else 40.0
    ev = json.loads(Path(a[0]).read_text(encoding="utf-8"))
    write_wav(render(ev, dur, off), a[1])
    print(a[1], len(ev), "olay")
