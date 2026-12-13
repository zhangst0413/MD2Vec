"""md2vec：文档 → Markdown → 语义分块 → 向量库。

一行入库：
    from md2vec import ingest_file

    ingest_file("report.pdf")            # 默认写入 ./zvec_data
    ingest_file("report.pdf", db_path="my_db", md_path="report.md")

语义检索：
    from md2vec import search_chunks

    for hit in search_chunks("查询文本", top_k=3):
        print(hit.similarity, hit.source_file, hit.page_start, hit.text[:60])

命令行：
    uv run md2vec report.pdf
"""

from pathlib import Path
from typing import TYPE_CHECKING

from .pipeline import IngestResult, Md2VecError, ingest_file

if TYPE_CHECKING:
    from .chunk2vec.search import SearchHit

__all__ = [
    "IngestResult",
    "Md2VecError",
    "ingest_file",
    "main",
    "search_chunks",
]


def main() -> None:
    """命令行入口（等价于 `uv run md2vec <file>`）。"""
    from .pipeline import main as pipeline_main

    pipeline_main()


def search_chunks(
    query: str,
    db_path: str | Path = "zvec_data",
    top_k: int = 5,
    source: str | None = None,
) -> list["SearchHit"]:
    """在向量库里做语义检索。

    Args:
        query: 查询文本。
        db_path: 向量库目录。
        top_k: 返回条数。
        source: 只在该来源内检索（完整路径或文件名）。

    Returns:
        按相似度从高到低排列的命中列表。

    Raises:
        Md2VecError: 向量库不存在、查询为空或调用向量模型失败。
    """
    from .chunk2vec.search import search_chunks as _search_chunks

    try:
        return _search_chunks(query, Path(db_path), top_k, source)
    except SystemExit as exc:
        raise Md2VecError(str(exc.code) if exc.code else "检索失败") from None
