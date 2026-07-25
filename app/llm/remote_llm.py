from __future__ import annotations

import json
import os
import random
import time
from typing import Any, Generator

import requests

from app.config.settings import get_settings
from app.utils.exceptions import LLMInferenceError
from app.utils.logger import get_logger

logger = get_logger(__name__)

_MAX_RETRIES = 3
_BASE_DELAY_S = 5.0
_MAX_DELAY_S = 60.0


def _retry_with_backoff(
    func: callable,
    *args: Any,
    **kwargs: Any,
) -> requests.Response:
    """
    Call *func* with retry + exponential backoff on HTTP 429.
    Uses Retry-After header if present; otherwise exponential backoff + jitter.
    """
    for attempt in range(_MAX_RETRIES + 1):
        try:
            resp = func(*args, **kwargs)
            if resp.status_code != 429:
                return resp

            # 429 — retry
            if attempt >= _MAX_RETRIES:
                logger.error("remote_llm_rate_limit_exhausted", retries=_MAX_RETRIES)
                resp.raise_for_status()  # will raise HTTPError

            retry_after = _parse_retry_after(resp) or min(
                _BASE_DELAY_S * (2 ** attempt) + random.uniform(0, 1),
                _MAX_DELAY_S,
            )
            logger.warning(
                "remote_llm_rate_limit_retrying",
                attempt=attempt + 1,
                max_retries=_MAX_RETRIES,
                delay_s=round(retry_after, 1),
            )
            time.sleep(retry_after)

        except (requests.ConnectionError, requests.Timeout) as exc:
            if attempt >= _MAX_RETRIES:
                raise
            delay = min(_BASE_DELAY_S * (2 ** attempt) + random.uniform(0, 1), _MAX_DELAY_S)
            logger.warning(
                "remote_llm_retryable_error",
                error=str(exc),
                attempt=attempt + 1,
                delay_s=round(delay, 1),
            )
            time.sleep(delay)

    # Should not reach here
    raise RuntimeError("unreachable")


def _parse_retry_after(resp: requests.Response) -> float | None:
    val = resp.headers.get("Retry-After")
    if val is None:
        return None
    try:
        return float(val)
    except ValueError:
        return None


class RemoteLLM:
    """
    OpenAI-compatible remote LLM client.
    Replicates the Qwen3Model interface so it can be swapped in transparently.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.api_key = (
            self.settings.llm_remote_api_key
            or os.getenv("OPENROUTER_API_KEY")
            or ""
        )
        self.base_url = self.settings.llm_remote_base_url.rstrip("/")
        self.model = self.settings.llm_remote_model
        self._default_max_tokens = self.settings.llm_max_new_tokens

        logger.info(
            "remote_llm_initialized",
            provider=self.base_url,
            model=self.model,
            has_key=bool(self.api_key),
        )

    def load_model(self) -> None:
        """No-op for RemoteLLM — model is hosted remotely."""

    def _build_headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}",
        }
        if "openrouter" in self.base_url:
            headers["HTTP-Referer"] = "https://bankassist.local"
            headers["X-Title"] = "BankAssist RAG"
        return headers

    def generate_text(
        self,
        prompt: str,
        max_new_tokens: int | None = None,
        temperature: float | None = None,
        do_sample: bool | None = None,
        top_p: float | None = None,
        stop_strings: list[str] | None = None,
        system_prompt: str | None = None,
    ) -> str:
        _max_tokens = max_new_tokens or self._default_max_tokens
        _temp = temperature if temperature is not None else self.settings.llm_temperature
        _top_p = top_p if top_p is not None else self.settings.llm_top_p

        if system_prompt:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ]
        else:
            messages = [{"role": "user", "content": prompt}]

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "max_tokens": _max_tokens,
            "temperature": _temp,
            "top_p": _top_p,
        }
        if stop_strings:
            payload["stop"] = stop_strings

        logger.debug(
            "remote_llm_generate_start",
            model=self.model,
            max_tokens=_max_tokens,
            has_system_prompt=bool(system_prompt),
        )

        try:
            resp = _retry_with_backoff(
                requests.post,
                f"{self.base_url}/chat/completions",
                headers=self._build_headers(),
                json=payload,
                timeout=240,
            )
            resp.raise_for_status()
            data = resp.json()
            if "choices" not in data or not data["choices"]:
                err_detail = data.get("error", {}).get("message") or str(data)
                logger.error("remote_llm_missing_choices_in_response", detail=err_detail)
                raise LLMInferenceError(f"Remote LLM API error: {err_detail}")

            content = data["choices"][0]["message"]["content"]
            logger.debug(
                "remote_llm_generate_done",
                input_len=len(prompt),
                output_len=len(content),
            )
            return content.strip()
        except requests.RequestException as exc:
            logger.error("remote_llm_generate_failed", error=str(exc))
            raise LLMInferenceError(f"Remote LLM request failed: {exc}") from exc

    def stream_generate(
        self,
        prompt: str,
        max_new_tokens: int | None = None,
        system_prompt: str | None = None,
    ) -> Generator[str, None, None]:
        _max_tokens = max_new_tokens or self._default_max_tokens
        _temp = self.settings.llm_temperature
        _top_p = self.settings.llm_top_p

        if system_prompt:
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": prompt},
            ]
        else:
            messages = [{"role": "user", "content": prompt}]

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "max_tokens": _max_tokens,
            "temperature": _temp,
            "top_p": _top_p,
            "stream": True,
        }

        logger.debug("remote_llm_stream_start", model=self.model)

        try:
            resp = _retry_with_backoff(
                requests.post,
                f"{self.base_url}/chat/completions",
                headers=self._build_headers(),
                json=payload,
                stream=True,
                timeout=240,
            )
            resp.raise_for_status()

            for line in resp.iter_lines():
                if not line:
                    continue
                line = line.decode("utf-8", errors="replace")
                if line.startswith("data: "):
                    data_str = line[6:]
                    if data_str.strip() == "[DONE]":
                        break
                    try:
                        data = json.loads(data_str)
                        delta = (
                            data.get("choices", [{}])[0]
                            .get("delta", {})
                            .get("content", "")
                        )
                        if delta:
                            yield delta
                    except json.JSONDecodeError:
                        continue
        except requests.RequestException as exc:
            logger.error("remote_llm_stream_failed", error=str(exc))
            raise LLMInferenceError(
                f"Remote LLM stream failed: {exc}"
            ) from exc
