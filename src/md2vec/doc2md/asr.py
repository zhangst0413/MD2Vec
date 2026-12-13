"""本地语音识别（FunASR SenseVoiceSmall），把音频转成带时间戳和说话人的文本。

用法：
    uv run asr test_files/audio/test.mp3

cli.py 处理音视频文件时直接复用这里的 transcribe_markdown()。
"""

import sys
from pathlib import Path

from funasr import AutoModel
from funasr.utils.postprocess_utils import rich_transcription_postprocess

MODEL_NAME = "iic/SenseVoiceSmall"

# 模型加载要十几秒，进程内只加载一次
_model: AutoModel | None = None


def get_model() -> AutoModel:
    """懒加载并复用 ASR 模型（含 VAD 与说话人分离）。

    Returns:
        FunASR 的 AutoModel 实例。
    """
    global _model
    if _model is None:
        _model = AutoModel(
            model=MODEL_NAME,
            vad_model="fsmn-vad",
            spk_model="cam++",
            device="cpu",
            # 启动时的版本检查要联网，离线环境只会白等，直接关掉
            disable_update=True,
        )
    return _model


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
        text = rich_transcription_postprocess(seg["sentence"]).strip()
        if text:
            lines.append(f"- [{seg['start'] / 1000:.1f}s] 说话人{seg['spk']}: {text}")

    if not lines:
        # 没有 VAD 分段时退回整段文本（极短音频或纯静音会遇到）
        text = rich_transcription_postprocess(first.get("text", "")).strip()
        if text:
            lines.append(f"- {text}")

    return "\n".join(lines) if lines else "[No speech detected]"


def main() -> None:
    """命令行入口：打印指定音频的转写结果。"""
    if len(sys.argv) != 2:
        sys.exit(f"用法: {Path(sys.argv[0]).name} <audio>")

    print(transcribe_markdown(Path(sys.argv[1])))
