# -*- coding: utf-8 -*-
"""测试 build_theme：生成一张渐变背景图 + 一段音调 wav，构建主题并校验输出。"""
import os, sys, shutil, math, struct, wave
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageDraw
import app as maker

ROOT = Path(__file__).resolve().parent
TEST = ROOT / "_test"
if TEST.exists():
    shutil.rmtree(TEST)
TEST.mkdir()

# 测试背景（1600x900 渐变 + 文字）
bg = Image.new("RGB", (1600, 900))
px = bg.load()
for y in range(900):
    for x in range(1600):
        px[x, y] = (int(40 + 120 * x / 1600), int(60 + 80 * y / 900), int(160 - 80 * x / 1600))
d = ImageDraw.Draw(bg)
d.rectangle([500, 360, 1100, 540], outline=(255, 255, 255), width=8)
font = maker.load_font(64)
d.text((560, 400), "测试背景 Test", font=font, fill=(255, 255, 255))
bg.save(TEST / "bg.jpg", quality=92)

# 测试图标底图
tex = Image.new("RGB", (512, 512), (220, 90, 120))
d = ImageDraw.Draw(tex)
d.ellipse([60, 60, 452, 452], fill=(255, 200, 120))
tex.save(TEST / "texture.png")

# 测试音乐（4 秒 440Hz 立体声 wav）
wav = TEST / "music.wav"
with wave.open(str(wav), "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(44100)
    fr = bytearray()
    for i in range(44100 * 4):
        v = int(9000 * math.sin(2 * math.pi * 440 * i / 44100))
        fr += struct.pack("<hh", v, v)
    w.writeframes(bytes(fr))

cfg = maker.ThemeConfig()
cfg.name = "测试主题"
cfg.creator = "小D"
cfg.main_bg = str(TEST / "bg.jpg")
cfg.icon_mode = "texture"
cfg.icon_texture = str(TEST / "texture.png")
cfg.music = str(wav)
cfg.output_dir = str(TEST / "out")
folder, zpath = maker.build_theme(cfg, log=lambda m: print("[log]", m))
print("folder:", folder)
print("zip:", zpath)
files = sorted(p.name for p in Path(folder).iterdir())
print("files:", files)
from PIL import Image as I
for name in ("lockscreen.png", "bg1.png", "bg1t.png", "bg10.png", "preview_thumbnail.png", "preview_page.png", "preview_lockscreen.png", "icon_web.png", "icon_power.png", "notices.png", "notice.png", "basePage.png", "curPage.png"):
    im = I.open(Path(folder) / name)
    print("  %-24s %s %s" % (name, im.size, im.mode))
print("bgm.at9 valid:", maker.validate_at9(Path(folder) / "bgm.at9"), "size", (Path(folder) / "bgm.at9").stat().st_size)
print("zip size:", Path(zpath).stat().st_size)
import zipfile
with zipfile.ZipFile(zpath) as z:
    names = z.namelist()
    print("zip entries:", len(names), names[:3], "...")
    zz = z.read("测试主题/theme.xml").decode("utf-8")
print(zz[:1500])
print("...")
print(zz[-900:])
