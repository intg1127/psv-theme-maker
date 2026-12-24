# tools/

本目录保留主题生成所需的小型命令行工具：

| 文件 | 用途 | 来源 / 许可 |
|---|---|---|
| `at9tool.exe` | 把 WAV 编码为 ATRAC9 `.at9` | 原样来自 VitaThemeCreator / ThemeBUILDER 项目自带工具，版权归原作者 |
| `pngquant.exe` | 把导出的 PNG 量化成 PSV 主题常用的调色板 PNG | [pngquant](https://github.com/kornelski/pngquant)，GPL v3+ |
| `ffmpeg.exe`（未收录） | 把 mp3 等转成 48kHz/16-bit PCM WAV | [FFmpeg](https://ffmpeg.org/)；文件约 73 MB，超过 GitHub 单文件网页上传上限，请自行准备 |

没有 `ffmpeg.exe` 时仍可使用主题制作器，只是不能转换/添加 BGM。需要音乐时，把 Windows 版 `ffmpeg.exe` 放到本目录（`app.py` 期望路径为 `tools/ffmpeg.exe`）。
