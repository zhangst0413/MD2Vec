"""本地语音识别（FunASR SenseVoiceSmall，可选功能）。

FunASR 是可选依赖：缺失时不会影响其它格式，只有在转写音频时才提示安装。
安装: uv sync --extra asr（或 pip install "md2vec[asr]"）
用法: uv run asr test_files/audio/test.mp3
"""

import importlib
import sys
from pathlib import Path
from typing import Any

from ..hints import ASR_HINT

MODEL_NAME = "iic/SenseVoiceSmall"

# 模型加载要十几秒，进程内只加载一次
_model: Any = None


def _load_funasr() -> tuple[Any, Any]:
    """延迟导入 FunASR，缺失时给出安装提示。

    Returns:
        (AutoModel 类, rich_transcription_postprocess 函数)。
    """
    try:
        # 动态导入：funasr 是可选依赖，未安装时也不该让静态检查/其它功能受影响
        funasr = importlib.import_module("funasr")
        postprocess = importlib.import_module("funasr.utils.postprocess_utils")
    except ImportError as exc:
        sys.exit(ASR_HINT.format(error=exc))
    return funasr.AutoModel, postprocess.rich_transcription_postprocess


def get_model() -> Any:
    """懒加载并复用 ASR 模型（含 VAD 与说话人分离）。

    Returns:
        FunASR 的 AutoModel 实例。
    """
    global _model
    if _model is None:
        auto_model, _ = _load_funasr()
        _model = auto_model(
            model=MODEL_NAME,
            vad_model="fsmn-vad",
            spk_model="cam++",
            device="cpu",
            # 启动时的版本检查要联网，离线环境只会白等，直接关掉
            disable_update=True,
        )
    return _model


def _postprocess(raw: str) -> str:
    """把模型输出的富文本转成可读文本。

    Args:
        raw: 带特殊标记的原始识别结果。

    Returns:
        去掉标记后的文本。
    """
    _, rich_transcription_postprocess = _load_funasr()
    return rich_transcription_postprocess(raw)


def transcribe_markdown(audio_path: Path) -> str:
    """转写音频并整理成 Markdown 列表项。

    Args:
        audio_path: 音频文件路径（wav / mp3 / m4a 等）。

    Returns:
        每行形如 "- [1.3s] 说话人0: 文本" 的 Markdown 文本；
        没有识别到语音时返回 "[No speech detected]"。
    """
    result = get_model().generate(input=str(audio_path))
    first = result[0] if result else {}

    lines = []
    for seg in first.get("sentence_info") or []:
        text = _postprocess(seg["sentence"]).strip()
        if text:
            lines.append(f"- [{seg['start'] / 1000:.1f}s] 说话人{seg['spk']}: {text}")

    if not lines:
        # 没有 VAD 分段时退回整段文本（极短音频或纯静音会遇到）
        text = _postprocess(first.get("text", "")).strip()
        if text:
            lines.append(f"- {text}")

    return "\n".join(lines) if lines else "[No speech detected]"


def main() -> None:
    """命令行入口：打印指定音频的转写结果。"""
    if len(sys.argv) != 2:
        sys.exit(f"用法: {Path(sys.argv[0]).name} <audio>")

    print(transcribe_markdown(Path(sys.argv[1])))
