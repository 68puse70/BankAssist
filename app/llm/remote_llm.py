from __future__ import annotations

import json
import os
import random
import re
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
    OpenAI-compatible remote LLM client with automatic multi-key rotation.
    Replicates the Qwen3Model interface so it can be swapped in transparently.
    """

    def __init__(self) -> None:
        self.settings = get_settings()
        self.base_url = self.settings.llm_remote_base_url.rstrip("/")
        self.primary_model = self.settings.llm_remote_model
        self.fallback_models = list(getattr(self.settings, "llm_remote_fallback_models", []))
        self.candidate_models: list[str] = [self.primary_model]
        for m in self.fallback_models:
            if m and m not in self.candidate_models:
                self.candidate_models.append(m)

        self.model = self.primary_model
        self.active_model = self.primary_model
        self._default_max_tokens = self.settings.llm_max_new_tokens

        self.api_keys: list[str] = self._collect_api_keys()
        self.current_key_index: int = 0

        logger.info(
            "remote_llm_initialized",
            provider=self.base_url,
            primary_model=self.primary_model,
            fallback_models=self.fallback_models,
            num_keys=len(self.api_keys),
            active_key_hint=self.api_key[:12] + "..." if self.api_key else "None",
        )

    @property
    def active_model_family(self) -> str:
        name = (self.active_model or "").lower()
        if "nemotron" in name:
            return "nemotron"
        elif "gemma" in name:
            return "gemma"
        elif "llama" in name:
            return "llama"
        elif "qwen" in name:
            return "qwen"
        return "generic"

    def _collect_api_keys(self) -> list[str]:
        keys: list[str] = []

        def _add_candidates(val: str | None) -> None:
            if not val:
                return
            for chunk in re.split(r"[,;\n]+", str(val)):
                k = chunk.strip()
                if (
                    k
                    and not k.startswith("#")
                    and k != "[ENCRYPTION_KEY]"
                    and k not in keys
                ):
                    keys.append(k)

        # Primary settings & env vars
        _add_candidates(self.settings.llm_remote_api_key)
        _add_candidates(os.getenv("LLM_REMOTE_API_KEY"))
        _add_candidates(os.getenv("OPENROUTER_API_KEY"))
        _add_candidates(os.getenv("LLM_REMOTE_API_KEYS"))
        _add_candidates(os.getenv("OPENROUTER_API_KEYS"))

        # Load directly from .env file to ensure un-exported keys are captured
        try:
            from dotenv import dotenv_values
            env_file_dict = dotenv_values(".env")
            _add_candidates(env_file_dict.get("LLM_REMOTE_API_KEY"))
            _add_candidates(env_file_dict.get("OPENROUTER_API_KEY"))
            _add_candidates(env_file_dict.get("LLM_REMOTE_API_KEYS"))
            _add_candidates(env_file_dict.get("OPENROUTER_API_KEYS"))
            for i in range(1, 10):
                _add_candidates(env_file_dict.get(f"LLM_REMOTE_API_KEY_{i}"))
                _add_candidates(env_file_dict.get(f"OPENROUTER_API_KEY_{i}"))
        except Exception:
            pass

        # Indexed env vars (e.g. LLM_REMOTE_API_KEY_2, OPENROUTER_API_KEY_2)
        for i in range(1, 10):
            _add_candidates(os.getenv(f"LLM_REMOTE_API_KEY_{i}"))
            _add_candidates(os.getenv(f"OPENROUTER_API_KEY_{i}"))
            _add_candidates(os.getenv(f"LLM_REMOTE_API_KEY_{i}"))
            _add_candidates(os.getenv(f"OPENROUTER_API_KEY_{i}"))

        return keys

    @property
    def api_key(self) -> str:
        if not self.api_keys:
            return ""
        return self.api_keys[self.current_key_index % len(self.api_keys)]

    def rotate_key(self) -> str:
        if len(self.api_keys) > 1:
            old_index = self.current_key_index
            self.current_key_index = (self.current_key_index + 1) % len(self.api_keys)
            logger.warning(
                "remote_llm_rate_limit_rotated_key",
                old_key_index=old_index,
                new_key_index=self.current_key_index,
                total_keys=len(self.api_keys),
                new_key_hint=self.api_key[:12] + "..." if self.api_key else "None",
            )
        return self.api_key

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

    def _execute_request_with_retry(
        self,
        url: str,
        json_payload: dict[str, Any],
        stream: bool = False,
        timeout: Optional[int] = None,
    ) -> requests.Response:
        """
        Executes an HTTP POST with retry + exponential backoff + automatic key rotation on 429 / 402 errors.
        """
        for attempt in range(_MAX_RETRIES + 1):
            keys_tried = 0
            num_keys = max(len(self.api_keys), 1)

            # Try each key once in the current retry attempt
            while keys_tried < num_keys:
                try:
                    resp = requests.post(
                        url,
                        headers=self._build_headers(),
                        json=json_payload,
                        stream=stream,
                        timeout=timeout,
                    )

                    if resp.status_code not in (429, 402):
                        return resp

                    # 429 or 402 — Rate limit / Quota exceeded
                    logger.warning(
                        "remote_llm_rate_limit_or_quota_error",
                        status_code=resp.status_code,
                        attempt=attempt + 1,
                        key_index=self.current_key_index,
                        key_hint=self.api_key[:12] + "..." if self.api_key else "None",
                    )

                    keys_tried += 1
                    if len(self.api_keys) > 1 and keys_tried < num_keys:
                        # Rotate to next key immediately and retry
                        self.rotate_key()
                        continue
                    else:
                        # All keys have been tried for this attempt
                        if attempt >= _MAX_RETRIES:
                            logger.error(
                                "remote_llm_rate_limit_all_keys_exhausted",
                                retries=_MAX_RETRIES,
                                status_code=resp.status_code,
                            )
                            return resp

                        retry_after = _parse_retry_after(resp) or min(
                            _BASE_DELAY_S * (2 ** attempt) + random.uniform(0, 1),
                            _MAX_DELAY_S,
                        )
                        logger.warning(
                            "remote_llm_rate_limit_retrying_after_backoff",
                            attempt=attempt + 1,
                            max_retries=_MAX_RETRIES,
                            delay_s=round(retry_after, 1),
                        )
                        time.sleep(retry_after)
                        if len(self.api_keys) > 1:
                            self.rotate_key()
                        break

                except (requests.ConnectionError, requests.Timeout) as exc:
                    keys_tried += 1
                    if attempt >= _MAX_RETRIES:
                        raise
                    delay = min(_BASE_DELAY_S * (2 ** attempt) + random.uniform(0, 1), _MAX_DELAY_S)
                    logger.warning(
                        "remote_llm_retryable_connection_error",
                        error=str(exc),
                        attempt=attempt + 1,
                        delay_s=round(delay, 1),
                    )
                    time.sleep(delay)
                    break

        raise RuntimeError("Unreachable")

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

        models_to_try = list(self.candidate_models)
        if self.active_model in models_to_try:
            models_to_try.remove(self.active_model)
            models_to_try.insert(0, self.active_model)

        last_error: Exception | None = None

        for model_candidate in models_to_try:
            if system_prompt:
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ]
            else:
                messages = [{"role": "user", "content": prompt}]

            payload: dict[str, Any] = {
                "model": model_candidate,
                "messages": messages,
                "max_tokens": _max_tokens,
                "temperature": _temp,
                "top_p": _top_p,
            }
            if stop_strings:
                payload["stop"] = stop_strings

            logger.debug(
                "remote_llm_generate_start",
                model=model_candidate,
                max_tokens=_max_tokens,
                has_system_prompt=bool(system_prompt),
            )

            try:
                resp = self._execute_request_with_retry(
                    f"{self.base_url}/chat/completions",
                    json_payload=payload,
                    stream=False,
                    timeout=240,
                )
                if resp.status_code >= 400:
                    err_detail = f"HTTP {resp.status_code}: {resp.text}"
                    logger.warning("remote_llm_model_http_error", model=model_candidate, detail=err_detail)
                    last_error = LLMInferenceError(f"Remote LLM HTTP {resp.status_code}: {resp.text}")
                    continue

                data = resp.json()
                if "choices" not in data or not data["choices"]:
                    err_detail = data.get("error", {}).get("message") or str(data)
                    logger.warning("remote_llm_missing_choices_in_response", model=model_candidate, detail=err_detail)
                    last_error = LLMInferenceError(f"Remote LLM API error ({model_candidate}): {err_detail}")
                    continue

                content = data["choices"][0]["message"]["content"]
                if not content or not content.strip():
                    logger.warning("remote_llm_empty_content", model=model_candidate)
                    last_error = LLMInferenceError(f"Remote LLM returned empty content ({model_candidate})")
                    continue

                if self.active_model != model_candidate:
                    logger.info("remote_llm_model_failover_success", previous_model=self.active_model, new_model=model_candidate)
                    self.active_model = model_candidate
                    self.model = model_candidate

                logger.debug(
                    "remote_llm_generate_done",
                    active_model=self.active_model,
                    input_len=len(prompt),
                    output_len=len(content),
                )
                return content.strip()

            except Exception as exc:
                logger.warning("remote_llm_generate_failed_for_model", model=model_candidate, error=str(exc))
                last_error = exc

        logger.error("remote_llm_all_models_failed", candidates=models_to_try, last_error=str(last_error))
        raise LLMInferenceError(f"All remote LLM models failed. Last error: {last_error}") from last_error

    def stream_generate(
        self,
        prompt: str,
        max_new_tokens: int | None = None,
        system_prompt: str | None = None,
    ) -> Generator[str, None, None]:
        _max_tokens = max_new_tokens or self._default_max_tokens
        _temp = self.settings.llm_temperature
        _top_p = self.settings.llm_top_p

        models_to_try = list(self.candidate_models)
        if self.active_model in models_to_try:
            models_to_try.remove(self.active_model)
            models_to_try.insert(0, self.active_model)

        last_error: Exception | None = None

        for model_candidate in models_to_try:
            if system_prompt:
                messages = [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ]
            else:
                messages = [{"role": "user", "content": prompt}]

            payload: dict[str, Any] = {
                "model": model_candidate,
                "messages": messages,
                "max_tokens": _max_tokens,
                "temperature": _temp,
                "top_p": _top_p,
                "stream": True,
            }

            logger.debug("remote_llm_stream_start", model=model_candidate)

            try:
                resp = self._execute_request_with_retry(
                    f"{self.base_url}/chat/completions",
                    json_payload=payload,
                    stream=True,
                    timeout=240,
                )
                if resp.status_code >= 400:
                    logger.warning("remote_llm_stream_http_error", model=model_candidate, status=resp.status_code)
                    last_error = LLMInferenceError(f"Remote LLM stream HTTP {resp.status_code}")
                    continue

                yielded_any = False
                for line in resp.iter_lines():
                    if not line:
                        continue
                    line_str = line.decode("utf-8", errors="replace") if isinstance(line, bytes) else line
                    if line_str.startswith("data: "):
                        data_str = line_str[6:].strip()
                        if data_str == "[DONE]":
                            break
                        try:
                            data = json.loads(data_str)
                            delta = (
                                data.get("choices", [{}])[0]
                                .get("delta", {})
                                .get("content", "")
                            )
                            if delta:
                                yielded_any = True
                                yield delta
                        except json.JSONDecodeError:
                            continue

                if yielded_any:
                    if self.active_model != model_candidate:
                        logger.info("remote_llm_stream_failover_success", previous_model=self.active_model, new_model=model_candidate)
                        self.active_model = model_candidate
                        self.model = model_candidate
                    return

            except Exception as exc:
                logger.warning("remote_llm_stream_failed_for_model", model=model_candidate, error=str(exc))
                last_error = exc

        logger.error("remote_llm_stream_all_models_failed", candidates=models_to_try, last_error=str(last_error))
        raise LLMInferenceError(f"All remote LLM stream attempts failed. Last error: {last_error}") from last_error

