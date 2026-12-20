#!/usr/bin/env python3
"""生成校园视觉增强包（纯视觉、无碰撞）：

1. 地面细节：campus_map_v3.png（草地/道路/铺装/仓库地坪肌理、湖岸湿边/浪花/
   荷叶/卵石/涟漪、井盖/裂缝、家具烘焙接触阴影）。
2. 建筑立面：依据 sc_world 墙体生成粉刷/工业混凝土墙面、深色墙裙、浅色压顶/
   壁柱、仓库腰线、外窗与建筑标识牌（OBJ + 贴图图集）。
3. 远景：地图边界低模树线（共享 3 个材质 OBJ）与天空背景色。

输出到 worlds/campus_scene/ 与 worlds/my_ground_plane/；输出模型无碰撞、
全静态、视觉关闭投影。依赖：python3-pil、numpy。字体未安装时退回英文标签。

用法（在包根目录执行）：
    python3 props/build_campus_scene.py
"""
import math
import os
import random
import sys
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spec as S  # noqa: E402

PKG = os.path.dirname(HERE)
WORLDS = os.path.join(PKG, "worlds")
SCENE = os.path.join(WORLDS, "campus_scene")
GROUND_TEX = os.path.join(WORLDS, "my_ground_plane", "materials", "textures")
SDF_VERSION = "1.9" if "jazzy" in os.path.basename(PKG) else "1.7"

ATLAS_W, ATLAS_H = 2048, 1024
TILE_RECTS = {
    "win_plaster":   (0, 0, 448, 448),
    "win_plaster_b": (448, 0, 448, 448),
    "win_industrial": (0, 448, 768, 256),
    "win_small":     (768, 448, 256, 256),
}
SIGNS = [
    ("sign_a", "A栋  BUILDING A", (34, 63, 96), (244, 241, 232), (108, 160, 200)),
    ("sign_b", "B栋  BUILDING B", (23, 82, 80), (244, 241, 232), (102, 184, 170)),
    ("sign_c", "C栋  BUILDING C", (104, 48, 44), (244, 241, 232), (208, 154, 126)),
    ("sign_warehouse", "仓储中心  WAREHOUSE", (43, 52, 64), (244, 240, 228), (224, 166, 64)),
    ("sign_loading", "货运入口  LOADING", (68, 59, 46), (244, 240, 228), (224, 182, 92)),
    ("sign_sports", "体育场  SPORTS FIELD", (34, 73, 49), (244, 241, 232), (146, 196, 128)),
    ("sign_lake", "中央湖  CENTRAL LAKE", (25, 78, 108), (244, 241, 232), (146, 210, 226)),
]
for _i, (_n, *_rest) in enumerate(SIGNS):
    TILE_RECTS[_n] = (1152, _i * 112, 896, 112)


def cjk_font(size):
    for path, index in (
        ("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", 2),
        ("/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf", 0),
        ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 0),
    ):
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size, index=index)
            except Exception:
                continue
    return ImageFont.load_default()


def load_walls():
    path = os.path.join(WORLDS, "map.sdf")
    if not os.path.exists(path):
        path = os.path.join(WORLDS, "map.world")
    root = ET.parse(path).getroot()
    m = root.find('.//model[@name="sc_world"]')
    mp = [float(v) for v in m.findtext("pose", "0 0 0 0 0 0").split()]
    mx, my, myaw = mp[0], mp[1], mp[5]
    walls = []
    for link in m.findall("link"):
        lp = [float(v) for v in link.findtext("pose", "0 0 0 0 0 0").split()]
        lx, ly, rz = lp[0], lp[1], lp[5]
        box = link.find("collision/geometry/box/size")
        if box is None:
            continue
        L = float(box.text.split()[0])
        wx = mx + lx * math.cos(myaw) - ly * math.sin(myaw)
        wy = my + lx * math.sin(myaw) + ly * math.cos(myaw)
        yaw = myaw + rz
        walls.append({
            "name": link.attrib["name"],
            "x": wx, "y": wy, "L": L, "yaw": yaw,
            "u": (math.cos(yaw), math.sin(yaw)),
            "nl": (-math.sin(yaw), math.cos(yaw)),
        })
    return walls


def world_to_px(x, y, W, H):
    return (x + 30.0) / 60.0 * W, (20.0 - y) / 40.0 * H


def build_atlas():
    im = Image.new("RGB", (ATLAS_W, ATLAS_H), (205, 202, 194))

    def glass(d, x0, y0, x1, y1, top, bottom):
        h = max(1, y1 - y0)
        for yy in range(y0, y1):
            t = (yy - y0) / h
            c = tuple(int(top[i] * (1 - t) + bottom[i] * t) for i in range(3))
            d.line([(x0, yy), (x1, yy)], fill=c)

    def strike(d, x0, y0, x1, y1, off, wid, col):
        top0 = x0 + off
        top1 = top0 + wid
        bot0 = top0 - 85
        bot1 = bot0 - wid
        # 只保留落在玻璃区内的部分，避免溢出窗框
        a0, a1 = max(x0, top0), min(x1, top1)
        b0, b1 = max(x0, bot0), min(x1, bot1)
        if a1 > a0 and b1 > b0:
            d.polygon([(a0, y0), (a1, y0), (b1, y1), (b0, y1)], fill=col)

    def make_tile(name, drawer):
        x, y, w, h = TILE_RECTS[name]
        tile = Image.new("RGB", (w, h), (176, 172, 161))
        drawer(tile, ImageDraw.Draw(tile))
        im.paste(tile, (x, y))

    def plaster_window(tile, d, blinds=False):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(176, 172, 161))
        d.rectangle([5, 5, w - 6, h - 6], outline=(213, 209, 197), width=4)
        d.rectangle([18, 18, w - 19, h - 19], fill=(51, 66, 79))
        gx0, gy0, gx1, gy1 = 34, 30, w - 35, h - 55
        glass(d, gx0, gy0, gx1, gy1, (74, 104, 129), (146, 176, 191))
        # 天空反光斜带
        for off, wid, col in ((35, 34, (158, 188, 200)), (105, 18, (184, 207, 214))):
            strike(d, gx0, gy0, gx1, gy1, off, wid, col)
        if blinds:
            for yy in range(gy0, gy0 + int((gy1 - gy0) * 0.58), 12):
                d.rectangle([gx0, yy, gx1, yy + 6], fill=(204, 195, 168))
                d.line([(gx0, yy + 7), (gx1, yy + 7)], fill=(158, 151, 132), width=1)
        mw = 14
        d.rectangle([(gx0 + gx1) // 2 - mw // 2, gy0,
                     (gx0 + gx1) // 2 + mw // 2, gy1], fill=(190, 187, 175))
        d.rectangle([gx0, (gy0 + gy1) // 2 - mw // 2,
                     gx1, (gy0 + gy1) // 2 + mw // 2], fill=(190, 187, 175))
        d.rectangle([12, h - 48, w - 13, h - 16], fill=(199, 195, 183))
        d.rectangle([12, h - 48, w - 13, h - 16],
                    outline=(143, 140, 130), width=3)
        d.line([(28, h - 38), (w - 28, h - 38)], fill=(225, 221, 209), width=2)

    make_tile("win_plaster",
              lambda tile, d: plaster_window(tile, d, blinds=False))
    make_tile("win_plaster_b",
              lambda tile, d: plaster_window(tile, d, blinds=True))

    def industrial(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(73, 82, 89))
        d.rectangle([8, 8, w - 9, h - 9], fill=(39, 48, 56))
        gx0, gy0, gx1, gy1 = 22, 22, w - 23, h - 23
        glass(d, gx0, gy0, gx1, gy1, (58, 77, 92), (132, 157, 170))
        strike(d, gx0, gy0, gx1, gy1, 80, 80, (152, 177, 187))
        for k in range(1, 4):
            mx = gx0 + (gx1 - gx0) * k // 4
            d.rectangle([mx - 6, gy0, mx + 5, gy1], fill=(86, 95, 101))
        d.rectangle([10, h - 28, w - 11, h - 11], fill=(92, 100, 106))

    make_tile("win_industrial", industrial)

    def small_window(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(166, 163, 154))
        d.rectangle([16, 16, w - 17, h - 17], fill=(55, 70, 84))
        glass(d, 30, 28, w - 31, h - 48, (78, 107, 130), (148, 176, 190))
        d.rectangle([10, h - 42, w - 11, h - 14], fill=(198, 194, 182))

    make_tile("win_small", small_window)

    d = ImageDraw.Draw(im)
    for name, text, bg, fg, accent in SIGNS:
        x, y, w, h = TILE_RECTS[name]
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=bg)
        d.rectangle([x + 6, y + 6, x + w - 7, y + h - 7], outline=(228, 223, 210), width=3)
        d.rectangle([x + 20, y + 18, x + 38, y + h - 19], fill=accent)
        size = 62
        font = cjk_font(size)
        while size > 22:
            bb = d.textbbox((0, 0), text, font=font)
            if bb[2] - bb[0] <= w - 150:
                break
            size -= 2
            font = cjk_font(size)
        d.text((x + w // 2 + 18, y + h // 2 - 2), text, font=font,
               fill=fg, anchor="mm")
    return im


def enhance_ground(base_img, walls):
    W, H = base_img.size
    ppm = W / 60.0
    arr = np.asarray(base_img).astype(np.float32)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    rng = np.random.default_rng(20261220)

    white = (r > 245) & (g > 245) & (b > 245)
    grass = (g > r + 15) & (g > b + 32) & (g > 100) & (~white)
    grass_bright = grass & (g > 190)
    water = (b > r + 38) & (b > g + 3) & (b > 205) & (r > 110)
    road = (r < 28) & (g < 28) & (b < 28)
    purple = (r > 190) & (b > 205) & (g < r - 2) & (b > g + 12)
    concrete = ((np.abs(r - g) < 12) & (np.abs(g - b) < 16)
                & (r >= 200) & (~white) & (~purple))
    gray = ((np.abs(r - g) < 14) & (np.abs(g - b) < 14)
            & (r >= 90) & (r < 200) & (~road) & (~water) & (~grass))

    def low_noise(cells, sigma):
        hh = max(2, H // cells)
        ww = max(2, W // cells)
        n = np.clip(128.0 + rng.normal(0, sigma * 8.0, (hh, ww)), 0, 255).astype(np.uint8)
        out = np.asarray(Image.fromarray(n, "L").resize((W, H), Image.BILINEAR))
        return (out.astype(np.float32) - 128.0) / 8.0

    fine = rng.normal(0, 1.0, (H, W)).astype(np.float32)
    mid = low_noise(28, 1.8)
    broad = low_noise(96, 2.2)
    grain = mid * 1.1 + fine * 1.2 + broad * 0.8
    keep = (~white).astype(np.float32)
    arr[..., 0] += grain * 0.85 * keep
    arr[..., 1] += grain * 1.00 * keep
    arr[..., 2] += grain * 0.78 * keep

    xs = np.arange(W, dtype=np.float32)[None, :]
    ys = np.arange(H, dtype=np.float32)[:, None]
    stripe = np.sin(xs * (2.0 * math.pi / (0.82 * ppm))) * 1.0
    lum = mid * 1.4 + fine * 1.8 + broad * 1.1 + stripe
    arr[..., 0] += lum * 0.62 * grass
    arr[..., 1] += lum * 0.95 * grass
    arr[..., 2] += lum * 0.42 * grass

    lum = mid * 1.4 + fine * 2.4
    arr[..., 0] += lum * road
    arr[..., 1] += lum * road
    arr[..., 2] += lum * road

    waves = (3.4 * np.sin(xs * 0.035 + ys * 0.012 + 1.8 * np.sin(ys * 0.022))
             + 1.8 * np.sin(ys * 0.058 + xs * 0.015))
    arr[..., 0] += waves * 0.42 * water
    arr[..., 1] += waves * 0.64 * water
    arr[..., 2] += waves * 0.86 * water
    arr[..., 0] += fine * 0.7 * water
    arr[..., 2] += fine * 0.9 * water

    lum = mid * 1.6 + fine * 2.2 + broad * 1.0
    for mask in (purple, concrete, gray):
        arr[..., 0] += lum * 0.9 * mask
        arr[..., 1] += lum * 1.0 * mask
        arr[..., 2] += lum * 0.95 * mask

    wx = xs / ppm - 30.0
    wy = 20.0 - ys / ppm
    joint_p = (np.mod(wx + 0.31, 2.0) < 0.035) | (np.mod(wy + 0.19, 2.0) < 0.035)
    arr[joint_p & purple] -= 8.0
    joint_c = (np.mod(wx + 0.17, 1.2) < 0.025) | (np.mod(wy + 0.11, 1.2) < 0.025)
    arr[joint_c & concrete] -= 5.0

    water_img = Image.fromarray((water * 255).astype(np.uint8), "L")
    dil = np.asarray(water_img.filter(ImageFilter.MaxFilter(11))) > 0
    ero = np.asarray(water_img.filter(ImageFilter.MinFilter(11))) > 0
    land_edge = dil & (~water)
    water_edge = water & (~ero)
    arr[land_edge] *= np.array([0.90, 0.93, 0.86], dtype=np.float32)
    arr[water_edge] = (arr[water_edge] * 0.72
                       + np.array([170, 233, 247], dtype=np.float32) * 0.28)

    im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(over)

    def points(mask, count):
        ys_, xs_ = np.nonzero(mask)
        if len(xs_) == 0:
            return []
        idx = rng.choice(len(xs_), size=min(count, len(xs_)), replace=False)
        return [(int(xs_[i]), int(ys_[i])) for i in idx]

    # 草地草叶笔触与零星小花
    for x, y in points(grass, 3600):
        dx = int(rng.integers(-2, 3))
        ln = int(rng.integers(2, 5))
        col = (44, 94, 34, 48) if rng.random() < 0.58 else (226, 242, 176, 46)
        d.line([(x, y), (x + dx, y - ln)], fill=col, width=1)
        d.line([(x + 1, y), (x + 1 + dx, y - ln + 1)], fill=col, width=1)
    for x, y in points(grass_bright, 420):
        col = (250, 248, 224, 145) if rng.random() < 0.62 else (246, 222, 96, 145)
        r_ = int(rng.integers(1, 3))
        d.ellipse([x - r_, y - r_, x + r_, y + r_], fill=col)

    # 水面细波纹
    water_ero_img = Image.fromarray((water & ero).astype(np.uint8) * 255, "L")
    water_inner = np.asarray(water_ero_img) > 128
    for x, y in points(water_inner, 155):
        ln = int(rng.integers(7, 19))
        d.line([(x, y), (x + ln, y + int(rng.integers(-2, 3)))],
               fill=(232, 249, 255, 78), width=1)

    # 湖岸卵石/湿边 + 近岸荷叶
    for x, y in points(land_edge, 170):
        rr = int(rng.integers(2, 5))
        col = (124, 121, 107, 170) if rng.random() < 0.6 else (154, 147, 128, 160)
        d.ellipse([x - rr, y - rr // 2, x + rr, y + rr // 2], fill=col)
    pad_zone = water & (~np.asarray(water_img.filter(ImageFilter.MinFilter(27))))
    for x, y in points(pad_zone, 48):
        rr = int(rng.integers(3, 7))
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(72, 126, 66, 210))
        d.line([(x, y), (x + rr, y + rr // 2)], fill=(47, 91, 48, 190), width=1)

    # 道路井盖与细裂缝
    road_img = Image.fromarray((road * 255).astype(np.uint8), "L")
    road_core = np.asarray(road_img.filter(ImageFilter.MinFilter(21))) > 128
    for x, y in points(road_core, 9):
        rr = int(rng.integers(8, 11))
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(35, 37, 39, 210),
                  outline=(96, 99, 101, 180), width=2)
        d.line([(x - rr + 3, y), (x + rr - 3, y)], fill=(72, 75, 78, 170), width=1)
        d.line([(x, y - rr + 3), (x, y + rr - 3)], fill=(72, 75, 78, 170), width=1)
    for x, y in points(road_core, 26):
        pts = [(x, y)]
        for _ in range(int(rng.integers(2, 5))):
            pts.append((pts[-1][0] + int(rng.integers(-8, 9)),
                        pts[-1][1] + int(rng.integers(-6, 7))))
        d.line(pts, fill=(84, 86, 88, 85), width=1)

    im = Image.alpha_composite(im.convert("RGBA"), over).convert("RGB")

    # 家具接触软阴影（太阳方向约 (-0.35, +0.10)）
    sh = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(sh)

    def blob(x, y, rx, ry, ang=0.0, alpha=45, dx=0.0, dy=0.0):
        cx, cy = world_to_px(x + dx, y + dy, W, H)
        a = math.radians(ang)
        pts = []
        for k in range(28):
            t = 2.0 * math.pi * k / 28.0
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            px = cx + (ex * math.cos(a) - ey * math.sin(a)) * ppm
            py = cy - (ex * math.sin(a) + ey * math.cos(a)) * ppm
            pts.append((px, py))
        sd.polygon(pts, fill=int(alpha))

    for i, (x, y) in enumerate(S.CAMPUS_TREES):
        if S.CAMPUS_TREE_MODELS[i % len(S.CAMPUS_TREE_MODELS)] == "campus_tree_tall":
            blob(x, y, 0.42, 0.32, 0, 48, -0.30, 0.09)
        else:
            blob(x, y, 0.50, 0.39, 0, 50, -0.30, 0.09)
        blob(x, y, 0.10, 0.14, 0, 52, -0.07, 0.02)
    for x, y in S.CAMPUS_SHRUBS:
        blob(x, y, 0.23, 0.18, 0, 44, -0.10, 0.03)
    for x, y, yaw in S.CAMPUS_BENCHES:
        blob(x, y, 0.37, 0.155, yaw, 54, -0.13, 0.04)
    for x, y in S.CAMPUS_TRASH_BINS:
        blob(x, y, 0.12, 0.10, 0, 48, -0.08, 0.02)
    for x, y, _yaw in S.CAMPUS_STREET_LAMPS:
        blob(x, y, 0.11, 0.09, 0, 38, -0.07, 0.02)
    for x, y in S.CAMPUS_POTTED_PLANTS:
        blob(x, y, 0.15, 0.13, 0, 48, -0.08, 0.02)
    for model, x, y, yaw in S.CAMPUS_WAREHOUSE_PROPS:
        if "table" in model:
            blob(x, y, 0.48, 0.27, yaw, 52, -0.16, 0.05)
        elif "stool" in model:
            blob(x, y, 0.14, 0.12, yaw, 48, -0.08, 0.02)
        else:
            blob(x, y, 0.29, 0.24, yaw, 48, -0.12, 0.04)

    sh = sh.filter(ImageFilter.GaussianBlur(5.0))
    sh_arr = np.asarray(sh).astype(np.float32) / 255.0
    out = np.asarray(im).astype(np.float32)
    out *= (1.0 - sh_arr[..., None] * 0.46)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), "RGB")


class ObjBuilder:
    def __init__(self, with_uv=False):
        self.with_uv = with_uv
        self.v = []
        self.vt = []
        self.vn = []
        self.f = []

    def add(self, pts, uv=None):
        p0, p1, p2 = pts[0], pts[1], pts[2]
        e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
        e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
        nx = e1[1] * e2[2] - e1[2] * e2[1]
        ny = e1[2] * e2[0] - e1[0] * e2[2]
        nz = e1[0] * e2[1] - e1[1] * e2[0]
        ln = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
        n = (nx / ln, ny / ln, nz / ln)
        base = len(self.v) + 1
        for p in pts:
            self.v.append(p)
            self.vn.append(n)
        if uv is not None:
            for t in uv:
                self.vt.append(t)
        self.f.append((base, len(pts)))

    def write(self, path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        lines = ["# generated by props/build_campus_scene.py", "s off"]
        for x, y, z in self.v:
            lines.append(f"v {x:.4f} {y:.4f} {z:.4f}")
        if self.with_uv:
            for u, v in self.vt:
                lines.append(f"vt {u:.6f} {v:.6f}")
        for x, y, z in self.vn:
            lines.append(f"vn {x:.4f} {y:.4f} {z:.4f}")
        for base, count in self.f:
            if count == 3:
                idx = [base, base + 1, base + 2]
            else:
                idx = [base, base + 1, base + 2, base + 3]
            if self.with_uv:
                lines.append("f " + " ".join(f"{i}/{i}/{i}" for i in idx))
            else:
                lines.append("f " + " ".join(f"{i}//{i}" for i in idx))
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")


def tile_uv(rect):
    x, y, w, h = rect
    u0, u1 = x / ATLAS_W, (x + w) / ATLAS_W
    v_top = 1.0 - y / ATLAS_H
    v_bottom = 1.0 - (y + h) / ATLAS_H
    return u0, v_bottom, u1, v_top


def add_wall_quad(b, w, s, tcenter, width, z0, z1, offset, tile=None):
    ux, uy = w["u"]
    nx, ny = w["nl"][0] * s, w["nl"][1] * s
    tl = tcenter + s * width / 2.0
    tr = tcenter - s * width / 2.0

    def pt(t, z):
        return (w["x"] + ux * t + nx * offset,
                w["y"] + uy * t + ny * offset, z)

    p0, p1 = pt(tl, z0), pt(tr, z0)
    p2, p3 = pt(tr, z1), pt(tl, z1)
    if tile is None:
        b.add((p0, p1, p2, p3))
    else:
        u0, v0, u1, v1 = tile
        b.add((p0, p1, p2, p3),
              uv=((u0, v0), (u1, v0), (u1, v1), (u0, v1)))


def add_end_cap(b, w, end_sign, z0, z1, offset):
    ux, uy = w["u"]
    nx, ny = w["nl"]
    t = end_sign * (w["L"] / 2.0 + offset)
    px, py = w["x"] + ux * t, w["y"] + uy * t
    rx, ry = end_sign * nx, end_sign * ny
    hw = 0.075
    p0 = (px - rx * hw, py - ry * hw, z0)
    p1 = (px + rx * hw, py + ry * hw, z0)
    p2 = (px + rx * hw, py + ry * hw, z1)
    p3 = (px - rx * hw, py - ry * hw, z1)
    b.add((p0, p1, p2, p3))


def sample_style(w, s, base_np, W, H):
    ux, uy = w["u"]
    nx, ny = w["nl"][0] * s, w["nl"][1] * s
    white = purple = 0
    for frac in (-0.28, 0.0, 0.28):
        x = w["x"] + ux * w["L"] * frac + nx * 0.52
        y = w["y"] + uy * w["L"] * frac + ny * 0.52
        px, py = world_to_px(x, y, W, H)
        ix, iy = int(round(px)), int(round(py))
        if 0 <= ix < W and 0 <= iy < H:
            r_, g_, b_ = (int(v) for v in base_np[iy, ix])
            if min(r_, g_, b_) > 232 and max(r_, g_, b_) - min(r_, g_, b_) < 25:
                white += 1
            if r_ > 188 and b_ > 202 and g_ < r_ - 2 and b_ > g_ + 12:
                purple += 1
    if w["x"] < -8.0 and w["y"] < -0.05:
        return "warehouse_int" if purple >= 2 else "warehouse_ext"
    return "interior" if white >= 2 else "exterior"


def add_windows(w, s, style, b_details):
    if style == "exterior":
        L = w["L"]
        if L < 0.68:
            return
        if L < 1.35:
            win_w = min(0.50, L - 0.24)
            if win_w >= 0.34:
                add_wall_quad(b_details, w, s, 0.0, win_w, 0.64, 1.14, 0.086,
                              tile=tile_uv(TILE_RECTS["win_small"]))
            return
        usable = L - 0.52
        n = max(1, int(round(usable / 1.72)))
        spacing = usable / n
        win_w = min(1.04, spacing - 0.34)
        if win_w < 0.52:
            return
        for i in range(n):
            tc = -L / 2.0 + 0.26 + spacing * (i + 0.5)
            tile = TILE_RECTS["win_plaster_b"] if (i + len(w["name"])) % 3 == 1 else TILE_RECTS["win_plaster"]
            add_wall_quad(b_details, w, s, tc, win_w, 0.56, 1.46, 0.086,
                          tile=tile_uv(tile))
    elif style == "warehouse_ext":
        L = w["L"]
        usable = L - 0.72
        if usable < 0.85:
            return
        n = max(1, int(round(usable / 2.15)))
        spacing = usable / n
        win_w = min(1.20, spacing - 0.42)
        if win_w < 0.60:
            return
        for i in range(n):
            tc = -L / 2.0 + 0.36 + spacing * (i + 0.5)
            add_wall_quad(b_details, w, s, tc, win_w, 0.96, 1.32, 0.086,
                          tile=tile_uv(TILE_RECTS["win_industrial"]))


def add_signs(walls_by_name, b_details, base_np, W, H):
    defs = [
        ("Wall_22", -17.5, -0.13, (0, 1), 2.60, "sign_warehouse"),
        ("Wall_108", 11.95, 10.87, (0, -1), 1.95, "sign_a"),
        ("Wall_123", 22.90, 8.40, (1, 0), 2.15, "sign_b"),
        ("Wall_118", 18.20, 0.31, (0, -1), 2.05, "sign_c"),
        ("Wall_50", 8.40, -9.69, (0, 1), 1.95, "sign_b"),
    ]
    for wall_name, sx, sy, nhint, width, tile_name in defs:
        w = walls_by_name.get(wall_name)
        if w is None:
            continue
        s = 1 if (w["nl"][0] * nhint[0] + w["nl"][1] * nhint[1]) >= 0 else -1
        tc = (sx - w["x"]) * w["u"][0] + (sy - w["y"]) * w["u"][1]
        margin = width / 2.0 + 0.06
        tc = max(-w["L"] / 2.0 + margin, min(w["L"] / 2.0 - margin, tc))
        h = width / 8.0
        add_wall_quad(b_details, w, s, tc, width, 1.50, 1.50 + h, 0.094,
                      tile=tile_uv(TILE_RECTS[tile_name]))


ICO_T = (1.0 + math.sqrt(5.0)) / 2.0
ICO_VERTS = [
    (-1, ICO_T, 0), (1, ICO_T, 0), (-1, -ICO_T, 0), (1, -ICO_T, 0),
    (0, -1, ICO_T), (0, 1, ICO_T), (0, -1, -ICO_T), (0, 1, -ICO_T),
    (ICO_T, 0, -1), (ICO_T, 0, 1), (-ICO_T, 0, -1), (-ICO_T, 0, 1),
]
ICO_FACES = [
    (0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11),
    (1, 5, 9), (5, 11, 4), (11, 10, 2), (10, 7, 6), (7, 1, 8),
    (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8), (3, 8, 9),
    (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1),
]
ICO_VERTS = [tuple(c / math.sqrt(1 + ICO_T * ICO_T) for c in v) for v in ICO_VERTS]


def add_ico(b, cx, cy, cz, rx, ry, rz, seed, jitter=0.12):
    rng = random.Random(seed)
    a = rng.uniform(0, math.pi * 2)
    ca, sa = math.cos(a), math.sin(a)
    vs = []
    for x, y, z in ICO_VERTS:
        f = 1.0 + rng.uniform(-jitter, jitter)
        x, y, z = x * rx * f, y * ry * f, z * rz * f
        vs.append((cx + x * ca - y * sa, cy + x * sa + y * ca, cz + z))
    for i0, i1, i2 in ICO_FACES:
        b.add((vs[i0], vs[i1], vs[i2]))


def add_prism(b, x, y, z0, z1, r0, r1, sides=6):
    for k in range(sides):
        a0 = 2 * math.pi * k / sides
        a1 = 2 * math.pi * (k + 1) / sides
        p0 = (x + r0 * math.cos(a0), y + r0 * math.sin(a0), z0)
        p1 = (x + r0 * math.cos(a1), y + r0 * math.sin(a1), z0)
        p2 = (x + r1 * math.cos(a1), y + r1 * math.sin(a1), z1)
        p3 = (x + r1 * math.cos(a0), y + r1 * math.sin(a0), z1)
        b.add((p0, p1, p2, p3))


def add_far_trees(base_np, W, H, b_trunk, b_dark, b_mid):
    rng = random.Random(20261221)
    positions = []
    for x in np.arange(-27.6, 27.7, 2.55):
        positions.append((float(x + rng.uniform(-0.45, 0.45)), 19.15 + rng.uniform(-0.22, 0.22)))
        positions.append((float(x + rng.uniform(-0.45, 0.45)), -19.15 + rng.uniform(-0.22, 0.22)))
    for y in np.arange(-16.0, 16.1, 2.55):
        positions.append((-29.15 + rng.uniform(-0.25, 0.25), float(y + rng.uniform(-0.45, 0.45))))
        positions.append((29.15 + rng.uniform(-0.25, 0.25), float(y + rng.uniform(-0.45, 0.45))))
    count = 0
    for i, (x, y) in enumerate(positions):
        px, py = world_to_px(x, y, W, H)
        ix, iy = int(round(px)), int(round(py))
        if 0 <= ix < W and 0 <= iy < H:
            r_, g_, b_ = (int(v) for v in base_np[iy, ix])
            if not (g_ > r_ + 8 and g_ > b_ + 20):
                continue
        h = rng.uniform(2.7, 4.0)
        trunk_h = h * rng.uniform(0.42, 0.55)
        add_prism(b_trunk, x, y, 0.0, trunk_h, rng.uniform(0.11, 0.16),
                  rng.uniform(0.06, 0.09), sides=6)
        leaf_b = b_dark if rng.random() < 0.48 else b_mid
        lobes = rng.randint(2, 3)
        for k in range(lobes):
            rx = rng.uniform(0.70, 1.08)
            ry = rx * rng.uniform(0.78, 0.98)
            rz = rx * rng.uniform(0.80, 1.15)
            cx = x + (0.0 if k == 0 else rng.uniform(-0.50, 0.50))
            cy = y + (0.0 if k == 0 else rng.uniform(-0.50, 0.50))
            cz = trunk_h + rz * 0.55 + (k * rng.uniform(0.35, 0.65) if k else 0.0)
            add_ico(leaf_b, cx, cy, cz, rx, ry, rz, 5000 + i * 7 + k, jitter=0.13)
        count += 1
    return count


def write_scene(walls, base_img, atlas):
    W, H = base_img.size
    base_np = np.asarray(base_img)
    mdir = SCENE
    mesh_dir = os.path.join(mdir, "meshes")
    tex_dir = os.path.join(mdir, "materials", "textures")
    scr_dir = os.path.join(mdir, "materials", "scripts")
    for p in (mesh_dir, tex_dir, scr_dir):
        os.makedirs(p, exist_ok=True)
    atlas.save(os.path.join(tex_dir, "campus_scene_atlas.png"), optimize=True)

    b_plaster = ObjBuilder()
    b_concrete = ObjBuilder()
    b_trim = ObjBuilder()
    b_base = ObjBuilder()
    b_accent = ObjBuilder()
    b_details = ObjBuilder(with_uv=True)
    b_trunk = ObjBuilder()
    b_dark = ObjBuilder()
    b_mid = ObjBuilder()

    style_counts = {}
    for w in walls:
        styles = {}
        for s in (1, -1):
            style = sample_style(w, s, base_np, W, H)
            styles[s] = style
            style_counts[style] = style_counts.get(style, 0) + 1
            is_wh = style.startswith("warehouse")
            paint = b_concrete if is_wh else b_plaster
            add_wall_quad(paint, w, s, 0.0, w["L"], 0.0, 2.5, 0.078)
            add_wall_quad(b_base, w, s, 0.0, w["L"], 0.0, 0.18, 0.090)
            add_wall_quad(b_trim, w, s, 0.0, w["L"], 2.34, 2.50, 0.090)
            add_wall_quad(b_trim, w, s, 0.0, w["L"], 1.86, 1.94, 0.088)
            if w["L"] >= 0.9:
                for tc in (-w["L"] / 2.0 + 0.055, w["L"] / 2.0 - 0.055):
                    add_wall_quad(b_trim, w, s, tc, 0.11, 0.18, 2.34, 0.090)
            if is_wh:
                add_wall_quad(b_accent, w, s, 0.0, w["L"], 0.74, 0.86, 0.084)
            add_windows(w, s, style, b_details)
        paint = b_concrete if styles[1].startswith("warehouse") else b_plaster
        for end in (-1, 1):
            add_end_cap(paint, w, end, 0.0, 2.5, 0.0005)

    walls_by_name = {w["name"]: w for w in walls}
    add_signs(walls_by_name, b_details, base_np, W, H)
    n_far = add_far_trees(base_np, W, H, b_trunk, b_dark, b_mid)

    for name, b in (
        ("wall_plaster", b_plaster), ("wall_concrete", b_concrete),
        ("facade_trim", b_trim), ("facade_base", b_base),
        ("facade_accent", b_accent), ("facade_details", b_details),
        ("far_trees_trunk", b_trunk), ("far_trees_leaf_dark", b_dark),
        ("far_trees_leaf_mid", b_mid),
    ):
        b.write(os.path.join(mesh_dir, f"{name}.obj"))

    rgba = lambda key: " ".join(f"{c:.3f}" for c in S.CAMPUS_COLORS[key]) + " 1"

    def solid_visual(name, obj, color, spec=0.05):
        return f"""        <visual name="{name}">
          <pose>0 0 0 0 0 0</pose>
          <geometry><mesh><uri>model://campus_scene/meshes/{obj}</uri></mesh></geometry>
          <cast_shadows>false</cast_shadows>
          <material>
            <ambient>{rgba(color)}</ambient>
            <diffuse>{rgba(color)}</diffuse>
            <specular>{spec:.2f} {spec:.2f} {spec:.2f} 1</specular>
          </material>
        </visual>"""

    if SDF_VERSION == "1.9":
        details_mat = """          <material>
            <ambient>1 1 1 1</ambient>
            <diffuse>1 1 1 1</diffuse>
            <specular>0.03 0.03 0.03 1</specular>
            <pbr>
              <metal>
                <albedo_map>model://campus_scene/materials/textures/campus_scene_atlas.png</albedo_map>
                <roughness>0.82</roughness>
                <metalness>0.0</metalness>
              </metal>
            </pbr>
          </material>"""
    else:
        details_mat = """          <material>
            <script>
              <uri>model://campus_scene/materials/scripts</uri>
              <uri>model://campus_scene/materials/textures</uri>
              <name>CampusScene/Atlas</name>
            </script>
          </material>"""
    details_visual = f"""        <visual name="facade_details">
          <pose>0 0 0 0 0 0</pose>
          <geometry><mesh><uri>model://campus_scene/meshes/facade_details.obj</uri></mesh></geometry>
          <cast_shadows>false</cast_shadows>
{details_mat}
        </visual>"""
    visuals = [
        solid_visual("wall_plaster", "wall_plaster.obj", "scene_plaster", 0.02),
        solid_visual("wall_concrete", "wall_concrete.obj", "scene_concrete", 0.03),
        solid_visual("facade_trim", "facade_trim.obj", "scene_stone", 0.04),
        solid_visual("facade_base", "facade_base.obj", "scene_plinth", 0.02),
        solid_visual("facade_accent", "facade_accent.obj", "scene_accent", 0.08),
        details_visual,
        solid_visual("far_trees_trunk", "far_trees_trunk.obj", "trunk", 0.03),
        solid_visual("far_trees_leaf_dark", "far_trees_leaf_dark.obj", "leaf_dark", 0.02),
        solid_visual("far_trees_leaf_mid", "far_trees_leaf_mid.obj", "leaf_mid", 0.02),
    ]
    sdf = f"""<?xml version="1.0"?>
<sdf version="{SDF_VERSION}">
  <!-- 校园视觉增强：地面细节贴图、建筑立面（墙面/墙裙/压顶/壁柱/外窗/标识）
       与边界远景树线。纯视觉、无碰撞、全静态、关闭投影。 -->
  <model name="campus_scene">
    <static>true</static>
    <link name="link">
{chr(10).join(visuals)}
    </link>
  </model>
</sdf>
"""
    with open(os.path.join(mdir, "model.sdf"), "w", encoding="utf-8") as f:
        f.write(sdf)
    cfg = f"""<?xml version="1.0"?>
<model>
  <name>campus_scene</name>
  <version>1.0</version>
  <sdf version="{SDF_VERSION}">model.sdf</sdf>
  <description>校园视觉增强：建筑立面/门窗标识/地面细节/远景树线（无碰撞）</description>
</model>
"""
    with open(os.path.join(mdir, "model.config"), "w", encoding="utf-8") as f:
        f.write(cfg)
    material = """material CampusScene/Atlas
{
  technique
  {
    pass
    {
      ambient 1.0 1.0 1.0 1.0
      diffuse 1.0 1.0 1.0 1.0
      specular 0.03 0.03 0.03 1.0 0.5
      texture_unit
      {
        texture campus_scene_atlas.png
        filtering trilinear
        scale 1.0 1.0
      }
    }
  }
}
"""
    with open(os.path.join(scr_dir, "campus_scene.material"), "w", encoding="utf-8") as f:
        f.write(material)
    print(f"[build_campus_scene] styles={style_counts} far_trees={n_far} "
          f"windows/signs={len(b_details.f)}")


def main():
    walls = load_walls()
    base_path = os.path.join(GROUND_TEX, "campus_map_v2.png")
    if not os.path.exists(base_path):
        base_path = os.path.join(GROUND_TEX, "campus_map.png")
    base_img = Image.open(base_path).convert("RGB")
    out_path = os.path.join(GROUND_TEX, "campus_map_v3.png")
    enhanced = enhance_ground(base_img, walls)
    enhanced.save(out_path, optimize=True)
    atlas = build_atlas()
    write_scene(walls, base_img, atlas)
    print(f"[build_campus_scene] ground={out_path} {enhanced.size} wall_count={len(walls)}")


if __name__ == "__main__":
    main()
