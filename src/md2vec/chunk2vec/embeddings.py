"""文本向量化：调用任意 OpenAI 兼容的 embeddings 接口。

模型名取自环境变量 MD2VEC_EMBEDDING_MODEL，默认 text-embedding-3-small；
接口地址和密钥与聊天模型共用 OPENAI_BASE_URL / OPENAI_API_KEY。
"""

import os
import sys

from openai import APIError, OpenAI

from ..llm import build_client

DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"

# 单次请求的批量大小，保守取值避免请求过大
EMBED_BATCH_SIZE = 32

_client: OpenAI | None = None


def get_embedding_model() -> str:
    """返回当前配置的向量模型名。

    Returns:
        模型名，来自 MD2VEC_EMBEDDING_MODEL，未设置时用默认值。
    """
    return os.getenv("MD2VEC_EMBEDDING_MODEL") or DEFAULT_EMBEDDING_MODEL


def get_client() -> OpenAI:
    """复用 llm.build_client() 的客户端（同一套 OPENAI_* 配置）。

    Returns:
        OpenAI 兼容客户端。
    """
    global _client
    if _client is None:
        _client = build_client()
    return _client


def embed_texts(texts: list[str]) -> list[list[float]]:
    """批量把文本转成向量。

    Args:
        texts: 待向量化文本列表，不能包含空白文本。

    Returns:
        与输入顺序一致的向量列表，维度由模型决定。
    """
    cleaned = [text.strip() for text in texts]
    if not cleaned:
        return []
    if any(not text for text in cleaned):
        sys.exit("存在空白文本，无法向量化")

    model = get_embedding_model()
    client = get_client()
    vectors: list[list[float]] = []
    for start in range(0, len(cleaned), EMBED_BATCH_SIZE):
        batch = cleaned[start : start + EMBED_BATCH_SIZE]
        try:
            response = client.embeddings.create(model=model, input=batch)
        except APIError as exc:
            # 鉴权/限流/模型不可用都归为 APIError，统一转成可读提示
            sys.exit(f"调用向量模型 {model} 失败: {type(exc).__name__}: {exc}")
        vectors.extend(list(item.embedding) for item in response.data)

    if len(vectors) != len(cleaned):
        sys.exit(f"向量数量与文本数量不一致: {len(vectors)} != {len(cleaned)}")
    return vectors


def embed_text(text: str) -> list[float]:
    """把一段文本转成向量。

    Args:
        text: 待向量化文本，不能是空白。

    Returns:
        长度等于模型维度的 float 列表。
    """
    return embed_texts([text])[0]
