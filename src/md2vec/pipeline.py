"""整条链路：文件 → Markdown → 语义分块 → 向量库。

命令行：
    uv run md2vec report.pdf

作为库使用：
    from md2vec import ingest_file

    result = ingest_file("report.pdf", db_path="zvec_data")
    print(result.md_path, result.chunk_count)
"""

import argparse
import json
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from .chunk2vec.store import DEFAULT_DB_PATH, index_chunks_file


class Md2VecError(RuntimeError):
    """链路执行失败（缺可选工具、转换/切分/写入失败等）。"""


@dataclass(frozen=True)
class IngestResult:
    """一次入库的结果，便于调用方回查生成的文件。"""

    source: Path
    md_path: Path
    chunks_path: Path
    chunk_count: int
    stored_count: int
    elapsed: float


def _run_step[T](description: str, step: Callable[[], T]) -> T:
    """执行一步链路，把内部的 sys.exit 转成异常。

    各转换模块是命令行优先的写法（失败时 sys.exit + 提示），库调用方不该被
    直接结束进程，所以统一在这里转成 Md2VecError。

    Args:
        description: 出错时的兜底描述。
        step: 无参可调用对象。

    Returns:
        step 的返回值。
    """
    try:
        return step()
    except SystemExit as exc:
        message = str(exc.code) if exc.code not in (None, 0) else description
        raise Md2VecError(message) from None


def ingest_file(
    source: str | Path,
    db_path: str | Path = DEFAULT_DB_PATH,
    md_path: str | Path | None = None,
) -> IngestResult:
    """把一个文件转换、切分并写入向量库。

    Args:
        source: 待入库的任意受支持文件（pdf/docx/doc/mp3/xmind…）。
        db_path: 向量库目录，不存在会按当前向量维度创建。
        md_path: 中间 Markdown 的输出路径，默认与源文件同目录同名 .md。

    Returns:
        入库结果，含 Markdown 路径、分块数量与耗时。

    Raises:
        Md2VecError: 文件不存在、缺少可选工具，或转换/切分/写入失败。
    """
    # 延迟导入：只有真正入库时才需要 markitdown / splitllm
    from .doc2md.cli import convert_file
    from .md2chunk.chunker import chunk_markdown

    started = time.time()
    src = Path(source)
    if not src.is_file():
        raise Md2VecError(f"文件不存在: {src}")

    md_target = Path(md_path) if md_path else src.with_suffix(".md")

    markdown = _run_step("转换失败", lambda: convert_file(src))
    if not markdown.strip():
        raise Md2VecError(f"转换结果为空: {src}")

    md_target.parent.mkdir(parents=True, exist_ok=True)
    md_target.write_text(markdown, encoding="utf-8")

    chunks_path = _run_step("切分失败", lambda: chunk_markdown(md_target))
    stored_count = _run_step(
        "写入向量库失败",
        lambda: index_chunks_file(chunks_path, Path(db_path), replace=True),
    )

    chunk_count = stored_count
    try:
        data = json.loads(chunks_path.read_text(encoding="utf-8"))
        chunk_count = int(data.get("chunk_count") or stored_count)
    except (OSError, ValueError):
        # 分块文件读不出来不影响已经入库的结果，保留按写入数量统计
        pass

    return IngestResult(
        source=src,
        md_path=md_target,
        chunks_path=chunks_path,
        chunk_count=chunk_count,
        stored_count=stored_count,
        elapsed=time.time() - started,
    )


def main() -> None:
    """命令行入口：md2vec <file>，可选指定向量库目录和 Markdown 输出路径。"""
    parser = argparse.ArgumentParser(
        prog="md2vec",
        description="文件 → Markdown → 语义分块 → 向量库（一条命令完成）",
    )
    parser.add_argument(
        "source", help="待入库的文件（pdf/docx/doc/pptx/图片/音视频/xmind…）"
    )
    parser.add_argument(
        "-d",
        "--db",
        default=str(DEFAULT_DB_PATH),
        help=f"向量库目录，默认 {DEFAULT_DB_PATH}",
    )
    parser.add_argument(
        "--md",
        help="中间 Markdown 的输出路径，默认与源文件同目录同名",
    )
    args = parser.parse_args()

    try:
        result = ingest_file(args.source, args.db, args.md)
    except Md2VecError as exc:
        sys.exit(f"入库失败: {exc}")

    print(f"markdown: {result.md_path}")
    print(f"chunks: {result.chunk_count} -> {result.chunks_path}")
    print(f"stored: {result.stored_count} chunks into {Path(args.db)}")
    print(f"elapsed: {result.elapsed:.1f}s")


if __name__ == "__main__":
    main()
