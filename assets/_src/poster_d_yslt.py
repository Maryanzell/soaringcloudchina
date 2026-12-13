# -*- coding: utf-8 -*-
"""
升云地产 · 云上澜庭 推广海报 D（横版 · 蓝调湖湾）
参考：用户「一心纯湖湾 | 奢享繁华城」的构图（天际线 + 树带 + 水面 + 底部文案条），
主色改为升云主品牌蓝，用站内实景图 poster-4-hd（暮色城市 + 湖 + 山）做底。
"""
import os
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance

BASE = r"C:\Users\huawei\Desktop\SRC\assets"
W, H = 1600, 1000
BAR_Y = 880

_FONT_MAP = {n.lower(): n for n in os.listdir(r"C:\Windows\Fonts")}
_FONT_DIR = r"C:\Windows\Fonts"


def F(name, size):
    real = _FONT_MAP.get(name.lower(), name)
    return ImageFont.truetype(os.path.join(_FONT_DIR, real), size)


# ---------- 1. 底图：poster-4-hd → 16:10，裁掉左侧车流，压暗成暮色 ----------
src = Image.open(BASE + r"\poster-4-hd.jpg").convert("RGB")
crop = src.crop((150, 0, 1437, 766)).resize((W, int(W * 766 / 1287)), Image.LANCZOS)
canvas = Image.new("RGB", (W, H), (12, 22, 40))
canvas.paste(crop, (0, 0))

# 蓝调调色（夜色 / 湖湾）
overlay = Image.new("RGB", (W, H), (18, 40, 78))
canvas = Image.blend(canvas, overlay, 0.30)
canvas = ImageEnhance.Contrast(canvas).enhance(1.08)
canvas = ImageEnhance.Color(canvas).enhance(0.92)

# 顶部压暗（给标题留位置）
shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
sd = ImageDraw.Draw(shade)
for y in range(0, 320):
    a = int(150 * (1 - y / 320) ** 1.1)
    sd.line([(0, y), (W, y)], fill=(8, 18, 36, a))
canvas = Image.alpha_composite(canvas.convert("RGBA"), shade).convert("RGB")

# ---------- 2. 右侧湖面辉光（"纯湖湾"） ----------
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse([W * 0.42, H * 0.52, W * 1.0, H * 0.92], fill=(120, 190, 240, 40))
gd.ellipse([W * 0.52, H * 0.56, W * 0.98, H * 0.86], fill=(176, 224, 255, 34))
glow = glow.filter(ImageFilter.GaussianBlur(90))
canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")

# ---------- 3. 水上横向光带（参考图水面那道亮光） ----------
water_y = int(H * 0.72)
rib = Image.new("RGBA", (W, H - water_y), (0, 0, 0, 0))
rb = ImageDraw.Draw(rib)
r3 = random.Random(2026)
y = 6
while y < rib.size[1]:
    k = y / rib.size[1]
    a = int(14 + 34 * r3.random() * (1 - k))
    x0 = r3.randint(-100, W - 200)
    rb.line([(x0, y), (x0 + r3.randint(220, 900), y)], fill=(196, 230, 255, a), width=1)
    y += r3.randint(4, 11)
rib = rib.filter(ImageFilter.GaussianBlur(0.8))
top = canvas.crop((0, water_y, W, H)).convert("RGBA")
canvas.paste(Image.alpha_composite(top, rib).convert("RGB"), (0, water_y))

# ---------- 4. 左侧竖向水印（参考图的窄竖排"府"） ----------
dr = ImageDraw.Draw(canvas)
dr.line([(96, 250), (96, 300)], fill=(190, 214, 240, 255), width=1)
dr.text((82, 306), "府", font=F("STZHONGS.TTF", 38), fill=(226, 236, 248))
y = 360
for ch in "湖湾":
    dr.text((85, y), ch, font=F("STZHONGS.TTF", 24), fill=(200, 216, 236))
    y += 40

# ---------- 5. 文案 ----------
f_top = F("georgia.ttf", 19)
top_txt = "Y U N S H A N G  L A N T I N G  ·  S O A R I N G  C L O U D"
ws_ = [dr.textlength(c, font=f_top) for c in top_txt]
cx0 = (W - (sum(ws_) + 3 * (len(ws_) - 1))) / 2
for c_, w_ in zip(top_txt, ws_):
    dr.text((cx0, 40), c_, font=f_top, fill=(196, 214, 236))
    cx0 += w_ + 3

f_h1 = F("STZHONGS.TTF", 96)
g1, g2 = "一湖揽星河", "万家灯影阔"
w1 = sum(dr.textlength(c, font=f_h1) for c in g1)
w2 = sum(dr.textlength(c, font=f_h1) for c in g2)
gap = 56
x_start = (W - (w1 + w2 + gap)) / 2 + 20
shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
shd = ImageDraw.Draw(shadow)
x0 = x_start
for ch in g1 + "  " + g2:
    shd.text((x0, 128), ch, font=f_h1, fill=(4, 12, 26, 170))
    x0 += dr.textlength(ch, font=f_h1)
shadow = shadow.filter(ImageFilter.GaussianBlur(10))
canvas = Image.alpha_composite(canvas.convert("RGBA"), shadow).convert("RGB")
dr = ImageDraw.Draw(canvas)

x0 = x_start
for ch in g1:
    dr.text((x0, 120), ch, font=f_h1, fill=(250, 252, 255))
    x0 += dr.textlength(ch, font=f_h1)
dr.line([(x_start + w1 + gap / 2, 140), (x_start + w1 + gap / 2, 262)], fill=(196, 220, 246), width=1)
x0 = x_start + w1 + gap
for ch in g2:
    dr.text((x0, 120), ch, font=f_h1, fill=(250, 252, 255))
    x0 += dr.textlength(ch, font=f_h1)

f_sub = F("STZHONGS.TTF", 40)
s1 = "升云地产 · 云上澜庭"
dr.text(((W - dr.textlength(s1, font=f_sub)) / 2 + 20, 250), s1, font=f_sub, fill=(222, 233, 246))
s2 = "LAKESIDE · SKYLINE · LIGHT  —  Y U N S H A N G   L A N T I N G"
dr.text(((W - dr.textlength(s2, font=F("simsun.ttc", 18))) / 2 + 20, 310), s2, font=F("simsun.ttc", 18), fill=(176, 196, 222))

# 会员角标
tag = Image.new("RGBA", (364, 66), (0, 0, 0, 0))
tg = ImageDraw.Draw(tag)
tg.rounded_rectangle([0, 0, 363, 65], radius=33, fill=(255, 255, 255, 40), outline=(255, 255, 255, 120), width=1)
tg.text((30, 17), "云 际 虹 彩 汇 会员专享", font=F("STZHONGS.TTF", 24), fill=(240, 247, 255))
canvas.paste(tag, (56, 34), tag)

# ---------- 6. 底部文案条 ----------
dr.rectangle([0, BAR_Y, W, H], fill=(14, 28, 52))
dr.rectangle([0, BAR_Y, W, BAR_Y + 2], fill=(96, 154, 208))
dr.text((72, BAR_Y + 22), "双湖映星河 · 澜庭湾岸新奢住宅", font=F("STZHONGS.TTF", 44), fill=(244, 249, 255))
dr.text((74, BAR_Y + 82), "TWIN LAKES  ·  LAKESIDE NEW-LUXURY RESIDENCES", font=F("simsun.ttc", 17), fill=(168, 196, 226))
dr.line([(900, BAR_Y + 16), (900, H - 12)], fill=(74, 108, 148), width=1)
dr.text((930, BAR_Y + 20), "首期", font=F("STZHONGS.TTF", 28), fill=(206, 226, 246))
dr.text((994, BAR_Y + 10), "98", font=F("georgia.ttf", 52), fill=(248, 251, 255))
dr.text((1108, BAR_Y + 26), "—", font=F("georgia.ttf", 28), fill=(206, 226, 246))
dr.text((1140, BAR_Y + 10), "268", font=F("georgia.ttf", 52), fill=(248, 251, 255))
dr.text((1294, BAR_Y + 32), "㎡", font=F("STSONG.TTF", 32), fill=(206, 226, 246))
dr.text((1350, BAR_Y + 24), "湾岸低密", font=F("STZHONGS.TTF", 28), fill=(206, 226, 246))
dr.text((1350, BAR_Y + 62), "YUNSHANG LANTING", font=F("georgia.ttf", 15), fill=(140, 170, 204))

out = BASE + r"\yl-4.jpg"
canvas.save(out, quality=92, subsampling=1)
print("saved", out, canvas.size)
