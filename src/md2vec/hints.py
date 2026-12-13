"""可选功能缺失时的提示文案（含下载/安装地址），供各处复用。"""

LIBREOFFICE_HINT = """需要 LibreOffice 的 soffice 来转换 .doc/.ppt/.odt/.odp/.ods/.rtf（可选功能）。
下载安装: https://www.libreoffice.org/download/
  Windows: winget install TheDocumentFoundation.LibreOffice
  macOS:   brew install --cask libreoffice
  Linux:   sudo apt install libreoffice
也可以用环境变量 SOFFICE_BIN 指定 soffice 路径。"""

FFMPEG_HINT = """需要 ffmpeg 来转换音视频（mp3/flac/ogg/avi/mp4 等，可选功能）。
下载安装: https://ffmpeg.org/download.html
  Windows: winget install Gyan.FFmpeg
  macOS:   brew install ffmpeg
  Linux:   sudo apt install ffmpeg
也可以用环境变量 FFMPEG_BIN 指定 ffmpeg 路径。"""

ASR_HINT = """音频转写需要 FunASR，当前环境没有安装这个可选依赖。
安装: pip install "md2vec[asr]"（项目内可用 uv sync --extra asr）
项目地址: https://github.com/modelscope/FunASR
原始错误: {error}"""
