"""使用示例 / 冒烟测试：通过 OpenCode Go 的 OpenAI 兼容接口跑完整链路。

注意：核心代码只认通用的 OPENAI_API_KEY / OPENAI_BASE_URL / MD2VEC_*，
OpenCode Go 的地址、模型名和 session 头只在本文件（以及 conftest.py）里出现。

直接运行：uv run python tests/test_use.py
或用 pytest 跑：uv run pytest tests/test_use.py -q  （环境由 conftest 的夹具配置）
"""

import os
import sys
import tempfile
import uuid
from pathlib import Path

from md2vec import IngestResult, ingest_file, search_chunks
from md2vec.chunk2vec.search import SearchHit

OPENCODE_GO_BASE_URL = "https://opencode.ai/inference/go/openai/v1"
OPENCODE_GO_CHAT_MODEL = "hy4-flash"
OPENCODE_GO_EMBEDDING_MODEL = "qwen3-embedding-8b"
OPENCODE_GO_REASONING_EFFORT = "none"

PDF_PATH = Path(__file__).parent / "test_files/pdf/pdf_cleanup_mixed.pdf"


def configure_opencode_go() -> bool:
    """把通用 OPENAI_* / MD2VEC_* 环境变量指向 OpenCode Go。

    Args:
        （无参数）

    Returns:
        True 表示已可用；False 表示缺少 OPENCODE_GO_API_KEY。
    """
    api_key = os.getenv("OPENCODE_GO_API_KEY")
    if not api_key:
        return False

    # 已经由 conftest 或外部配置过接口地址时直接复用
    if os.getenv("OPENAI_API_KEY") and os.getenv("OPENAI_BASE_URL"):
        return True

    os.environ["OPENAI_API_KEY"] = api_key
    os.environ["OPENAI_BASE_URL"] = OPENCODE_GO_BASE_URL
    os.environ["MD2VEC_CHAT_MODEL"] = OPENCODE_GO_CHAT_MODEL
    os.environ["MD2VEC_EMBEDDING_MODEL"] = OPENCODE_GO_EMBEDDING_MODEL
    # 非思考模式；OpenCode Go 的 chat 接口还要求带 session 头
    os.environ["MD2VEC_REASONING_EFFORT"] = OPENCODE_GO_REASONING_EFFORT
    os.environ["MD2VEC_HEADERS"] = (
        '{"x-opencode-session": "' + str(uuid.uuid4()) + '", '
        '"User-Agent": "md2vec-demo/1.0"}'
    )
    return True


def run_demo(
    db_path: Path,
    md_path: Path | None = None,
) -> tuple[IngestResult, list[SearchHit]]:
    """转换 PDF → 切分 → 入库 → 检索，并打印过程结果。

    Args:
        db_path: 向量库目录。
        md_path: 中间 Markdown 输出路径，默认与源文件同目录。

    Returns:
        (入库结果, 检索命中列表)。
    """
    result = ingest_file(PDF_PATH, db_path=db_path, md_path=md_path)
    print(result.md_path, result.chunk_count)

    hits = search_chunks("汽车修理", db_path=db_path, top_k=3)
    for hit in hits:
        snippet = " ".join(hit.text.split())[:60]
        print(f"{hit.similarity:.3f} {hit.source_file} p{hit.page_start} {snippet}")
    return result, hits


def test_use(tmp_path: Path) -> None:
    """pytest 入口：环境由 conftest 的 llm_env 夹具配置为 OpenCode Go。

    Args:
        tmp_path: pytest 提供的临时目录。
    """
    result, hits = run_demo(
        db_path=tmp_path / "zvec_data",
        md_path=tmp_path / "pdf_cleanup_mixed.md",
    )
    assert result.chunk_count > 0
    assert result.stored_count == result.chunk_count
    assert hits
    assert all(0.0 <= hit.similarity <= 1.0 for hit in hits)


if __name__ == "__main__":
    if not configure_opencode_go():
        sys.exit("缺少环境变量 OPENCODE_GO_API_KEY，无法使用 OpenCode Go 接口")

    with tempfile.TemporaryDirectory(prefix="md2vec-demo-") as tmp:
        tmp_dir = Path(tmp)
        run_demo(db_path=tmp_dir / "zvec_data", md_path=tmp_dir / "cleanup.md")
