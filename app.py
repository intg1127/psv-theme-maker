# -*- coding: utf-8 -*-
"""PSV 主题制作器 —— 选背景图/图标/音乐，一键生成 PS Vita 主题文件夹和 zip。

依赖：Pillow（图片处理）；tools/at9tool.exe（ATRAC9 编码，可选）；
      tools/ffmpeg.exe（mp3 转 wav，可选）。
输出结构严格按 PSV 自定义主题规范（theme.xml + PNG + bgm.at9）。
"""
import os
import re
import shutil
import struct
import subprocess
import sys
import threading
import traceback
import zipfile
from pathlib import Path

import tkinter as tk
from tkinter import font as tkfont
from tkinter import filedialog, messagebox, scrolledtext

from PIL import Image, ImageDraw, ImageFont

def _base_dir():
    """打包成 exe 后，资源在 PyInstaller 的解包目录（_MEIPASS）里；源码运行时在本文件旁边。"""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    return Path(__file__).resolve().parent


def _work_dir():
    """可写的工作目录（临时文件放这里）：exe 所在目录 / 源码所在目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


APP_DIR = _base_dir()
WORK_DIR = _work_dir()
ASSETS = APP_DIR / "assets"
TOOLS = APP_DIR / "tools"
DEFAULT_OUTPUT = WORK_DIR / "输出"

# 17 个系统图标槽位（文件名 icon_xxx.png）与 theme.xml 里的标签
ICON_SLOTS = [
    ("icon_web", "m_browser", "浏览器"),
    ("icon_trophies", "m_trophy", "奖杯"),
    ("icon_friends", "m_friend", "好友"),
    ("icon_messages", "m_message", "消息"),
    ("icon_party", "m_party", "派对"),
    ("icon_ps4link", "m_ps4Link", "PS4 遥控游玩"),
    ("icon_parental", "m_parental", "家长控制"),
    ("icon_music", "m_music", "音乐"),
    ("icon_videos", "m_video", "视频"),
    ("icon_ps3link", "m_ps3Link", "PS3 遥控游玩"),
    ("icon_cma", "m_hostCollabo", "内容管理助手"),
    ("icon_settings", "m_settings", "设置"),
    ("icon_calendar", "m_calendar", "日历"),
    ("icon_mail", "m_email", "邮件"),
    ("icon_near", "m_near", "NEAR"),
    ("icon_photos", "m_camera", "相册/相机"),
    ("icon_power", "m_power", "电源"),
]
ICON_FILES = {s[0] for s in ICON_SLOTS}
LOCALES = ["da", "de", "es", "fi", "fr", "it", "nl", "no", "pl", "pt", "ru", "sv"]

IMAGE_FILTERS = [("图片文件", "*.png *.jpg *.jpeg *.bmp *.webp *.gif *.tif *.tiff"),
                 ("所有文件", "*.*")]
AUDIO_FILTERS = [("音频文件", "*.mp3 *.wav *.at9 *.flac *.ogg *.m4a *.aac"),
                 ("所有文件", "*.*")]

# 31 种系统波纹眼色（m_waveType）——打开游戏文件夹等系统界面时显示的背景色。
# 颜色值来自 VitaThemeCreator 对 PSV 自带 31 种波纹色的采样（近似值）。
WAVE_COLORS = [
    (0, "蓝（默认）", "#1050e0"), (1, "浅蓝白", "#dbe4f7"), (2, "橙红", "#fb6a4a"),
    (3, "红", "#cf1228"), (4, "青蓝", "#0090b8"), (5, "深紫红", "#3d0020"),
    (6, "蓝紫", "#4060f5"), (7, "淡蓝", "#a8c8f0"), (8, "深蓝", "#081a40"),
    (9, "粉", "#f52aa0"), (10, "黄", "#f0cc20"), (11, "黑", "#000000"),
    (12, "紫", "#4a20b8"), (13, "深蓝紫", "#10188c"), (14, "橙", "#f5952a"),
    (15, "浅橙粉", "#f0a08c"), (16, "青绿", "#1ecca0"), (17, "青", "#12c8e0"),
    (18, "深紫", "#1a0040"), (19, "灰粉", "#d8b8bb"), (20, "深棕灰", "#4a4038"),
    (21, "紫（亮）", "#9020c8"), (22, "玫红", "#e82090"), (23, "灰白", "#e8e2e2"),
    (24, "淡紫", "#dcb0e6"), (25, "绿", "#3aa020"), (26, "青（亮）", "#10b8d8"),
    (27, "黄绿", "#b8c020"), (28, "暗绿", "#5a7050"), (29, "蓝灰", "#7292a0"),
    (30, "灰蓝", "#606c80"),
]


def wave_label(i):
    for idx, name, _hexv in WAVE_COLORS:
        if idx == i:
            return "%d · %s" % (idx, name)
    return str(i)

# --------------------------------------------------------------------------
# 配色 / 字体
# --------------------------------------------------------------------------
KLEIN = "#002FA7"        # 克莱因蓝
KLEIN_DARK = "#001F6B"
KLEIN_SOFT = "#4A6BC7"   # 提示文字用的浅一档蓝
KLEIN_LIGHT = "#EDF2FF"  # 浅蓝底（悬停、输入框）
WHITE = "#FFFFFF"
BORDER = "#BFD0F5"
FONT = "Microsoft YaHei UI"


# --------------------------------------------------------------------------
# 图像处理
# --------------------------------------------------------------------------
def open_image(path):
    """打开任意常见图片 -> RGB 图像；失败抛 ValueError。"""
    try:
        im = Image.open(path)
        im.load()
    except Exception as e:
        raise ValueError("打不开图片：%s\n%s" % (path, e))
    if im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info):
        im = im.convert("RGBA")
        bg = Image.new("RGB", im.size, (0, 0, 0))
        bg.paste(im, mask=im.getchannel("A"))
        im = bg
    else:
        im = im.convert("RGB")
    return im


def fit_cover(im, w, h):
    """等比缩放铺满 w x h，居中裁剪（不变形）。"""
    if im.width == 0 or im.height == 0:
        raise ValueError("图片尺寸异常")
    r = max(w / float(im.width), h / float(im.height))
    nw = max(w, int(round(im.width * r)))
    nh = max(h, int(round(im.height * r)))
    im2 = im.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - w) // 2
    top = (nh - h) // 2
    return im2.crop((left, top, left + w, top + h))


def save_png(im, path):
    """保存为 PSV 主题能识别的 8-bit 调色板 PNG（≤256 色）。

    PS Vita 的主题引擎不认 24-bit 真彩色 PNG（真彩色图会导致背景不显示、
    只剩系统蓝色壁纸）。原版 ThemeBUILDER 用 pngquant 把导出的 PNG 量化成
    调色板 PNG；这里同样做，pngquant 不可用时退回 Pillow 的 256 色量化。
    """
    path = Path(path)
    tmp = Path(str(path) + ".rgb.png")
    rgb = im.convert("RGB")
    rgb.save(tmp, "PNG")
    pq = TOOLS / "pngquant.exe"
    ok = False
    if pq.exists():
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
        try:
            r = subprocess.run([str(pq), "-f", "-o", str(path), str(tmp)],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, errors="replace", timeout=300, **kwargs)
            ok = (r.returncode == 0 and path.exists() and path.stat().st_size > 0)
        except Exception:
            ok = False
    if not ok:
        q = rgb.quantize(colors=256, method=Image.Quantize.MEDIANCUT,
                         dither=Image.Dither.FLOYDSTEINBERG)
        q.save(path, "PNG", optimize=True)
    try:
        tmp.unlink()
    except OSError:
        pass


def make_system_icon(slot, texture_im):
    """用一张底图 + 白色系统符号生成 128x128 图标。"""
    bg = fit_cover(texture_im, 128, 128).convert("RGBA")
    ov_path = ASSETS / "overlays" / (slot + ".png")
    if ov_path.exists():
        ov = Image.open(ov_path).convert("RGBA")
        if ov.size != (128, 128):
            ov = ov.resize((128, 128), Image.Resampling.LANCZOS)
        bg.alpha_composite(ov)
    return bg.convert("RGB")


def load_font(size):
    for name in ("msyh.ttc", "msyhbd.ttc", "simhei.ttf", "simsun.ttc"):
        p = Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / name
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size)
            except Exception:
                pass
    return ImageFont.load_default()


def make_thumbnail(page_images, theme_name, out_path):
    """226x128 缩略图：前 4 页拼图 + 底部主题名。"""
    W, H = 226, 128
    canvas = Image.new("RGB", (W, H), (0, 0, 0))
    for i in range(4):
        im = page_images[i] if i < len(page_images) and page_images[i] is not None else None
        if im is None:
            im = Image.new("RGB", (390, 208), (30, 30, 30))
        tile = fit_cover(im, W // 2, H // 2)
        x = (i % 2) * (W // 2)
        y = (i // 2) * (H // 2)
        canvas.paste(tile, (x, y))
    # 底部半透明黑带 + 主题名
    band_h = 22
    band = Image.new("RGBA", (W, band_h), (0, 0, 0, 150))
    base = canvas.convert("RGBA")
    base.alpha_composite(band, (0, H - band_h))
    d = ImageDraw.Draw(base)
    font = load_font(13)
    try:
        tw = d.textlength(theme_name, font=font)
    except Exception:
        tw = len(theme_name) * 8
    d.text((max(2, (W - tw) / 2), H - band_h + 3), theme_name, font=font, fill=(255, 255, 255, 255))
    save_png(base.convert("RGB"), out_path)


def make_preview(src_im, out_path):
    """480x272 预览图（用背景图等比铺满）。"""
    im = fit_cover(src_im, 480, 272)
    save_png(im, out_path)


# --------------------------------------------------------------------------
# 音频
# --------------------------------------------------------------------------
def validate_at9(path):
    try:
        with open(path, "rb") as f:
            b = f.read(152)
        if len(b) < 152:
            return False
        if b[0:4] != b"RIFF" or b[8:12] != b"WAVE" or b[12:16] != b"fmt ":
            return False
        if struct.unpack("<H", b[20:22])[0] != 0xFFFE:
            return False
        if struct.unpack("<H", b[22:24])[0] != 2:
            return False
        if struct.unpack("<I", b[24:28])[0] != 48000:
            return False
        if struct.unpack("<I", b[28:32])[0] != 18000:
            return False
        return True
    except Exception:
        return False


def _run(cmd, cwd=None):
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    try:
        r = subprocess.run(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, errors="replace", timeout=600, **kwargs)
    except FileNotFoundError:
        raise RuntimeError("找不到程序：%s" % cmd[0])
    except subprocess.TimeoutExpired:
        raise RuntimeError("程序运行超时：%s" % cmd[0])
    if r.returncode != 0:
        # at9tool 等程序出错时：真正的错误原因在最前面，后面是一大段用法说明
        out_lines = [l.strip() for l in (r.stdout or "").splitlines() if l.strip()]
        err_lines = [l.strip() for l in (r.stderr or "").splitlines() if l.strip()]
        head = " | ".join(out_lines[:3])[:400] if out_lines else ""
        tail = " | ".join(err_lines[:3])[:300] if err_lines else ""
        detail = "\n".join(x for x in (head, tail) if x)
        prog = Path(cmd[0]).name
        raise RuntimeError("命令失败（%s）：%s\n%s" % (r.returncode, prog, detail))
    return r


def convert_audio(src, out_at9, tmp_dir):
    """把 mp3 / wav / at9 转成 PSV 主题要求的 bgm.at9（ATRAC9 48kHz 144kbps 2ch）。

    除了已经是合法 .at9，其余一律先经 ffmpeg 标准化为 48kHz/16-bit PCM/立体声 wav，
    再交给 at9tool —— 避免 24-bit wav、44.1k、单声道等导致 at9tool 报错。
    """
    src = Path(src)
    ext = src.suffix.lower()
    if ext == ".at9":
        if not validate_at9(src):
            raise ValueError("这个 .at9 不是 PSV 主题要求的格式（48kHz/144kbps/2ch，带 loop）")
        shutil.copyfile(src, out_at9)
        return
    at9tool = TOOLS / "at9tool.exe"
    if not at9tool.exists():
        raise RuntimeError("缺少 tools/at9tool.exe")
    ffmpeg = TOOLS / "ffmpeg.exe"
    if not ffmpeg.exists():
        raise RuntimeError("缺少 tools/ffmpeg.exe，无法把 %s 转成 wav" % ext)
    wav = Path(tmp_dir) / "bgm_tmp.wav"
    _run([str(ffmpeg), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src),
          "-vn", "-ar", "48000", "-ac", "2", "-acodec", "pcm_s16le", str(wav)])
    _run([str(at9tool), "-e", "-br", "144", "-wholeloop", str(wav), str(out_at9)])


# --------------------------------------------------------------------------
# theme.xml
# --------------------------------------------------------------------------
def xml_escape(s):
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def build_theme_xml(name, creator, icon_blocks, with_bgm, wave_type=0):
    """生成 theme.xml 文本。icon_blocks: [(manifest_tag, filename)] 仅包含要替换的图标；
    不传则主题使用系统原图标。"""
    name_e = xml_escape(name)
    creator_e = xml_escape(creator)
    L = []
    a = L.append
    a('<?xml version="1.0" encoding="UTF-8"?>')
    a('<theme format-ver="01.00" package="0">')
    a('  <InfomationProperty>')
    a('    <m_contentVer>01.00</m_contentVer>')
    a('    <m_homePreviewFilePath>preview_page.png</m_homePreviewFilePath>')
    a('    <m_packageImageFilePath>preview_thumbnail.png</m_packageImageFilePath>')
    a('    <m_provider>')
    a('      <m_default>%s</m_default>' % creator_e)
    a('    </m_provider>')
    a('    <m_startPreviewFilePath>preview_lockscreen.png</m_startPreviewFilePath>')
    a('    <m_title>')
    a('      <m_default>%s</m_default>' % name_e)
    for loc in LOCALES:
        a('      <m_param locale="%s">%s</m_param>' % (loc, name_e))
    a('    </m_title>')
    a('  </InfomationProperty>')
    a('  <StartScreenProperty>')
    a('    <m_dateColor>ffffffff</m_dateColor>')
    a('    <m_dateLayout>0</m_dateLayout>')
    a('    <m_filePath>lockscreen.png</m_filePath>')
    a('    <m_notifyBgColor>ff000000</m_notifyBgColor>')
    a('    <m_notifyBorderColor>ffcccccc</m_notifyBorderColor>')
    a('    <m_notifyFontColor>ffffffff</m_notifyFontColor>')
    a('  </StartScreenProperty>')
    a('  <InfomationBarProperty>')
    a('    <m_barColor>ff000000</m_barColor>')
    a('    <m_indicatorColor>ffffffff</m_indicatorColor>')
    a('    <m_noticeFontColor>ffffffff</m_noticeFontColor>')
    a('    <m_noticeGlowColor>ffca0000</m_noticeGlowColor>')
    a('    <m_noNoticeFilePath>notices.png</m_noNoticeFilePath>')
    a('    <m_newNoticeFilePath>notice.png</m_newNoticeFilePath>')
    a('  </InfomationBarProperty>')
    a('  <HomeProperty>')
    a('    <m_bgParam>')
    for i in range(1, 11):
        a('      <BackgroundParam>')
        a('        <m_thumbnailFilePath>bg%dt.png</m_thumbnailFilePath>' % i)
        a('        <m_imageFilePath>bg%d.png</m_imageFilePath>' % i)
        a('        <m_waveType>%d</m_waveType>' % int(wave_type))
        a('        <m_fontColor>ffffffff</m_fontColor>')
        a('        <m_fontShadow>1</m_fontShadow>')
        a('      </BackgroundParam>')
    a('    </m_bgParam>')
    a('    <m_basePageFilePath>basePage.png</m_basePageFilePath>')
    a('    <m_curPageFilePath>curPage.png</m_curPageFilePath>')
    if with_bgm:
        a('    <m_bgmFilePath>bgm.at9</m_bgmFilePath>')
    for tag, fn in icon_blocks:
        a('    <%s>' % tag)
        a('      <m_iconFilePath>%s</m_iconFilePath>' % fn)
        a('    </%s>' % tag)
    a('  </HomeProperty>')
    a('</theme>')
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------
# 生成主题
# --------------------------------------------------------------------------
def safe_name(name):
    n = re.sub(r'[\\/:*?"<>|\r\n\t]', "_", name).strip().rstrip(".")
    return n or "我的主题"


class ThemeConfig:
    def __init__(self):
        self.name = "我的主题"
        self.creator = ""
        self.main_bg = None            # Path
        self.lock_bg = None            # Path 或 None（用主背景）
        self.page_bgs = [None] * 10    # Path 或 None（用主背景）
        self.icon_mode = "system"      # system | texture | custom
        self.icon_texture = None       # Path
        self.custom_icons = {}         # slot -> Path
        self.music = None              # Path 或 None
        self.wave_type = 0             # 0-30，文件夹/系统界面波纹背景色
        self.output_dir = str(DEFAULT_OUTPUT)


def build_theme(cfg, log=print):
    """按配置生成主题文件夹和 zip，返回 (folder, zippath)。"""
    name = cfg.name.strip() or "我的主题"
    if not cfg.main_bg:
        raise ValueError("请先选择主背景图")
    if not Path(cfg.main_bg).is_file():
        raise ValueError("主背景图文件不存在：%s" % cfg.main_bg)
    folder_name = safe_name(name)
    out_root = Path(cfg.output_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    folder = out_root / folder_name
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    tmp_dir = WORK_DIR / "_tmp"
    tmp_dir.mkdir(exist_ok=True)
    try:
        log("读取主背景图…")
        main_im = open_image(cfg.main_bg)
        lock_im = open_image(cfg.lock_bg) if cfg.lock_bg else main_im
        log("生成锁屏图 lockscreen.png")
        save_png(fit_cover(lock_im, 960, 512), folder / "lockscreen.png")

        log("生成 10 页主页背景…")
        page_ims = []
        for i in range(10):
            src = cfg.page_bgs[i] if cfg.page_bgs[i] else None
            im = open_image(src) if src else main_im
            page_ims.append(im)
            save_png(fit_cover(im, 960, 512), folder / ("bg%d.png" % (i + 1)))
            save_png(fit_cover(im, 360, 192), folder / ("bg%dt.png" % (i + 1)))

        log("复制系统默认通知图标 / 翻页点…")
        for src_name, dst_name in (("defaultNoNoticeIcon.png", "notices.png"),
                                   ("defaultNewNoticeIcon.png", "notice.png"),
                                   ("basePage.png", "basePage.png"),
                                   ("curPage.png", "curPage.png")):
            s = ASSETS / "static" / src_name
            if not s.exists():
                raise RuntimeError("缺少素材：%s" % s)
            shutil.copyfile(s, folder / dst_name)

        # 图标
        icon_blocks = []
        if cfg.icon_mode == "system":
            log("系统图标：保留系统原图标（不写入图标）")
        elif cfg.icon_mode == "texture":
            if not cfg.icon_texture or not Path(cfg.icon_texture).is_file():
                raise ValueError("请选择图标底图")
            log("用底图生成 17 个系统图标…")
            tex = open_image(cfg.icon_texture)
            for slot, tag, _ in ICON_SLOTS:
                save_png(make_system_icon(slot, tex), folder / (slot + ".png"))
                icon_blocks.append((tag, slot + ".png"))
        elif cfg.icon_mode == "custom":
            log("使用你上传的自定义系统图标…")
            for slot, tag, _ in ICON_SLOTS:
                p = cfg.custom_icons.get(slot)
                if not p:
                    continue
                if not Path(p).is_file():
                    raise ValueError("图标文件不存在：%s" % p)
                im = open_image(p)
                save_png(fit_cover(im, 128, 128), folder / (slot + ".png"))
                icon_blocks.append((tag, slot + ".png"))
        else:
            raise ValueError("未知图标模式")

        # 音乐
        with_bgm = False
        if cfg.music:
            if not Path(cfg.music).is_file():
                raise ValueError("音乐文件不存在：%s" % cfg.music)
            log("转换背景音乐 → bgm.at9（可能要一会儿）…")
            convert_audio(cfg.music, folder / "bgm.at9", tmp_dir)
            with_bgm = True
        else:
            log("背景音乐：不添加")

        log("生成预览图…")
        make_thumbnail(page_ims, name, folder / "preview_thumbnail.png")
        make_preview(lock_im, folder / "preview_lockscreen.png")
        make_preview(page_ims[0], folder / "preview_page.png")

        log("写入 theme.xml …")
        xml = build_theme_xml(name, cfg.creator, icon_blocks, with_bgm, cfg.wave_type)
        (folder / "theme.xml").write_text(xml, encoding="utf-8")

        log("打包 zip（放到「分享用压缩包」文件夹，不跟安装用文件夹混在一起）…")
        zip_root = out_root.parent / "分享用压缩包"
        zip_root.mkdir(parents=True, exist_ok=True)
        zip_path = zip_root / (folder_name + ".zip")
        if zip_path.exists():
            zip_path.unlink()
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for f in sorted(folder.iterdir()):
                if f.is_file():
                    z.write(f, arcname=folder_name + "/" + f.name)
        log("完成 ✓  文件夹：%s" % folder)
        log("        压缩包：%s" % zip_path)
        return folder, zip_path
    finally:
        try:
            shutil.rmtree(tmp_dir)
        except Exception:
            pass


# --------------------------------------------------------------------------
# 圆角按钮（Canvas 绘制）
# --------------------------------------------------------------------------
class RoundButton(tk.Canvas):
    def __init__(self, parent, text, command=None, kind="ghost", height=32, size=11,
                 bold=False, pad=20, width=None, bg=None):
        self._font = tkfont.Font(family=FONT, size=size, weight="bold" if bold else "normal")
        w = width if width else max(64, self._font.measure(text) + pad * 2)
        super().__init__(parent, width=w, height=height,
                         bg=bg or (parent["bg"] if parent["bg"] else WHITE),
                         highlightthickness=0, bd=0, cursor="hand2")
        self.command = command
        self.kind = kind
        self.enabled = True
        self.text = text
        self._bw, self._bh = w, height
        self._draw(False)
        self.bind("<Button-1>", self._click)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)

    def _round(self, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
               x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
               x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        self.create_polygon(pts, smooth=True, **kw)

    def _draw(self, hover):
        self.delete("all")
        if self.kind == "primary":
            fill = KLEIN_DARK if (hover and self.enabled) else (KLEIN if self.enabled else "#93A8DB")
            outline = fill
            fg = WHITE
        else:
            fill = KLEIN_LIGHT if (hover and self.enabled) else WHITE
            outline = KLEIN if self.enabled else BORDER
            fg = KLEIN if self.enabled else "#9FB2DF"
        self._round(1, 1, self._bw - 1, self._bh - 1, self._bh / 2.0, fill=fill, outline=outline, width=1)
        self.create_text(self._bw / 2.0, self._bh / 2.0, text=self.text, fill=fg, font=self._font)

    def _click(self, _e):
        if self.enabled and self.command:
            self.command()

    def _enter(self, _e):
        if self.enabled:
            self._draw(True)

    def _leave(self, _e):
        self._draw(False)

    def set_enabled(self, en):
        self.enabled = bool(en)
        self.configure(cursor="hand2" if en else "arrow")
        self._draw(False)


# --------------------------------------------------------------------------
# GUI
# --------------------------------------------------------------------------
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PSV 主题制作器")
        self.geometry("860x1000")
        self.minsize(840, 920)
        self.configure(bg=WHITE)
        try:
            self.tk.call("tk", "scaling", 1.25)
        except Exception:
            pass
        self.cfg = ThemeConfig()
        self.var_name = tk.StringVar(value="我的主题")
        self.var_creator = tk.StringVar(value="")
        self.var_main_bg = tk.StringVar(value="未选择")
        self.var_lock_on = tk.BooleanVar(value=False)
        self.var_lock_bg = tk.StringVar(value="未选择")
        self.var_pages_on = tk.BooleanVar(value=False)
        self.var_icon_mode = tk.StringVar(value="system")
        self.var_icon_tex = tk.StringVar(value="未选择")
        self.var_custom_icons = tk.StringVar(value="未设置")
        self.var_music = tk.StringVar(value="未选择")
        self.var_wave = tk.StringVar(value=wave_label(0))
        self.var_output = tk.StringVar(value=str(DEFAULT_OUTPUT))
        self.custom_icons = {}
        self.page_bgs = [None] * 10
        self._build_ui()

    # ---------- 小部件工厂 ----------
    def _label(self, parent, text, size=11, bold=False, fg=KLEIN, **kw):
        return tk.Label(parent, text=text, bg=WHITE, fg=fg, font=(FONT, size, "bold" if bold else "normal"), **kw)

    def _check(self, parent, text, var, cmd=None):
        return tk.Checkbutton(parent, text=text, variable=var, command=cmd,
                              bg=WHITE, fg=KLEIN, activebackground=WHITE, activeforeground=KLEIN,
                              selectcolor=WHITE, highlightthickness=0, bd=0, font=(FONT, 11),
                              cursor="hand2")

    def _radio(self, parent, text, value, var):
        return tk.Radiobutton(parent, text=text, value=value, variable=var,
                              bg=WHITE, fg=KLEIN, activebackground=WHITE, activeforeground=KLEIN,
                              selectcolor=WHITE, highlightthickness=0, bd=0, font=(FONT, 11),
                              cursor="hand2")

    def _entry(self, parent, textvariable=None, width=20):
        return tk.Entry(parent, textvariable=textvariable, width=width, bg=KLEIN_LIGHT, fg=KLEIN,
                        insertbackground=KLEIN, relief="flat", highlightthickness=1,
                        highlightbackground=BORDER, highlightcolor=KLEIN, font=(FONT, 12))

    def _card(self, parent, title):
        """白色卡片：左侧克莱因蓝竖条 + 标题。返回 (外框, 内容区)。"""
        wrap = tk.Frame(parent, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        head = tk.Frame(wrap, bg=WHITE)
        head.pack(fill="x", padx=14, pady=(10, 2))
        tk.Frame(head, bg=KLEIN, width=4, height=18).pack(side="left", padx=(0, 9))
        tk.Label(head, text=title, bg=WHITE, fg=KLEIN, font=(FONT, 13, "bold")).pack(side="left")
        body = tk.Frame(wrap, bg=WHITE)
        body.pack(fill="x", padx=14, pady=(2, 10))
        return wrap, body

    # ---------- 界面 ----------
    def _build_ui(self):
        # 顶部标题区
        head = tk.Frame(self, bg=WHITE)
        head.pack(fill="x", padx=18, pady=(14, 4))
        tk.Label(head, text="PSV 主题制作器", bg=WHITE, fg=KLEIN,
                 font=(FONT, 26, "bold")).pack(anchor="center")
        tk.Label(head, text="准备好背景图、图标和音乐，三步做出属于你的 PS Vita 主题",
                 bg=WHITE, fg=KLEIN_SOFT, font=(FONT, 10)).pack(anchor="center", pady=(2, 0))
        tk.Frame(self, bg=KLEIN, height=2).pack(fill="x", padx=18, pady=(8, 2))

        body = tk.Frame(self, bg=WHITE)
        body.pack(fill="both", expand=True, padx=18, pady=(0, 0))

        # 1 主题信息
        w1, b1 = self._card(body, "① 主题信息")
        w1.pack(fill="x", pady=(8, 0))
        b1.columnconfigure(1, weight=1)
        self._label(b1, "主题名称").grid(row=0, column=0, sticky="w", pady=2)
        self._entry(b1, self.var_name, width=30).grid(row=0, column=1, sticky="we", padx=(8, 18), pady=2)
        self._label(b1, "作者（可留空）").grid(row=0, column=2, sticky="w", pady=2)
        self._entry(b1, self.var_creator, width=16).grid(row=0, column=3, sticky="w", padx=(8, 0), pady=2)

        # 2 背景图
        w2, b2 = self._card(body, "② 背景图")
        w2.pack(fill="x", pady=(10, 0))
        r = tk.Frame(b2, bg=WHITE); r.pack(fill="x", pady=2)
        RoundButton(r, "选择主背景图", command=self.pick_main_bg).pack(side="left")
        self._label(r, " ", textvariable=self.var_main_bg, fg=KLEIN_SOFT).pack(side="left", padx=(10, 0))
        r = tk.Frame(b2, bg=WHITE); r.pack(fill="x", pady=(4, 0))
        self._check(r, "锁屏单独用另一张图", self.var_lock_on, self._toggle_lock).pack(side="left")
        RoundButton(r, "选择锁屏图", command=self.pick_lock_bg).pack(side="left", padx=(10, 0))
        self._label(r, "", textvariable=self.var_lock_bg, fg=KLEIN_SOFT).pack(side="left", padx=(10, 0))
        r = tk.Frame(b2, bg=WHITE); r.pack(fill="x", pady=(4, 0))
        self._check(r, "10 个主页分别设置背景（不勾选 = 全部用主背景）", self.var_pages_on, self._toggle_pages).pack(side="left")
        RoundButton(r, "逐页设置", command=self.pages_dialog).pack(side="left", padx=(10, 0))
        r = tk.Frame(b2, bg=WHITE); r.pack(fill="x", pady=(4, 0))
        self._label(r, "文件夹/系统波纹背景色").pack(side="left")
        self.wave_menu = tk.OptionMenu(r, self.var_wave, *[wave_label(w[0]) for w in WAVE_COLORS])
        self.wave_menu.configure(bg=WHITE, fg=KLEIN, activebackground=KLEIN_LIGHT, activeforeground=KLEIN,
                                 highlightthickness=1, highlightbackground=BORDER, highlightcolor=KLEIN,
                                 bd=0, relief="flat", font=(FONT, 11))
        self.wave_menu["menu"].configure(bg=WHITE, fg=KLEIN, activebackground=KLEIN_LIGHT, activeforeground=KLEIN,
                                         font=(FONT, 11), bd=0)
        self.wave_menu.pack(side="left", padx=(8, 0))
        self._label(r, "（打开游戏文件夹时的背景色，0=默认蓝，23=灰白）", size=10, fg=KLEIN_SOFT).pack(side="left", padx=(8, 0))

        # 3 图标
        w3, b3 = self._card(body, "③ 系统图标（17 个系统应用）")
        w3.pack(fill="x", pady=(10, 0))
        self._radio(b3, "使用系统原图标（不改动）", "system", self.var_icon_mode).pack(anchor="w", pady=1)
        r = tk.Frame(b3, bg=WHITE); r.pack(fill="x", pady=1)
        self._radio(r, "用一张图片做全部图标底图（自动叠加白色系统符号）", "texture", self.var_icon_mode).pack(side="left")
        RoundButton(r, "选择底图", command=self.pick_icon_texture).pack(side="left", padx=(6, 0))
        self._label(r, "", textvariable=self.var_icon_tex, fg=KLEIN_SOFT).pack(side="left", padx=(10, 0))
        r = tk.Frame(b3, bg=WHITE); r.pack(fill="x", pady=1)
        self._radio(r, "逐个上传 17 个图标（没选的保持系统原图标）", "custom", self.var_icon_mode).pack(side="left")
        RoundButton(r, "逐个设置", command=self.icons_dialog).pack(side="left", padx=(6, 0))
        self._label(r, "", textvariable=self.var_custom_icons, fg=KLEIN_SOFT).pack(side="left", padx=(10, 0))

        # 4 音乐
        w4, b4 = self._card(body, "④ 背景音乐（可不选）")
        w4.pack(fill="x", pady=(10, 0))
        r = tk.Frame(b4, bg=WHITE); r.pack(fill="x", pady=2)
        RoundButton(r, "选择音乐", command=self.pick_music).pack(side="left")
        RoundButton(r, "清除", command=self.clear_music).pack(side="left", padx=(8, 0))
        self._label(r, "", textvariable=self.var_music, fg=KLEIN_SOFT).pack(side="left", padx=(10, 0))
        self._label(b4, "支持 mp3 / wav / at9；不选就不添加背景音乐", size=10, fg=KLEIN_SOFT).pack(anchor="w", pady=(2, 0))

        # 5 输出
        w5, b5 = self._card(body, "⑤ 输出")
        w5.pack(fill="x", pady=(10, 0))
        r = tk.Frame(b5, bg=WHITE); r.pack(fill="x", pady=2)
        self._label(r, "输出文件夹").pack(side="left")
        self._entry(r, self.var_output, width=48).pack(side="left", padx=(8, 0))
        RoundButton(r, "浏览", command=self.pick_output).pack(side="left", padx=(8, 0))

        # 底部按钮
        rf = tk.Frame(self, bg=WHITE); rf.pack(fill="x", padx=18, pady=(12, 4))
        self.btn_go = RoundButton(rf, "生 成 主 题", command=self.on_generate, kind="primary",
                                  height=50, size=14, bold=True, pad=46, width=250)
        self.btn_go.pack(side="left")
        RoundButton(rf, "打开输出文件夹", command=self.open_output, height=42, size=11).pack(side="left", padx=(10, 0))

        # 日志
        logwrap = tk.Frame(self, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        logwrap.pack(fill="both", expand=True, padx=18, pady=(4, 14))
        self.logbox = tk.Text(logwrap, height=6, bg="#FAFCFF", fg=KLEIN, insertbackground=KLEIN,
                              relief="flat", bd=0, highlightthickness=0,
                              font=("Consolas", 10), wrap="word", state="disabled", padx=8, pady=6)
        self.logbox.pack(fill="both", expand=True)

    # ---------- 状态/回调 ----------
    def _toggle_lock(self):
        pass

    def _toggle_pages(self):
        pass

    def log(self, msg):
        self.logbox.configure(state="normal")
        self.logbox.insert("end", str(msg) + "\n")
        self.logbox.see("end")
        self.logbox.configure(state="disabled")
        self.update_idletasks()

    def pick_main_bg(self):
        p = filedialog.askopenfilename(title="选择主背景图", filetypes=IMAGE_FILTERS)
        if p:
            self.cfg.main_bg = p
            self.var_main_bg.set(Path(p).name)

    def pick_lock_bg(self):
        p = filedialog.askopenfilename(title="选择锁屏图", filetypes=IMAGE_FILTERS)
        if p:
            self.cfg.lock_bg = p
            self.var_lock_bg.set(Path(p).name)
            self.var_lock_on.set(True)

    def pages_dialog(self):
        d = tk.Toplevel(self)
        d.title("逐页背景设置")
        d.geometry("720x520")
        d.configure(bg=WHITE)
        d.transient(self)
        tk.Label(d, text="每页不选 = 使用主背景", bg=WHITE, fg=KLEIN_SOFT, font=(FONT, 9)).pack(anchor="w", padx=16, pady=(12, 4))
        for i in range(10):
            fr = tk.Frame(d, bg=WHITE); fr.pack(fill="x", padx=16, pady=3)
            self._label(fr, "第 %2d 页" % (i + 1), width=7, anchor="w").pack(side="left")
            v = tk.StringVar(value=Path(self.page_bgs[i]).name if self.page_bgs[i] else "（用主背景）")
            RoundButton(fr, "选择", command=lambda idx=i, vv=v: self._pick_page(idx, vv), height=30, size=10, pad=14).pack(side="left", padx=(6, 0))
            RoundButton(fr, "清除", command=lambda idx=i, vv=v: self._clear_page(idx, vv), height=30, size=10, pad=14).pack(side="left", padx=(6, 0))
            self._label(fr, "", textvariable=v, fg=KLEIN_SOFT).pack(side="left", padx=(10, 0))

    def _pick_page(self, idx, var):
        p = filedialog.askopenfilename(title="选择第 %d 页背景" % (idx + 1), filetypes=IMAGE_FILTERS)
        if p:
            self.page_bgs[idx] = p
            var.set(Path(p).name)

    def _clear_page(self, idx, var):
        self.page_bgs[idx] = None
        var.set("（用主背景）")

    def pick_icon_texture(self):
        p = filedialog.askopenfilename(title="选择图标底图", filetypes=IMAGE_FILTERS)
        if p:
            self.cfg.icon_texture = p
            self.var_icon_tex.set(Path(p).name)
            self.var_icon_mode.set("texture")

    def icons_dialog(self):
        d = tk.Toplevel(self)
        d.title("逐个设置 17 个系统图标")
        d.geometry("700x620")
        d.configure(bg=WHITE)
        d.transient(self)
        tk.Label(d, text="不选 = 保持系统原图标。选好的图片会等比裁成 128×128。",
                 bg=WHITE, fg=KLEIN_SOFT, font=(FONT, 9)).pack(anchor="w", padx=16, pady=(12, 4))
        canvas = tk.Canvas(d, bg=WHITE, highlightthickness=0)
        sb = tk.Scrollbar(d, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=WHITE)
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True, padx=(16, 0), pady=6)
        sb.pack(side="right", fill="y", pady=6)
        for slot, tag, zh in ICON_SLOTS:
            fr = tk.Frame(inner, bg=WHITE); fr.pack(fill="x", pady=2)
            self._label(fr, zh, width=13, anchor="w").pack(side="left")
            v = tk.StringVar(value=Path(self.custom_icons[slot]).name if slot in self.custom_icons else "（系统原图标）")
            self._label(fr, "", textvariable=v, fg=KLEIN_SOFT, width=20, anchor="w").pack(side="left")
            RoundButton(fr, "选择", command=lambda s=slot, vv=v: self._pick_icon(s, vv), height=28, size=10, pad=12).pack(side="left", padx=(4, 0))
            RoundButton(fr, "清除", command=lambda s=slot, vv=v: self._clear_icon(s, vv), height=28, size=10, pad=12).pack(side="left", padx=(4, 0))

    def _pick_icon(self, slot, var):
        p = filedialog.askopenfilename(title="选择图标", filetypes=IMAGE_FILTERS)
        if p:
            self.custom_icons[slot] = p
            var.set(Path(p).name)
            self.var_icon_mode.set("custom")
            self.var_custom_icons.set("已设置 %d / 17 个" % len(self.custom_icons))

    def _clear_icon(self, slot, var):
        self.custom_icons.pop(slot, None)
        var.set("（系统原图标）")
        self.var_custom_icons.set("已设置 %d / 17 个" % len(self.custom_icons))

    def pick_music(self):
        p = filedialog.askopenfilename(title="选择背景音乐", filetypes=AUDIO_FILTERS)
        if p:
            self.cfg.music = p
            self.var_music.set(Path(p).name)

    def clear_music(self):
        self.cfg.music = None
        self.var_music.set("未选择")

    def pick_output(self):
        p = filedialog.askdirectory(title="选择输出文件夹", initialdir=self.var_output.get())
        if p:
            self.var_output.set(p)

    def open_output(self):
        p = Path(self.var_output.get())
        p.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(p))
        except Exception:
            pass

    # ---------- 生成 ----------
    def on_generate(self):
        cfg = ThemeConfig()
        cfg.name = self.var_name.get().strip() or "我的主题"
        cfg.creator = self.var_creator.get().strip()
        cfg.main_bg = self.cfg.main_bg
        cfg.lock_bg = self.cfg.lock_bg if self.var_lock_on.get() else None
        cfg.page_bgs = self.page_bgs if self.var_pages_on.get() else [None] * 10
        try:
            cfg.wave_type = int(self.var_wave.get().split("·")[0].strip())
        except Exception:
            cfg.wave_type = 0
        cfg.icon_mode = self.var_icon_mode.get()
        cfg.icon_texture = self.cfg.icon_texture
        cfg.custom_icons = dict(self.custom_icons)
        cfg.music = self.cfg.music
        cfg.output_dir = self.var_output.get().strip() or str(DEFAULT_OUTPUT)
        if not cfg.main_bg:
            messagebox.showwarning("还没选背景图", "请先点「选择主背景图」选一张背景图。")
            return
        folder = Path(cfg.output_dir) / safe_name(cfg.name)
        if folder.exists():
            if not messagebox.askyesno("覆盖", "输出文件夹里已经有同名主题「%s」，要覆盖吗？" % folder.name):
                return
        self.btn_go.set_enabled(False)
        self.log("=" * 40)
        self.log("开始生成「%s」…" % cfg.name)

        def work():
            try:
                build_theme(cfg, log=lambda m: self.after(0, self.log, m))
                out_folder = Path(cfg.output_dir) / safe_name(cfg.name)
                out_zip = Path(cfg.output_dir).parent / "分享用压缩包" / (safe_name(cfg.name) + ".zip")
                self.after(0, lambda: messagebox.showinfo(
                    "完成",
                    "主题生成好了！\n\n✅ 安装用（就是这个）：\n%s\n\n📦 压缩包（仅供备份/分享，不用安装它）：\n%s\n\n安装步骤：\n1. 把 <主题名> 文件夹拷到 PSV 内存卡的 ux0:customtheme/\n2. 打开 Custom Themes Manager → 从文件夹安装\n3. 设置 → 主题与背景 → 主题 → 选它并应用" % (out_folder, out_zip)))
            except Exception as e:
                traceback.print_exc()
                msg = str(e)
                self.after(0, self.log, "失败：" + msg)
                self.after(0, lambda: messagebox.showerror("生成失败", msg))
            finally:
                self.after(0, self.btn_go.set_enabled, True)

        threading.Thread(target=work, daemon=True).start()


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
