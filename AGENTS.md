# AGENTS.md

给维护者 / AI 的实现笔记。使用者文档见 [README.md](README.md)。

## 项目结构

```
src/md2vec/
├── __init__.py     对外 API：ingest_file / search_chunks / main
├── pipeline.py     一键链路（转换 -> 切分 -> 入库），把 sys.exit 转成 Md2VecError
├── llm.py          通用 OpenAI 兼容客户端与模型配置（不绑定服务商）
├── hints.py        可选功能缺失提示（含下载地址）
├── doc2md/
│   ├── cli.py        按扩展名分派，main() 是 doc2md 命令入口
│   ├── formats.py    后缀清单与分支分组（FORMATS / AUDIO_VIDEO_SUFFIXES / IMAGE_CONVERT_SUFFIXES / LIBREOFFICE_TARGETS）
│   ├── document.py   MarkItDown 封装，异常统一转可读提示
│   ├── office.py     LibreOffice 归一化（doc/ppt/odt/odp/ods/rtf -> OOXML）
│   ├── media.py      图片转 PNG（Pillow）、音视频转 16k 单声道 wav（ffmpeg）
│   ├── xmind.py      .xmind 主题树 -> 嵌套 Markdown 列表
│   ├── asr.py        FunASR SenseVoiceSmall 本地转写（可选依赖，延迟导入）
│   └── tools.py      外部可执行文件定位（env var > PATH > 常见路径）
├── md2chunk/
│   ├── cli.py        md2chunk 命令（argparse：-o / -m）
│   └── chunker.py    splitllm 封装，导出 JSON（文件路径、字符偏移、原文）
└── chunk2vec/
    ├── cli.py        index / search / stats 子命令
    ├── store.py      schema、写入、--replace、统计
    ├── search.py     检索 + 相似度换算 + 结果结构
    ├── embeddings.py qwen3-embedding-8b 批量向量化
    └── metadata.py   页码/标题/偏移/id 生成
```

## 数据流

`文件 → (doc2md) → *.md → (md2chunk) → *.chunks.json → (chunk2vec) → Zvec`

Zvec 每个分块的标量字段：`source`、`source_file`、`chunk_index`、`start_offset`、
`end_offset`、`page_start`、`page_end`、`title`、`text`；向量字段 `embedding`
（VECTOR_FP32，HNSW + COSINE）。

## 关键实现决策

### doc2md

- **扩展名白名单不是硬门禁**：未知后缀照样交给 MarkItDown，由内置 magika 按内容猜
  类型，`.docm/.pptm/.xlsm`、`.xhtml`、任意 `text/*` 都靠这条路径（实测有效）。
- **LibreOffice 归一化**：
  - 必须带 `-env:UserInstallation=<临时 profile>`，否则本机已开着的 LibreOffice 会接管
    命令行、静默不转换（表现为"超时"）。
  - 先做文件头校验（OLE/ZIP/RTF/HTML 签名或可打印占比 > 90%），否则 LibreOffice 会把
    随机二进制当纯文本导入，产出满屏乱码。
  - 不看返回码，以产物文件是否存在为准（不同版本退出码不一致）。
  - 已知损失：`docx → doc → docx` 往返会丢 OMML 公式（LibreOffice 导出 Word 97 时不保留），
    非本项目的 bug。
- **音视频**：所有音视频统一 `ffmpeg -vn -ac 1 -ar 16000` 转 wav 再喂 ASR，避免各容器解码差异；
  `.mp4` 视频也走这条路。
- **ASR**：模型懒加载 + 进程内缓存，`disable_update=True` 避免启动联网检查；
  funasr 在无 `punc_model` 时每次 `generate()` 都会打 `[ERROR] Missing punc_model...`，
  属库的日志噪音（实际已回退 vad_segment，说话人标签正常）。加 `punc_model="ct-punc"`
  可消掉并补标点，但返回字段会从 `sentence` 变 `text`，且模型约 300MB。
- **XMind**：`.xmind` 是 zip，优先 `content.json`（2020+），退回 `content.xml`（XMind 8）；
  游离主题（`detached`）也会输出，避免丢内容。
- **可选依赖**：FunASR/torch 只在音频分支延迟导入；`hints.py` 统一缺失提示。

### md2chunk

- 短文档（`len(text) < splitllm.MIN_SPLIT_CHARS`，2000 字符）**不调用模型**，直接整块返回：
  splitllm 对短文档会拿到 `{"anchors": []}` 并抛"没有可定位的锚点"。
- 模型偶发返回不合法 JSON / 锚点定位失败时重试 1 次（`LLM_ATTEMPTS=2`）；
  `APIError` 不重试。

### chunk2vec

- 向量维度不硬编码：先批量取向量，再用 `len(vector)` 建库；已有集合维度不一致时明确报错。
- 批量嵌入按 32 条切批（`EMBED_BATCH_SIZE`）。
- **score 语义**：zvec COSINE 返回的是**距离**（越小越相似），对外统一换算成
  `similarity = clamp(1 - distance, 0, 1)` 并按降序返回。
- `doc_id = sha1(source + chunk_index)` 前 16 位，重复索引覆盖同一块；
  `--replace` 用 `delete_by_filter("source = '…'")` 清同源旧块。
- filter 里的单引号/反斜杠需要转义：`'` → `\'`（已实测 zvec 支持反斜杠转义，双写单引号会报语法错）。
- 页码靠重新读取 md 原文、解析 `^#{1,6} Page (\d+)$` 标题偏移还原；原文找不到时打 warning、
  页码写 0，偏移仍可用。
- zvec API 注意点：`stats` / `schema` 是**属性**不是方法；写入返回的 `Status` 用
  `status.ok()` / `.message()`（方法）；同一进程内想换进程使用同一目录必须先 `collection.close()`
  （否则 `Can't lock read-write collection`）。

### pipeline

- 各模块是 CLI 优先写法（失败 `sys.exit(提示)`），`pipeline._run_step()` 统一捕获转成
  `Md2VecError`，保证库调用方拿到异常而不是进程退出。

## 常用命令

```bash
uv sync --extra asr                  # 含音频转写；纯文档功能用 uv sync 即可
uv build                             # 构建 wheel/sdist（dist/ 已 gitignore）
uv tool run ruff format src tests
uv tool run ruff check src tests
uv tool run ty check src
uv run pytest tests                  # 端到端冒烟测试（需 OPENCODE_GO_API_KEY）

# 冒烟测试
uv run md2vec tests/test_files/docx/test.docx -d /tmp/db
uv run md2vec tests/test_files/pdf/MEDRPT-2024-PAT-3847_medical_report_scan.pdf -d /tmp/db
uv run chunk2vec search "血压" -k 3 -d /tmp/db
```

## 已知限制 / 待办

- `.doc` 里的公式在 LibreOffice 往返中丢失（见上）。
- XMind 里嵌入的图片不解析（只保留文字/链接）。
- 不支持 URL 输入（YouTube/Wikipedia/网页），MarkItDown 本身支持 `convert_uri`。
- 扩展名写错的音频（内容像 mp3 但后缀不认识）会落到 MarkItDown 的 Google 转写而不是本地 ASR。
- MarkItDown 内置不支持的 `.flv/.heif` 仍未支持（可分别用 ffmpeg / pillow-heif 补）。
- `.eml` 只作为纯文本透传，没有结构化解析。

## 环境与配置

Python 3.13 + uv（`uv.lock` 已锁定；torch 走 pytorch-cpu 源）。

核心代码只认通用配置，不绑定服务商：

| 环境变量 | 必需 | 说明 |
|---|---|---|
| `OPENAI_API_KEY` | 是 | 任意 OpenAI 兼容服务的密钥 |
| `OPENAI_BASE_URL` | 否 | 兼容 `/v1` 的地址；不设用官方地址 |
| `MD2VEC_CHAT_MODEL` | 否 | 对话/多模态模型，默认 `gpt-4o-mini` |
| `MD2VEC_EMBEDDING_MODEL` | 否 | 向量模型，默认 `text-embedding-3-small` |
| `MD2VEC_REASONING_EFFORT` | 否 | 设置后每个 chat 请求都带上，如 `none` 关闭思考 |
| `MD2VEC_HEADERS` | 否 | JSON 对象，附加默认请求头 |

开发/测试默认走 OpenCode Go：地址、模型名（`hy4-flash`、`qwen3-embedding-8b`）和
必需的 `x-opencode-session` 头都只写在 `tests/conftest.py` 里，可用
`MD2VEC_TEST_BASE_URL` / `MD2VEC_TEST_CHAT_MODEL` / `MD2VEC_TEST_EMBEDDING_MODEL`
覆盖到其它服务。没设 `OPENCODE_GO_API_KEY` 时测试自动跳过。

测试样例：`tests/test_files/<格式>/`。
