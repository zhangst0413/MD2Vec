"""向量库写入：把 md2chunk 的分块连同源数据（文件名/页码/偏移）存进 Zvec。"""

import json
import sys
from pathlib import Path
from typing import Any

import zvec

from .embeddings import embed_texts
from .metadata import chunk_title, doc_id, page_offsets, page_range

COLLECTION_NAME = "chunks"
VECTOR_FIELD = "embedding"

# 检索时回传的标量字段（含回溯定位所需的信息）
SCALAR_FIELDS = [
    "source",
    "source_file",
    "chunk_index",
    "start_offset",
    "end_offset",
    "page_start",
    "page_end",
    "title",
    "text",
]

DEFAULT_DB_PATH = Path("zvec_data")


def escape_filter_value(value: str) -> str:
    """转义 filter 表达式里的反斜杠和单引号。

    Args:
        value: 原始字符串，例如文件路径。

    Returns:
        可放进单引号字符串字面量的安全文本。
    """
    return value.replace("\\", "\\\\").replace("'", "\\'")


def build_schema(dimension: int) -> zvec.CollectionSchema:
    """构造分块集合的 schema。

    Args:
        dimension: 嵌入向量维度（由嵌入模型决定）。

    Returns:
        带标量字段倒排索引和向量 HNSW 索引的 schema。
    """
    return zvec.CollectionSchema(
        name=COLLECTION_NAME,
        fields=[
            # source / source_file 建倒排索引，方便按来源过滤
            zvec.FieldSchema(
                "source",
                zvec.DataType.STRING,
                index_param=zvec.InvertIndexParam(),
            ),
            zvec.FieldSchema(
                "source_file",
                zvec.DataType.STRING,
                index_param=zvec.InvertIndexParam(),
            ),
            zvec.FieldSchema("chunk_index", zvec.DataType.INT32),
            zvec.FieldSchema("start_offset", zvec.DataType.INT32),
            zvec.FieldSchema("end_offset", zvec.DataType.INT32),
            zvec.FieldSchema("page_start", zvec.DataType.INT32),
            zvec.FieldSchema("page_end", zvec.DataType.INT32),
            zvec.FieldSchema("title", zvec.DataType.STRING),
            zvec.FieldSchema("text", zvec.DataType.STRING),
        ],
        vectors=[
            zvec.VectorSchema(
                VECTOR_FIELD,
                zvec.DataType.VECTOR_FP32,
                dimension=dimension,
                index_param=zvec.HnswIndexParam(metric_type=zvec.MetricType.COSINE),
            )
        ],
    )


def open_collection(db_path: Path) -> zvec.Collection:
    """打开已存在的向量库，不存在时直接提示先建索引。

    Args:
        db_path: 向量库目录。

    Returns:
        已打开的集合对象（调用方负责 close）。
    """
    if not db_path.exists():
        sys.exit(f"向量库不存在: {db_path}\n请先运行 `chunk2vec index <chunks.json>`")
    return zvec.open(path=str(db_path))


def _open_or_create(db_path: Path, dimension: int) -> zvec.Collection:
    """打开已有集合，或按当前嵌入维度新建。

    Args:
        db_path: 向量库目录。
        dimension: 当前嵌入模型的向量维度。

    Returns:
        已打开的集合对象（调用方负责 close）。
    """
    if not db_path.exists():
        return zvec.create_and_open(path=str(db_path), schema=build_schema(dimension))

    collection = zvec.open(path=str(db_path))
    vectors = collection.schema.vectors
    existing = int(vectors[0].dimension) if vectors else 0
    if existing != dimension:
        collection.close()
        sys.exit(
            f"向量维度不一致: 库里是 {existing}，当前模型是 {dimension}。\n"
            f"请换回原嵌入模型，或删除 {db_path} 后重新建索引。"
        )
    return collection


def _load_chunks(chunks_path: Path) -> dict[str, Any]:
    """读取 md2chunk 生成的 JSON。

    Args:
        chunks_path: *.chunks.json 路径。

    Returns:
        解析后的 JSON 对象。

    Raises:
        SystemExit: 文件不存在、不是合法 JSON 或结构不符。
    """
    try:
        data = json.loads(chunks_path.read_text(encoding="utf-8"))
    except OSError as exc:
        sys.exit(f"读取分块文件失败: {chunks_path}\n{type(exc).__name__}: {exc}")
    except json.JSONDecodeError as exc:
        sys.exit(f"分块文件不是合法 JSON: {chunks_path}\n{exc}")

    if not isinstance(data, dict) or not isinstance(data.get("chunks"), list):
        sys.exit(f"不是 md2chunk 输出的 JSON（缺少 chunks 数组）: {chunks_path}")
    return data


def _resolve_markdown(source: str, chunks_path: Path) -> Path | None:
    """找到分块对应的 Markdown 原文，用于还原页码。

    先按 JSON 里记录的路径找，再退到 JSON 同目录下的同名文件。

    Args:
        source: JSON 里的 source 字段。
        chunks_path: 分块文件路径。

    Returns:
        Markdown 文件路径；都找不到时返回 None。
    """
    candidate = Path(source)
    if candidate.is_file():
        return candidate
    fallback = chunks_path.parent / candidate.name
    if fallback.is_file():
        return fallback
    return None


def _collect_specs(
    data: dict[str, Any],
    markdown: str,
    file_label: str,
) -> list[dict[str, Any]]:
    """把 JSON 里的每个分块整理成「待向量化的文本 + 元数据」。

    Args:
        data: md2chunk 的 JSON 对象。
        markdown: Markdown 原文，用于还原页码；为空表示拿不到页码。
        file_label: 写入 source 字段的来源标识。

    Returns:
        每个元素含 index/text/fields 的列表。
    """
    offsets = page_offsets(markdown) if markdown else []
    file_name = Path(file_label).name

    specs: list[dict[str, Any]] = []
    for chunk in data["chunks"]:
        text = str(chunk.get("text") or "")
        if not text.strip():
            continue

        index = int(chunk.get("index") or 0)
        start = int(chunk.get("start") or 0)
        end = int(chunk.get("end") or start + len(text))
        page_start, page_end = page_range(offsets, start, end)

        specs.append(
            {
                "index": index,
                "text": text,
                "fields": {
                    "source": file_label,
                    "source_file": file_name,
                    "chunk_index": index,
                    "start_offset": start,
                    "end_offset": end,
                    "page_start": page_start,
                    "page_end": page_end,
                    "title": chunk_title(text),
                    "text": text,
                },
            }
        )
    return specs


def index_chunks_file(
    chunks_path: Path,
    db_path: Path = DEFAULT_DB_PATH,
    replace: bool = False,
) -> int:
    """把一个 chunks.json 写入向量库。

    Args:
        chunks_path: md2chunk 生成的 *.chunks.json。
        db_path: 向量库目录，不存在会按当前嵌入维度创建。
        replace: 是否先删除同一来源的旧分块（重新切分后避免残留）。

    Returns:
        实际写入的分块数量。
    """
    if not chunks_path.is_file():
        sys.exit(f"文件不存在: {chunks_path}")

    data = _load_chunks(chunks_path)
    source = str(data.get("source") or "")
    md_path = _resolve_markdown(source, chunks_path) if source else None
    if md_path is None:
        print(
            f"warning: 找不到 Markdown 原文，页码会留空: {source or chunks_path}",
            file=sys.stderr,
        )
    file_label = str(md_path) if md_path else (source or str(chunks_path))
    markdown = md_path.read_text(encoding="utf-8") if md_path else ""

    specs = _collect_specs(data, markdown, file_label)
    if not specs:
        sys.exit(f"没有可写入的分块: {chunks_path}")

    vectors = embed_texts([spec["text"] for spec in specs])
    docs = [
        zvec.Doc(
            id=doc_id(file_label, spec["index"]),
            vectors={VECTOR_FIELD: vector},
            fields=spec["fields"],
        )
        for spec, vector in zip(specs, vectors, strict=True)
    ]

    collection = _open_or_create(db_path, len(vectors[0]))
    try:
        if replace:
            collection.delete_by_filter(f"source = '{escape_filter_value(file_label)}'")
        statuses = collection.upsert(docs)
        failed = [status for status in statuses if not status.ok()]
        if failed:
            sys.exit(f"写入失败 {len(failed)} 条: {failed[0].message()}")
        # 新向量先进入临时索引，optimize 后才建好向量索引
        collection.optimize()
    finally:
        collection.close()

    return len(docs)


def collection_stats(db_path: Path = DEFAULT_DB_PATH) -> str:
    """读取向量库统计信息。

    Args:
        db_path: 向量库目录。

    Returns:
        形如 {"doc_count": 12, ...} 的字符串。
    """
    collection = open_collection(db_path)
    try:
        return str(collection.stats)
    finally:
        collection.close()
