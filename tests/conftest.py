"""测试夹具：把模型接口指向 OpenCode Go 网关（可用环境变量换到其它服务）。

核心代码只认通用的 OPENAI_API_KEY / OPENAI_BASE_URL / MD2VEC_*；
OpenCode Go 专属的地址、模型名和请求头都集中在这里。
"""

import json
import os
import uuid
from collections.abc import Iterator

import pytest

OPENCODE_GO_BASE_URL = "https://opencode.ai/inference/go/openai/v1"
OPENCODE_GO_CHAT_MODEL = "hy4-flash"
OPENCODE_GO_EMBEDDING_MODEL = "qwen3-embedding-8b"


@pytest.fixture(scope="session", autouse=True)
def llm_env() -> Iterator[None]:
    """配置云端模型环境变量；缺少 OPENCODE_GO_API_KEY 时跳过所有测试。

    覆盖方式（例如换成本地 vLLM）：
        MD2VEC_TEST_BASE_URL / MD2VEC_TEST_CHAT_MODEL / MD2VEC_TEST_EMBEDDING_MODEL
    """
    api_key = os.getenv("OPENCODE_GO_API_KEY")
    if not api_key:
        pytest.skip("未设置 OPENCODE_GO_API_KEY，跳过需要云端模型的测试")

    patch = pytest.MonkeyPatch()
    patch.setenv("OPENAI_API_KEY", api_key)
    patch.setenv(
        "OPENAI_BASE_URL",
        os.getenv("MD2VEC_TEST_BASE_URL", OPENCODE_GO_BASE_URL),
    )
    patch.setenv(
        "MD2VEC_CHAT_MODEL",
        os.getenv("MD2VEC_TEST_CHAT_MODEL", OPENCODE_GO_CHAT_MODEL),
    )
    patch.setenv(
        "MD2VEC_EMBEDDING_MODEL",
        os.getenv("MD2VEC_TEST_EMBEDDING_MODEL", OPENCODE_GO_EMBEDDING_MODEL),
    )
    # 非思考模式；OpenCode Go 的 chat 接口还要求带 session 头
    patch.setenv("MD2VEC_REASONING_EFFORT", "none")
    patch.setenv(
        "MD2VEC_HEADERS",
        json.dumps(
            {
                "x-opencode-session": str(uuid.uuid4()),
                "User-Agent": "md2vec-tests/1.0",
            }
        ),
    )
    yield
    patch.undo()
