# -*- coding: utf-8 -*-
"""
升云地产 · 云阶公馆 推广海报 E（竖版 1080x1620 · 留白线条风）v8
参考：用户第二张参考图（白底 + 放射细线 + 城市剪影 + 弧形台地 + 底栏电话/地址）
"""
import os
import math
import random
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = r"C:\Users\huawei\Desktop\SRC\assets"
W, H = 1080, 1620
_FONT_MAP = {n.lower(): n for n in os.listdir(r"C:\Windows\Fonts")}
_FONT_DIR = r"C:\Windows\Fonts"


def F(name, size):
    real = _FONT_MAP.get(name.lower(), name)
    return ImageFont.truetype(os.path.join(_FONT_DIR, real), size)


PAPER = (248, 247, 244)
INK = (44, 48, 54)
GREY = (150, 152, 156)
LGREY = (212, 211, 208)

base = Image.new("RGB", (W, H), PAPER)

# ---------- 1. 弧形台地（先铺，后画线才不会被盖住） ----------
dune = Image.new("L", (W, H), 0)
dd = ImageDraw.Draw(dune)
dd.ellipse([-260, 1200, W + 260, 2400], fill=255)
band = Image.new("RGB", (W, H), (241, 240, 237))
base = Image.composite(band, base, dune)
dr = ImageDraw.Draw(base)
dr.arc([-260, 1200, W + 260, 2400], 180, 360, fill=(228, 227, 224), width=2)

dune2 = Image.new("L", (W, H), 0)
ImageDraw.Draw(dune2).ellipse([-620, 1330, W + 620, 2600], fill=255)
base = Image.composite(Image.new("RGB", (W, H), (246, 245, 242)), base, dune2)
dr = ImageDraw.Draw(base)
dr.arc([-620, 1330, W + 620, 2600], 180, 360, fill=(230, 229, 226), width=2)

shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(shadow).ellipse([-300, 1215, W + 300, 1500], fill=(196, 194, 188, 90))
base = Image.alpha_composite(base.convert("RGBA"), shadow.filter(ImageFilter.GaussianBlur(28))).convert("RGB")
dr = ImageDraw.Draw(base)

# ---------- 2. 放射细线 + 地平线 ----------
cx, cy = W / 2, 838
R0, R1 = 120, 452
for i in range(150):
    th = math.radians(180 + i * (180 / 149.0))
    x0, y0 = cx + R0 * math.cos(th), cy + R0 * math.sin(th)
    x1, y1 = cx + R1 * math.cos(th), cy + R1 * math.sin(th)
    if y1 > cy - 4:
        continue
    k = i / 149.0
    edge = min(k, 1 - k)
    g = 168 + int(40 * (1 - edge))
    dr.line([(x0, y0), (x1, y1)], fill=(g, g + 2, g + 6), width=1)
dr.line([(cx - R1 - 30, cy), (cx + R1 + 30, cy)], fill=(206, 206, 204), width=1)

# ---------- 3. 城市剪影 ----------
cw, ch = 700, 210
city = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
cd = ImageDraw.Draw(city)
rc = random.Random(7712)
cols = [(186, 158, 198), (168, 180, 212), (206, 176, 170), (178, 198, 204), (198, 188, 162)]
x = 0
while x < cw:
    w0 = rc.randint(14, 46)
    h0 = max(24, min(196, int(rc.gauss(104, 48)) + 34))
    top = ch - h0
    col = cols[rc.randrange(len(cols))] + (rc.randint(150, 225),)
    cd.rectangle([x, top, x + w0, ch], fill=col)
    if h0 > 130 and rc.random() < 0.55:
        cd.rectangle([x + w0 * 0.28, top - rc.randint(12, 42), x + w0 * 0.72, top], fill=col)
    if rc.random() < 0.18:
        ax = x + w0 / 2
        cd.line([(ax, top - 34), (ax, top)], fill=col, width=1)
    x += w0 + rc.randint(-4, 8)
win = ImageDraw.Draw(city)
for _ in range(1400):
    xx_, yy_ = rc.randrange(cw), rc.randrange(ch)
    if city.getpixel((xx_, yy_))[3] > 40:
        win.point((xx_, yy_), fill=(255, 255, 255, rc.randint(40, 130)))

alfa = city.split()[3]
fade = Image.new("L", (cw, ch), 0)
fd = ImageDraw.Draw(fade)
for y in range(ch):
    t = y / (ch - 1)
    up = min(1.0, t / 0.42) ** 1.1
    down = 1.0 if t < 0.62 else max(0.0, 1 - (t - 0.62) / 0.38) ** 0.85
    fd.line([(0, y), (cw, y)], fill=int(255 * up * down))
city.putalpha(Image.composite(alfa, Image.new("L", (cw, ch), 0), fade))
city = city.filter(ImageFilter.GaussianBlur(1.0))
base.paste(city, (int(cx - cw / 2), int(cy - ch + 4)), city)
dr = ImageDraw.Draw(base)

# 地平线上的水面高光
hl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
ImageDraw.Draw(hl).ellipse([cx - 330, cy - 26, cx + 330, cy + 46], fill=(255, 255, 255, 150))
base = Image.alpha_composite(base.convert("RGBA"), hl.filter(ImageFilter.GaussianBlur(18))).convert("RGB")
dr = ImageDraw.Draw(base)

# ---------- 4. 页眉 ----------
dr.line([(64, 56), (250, 56)], fill=LGREY, width=1)
dr.line([(W - 250, 56), (W - 64, 56)], fill=LGREY, width=1)
dr.text((64, 76), "升云地产", font=F("STZHONGS.TTF", 40), fill=INK)
dr.text((296, 82), "府", font=F("STZHONGS.TTF", 34), fill=(158, 60, 48))
dr.text((66, 134), "Y U N D U A N   E S T A T E", font=F("georgia.ttf", 12), fill=GREY)
dr.text((66, 156), "INHABITING AN IDEAL HOME", font=F("georgia.ttf", 11), fill=(190, 192, 194))
dr.text((W - 206, 76), "ENJOY", font=F("georgia.ttf", 22), fill=(96, 100, 106))
dr.text((W - 164, 110), "LIFE", font=F("georgia.ttf", 22), fill=(96, 100, 106))

# 左侧竖排（放在放射线外）
dr.line([(104, 236), (104, 262)], fill=GREY, width=1)
dr.text((87, 270), "府", font=F("STZHONGS.TTF", 30), fill=(122, 124, 130))
y = 324
for ch_ in "城央望族门第":
    dr.text((89, y), ch_, font=F("STZHONGS.TTF", 20), fill=(152, 154, 160))
    dr.line([(96, y + 30), (104, y + 38)], fill=(192, 193, 196), width=1)
    dr.line([(104, y + 38), (112, y + 30)], fill=(192, 193, 196), width=1)
    y += 52

# 右上会员角标
tag_w = 300
tx, ty = W - 64 - tag_w, 178
dr.rounded_rectangle([tx, ty, tx + tag_w, ty + 52], radius=26, outline=(198, 199, 202), width=1)
dr.text((tx + 28, ty + 14), "云际虹彩汇 · 会员专享", font=F("STZHONGS.TTF", 20), fill=(122, 126, 132))

# ---------- 5. 主文案 ----------
f_big = F("STZHONGS.TTF", 88)
for i, t in enumerate(["云阶台上", "望江入城"]):
    w_ = dr.textlength(t, font=f_big)
    dr.text(((W - w_) / 2, 1042 + i * 114), t, font=f_big, fill=INK)
sub = "Y U N J I E   M A N S I O N   ·   R I V E R S I D E   C O U R T"
dr.text(((W - dr.textlength(sub, font=F("georgia.ttf", 12))) / 2, 1282), sub, font=F("georgia.ttf", 12), fill=(162, 164, 168))
dr.line([(W / 2 - 140, 1322), (W / 2 + 140, 1322)], fill=LGREY, width=1)
line = "云阶公馆 | 城央低密大平层 | 会员专享品鉴"
f_l = F("STZHONGS.TTF", 30)
dr.text(((W - dr.textlength(line, font=f_l)) / 2, 1340), line, font=f_l, fill=(92, 96, 102))
line2 = "建面约 142 — 320 ㎡  ·  大平层 / 顶层私邸"
dr.text(((W - dr.textlength(line2, font=F("STZHONGS.TTF", 26))) / 2, 1396), line2, font=F("STZHONGS.TTF", 26), fill=(126, 130, 136))

# ---------- 6. 底栏 ----------
dr.line([(64, 1456), (W - 64, 1456)], fill=(204, 203, 200), width=2)
dr.line([(64, 1462), (W - 64, 1462)], fill=(232, 231, 228), width=1)
dr.text((68, 1496), "Tel", font=F("georgia.ttf", 18), fill=(120, 124, 130))
dr.text((70, 1520), "021", font=F("georgia.ttf", 14), fill=(160, 162, 166))
dr.text((122, 1484), "400 820 1933", font=F("georgia.ttf", 56), fill=(36, 40, 46))
dr.line([(586, 1478), (586, 1564)], fill=(214, 213, 210), width=1)
dr.text((618, 1478), "苏州市工业园区星湖街 1888 号", font=F("STZHONGS.TTF", 23), fill=(74, 78, 84))
dr.text((618, 1520), "云阶公馆 · 湖畔会客厅", font=F("STZHONGS.TTF", 21), fill=(126, 130, 136))
dr.text((618, 1552), "SUZHOU · 工业园区 · 星湖街 1888 号", font=F("STZHONGS.TTF", 14), fill=(164, 166, 170))

qr, qx, qy = 86, W - 64 - 86, 1494
dr.rectangle([qx, qy, qx + qr, qy + qr], fill=(255, 255, 255), outline=(206, 206, 204), width=1)
steps = 20
u = (qr - 12) / steps
for i in range(steps):
    for j in range(steps):
        if (i * 7 + j * 13 + (i * j) % 3) % 5 < 2:
            x0, y0 = qx + 6 + i * u, qy + 6 + j * u
            dr.rectangle([x0, y0, x0 + u * 0.7, y0 + u * 0.7], fill=(84, 88, 94))
for fi, fj in [(0, 0), (steps - 5, 0), (0, steps - 5)]:
    x0, y0 = qx + 6 + fi * u, qy + 6 + fj * u
    dr.rectangle([x0, y0, x0 + u * 5, y0 + u * 5], fill=(58, 62, 68))
    dr.rectangle([x0 + u * 0.9, y0 + u * 0.9, x0 + u * 4.1, y0 + u * 4.1], fill=(255, 255, 255))

dr.text((64, 1594), "云际虹彩汇会员专享 · 凭会员码至湖畔会客厅可预约样板间 · 本图为示意，不构成要约", font=F("STZHONGS.TTF", 16), fill=(168, 170, 174))

out = BASE + r"\yl-5.jpg"
base.save(out, quality=93, subsampling=1)
print("saved", out, base.size)
