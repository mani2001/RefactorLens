"""LLM factory helpers for RefactorLens.

The orchestrator continues to run on Nebius by default, while specialist
subagents such as the analyzer and advisor can be switched to Anthropic Claude
models via environment configuration.
"""

from __future__ import annotations

import os
from typing import Any

# Fallback defaults if the user does not provide model ids in the environment.
FALLBACK_NEBIUS_MODEL = "THUDM/GLM-4-9B-Chat"
FALLBACK_ANTHROPIC_ANALYZER_MODEL = "claude-opus-4-1"
FALLBACK_ANTHROPIC_ADVISOR_MODEL = "claude-opus-4-1"


def get_default_nebius_model() -> str:
    """Return the orchestrator model id, honoring ``NEBIUS_MODEL``."""
    return os.getenv("NEBIUS_MODEL", FALLBACK_NEBIUS_MODEL)


def get_default_nebius_advisor_model() -> str:
    """Return the Nebius advisor model id, honoring ``NEBIUS_ADVISOR_MODEL``."""
    return os.getenv("NEBIUS_ADVISOR_MODEL", get_default_nebius_model())


def _default_subagent_provider() -> str:
    """Pick Anthropic when configured, otherwise fall back to Nebius."""
    return "anthropic" if os.getenv("ANTHROPIC_API_KEY") else "nebius"


def get_default_analyzer_provider() -> str:
    """Return the provider for the analyzer subagent."""
    return os.getenv("ANALYZER_MODEL_PROVIDER", _default_subagent_provider()).lower()


def get_default_advisor_provider() -> str:
    """Return the provider for the advisor subagent."""
    return os.getenv("ADVISOR_MODEL_PROVIDER", _default_subagent_provider()).lower()


def get_default_anthropic_analyzer_model() -> str:
    """Return the Anthropic model id for the analyzer subagent."""
    return os.getenv(
        "ANTHROPIC_ANALYZER_MODEL",
        os.getenv("ANTHROPIC_MODEL", FALLBACK_ANTHROPIC_ANALYZER_MODEL),
    )


def get_default_anthropic_advisor_model() -> str:
    """Return the Anthropic model id for the advisor subagent."""
    return os.getenv(
        "ANTHROPIC_ADVISOR_MODEL",
        os.getenv("ANTHROPIC_MODEL", FALLBACK_ANTHROPIC_ADVISOR_MODEL),
    )


def build_nebius_chat_model(
    model: str | None = None,
    *,
    temperature: float = 0.0,
    top_p: float | None = None,
    request_timeout: int = 120,
    max_tokens: int | None = None,
):
    """Build a ``ChatNebius`` instance for Deep Agents."""
    from langchain_nebius import ChatNebius

    kwargs: dict[str, object] = {
        "model": model or get_default_nebius_model(),
        "temperature": temperature,
        "request_timeout": request_timeout,
    }
    if top_p is not None:
        kwargs["top_p"] = top_p
    if max_tokens is not None:
        kwargs["max_tokens"] = max_tokens
    return ChatNebius(**kwargs)


def build_anthropic_chat_model(
    model: str,
    *,
    temperature: float = 0.0,
    timeout: int = 120,
    max_tokens: int | None = None,
):
    """Build a ``ChatAnthropic`` instance for Deep Agents."""
    from langchain_anthropic import ChatAnthropic

    kwargs: dict[str, object] = {
        "model": model,
        "temperature": temperature,
        "timeout": timeout,
    }
    if max_tokens is not None:
        kwargs["max_tokens"] = max_tokens
    return ChatAnthropic(**kwargs)


def build_subagent_chat_model(
    *,
    provider: str,
    model: str,
    temperature: float = 0.0,
    timeout: int = 120,
    max_tokens: int | None = None,
) -> Any:
    """Build a chat model for a specialist subagent.

    Supported providers:
    - ``anthropic``
    - ``nebius``
    """
    provider_normalized = provider.lower().strip()
    if provider_normalized == "anthropic":
        return build_anthropic_chat_model(
            model=model,
            temperature=temperature,
            timeout=timeout,
            max_tokens=max_tokens,
        )
    if provider_normalized == "nebius":
        return build_nebius_chat_model(
            model=model,
            temperature=temperature,
            request_timeout=timeout,
            max_tokens=max_tokens,
        )
    raise ValueError(
        f"Unsupported subagent model provider: {provider}. Use 'anthropic' or 'nebius'."
    )
