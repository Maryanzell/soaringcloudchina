# -*- coding: utf-8 -*-
"""
升云地产 · 云端一府 推广海报 A（横版 · 暖霞金辉）
参考：用户提供的「一心纯湖湾 | 奢享繁华城」楼盘广告版式。
素材：assets/poster-1-hd.jpg（黄昏湖景 + 天际线 + 低密住区）
"""
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

BASE = r"C:\Users\huawei\Desktop\SRC\assets"
W, H = 1600, 1000
SRC = BASE + r"\poster-1-hd.jpg"
src = Image.open(SRC).convert("RGB")
SW, SH = src.size

# ---------- 取景：顶部留出约 46% 做天色 ----------
VY, VH = 80, 690          # 从原图第 80 行开始取 690 行（190:320 等比）
crop = src.crop((0, VY, SW, VY + VH)).resize((W, int(W * VH / SW)), Image.LANCZOS)
sky_h = crop.size[1]
canvas = Image.new("RGB", (W, H), (250, 234, 214))
canvas.paste(crop, (0, 0))

top_rgb = crop.getpixel((W // 2, 0))
mid_rgb = crop.getpixel((W // 2, 24))

# ---------- 天际线剪影（把建筑下方的树木/水面压成深色，形成参考图的"云树"带） ----------
y_sky_base = int(sky_h * 0.66)
fall = int(sky_h * 0.32)
grad = Image.new("L", (W, H), 0)
gd = ImageDraw.Draw(grad)
for y in range(y_sky_base, y_sky_base + fall):
    t = (y - y_sky_base) / fall
    gd.line([(0, y), (W, y)], fill=int(255 * min(1.0, t ** 1.35)))
veil = Image.new("RGB", (W, H), (16, 24, 44))
canvas = Image.composite(veil, canvas, grad.point(lambda v: int(v * 0.86)))

# 地平线处补一层暖雾，让"金色"透上来
haze = Image.new("RGBA", (W, H), (0, 0, 0, 0))
hd = ImageDraw.Draw(haze)
hc = int(sky_h * 0.80)
for y in range(int(sky_h * 0.45), hc):
    t = (y - sky_h * 0.45) / (hc - sky_h * 0.45)
    hd.line([(0, y), (W, y)], fill=(255, 214, 168, int(70 * (1 - t) ** 1.6)))
haze = haze.filter(ImageFilter.GaussianBlur(18))
canvas = Image.alpha_composite(canvas.convert("RGBA"), haze).convert("RGB")

# ---------- 水面：镜像倒影 + 横向水纹 + 蓝调 ----------
water_y = sky_h - 18
strip = canvas.crop((0, water_y - 300, W, water_y)).transpose(Image.FLIP_TOP_BOTTOM)
mirror_h = H - water_y
strip = strip.resize((W, mirror_h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(2.2))
mirror = Image.new("RGB", (W, mirror_h), (10, 26, 52))
mirror = Image.blend(strip, mirror, 0.42)
# 水面压暗渐变
wd = ImageDraw.Draw(mirror, "RGBA")
for y in range(mirror_h):
    t = y / mirror_h
    wd.line([(0, y), (W, y)], fill=(8, 18, 40, int(40 + 110 * t)))
# 水面顶部一道亮光
wd.line([(0, 2), (W, 2)], fill=(255, 236, 210, 150))
canvas.paste(mirror, (0, water_y))
canvas.paste(Image.new("RGB", (W, 3), (222, 206, 186)), (0, water_y - 1))

# 横向水纹（细横线让倒影"是水"）
rnd = random.Random(2026)
rib = Image.new("RGBA", (W, mirror_h), (0, 0, 0, 0))
rd = ImageDraw.Draw(rib)
y = 4
while y < mirror_h:
    alpha = int(10 + 26 * rnd.random() * (1 - y / mirror_h))
    x0 = rnd.randint(-60, W // 2)
    x1 = x0 + rnd.randint(160, 620)
    rd.line([(x0, y), (x1, y)], fill=(255, 244, 226, alpha), width=1)
    y += rnd.randint(4, 11)
rib = rib.filter(ImageFilter.GaussianBlur(0.6))
r2 = canvas.crop((0, water_y, W, H)).convert("RGBA")
r2 = Image.alpha_composite(r2, rib)
canvas.paste(r2.convert("RGB"), (0, water_y))

# ---------- 字体 ----------
import os
_FONT_MAP = {n.lower(): n for n in os.listdir(r"C:\Windows\Fonts")}
_FONT_DIR = r"C:\Windows\Fonts"

def F(name, size):
    real = _FONT_MAP.get(name.lower(), name)
    return ImageFont.truetype(os.path.join(_FONT_DIR, real), size)

f_big = F("STZHONGS.TTF", 106)
f_big_s = F("STSONG.TTF", 102)
f_sub = F("STZHONGS.TTF", 46)
f_en = F("georgia.ttf", 25)
f_wide = F("georgia.ttf", 21)
f_bar = F("STZHONGS.TTF", 48)
f_bar_en = F("simsun.ttc", 22)
f_bar_num = F("georgia.ttf", 38)
f_bar_unit = F("STSONG.TTF", 30)
f_small = F("simsun.ttc", 19)
f_kai = F("simkai.ttf", 24)

INK = (34, 36, 46)
INK2 = (58, 58, 66)
BRONZE = (96, 58, 26)
GOLD = (150, 104, 52)
GOLD_L = (216, 178, 120)

dr = ImageDraw.Draw(canvas)

def spaced(draw, xy, text, font, fill, track, anchor_center_x=None):
    widths = [draw.textlength(ch, font=font) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0]
    if anchor_center_x is not None:
        x = anchor_center_x - total / 2
    for ch, w in zip(text, widths):
        draw.text((x, xy[1]), ch, font=font, fill=fill)
        x += w + track
    return total

# ---------- 顶部地名（参考图第一行 B A O T U W A N G） ----------
spaced(dr, (0, 34), "S U Z H O U ·   Y U N D U A N", F("georgia.ttf", 19), (78, 74, 86), 6, anchor_center_x=W // 2)

# ---------- 主标题（右侧，避让太阳） ----------
# 小竖标
dr.rounded_rectangle([902, 196, 906, 296], radius=2, fill=BRONZE)
dr.text((922, 176), "升云地产 · 云端一府", font=F("STZHONGS.TTF", 28), fill=(74, 64, 58))
dr.text((922, 214), "Y U N D U A N  P A L A C E", font=F("georgia.ttf", 17), fill=(120, 104, 92))
# 大标题
t1 = "落霞满天"
t2 = "一院藏湖"
tx = 922
dr.text((tx + 3, 262 + 3), t1, font=f_big, fill=(255, 248, 236))   # 柔光衬底
dr.text((tx + 3, 388 + 3), t2, font=f_big, fill=(255, 248, 236))
dr.text((tx, 262), t1, font=f_big, fill=INK)
dr.text((tx, 388), t2, font=f_big, fill=INK)
# 竖线 + 金色落款
dr.rounded_rectangle([tx + 6, 300, tx + 10, 372], radius=2, fill=(176, 124, 60))
dr.text((tx + 26, 306), "湖", font=F("STZHONGS.TTF", 34), fill=BRONZE)
dr.text((tx + 70, 306), "岸", font=F("STZHONGS.TTF", 34), fill=BRONZE)
dr.text((tx + 114, 306), "低", font=F("STZHONGS.TTF", 34), fill=BRONZE)
dr.text((tx + 158, 306), "密", font=F("STZHONGS.TTF", 34), fill=BRONZE)
dr.text((tx + 202, 306), "纯", font=F("STZHONGS.TTF", 34), fill=BRONZE)
dr.text((tx + 246, 306), "住", font=F("STZHONGS.TTF", 34), fill=BRONZE)
dr.text((tx + 290, 306), "区", font=F("STZHONGS.TTF", 34), fill=BRONZE)

# 副标
dr.text((922, 528), "升云地产 · 云端一府", font=f_sub, fill=(52, 50, 56))
dr.text((922, 592), "YUNDUAN PALACE  ·  LAKESIDE MANOR", font=F("georgia.ttf", 24), fill=(96, 88, 88))

# ---------- 底部文案条 ----------
bar_y = 902
dr.rectangle([0, bar_y, W, H], fill=(22, 30, 50))
dr.rectangle([0, bar_y, W, bar_y + 2], fill=(150, 112, 62))
dr.text((78, bar_y + 26), "双湖暮色 · 湖湾低密新奢国宅", font=f_bar, fill=(248, 240, 226))
dr.text((80, bar_y + 84), "TWIN LAKES AT DUSK  ·  LOW-RISE LAKESIDE RESIDENCES", font=F("simsun.ttc", 17), fill=(196, 176, 146))
dr.line([(826, bar_y + 18), (826, H - 16)], fill=(96, 84, 66), width=1)
dr.text((858, bar_y + 24), "首期", font=F("STZHONGS.TTF", 30), fill=(226, 208, 176))
dr.text((932, bar_y + 14), "128", font=F("georgia.ttf", 54), fill=(250, 240, 220))
dr.text((1074, bar_y + 30), "—", font=F("georgia.ttf", 30), fill=(226, 208, 176))
dr.text((1102, bar_y + 14), "260", font=F("georgia.ttf", 54), fill=(250, 240, 220))
dr.text((1232, bar_y + 36), "㎡", font=F("STSONG.TTF", 34), fill=(226, 208, 176))
dr.text((1288, bar_y + 30), "湾岸低密", font=F("STZHONGS.TTF", 28), fill=(226, 208, 176))
dr.text((1288, bar_y + 66), "升云地产 · YUNDUAN", font=F("georgia.ttf", 15), fill=(150, 132, 108))

# ---------- 会员权益角标（上左） ----------
tag = Image.new("RGBA", (330, 64), (0, 0, 0, 0))
td = ImageDraw.Draw(tag)
td.rounded_rectangle([0, 0, 329, 63], radius=32, fill=(255, 255, 255, 46), outline=(255, 255, 255, 120), width=1)
td.text((26, 16), "云 际 虹 彩 汇 会员专享", font=F("STZHONGS.TTF", 24), fill=(255, 252, 246))
canvas.paste(tag, (64, 34), tag)

out = BASE + r"\yl-1.jpg"
canvas.save(out, quality=92, subsampling=1)
print("saved", out, canvas.size)
