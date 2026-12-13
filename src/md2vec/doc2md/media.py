"""图片/音视频预处理：图片转 PNG，音视频用 ffmpeg 抽成 16k 单声道 wav。"""

import contextlib
import subprocess
import sys
import tempfile
from collections.abc import Generator
from pathlib import Path

from ..hints import FFMPEG_HINT
from .tools import find_executable

# 语音识别模型的采样率要求
SAMPLE_RATE = 16000

# ffmpeg 解码超时时间
FFMPEG_TIMEOUT = 600


def find_ffmpeg() -> Path:
    """定位 ffmpeg 可执行文件。

    Returns:
        ffmpeg 的绝对路径；找不到时退出，并给出下载安装地址。
    """
    return find_executable("ffmpeg", "FFMPEG_BIN", FFMPEG_HINT)


@contextlib.contextmanager
def to_png(path: Path) -> Generator[Path]:
    """把 MarkItDown 不支持的图片格式转成 PNG，退出时自动删除临时文件。

    Args:
        path: 源图片（bmp/tiff/webp/gif 等）。

    Yields:
        临时目录里的 PNG 文件路径。
    """
    # 延迟导入：只有处理这类图片时才需要 Pillow
    from PIL import Image, UnidentifiedImageError

    with tempfile.TemporaryDirectory(prefix="doc2md-") as tmp:
        out_path = Path(tmp) / f"{path.stem}.png"
        try:
            with Image.open(path) as image:
                # 动图/多页 TIFF 只取第一帧，转换结果里本来也只能放一张图
                image.seek(0)
                image.convert("RGBA").save(out_path, format="PNG")
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            sys.exit(f"图片解码失败: {path}\n{type(exc).__name__}: {exc}")

        yield out_path


@contextlib.contextmanager
def to_wav(path: Path) -> Generator[Path]:
    """用 ffmpeg 把任意音视频抽成 16k 单声道 wav，退出时自动删除临时文件。

    Args:
        path: 源音视频文件。

    Yields:
        临时目录里的 wav 文件路径。
    """
    ffmpeg = find_ffmpeg()
    with tempfile.TemporaryDirectory(prefix="doc2md-") as tmp:
        out_path = Path(tmp) / f"{path.stem}.wav"
        cmd = [
            str(ffmpeg),
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(path.resolve()),
            "-vn",  # 丢掉视频轨，只留音频
            "-ac",
            "1",
            "-ar",
            str(SAMPLE_RATE),
            str(out_path),
        ]
        try:
            proc = subprocess.run(
                cmd,
                check=False,
                capture_output=True,
                text=True,
                timeout=FFMPEG_TIMEOUT,
            )
        except subprocess.TimeoutExpired:
            sys.exit(f"ffmpeg 解码超时（{FFMPEG_TIMEOUT}s）: {path}")
        except OSError as exc:
            sys.exit(f"无法启动 ffmpeg: {exc}")

        if proc.returncode != 0 or not out_path.is_file():
            details = proc.stderr.strip() or "无输出"
            sys.exit(f"ffmpeg 解码失败: {path}\n{details}")

        yield out_path
