"""LLM soyutlaması. Anahtar yoksa FakeProvider ile sistem yine çalışır. Sır: ortam değişkeni."""
import json, os, urllib.request
class LLMError(Exception): pass
class LLMProvider:
    name = "base"
    def complete(self, system, prompt, max_tokens=500): raise NotImplementedError
class FakeProvider(LLMProvider):
    """Çevrimdışı, deterministik. Testler ve anahtarsız MVP için."""
    name = "fake"
    def __init__(self, replies=None): self.replies, self.calls = replies or {}, []
    def complete(self, system, prompt, max_tokens=500):
        self.calls.append(prompt)
        for k, v in self.replies.items():
            if k in prompt: return v
        return f"[fake] {prompt[:80]}"
class OpenAIProvider(LLMProvider):
    name = "openai"
    def __init__(self, model=None, base=None, timeout=30):
        self.key = os.environ.get("OPENAI_API_KEY")
        if not self.key: raise LLMError("OPENAI_API_KEY tanımlı değil")
        self.model = model or os.environ.get("AEGIS_MODEL", "gpt-4o-mini")
        self.base = base or os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1"); self.timeout = timeout
    def complete(self, system, prompt, max_tokens=500):
        body = json.dumps({"model": self.model, "max_tokens": max_tokens,
                           "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]}).encode()
        req = urllib.request.Request(self.base + "/chat/completions", body, {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r: return json.load(r)["choices"][0]["message"]["content"]
        except Exception as e: raise LLMError(str(e)) from e
def default_provider():
    try: return OpenAIProvider()
    except LLMError: return FakeProvider()
