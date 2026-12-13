"""共享的 OpenAI 兼容客户端：所有请求统一关闭思考模式。

doc2md（OCR/图片描述）和 md2chunk（语义切分）都复用它。
"""

import functools
import os
import sys
import uuid
from typing import Any

from openai import OpenAI

BASE_URL = "https://opencode.ai/inference/go/openai/v1"
MODEL = "hy4-flash"


def without_thinking(client: OpenAI) -> OpenAI:
    """让该客户端发出的每次 chat 请求都带上 reasoning_effort="none"。

    markitdown / markitdown-ocr 内部调用 chat.completions.create 时只传
    model 和 messages，没有暴露 reasoning_effort，所以在客户端层面统一注入，
    保证 OCR 与图片描述也走非思考模式。

    Args:
        client: 已构造好的 OpenAI 客户端。

    Returns:
        同一个客户端对象（已注入参数）。
    """
    original_create = client.chat.completions.create

    @functools.wraps(original_create)
    def create_without_thinking(*args: Any, **kwargs: Any) -> Any:
        kwargs.setdefault("reasoning_effort", "none")
        return original_create(*args, **kwargs)

    client.chat.completions.create = create_without_thinking  # type: ignore[method-assign]
    return client


def build_client() -> OpenAI:
    """创建 OpenAI 客户端；缺少 API key 时直接退出并提示。

    Returns:
        关闭了思考模式的客户端。
    """
    api_key = os.getenv("OPENCODE_GO_API_KEY")
    if not api_key:
        sys.exit("缺少环境变量 OPENCODE_GO_API_KEY，请先设置后再运行。")

    client = OpenAI(
        api_key=api_key,
        base_url=BASE_URL,
        default_headers={
            "x-opencode-session": str(uuid.uuid4()),
            "User-Agent": "my-coding-agent/1.0",
        },
    )
    return without_thinking(client)
