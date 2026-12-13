"""chunk2vec：把 md2chunk 的分块存入 Zvec 向量库，并支持带定位信息的语义检索。

入口：
    uv run chunk2vec index <chunks.json> [-d zvec_data] [--replace]
    uv run chunk2vec search "查询文本" [-k 5] [-s 文件名] [--json]
    uv run chunk2vec stats
"""

from .search import SearchHit, search_chunks
from .store import index_chunks_file

__all__ = ["SearchHit", "index_chunks_file", "main", "search_chunks"]


def main() -> None:
    """延迟导入命令行入口，避免仅用库接口时引入 argparse 依赖链。"""
    from .cli import main as cli_main

    cli_main()
