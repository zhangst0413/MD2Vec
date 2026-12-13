"""向量检索：返回带源文件、页码、偏移等定位信息的命中分块。"""

import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import zvec

from .embeddings import embed_text
from .store import (
    DEFAULT_DB_PATH,
    SCALAR_FIELDS,
    VECTOR_FIELD,
    escape_filter_value,
    open_collection,
)


@dataclass(frozen=True)
class SearchHit:
    """一条检索命中，字段与写入时的元数据一一对应。"""

    id: str
    similarity: float
    source: str
    source_file: str
    chunk_index: int
    start_offset: int
    end_offset: int
    page_start: int
    page_end: int
    title: str
    text: str

    def to_dict(self) -> dict[str, Any]:
        """转成可 JSON 序列化的字典。

        Returns:
            字段名到值的字典。
        """
        return asdict(self)


def _to_similarity(distance: float) -> float:
    """把 COSINE 距离换算成 0~1 的相似度。

    Args:
        distance: zvec 返回的 COSINE 距离（1 - 余弦相似度，越小越相似）。

    Returns:
        截断到 [0, 1] 的相似度，越大越相似。
    """
    return min(1.0, max(0.0, 1.0 - distance))


def _to_hit(doc: zvec.Doc) -> SearchHit:
    """把 Zvec 的文档对象转成 SearchHit。

    Args:
        doc: 检索结果中的文档。

    Returns:
        结构化的命中结果。
    """
    fields = doc.fields or {}
    return SearchHit(
        id=str(doc.id),
        similarity=_to_similarity(float(doc.score or 0.0)),
        source=str(fields.get("source") or ""),
        source_file=str(fields.get("source_file") or ""),
        chunk_index=int(fields.get("chunk_index") or 0),
        start_offset=int(fields.get("start_offset") or 0),
        end_offset=int(fields.get("end_offset") or 0),
        page_start=int(fields.get("page_start") or 0),
        page_end=int(fields.get("page_end") or 0),
        title=str(fields.get("title") or ""),
        text=str(fields.get("text") or ""),
    )


def search_chunks(
    query: str,
    db_path: Path = DEFAULT_DB_PATH,
    top_k: int = 5,
    source: str | None = None,
) -> list[SearchHit]:
    """按语义检索分块。

    zvec 的 COSINE 度量返回距离（越小越相似），这里换算成 0~1 的相似度，
    结果按相似度从高到低排列。

    Args:
        query: 查询文本。
        db_path: 向量库目录。
        top_k: 返回条数。
        source: 只在该来源内检索，可传完整路径或文件名。

    Returns:
        按相似度从高到低排列的命中列表。
    """
    if not query.strip():
        sys.exit("查询内容为空")
    if top_k <= 0:
        sys.exit(f"top_k 必须是正整数，当前为 {top_k}")

    filter_expr = None
    if source:
        escaped = escape_filter_value(source)
        # 允许用完整路径或文件名过滤
        filter_expr = f"source = '{escaped}' OR source_file = '{escaped}'"

    collection = open_collection(db_path)
    try:
        results = collection.query(
            queries=zvec.Query(field_name=VECTOR_FIELD, vector=embed_text(query)),
            topk=top_k,
            filter=filter_expr,
            output_fields=SCALAR_FIELDS,
        )
        hits = [_to_hit(doc) for doc in results]
    finally:
        collection.close()

    hits.sort(key=lambda hit: hit.similarity, reverse=True)
    return hits
