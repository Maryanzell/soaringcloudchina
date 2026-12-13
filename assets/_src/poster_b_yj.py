# -*- coding: utf-8 -*-
"""升云地产 · 云锦院 推广海报 B（竖版 · 留白线条放射）v2"""
import os
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = r"C:\Users\huawei\Desktop\SRC\assets"
W, H = 1080, 1620
PAPER = (246, 245, 243)

_FONT_MAP = {n.lower(): n for n in os.listdir(r"C:\Windows\Fonts")}
_FONT_DIR = r"C:\Windows\Fonts"


def F(name, size):
    real = _FONT_MAP.get(name.lower(), name)
    return ImageFont.truetype(os.path.join(_FONT_DIR, real), size)


INK = (58, 58, 66)
GREY = (128, 126, 132)
GREY2 = (160, 158, 162)
GOLD = (132, 102, 62)

canvas = Image.new("RGB", (W, H), PAPER)
dr = ImageDraw.Draw(canvas)

# ---------- 顶部细线 ----------
for x0, x1 in [(0, 150), (470, 610), (930, 1080)]:
    dr.line([(x0, 26), (x1, 26)], fill=(206, 202, 196), width=1)

# ---------- 天际线（从高清图抠出剪影，染成彩霞渐变） ----------
def skyline(src_path, box, target_w, feather=1.6):
    im = Image.open(src_path).convert("RGB")
    crop = im.crop(box)
    w, h = crop.size
    crop = crop.resize((target_w, int(h * target_w / w)), Image.LANCZOS)
    a = np.asarray(crop.convert("L")).astype(np.float32) / 255.0
    alpha = np.clip((0.72 - a) / 0.34, 0, 1) ** 0.85
    hh, ww = alpha.shape
    yy, xx = np.mgrid[0:hh, 0:ww]
    t = xx / (ww - 1)
    # 彩霞渐变：左青紫 → 中粉 → 右金
    c1 = np.array([141, 170, 208], float)
    c2 = np.array([206, 178, 214], float)
    c3 = np.array([240, 196, 150], float)
    g = np.where(t[:, :, None] < 0.5,
                 c1 + (c2 - c1) * (t[:, :, None] / 0.5),
                 c2 + (c3 - c2) * ((t[:, :, None] - 0.5) / 0.5))
    g = g * (1 - 0.10 * (1 - yy[:, :, None] / (hh - 1)))       # 顶部略深
    base = np.asarray(crop).astype(float)
    lum = base.mean(axis=2, keepdims=True) / 255.0
    rgb = g * (0.72 + 0.45 * lum)                               # 保留楼体明暗
    rgb = np.clip(rgb, 0, 255)
    img = Image.fromarray(rgb.astype(np.uint8)).convert("RGBA")
    a_img = Image.fromarray((alpha * 255).astype(np.uint8))
    # 底部雾化，让建筑"长"进雾里
    fog = np.zeros_like(alpha)
    fz = int(hh * 0.62)
    fog[fz:, :] = np.linspace(0, 1, hh - fz)[:, None]
    alpha2 = alpha * (1 - fog)
    a_img = Image.fromarray((alpha2 * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(feather))
    img.putalpha(a_img)
    return img


sky = skyline(BASE + r"\poster-1-hd.jpg", (470, 150, 1180, 400), 760, feather=1.4)

# ---------- 中央"放射"（细线，从台地平线向天空散开） ----------
cx, cy = 540, 905
R = 430
rays = Image.new("RGBA", (W, H), (0, 0, 0, 0))
rd = ImageDraw.Draw(rays)
n = 168
for i in range(n):
    t = i / (n - 1)
    ang = math.radians(197 + 146 * t)
    x1 = cx + R * math.cos(ang)
    y1 = cy + R * math.sin(ang)
    a = int(16 + 30 * (1 - abs(t - 0.44)) * (0.55 + 0.45 * math.sin(i * 1.63) ** 2))
    rd.line([(cx, cy), (x1, y1)], fill=(92, 90, 96, max(9, a)), width=1)
rays = rays.filter(ImageFilter.GaussianBlur(0.6))
canvas = Image.alpha_composite(canvas.convert("RGBA"), rays).convert("RGB")

# ---------- 底部两座弧形台地 ----------
terra = Image.new("RGBA", (W, H), (0, 0, 0, 0))
td = ImageDraw.Draw(terra)
td.ellipse([-260, 1042, 1340, 1842], fill=(241, 239, 236, 255), outline=(227, 224, 219, 255), width=2)
td.ellipse([-90, 1188, 1170, 1943], fill=(249, 248, 246, 255), outline=(232, 229, 224, 255), width=2)
td.arc([610, 1252, 1510, 1852], 198, 332, fill=(214, 210, 204, 255), width=2)
td.arc([530, 1312, 1570, 1932], 204, 322, fill=(223, 219, 213, 255), width=1)
canvas = Image.alpha_composite(canvas.convert("RGBA"), terra).convert("RGB")

# ---------- 城市柔光 + 贴天际线 ----------
glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
gd = ImageDraw.Draw(glow)
gd.ellipse([cx - 330, cy - 380, cx + 330, cy - 40], fill=(128, 118, 158, 34))
glow = glow.filter(ImageFilter.GaussianBlur(48))
canvas = Image.alpha_composite(canvas.convert("RGBA"), glow).convert("RGB")

sky_y = cy - sky.size[1] + 10
canvas.paste(sky, (cx - sky.size[0] // 2, sky_y), sky)
dr = ImageDraw.Draw(canvas)

# ---------- 左侧竖排落款 ----------
col_x = 92
top_y = 118
dr.text((col_x, top_y), "府", font=F("STZHONGS.TTF", 40), fill=(96, 94, 98))
dr.line([(col_x + 20, top_y + 52), (col_x + 20, top_y + 74)], fill=(170, 166, 160), width=1)
y = top_y + 84
for ch in "湖岸低密纯住区":
    dr.text((col_x + 6, y), ch, font=F("STZHONGS.TTF", 23), fill=(118, 116, 120))
    dr.text((col_x + 4, y + 30), "∨", font=F("simsun.ttc", 14), fill=(200, 196, 190))
    y += 58

# ---------- 版面文字 ----------
dr.text((178, 104), "升云地产", font=F("STZHONGS.TTF", 40), fill=(70, 70, 76))
dr.text((180, 160), "Y U N D U A N   E S T A T E", font=F("georgia.ttf", 15), fill=(150, 146, 142))
dr.text((180, 192), "INHABITING AN IDEAL HOME", font=F("georgia.ttf", 13), fill=(176, 172, 168))

dr.text((886, 104), "ENJOY", font=F("georgia.ttf", 30), fill=(70, 70, 76))
dr.text((892, 146), "LIFE", font=F("georgia.ttf", 30), fill=(70, 70, 76))

dr.text((357, 958), "一城彩霞", font=F("STZHONGS.TTF", 64), fill=INK)
dr.text((357, 1052), "半部江南", font=F("STZHONGS.TTF", 64), fill=INK)
dr.text((362, 1150), "Y U N J I N   ·   Y A R D   S E R I E S", font=F("georgia.ttf", 18), fill=(150, 146, 142))
dr.line([(362, 1192), (718, 1192)], fill=(214, 210, 204), width=1)
dr.text((362, 1218), "云锦院｜城央低密墅作｜会员专享品鉴", font=F("STSONG.TTF", 29), fill=(96, 94, 98))
dr.text((362, 1266), "建面约 168 – 320 ㎡  ·  合院 / 叠墅", font=F("STSONG.TTF", 27), fill=(126, 122, 118))

# ---------- 页脚信息块 ----------
fy = 1438
dr.line([(0, fy), (W, fy)], fill=(214, 210, 204), width=1)
dr.line([(0, fy + 106), (W, fy + 106)], fill=(214, 210, 204), width=1)
dr.text((64, fy + 36), "Tel", font=F("georgia.ttf", 20), fill=(120, 116, 112))
dr.text((64, fy + 62), "021", font=F("georgia.ttf", 18), fill=(160, 156, 152))
dr.text((118, fy + 20), "400 820 1933", font=F("georgia.ttf", 58), fill=(52, 52, 58))
dr.line([(474, fy + 20), (474, fy + 86)], fill=(214, 210, 204), width=1)
dr.text((500, fy + 22), "苏州市工业园区星湖街 1888 号", font=F("STSONG.TTF", 25), fill=(96, 94, 98))
dr.text((500, fy + 60), "云锦院 · 湖畔会客厅", font=F("STSONG.TTF", 23), fill=(140, 136, 132))
dr.text((900, fy + 10), "SUZHOU", font=F("georgia.ttf", 14), fill=(160, 156, 152))
dr.text((900, fy + 32), "苏州 · 工业园区", font=F("STSONG.TTF", 17), fill=(152, 148, 144))
dr.text((900, fy + 58), "星湖街 1888 号", font=F("STSONG.TTF", 17), fill=(152, 148, 144))

dr.text((64, fy + 124), "云际虹彩汇会员专享 · 凭会员码至湖畔会客厅可预约样板间 · 本图为示意，不构成要约", font=F("STSONG.TTF", 20), fill=(146, 142, 138))
dr.text((64, fy + 156), "YUNDUAN ESTATE · SOARING CLOUD GROUP", font=F("georgia.ttf", 13), fill=(176, 172, 168))

out = BASE + r"\yl-2.jpg"
canvas.save(out, quality=92, subsampling=1)
print("saved", out, canvas.size)
