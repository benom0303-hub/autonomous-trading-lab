"""
LLM Client — OpenRouter wrapper.

- LLM используется ТОЛЬКО для генерации гипотез и анализа отчётов.
- Все вычисления — в Python-коде (backtesting/metrics.py), не в LLM.
- Ответы кэшируются в logs/llm_cache.jsonl (по sha256 промпта).
- При ошибке 429/5xx — переключение на fallback-модель.
"""
import os, json, hashlib, time, urllib.request, urllib.error
from pathlib import Path
from typing import Optional

LAB_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = LAB_ROOT / ".env"
CACHE_PATH = LAB_ROOT / "logs" / "llm_cache.jsonl"


def _load_env(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


_load_env(ENV_PATH)


class LLMClient:
    def __init__(
        self,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        default_model: Optional[str] = None,
        routine_model: Optional[str] = None,
        fallback_model: Optional[str] = None,
        timeout: int = 120,
    ):
        self.api_key = api_key or os.environ.get("OPENROUTER_API_KEY")
        self.base_url = base_url or os.environ.get("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1")
        self.default_model = default_model or os.environ.get("LLM_DEFAULT_MODEL", "openrouter/free")
        self.routine_model = routine_model or os.environ.get("LLM_ROUTINE_MODEL", "openrouter/free")
        self.fallback_model = fallback_model or os.environ.get("LLM_FALLBACK_MODEL", "openrouter/free")
        self.timeout = timeout
        if not self.api_key:
            raise RuntimeError("OPENROUTER_API_KEY не задан (проверь .env)")

    def _cache_key(self, model: str, messages: list) -> str:
        h = hashlib.sha256()
        h.update(model.encode())
        h.update(json.dumps(messages, sort_keys=True, ensure_ascii=False).encode())
        return h.hexdigest()

    def _cache_get(self, key: str) -> Optional[str]:
        if not CACHE_PATH.exists():
            return None
        with CACHE_PATH.open("r", encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if rec.get("key") == key:
                    return rec.get("content")
        return None

    def _cache_put(self, key: str, model: str, content: str) -> None:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with CACHE_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"key": key, "model": model, "content": content}, ensure_ascii=False) + "\n")

    def _call(self, model: str, messages: list, temperature: float, max_tokens: int) -> str:
        payload = json.dumps({
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }).encode()
        req = urllib.request.Request(
            f"{self.base_url}/chat/completions",
            data=payload,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
                "HTTP-Referer": "https://autonomous-trading-lab.local",
                "X-Title": "Autonomous Trading Lab",
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data["choices"][0]["message"].get("content")
        return content or ""

    def chat(self, messages: list, model: Optional[str] = None, temperature: float = 0.2, max_tokens: int = 2000, use_cache: bool = True) -> str:
        model = model or self.default_model
        key = self._cache_key(model, messages)
        if use_cache:
            cached = self._cache_get(key)
            if cached:
                return cached

        errors = []
        for attempt_model in [model, self.fallback_model]:
            try:
                content = self._call(attempt_model, messages, temperature, max_tokens)
                if not content:
                    errors.append(f"{attempt_model}: empty content")
                    continue
                self._cache_put(key, attempt_model, content)
                return content
            except urllib.error.HTTPError as e:
                errors.append(f"{attempt_model}: HTTP {e.code} {e.read().decode('utf-8', 'ignore')[:200]}")
                time.sleep(2)
            except Exception as e:
                errors.append(f"{attempt_model}: {type(e).__name__}: {e}")
                time.sleep(2)
        raise RuntimeError("LLM failed on all models:\n" + "\n".join(errors))

    def ask(self, prompt: str, system: Optional[str] = None, model: Optional[str] = None, **kwargs) -> str:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.chat(messages, model=model, **kwargs)


if __name__ == "__main__":
    c = LLMClient()
    out = c.ask("Ответь одним словом: работает?", system="Ты лаконичный ассистент.")
    print("LLM OK:", out[:200])
