"""端到端冒烟测试：聊天接口 → 转换 → 分块 → 入库 → 检索。"""

from pathlib import Path

import pytest

from md2vec import Md2VecError, ingest_file, search_chunks
from md2vec.llm import build_client, get_chat_model

FIXTURES = Path(__file__).parent / "test_files"


def test_chat_completion() -> None:
    """通用 OpenAI 兼容客户端能拿到模型回复（验证环境变量配置）。"""
    response = build_client().chat.completions.create(
        model=get_chat_model(),
        messages=[{"role": "user", "content": "只回复 OK"}],
        max_tokens=16,
    )
    assert (response.choices[0].message.content or "").strip()


def test_ingest_and_search(tmp_path: Path) -> None:
    """docx 走完整链路入库，并能按语义检索回同一来源。"""
    result = ingest_file(
        FIXTURES / "docx/test.docx",
        db_path=tmp_path / "db",
        md_path=tmp_path / "test.md",
    )

    assert result.md_path.is_file()
    assert result.chunk_count > 0
    assert result.stored_count == result.chunk_count

    hits = search_chunks("multi-agent conversation framework", tmp_path / "db", top_k=3)
    assert hits
    assert hits[0].source_file == "test.md"
    assert 0.0 <= hits[0].similarity <= 1.0
    # 结果按相似度降序
    assert [hit.similarity for hit in hits] == sorted(
        (hit.similarity for hit in hits), reverse=True
    )
    assert hits[0].text.strip()


def test_reingest_is_idempotent(tmp_path: Path) -> None:
    """同一文件重复入库不会产生重复分块。"""
    kwargs = {"db_path": tmp_path / "db", "md_path": tmp_path / "test.md"}

    first = ingest_file(FIXTURES / "docx/test.docx", **kwargs)
    ingest_file(FIXTURES / "docx/test.docx", **kwargs)

    hits = search_chunks("AutoGen", tmp_path / "db", top_k=100)
    assert len(hits) == first.chunk_count


def test_search_missing_db(tmp_path: Path) -> None:
    """向量库不存在时抛 Md2VecError，而不是直接结束进程。"""
    with pytest.raises(Md2VecError):
        search_chunks("anything", tmp_path / "no_such_db")


def test_ingest_missing_file(tmp_path: Path) -> None:
    """源文件不存在时抛 Md2VecError。"""
    with pytest.raises(Md2VecError):
        ingest_file(tmp_path / "nope.pdf", db_path=tmp_path / "db")
