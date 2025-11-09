"""LangChain LLM utilities."""
from __future__ import annotations

import asyncio
import logging
from threading import Lock

from app.config import settings
from app.core.errors import DependencyUnavailableError

try:  # pragma: no cover - optional dependency handling
    from langchain_openai import ChatOpenAI  # type: ignore
except ModuleNotFoundError:
    try:
        from langchain.chat_models import ChatOpenAI  # type: ignore
    except ModuleNotFoundError as import_error:  # pragma: no cover
        ChatOpenAI = None  # type: ignore[assignment]
        _LLM_IMPORT_ERROR = import_error
    else:  # pragma: no cover
        _LLM_IMPORT_ERROR = None
else:  # pragma: no cover
    _LLM_IMPORT_ERROR = None

logger = logging.getLogger(__name__)

_llm_instance: ChatOpenAI | None = None  # type: ignore[valid-type]
_llm_lock = Lock()


def _ensure_dependencies() -> None:
    if ChatOpenAI is None or _LLM_IMPORT_ERROR is not None:
        raise DependencyUnavailableError(
            "LangChain ChatOpenAI is required. Install langchain and langchain-openai packages."
        ) from _LLM_IMPORT_ERROR
    if not settings.OPENAI_API_KEY:
        raise DependencyUnavailableError("OPENAI_API_KEY must be configured for LLM usage")


def get_chat_llm() -> ChatOpenAI:
    """Return cached ChatOpenAI instance configured from settings."""
    _ensure_dependencies()
    global _llm_instance
    if _llm_instance is None:
        with _llm_lock:
            if _llm_instance is None:
                logger.info(
                    "Initializing ChatOpenAI with model %s", settings.LLM_MODEL_NAME
                )
                _llm_instance = ChatOpenAI(  # type: ignore[call-arg]
                    model=settings.LLM_MODEL_NAME,
                    temperature=0.2,
                )
    return _llm_instance


async def generate_completion(prompt: str) -> str:
    """Generate a completion string for the provided prompt."""
    llm = get_chat_llm()
    response = await asyncio.to_thread(llm.invoke, prompt)
    return getattr(response, "content", str(response))
