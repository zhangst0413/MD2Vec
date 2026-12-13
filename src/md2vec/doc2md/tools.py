"""外部命令行工具的定位，供 LibreOffice / ffmpeg 等可选功能复用。"""

import os
import shutil
import sys
from collections.abc import Iterable
from pathlib import Path


def find_executable(
    name: str,
    env_var: str,
    hint: str,
    candidates: Iterable[Path] = (),
) -> Path:
    """定位外部可执行文件：环境变量 > PATH > 常见安装路径。

    Args:
        name: 可执行文件名，例如 "soffice"、"ffmpeg"。
        env_var: 用于覆盖路径的环境变量名，例如 "SOFFICE_BIN"。
        hint: 找不到时输出的完整提示（含下载地址）。
        candidates: 常见安装路径，最后才尝试。

    Returns:
        可执行文件的路径；找不到时直接退出并提示。
    """
    env_path = os.getenv(env_var)
    if env_path:
        path = Path(env_path)
        if path.is_file():
            return path
        sys.exit(f"{env_var} 指向的文件不存在: {env_path}\n\n{hint}")

    found = shutil.which(name)
    if found:
        return Path(found)

    for candidate in candidates:
        if candidate.is_file():
            return candidate

    sys.exit(hint)
