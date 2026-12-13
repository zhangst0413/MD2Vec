# MD2Vec

把文档变成可检索的向量：**文件 → Markdown → 语义分块 → 向量库**，一条命令完成。

## 安装

```bash
uv add md2vec            # 或 uv add "md2vec[asr]" 额外支持音频转写
export OPENAI_API_KEY=...     # 任意 OpenAI 兼容服务的密钥
# 非官方服务再指定地址：
# export OPENAI_BASE_URL=https://your-service/v1
```

从源码开发用：`uv sync`（需要音频转写再加 `--extra asr`）。

模型名通过 `MD2VEC_CHAT_MODEL`（默认 `gpt-4o-mini`）和
`MD2VEC_EMBEDDING_MODEL`（默认 `text-embedding-3-small`）配置；
需要关闭思考模式时设 `MD2VEC_REASONING_EFFORT=none`。
与具体服务商绑定的配置只出现在 `tests/conftest.py`（默认 OpenCode Go）。

## 用法

```bash
uv run md2vec report.pdf                  # 默认写入 ./zvec_data
uv run md2vec scan.png -d my_db           # 指定向量库目录
```

```python
from md2vec import ingest_file, search_chunks

result = ingest_file("report.pdf")  # 转换 + 切分 + 入库
print(result.md_path, result.chunk_count)

for hit in search_chunks("患者血压", top_k=3):
    print(hit.similarity, hit.source_file, hit.page_start, hit.text[:60])
```

也可以分步执行：`doc2md`（文档转 Markdown）、`md2chunk`（切分）、`chunk2vec`（入库/检索）、`asr`（语音识别）。

## 支持格式

- **文档**：pdf、docx、doc、pptx、ppt、xlsx、xls、csv、odt/odp/ods、rtf、html、xml/rss、json、txt/md、epub、zip、ipynb、msg、xmind
- **图片**：jpg、png、bmp、tiff、webp、gif（走 LLM 描述）
- **音视频**：mp3、wav、m4a、flac、ogg、aac、opus、wma、mp4、avi、mov、mkv、webm、wmv、m4v
- 扩展名不认识的文件会按内容识别，能认出的文本类文件同样支持

## 检索结果带定位信息

每条命中都会返回 `source_file`（文件名）、`page_start/page_end`（页码）、
`chunk_index`、`start_offset/end_offset`（在 Markdown 中的字符区间）和原文，
可以直接回溯到原始文件位置。相似度是 **0~1**，越大越相似。

同一文件重复入库会覆盖旧分块，不会产生重复数据。

## 可选功能

以下功能不装也能正常使用其它格式，用到时缺失会提示下载地址：

| 能力 | 需要 | 下载 |
|---|---|---|
| `.doc`/`.ppt`/`.odt`/`.odp`/`.ods`/`.rtf` | LibreOffice | <https://www.libreoffice.org/download/> |
| 音视频 | ffmpeg | <https://ffmpeg.org/download.html> |
| 音频转写 | FunASR（`md2vec[asr]`） | <https://github.com/modelscope/FunASR> |

维护/实现细节见 [AGENTS.md](AGENTS.md)。
