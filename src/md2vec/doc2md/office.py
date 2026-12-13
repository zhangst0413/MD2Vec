""".doc/.ppt 等老格式：先交给 LibreOffice 转成 OOXML，再走 MarkItDown。"""

import contextlib
import subprocess
import sys
import tempfile
from collections.abc import Generator
from pathlib import Path

from ..hints import LIBREOFFICE_HINT
from .document import convert
from .formats import LIBREOFFICE_TARGETS
from .tools import find_executable

# LibreOffice 单次转换的超时时间（含首次启动）
SOFFICE_TIMEOUT = 180

SOFFICE_CANDIDATES = (
    Path("C:/Program Files/LibreOffice/program/soffice.exe"),
    Path("C:/Program Files (x86)/LibreOffice/program/soffice.exe"),
    Path("/Applications/LibreOffice.app/Contents/MacOS/soffice"),
)

# 二进制文档签名（区分大小写）：OLE 复合文档（doc/ppt）、ZIP 包（odt/odp/ods）
BINARY_SIGNATURES = (
    b"\xd0\xcf\x11\xe0",
    b"PK\x03\x04",
)

# 文本类签名的文件头（不区分大小写）：RTF 以及被存成 .doc 的 HTML/XML
TEXT_SIGNATURES = (
    b"{\\rtf",
    b"<html",
    b"<!doctype",
    b"<?xml",
    b"<%@",
)


def find_soffice() -> Path:
    """定位 LibreOffice 的 soffice 可执行文件。

    Returns:
        soffice 的绝对路径；找不到时退出，并给出下载安装地址。
    """
    return find_executable(
        "soffice", "SOFFICE_BIN", LIBREOFFICE_HINT, SOFFICE_CANDIDATES
    )


def looks_like_text(sample: bytes) -> bool:
    """粗略判断样本是否是可读文本（控制字符少）。

    Args:
        sample: 文件开头的一小段字节。

    Returns:
        可打印字节占比超过 90% 时返回 True。
    """
    printable = sum(1 for byte in sample if byte >= 32 or byte in (9, 10, 13))
    return bool(sample) and printable / len(sample) > 0.9


def ensure_document_header(path: Path) -> None:
    """检查文件头，避免把损坏文件或改错后缀的文件当文档转出乱码。

    LibreOffice 遇到无法识别的二进制会当纯文本导入，产出满是乱码的 Markdown，
    所以这里先卡一道：要么是已知文档签名，要么看起来是文本（如 RTF/HTML 存成 .doc）。

    Args:
        path: 待检查的文件路径。
    """
    with path.open("rb") as fh:
        sample = fh.read(1024)

    offset = 3 if sample.startswith(b"\xef\xbb\xbf") else 0
    header = sample[offset:]
    if (
        header.startswith(BINARY_SIGNATURES)
        or header.lower().startswith(TEXT_SIGNATURES)
        or looks_like_text(sample)
    ):
        return

    sys.exit(f"{path.suffix} 文件头不是有效的文档格式，可能已损坏或后缀不对: {path}")


@contextlib.contextmanager
def to_ooxml(path: Path) -> Generator[Path]:
    """把老格式交给 LibreOffice 转成 docx/pptx/xlsx，退出时自动删除临时文件。

    Args:
        path: 源文件（后缀必须在 LIBREOFFICE_TARGETS 里）。

    Yields:
        临时目录里转换后的文件路径。
    """
    target = LIBREOFFICE_TARGETS[path.suffix.lower()]
    ensure_document_header(path)

    with tempfile.TemporaryDirectory(prefix="doc2md-") as tmp:
        tmp_dir = Path(tmp)
        cmd = [
            str(find_soffice()),
            "--headless",
            "--norestore",
            # 独立 profile：否则本机已开着的 LibreOffice 会接管命令、根本不做转换
            f"-env:UserInstallation={(tmp_dir / 'profile').as_uri()}",
            "--convert-to",
            target,
            "--outdir",
            str(tmp_dir),
            str(path.resolve()),
        ]
        try:
            # 不看返回码，统一检查产物文件，兼容不同 LibreOffice 版本的退出码
            proc = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                timeout=SOFFICE_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            sys.exit(f"LibreOffice 转换超时（{SOFFICE_TIMEOUT}s）: {path}")
        except OSError as exc:
            sys.exit(f"无法启动 LibreOffice: {exc}")

        converted = tmp_dir / f"{path.stem}.{target}"
        if proc.returncode != 0 or not converted.is_file():
            # 转换失败时 LibreOffice 只在输出里给一行原因，原样带出去
            details = (proc.stderr or proc.stdout).strip() or "无输出"
            sys.exit(f"LibreOffice 转换失败: {path}\n{details}")

        yield converted


def convert_legacy_office(path: Path, file_format: str) -> str:
    """先把老格式转成 OOXML，再走 MarkItDown。

    Args:
        path: 待转换的文件路径。
        file_format: 文件类型名，仅用于错误提示。

    Returns:
        转换得到的 Markdown 文本。
    """
    with to_ooxml(path) as converted:
        return convert(converted, file_format, display_path=path)
