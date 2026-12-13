"""md2chunk 命令行入口：把 Markdown 文件按语义切分并导出 JSON。"""

import argparse
import sys
from pathlib import Path

from ..llm import get_chat_model
from .chunker import MD_SUFFIXES, chunk_markdown


def main() -> None:
    """解析命令行参数，执行切分并打印输出文件路径。"""
    parser = argparse.ArgumentParser(
        description="把 Markdown 按语义切分成 JSON 块（基于 splitllm）"
    )
    parser.add_argument("md_path", help="待切分的 Markdown 文件")
    parser.add_argument(
        "-o",
        "--out",
        help="输出 JSON 路径，默认是原文件同目录的 *.chunks.json",
    )
    parser.add_argument(
        "-m",
        "--model",
        default=None,
        help="用于切分的模型名，默认取 MD2VEC_CHAT_MODEL 或 gpt-4o-mini",
    )
    args = parser.parse_args()

    md_path = Path(args.md_path)
    if not md_path.is_file():
        sys.exit(f"文件不存在: {md_path}")
    if md_path.suffix.lower() not in MD_SUFFIXES:
        supported = "/".join(sorted(MD_SUFFIXES))
        sys.exit(f"只支持 Markdown 文件（{supported}）: {md_path}")

    out_path = chunk_markdown(
        md_path,
        Path(args.out) if args.out else None,
        args.model or get_chat_model(),
    )
    print(f"written: {out_path}")
