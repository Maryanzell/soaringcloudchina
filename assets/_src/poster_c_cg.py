# -*- coding: utf-8 -*-
"""
升云地产 · 澄光府 推广海报 C（横版 · 金霞剪影）v4
参考：用户「一心纯湖湾 | 奢享繁华城」
真实黄昏天色（RGB 渐变铺色，不做 uint8 加法回绕）+ 矢量天际线剪影 + 云树 + 水面倒影 + 底部文案条。
"""
import os
import math
import random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

BASE = r"C:\Users\huawei\Desktop\SRC\assets"
W, H = 1600, 1000
BAR_Y = 880
HOR = int(H * 0.655)

_FONT_MAP = {n.lower(): n for n in os.listdir(r"C:\Windows\Fonts")}
_FONT_DIR = r"C:\Windows\Fonts"


def F(name, size):
    real = _FONT_MAP.get(name.lower(), name)
    return ImageFont.truetype(os.path.join(_FONT_DIR, real), size)


# ======================= 1. 天色（RGB，线性插值，clamp 后转 uint8） =======================
grad = Image.new("RGB", (W, HOR))
gpx = grad.load()
stops = [
    (0.00, (120, 116, 152)),     # 顶部暮色
    (0.16, (176, 150, 168)),
    (0.34, (233, 186, 172)),     # 霞粉
    (0.50, (250, 196, 142)),
    (0.68, (255, 204, 124)),     # 金
    (0.86, (255, 214, 132)),
    (1.00, (255, 200, 104)),
]
for y in range(HOR):
    t = y / (HOR - 1)
    for i in range(len(stops) - 1):
        t0, c0 = stops[i]
        t1, c1 = stops[i + 1]
        if t0 <= t <= t1:
            k = (t - t0) / (t1 - t0)
            k = k * k * (3 - 2 * k)          # smoothstep
            col = tuple(int(c0[j] + (c1[j] - c0[j]) * k) for j in range(3))
            break
    for x in range(W):
        gpx[x, y] = col
sky = grad

# 左侧青调（傍晚空气感）
cool = Image.new("RGB", (W, HOR), (128, 150, 190))
mask = Image.linear_gradient("L").rotate(90, expand=True).resize((W, HOR))   # 0→255 从左到右
alpha = mask.point(lambda v: int(52 * max(0.0, 1 - v / 128.0) ** 1.3))
sky = Image.composite(cool, sky, alpha)

# 落日柔光
glow = Image.new("L", (W, HOR), 0)
gdr = ImageDraw.Draw(glow)
sx, sy = int(0.66 * W), int(0.66 * HOR)
gdr.ellipse([sx - 640, sy - 460, sx + 640, sy + 460], fill=255)
glow = glow.filter(ImageFilter.GaussianBlur(150))
warm = Image.new("RGB", (W, HOR), (255, 232, 176))
alpha2 = glow.point(lambda v: int(v * 0.62))
sky = Image.composite(warm, sky, alpha2)
# 光柱
beam = Image.new("RGBA", (W, HOR), (0, 0, 0, 0))
bd = ImageDraw.Draw(beam)
for i in range(11):
    a0 = math.radians(-100 + i * 7.2)
    bd.polygon([(sx, sy),
                (sx + 1700 * math.cos(a0 - 0.016), sy + 1700 * math.sin(a0 - 0.016)),
                (sx + 1700 * math.cos(a0 + 0.016), sy + 1700 * math.sin(a0 + 0.016))],
               fill=(255, 240, 206, 12))
beam = beam.filter(ImageFilter.GaussianBlur(20))
sky = Image.alpha_composite(sky.convert("RGBA"), beam).convert("RGB")

# 拖尾云
cl = Image.new("RGBA", (W, HOR), (0, 0, 0, 0))
cd = ImageDraw.Draw(cl)
r2 = random.Random(2026)
for i in range(130):
    y0 = r2.randint(int(HOR * 0.02), int(HOR * 0.70))
    x0 = r2.randint(-260, W)
    w0 = r2.randint(180, 900)
    h0 = r2.randint(8, 26)
    a = r2.randint(8, 30)
    cd.ellipse([x0, y0, x0 + w0, y0 + h0], fill=(255, 240, 220, a))
cl = cl.filter(ImageFilter.GaussianBlur(10))
sky = Image.alpha_composite(sky.convert("RGBA"), cl).convert("RGB")

# ======================= 2. 天际线（矢量剪影） =======================
liner = Image.new("RGBA", (W, HOR), (0, 0, 0, 0))
ld = ImageDraw.Draw(liner)
rd = random.Random(8407)

FAR = (132, 106, 120)
MID = (86, 66, 78)
NEAR = (54, 44, 56)


def far_layer():
    x = -40
    while x < W + 40:
        w0 = rd.randint(24, 62)
        h0 = max(14, min(140, int(rd.gauss(42, 20)) + 16))
        ld.rectangle([x, HOR - h0, x + w0, HOR], fill=FAR + (255,))
        x += w0 + rd.randint(-6, 16)
    ld.rectangle([0, HOR - 22, W, HOR], fill=FAR + (255,))


def mid_layer():
    x = -30
    while x < W + 60:
        w0 = rd.randint(34, 92)
        h0 = max(44, min(270, int(rd.gauss(104, 54)) + 24))
        cxr = x + w0 / 2
        if abs(cxr - sx) < 150:
            h0 = min(h0, 150)
        top = HOR - h0
        ld.rectangle([x, top, x + w0, HOR], fill=MID + (255,))
        if h0 > 140 and rd.random() < 0.55:
            cw = rd.randint(6, 16)
            ld.rectangle([cxr - cw / 2, top - rd.randint(8, 26), cxr + cw / 2, top], fill=MID + (255,))
        if rd.random() < 0.18:
            ax = cxr + rd.randint(-8, 8)
            ld.line([(ax, top - 24), (ax, top)], fill=MID + (255,), width=1)
        x += w0 + rd.randint(-10, 22)
    ld.rectangle([0, HOR - 30, W, HOR], fill=MID + (255,))


def near_layer():
    x = -50
    while x < W + 60:
        w0 = rd.randint(56, 140)
        h0 = max(18, min(110, int(rd.gauss(40, 22)) + 16))
        top = HOR - h0
        ld.rectangle([x, top, x + w0, HOR], fill=NEAR + (255,))
        if rd.random() < 0.5:
            ld.rectangle([x + w0 * 0.18, top - 8, x + w0 * 0.44, top], fill=NEAR + (255,))
        x += w0 + rd.randint(-14, 10)
    ld.rectangle([0, HOR - 16, W, HOR], fill=NEAR + (255,))


far_layer()
mid_layer()
near_layer()
# 两座地标：左侧远处尖塔（矮而细，不压标题）/ 右侧门洞双塔
ld.rectangle([300, HOR - 176, 330, HOR], fill=FAR + (255,))
ld.polygon([(296, HOR - 176), (315, HOR - 262), (334, HOR - 176)], fill=FAR + (255,))
ld.line([(315, HOR - 262), (315, HOR - 296)], fill=FAR + (255,), width=2)
ld.rectangle([1080, HOR - 260, 1136, HOR], fill=MID + (255,))
ld.rectangle([1148, HOR - 268, 1200, HOR], fill=MID + (255,))
liner = liner.filter(ImageFilter.GaussianBlur(0.5))
sky = Image.alpha_composite(sky.convert("RGBA"), liner).convert("RGB")

# 云树
tree = Image.new("RGBA", (W, HOR), (0, 0, 0, 0))
td = ImageDraw.Draw(tree)
tr = random.Random(31)
x = -140
while x < W + 140:
    w0 = tr.randint(120, 240)
    h0 = tr.randint(26, 66)
    by = HOR - 2 + tr.randint(-4, 6)
    for j in range(5):
        ox, oy = tr.randint(-34, 26), tr.randint(-14, 8)
        td.ellipse([x + ox, by - h0 + oy, x + ox + w0 * 0.82, by + 28 + oy],
                   fill=(46, 42, 58, tr.randint(175, 230)))
    x += w0 - tr.randint(30, 70)
tree = tree.filter(ImageFilter.GaussianBlur(4))
sky = Image.alpha_composite(sky.convert("RGBA"), tree).convert("RGB")
edge = Image.new("RGBA", (W, HOR), (0, 0, 0, 0))
ImageDraw.Draw(edge).rectangle([0, HOR - 28, W, HOR - 12], fill=(255, 232, 180, 66))
sky = Image.alpha_composite(sky.convert("RGBA"), edge.filter(ImageFilter.GaussianBlur(8))).convert("RGB")

# ======================= 3. 水面 =======================
water_h = H - HOR
mirror = sky.crop((0, HOR - 330, W, HOR)).transpose(Image.FLIP_TOP_BOTTOM)
mirror = mirror.resize((W, water_h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(2.6))
mirror = Image.blend(mirror, Image.new("RGB", (W, water_h), (30, 46, 72)), 0.34)
wd = ImageDraw.Draw(mirror, "RGBA")
for y in range(water_h):
    k = y / water_h
    wd.line([(0, y), (W, y)], fill=(12, 24, 46, int(24 + 130 * k)))
gr_ = Image.new("RGBA", (W, water_h), (0, 0, 0, 0))
grd = ImageDraw.Draw(gr_)
for y in range(0, water_h, 2):
    k = y / water_h
    wdt = int(110 + 300 * k)
    grd.line([(sx - wdt / 2, y), (sx + wdt / 2, y)], fill=(255, 206, 140, int(80 * (1 - k) ** 1.5)), width=2)
gr_ = gr_.filter(ImageFilter.GaussianBlur(6))
mirror = Image.alpha_composite(mirror.convert("RGBA"), gr_)
rib = Image.new("RGBA", (W, water_h), (0, 0, 0, 0))
rb = ImageDraw.Draw(rib)
r3 = random.Random(99)
y = 4
while y < water_h:
    a_ = int(10 + 26 * r3.random() * (1 - y / water_h))
    x0 = r3.randint(-80, W - 140)
    rb.line([(x0, y), (x0 + r3.randint(160, 620), y)], fill=(255, 246, 224, a_), width=1)
    y += r3.randint(4, 10)
mirror = Image.alpha_composite(mirror, rib.filter(ImageFilter.GaussianBlur(0.7)))

canvas = Image.new("RGB", (W, H), (0, 0, 0))
canvas.paste(sky, (0, 0))
canvas.paste(mirror.convert("RGB"), (0, HOR))
dr = ImageDraw.Draw(canvas)

# ======================= 4. 文字 =======================
INK = (42, 30, 34)
f_top = F("georgia.ttf", 20)
top_txt = "C H E N G G U A N G  ·  S U Z H O U"
ws = [dr.textlength(c, font=f_top) for c in top_txt]
cx0 = (W - (sum(ws) + 6 * (len(ws) - 1))) / 2
for c_, w_ in zip(top_txt, ws):
    dr.text((cx0, 32), c_, font=f_top, fill=(74, 52, 54))
    cx0 += w_ + 6

f_h1 = F("STZHONGS.TTF", 114)
g1, g2 = "澄光入湖湾", "府院映金霞"
w1 = sum(dr.textlength(c, font=f_h1) for c in g1)
w2 = sum(dr.textlength(c, font=f_h1) for c in g2)
gap, seal_w = 34, 40
x_start = (W - (w1 + w2 + seal_w + gap * 2)) / 2
# 柔和衬底（暖白描边）
for text, gx in [(g1, x_start), (g2, x_start + w1 + seal_w + gap * 2)]:
    x0 = gx
    for ch in text:
        for ox, oy in [(2, 2), (2, 0), (0, 2)]:
            dr.text((x0 + ox, 146 + oy), ch, font=f_h1, fill=(255, 250, 240))
        x0 += dr.textlength(ch, font=f_h1)
x0 = x_start
for ch in g1:
    dr.text((x0, 146), ch, font=f_h1, fill=INK)
    x0 += dr.textlength(ch, font=f_h1)
seal_x = x_start + w1 + gap
dr.rounded_rectangle([seal_x, 180, seal_x + seal_w, 180 + seal_w], radius=2, fill=(150, 62, 44))
dr.text((seal_x + 7, 184), "府", font=F("STZHONGS.TTF", 29), fill=(255, 244, 232))
x0 = x_start + w1 + seal_w + gap * 2
for ch in g2:
    dr.text((x0, 146), ch, font=f_h1, fill=INK)
    x0 += dr.textlength(ch, font=f_h1)

f_sub = F("STZHONGS.TTF", 44)
s1 = "升云地产 · 澄光府"
dr.text(((W - dr.textlength(s1, font=f_sub)) / 2, 288), s1, font=f_sub, fill=(70, 46, 42))
s2 = "THE CHENGGUANG PALACE  ·  RESIDENCES BY THE LAKE"
dr.text(((W - dr.textlength(s2, font=F("simsun.ttc", 19))) / 2, 354), s2, font=F("simsun.ttc", 19), fill=(104, 76, 64))

tag = Image.new("RGBA", (364, 66), (0, 0, 0, 0))
tg = ImageDraw.Draw(tag)
tg.rounded_rectangle([0, 0, 363, 65], radius=33, fill=(255, 255, 255, 54), outline=(255, 255, 255, 160), width=1)
tg.text((30, 17), "云 际 虹 彩 汇 会员专享", font=F("STZHONGS.TTF", 24), fill=(255, 252, 246))
canvas.paste(tag, (56, 30), tag)

# ======================= 5. 底部文案条 =======================
dr.rectangle([0, BAR_Y, W, H], fill=(26, 30, 44))
dr.rectangle([0, BAR_Y, W, BAR_Y + 2], fill=(200, 152, 86))
dr.text((72, BAR_Y + 22), "金霞满湖 · 院望城央内环", font=F("STZHONGS.TTF", 46), fill=(250, 242, 228))
dr.text((74, BAR_Y + 82), "GOLDEN DUSK  ·  RIVERSIDE GARDEN RESIDENCES", font=F("simsun.ttc", 17), fill=(198, 180, 150))
dr.line([(856, BAR_Y + 16), (856, H - 12)], fill=(104, 92, 72), width=1)
dr.text((886, BAR_Y + 20), "首期", font=F("STZHONGS.TTF", 28), fill=(226, 208, 176))
dr.text((950, BAR_Y + 10), "165", font=F("georgia.ttf", 52), fill=(250, 240, 220))
dr.text((1084, BAR_Y + 26), "—", font=F("georgia.ttf", 28), fill=(226, 208, 176))
dr.text((1116, BAR_Y + 10), "198", font=F("georgia.ttf", 52), fill=(250, 240, 220))
dr.text((1250, BAR_Y + 32), "㎡", font=F("STSONG.TTF", 32), fill=(226, 208, 176))
dr.text((1306, BAR_Y + 24), "府院低密", font=F("STZHONGS.TTF", 28), fill=(226, 208, 176))
dr.text((1306, BAR_Y + 62), "CHENGGUANG PALACE", font=F("georgia.ttf", 15), fill=(150, 132, 108))

out = BASE + r"\yl-3.jpg"
canvas.save(out, quality=92, subsampling=1)
print("saved", out, canvas.size)
