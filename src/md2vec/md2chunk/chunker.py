"""Markdown 语义切分：让 splitllm 调模型给出切分点，再把结果导出成 JSON。"""

import sys
from pathlib import Path

from openai import APIError
from splitllm import MIN_SPLIT_CHARS, Chunk, split
from splitllm.chunker import build_document, export_json

from ..llm import build_client, get_chat_model

# 只处理 Markdown 文本，其它格式先用 doc2md 转换
MD_SUFFIXES = {".md", ".markdown"}

# 模型偶尔会给出不合法 JSON / 定位不到的锚点，重试一次能抵消这类抖动
LLM_ATTEMPTS = 2


def chunk_text(text: str, model: str | None = None) -> list[Chunk]:
    """按语义把 Markdown 文本切成若干块。

    Args:
        text: Markdown 原文。
        model: 用于切分的模型名，默认取 MD2VEC_CHAT_MODEL。

    Returns:
        按顺序排列的切分块，所有块首尾相接且正好覆盖全文。
    """
    if not text.strip():
        sys.exit("Markdown 内容为空，无法切分")

    if len(text) < MIN_SPLIT_CHARS:
        # 短文档模型只会返回空锚点（splitllm 会当成失败），直接整块返回更稳
        return [Chunk(index=1, start=0, end=len(text), text=text)]

    model = model or get_chat_model()
    last_error: ValueError | TypeError | None = None
    for _ in range(LLM_ATTEMPTS):
        try:
            return split(text, build_client(), model)
        except APIError as exc:
            # 网关不可达、限流、模型返回错误状态码等，重试也没用
            sys.exit(f"调用模型切分失败: {type(exc).__name__}: {exc}")
        except (ValueError, TypeError) as exc:
            # 模型输出不是合法 JSON、锚点定位不到、长文档只切出一块等
            last_error = exc

    sys.exit(f"切分结果不可用: {last_error}")


def chunk_markdown(
    md_path: Path,
    out_path: Path | None = None,
    model: str | None = None,
) -> Path:
    """把 Markdown 文件切成若干块并导出 JSON。

    Args:
        md_path: Markdown 文件路径。
        out_path: 输出 JSON 路径，默认是原文件同目录的 *.chunks.json。
        model: 用于切分的模型名，默认取 MD2VEC_CHAT_MODEL。

    Returns:
        实际写出的 JSON 文件路径。
    """
    try:
        text = md_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        sys.exit(f"读取 Markdown 失败: {md_path}\n{type(exc).__name__}: {exc}")

    chunks = chunk_text(text, model or get_chat_model())
    document = build_document(str(md_path), text, chunks)
    return export_json(document, out_path or md_path.with_suffix(".chunks.json"))
