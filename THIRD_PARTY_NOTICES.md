# Third-party notices

本仓库的 `app.py` 等原创代码以 MIT 许可发布（见 `LICENSE`）。以下第三方内容不属于作者原创，按其各自许可提供：

## VitaThemeCreator / ThemeBUILDER

- [BrayLaf/VitaThemeCreator](https://github.com/BrayLaf/VitaThemeCreator) — MIT License（许可证原文见 `licenses/VitaThemeCreator-LICENSE.txt`）。
- [AntHJ/ThemeBUILDER](https://github.com/AntHJ/ThemeBUILDER) — VitaThemeCreator 所基于的逆向成果；其仓库未声明统一许可证，仅作署名参考。
- `assets/overlays/*.png`、`assets/colors/*.png`、`assets/static/*`、`assets/audio/default.at9`、`tools/at9tool.exe` 来自 VitaThemeCreator 的 `themebuilder-assets` / 发布包；`pngquant.exe` 来自 pngquant（GPL v3+）。
- 主题 XML 结构与图片尺寸规则参考了上述项目的实现与文档。

## 其他

- [Pillow](https://python-pillow.org/) — HPND License。
- [pngquant](https://github.com/kornelski/pngquant) — GPL v3+（`tools/pngquant.exe`）。
- [FFmpeg](https://ffmpeg.org/) — 本仓库**未收录** `ffmpeg.exe`，请自行准备并遵循其许可。

如果你再分发包含这些第三方素材/二进制的版本，请一并保留对应许可证与署名。
