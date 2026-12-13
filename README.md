# MD2Vec

把常见格式的文档（含 PDF、老 Office 格式、图片、音视频、XMind）转换成 Markdown，再把 Markdown 按语义切分成块。
基于 MarkItDown（含 OCR 插件）+ OpenAI 兼容接口 + splitllm，所有 LLM 请求都关闭思考模式。

## 安装

需要 [uv](https://docs.astral.sh/uv/) 和 Python 3.13：

```bash
uv sync
export OPENCODE_GO_API_KEY=...
```

需要 LLM 的步骤才要密钥（音频转写不需要）；接口地址和模型在 `src/md2vec/llm.py` 里配置。

## 用法

```bash
# 文档 -> Markdown，默认输出到同目录的同名 .md
uv run doc2md tests/test_files/pdf/test.pdf
uv run doc2md tests/test_files/doc/test.doc
uv run doc2md tests/test_files/ppt/test.ppt out.md

# 只跑语音识别
uv run asr tests/test_files/audio/test.mp3

# Markdown -> 语义块（JSON），默认输出同目录的 *.chunks.json
uv run md2chunk out.md
uv run md2chunk out.md -o chunks.json -m hy4-flash
```

也可以 `uv run python -m md2vec.doc2md <input> [output.md]`、`uv run python -m md2vec.md2chunk <input.md>`。

## 支持范围（doc2md）

| 类别 | 处理方式 |
|---|---|
| MarkItDown 原生 | pdf、docx、pptx、xlsx、xls、csv、html/htm、xhtml、json/jsonl、xml/rss/atom、jpg/png、epub、zip、ipynb、msg、txt/md 等 |
| XMind | `.xmind`：解析包里的 `content.json`（XMind 2020+）或 `content.xml`（XMind 8），转成嵌套列表，保留备注/标签/链接 |
| 按内容识别（扩展名不在白名单） | docm、pptm、xlsm，以及任意 `text/*` 文本文件，交给 MarkItDown 的 magika 探测 |
| 图片补充 | bmp、tiff、tif、webp、gif：Pillow 转 PNG 后走图像描述管线 |
| 音视频补充 | flac、ogg、aac、opus、wma、avi、mov、mkv、webm、wmv、m4v（mp3/wav/m4a/mp4 同样）：ffmpeg 抽 16k 单声道 wav 后走本地 ASR |
| 老格式 | doc、ppt、odt、odp、ods、rtf：LibreOffice 转成 docx/pptx/xlsx 再解析 |

## 模块划分

```
src/md2vec/
├── llm.py          共享的 OpenAI 兼容客户端（关闭思考模式）
├── doc2md/         文档 -> Markdown
│   ├── cli.py        命令行入口，按扩展名分派
│   ├── formats.py    支持的格式清单与后缀分组
│   ├── document.py   MarkItDown 转换与异常处理
│   ├── office.py     LibreOffice 老格式归一化
│   ├── media.py      图片转 PNG、音视频转 wav
│   ├── xmind.py      XMind 主题树转嵌套列表
│   ├── asr.py        FunASR 本地语音识别
│   └── tools.py      外部可执行文件定位
└── md2chunk/       Markdown -> 语义块
    ├── cli.py        命令行入口（-o 输出路径、-m 模型）
    └── chunker.py    调用 splitllm 切分并导出 JSON
```

## 外部依赖

- **LibreOffice**：转换 doc/ppt/odt/odp/ods/rtf 需要，找不到时可用 `SOFFICE_BIN` 指定 soffice 路径。
- **ffmpeg / ffprobe**：音视频解码需要，可用 `FFMPEG_BIN` 指定 ffmpeg 路径。
- **FunASR 模型**：音频转写首次运行会下载约 900MB 到 `~/.cache/modelscope`，之后可离线使用。

测试样例按格式放在 `tests/test_files/<格式>/` 下。
