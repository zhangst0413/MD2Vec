"""XMind（.xmind）转 Markdown：解析压缩包里的主题树。

.xmind 本质是 zip 包：
- XMind 2020+ / Zen：content.json 里是 sheet 列表，每个 sheet 带 rootTopic
- XMind 8 及更早：content.xml 里是 <sheet><topic>... 的树

两种都按「sheet -> 主题树」转成嵌套 Markdown 列表，保留备注、标签和超链接。
"""

import json
import sys
import zipfile
from pathlib import Path
from typing import Any
from xml.etree.ElementTree import Element

import defusedxml.ElementTree as ET

CONTENT_JSON = "content.json"
CONTENT_XML = "content.xml"

# 每层主题缩进两个空格
INDENT = "  "


def _text(value: Any) -> str:
    """把主题标题/备注之类的值整理成单行字符串。

    Args:
        value: 任意值，来自 JSON 或 XML。

    Returns:
        去掉首尾空白、换行压成空格后的字符串；空值返回空串。
    """
    if not isinstance(value, str):
        return ""
    return " ".join(value.split())


def convert(path: Path) -> str:
    """把 .xmind 文件转成 Markdown 嵌套列表，失败时打印原因并退出。

    Args:
        path: .xmind 文件路径。

    Returns:
        每个 sheet 一个一级标题，主题为嵌套列表的 Markdown 文本。
    """
    try:
        with zipfile.ZipFile(path) as archive:
            names = set(archive.namelist())
            if CONTENT_JSON in names:
                data = json.loads(archive.read(CONTENT_JSON).decode("utf-8-sig"))
                return _render_json_sheets(data)
            if CONTENT_XML in names:
                return _render_xml_sheets(archive.read(CONTENT_XML))
    except zipfile.BadZipFile:
        sys.exit(f"不是有效的 .xmind 文件（应为 zip 包）: {path}")
    except (UnicodeDecodeError, json.JSONDecodeError, ET.ParseError) as exc:
        sys.exit(f"XMind 解析失败: {path}\n{type(exc).__name__}: {exc}")

    sys.exit(f".xmind 包里没有 {CONTENT_JSON} / {CONTENT_XML}: {path}")


def _render_json_sheets(data: Any) -> str:
    """渲染 XMind 2020+ 的 content.json。

    Args:
        data: content.json 解析出的对象，可能是 sheet 列表或含 sheets 的对象。

    Returns:
        Markdown 文本。
    """
    if isinstance(data, list):
        sheets = data
    elif isinstance(data, dict):
        sheets = data.get("sheets") or []
    else:
        sheets = []

    blocks = []
    for index, sheet in enumerate(sheets, 1):
        if not isinstance(sheet, dict):
            continue
        title = _text(sheet.get("title")) or f"Sheet {index}"
        lines = [f"# {title}", ""]
        root = sheet.get("rootTopic")
        if isinstance(root, dict):
            _walk_json_topic(root, 0, lines)
        blocks.append("\n".join(lines).rstrip())

    return "\n\n".join(blocks)


def _walk_json_topic(topic: dict[str, Any], depth: int, lines: list[str]) -> None:
    """递归展开 content.json 里的一个主题。

    Args:
        topic: 主题对象。
        depth: 当前层级（0 开始）。
        lines: 累积的输出行。
    """
    title = _text(topic.get("title")) or "(空)"
    line = f"{INDENT * depth}- {title}"

    href = _text(topic.get("href"))
    if href:
        line += f" <{href}>"

    labels = [label for label in topic.get("labels") or [] if _text(label)]
    if labels:
        line += " (" + ", ".join(f"#{_text(label)}" for label in labels) + ")"

    lines.append(line)

    note = _json_note(topic)
    if note:
        lines.extend(f"{INDENT * (depth + 1)}> {row}" for row in note.splitlines())

    children = topic.get("children")
    if isinstance(children, dict):
        # attached 是正常子主题，detached 是游离主题，一并输出以免丢内容
        for key in ("attached", "detached"):
            for child in children.get(key) or []:
                if isinstance(child, dict):
                    _walk_json_topic(child, depth + 1, lines)


def _json_note(topic: dict[str, Any]) -> str:
    """取出 content.json 主题里的备注文本。

    Args:
        topic: 主题对象。

    Returns:
        备注文本（多行原样保留）；没有备注返回空串。
    """
    notes = topic.get("notes")
    if not isinstance(notes, dict):
        return ""
    plain = notes.get("plain")
    if isinstance(plain, dict):
        return str(plain.get("content") or "").strip()
    if isinstance(plain, str):
        return plain.strip()
    return ""


def _local_name(tag: str) -> str:
    """去掉命名空间，只保留 XML 标签名。

    Args:
        tag: ElementTree 的标签，可能是 "{namespace}sheet"。

    Returns:
        本地标签名，例如 "sheet"。
    """
    return tag.rsplit("}", 1)[-1]


def _xml_child(element: Element, name: str) -> Element | None:
    """按本地标签名找第一个直接子元素。

    Args:
        element: 父元素。
        name: 本地标签名。

    Returns:
        命中的子元素；没有则返回 None。
    """
    for child in element:
        if _local_name(child.tag) == name:
            return child
    return None


def _render_xml_sheets(raw: bytes) -> str:
    """渲染 XMind 8 及更早版本的 content.xml。

    Args:
        raw: content.xml 的原始字节。

    Returns:
        Markdown 文本。
    """
    root = ET.fromstring(raw)

    blocks = []
    index = 0
    for sheet in root.iter():
        if _local_name(sheet.tag) != "sheet":
            continue
        index += 1

        title_element = _xml_child(sheet, "title")
        title = _text(title_element.text if title_element is not None else "") or (
            f"Sheet {index}"
        )
        lines = [f"# {title}", ""]

        for child in sheet:
            if _local_name(child.tag) == "topic":
                _walk_xml_topic(child, 0, lines)

        blocks.append("\n".join(lines).rstrip())

    return "\n\n".join(blocks)


def _walk_xml_topic(topic: Element, depth: int, lines: list[str]) -> None:
    """递归展开 content.xml 里的一个主题。

    Args:
        topic: <topic> 元素。
        depth: 当前层级（0 开始）。
        lines: 累积的输出行。
    """
    title_element = _xml_child(topic, "title")
    title = _text(title_element.text if title_element is not None else "") or "(空)"
    line = f"{INDENT * depth}- {title}"

    href = (topic.get("href") or "").strip()
    if href:
        line += f" <{href}>"

    labels_element = _xml_child(topic, "labels")
    if labels_element is not None:
        labels = [
            _text(label.text) for label in labels_element if _text(label.text or "")
        ]
        if labels:
            line += " (" + ", ".join(f"#{label}" for label in labels) + ")"

    lines.append(line)

    notes_element = _xml_child(topic, "notes")
    if notes_element is not None:
        plain = _xml_child(notes_element, "plain")
        note = (plain.text or "").strip() if plain is not None else ""
        if note:
            lines.extend(f"{INDENT * (depth + 1)}> {row}" for row in note.splitlines())

    children = _xml_child(topic, "children")
    if children is not None:
        for topics in children:
            if _local_name(topics.tag) != "topics":
                continue
            for child in topics:
                if _local_name(child.tag) == "topic":
                    _walk_xml_topic(child, depth + 1, lines)
