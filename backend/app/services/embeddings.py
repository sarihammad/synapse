"""Embedding and vector store services."""
from __future__ import annotations

import asyncio
import logging
from array import array
from threading import Lock
from typing import Any, Iterable, Sequence
from uuid import UUID

from redis.asyncio import Redis
from redis.exceptions import ResponseError

try:  # pragma: no cover - optional redis search extras
    from redis.commands.search.field import TextField, VectorField
    from redis.commands.search.indexDefinition import IndexDefinition, IndexType
except ModuleNotFoundError as import_error:  # pragma: no cover - optional dependency
    TextField = VectorField = IndexDefinition = IndexType = None  # type: ignore[assignment]
    _REDIS_SEARCH_IMPORT_ERROR = import_error
else:  # pragma: no cover - optional dependency
    _REDIS_SEARCH_IMPORT_ERROR = None

from app.config import settings
from app.core.errors import DependencyUnavailableError

try:  # pragma: no cover - optional dependency handling
    from langchain_openai import OpenAIEmbeddings  # type: ignore
except ModuleNotFoundError:
    try:
        from langchain.embeddings.openai import OpenAIEmbeddings  # type: ignore
    except ModuleNotFoundError as import_error:  # pragma: no cover - optional dependency
        OpenAIEmbeddings = None  # type: ignore[assignment]
        _LANGCHAIN_IMPORT_ERROR = import_error
    else:  # pragma: no cover - optional dependency
        _LANGCHAIN_IMPORT_ERROR = None
else:  # pragma: no cover - optional dependency
    _LANGCHAIN_IMPORT_ERROR = None

logger = logging.getLogger(__name__)

_VECTOR_INDEX_NAME = "idx:memory_embeddings"
_VECTOR_FIELD_NAME = "embedding"
_VECTOR_KEY_PREFIX = "memory:embedding:"

_embedding_client: OpenAIEmbeddings | None = None  # type: ignore[valid-type]
_embedding_lock = Lock()

_redis_client: Redis | None = None
_redis_lock = asyncio.Lock()

_index_prepared = False
_index_lock = asyncio.Lock()


def _ensure_search_dependencies() -> None:
    if _REDIS_SEARCH_IMPORT_ERROR is not None:
        raise DependencyUnavailableError(
            "Redis search dependencies are required for vector operations; install redis>=5.0 with search extras"
        ) from _REDIS_SEARCH_IMPORT_ERROR


def _ensure_embedding_dependencies() -> None:
    if _LANGCHAIN_IMPORT_ERROR is not None or OpenAIEmbeddings is None:
        raise DependencyUnavailableError(
            "LangChain OpenAI embeddings require installing langchain and langchain-openai"
        ) from _LANGCHAIN_IMPORT_ERROR


def get_embedding_model_name() -> str:
    """Return the configured embedding model name."""
    return settings.EMBEDDING_MODEL_NAME


async def get_redis_client() -> Redis:
    """Return a singleton Redis client instance."""
    global _redis_client
    if _redis_client is None:
        async with _redis_lock:
            if _redis_client is None:
                _redis_client = Redis.from_url(settings.REDIS_URL, decode_responses=False)
                logger.info("Initialized Redis client for vector store")
    return _redis_client


def get_embedding_client() -> OpenAIEmbeddings:
    """Return a cached embedding client instance."""
    _ensure_embedding_dependencies()
    global _embedding_client
    if _embedding_client is None:
        if not settings.OPENAI_API_KEY:
            raise RuntimeError("OPENAI_API_KEY must be set to use embeddings")
        with _embedding_lock:
            if _embedding_client is None:
                _embedding_client = OpenAIEmbeddings(model=settings.EMBEDDING_MODEL_NAME)  # type: ignore[call-arg]
                logger.info(
                    "Initialized OpenAI embedding client with model %s",
                    settings.EMBEDDING_MODEL_NAME,
                )
    return _embedding_client


async def embed_text(text: str) -> list[float]:
    """Generate an embedding vector for the provided text."""
    client = get_embedding_client()
    vector: Sequence[float] = await asyncio.to_thread(client.embed_query, text)
    return list(vector)


async def _ensure_vector_index(client: Redis, dimension: int) -> None:
    _ensure_search_dependencies()
    global _index_prepared
    if _index_prepared:
        return
    async with _index_lock:
        if _index_prepared:
            return
        try:
            await client.ft(_VECTOR_INDEX_NAME).info()
            _index_prepared = True
            return
        except ResponseError as error:
            if "Unknown Index name" not in str(error):  # pragma: no cover - defensive
                raise
        schema = (
            VectorField(  # type: ignore[call-arg]
                _VECTOR_FIELD_NAME,
                "HNSW",
                {
                    "TYPE": "FLOAT32",
                    "DIM": dimension,
                    "DISTANCE_METRIC": "COSINE",
                },
            ),
            TextField("user_id"),  # type: ignore[call-arg]
            TextField("event_id"),  # type: ignore[call-arg]
        )
        definition = IndexDefinition(  # type: ignore[call-arg]
            index_type=IndexType.HASH,
            prefix=[_VECTOR_KEY_PREFIX],
        )
        await client.ft(_VECTOR_INDEX_NAME).create_index(schema, definition=definition)
        logger.info(
            "Created Redis vector index %s (dim=%s)", _VECTOR_INDEX_NAME, dimension
        )
        _index_prepared = True


def _vector_to_bytes(vector: Iterable[float]) -> bytes:
    arr = array("f", vector)
    return arr.tobytes()


async def store_embedding(
    *,
    event_id: UUID,
    user_id: UUID,
    vector: Sequence[float],
    metadata: dict[str, Any] | None = None,
) -> str:
    """Persist embedding vector in Redis and return the storage key."""
    _ensure_search_dependencies()
    client = await get_redis_client()
    await _ensure_vector_index(client, dimension=len(vector))
    key = f"{_VECTOR_KEY_PREFIX}{event_id}"
    payload: dict[bytes, bytes] = {
        b"user_id": str(user_id).encode("utf-8"),
        b"event_id": str(event_id).encode("utf-8"),
        _VECTOR_FIELD_NAME.encode("utf-8"): _vector_to_bytes(vector),
    }
    if metadata:
        for meta_key, meta_value in metadata.items():
            payload[meta_key.encode("utf-8")] = str(meta_value).encode("utf-8")
    await client.hset(key, mapping=payload)
    logger.debug("Stored embedding for event %s at key %s", event_id, key)
    return key


async def similarity_search(
    *,
    user_id: UUID,
    query_vector: Sequence[float],
    top_k: int = 5,
) -> list[tuple[str, float]]:
    """Perform a similarity search returning (event_id, score)."""
    _ensure_search_dependencies()
    client = await get_redis_client()
    await _ensure_vector_index(client, dimension=len(query_vector))
    query = (
        f"(@user_id:{{{user_id}}})=>[KNN {top_k} @{_VECTOR_FIELD_NAME} $vec_param AS score]"
    )
    params = {"vec_param": _vector_to_bytes(query_vector)}
    try:
        results = await client.ft(_VECTOR_INDEX_NAME).search(
            query,
            query_params=params,
            dialect=2,
        )
    except ResponseError as error:
        if "Unknown Index name" in str(error):
            return []
        raise
    matches: list[tuple[str, float]] = []
    for result in results.docs:  # type: ignore[attr-defined]
        event_id = getattr(result, "event_id", None)
        score_value = getattr(result, "score", None)
        if event_id is None or score_value is None:
            continue
        matches.append((event_id, float(score_value)))
    return matches
