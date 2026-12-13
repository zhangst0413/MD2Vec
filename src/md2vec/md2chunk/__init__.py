"""md2chunk：用 splitllm 把 Markdown 按语义切分成块并导出 JSON。

入口：
    uv run md2chunk <input.md> [-o out.json] [-m model]
    python -m md2vec.md2chunk <input.md>
"""

from .chunker import chunk_markdown, chunk_text
from .cli import main

__all__ = ["chunk_markdown", "chunk_text", "main"]
