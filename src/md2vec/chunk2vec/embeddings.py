"""文本向量化：调用 OpenCode Go 网关上的 qwen3-embedding-8b 模型。"""

import sys

from openai import APIError, OpenAI

from ..llm import build_client

EMBEDDING_MODEL = "qwen3-embedding-8b"

# 网关对单次批量大小没有明确说明，保守切批避免请求过大
EMBED_BATCH_SIZE = 32

_client: OpenAI | None = None


def get_client() -> OpenAI:
    """复用 llm.py 的客户端（同一网关、同一密钥）。

    Returns:
        已经关闭思考模式注入的 OpenAI 兼容客户端。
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
        与输入顺序一致的向量列表，维度由模型决定（qwen3-embedding-8b 为 4096）。
    """
    cleaned = [text.strip() for text in texts]
    if not cleaned:
        return []
    if any(not text for text in cleaned):
        sys.exit("存在空白文本，无法向量化")

    client = get_client()
    vectors: list[list[float]] = []
    for start in range(0, len(cleaned), EMBED_BATCH_SIZE):
        batch = cleaned[start : start + EMBED_BATCH_SIZE]
        try:
            response = client.embeddings.create(model=EMBEDDING_MODEL, input=batch)
        except APIError as exc:
            # 网关的鉴权/限流/模型不可用都归为 APIError，统一转成可读提示
            sys.exit(f"调用向量模型失败: {type(exc).__name__}: {exc}")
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
