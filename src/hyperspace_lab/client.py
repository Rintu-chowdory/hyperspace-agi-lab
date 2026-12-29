"""Small, local-only client for the Ollama HTTP API.

This module deliberately refuses non-local addresses. It never falls back to
a hosted model provider.
"""
from __future__ import annotations

import ipaddress
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

DEFAULT_BASE_URL = "http://127.0.0.1:11434"
DEFAULT_MODEL = "qwen2.5:0.5b"
MAX_PROMPT_CHARS = 12_000
MAX_RESPONSE_BYTES = 2 * 1024 * 1024
MAX_GENERATION_TOKENS = 512
_ALLOWED_PRIVATE_NETWORKS = (
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
)


class OllamaError(RuntimeError):
    """Base error for local Ollama operations."""


class OllamaConnectionError(OllamaError):
    """Raised when the local Ollama service cannot be reached."""


def _is_local_host(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or any(
        address in network for network in _ALLOWED_PRIVATE_NETWORKS
    )


def _normalise_base_url(value: str) -> str:
    candidate = value.strip()
    if not candidate:
        raise ValueError("Ollama base URL cannot be empty.")
    if "://" not in candidate:
        candidate = "http://" + candidate

    parsed = urllib.parse.urlsplit(candidate)
    if parsed.scheme != "http":
        raise ValueError("Only plain HTTP on a local/private network is supported.")
    if not parsed.hostname or not _is_local_host(parsed.hostname):
        raise ValueError("Ollama URL must use localhost or a private LAN address.")
    if parsed.username or parsed.password:
        raise ValueError("Credentials in the Ollama URL are not supported.")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("Ollama base URL must not contain a path, query, or fragment.")
    try:
        port = parsed.port or 11434
    except ValueError as exc:
        raise ValueError("Ollama URL contains an invalid port.") from exc
    if not 1 <= port <= 65535:
        raise ValueError("Ollama port must be between 1 and 65535.")
    host = parsed.hostname
    if ":" in host:
        host = f"[{host}]"
    return f"http://{host}:{port}"


@dataclass(frozen=True)
class GenerationResult:
    model: str
    response: str
    done: bool
    total_duration_ns: int | None = None


class OllamaClient:
    """A bounded client for an Ollama server on the same machine/LAN."""

    def __init__(
        self,
        base_url: str | None = None,
        timeout_seconds: float = 45,
    ) -> None:
        raw_url = base_url or os.environ.get("OLLAMA_HOST") or DEFAULT_BASE_URL
        self.base_url = _normalise_base_url(raw_url)
        if not 1 <= timeout_seconds <= 120:
            raise ValueError("timeout_seconds must be between 1 and 120.")
        self.timeout_seconds = float(timeout_seconds)

    @staticmethod
    def _read_json(response: Any) -> dict[str, Any]:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise OllamaError("Ollama response exceeded the 2 MiB safety limit.")
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise OllamaError("Ollama returned invalid JSON.") from exc
        if not isinstance(payload, dict):
            raise OllamaError("Ollama returned an unexpected response format.")
        return payload

    def _get_json(self, path: str) -> dict[str, Any]:
        request = urllib.request.Request(
            f"{self.base_url}{path}",
            headers={"Accept": "application/json"},
            method="GET",
        )
        return self._open_json(request)

    def _open_json(self, request: urllib.request.Request) -> dict[str, Any]:
        # Ignore HTTP(S)_PROXY environment variables: local model traffic must
        # stay local and must not be sent through a configured external proxy.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=self.timeout_seconds) as response:
                return self._read_json(response)
        except urllib.error.HTTPError as exc:
            try:
                detail = exc.read(2048).decode("utf-8", errors="replace").strip()
            except OSError:
                detail = ""
            message = f"Ollama returned HTTP {exc.code}."
            if detail:
                message += f" {detail}"
            raise OllamaError(message) from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise OllamaConnectionError(
                f"Could not reach local Ollama at {self.base_url}. "
                "Check the service and OLLAMA_HOST setting."
            ) from exc

    def list_models(self) -> list[str]:
        """Return model names known to the local Ollama service."""
        payload = self._get_json("/api/tags")
        models = payload.get("models")
        if not isinstance(models, list):
            raise OllamaError("Ollama model-list response has no models array.")
        names: list[str] = []
        for item in models:
            if isinstance(item, dict) and isinstance(item.get("name"), str):
                names.append(item["name"])
        return names

    def generate(
        self,
        prompt: str,
        model: str = DEFAULT_MODEL,
        max_tokens: int = 256,
        temperature: float = 0.2,
        json_mode: bool = False,
        num_ctx: int | None = None,
        num_batch: int | None = None,
        num_thread: int | None = None,
    ) -> GenerationResult:
        """Generate one non-streaming response from a local model."""
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must be a non-empty string.")
        if len(prompt) > MAX_PROMPT_CHARS:
            raise ValueError(f"prompt must be at most {MAX_PROMPT_CHARS} characters.")
        if not isinstance(model, str) or not model.strip() or len(model) > 128:
            raise ValueError("model must be a non-empty name of at most 128 characters.")
        if not isinstance(max_tokens, int) or not 1 <= max_tokens <= MAX_GENERATION_TOKENS:
            raise ValueError(f"max_tokens must be between 1 and {MAX_GENERATION_TOKENS}.")
        if not isinstance(temperature, (int, float)) or not 0 <= temperature <= 2:
            raise ValueError("temperature must be between 0 and 2.")

        body = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "num_predict": max_tokens,
                "temperature": float(temperature),
            },
        }
        if not isinstance(json_mode, bool):
            raise ValueError("json_mode must be a boolean.")
        if json_mode:
            body["format"] = "json"
        for name, value, minimum, maximum in (
            ("num_ctx", num_ctx, 128, 32768),
            ("num_batch", num_batch, 1, 2048),
            ("num_thread", num_thread, 1, 256),
        ):
            if value is not None:
                if not isinstance(value, int) or not minimum <= value <= maximum:
                    raise ValueError(f"{name} must be between {minimum} and {maximum}.")
                body["options"][name] = value
        request = urllib.request.Request(
            f"{self.base_url}/api/generate",
            data=json.dumps(body).encode("utf-8"),
            headers={"Accept": "application/json", "Content-Type": "application/json"},
            method="POST",
        )
        payload = self._open_json(request)
        text = payload.get("response")
        returned_model = payload.get("model", model)
        if not isinstance(text, str) or not isinstance(returned_model, str):
            raise OllamaError("Ollama generation response is missing expected fields.")
        duration = payload.get("total_duration")
        if not isinstance(duration, int):
            duration = None
        return GenerationResult(
            model=returned_model,
            response=text,
            done=bool(payload.get("done", False)),
            total_duration_ns=duration,
        )
