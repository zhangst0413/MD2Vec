"""doc2md 命令行入口：按扩展名把文件分派到对应的转换器。"""

import sys
from pathlib import Path

from . import document, media, office, xmind
from .formats import (
    AUDIO_VIDEO_SUFFIXES,
    IMAGE_CONVERT_SUFFIXES,
    LIBREOFFICE_TARGETS,
    SUFFIX_TO_FORMAT,
)


def convert_file(src_path: Path) -> str:
    """按扩展名选择转换方式。

    Args:
        src_path: 输入文件路径。

    Returns:
        转换得到的 Markdown 文本。
    """
    suffix = src_path.suffix.lower()
    # 未知扩展名也交给 MarkItDown 按内容探测（.docm/.xhtml/任意 text/* 靠这条路径）
    file_format = SUFFIX_TO_FORMAT.get(suffix, "未知格式")

    if suffix in AUDIO_VIDEO_SUFFIXES:
        # 延迟导入：funasr/torch 加载很慢，处理非音视频时不该付这个代价
        from .asr import transcribe_markdown

        with media.to_wav(src_path) as wav_path:
            return transcribe_markdown(wav_path)

    if suffix in IMAGE_CONVERT_SUFFIXES:
        with media.to_png(src_path) as png_path:
            return document.convert(png_path, file_format, display_path=src_path)

    if suffix == ".xmind":
        # .xmind 本身是 zip 包，不走 MarkItDown（否则会被当成压缩包展开）
        return xmind.convert(src_path)

    if suffix in LIBREOFFICE_TARGETS:
        return office.convert_legacy_office(src_path, file_format)

    return document.convert(src_path, file_format)


def main() -> None:
    """解析命令行参数，执行转换并把结果写入 .md 文件。"""
    if len(sys.argv) not in (2, 3):
        sys.exit(f"用法: {Path(sys.argv[0]).name} <input> [output.md]")

    src_path = Path(sys.argv[1])
    if not src_path.is_file():
        sys.exit(f"文件不存在: {src_path}")

    out_path = Path(sys.argv[2]) if len(sys.argv) == 3 else src_path.with_suffix(".md")

    markdown = convert_file(src_path)
    out_path.write_text(markdown, encoding="utf-8")
    if not markdown.strip():
        # 空文档（例如没有正文的 PPTX）是合法结果，只提示不报错
        print(f"warning: 转换结果为空，仍已写入 {out_path}")
        return
    print(f"written: {out_path}")
