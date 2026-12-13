"""通用 OpenAI 兼容客户端与模型配置（不绑定任何服务商）。

环境变量：
- OPENAI_API_KEY            必需，接口密钥
- OPENAI_BASE_URL           可选，兼容 /v1 的接口地址；不设则用 OpenAI 官方地址
- MD2VEC_CHAT_MODEL         可选，对话/多模态模型名，默认 gpt-4o-mini
- MD2VEC_REASONING_EFFORT   可选，设置后每个 chat 请求都带上该参数（如 none 关闭思考）
- MD2VEC_HEADERS            可选，JSON 对象，附加默认请求头

向量模型配置见 chunk2vec/embeddings.py（MD2VEC_EMBEDDING_MODEL）。
"""

import functools
import json
import os
import sys
from typing import Any

from openai import OpenAI

DEFAULT_CHAT_MODEL = "gpt-4o-mini"


def get_chat_model() -> str:
    """返回当前配置的对话模型名。

    Returns:
        模型名，来自 MD2VEC_CHAT_MODEL，未设置时用默认值。
    """
    return os.getenv("MD2VEC_CHAT_MODEL") or DEFAULT_CHAT_MODEL


def with_reasoning_effort(client: OpenAI, effort: str) -> OpenAI:
    """让该客户端发出的每次 chat 请求都带上 reasoning_effort。

    markitdown / markitdown-ocr 内部调用 chat.completions.create 时只传
    model 和 messages，没有暴露 reasoning_effort，所以在客户端层面统一注入。

    Args:
        client: 已构造好的 OpenAI 兼容客户端。
        effort: reasoning_effort 取值，例如 "none" 关闭思考模式。

    Returns:
        同一个客户端对象（已注入参数）。
    """
    original_create = client.chat.completions.create

    @functools.wraps(original_create)
    def create_with_effort(*args: Any, **kwargs: Any) -> Any:
        kwargs.setdefault("reasoning_effort", effort)
        return original_create(*args, **kwargs)

    client.chat.completions.create = create_with_effort  # type: ignore[method-assign]
    return client


def _read_headers() -> dict[str, str]:
    """解析 MD2VEC_HEADERS 里的附加请求头。

    Returns:
        请求头字典；未配置时返回空字典。
    """
    raw = os.getenv("MD2VEC_HEADERS")
    if not raw:
        return {}
    try:
        headers = json.loads(raw)
    except json.JSONDecodeError as exc:
        sys.exit(f"MD2VEC_HEADERS 不是合法 JSON: {exc}")
    if not isinstance(headers, dict):
        sys.exit('MD2VEC_HEADERS 必须是 JSON 对象，例如 {"X-Api-Version": "1"}')
    return {str(key): str(value) for key, value in headers.items()}


def build_client() -> OpenAI:
    """按环境变量创建 OpenAI 兼容客户端。

    只依赖 OPENAI_API_KEY / OPENAI_BASE_URL 这类通用配置，
    任何兼容 OpenAI Chat Completions 的服务都可以直接接。

    Returns:
        可用的客户端；配置了 MD2VEC_REASONING_EFFORT 时已注入该参数。
    """
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        sys.exit(
            "缺少环境变量 OPENAI_API_KEY。\n"
            "OpenAI 官方密钥可在 https://platform.openai.com/api-keys 获取；\n"
            "使用其它兼容服务时，把 OPENAI_BASE_URL 指向它的 /v1 地址即可。"
        )

    kwargs: dict[str, Any] = {"api_key": api_key}
    base_url = os.getenv("OPENAI_BASE_URL")
    if base_url:
        kwargs["base_url"] = base_url

    headers = _read_headers()
    if headers:
        kwargs["default_headers"] = headers

    client = OpenAI(**kwargs)

    effort = os.getenv("MD2VEC_REASONING_EFFORT")
    if effort:
        client = with_reasoning_effort(client, effort)
    return client
