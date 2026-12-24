# PSV 主题制作器（PS Vita Theme Maker）

> Windows 上的 PS Vita 自定义主题制作工具：选背景图、系统图标、BGM → 一键生成可直接安装的 PSV 主题文件夹 + 分享用 ZIP。

![界面预览](ui_preview.png)

## 功能特性

- **主题名称 / 作者** 自定义。
- **背景图**：必填一张主背景；可让锁屏单独用另一张图；也可给 10 个主页分别设置背景（自动等比铺满 + 居中裁切到 960×512，不拉伸变形）。
- **17 个系统图标** 三种方式：使用系统原图标（不写图标节点，推荐默认）／一张底图自动生成 17 个图标／逐个上传。
- **背景音乐**：支持 mp3 / wav / at9；用 ffmpeg 标准化为 48kHz PCM，再用 `at9tool` 编码成 ATRAC9 `.at9`。不选 BGM 时不写 `m_bgmFilePath`。
- **完整产出**：`theme.xml`、`lockscreen.png`、`bg1..bg10.png` 与缩略图 `bg1t..bg10t.png`、可选的 17 个图标、`bgm.at9`、通知/翻页点/预览图等。
- **输出分离**：安装用的主题文件夹放在 `输出\`；ZIP 分享包放在旁边的 `分享用压缩包\`。

## 使用

1. 需要 Windows + Python 3 + [Pillow](https://python-pillow.org/)（`python -m pip install pillow`）。
2. 双击 `启动.bat`，或 `python app.py`。
3. 填主题名称（作者可留空）→ 选主背景（必填）→ 按需设置锁屏/逐页背景 → 选图标方式 → 可选 BGM → 选输出文件夹 → 点「生成主题」。
4. 把 `输出\<主题名>\` 整个文件夹拷到 PSV 的 `ux0:customtheme\`；用卡里的 **Custom Themes Manager** 选择从文件夹安装，再到 设置 → 主题与背景 里选它应用。如果没立刻出现，完全重启一次。

> `启动.bat` 使用 PATH 中的 `pythonw`，需要先安装 Python 3 并勾选 “Add Python to PATH”（或用 `python app.py` 启动）。

## 输出结构

```text
输出文件夹\
  主题名\                       ← 整个文件夹拷到 ux0:customtheme/
    theme.xml
    lockscreen.png              960×512
    bg1.png ~ bg10.png          960×512
    bg1t.png ~ bg10t.png        360×192
    icon_*.png                  128×128（仅设置图标时生成）
    bgm.at9                     ATRAC9（仅加了音乐时生成）
    notices.png / notice.png
    basePage.png / curPage.png
    preview_page.png / preview_lockscreen.png   480×272
    preview_thumbnail.png                       226×128
分享用压缩包\主题名.zip         ← 仅供备份/分享，不用于安装
```

没有设置图标就不写图标节点、不生成 `icon_*.png`（PSV 会使用系统原图标，也是主题校验器建议的做法）；没有音乐同理不写 `m_bgmFilePath`。

## 目录结构

```text
app.py                    # 主程序（tkinter + Pillow）
test_build.py             # 构建/输出自检脚本
assets/                   # 图标叠加层、颜色表、静态页面素材、默认 at9
tools/
  at9tool.exe             # WAV → ATRAC9
  pngquant.exe            # PNG 调色板量化
  README.md               # 三个工具的来源与 ffmpeg 准备说明
启动.bat
THIRD_PARTY_NOTICES.md
licenses/VitaThemeCreator-LICENSE.txt
```

## 重要说明：本仓库不包含哪些东西

- **`tools/ffmpeg.exe` 未收录**（约 73 MB，超过 GitHub 单文件网页上传 25 MB 限制）。需要 BGM 转换时请把 Windows 版 `ffmpeg.exe` 放到 `tools\ffmpeg.exe`；没有它时仍可制作无 BGM 主题。详情见 [`tools/README.md`](tools/README.md)。
- 不包含作者的 `_build/`（PyInstaller 环境）、`_test/`、`_wave_test/`、`_ref/`（参考的上游源码/文档片段）以及 `输出/` 成品。需要 exe 请自行用 PyInstaller 打包，或使用作者在站点分享的压缩包。

## 已知限制

- 这一版界面不支持自定义时钟位置/颜色、顶部状态栏颜色、通知图标等（使用默认值）。
- 每张背景图均为“等比铺满 + 居中裁剪”到 960×512。
- 封面缩略图是前 4 页拼图 + 主题名；预览截图是背景图缩略版（不是带完整 Vita UI 的模拟图）。
- 主题文件格式来自社区对 PSV 自定义主题的逆向与经验；不同系统版本/插件环境可能有差异，安装前建议先备份，并以真机实际效果为准。

## AI 使用声明

- **爱犬（intg1127）** 提出工具需求、确定界面/输出规格、提供测试素材并实际试用。
- **DeepSeek Harness（AI 编程助手“小D”，基于 DeepSeek 模型）** 负责程序实现、界面布局、主题 XML/图片/音频处理逻辑、README 与调试。
- AI 生成内容可能含疏漏；使用中遇到问题欢迎反馈。

## 使用/参考的其他项目

- [BrayLaf/VitaThemeCreator](https://github.com/BrayLaf/VitaThemeCreator)（MIT）——主题结构、素材与工具来源；许可证原文见 [`licenses/VitaThemeCreator-LICENSE.txt`](licenses/VitaThemeCreator-LICENSE.txt)。
- [AntHJ/ThemeBUILDER](https://github.com/AntHJ/ThemeBUILDER)——VitaThemeCreator 所基于的早期逆向成果。
- `tools/at9tool.exe`、`pngquant.exe`、`assets/overlays/*`、`assets/static/*`、`assets/audio/default.at9` 来自上述项目发布包（详见 [`THIRD_PARTY_NOTICES.md`](THIRD_PARTY_NOTICES.md)）。
- [Pillow](https://python-pillow.org/)、[pngquant](https://github.com/kornelski/pngquant)、[FFmpeg](https://ffmpeg.org/)。
- 主题制作器由作者为 PSV 移植/折腾过程中的主题需求而做，与 Sony / PS Vita 官方无关。

## 许可

原创代码以 **MIT License** 发布，见 [`LICENSE`](LICENSE)。第三方素材/二进制归其作者，见第三方声明。
