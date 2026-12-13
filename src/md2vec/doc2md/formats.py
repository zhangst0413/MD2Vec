"""支持的格式清单，以及各转换分支需要的后缀分组。"""

# 按文件类型分组，用于扩展名到类型名的映射和错误提示。
FORMATS: dict[str, set[str]] = {
    "PDF": {".pdf"},
    "Word": {".docx", ".docm"},
    "PowerPoint": {".pptx", ".pptm"},
    "Excel": {".xlsx", ".xlsm", ".xls"},
    "CSV": {".csv"},
    "HTML": {".html", ".htm", ".xhtml"},
    "RSS/XML": {".rss", ".atom", ".xml"},
    "JSON": {".json", ".jsonl"},
    "图片": {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp", ".gif"},
    "音频/视频": {
        ".mp3",
        ".wav",
        ".m4a",
        ".mp4",
        ".flac",
        ".ogg",
        ".aac",
        ".opus",
        ".wma",
        ".avi",
        ".mov",
        ".mkv",
        ".webm",
        ".wmv",
        ".m4v",
    },
    "EPUB": {".epub"},
    "ZIP": {".zip"},
    "Notebook": {".ipynb"},
    "Outlook MSG": {".msg"},
    "XMind": {".xmind"},
    "纯文本": {".txt", ".text", ".md", ".markdown"},
    # 下面是 MarkItDown 不支持的二进制老格式，先交给 LibreOffice 转成 OOXML
    "Word 97-2003": {".doc"},
    "PowerPoint 97-2003": {".ppt"},
    "OpenDocument": {".odt", ".odp", ".ods"},
    "RTF": {".rtf"},
}

SUFFIX_TO_FORMAT = {
    suffix: name for name, suffixes in FORMATS.items() for suffix in suffixes
}

# 音频/视频统一用 ffmpeg 抽成 16k 单声道 wav，再交给本地 ASR
AUDIO_VIDEO_SUFFIXES = FORMATS["音频/视频"]

# 这些图片格式 MarkItDown 不收，先用 Pillow 转成 PNG 再走图像管线
IMAGE_CONVERT_SUFFIXES = {".bmp", ".tiff", ".tif", ".webp", ".gif"}

# 老格式 -> LibreOffice 转换目标（转完再喂给 MarkItDown）
LIBREOFFICE_TARGETS: dict[str, str] = {
    ".doc": "docx",
    ".ppt": "pptx",
    ".odt": "docx",
    ".odp": "pptx",
    ".ods": "xlsx",
    ".rtf": "docx",
}


def describe_supported() -> str:
    """返回便于阅读的支持格式列表，用于错误提示。

    Returns:
        形如 "PDF(.pdf), Word(.docm/.docx), ..." 的字符串。
    """
    return ", ".join(
        f"{name}({'/'.join(sorted(suffixes))})" for name, suffixes in FORMATS.items()
    )
