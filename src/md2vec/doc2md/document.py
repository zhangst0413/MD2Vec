"""用 MarkItDown 把文档转成 Markdown，并统一处理它的异常。"""

import sys
from pathlib import Path

from markitdown import (
    FailedConversionAttempt,
    FileConversionException,
    MarkItDown,
    MarkItDownException,
    MissingDependencyException,
    UnsupportedFormatException,
)

from ..llm import build_client, get_chat_model
from .formats import describe_supported


def describe_attempt(attempt: FailedConversionAttempt) -> str:
    """把一个失败的转换尝试整理成一行可读信息。

    Args:
        attempt: MarkItDown 记录的失败尝试。

    Returns:
        形如 "- DocxConverter: <错误信息>" 的字符串。
    """
    converter = type(attempt.converter).__name__
    error = attempt.exc_info[1] if attempt.exc_info else None
    return f"- {converter}: {error!r}"


def convert(path: Path, file_format: str, display_path: Path | None = None) -> str:
    """用 MarkItDown 转换文档，失败时打印原因并退出。

    扩展名不在白名单里时也照样交给 MarkItDown：它内部的 magika 会按内容猜类型，
    .docm/.xlsm、.xhtml、以及任意 text/* 文件都靠这条探测路径。

    Args:
        path: 待转换的文件路径。
        file_format: 文件类型名，仅用于错误提示。
        display_path: 报错时展示给用户的路径（预处理产物用原文件路径）。

    Returns:
        转换得到的 Markdown 文本。
    """
    label = display_path or path
    try:
        md = MarkItDown(
            enable_plugins=True,
            llm_client=build_client(),
            llm_model=get_chat_model(),
        )
        return md.convert(str(path)).markdown
    except UnsupportedFormatException:
        # 内容探测也认不出来（例如后缀写错的随机二进制）
        sys.exit(f"不支持的文件类型: {label}\n支持: {describe_supported()}")
    except MissingDependencyException as exc:
        sys.exit(f"缺少 {file_format} 转换依赖: {exc}")
    except FileConversionException as exc:
        # 转换器内部失败（网络、编码、损坏文件等），逐条打印失败原因
        details = "\n".join(describe_attempt(attempt) for attempt in exc.attempts or [])
        sys.exit(f"{file_format} 转换失败: {label}\n{details}")
    except MarkItDownException as exc:
        sys.exit(f"{file_format} 转换失败: {label}\n{exc}")
