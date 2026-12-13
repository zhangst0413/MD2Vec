# MD2Vec

文档 → Markdown → 语义分块 → 向量库，一条链路：

1. `doc2md`：常见格式（含 PDF、老 Office、图片、音视频、XMind）转 Markdown，基于 MarkItDown（含 OCR 插件）
2. `md2chunk`：用 [splitllm](https://pypi.org/project/splitllm/) 按语义切分 Markdown，输出带偏移的 JSON 分块
3. `chunk2vec`：把分块连同源文件/页码/偏移写入本地向量库 [Zvec](https://zvec.org/)，支持带定位信息的语义检索

所有 LLM 请求都关闭思考模式。

## 安装

需要 [uv](https://docs.astral.sh/uv/) 和 Python 3.13：

```bash
uv sync
export OPENCODE_GO_API_KEY=...
```

需要 LLM/向量的步骤才要密钥（音频转写不需要）；接口地址和对话模型在 `src/md2vec/llm.py` 里配置，向量模型在 `src/md2vec/chunk2vec/embeddings.py`。

## 用法

```bash
# 1) 文档 -> Markdown，默认输出到同目录的同名 .md
uv run doc2md tests/test_files/pdf/test.pdf
uv run doc2md tests/test_files/doc/test.doc
uv run doc2md tests/test_files/ppt/test.ppt out.md

# 只跑语音识别
uv run asr tests/test_files/audio/test.mp3

# 2) Markdown -> 语义块（JSON），默认输出同目录的 *.chunks.json
uv run md2chunk out.md
uv run md2chunk out.md -o chunks.json -m hy4-flash

# 3) 分块 -> 向量库（默认目录 ./zvec_data）
uv run chunk2vec index chunks.json
uv run chunk2vec index chunks.json -d my_db --replace

# 语义检索：返回文件名、页码、分块序号和原文偏移
uv run chunk2vec search "患者的血压和用药" -k 3
uv run chunk2vec search "blood pressure" -s report.md --json
uv run chunk2vec stats
```

也可以 `uv run python -m md2vec.<doc2md|md2chunk|chunk2vec> ...`。

## 支持范围（doc2md）

| 类别 | 处理方式 |
|---|---|
| MarkItDown 原生 | pdf、docx、pptx、xlsx、xls、csv、html/htm、xhtml、json/jsonl、xml/rss/atom、jpg/png、epub、zip、ipynb、msg、txt/md 等 |
| XMind | `.xmind`：解析包里的 `content.json`（XMind 2020+）或 `content.xml`（XMind 8），转成嵌套列表，保留备注/标签/链接 |
| 按内容识别（扩展名不在白名单） | docm、pptm、xlsm，以及任意 `text/*` 文本文件，交给 MarkItDown 的 magika 探测 |
| 图片补充 | bmp、tiff、tif、webp、gif：Pillow 转 PNG 后走图像描述管线 |
| 音视频补充 | flac、ogg、aac、opus、wma、avi、mov、mkv、webm、wmv、m4v（mp3/wav/m4a/mp4 同样）：ffmpeg 抽 16k 单声道 wav 后走本地 ASR |
| 老格式 | doc、ppt、odt、odp、ods、rtf：LibreOffice 转成 docx/pptx/xlsx 再解析 |

## 向量库存了什么

每个分块（对应 Zvec 里一条文档）都会写入：

| 字段 | 说明 |
|---|---|
| `source` / `source_file` | Markdown 原文完整路径 / 文件名（用于回溯到原始文件） |
| `chunk_index` | 分块序号（从 1 开始） |
| `start_offset` / `end_offset` | 分块在 Markdown 中的字符区间，可直接切片回原文 |
| `page_start` / `page_end` | 分块覆盖的页码（来自 doc2md 生成的 `## Page N`，非 PDF 为 0） |
| `title` | 分块内第一个标题，便于人工确认位置 |
| `text` | 分块原文 |

向量由 `qwen3-embedding-8b`（4096 维，走 OpenCode Go 网关）生成；检索结果统一换算成 **0~1 的相似度** 展示（越大越相似），按相似度从高到低排序。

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
├── md2chunk/       Markdown -> 语义块
│   ├── cli.py        命令行入口（-o 输出路径、-m 模型）
│   └── chunker.py    调用 splitllm 切分并导出 JSON
└── chunk2vec/      分块 -> 向量库
    ├── cli.py        index / search / stats 子命令
    ├── store.py      schema、写入、来源过滤与替换
    ├── search.py     向量检索与结果结构化
    ├── embeddings.py qwen3-embedding-8b 向量化（批量）
    └── metadata.py   页码/标题/偏移等定位信息
```

## 外部依赖

- **LibreOffice**：转换 doc/ppt/odt/odp/ods/rtf 需要，找不到时可用 `SOFFICE_BIN` 指定 soffice 路径。
- **ffmpeg / ffprobe**：音视频解码需要，可用 `FFMPEG_BIN` 指定 ffmpeg 路径。
- **FunASR 模型**：音频转写首次运行会下载约 900MB 到 `~/.cache/modelscope`，之后可离线使用。
- **Zvec**：进程内向量库，数据落在 `./zvec_data`（已加入 `.gitignore`）。

测试样例按格式放在 `tests/test_files/<格式>/` 下。
