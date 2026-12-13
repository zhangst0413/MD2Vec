"""chunk2vec 命令行入口：把 md2chunk 的结果写入 Zvec，并按语义检索。"""

import argparse
import json
from pathlib import Path

from .search import search_chunks
from .store import DEFAULT_DB_PATH, collection_stats, index_chunks_file

SNIPPET_CHARS = 160


def _format_location(
    hit_source_file: str, hit_page_start: int, hit_page_end: int
) -> str:
    """拼出「文件名 + 页码」的可读定位串。

    Args:
        hit_source_file: 来源文件名。
        hit_page_start: 起始页码，0 表示未知。
        hit_page_end: 结束页码，0 表示未知。

    Returns:
        形如 "report.pdf p2-3" 或 "notes.md" 的字符串。
    """
    if not hit_page_start:
        return hit_source_file
    if hit_page_end and hit_page_end != hit_page_start:
        return f"{hit_source_file} p{hit_page_start}-{hit_page_end}"
    return f"{hit_source_file} p{hit_page_start}"


def _snippet(text: str) -> str:
    """把分块内容压成单行摘要用于终端展示。

    Args:
        text: 分块原文。

    Returns:
        不超过 SNIPPET_CHARS 个字符的单行文本。
    """
    flat = " ".join(text.split())
    return flat if len(flat) <= SNIPPET_CHARS else flat[:SNIPPET_CHARS] + "…"


def _run_index(args: argparse.Namespace) -> None:
    """执行 index 子命令。

    Args:
        args: 解析后的命令行参数。
    """
    total = 0
    for chunks in args.chunks:
        count = index_chunks_file(Path(chunks), args.db, replace=args.replace)
        print(f"indexed {count} chunks <- {chunks}")
        total += count
    print(f"total {total} chunks in {args.db}")


def _run_search(args: argparse.Namespace) -> None:
    """执行 search 子命令。

    Args:
        args: 解析后的命令行参数。
    """
    hits = search_chunks(args.query, args.db, args.top_k, args.source)
    if args.json:
        print(json.dumps([hit.to_dict() for hit in hits], ensure_ascii=False, indent=2))
        return

    if not hits:
        print("没有命中结果")
        return

    for rank, hit in enumerate(hits, 1):
        location = _format_location(hit.source_file, hit.page_start, hit.page_end)
        print(
            f"[{rank}] similarity={hit.similarity:.4f} {location} "
            f"chunk#{hit.chunk_index} [{hit.start_offset}:{hit.end_offset}]"
        )
        if hit.title:
            print(f"    title: {hit.title}")
        print(f"    {_snippet(hit.text)}")


def main() -> None:
    """解析子命令并执行，统一在这里处理参数错误。"""
    parser = argparse.ArgumentParser(
        description="把 md2chunk 的分块存入 Zvec 向量库，并支持语义检索"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    index_parser = subparsers.add_parser("index", help="把 chunks.json 写入向量库")
    index_parser.add_argument("chunks", nargs="+", help="md2chunk 生成的 *.chunks.json")
    index_parser.add_argument(
        "-d",
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"向量库目录，默认 {DEFAULT_DB_PATH}",
    )
    index_parser.add_argument(
        "--replace",
        action="store_true",
        help="先删除同一来源的旧分块再写入（重新切分后避免残留）",
    )

    search_parser = subparsers.add_parser("search", help="按语义检索分块")
    search_parser.add_argument("query", help="查询文本")
    search_parser.add_argument(
        "-k", "--top-k", type=int, default=5, help="返回条数，默认 5"
    )
    search_parser.add_argument(
        "-d",
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"向量库目录，默认 {DEFAULT_DB_PATH}",
    )
    search_parser.add_argument(
        "-s",
        "--source",
        help="只在指定来源内检索（完整路径或文件名）",
    )
    search_parser.add_argument(
        "--json", action="store_true", help="以 JSON 输出完整命中内容"
    )

    stats_parser = subparsers.add_parser("stats", help="查看向量库统计")
    stats_parser.add_argument(
        "-d",
        "--db",
        type=Path,
        default=DEFAULT_DB_PATH,
        help=f"向量库目录，默认 {DEFAULT_DB_PATH}",
    )

    args = parser.parse_args()

    if args.command == "index":
        _run_index(args)
    elif args.command == "search":
        _run_search(args)
    else:
        print(collection_stats(args.db))


if __name__ == "__main__":
    main()
