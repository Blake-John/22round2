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
from collections import deque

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
    mx, my, mz, myaw = mp[0], mp[1], mp[2], mp[5]
    walls = []
    for link in m.findall("link"):
        lp = [float(v) for v in link.findtext("pose", "0 0 0 0 0 0").split()]
        lx, ly, lz, _, _, rz = lp
        link_x = mx + lx * math.cos(myaw) - ly * math.sin(myaw)
        link_y = my + lx * math.sin(myaw) + ly * math.cos(myaw)
        link_z = mz + lz
        link_yaw = myaw + rz
        # 关键：sc_world 的每个 link 可能包含多个 collision box
        # （门洞两侧墙段 + 门上方过梁）。必须逐 box 读取，不能用 link 原点+首个 box。
        for ci, col in enumerate(link.findall("collision")):
            box = col.find("geometry/box/size")
            if box is None:
                continue
            cp = [float(v) for v in col.findtext("pose", "0 0 0 0 0 0").split()]
            size = [float(v) for v in box.text.split()]
            yaw = link_yaw + cp[5]
            wx = (link_x + cp[0] * math.cos(link_yaw)
                  - cp[1] * math.sin(link_yaw))
            wy = (link_y + cp[0] * math.sin(link_yaw)
                  + cp[1] * math.cos(link_yaw))
            wz = link_z + cp[2]
            L, Wd, H = size[0], size[1], size[2]
            kind = "lintel" if (H < 1.0 and wz > 1.5) else "wall"
            walls.append({
                "name": link.attrib["name"],
                "id": f"{link.attrib['name']}_{ci}",
                "box_index": ci,
                "kind": kind,
                "x": wx, "y": wy,
                "L": L, "W": Wd, "H": H,
                "z0": wz - H / 2.0, "z1": wz + H / 2.0, "z": wz,
                "yaw": yaw,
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


def add_quad_oriented(b, pts, want):
    p0, p1, p2 = pts[0], pts[1], pts[2]
    e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
    nx = e1[1] * e2[2] - e1[2] * e2[1]
    ny = e1[2] * e2[0] - e1[0] * e2[2]
    nz = e1[0] * e2[1] - e1[1] * e2[0]
    if nx * want[0] + ny * want[1] + nz * want[2] < 0:
        pts = tuple(reversed(pts))
    b.add(pts)


def add_wall_box(b, w, s, t0, t1, n0, n1, z0, z1):
    """沿墙面局部坐标生成闭合盒：t 沿墙，n 沿 s 侧法线（可负=跨墙厚）。"""
    ux, uy = w["u"]
    nx, ny = w["nl"][0] * s, w["nl"][1] * s

    def pt(t, n, z):
        return (w["x"] + ux * t + nx * n,
                w["y"] + uy * t + ny * n, z)

    faces = [
        ((pt(t0, n0, z0), pt(t1, n0, z0), pt(t1, n0, z1), pt(t0, n0, z1)),
         (-nx, -ny, 0.0)),
        ((pt(t0, n1, z0), pt(t1, n1, z0), pt(t1, n1, z1), pt(t0, n1, z1)),
         (nx, ny, 0.0)),
        ((pt(t0, n0, z0), pt(t0, n1, z0), pt(t0, n1, z1), pt(t0, n0, z1)),
         (-ux, -uy, 0.0)),
        ((pt(t1, n0, z0), pt(t1, n1, z0), pt(t1, n1, z1), pt(t1, n0, z1)),
         (ux, uy, 0.0)),
        ((pt(t0, n0, z0), pt(t1, n0, z0), pt(t1, n1, z0), pt(t0, n1, z0)),
         (0.0, 0.0, -1.0)),
        ((pt(t0, n0, z1), pt(t1, n0, z1), pt(t1, n1, z1), pt(t0, n1, z1)),
         (0.0, 0.0, 1.0)),
    ]
    for pts, want in faces:
        add_quad_oriented(b, pts, want)


def add_abs_box(b, x0, x1, y0, y1, z0, z1):
    """世界坐标轴对齐闭合盒。"""
    p = {
        0: (x0, y0, z0), 1: (x1, y0, z0), 2: (x1, y1, z0), 3: (x0, y1, z0),
        4: (x0, y0, z1), 5: (x1, y0, z1), 6: (x1, y1, z1), 7: (x0, y1, z1),
    }
    faces = [
        ((0, 1, 5, 4), (0, -1, 0)),
        ((2, 3, 7, 6), (0, 1, 0)),
        ((3, 0, 4, 7), (-1, 0, 0)),
        ((1, 2, 6, 5), (1, 0, 0)),
        ((3, 2, 1, 0), (0, 0, -1)),
        ((4, 5, 6, 7), (0, 0, 1)),
    ]
    for idx, want in faces:
        add_quad_oriented(b, tuple(p[i] for i in idx), want)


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


def add_window_boxes(w, s, b_trim, tc, win_w, z0, z1):
    add_wall_box(b_trim, w, s, tc - win_w / 2.0 - 0.04,
                 tc + win_w / 2.0 + 0.04, 0.078, 0.155,
                 z0 - 0.035, z0 + 0.004)
    add_wall_box(b_trim, w, s, tc - win_w / 2.0 - 0.04,
                 tc + win_w / 2.0 + 0.04, 0.078, 0.125,
                 z1, z1 + 0.045)
    for sign in (-1, 1):
        tj = tc + sign * (win_w / 2.0 + 0.025)
        add_wall_box(b_trim, w, s, tj - 0.025, tj + 0.025,
                     0.078, 0.120, z0, z1)


def add_windows(w, s, style, b_details, b_trim):
    if style == "exterior":
        L = w["L"]
        if L < 0.68:
            return
        if L < 1.35:
            win_w = min(0.50, L - 0.24)
            if win_w >= 0.34:
                add_wall_quad(b_details, w, s, 0.0, win_w, 0.64, 1.14, 0.086,
                              tile=tile_uv(TILE_RECTS["win_small"]))
                add_window_boxes(w, s, b_trim, 0.0, win_w, 0.64, 1.14)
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
            add_window_boxes(w, s, b_trim, tc, win_w, 0.56, 1.46)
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
            add_window_boxes(w, s, b_trim, tc, win_w, 0.96, 1.32)


def add_signs(segments, b_details, base_np, W, H):
    defs = [
        ("Wall_22", -17.5, -0.13, (0, 1), 2.60, "sign_warehouse"),
        ("Wall_123", 22.90, 8.40, (1, 0), 2.15, "sign_b"),
        ("Wall_50", 8.40, -9.69, (0, 1), 1.95, "sign_b"),
    ]
    for wall_name, sx, sy, nhint, width, tile_name in defs:
        cands = []
        for w in segments:
            if w["name"] != wall_name:
                continue
            dot = w["nl"][0] * nhint[0] + w["nl"][1] * nhint[1]
            if abs(dot) < 0.5:
                continue
            tc = (sx - w["x"]) * w["u"][0] + (sy - w["y"]) * w["u"][1]
            dist = abs((sx - w["x"]) * w["nl"][0] + (sy - w["y"]) * w["nl"][1])
            if abs(tc) <= w["L"] / 2.0 + 1.0 and dist < 0.6:
                cands.append((abs(tc), w))
        if not cands:
            continue
        w = min(cands, key=lambda t: t[0])[1]
        s = 1 if (w["nl"][0] * nhint[0] + w["nl"][1] * nhint[1]) >= 0 else -1
        width = min(width, w["L"] - 0.14)
        if width < 0.60:
            continue
        tc = (sx - w["x"]) * w["u"][0] + (sy - w["y"]) * w["u"][1]
        margin = width / 2.0 + 0.06
        tc = max(-w["L"] / 2.0 + margin, min(w["L"] / 2.0 - margin, tc))
        h = width / 8.0
        add_wall_quad(b_details, w, s, tc, width, 1.50, 1.50 + h, 0.094,
                      tile=tile_uv(TILE_RECTS[tile_name]))


DOOR_SIGNS = {
    "Wall_108": ("sign_a", 1.40),
    "Wall_111": ("sign_b", 1.40),
    "Wall_118": ("sign_c", 1.40),
    "Wall_12": ("sign_loading", 1.80),
    "Wall_18": ("sign_loading", 1.20),
}


def find_doors(walls, base_np, W, H):
    def interior_votes(w, s):
        ux, uy = w["u"]
        nx, ny = w["nl"][0] * s, w["nl"][1] * s
        votes = 0
        for frac in (-0.30, 0.0, 0.30):
            for off in (0.35, 0.55, 0.75):
                x = w["x"] + ux * w["L"] * frac + nx * off
                y = w["y"] + uy * w["L"] * frac + ny * off
                px, py = world_to_px(x, y, W, H)
                ix, iy = int(round(px)), int(round(py))
                if 0 <= ix < W and 0 <= iy < H:
                    r_, g_, b_ = (int(v) for v in base_np[iy, ix])
                    if ((min(r_, g_, b_) > 226
                         and max(r_, g_, b_) - min(r_, g_, b_) < 35)
                            or (r_ > 185 and b_ > 195 and g_ < r_ - 2
                                and b_ > g_ + 10)):
                        votes += 1
        return votes

    by_name = {}
    for w in walls:
        by_name.setdefault(w["name"], []).append(w)
    doors = []
    for lintel in (w for w in walls if w["kind"] == "lintel"):
        link_walls = [w for w in by_name.get(lintel["name"], [])
                      if w["kind"] == "wall"]
        ref = max(link_walls, key=lambda w: w["L"]) if link_walls else lintel
        votes = {s: interior_votes(ref, s) for s in (1, -1)}
        if votes[1] != votes[-1]:
            s_out = 1 if votes[1] < votes[-1] else -1
        else:
            st = {s: sample_style(ref, s, base_np, W, H) for s in (1, -1)}
            ext = {s: st[s] in ("exterior", "warehouse_ext") for s in (1, -1)}
            if ext[1] and not ext[-1]:
                s_out = 1
            elif ext[-1] and not ext[1]:
                s_out = -1
            else:
                s_out = 1 if ext[1] else -1
        style = sample_style(ref, s_out, base_np, W, H)
        if style in ("interior", "warehouse_int"):
            style = "exterior" if not lintel["name"] == "Wall_12" else "warehouse_ext"
        # 计算该门洞在真实墙段之间的净开口（处理相邻墙段轻微伸入过梁范围的情况）
        ux, uy = lintel["u"]
        nx, ny = lintel["nl"]
        occupied = []
        for w in walls:
            if w["kind"] != "wall":
                continue
            if abs(w["u"][0] * ux + w["u"][1] * uy) < 0.99:
                continue
            dn = abs((w["x"] - lintel["x"]) * nx + (w["y"] - lintel["y"]) * ny)
            if dn > 0.35:
                continue
            tc = (w["x"] - lintel["x"]) * ux + (w["y"] - lintel["y"]) * uy
            a, b = tc - w["L"] / 2.0, tc + w["L"] / 2.0
            a = max(a, -lintel["L"] / 2.0)
            b = min(b, lintel["L"] / 2.0)
            if b > a + 1e-6:
                occupied.append((a, b))
        occupied.sort()
        merged = []
        for a, b in occupied:
            if merged and a <= merged[-1][1] + 1e-5:
                merged[-1] = (merged[-1][0], max(merged[-1][1], b))
            else:
                merged.append((a, b))
        gaps = []
        cur = -lintel["L"] / 2.0
        for a, b in merged:
            if a > cur + 1e-4:
                gaps.append((cur, a))
            cur = max(cur, b)
        if cur < lintel["L"] / 2.0 - 1e-4:
            gaps.append((cur, lintel["L"] / 2.0))
        if gaps:
            # 选离过梁中心最近、且宽度合理的净开口
            ga, gb = min(gaps, key=lambda g: abs((g[0] + g[1]) / 2.0))
            clear_w = gb - ga
            mid = (ga + gb) / 2.0
        else:
            clear_w = lintel["L"]
            mid = 0.0
        door = dict(lintel)
        door.update({
            "x": lintel["x"] + ux * mid,
            "y": lintel["y"] + uy * mid,
            "door_w": clear_w,
            "door_h": lintel["z0"],
            "s_out": s_out,
            "style": style,
        })
        doors.append(door)
    return doors


def add_door_portal(door, b_details, b_trim, b_accent, b_base, base_np, W, H):
    w = door
    s = door["s_out"]
    dw = door["door_w"]
    dh = door["door_h"]
    # 门框：立柱位于洞口净宽之外，门楣位于 2.0 m 之上
    for sign in (-1, 1):
        tc = sign * (dw / 2.0 + 0.065)
        add_wall_box(b_trim, w, s, tc - 0.050, tc + 0.050,
                     0.072, 0.155, 0.0, dh + 0.06)
    add_wall_box(b_trim, w, s, -(dw / 2.0 + 0.115), dw / 2.0 + 0.115,
                 0.072, 0.155, dh, dh + 0.06)
    # 门槛石（极薄，不阻挡通行视觉）
    add_wall_box(b_trim, w, s, -(dw / 2.0 + 0.20), dw / 2.0 + 0.20,
                 0.072, 0.42, 0.0, 0.016)
    # 雨棚（位于 2.0 m 洞口之上）
    cw = dw / 2.0 + 0.30
    add_wall_box(b_accent, w, s, -cw, cw, 0.072, 0.50, 2.06, 2.13)
    add_wall_box(b_trim, w, s, -cw - 0.015, cw + 0.015,
                 0.49, 0.525, 2.052, 2.138)
    # 雨棚牛腿（位于洞口两侧之外）
    for sign in (-1, 1):
        tc = sign * (dw / 2.0 + 0.18)
        add_wall_box(b_trim, w, s, tc - 0.035, tc + 0.035,
                     0.072, 0.30, 1.93, 2.06)
    # 门头标识牌（装在雨棚前缘上方）
    spec = DOOR_SIGNS.get(door["name"])
    if spec is not None:
        tile_name, sw = spec
        sw = max(0.80, min(sw, cw * 2.0 - 0.12))
        sh = sw / 8.0
        add_wall_box(b_trim, w, s, -sw / 2.0 - 0.04, sw / 2.0 + 0.04,
                     0.50, 0.536, 2.035, 2.035 + sh + 0.055)
        add_wall_quad(b_details, w, s, 0.0, sw, 2.06, 2.06 + sh, 0.538,
                      tile=tile_uv(TILE_RECTS[tile_name]))


def dilate_mask(mask, n=1):
    out = mask.copy()
    for _ in range(n):
        m = out.copy()
        m[1:, :] |= out[:-1, :]
        m[:-1, :] |= out[1:, :]
        m[:, 1:] |= out[:, :-1]
        m[:, :-1] |= out[:, 1:]
        out = m
    return out


def build_roof_mask(walls, cell=0.15):
    xmin, ymin = -30.0, -20.0
    nx = int(round(60.0 / cell))
    ny = int(round(40.0 / cell))
    blocked = np.zeros((ny, nx), dtype=bool)

    def mark_box(w):
        ux, uy = w["u"]
        hx, hy = w["L"] / 2.0, w["W"] / 2.0
        xs = []
        ys = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                xs.append(w["x"] + sx * hx * ux + sy * hy * w["nl"][0])
                ys.append(w["y"] + sx * hx * uy + sy * hy * w["nl"][1])
        i0 = max(0, int(math.floor((min(xs) - xmin) / cell)))
        i1 = min(nx - 1, int(math.floor((max(xs) - xmin) / cell)))
        j0 = max(0, int(math.floor((min(ys) - ymin) / cell)))
        j1 = min(ny - 1, int(math.floor((max(ys) - ymin) / cell)))
        # 仅标记有向矩形内的格子（不能直接用旋转墙的 AABB，否则斜墙会大面积遮挡内部）
        xs_c = xmin + (np.arange(i0, i1 + 1) + 0.5) * cell
        ys_c = ymin + (np.arange(j0, j1 + 1) + 0.5) * cell
        dx = xs_c[None, :] - w["x"]
        dy = ys_c[:, None] - w["y"]
        t = dx * ux + dy * uy
        n = dx * w["nl"][0] + dy * w["nl"][1]
        hit = ((np.abs(t) <= hx + cell * 0.5)
               & (np.abs(n) <= hy + cell * 0.5))
        blocked[j0:j1 + 1, i0:i1 + 1] |= hit

    for w in walls:
        if w["kind"] in ("wall", "lintel"):
            mark_box(w)
    blocked = dilate_mask(blocked, 2)

    outside = np.zeros_like(blocked)
    dq = deque()

    def seed(j, i):
        if 0 <= j < ny and 0 <= i < nx and not blocked[j, i] and not outside[j, i]:
            outside[j, i] = True
            dq.append((j, i))

    for i in range(nx):
        seed(0, i)
        seed(ny - 1, i)
    for j in range(ny):
        seed(j, 0)
        seed(j, nx - 1)
    while dq:
        j, i = dq.popleft()
        if j > 0 and not blocked[j - 1, i] and not outside[j - 1, i]:
            outside[j - 1, i] = True
            dq.append((j - 1, i))
        if j + 1 < ny and not blocked[j + 1, i] and not outside[j + 1, i]:
            outside[j + 1, i] = True
            dq.append((j + 1, i))
        if i > 0 and not blocked[j, i - 1] and not outside[j, i - 1]:
            outside[j, i - 1] = True
            dq.append((j, i - 1))
        if i + 1 < nx and not blocked[j, i + 1] and not outside[j, i + 1]:
            outside[j, i + 1] = True
            dq.append((j, i + 1))
    free_interior = (~blocked) & (~outside)

    seen = np.zeros_like(free_interior)
    interior = np.zeros_like(free_interior)
    for j0 in range(ny):
        for i0 in range(nx):
            if not free_interior[j0, i0] or seen[j0, i0]:
                continue
            comp = []
            q = deque([(j0, i0)])
            seen[j0, i0] = True
            while q:
                j, i = q.popleft()
                comp.append((j, i))
                for dj, di in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    jj, ii = j + dj, i + di
                    if (0 <= jj < ny and 0 <= ii < nx and free_interior[jj, ii]
                            and not seen[jj, ii]):
                        seen[jj, ii] = True
                        q.append((jj, ii))
            if len(comp) >= 40:
                for j, i in comp:
                    interior[j, i] = True
    roof = dilate_mask(interior, 6)
    return roof, interior, cell, xmin, ymin


def mask_to_rects(mask, cell, xmin, ymin):
    ny, nx = mask.shape
    active = {}
    rects = []
    for j in range(ny):
        row = mask[j]
        runs = []
        i = 0
        while i < nx:
            if row[i]:
                k = i
                while k < nx and row[k]:
                    k += 1
                runs.append((i, k - 1))
                i = k
            else:
                i += 1
        new_active = {}
        for run in runs:
            new_active[run] = active.get(run, j)
        for run, js in active.items():
            if run not in new_active:
                i0, i1 = run
                rects.append((xmin + i0 * cell, xmin + (i1 + 1) * cell,
                              ymin + js * cell, ymin + j * cell))
        active = new_active
    for run, js in active.items():
        i0, i1 = run
        rects.append((xmin + i0 * cell, xmin + (i1 + 1) * cell,
                      ymin + js * cell, ymin + ny * cell))
    return rects


def add_roofs_and_units(walls, base_img, b_base, b_trim):
    roof, interior, cell, xmin, ymin = build_roof_mask(walls)
    rects = mask_to_rects(roof, cell, xmin, ymin)
    for x0, x1, y0, y1 in rects:
        add_abs_box(b_base, x0, x1, y0, y1, 2.44, 2.52)
    ny, nx = interior.shape
    seen = np.zeros_like(interior)
    units = []
    for j0 in range(ny):
        for i0 in range(nx):
            if not interior[j0, i0] or seen[j0, i0]:
                continue
            comp = []
            q = deque([(j0, i0)])
            seen[j0, i0] = True
            while q:
                j, i = q.popleft()
                comp.append((j, i))
                for dj, di in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    jj, ii = j + dj, i + di
                    if (0 <= jj < ny and 0 <= ii < nx and interior[jj, ii]
                            and not seen[jj, ii]):
                        seen[jj, ii] = True
                        q.append((jj, ii))
            if len(comp) < 60:
                continue
            cj = sum(p[0] for p in comp) / len(comp)
            ci = sum(p[1] for p in comp) / len(comp)
            comp.sort(key=lambda p: (p[0] - cj) ** 2 + (p[1] - ci) ** 2)
            for j, i in comp:
                if (1 <= j < ny - 1 and 1 <= i < nx - 1
                        and interior[j - 1:j + 2, i - 1:i + 2].all()):
                    units.append((xmin + (i + 0.5) * cell,
                                  ymin + (j + 0.5) * cell))
                    break
    for idx, (ux, uy) in enumerate(units[:8]):
        L, Wd, H = (0.46, 0.34, 0.24) if idx % 2 == 0 else (0.36, 0.30, 0.20)
        add_abs_box(b_base, ux - L / 2.0 - 0.025, ux + L / 2.0 + 0.025,
                    uy - Wd / 2.0 - 0.025, uy + Wd / 2.0 + 0.025,
                    2.50, 2.54)
        add_abs_box(b_trim, ux - L / 2.0, ux + L / 2.0,
                    uy - Wd / 2.0, uy + Wd / 2.0,
                    2.54, 2.54 + H)
        add_abs_box(b_base, ux - L / 2.0 + 0.05, ux + L / 2.0 - 0.05,
                    uy - Wd / 2.0 + 0.05, uy + Wd / 2.0 - 0.05,
                    2.54 + H, 2.54 + H + 0.02)
    return len(rects), len(units)


def add_downspouts_and_units(segments, doors, base_np, W, H, b_base, b_trim):
    pipe_cands = []
    ac_cands = []
    for w in segments:
        if w["L"] < 1.2:
            continue
        ext_s = [s for s in (1, -1)
                 if sample_style(w, s, base_np, W, H)
                 in ("exterior", "warehouse_ext")]
        if not ext_s:
            continue
        s = ext_s[0]
        for end in (-1, 1):
            tc = end * (w["L"] / 2.0 - 0.10)
            px = w["x"] + w["u"][0] * tc
            py = w["y"] + w["u"][1] * tc
            ok = True
            for d in doors:
                du = abs((px - d["x"]) * d["u"][0] + (py - d["y"]) * d["u"][1])
                dn = abs((px - d["x"]) * d["nl"][0] + (py - d["y"]) * d["nl"][1])
                if du < d["door_w"] / 2.0 + 0.35 and dn < 0.55:
                    ok = False
                    break
            if ok:
                pipe_cands.append((round(px, 2), round(py, 2), w, s, tc))
        if w["L"] >= 2.2:
            for end in (-1, 1):
                tc = end * (w["L"] / 2.0 - 0.55)
                px = w["x"] + w["u"][0] * tc
                py = w["y"] + w["u"][1] * tc
                ok = True
                for d in doors:
                    du = abs((px - d["x"]) * d["u"][0] + (py - d["y"]) * d["u"][1])
                    dn = abs((px - d["x"]) * d["nl"][0] + (py - d["y"]) * d["nl"][1])
                    if du < d["door_w"] / 2.0 + 0.45 and dn < 0.55:
                        ok = False
                        break
                if ok:
                    ac_cands.append((round(px, 2), round(py, 2), w, s, tc))
    pipe_cands.sort(key=lambda t: (t[0], t[1]))
    stride = max(1, len(pipe_cands) // 14)
    selected = pipe_cands[::stride][:14]
    for _px, _py, w, s, tc in selected:
        add_wall_box(b_base, w, s, tc - 0.035, tc + 0.035,
                     0.085, 0.140, 0.18, 2.50)
        add_wall_box(b_base, w, s, tc - 0.055, tc + 0.055,
                     0.085, 0.175, 2.42, 2.52)
        for z in (0.85, 1.70):
            add_wall_box(b_trim, w, s, tc - 0.052, tc + 0.052,
                         0.078, 0.145, z - 0.025, z + 0.025)
    ac_cands.sort(key=lambda t: (t[0], t[1]))
    stride = max(1, len(ac_cands) // 5)
    ac_sel = ac_cands[::stride][:5]
    for _px, _py, w, s, tc in ac_sel:
        add_wall_box(b_trim, w, s, tc - 0.23, tc + 0.23,
                     0.078, 0.260, 1.94, 2.30)
        add_wall_box(b_base, w, s, tc - 0.19, tc + 0.19,
                     0.258, 0.275, 1.98, 2.26)
        add_wall_box(b_base, w, s, tc - 0.23, tc + 0.23,
                     0.078, 0.235, 1.91, 1.94)
    return len(selected), len(ac_sel)


def _tri_box_overlap(v0, v1, v2, lo, hi):
    """SAT: 三角形与轴对齐盒（door 局部坐标）。"""
    c = [(lo[i] + hi[i]) * 0.5 for i in range(3)]
    h = [(hi[i] - lo[i]) * 0.5 for i in range(3)]
    verts = [[p[i] - c[i] for i in range(3)] for p in (v0, v1, v2)]
    for i in range(3):
        vals = [p[i] for p in verts]
        if min(vals) > h[i] or max(vals) < -h[i]:
            return False
    e = [[verts[1][i] - verts[0][i] for i in range(3)],
         [verts[2][i] - verts[1][i] for i in range(3)],
         [verts[0][i] - verts[2][i] for i in range(3)]]

    def dot(a, b):
        return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]

    def cross(a, b):
        return (a[1] * b[2] - a[2] * b[1],
                a[2] * b[0] - a[0] * b[2],
                a[0] * b[1] - a[1] * b[0])

    axes = [cross(e[0], e[1])]
    for edge in e:
        for bx in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
            axes.append(cross(edge, bx))
    for a in axes:
        if max(abs(a[0]), abs(a[1]), abs(a[2])) < 1e-9:
            continue
        r = h[0] * abs(a[0]) + h[1] * abs(a[1]) + h[2] * abs(a[2])
        vals = [dot(a, p) for p in verts]
        if min(vals) > r or max(vals) < -r:
            return False
    return True


def validate_door_clearance(doors, builders):
    for d in doors:
        ux, uy = d["u"]
        nx, ny = d["nl"]
        lo = (-d["door_w"] / 2.0 + 0.02, -0.20, 0.025)
        hi = (d["door_w"] / 2.0 - 0.02, 0.20, d["door_h"] - 0.02)
        hits = 0
        examples = []
        for bi, b in enumerate(builders):
            for base, count in b.f:
                idx = [base - 1 + k for k in range(count)]
                p3 = []
                for k in idx:
                    p = b.v[k]
                    dx, dy = p[0] - d["x"], p[1] - d["y"]
                    p3.append((dx * ux + dy * uy, dx * nx + dy * ny, p[2]))
                for k in range(1, count - 1):
                    if _tri_box_overlap(p3[0], p3[k], p3[k + 1], lo, hi):
                        hits += 1
                        if len(examples) < 3:
                            examples.append((bi, tuple(
                                round(v, 3) for v in b.v[idx[0]])))
                        break
        if hits:
            raise RuntimeError(
                f"door clearance violated: {d['name']} ({hits} triangles) "
                f"examples={examples}")
    return len(doors)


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

    segments = [w for w in walls if w["kind"] == "wall"]
    lintels = [w for w in walls if w["kind"] == "lintel"]
    doors = find_doors(walls, base_np, W, H)
    style_counts = {}
    for w in segments:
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
            add_windows(w, s, style, b_details, b_trim)
        paint = b_concrete if styles[1].startswith("warehouse") else b_plaster
        for end in (-1, 1):
            add_end_cap(paint, w, end, 0.0, 2.5, 0.0005)
        # 女儿墙压顶
        add_wall_box(b_trim, w, 1, -w["L"] / 2.0 - 0.025,
                     w["L"] / 2.0 + 0.025, -w["W"] / 2.0 - 0.03,
                     w["W"] / 2.0 + 0.03, 2.50, 2.57)
    for w in lintels:
        styles = {}
        for s in (1, -1):
            style = sample_style(w, s, base_np, W, H)
            styles[s] = style
            style_counts[style] = style_counts.get(style, 0) + 1
            is_wh = style.startswith("warehouse")
            paint = b_concrete if is_wh else b_plaster
            add_wall_quad(paint, w, s, 0.0, w["L"], w["z0"], w["z1"], 0.078)
            add_wall_quad(b_trim, w, s, 0.0, w["L"], 2.34, 2.50, 0.090)
        paint = b_concrete if styles[1].startswith("warehouse") else b_plaster
        for end in (-1, 1):
            add_end_cap(paint, w, end, w["z0"], w["z1"], 0.0005)
        add_wall_box(b_trim, w, 1, -w["L"] / 2.0 - 0.025,
                     w["L"] / 2.0 + 0.025, -w["W"] / 2.0 - 0.03,
                     w["W"] / 2.0 + 0.03, 2.50, 2.57)
    for d in doors:
        add_door_portal(d, b_details, b_trim, b_accent, b_base,
                        base_np, W, H)
    add_signs(segments, b_details, base_np, W, H)
    n_roof_rects, n_roof_units = add_roofs_and_units(
        walls, base_img, b_base, b_trim)
    n_pipes, n_ac = add_downspouts_and_units(
        segments, doors, base_np, W, H, b_base, b_trim)
    n_doors = validate_door_clearance(
        doors, [b_plaster, b_concrete, b_trim, b_base, b_accent, b_details])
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
    print(f"[build_campus_scene] styles={style_counts} segments={len(segments)} "
          f"lintels={len(lintels)} doors={n_doors} door_clearance=pass "
          f"roof_rects={n_roof_rects} roof_units={n_roof_units} "
          f"pipes={n_pipes} ac={n_ac} far_trees={n_far} "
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
    print(f"[build_campus_scene] ground={out_path} {enhanced.size} wall_boxes={len(walls)}")


if __name__ == "__main__":
    main()
