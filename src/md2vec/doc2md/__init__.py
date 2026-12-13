"""doc2md：把常见格式的文档（含 PDF、老 Office 格式、音视频）转换成 Markdown。

入口：
    uv run doc2md <input> [output.md]
    python -m md2vec.doc2md <input> [output.md]
"""

from .cli import main

__all__ = ["main"]
