"""Gömme (embedding). HashEmbedder: yerel, bağımlılıksız, karakter-3'lü özetleme; EK/YAZIM farklarına dayanıklı bulanık eşleşme sağlar
ama GERÇEK anlamsal (eşanlamlı) arama DEĞİLDİR. Gerçek anlamsal için OpenAIEmbedder (anahtar gerekir) veya pgvector."""
import hashlib, json, math, os, re, urllib.request
class HashEmbedder:
    name = "hash-trigram"; dim = 512
    def embed(self, text):
        t = " " + re.sub(r"\s+", " ", text.lower()) + " "; v = [0.0] * self.dim
        for i in range(len(t) - 2):
            h = int(hashlib.md5(t[i:i + 3].encode()).hexdigest()[:8], 16); v[h % self.dim] += 1.0 if (h >> 20) & 1 else -1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0; return [x / n for x in v]
class OpenAIEmbedder:
    name = "openai"; dim = 1536
    def __init__(self, model="text-embedding-3-small"):
        self.key = os.environ.get("OPENAI_API_KEY"); self.model = model
        if not self.key: raise RuntimeError("OPENAI_API_KEY yok")
    def embed(self, text):
        req = urllib.request.Request(os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1") + "/embeddings",
              json.dumps({"model": self.model, "input": text[:8000]}).encode(), {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)["data"][0]["embedding"]
def cosine(a, b):
    if len(a) != len(b): return 0.0
    return sum(x * y for x, y in zip(a, b))
