from urllib.parse import urlparse

import httpx

from .base import SYSTEM_PROMPT, BackendAdapter, BackendError

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", "ollama"}  # "ollama" = docker compose service


class OllamaAdapter(BackendAdapter):
    name = "ollama"

    def __init__(self, url: str, model: str) -> None:
        if urlparse(url).hostname not in LOCAL_HOSTS:
            raise ValueError("Local mode only allows a local Ollama URL")
        self.url, self.model = url.rstrip("/"), model

    async def complete(self, prompt: str) -> str:
        payload = {"model": self.model, "stream": False, "messages": [
            {"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}]}
        try:
            # trust_env=False: ignore system proxy variables, so traffic stays on this machine
            async with httpx.AsyncClient(timeout=300, trust_env=False) as client:
                response = await client.post(f"{self.url}/api/chat", json=payload)
                response.raise_for_status()
                return response.json()["message"]["content"]
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise BackendError(f"Could not get a reply from Ollama. Is it running and is '{self.model}' pulled?") from exc
