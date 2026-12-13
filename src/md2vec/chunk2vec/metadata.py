"""从 Markdown 里提取页码/标题等定位信息，并生成分块的元数据。"""

import hashlib
import re

# doc2md 给 PDF 每页生成的标题，例如 "## Page 3"
PAGE_HEADING_RE = re.compile(
    r"^#{1,6}[ \t]+Page[ \t]+(\d+)[ \t]*$", re.IGNORECASE | re.MULTILINE
)

# 任意 Markdown 标题
HEADING_RE = re.compile(r"^#{1,6}[ \t]+(.+?)[ \t]*$", re.MULTILINE)


def page_offsets(markdown: str) -> list[tuple[int, int]]:
    """列出每个页码标题在 Markdown 中的字符偏移。

    Args:
        markdown: 文档原文。

    Returns:
        [(页码, 偏移), ...]，按偏移升序；没有页码标题时返回空列表。
    """
    return [
        (int(match.group(1)), match.start())
        for match in PAGE_HEADING_RE.finditer(markdown)
    ]


def page_range(offsets: list[tuple[int, int]], start: int, end: int) -> tuple[int, int]:
    """计算一个分块覆盖的页码范围。

    Args:
        offsets: page_offsets() 的结果。
        start: 分块起始偏移。
        end: 分块结束偏移。

    Returns:
        (起始页码, 结束页码)；文档里没有页码信息时返回 (0, 0)。
    """
    if not offsets:
        return (0, 0)

    pages = [page for page, position in offsets if position < end]
    if not pages:
        return (0, 0)

    # 起始页 = 偏移不大于 start 的最后一个页码标题；分块从首页标题前开始时取第一页
    first_page = pages[0]
    for page, position in offsets:
        if position <= start:
            first_page = page
        else:
            break
    return (first_page, pages[-1])


def chunk_title(chunk_text: str) -> str:
    """取分块里第一个非「Page N」的标题作为小节名。

    Args:
        chunk_text: 分块原文。

    Returns:
        标题文本；没有可用的标题时返回空串。
    """
    page_headings = {
        match.group(0).strip() for match in PAGE_HEADING_RE.finditer(chunk_text)
    }
    for match in HEADING_RE.finditer(chunk_text):
        if match.group(0).strip() in page_headings:
            continue
        return match.group(1).strip()
    return ""


def doc_id(source: str, chunk_index: int) -> str:
    """生成稳定且唯一的分块 ID，重复索引同一来源时覆盖同一块。

    Args:
        source: 来源文件（Markdown 路径）。
        chunk_index: 分块序号（从 1 开始）。

    Returns:
        16 位十六进制 ID。
    """
    digest = hashlib.sha1(f"{source}#{chunk_index}".encode()).hexdigest()
    return digest[:16]
