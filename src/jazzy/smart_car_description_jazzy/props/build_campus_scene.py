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

ATLAS_W, ATLAS_H = 4096, 2048
ATLAS_SCALE = 2
ATLAS_LOGICAL_W = ATLAS_W // ATLAS_SCALE
ATLAS_LOGICAL_H = ATLAS_H // ATLAS_SCALE
BUILD_ROOFS = False
SCENE_COLLISIONS = []
TILE_RECTS = {
    "win_plaster":   (0, 0, 448, 448),
    "win_plaster_b": (448, 0, 448, 448),
    "win_industrial": (0, 448, 768, 256),
    "win_small":     (768, 448, 256, 256),
    "hazard":        (0, 720, 384, 64),
    "flowerbox":     (400, 720, 512, 64),
    "vent":          (928, 720, 176, 112),
    "poster_a":      (0, 800, 128, 192),
    "poster_b":      (144, 800, 128, 192),
    "lamp_lens":     (288, 800, 64, 48),
    "banner_a":      (352, 792, 128, 200),
    "banner_b":      (480, 792, 128, 200),
    "wayfind_a":     (624, 784, 256, 96),
    "wayfind_b":     (624, 888, 256, 96),
    "scoreboard":    (1104, 784, 384, 176),
    "bay_1":         (1504, 784, 96, 64),
    "bay_2":         (1616, 784, 96, 64),
    "bay_3":         (1728, 784, 96, 64),
    "floor_ids":     (1504, 880, 520, 72),
    "ev_screen":     (1104, 960, 96, 64),
    "lily_pink":     (1216, 960, 96, 64),
    "lily_white":    (1328, 960, 96, 64),
    "petal_pink":    (1254, 986, 10, 10),
    "petal_white":   (1366, 986, 10, 10),
    "petal_yellow":  (1261, 988, 8, 8),
    "vending":       (1024, 0, 128, 192),
    "books":         (1024, 196, 128, 96),
    "fire_cab":      (1024, 296, 96, 128),
    "floor_hatch":   (1024, 428, 128, 80),
    "track_lanes":   (1024, 512, 128, 128),
    "floor_line":    (1024, 704, 32, 16),
    "slide_screen":  (896, 0, 128, 64),
    "whiteboard":    (896, 72, 128, 64),
    "notice_board":  (896, 144, 128, 64),
    "safety_board":  (896, 216, 128, 64),
    "monitor_ui":    (896, 288, 96, 64),
    "clock_face":    (896, 360, 64, 64),
    "flag_a":        (1424, 960, 96, 64),
    "flag_b":        (1528, 960, 96, 64),
    "flag_c":        (1632, 960, 96, 64),
    "hazard_post":   (1736, 960, 64, 64),
}
for _fi, _fn in enumerate(("floor_a", "floor_b", "floor_c", "floor_wh", "floor_b2")):
    TILE_RECTS[_fn] = (1504 + _fi * 104, 880, 104, 72)
for _li in range(4):
    TILE_RECTS[f"lane_{_li + 1}"] = (
        1024 + (_li % 2) * 64, 512 + (_li // 2) * 64, 64, 64)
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


class ScaledDraw:
    """在 2x 物理画布上用逻辑坐标绘制，保持图集版式并输出高清矢量细节。"""

    def __init__(self, image, scale):
        self.scale = scale
        self._draw = ImageDraw.Draw(image)
        self._fonts = {}

    def _xy(self, xy, rect=False):
        s = self.scale
        if not xy:
            return xy
        if isinstance(xy[0], (int, float)):
            if rect and len(xy) == 4:
                return [xy[0] * s, xy[1] * s,
                        (xy[2] + 1) * s - 1, (xy[3] + 1) * s - 1]
            return [float(v) * s for v in xy]
        if rect and len(xy) == 2 and len(xy[0]) == 2:
            return [(xy[0][0] * s, xy[0][1] * s),
                    ((xy[1][0] + 1) * s - 1, (xy[1][1] + 1) * s - 1)]
        return [(p[0] * s, p[1] * s) for p in xy]

    def _kw(self, kw):
        width = kw.get("width")
        if width is None:
            kw["width"] = self.scale
        else:
            kw["width"] = max(1, int(round(width * self.scale)))
        return kw

    def _font_kw(self, kw):
        font = kw.get("font")
        if font is not None and hasattr(font, "size"):
            size = max(1, int(round(font.size * self.scale)))
            if size not in self._fonts:
                self._fonts[size] = cjk_font(size)
            kw["font"] = self._fonts[size]
        return kw

    def rectangle(self, xy, *args, **kw):
        self._draw.rectangle(self._xy(xy, rect=True), *args, **self._kw(kw))

    def line(self, xy, *args, **kw):
        self._draw.line(self._xy(xy), *args, **self._kw(kw))

    def polygon(self, xy, *args, **kw):
        self._draw.polygon(self._xy(xy), *args, **kw)

    def ellipse(self, xy, *args, **kw):
        self._draw.ellipse(self._xy(xy, rect=True), *args, **self._kw(kw))

    def arc(self, xy, start, end, *args, **kw):
        self._draw.arc(self._xy(xy, rect=True), start, end,
                       *args, **self._kw(kw))

    def point(self, xy, *args, **kw):
        self._draw.point(self._xy(xy), *args, **kw)

    def text(self, xy, text, *args, **kw):
        self._draw.text(self._xy(xy), text, *args, **self._font_kw(kw))

    def textbbox(self, xy, text, *args, **kw):
        bb = self._draw.textbbox(self._xy(xy), text, *args,
                                 **self._font_kw(kw))
        return tuple(v / self.scale for v in bb)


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
        tile = Image.new("RGB", (w * ATLAS_SCALE, h * ATLAS_SCALE),
                         (176, 172, 161))
        info = type("TileInfo", (), {"size": (w, h)})()
        drawer(info, ScaledDraw(tile, ATLAS_SCALE))
        im.paste(tile, (x * ATLAS_SCALE, y * ATLAS_SCALE))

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

    def hazard(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(30, 29, 26))
        for x in range(-h, w + h, 56):
            d.polygon([(x, h), (x + 28, h), (x + 28 + h, 0), (x + h, 0)],
                      fill=(232, 185, 56))

    make_tile("hazard", hazard)

    def flowerbox(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(48, 82, 44))
        rnd = random.Random(20261221)
        for _ in range(32):
            cx = rnd.randint(14, w - 14)
            cy = rnd.randint(8, h - 10)
            rx = rnd.randint(10, 24)
            ry = rnd.randint(6, 13)
            col = rnd.choice([(62, 110, 48), (78, 128, 54), (42, 91, 45),
                              (92, 139, 56)])
            d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col)
        for i in range(18):
            cx = 18 + (i * 131) % (w - 36)
            cy = 12 + (i * 47) % (h - 26)
            col = ((228, 92, 92), (242, 196, 78), (244, 238, 222),
                   (198, 130, 206))[i % 4]
            d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=col)

    make_tile("flowerbox", flowerbox)

    def vent(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(50, 58, 64))
        d.rectangle([7, 7, w - 8, h - 8], fill=(25, 30, 34))
        for k in range(6):
            y0 = 15 + k * 15
            d.rectangle([12, y0, w - 13, y0 + 10], fill=(91, 102, 108))
            d.line([(12, y0 + 11), (w - 13, y0 + 11)], fill=(20, 24, 27),
                   width=2)
        d.rectangle([w // 2 - 3, 10, w // 2 + 3, h - 11],
                    fill=(58, 66, 72))

    make_tile("vent", vent)

    def poster(tile, d, accent, light):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(66, 64, 60))
        d.rectangle([7, 7, w - 8, h - 8], fill=(232, 226, 212))
        d.rectangle([7, 7, w - 8, 42], fill=accent)
        d.rectangle([20, 16, w - 21, 25], fill=(242, 238, 226))
        d.rectangle([20, 30, w - 52, 36], fill=light)
        d.rectangle([18, 54, w - 19, 112], fill=light)
        d.polygon([(18, 112), (w - 19, 112), (w - 19, 86), (92, 68),
                   (48, 96), (18, 82)], fill=accent)
        for k, yy in enumerate((126, 140, 154, 170)):
            d.rectangle([20, yy, w - 20 - (k % 2) * 26, yy + 7],
                        fill=(132, 128, 118))

    make_tile("poster_a",
              lambda tile, d: poster(tile, d, (46, 98, 134), (178, 208, 218)))
    make_tile("poster_b",
              lambda tile, d: poster(tile, d, (140, 68, 54), (218, 188, 152)))

    def lamp_lens(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(54, 58, 60))
        d.rectangle([5, 5, w - 6, h - 6], fill=(252, 236, 166))
        d.rectangle([12, 11, w - 13, h - 12], fill=(255, 250, 218))

    make_tile("lamp_lens", lamp_lens)

    def banner(tile, d, dark, light, accent):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=dark)
        d.rectangle([6, 6, w - 7, h - 7], outline=light, width=4)
        d.rectangle([14, 14, w - 15, 46], fill=accent)
        d.ellipse([w // 2 - 26, 66, w // 2 + 26, 118], fill=light)
        d.polygon([(w // 2, 72), (w // 2 - 16, 100), (w // 2 - 4, 100),
                   (w // 2 - 10, 124), (w // 2 + 18, 92),
                   (w // 2 + 4, 92), (w // 2 + 12, 72)], fill=dark)
        for k in range(4):
            yy = 140 + k * 12
            d.line([(18, yy), (w - 18, yy + (k % 2) * 4)], fill=light, width=4)
        d.rectangle([18, h - 24, w - 19, h - 12], fill=accent)

    make_tile("banner_a",
              lambda tile, d: banner(tile, d, (24, 46, 60), (232, 232, 220), (62, 132, 150)))
    make_tile("banner_b",
              lambda tile, d: banner(tile, d, (64, 38, 38), (240, 232, 214), (184, 104, 62)))

    def wayfind(tile, d, bg, accent, arrow_sign):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=bg)
        d.rectangle([4, 4, w - 5, h - 5], outline=(232, 234, 228), width=3)
        d.rectangle([10, 10, 20, h - 11], fill=accent)
        cy = h // 2
        if arrow_sign > 0:
            d.rectangle([64, cy - 8, 154, cy + 8], fill=(238, 238, 228))
            d.polygon([(154, cy - 24), (198, cy), (154, cy + 24)],
                      fill=(238, 238, 228))
            d.rectangle([34, cy - 22, 54, cy + 22], fill=accent)
        else:
            d.rectangle([98, cy - 8, 188, cy + 8], fill=(238, 238, 228))
            d.polygon([(98, cy - 24), (54, cy), (98, cy + 24)],
                      fill=(238, 238, 228))
            d.rectangle([198, cy - 22, 218, cy + 22], fill=accent)
        d.rectangle([28, 16, 40, 28], fill=(210, 212, 204))
        d.rectangle([216, h - 30, 228, h - 18], fill=(210, 212, 204))

    make_tile("wayfind_a",
              lambda tile, d: wayfind(tile, d, (34, 54, 62), (92, 162, 178), 1))
    make_tile("wayfind_b",
              lambda tile, d: wayfind(tile, d, (46, 64, 52), (184, 152, 76), -1))

    def scoreboard(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(38, 45, 48))
        d.rectangle([8, 8, w - 9, h - 9], fill=(20, 31, 29))
        d.rectangle([20, 18, w - 21, 44], fill=(34, 62, 48))
        for k in range(8):
            x0 = 26 + k * 42
            d.rectangle([x0, 26, x0 + 24, 36], fill=(106, 146, 104))
        f_word = cjk_font(30)
        f_score = cjk_font(46)
        cy = h // 2 + 12
        d.text((56, cy), "HOME", font=f_word, fill=(242, 236, 212),
               anchor="mm")
        d.text((w // 2, cy), "0 : 0", font=f_score, fill=(242, 236, 212),
               anchor="mm")
        d.text((w - 58, cy), "GUEST", font=f_word, fill=(242, 236, 212),
               anchor="mm")
        d.rectangle([16, h - 26, w - 17, h - 14], fill=(128, 56, 46))

    make_tile("scoreboard", scoreboard)

    def bay_number(tile, d, label):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(74, 76, 77))
        rnd = random.Random(7100 + int(label))
        for _ in range(70):
            x = rnd.randint(2, w - 3)
            y = rnd.randint(2, h - 3)
            c = rnd.randint(62, 86)
            d.point((x, y), fill=(c, c + 1, c + 1))
        font = cjk_font(46)
        d.text((w // 2, h // 2 + 1), label, font=font,
               fill=(226, 226, 216), anchor="mm")

    make_tile("bay_1", lambda tile, d: bay_number(tile, d, "01"))
    make_tile("bay_2", lambda tile, d: bay_number(tile, d, "02"))
    make_tile("bay_3", lambda tile, d: bay_number(tile, d, "03"))

    def floor_ids(tile, d):
        w, h = tile.size
        labels = ("A 栋", "B 栋", "C 栋", "仓储", "B2")
        bgs = ((186, 200, 211), (185, 205, 195), (212, 194, 190),
               (197, 200, 203), (207, 199, 182))
        accents = ((58, 94, 122), (48, 104, 94), (124, 62, 54),
                   (70, 78, 86), (96, 86, 54))
        font = cjk_font(28)
        for i, label in enumerate(labels):
            x0 = i * 104
            d.rectangle([x0, 0, x0 + 103, h - 1], fill=bgs[i])
            d.rectangle([x0 + 3, 3, x0 + 100, h - 4],
                        outline=tuple(max(0, v - 34) for v in bgs[i]), width=2)
            d.rectangle([x0 + 8, 8, x0 + 14, h - 9], fill=accents[i])
            d.text((x0 + 60, h // 2), label, font=font,
                   fill=(66, 76, 84), anchor="mm")

    make_tile("floor_ids", floor_ids)

    def ev_screen(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(21, 28, 31))
        d.rectangle([4, 4, w - 5, h - 5], outline=(74, 92, 98), width=2)
        d.polygon([(54, 8), (30, 34), (46, 34), (38, 57), (68, 28),
                   (51, 28), (60, 8)], fill=(244, 214, 94))
        d.rectangle([10, h - 13, 32, h - 7], fill=(86, 184, 122))

    make_tile("ev_screen", ev_screen)

    def water_lily(tile, d, petal, petal_light):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(149, 214, 243))
        for k in range(3):
            d.arc([6 + k * 8, 8 + k * 4, 40 + k * 8, 30 + k * 4],
                  205, 325, fill=(181, 228, 247), width=2)
        d.ellipse([10, 15, 86, 50], fill=(54, 114, 58))
        d.ellipse([14, 18, 82, 47], fill=(72, 138, 64))
        d.polygon([(82, 32), (60, 27), (60, 36)], fill=(149, 214, 243))
        cx, cy = 49, 32
        for k in range(6):
            a = math.pi * 2 * k / 6.0
            px = cx + 11 * math.cos(a)
            py = cy + 7 * math.sin(a)
            d.ellipse([px - 8, py - 5, px + 8, py + 5], fill=petal)
        for k in range(5):
            a = math.pi * 2 * (k + 0.5) / 5.0
            px = cx + 6 * math.cos(a)
            py = cy + 4 * math.sin(a)
            d.ellipse([px - 5, py - 3, px + 5, py + 3], fill=petal_light)
        d.ellipse([cx - 5, cy - 4, cx + 5, cy + 4], fill=(242, 204, 78))

    make_tile("lily_pink",
              lambda tile, d: water_lily(tile, d, (234, 132, 168), (248, 190, 208)))
    make_tile("lily_white",
              lambda tile, d: water_lily(tile, d, (242, 240, 230), (252, 250, 242)))

    def vending(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(30, 44, 54))
        d.rectangle([0, 0, w - 1, 30], fill=(42, 118, 136))
        f = cjk_font(20)
        d.text((w // 2, 15), "DRINKS", font=f, fill=(240, 240, 232),
               anchor="mm")
        d.rectangle([8, 38, 88, 148], fill=(15, 24, 29))
        rnd = random.Random(8301)
        cols = ((210, 74, 66), (68, 132, 196), (232, 180, 66),
                (94, 168, 98), (228, 224, 206), (182, 112, 196))
        for row in range(3):
            y0 = 46 + row * 35
            d.rectangle([11, y0 + 24, 85, y0 + 26], fill=(72, 82, 86))
            x = 15
            while x < 82:
                bw = rnd.choice([8, 10, 12])
                c = cols[rnd.randrange(len(cols))]
                d.rectangle([x, y0 + 2, min(82, x + bw), y0 + 24], fill=c)
                d.rectangle([x + 1, y0, min(82, x + bw - 1), y0 + 4],
                            fill=(224, 220, 206))
                x += bw + 3
        d.rectangle([96, 42, 119, 76], fill=(20, 30, 35))
        d.rectangle([101, 47, 115, 58], fill=(82, 188, 132))
        for k in range(3):
            d.rectangle([99, 66 + k * 11, 117, 72 + k * 11],
                        fill=(76, 88, 94))
        d.rectangle([96, 96, 119, 122], fill=(18, 26, 30))
        d.rectangle([101, 102, 115, 116], fill=(226, 196, 82))
        d.rectangle([16, 156, 86, 178], fill=(12, 17, 20))
        d.rectangle([18, 158, 84, 164], fill=(86, 98, 102))
        d.rectangle([8, 180, w - 9, h - 5], fill=(20, 27, 31))

    make_tile("vending", vending)

    def books(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(40, 30, 22))
        rnd = random.Random(8302)
        cols = ((150, 62, 54), (64, 102, 146), (74, 126, 84),
                (188, 148, 66), (206, 196, 174), (116, 82, 134),
                (58, 122, 128), (166, 100, 62))
        for row in range(4):
            ybase = row * 24
            d.rectangle([0, ybase + 21, w - 1, ybase + 23], fill=(24, 17, 12))
            x = 2
            while x < w - 3:
                bw = rnd.choice([5, 6, 7, 8, 9])
                bh = rnd.randint(14, 20)
                c = cols[rnd.randrange(len(cols))]
                d.rectangle([x, ybase + 21 - bh, min(w - 3, x + bw - 1),
                             ybase + 20], fill=c)
                if rnd.random() < 0.45:
                    d.line([(x + 1, ybase + 21 - bh + 3),
                            (min(w - 4, x + bw - 2), ybase + 21 - bh + 3)],
                           fill=(224, 218, 198), width=1)
                x += bw + 1

    make_tile("books", books)

    def fire_cab(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(44, 48, 50))
        d.rectangle([5, 5, w - 6, h - 6], fill=(158, 42, 36))
        d.rectangle([10, 10, w - 11, h - 11], outline=(222, 210, 196), width=2)
        d.rectangle([38, 30, 58, 92], fill=(238, 236, 228))
        d.rectangle([42, 22, 54, 32], fill=(238, 236, 228))
        d.rectangle([36, 20, 60, 24], fill=(50, 54, 56))
        d.rectangle([38, 90, 58, 96], fill=(50, 54, 56))
        d.arc([52, 44, 78, 76], 270, 90, fill=(238, 236, 228), width=4)
        d.line([(64, 76), (64, 92)], fill=(238, 236, 228), width=4)
        d.rectangle([30, 102, 66, 110], fill=(238, 236, 228))

    make_tile("fire_cab", fire_cab)

    def floor_hatch(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(48, 54, 58))
        bw = 10
        for yy in (0, h - bw):
            for x in range(-h, w + h, 24):
                d.polygon([(x, yy), (x + 12, yy),
                           (x + 12 + bw, yy + bw), (x + 20, yy + bw)],
                          fill=(224, 180, 58))
                d.polygon([(x + 12, yy), (x + 24, yy),
                           (x + 24 + bw, yy + bw), (x + 12 + bw, yy + bw)],
                          fill=(28, 30, 30))
        for xx in (0, w - bw):
            for y in range(-w, h + w, 24):
                d.polygon([(xx, y), (xx + bw, y - bw),
                           (xx + bw, y), (xx, y + bw)],
                          fill=(224, 180, 58))
        d.rectangle([bw, bw, w - bw - 1, h - bw - 1], fill=(58, 66, 70))
        d.rectangle([bw, bw, w - bw - 1, h - bw - 1],
                    outline=(144, 150, 150), width=2)
        f = cjk_font(28)
        d.text((w // 2, h // 2), "暂存区", font=f, fill=(226, 196, 94),
               anchor="mm")

    make_tile("floor_hatch", floor_hatch)

    def track_lanes(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(54, 54, 52))
        f = cjk_font(46)
        for i in range(4):
            x0 = (i % 2) * 64
            y0 = (i // 2) * 64
            d.text((x0 + 32, y0 + 32), str(i + 1), font=f,
                   fill=(236, 236, 228), anchor="mm")

    make_tile("track_lanes", track_lanes)

    def floor_line(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(206, 170, 50))
        d.line([(0, 2), (w - 1, 2)], fill=(176, 144, 42), width=2)
        d.line([(0, h - 3), (w - 1, h - 3)], fill=(232, 200, 86), width=2)

    make_tile("floor_line", floor_line)

    def slide_screen(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(21, 31, 42))
        d.rectangle([2, 2, w - 3, h - 3], outline=(8, 12, 16), width=2)
        d.rectangle([6, 6, w - 7, 17], fill=(38, 112, 126))
        d.rectangle([11, 10, 62, 13], fill=(238, 240, 232))
        d.rectangle([w - 30, 10, w - 13, 13], fill=(214, 190, 90))
        d.rectangle([10, 24, 60, 28], fill=(226, 230, 224))
        d.rectangle([10, 34, 54, 37], fill=(152, 184, 194))
        d.rectangle([10, 43, 61, 45], fill=(112, 142, 152))
        d.rectangle([10, 50, 46, 52], fill=(112, 142, 152))
        for k, bh in enumerate((10, 17, 25, 31, 21)):
            x0 = 72 + k * 10
            d.rectangle([x0, h - 9 - bh, x0 + 7, h - 9],
                        fill=((70, 142, 152), (204, 164, 68),
                              (92, 164, 116), (176, 102, 88),
                              (108, 126, 172))[k])
        d.line([(72, h - 22), (96, h - 30), (120, h - 21)],
               fill=(232, 234, 224), width=2)

    make_tile("slide_screen", slide_screen)

    def whiteboard(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(150, 154, 148))
        d.rectangle([4, 4, w - 5, h - 5], fill=(244, 244, 238))
        d.rectangle([10, 10, 34, 20], outline=(176, 70, 62), width=2)
        d.rectangle([40, 10, 76, 20], outline=(64, 112, 160), width=2)
        d.rectangle([82, 10, 106, 20], outline=(76, 132, 88), width=2)
        d.line([(10, 30), (112, 30)], fill=(104, 112, 116), width=1)
        for k, (x0, y0, x1, y1, c) in enumerate((
                (10, 36, 42, 36, (72, 100, 142)),
                (10, 43, 36, 43, (144, 80, 72)),
                (10, 50, 48, 50, (72, 126, 88)),
                (58, 36, 90, 36, (108, 112, 116)),
                (58, 43, 84, 43, (108, 112, 116)))):
            d.line([(x0, y0), (x1, y1)], fill=c, width=2)
        d.rectangle([96, 32, 118, 54], fill=(236, 214, 128))
        d.line([(99, 38), (115, 38)], fill=(144, 112, 54), width=1)
        d.line([(99, 43), (112, 43)], fill=(144, 112, 54), width=1)
        d.line([(99, 48), (114, 48)], fill=(144, 112, 54), width=1)

    make_tile("whiteboard", whiteboard)

    def notice_board(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(76, 52, 32))
        d.rectangle([5, 5, w - 6, h - 6], fill=(154, 116, 74))
        rnd = random.Random(8401)
        for _ in range(90):
            x = rnd.randint(7, w - 8)
            y = rnd.randint(7, h - 8)
            c = rnd.randint(124, 166)
            d.point((x, y), fill=(c, c - 26, c - 58))
        papers = (
            (10, 10, 36, 48, (236, 230, 212)),
            (32, 9, 60, 42, (198, 216, 226)),
            (56, 11, 86, 50, (232, 192, 188)),
            (82, 8, 118, 44, (238, 220, 158)),
            (22, 28, 48, 58, (236, 232, 216)),
            (60, 26, 92, 58, (206, 224, 198)))
        for x0, y0, x1, y1, col in papers:
            d.rectangle([x0, y0, x1, y1], fill=col)
            d.rectangle([x0 + 8, y0 + 9, x1 - 8, y0 + 11],
                        fill=(92, 96, 96))
            for k in range(2):
                yy = y0 + 15 + k * 7
                if yy < y1 - 4:
                    d.line([(x0 + 7, yy), (x1 - 8 - (k % 2) * 8, yy)],
                           fill=(142, 146, 144), width=1)
            d.ellipse([(x0 + x1) // 2 - 3, y0 - 3,
                       (x0 + x1) // 2 + 2, y0 + 2],
                      fill=(168, 62, 54))

    make_tile("notice_board", notice_board)

    def safety_board(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(38, 46, 50))
        d.rectangle([4, 4, w - 5, h - 5], fill=(238, 236, 222))
        d.rectangle([4, 4, w - 5, 20], fill=(224, 176, 46))
        for x in range(-6, w + 8, 18):
            d.polygon([(x, 20), (x + 7, 20), (x + 15, 4), (x + 8, 4)],
                      fill=(40, 44, 44))
        f = cjk_font(15)
        d.text((w // 2, 12), "SAFETY", font=f, fill=(30, 34, 34),
               anchor="mm")
        d.rectangle([10, 27, 38, 55], fill=(56, 126, 92))
        d.polygon([(16, 44), (26, 34), (26, 40), (34, 40),
                   (34, 48), (26, 48), (26, 54)], fill=(244, 242, 230))
        d.rectangle([46, 27, 70, 55], fill=(158, 52, 44))
        d.rectangle([53, 33, 63, 48], fill=(244, 238, 226))
        d.rectangle([51, 36, 65, 40], fill=(244, 238, 226))
        d.rectangle([55, 30, 61, 34], fill=(244, 238, 226))
        d.rectangle([78, 27, 118, 55], fill=(52, 86, 118))
        d.rectangle([93, 32, 103, 50], fill=(242, 242, 232))
        d.rectangle([85, 38, 111, 44], fill=(242, 242, 232))
        for k, ln in enumerate((30, 24, 28)):
            d.rectangle([10, 58 + k * 2, 10 + ln, 59 + k * 2],
                        fill=(108, 114, 112))

    make_tile("safety_board", safety_board)

    def monitor_ui(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(20, 24, 28))
        d.rectangle([4, 4, w - 5, h - 9], fill=(34, 68, 92))
        d.rectangle([4, 4, w - 5, 28], fill=(28, 58, 82))
        d.rectangle([10, 10, 54, 14], fill=(216, 228, 232))
        d.rectangle([10, 18, 40, 20], fill=(132, 162, 176))
        d.rectangle([62, 10, w - 10, 48], fill=(236, 238, 232))
        d.rectangle([66, 14, w - 14, 17], fill=(74, 100, 116))
        for k in range(4):
            yy = 22 + k * 6
            d.line([(66, yy), (w - 18 - (k % 2) * 10, yy)],
                   fill=(150, 154, 152), width=1)
        d.rectangle([10, 26, 54, 48], fill=(48, 86, 108))
        d.line([(12, 42), (24, 34), (34, 38), (50, 28)],
               fill=(224, 196, 92), width=2)
        d.rectangle([4, h - 8, w - 5, h - 4], fill=(24, 30, 34))
        for k in range(4):
            d.rectangle([10 + k * 18, h - 7, 22 + k * 18, h - 5],
                        fill=(158, 168, 172))

    make_tile("monitor_ui", monitor_ui)

    def clock_face(tile, d):
        w, h = tile.size
        c = w // 2
        d.rectangle([0, 0, w - 1, h - 1], fill=(44, 46, 44))
        d.ellipse([3, 3, w - 4, h - 4], fill=(236, 234, 224))
        d.ellipse([3, 3, w - 4, h - 4], outline=(56, 62, 64), width=3)
        for k in range(12):
            a = math.pi * 2 * k / 12.0
            r0 = 21 if k % 3 == 0 else 23
            r1 = 26
            d.line([(c + r0 * math.sin(a), c - r0 * math.cos(a)),
                    (c + r1 * math.sin(a), c - r1 * math.cos(a))],
                   fill=(56, 60, 60), width=2 if k % 3 == 0 else 1)
        d.line([(c, c), (c + 11, c - 8)], fill=(40, 44, 46), width=3)
        d.line([(c, c), (c - 4, c - 15)], fill=(40, 44, 46), width=2)
        d.ellipse([c - 3, c - 3, c + 3, c + 3], fill=(160, 58, 48))

    make_tile("clock_face", clock_face)

    def flag_tile(tile, d, base, stripe, emblem):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=base)
        d.rectangle([0, 0, w - 1, 7], fill=stripe)
        d.rectangle([0, h - 8, w - 1, h - 1], fill=stripe)
        d.rectangle([0, 23, w - 1, 29], fill=stripe)
        cx, cy = w // 2, h // 2
        d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12],
                  outline=emblem, width=3)
        d.polygon([(cx, cy - 9), (cx + 4, cy), (cx, cy + 9),
                   (cx - 4, cy)], fill=emblem)

    make_tile("flag_a", lambda tile, d: flag_tile(
        tile, d, (174, 56, 50), (228, 188, 88), (246, 238, 214)))
    make_tile("flag_b", lambda tile, d: flag_tile(
        tile, d, (38, 92, 136), (226, 232, 232), (226, 232, 232)))
    make_tile("flag_c", lambda tile, d: flag_tile(
        tile, d, (44, 108, 92), (232, 220, 172), (232, 220, 172)))

    def hazard_post(tile, d):
        w, h = tile.size
        d.rectangle([0, 0, w - 1, h - 1], fill=(226, 182, 54))
        for x in range(-h, w + h, 24):
            d.polygon([(x, h), (x + 12, h), (x + 12 + h, 0), (x + h, 0)],
                      fill=(30, 32, 32))

    make_tile("hazard_post", hazard_post)

    d = ScaledDraw(im, ATLAS_SCALE)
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
    sc = W / 2560.0

    def ns(n):
        return max(1, int(round(n * sc)))

    def ks(k):
        v = max(3, int(round(k * sc)))
        return v + (1 - v % 2)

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
    dil = np.asarray(water_img.filter(ImageFilter.MaxFilter(ks(11)))) > 0
    ero = np.asarray(water_img.filter(ImageFilter.MinFilter(ks(11)))) > 0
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
    for x, y in points(grass, ns(3600)):
        dx = int(round(rng.integers(-2, 3) * sc))
        ln = max(1, int(round(rng.integers(2, 5) * sc)))
        col = (44, 94, 34, 48) if rng.random() < 0.58 else (226, 242, 176, 46)
        d.line([(x, y), (x + dx, y - ln)], fill=col, width=ns(1))
        d.line([(x + ns(1), y), (x + ns(1) + dx, y - ln + ns(1))],
               fill=col, width=ns(1))
    for x, y in points(grass_bright, ns(420)):
        col = (250, 248, 224, 145) if rng.random() < 0.62 else (246, 222, 96, 145)
        r_ = max(1, int(round(rng.integers(1, 3) * sc)))
        d.ellipse([x - r_, y - r_, x + r_, y + r_], fill=col)

    # 水面细波纹
    water_ero_img = Image.fromarray((water & ero).astype(np.uint8) * 255, "L")
    water_inner = np.asarray(water_ero_img) > 128
    for x, y in points(water_inner, ns(155)):
        ln = max(2, int(round(rng.integers(7, 19) * sc)))
        d.line([(x, y), (x + ln, y + int(round(rng.integers(-2, 3) * sc)))],
               fill=(232, 249, 255, 78), width=ns(1))

    # 湖岸卵石/湿边 + 近岸荷叶
    for x, y in points(land_edge, ns(170)):
        rr = max(1, int(round(rng.integers(2, 5) * sc)))
        col = (124, 121, 107, 170) if rng.random() < 0.6 else (154, 147, 128, 160)
        d.ellipse([x - rr, y - max(1, rr // 2), x + rr, y + max(1, rr // 2)],
                  fill=col)
    pad_zone = water & (~np.asarray(water_img.filter(
        ImageFilter.MinFilter(ks(27)))))
    for x, y in points(pad_zone, ns(48)):
        rr = max(2, int(round(rng.integers(3, 7) * sc)))
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(72, 126, 66, 210))
        d.line([(x, y), (x + rr, y + rr // 2)],
               fill=(47, 91, 48, 190), width=ns(1))

    # 道路井盖与细裂缝
    road_img = Image.fromarray((road * 255).astype(np.uint8), "L")
    road_core = np.asarray(road_img.filter(ImageFilter.MinFilter(ks(21)))) > 128
    for x, y in points(road_core, ns(9)):
        rr = max(3, int(round(rng.integers(8, 11) * sc)))
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=(35, 37, 39, 210),
                  outline=(96, 99, 101, 180), width=ns(2))
        d.line([(x - rr + ns(3), y), (x + rr - ns(3), y)],
               fill=(72, 75, 78, 170), width=ns(1))
        d.line([(x, y - rr + ns(3)), (x, y + rr - ns(3))],
               fill=(72, 75, 78, 170), width=ns(1))
    for x, y in points(road_core, ns(26)):
        pts = [(x, y)]
        for _ in range(int(rng.integers(2, 5))):
            pts.append((pts[-1][0] + int(round(rng.integers(-8, 9) * sc)),
                        pts[-1][1] + int(round(rng.integers(-6, 7) * sc))))
        d.line(pts, fill=(84, 86, 88, 85), width=ns(1))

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

    sh = sh.filter(ImageFilter.GaussianBlur(5.0 * sc))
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

    def add_smooth(self, pts, normals, uv=None):
        """添加带逐顶点法线的面（用于圆柱/叶片/曲面平滑着色）。"""
        base = len(self.v) + 1
        for p, n in zip(pts, normals):
            self.v.append(p)
            ln = math.sqrt(n[0] * n[0] + n[1] * n[1] + n[2] * n[2]) or 1.0
            self.vn.append((n[0] / ln, n[1] / ln, n[2] / ln))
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
    u0, u1 = x / ATLAS_LOGICAL_W, (x + w) / ATLAS_LOGICAL_W
    v_top = 1.0 - y / ATLAS_LOGICAL_H
    v_bottom = 1.0 - (y + h) / ATLAS_LOGICAL_H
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


def register_collision_box(cx, cy, cz, sx, sy, sz, yaw, kind="detail"):
    if sx < 1e-4 or sy < 1e-4 or sz < 1e-4:
        return
    SCENE_COLLISIONS.append({
        "x": cx, "y": cy, "z": cz,
        "sx": sx, "sy": sy, "sz": sz,
        "yaw": yaw, "kind": kind,
    })


def register_wall_collision(w, s, t0, t1, n0, n1, z0, z1, kind="detail"):
    ux, uy = w["u"]
    nx, ny = w["nl"][0] * s, w["nl"][1] * s
    tm = (t0 + t1) / 2.0
    nm = (n0 + n1) / 2.0
    register_collision_box(
        w["x"] + ux * tm + nx * nm,
        w["y"] + uy * tm + ny * nm,
        (z0 + z1) / 2.0,
        abs(t1 - t0), abs(n1 - n0), abs(z1 - z0),
        w["yaw"], kind,
    )


def add_wall_box(b, w, s, t0, t1, n0, n1, z0, z1,
                 collide=False, col_kind="detail"):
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
    if collide:
        register_wall_collision(w, s, t0, t1, n0, n1, z0, z1, col_kind)


def add_abs_box(b, x0, x1, y0, y1, z0, z1,
                collide=False, col_kind="detail"):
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
    if collide:
        register_collision_box(
            (x0 + x1) / 2.0, (y0 + y1) / 2.0, (z0 + z1) / 2.0,
            abs(x1 - x0), abs(y1 - y0), abs(z1 - z0), 0.0, col_kind)


def add_wall_quad_tiled(b, w, s, t0, t1, n, z0, z1, tile_name):
    rect = TILE_RECTS[tile_name]
    width = abs(t1 - t0)
    height = abs(z1 - z0)
    aspect = rect[2] / float(rect[3])
    nseg = max(1, int(round(width / max(1e-6, height * aspect))))
    step = width / nseg
    for i in range(nseg):
        tc = t0 + (i + 0.5) * step
        add_wall_quad(b, w, s, tc, step, z0, z1, n,
                      tile=tile_uv(rect))


def add_oriented_quad_uv(b, pts, want, tile_name):
    p0, p1, p2 = pts[0], pts[1], pts[2]
    e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
    nx = e1[1] * e2[2] - e1[2] * e2[1]
    ny = e1[2] * e2[0] - e1[0] * e2[2]
    nz = e1[0] * e2[1] - e1[1] * e2[0]
    if nx * want[0] + ny * want[1] + nz * want[2] < 0:
        pts = tuple(reversed(pts))
    u0, v0, u1, v1 = tile_uv(TILE_RECTS[tile_name])
    b.add(tuple(pts), uv=((u0, v0), (u1, v0), (u1, v1), (u0, v1)))


def add_uv_quad(b, pts, want, tile_name):
    """带图集 UV 的四边形；翻面时同时反转 UV 顺序，保持贴图方向不镜像。"""
    add_uv_quad_rect(b, pts, want, TILE_RECTS[tile_name])


def add_uv_quad_rect(b, pts, want, rect):
    p0, p1, p2 = pts[0], pts[1], pts[2]
    e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
    nx = e1[1] * e2[2] - e1[2] * e2[1]
    ny = e1[2] * e2[0] - e1[0] * e2[2]
    nz = e1[0] * e2[1] - e1[1] * e2[0]
    u0, v0, u1, v1 = tile_uv(rect)
    uvs = ((u0, v0), (u1, v0), (u1, v1), (u0, v1))
    if nx * want[0] + ny * want[1] + nz * want[2] < 0:
        pts = tuple(reversed(pts))
        uvs = tuple(reversed(uvs))
    b.add(tuple(pts), uv=uvs)


def campus_point(cx, cy, yaw, lx, ly):
    ux, uy = math.cos(yaw), math.sin(yaw)
    vx, vy = -uy, ux
    return cx + ux * lx + vx * ly, cy + uy * lx + vy * ly


def register_local_collision(cx, cy, yaw, lx0, lx1, ly0, ly1, z0, z1,
                             kind="detail"):
    lx = (lx0 + lx1) / 2.0
    ly = (ly0 + ly1) / 2.0
    wx, wy = campus_point(cx, cy, yaw, lx, ly)
    register_collision_box(
        wx, wy, (z0 + z1) / 2.0,
        abs(lx1 - lx0), abs(ly1 - ly0), abs(z1 - z0), yaw, kind)


def add_campus_box(b, cx, cy, yaw, lx0, lx1, ly0, ly1, z0, z1,
                   collide=False, col_kind="detail"):
    """以 (cx,cy,yaw) 为局部原点的旋转闭合盒。"""
    ux, uy = math.cos(yaw), math.sin(yaw)
    vx, vy = -uy, ux

    def pt(lx, ly, z):
        return (cx + ux * lx + vx * ly, cy + uy * lx + vy * ly, z)

    faces = [
        ((pt(lx0, ly0, z0), pt(lx0, ly1, z0), pt(lx0, ly1, z1), pt(lx0, ly0, z1)),
         (-ux, -uy, 0.0)),
        ((pt(lx1, ly0, z0), pt(lx1, ly1, z0), pt(lx1, ly1, z1), pt(lx1, ly0, z1)),
         (ux, uy, 0.0)),
        ((pt(lx0, ly0, z0), pt(lx1, ly0, z0), pt(lx1, ly0, z1), pt(lx0, ly0, z1)),
         (-vx, -vy, 0.0)),
        ((pt(lx0, ly1, z0), pt(lx1, ly1, z0), pt(lx1, ly1, z1), pt(lx0, ly1, z1)),
         (vx, vy, 0.0)),
        ((pt(lx0, ly0, z0), pt(lx1, ly0, z0), pt(lx1, ly1, z0), pt(lx0, ly1, z0)),
         (0.0, 0.0, -1.0)),
        ((pt(lx0, ly0, z1), pt(lx1, ly0, z1), pt(lx1, ly1, z1), pt(lx0, ly1, z1)),
         (0.0, 0.0, 1.0)),
    ]
    for pts, want in faces:
        add_quad_oriented(b, pts, want)
    if collide:
        register_local_collision(cx, cy, yaw, lx0, lx1, ly0, ly1, z0, z1,
                                 col_kind)


def add_tri_oriented(b, pts, want, smooth_normals=None):
    p0, p1, p2 = pts[0], pts[1], pts[2]
    e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
    nx = e1[1] * e2[2] - e1[2] * e2[1]
    ny = e1[2] * e2[0] - e1[0] * e2[2]
    nz = e1[0] * e2[1] - e1[1] * e2[0]
    flip = nx * want[0] + ny * want[1] + nz * want[2] < 0
    if flip:
        pts = tuple(reversed(pts))
        if smooth_normals is not None:
            smooth_normals = tuple(reversed(smooth_normals))
    if smooth_normals is None:
        b.add(pts)
    else:
        b.add_smooth(pts, smooth_normals)


def add_smooth_quad(b, pts, normals):
    p0, p1, p2 = pts[0], pts[1], pts[2]
    e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
    nx = e1[1] * e2[2] - e1[2] * e2[1]
    ny = e1[2] * e2[0] - e1[0] * e2[2]
    nz = e1[0] * e2[1] - e1[1] * e2[0]
    mx = sum(n[0] for n in normals)
    my = sum(n[1] for n in normals)
    mz = sum(n[2] for n in normals)
    if nx * mx + ny * my + nz * mz < 0:
        pts = tuple(reversed(pts))
        normals = tuple(reversed(normals))
    b.add_smooth(pts, normals)


def add_bevel_box_frame(b, origin, ux, uy, vx, vy,
                        lx0, lx1, ly0, ly1, z0, z1, bev=0.006):
    """局部坐标系下的单段倒角盒：6 主面 + 12 条倒角边 + 8 个角三角。"""
    dx, dy, dz = lx1 - lx0, ly1 - ly0, z1 - z0
    bv = min(bev, dx * 0.24, dy * 0.24, dz * 0.24)
    if bv < 1e-5 or dx <= 1e-5 or dy <= 1e-5 or dz <= 1e-5:
        ox, oy = origin
        add_campus_box(b, ox, oy, math.atan2(uy, ux), lx0, lx1, ly0, ly1, z0, z1)
        return
    ox, oy = origin

    def wp(lx, ly, z):
        return (ox + ux * lx + vx * ly, oy + uy * lx + vy * ly, z)

    xs, ys, zs = (lx0, lx1), (ly0, ly1), (z0, z1)
    c = {}
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                xi = xs[i] + (bv if i == 0 else -bv)
                yj = ys[j] + (bv if j == 0 else -bv)
                zk = zs[k] + (bv if k == 0 else -bv)
                c[(i, j, k)] = {
                    "x": (xs[i], yj, zk),
                    "y": (xi, ys[j], zk),
                    "z": (xi, yj, zs[k]),
                }
    for i, sx in ((0, -1), (1, 1)):
        pts = tuple(wp(*c[(i, j, k)]["x"]) for j, k in ((0, 0), (1, 0), (1, 1), (0, 1)))
        add_quad_oriented(b, pts, (sx * ux, sx * uy, 0.0))
    for j, sy in ((0, -1), (1, 1)):
        pts = tuple(wp(*c[(i, j, k)]["y"]) for i, k in ((0, 0), (1, 0), (1, 1), (0, 1)))
        add_quad_oriented(b, pts, (sy * vx, sy * vy, 0.0))
    for k, sz in ((0, -1), (1, 1)):
        pts = tuple(wp(*c[(i, j, k)]["z"]) for i, j in ((0, 0), (1, 0), (1, 1), (0, 1)))
        add_quad_oriented(b, pts, (0.0, 0.0, sz))
    for j in (0, 1):
        for k in (0, 1):
            sy, sz = (-1, 1)[j], (-1, 1)[k]
            pts = tuple(wp(*c[(i, j, k)]["y"]) for i in (0, 1)) + \
                tuple(wp(*c[(i, j, k)]["z"]) for i in (1, 0))
            add_quad_oriented(b, pts, (sy * vx, sy * vy, sz))
    for i in (0, 1):
        for k in (0, 1):
            sx, sz = (-1, 1)[i], (-1, 1)[k]
            pts = tuple(wp(*c[(i, j, k)]["x"]) for j in (0, 1)) + \
                tuple(wp(*c[(i, j, k)]["z"]) for j in (1, 0))
            add_quad_oriented(b, pts, (sx * ux, sx * uy, sz))
    for i in (0, 1):
        for j in (0, 1):
            sx, sy = (-1, 1)[i], (-1, 1)[j]
            pts = tuple(wp(*c[(i, j, k)]["x"]) for k in (0, 1)) + \
                tuple(wp(*c[(i, j, k)]["y"]) for k in (1, 0))
            add_quad_oriented(b, pts, (sx * ux + sy * vx, sx * uy + sy * vy, 0.0))
    for i in (0, 1):
        for j in (0, 1):
            for k in (0, 1):
                sx, sy, sz = (-1, 1)[i], (-1, 1)[j], (-1, 1)[k]
                pts = tuple(wp(*c[(i, j, k)][key]) for key in ("x", "y", "z"))
                add_tri_oriented(
                    b, pts,
                    (sx * ux + sy * vx, sx * uy + sy * vy, sz))


def add_campus_bevel_box(b, cx, cy, yaw, lx0, lx1, ly0, ly1, z0, z1,
                         bev=0.006):
    ux, uy = math.cos(yaw), math.sin(yaw)
    vx, vy = -uy, ux
    add_bevel_box_frame(b, (cx, cy), ux, uy, vx, vy,
                        lx0, lx1, ly0, ly1, z0, z1, bev)


def add_wall_bevel_box(b, w, s, t0, t1, n0, n1, z0, z1, bev=0.004):
    ux, uy = w["u"]
    nx, ny = w["nl"][0] * s, w["nl"][1] * s
    add_bevel_box_frame(b, (w["x"], w["y"]), ux, uy, nx, ny,
                        t0, t1, n0, n1, z0, z1, bev)


def add_wall_bevel_box_col(b, w, s, t0, t1, n0, n1, z0, z1,
                           bev=0.004, col_kind="detail"):
    add_wall_bevel_box(b, w, s, t0, t1, n0, n1, z0, z1, bev=bev)
    register_wall_collision(w, s, t0, t1, n0, n1, z0, z1, col_kind)


def add_wall_profile_extrude(b, w, s, t0, t1, profile):
    """沿墙面 t 方向挤出 (n,z) 闭合截面的装饰型材（窗台/窗楣/檐口等）。"""
    ux, uy = w["u"]
    nx, ny = w["nl"][0] * s, w["nl"][1] * s

    def wp(t, n, z):
        return (w["x"] + ux * t + nx * n,
                w["y"] + uy * t + ny * n, z)

    cnt = len(profile)
    cn = sum(p[0] for p in profile) / cnt
    cz = sum(p[1] for p in profile) / cnt
    for i in range(cnt):
        n0, z0 = profile[i]
        n1, z1 = profile[(i + 1) % cnt]
        dn, dz = n1 - n0, z1 - z0
        wn, wz = dz, -dn
        if wn * ((n0 + n1) / 2 - cn) + wz * ((z0 + z1) / 2 - cz) < 0:
            wn, wz = -wn, -wz
        ln = math.hypot(wn, wz) or 1.0
        want = (nx * wn / ln, ny * wn / ln, wz / ln)
        pts = (wp(t0, n0, z0), wp(t1, n0, z0),
               wp(t1, n1, z1), wp(t0, n1, z1))
        add_quad_oriented(b, pts, want)
    for t, sign in ((t0, -1.0), (t1, 1.0)):
        want = (ux * sign, uy * sign, 0.0)
        for i in range(1, cnt - 1):
            add_tri_oriented(
                b,
                (wp(t, *profile[0]), wp(t, *profile[i]),
                 wp(t, *profile[i + 1])), want)


def add_cyl_smooth(b, cx, cy, z0, z1, r0, r1, sides=16, caps=True):
    """竖直平滑圆柱/圆台（侧面逐顶点法线，端盖平面法线）。"""
    if z1 <= z0 or r0 <= 1e-6 or r1 <= 1e-6:
        return
    for k in range(sides):
        a0 = 2.0 * math.pi * k / sides
        a1 = 2.0 * math.pi * (k + 1) / sides
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        p0 = (cx + r0 * c0, cy + r0 * s0, z0)
        p1 = (cx + r0 * c1, cy + r0 * s1, z0)
        p2 = (cx + r1 * c1, cy + r1 * s1, z1)
        p3 = (cx + r1 * c0, cy + r1 * s0, z1)
        n0 = (c0, s0, 0.0)
        n1 = (c1, s1, 0.0)
        add_smooth_quad(b, (p0, p1, p2, p3), (n0, n1, n1, n0))
        if caps:
            ct = (cx, cy, z1)
            add_tri_oriented(b, (ct, p3, p2), (0.0, 0.0, 1.0))
            cb = (cx, cy, z0)
            add_tri_oriented(b, (cb, p0, p1), (0.0, 0.0, -1.0))


def add_cyl_smooth_x(b, cx, cy, yaw, lx0, lx1, ly, zc, r, sides=10, caps=True):
    """沿局部 x 轴的平滑圆柱/圆杆。"""
    ux, uy = math.cos(yaw), math.sin(yaw)
    vx, vy = -uy, ux
    for k in range(sides):
        a0 = 2.0 * math.pi * k / sides
        a1 = 2.0 * math.pi * (k + 1) / sides
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        q0x, q0y = campus_point(cx, cy, yaw, lx0, ly + r * c0)
        q1x, q1y = campus_point(cx, cy, yaw, lx0, ly + r * c1)
        q2x, q2y = campus_point(cx, cy, yaw, lx1, ly + r * c1)
        q3x, q3y = campus_point(cx, cy, yaw, lx1, ly + r * c0)
        p0 = (q0x, q0y, zc + r * s0)
        p1 = (q1x, q1y, zc + r * s1)
        p2 = (q2x, q2y, zc + r * s1)
        p3 = (q3x, q3y, zc + r * s0)
        n0 = (vx * c0, vy * c0, s0)
        n1 = (vx * c1, vy * c1, s1)
        add_smooth_quad(b, (p0, p1, p2, p3), (n0, n1, n1, n0))
        if caps:
            cxa, cya = campus_point(cx, cy, yaw, lx0, ly)
            ct = (cxa, cya, zc)
            add_tri_oriented(b, (ct, p0, p1), (-ux, -uy, 0.0))
            cxb, cyb = campus_point(cx, cy, yaw, lx1, ly)
            cb = (cxb, cyb, zc)
            add_tri_oriented(b, (cb, p2, p3), (ux, uy, 0.0))


def add_cyl_smooth_y(b, cx, cy, yaw, lx, ly0, ly1, zc, r, sides=12, caps=True):
    """沿局部 y 轴的平滑圆柱（车轮/横轴）。"""
    ux, uy = math.cos(yaw), math.sin(yaw)
    vx, vy = -uy, ux
    for k in range(sides):
        a0 = 2.0 * math.pi * k / sides
        a1 = 2.0 * math.pi * (k + 1) / sides
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        q0x, q0y = campus_point(cx, cy, yaw, lx + r * c0, ly0)
        q1x, q1y = campus_point(cx, cy, yaw, lx + r * c1, ly0)
        q2x, q2y = campus_point(cx, cy, yaw, lx + r * c1, ly1)
        q3x, q3y = campus_point(cx, cy, yaw, lx + r * c0, ly1)
        p0 = (q0x, q0y, zc + r * s0)
        p1 = (q1x, q1y, zc + r * s1)
        p2 = (q2x, q2y, zc + r * s1)
        p3 = (q3x, q3y, zc + r * s0)
        n0 = (ux * c0, uy * c0, s0)
        n1 = (ux * c1, uy * c1, s1)
        add_smooth_quad(b, (p0, p1, p2, p3), (n0, n1, n1, n0))
        if caps:
            cxa, cya = campus_point(cx, cy, yaw, lx, ly0)
            cb0 = (cxa, cya, zc)
            add_tri_oriented(b, (cb0, p0, p1), (-vx, -vy, 0.0))
            cxb, cyb = campus_point(cx, cy, yaw, lx, ly1)
            cb1 = (cxb, cyb, zc)
            add_tri_oriented(b, (cb1, p2, p3), (vx, vy, 0.0))


def add_cyl_smooth_uv(b, cx, cy, z0, z1, r, sides, tile_name):
    """带图集 UV 的平滑圆柱侧面（用于警示条纹防撞柱）。"""
    rect = TILE_RECTS[tile_name]
    u0, v0, u1, v1 = tile_uv(rect)
    for k in range(sides):
        a0 = 2.0 * math.pi * k / sides
        a1 = 2.0 * math.pi * (k + 1) / sides
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        p0 = (cx + r * c0, cy + r * s0, z0)
        p1 = (cx + r * c1, cy + r * s1, z0)
        p2 = (cx + r * c1, cy + r * s1, z1)
        p3 = (cx + r * c0, cy + r * s0, z1)
        n0 = (c0, s0, 0.0)
        n1 = (c1, s1, 0.0)
        ua = u0 + (u1 - u0) * k / sides
        ub = u0 + (u1 - u0) * (k + 1) / sides
        add_smooth_quad_uv(b, (p0, p1, p2, p3), (n0, n1, n1, n0),
                           ((ua, v0), (ub, v0), (ub, v1), (ua, v1)))


def add_smooth_quad_uv(b, pts, normals, uvs):
    p0, p1, p2 = pts[0], pts[1], pts[2]
    e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
    e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
    nx = e1[1] * e2[2] - e1[2] * e2[1]
    ny = e1[2] * e2[0] - e1[0] * e2[2]
    nz = e1[0] * e2[1] - e1[1] * e2[0]
    mx = sum(n[0] for n in normals)
    my = sum(n[1] for n in normals)
    mz = sum(n[2] for n in normals)
    if nx * mx + ny * my + nz * mz < 0:
        pts = tuple(reversed(pts))
        normals = tuple(reversed(normals))
        uvs = tuple(reversed(uvs))
    b.add_smooth(pts, normals, uv=uvs)


def add_campus_quad_plane(b, cx, cy, yaw, pts_local, want_local, tile_name):
    ux, uy = math.cos(yaw), math.sin(yaw)
    vx, vy = -uy, ux
    pts = tuple((cx + ux * lx + vx * ly, cy + uy * lx + vy * ly, z)
                for lx, ly, z in pts_local)
    wx = ux * want_local[0] + vx * want_local[1]
    wy = uy * want_local[0] + vy * want_local[1]
    add_uv_quad(b, pts, (wx, wy, want_local[2]), tile_name)


def add_campus_quad_h(b, cx, cy, yaw, lx0, lx1, ly0, ly1, z, tile_name):
    pts = ((lx0, ly0, z), (lx1, ly0, z), (lx1, ly1, z), (lx0, ly1, z))
    add_campus_quad_plane(b, cx, cy, yaw, pts, (0.0, 0.0, 1.0), tile_name)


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
    t0, t1 = tc - win_w / 2.0, tc + win_w / 2.0
    add_wall_profile_extrude(
        b_trim, w, s, t0 - 0.055, t1 + 0.055,
        [(0.078, z0 - 0.036), (0.185, z0 - 0.036),
         (0.202, z0 - 0.025), (0.152, z0 - 0.004),
         (0.078, z0 + 0.004)])
    add_wall_profile_extrude(
        b_trim, w, s, t0 - 0.045, t1 + 0.045,
        [(0.078, z1), (0.126, z1), (0.140, z1 + 0.009),
         (0.140, z1 + 0.032), (0.078, z1 + 0.050)])
    for sign in (-1, 1):
        tj = tc + sign * (win_w / 2.0 + 0.025)
        add_wall_box(b_trim, w, s, tj - 0.025, tj + 0.025,
                     0.078, 0.120, z0, z1)
    if win_w >= 0.90:
        add_wall_profile_extrude(
            b_trim, w, s, tc - 0.022, tc + 0.022,
            [(0.078, z0), (0.102, z0), (0.114, z0 + 0.010),
             (0.114, z1 - 0.010), (0.102, z1), (0.078, z1)])


def add_windows(w, s, style, b_details, b_trim, windows=None):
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
                if windows is not None:
                    windows.append({"w": w, "s": s, "style": style,
                                    "tc": 0.0, "win_w": win_w,
                                    "z0": 0.64, "z1": 1.14})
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
            if windows is not None:
                windows.append({"w": w, "s": s, "style": style,
                                "tc": tc, "win_w": win_w,
                                "z0": 0.56, "z1": 1.46})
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
            if windows is not None:
                windows.append({"w": w, "s": s, "style": style,
                                "tc": tc, "win_w": win_w,
                                "z0": 0.96, "z1": 1.32})


def add_signs(segments, b_details, base_np, W, H):
    added = []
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
        added.append({"w": w, "s": s, "tc": tc, "width": width,
                      "z0": 1.50, "z1": 1.50 + h, "name": tile_name})
    return added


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
        add_wall_bevel_box_col(b_trim, w, s, tc - 0.050, tc + 0.050,
                               0.072, 0.155, 0.0, dh + 0.06,
                               bev=0.008, col_kind="door_frame")
    add_wall_bevel_box_col(b_trim, w, s, -(dw / 2.0 + 0.115),
                           dw / 2.0 + 0.115, 0.072, 0.155, dh, dh + 0.06,
                           bev=0.008, col_kind="door_frame")
    # 门槛石（极薄，不阻挡通行视觉）
    add_wall_box(b_trim, w, s, -(dw / 2.0 + 0.20), dw / 2.0 + 0.20,
                 0.072, 0.42, 0.0, 0.016)
    # 雨棚（位于 2.0 m 洞口之上）
    cw = dw / 2.0 + 0.30
    add_wall_bevel_box_col(b_accent, w, s, -cw, cw, 0.072, 0.50,
                           2.06, 2.13, bev=0.010, col_kind="canopy")
    add_wall_bevel_box_col(b_trim, w, s, -cw - 0.015, cw + 0.015,
                           0.49, 0.525, 2.052, 2.138, bev=0.006,
                           col_kind="canopy")
    # 雨棚牛腿（位于洞口两侧之外）
    for sign in (-1, 1):
        tc = sign * (dw / 2.0 + 0.18)
        add_wall_bevel_box_col(b_trim, w, s, tc - 0.035, tc + 0.035,
                               0.072, 0.30, 1.93, 2.06,
                               bev=0.006, col_kind="canopy_bracket")
    # 门头标识牌（装在雨棚前缘上方）
    spec = DOOR_SIGNS.get(door["name"])
    if spec is not None:
        tile_name, sw = spec
        sw = max(0.80, min(sw, cw * 2.0 - 0.12))
        sh = sw / 8.0
        add_wall_bevel_box_col(b_trim, w, s, -sw / 2.0 - 0.04,
                               sw / 2.0 + 0.04, 0.50, 0.536,
                               2.035, 2.035 + sh + 0.055, bev=0.006,
                               col_kind="door_sign")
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
    pipe_entries = []
    for _px, _py, w, s, tc in selected:
        px = w["x"] + w["u"][0] * tc + w["nl"][0] * s * 0.1125
        py = w["y"] + w["u"][1] * tc + w["nl"][1] * s * 0.1125
        add_cyl_smooth(b_base, px, py, 0.18, 2.50, 0.030, 0.030, sides=12)
        register_wall_collision(w, s, tc - 0.035, tc + 0.035,
                                0.085, 0.140, 0.18, 2.50, "downspout")
        add_wall_box(b_base, w, s, tc - 0.055, tc + 0.055,
                     0.085, 0.175, 2.42, 2.52,
                     collide=True, col_kind="downspout")
        for z in (0.85, 1.70):
            add_wall_box(b_trim, w, s, tc - 0.052, tc + 0.052,
                         0.078, 0.145, z - 0.025, z + 0.025)
        pipe_entries.append({"w": w, "s": s, "tc": tc, "half": 0.06})
    ac_cands.sort(key=lambda t: (t[0], t[1]))
    stride = max(1, len(ac_cands) // 5)
    ac_sel = ac_cands[::stride][:5]
    ac_entries = []
    for _px, _py, w, s, tc in ac_sel:
        add_wall_bevel_box_col(b_trim, w, s, tc - 0.23, tc + 0.23,
                               0.078, 0.260, 1.94, 2.30,
                               bev=0.008, col_kind="wall_ac")
        add_wall_bevel_box(b_base, w, s, tc - 0.19, tc + 0.19,
                           0.256, 0.268, 1.98, 2.26, bev=0.004)
        register_wall_collision(w, s, tc - 0.19, tc + 0.19,
                                0.258, 0.275, 1.98, 2.26, "wall_ac")
        add_wall_bevel_box_col(b_base, w, s, tc - 0.23, tc + 0.23,
                               0.078, 0.235, 1.91, 1.94,
                               bev=0.006, col_kind="wall_ac")
        for si in range(5):
            zs = 2.015 + si * 0.052
            add_wall_box(b_trim, w, s, tc - 0.16, tc + 0.16,
                         0.267, 0.274, zs, zs + 0.016)
        ac_entries.append({"w": w, "s": s, "tc": tc, "half": 0.24})
    return len(selected), len(ac_sel), pipe_entries, ac_entries


def existing_blocked(existing, w, s, t0, t1, pad=0.06):
    for e in existing:
        if e["w"]["id"] != w["id"] or e["s"] != s:
            continue
        if min(t1, e["tc"] + e["half"] + pad) > max(t0, e["tc"] - e["half"] - pad):
            return True
    return False


def select_even(items, n):
    if n <= 0:
        return []
    if len(items) <= n:
        return list(items)
    if n == 1:
        return [items[len(items) // 2]]
    idxs = sorted({int(round(k * (len(items) - 1) / float(n - 1)))
                   for k in range(n)})
    return [items[i] for i in idxs]


def seg_gaps(w, intervals, margin=0.12, edge=0.22):
    occ = sorted((tc - hw - margin, tc + hw + margin)
                 for tc, hw in intervals)
    lo = -w["L"] / 2.0 + edge
    hi = w["L"] / 2.0 - edge
    gaps = []
    cur = lo
    for a, b in occ:
        a = max(a, lo)
        b = min(b, hi)
        if b <= a:
            continue
        if a > cur + 1e-4:
            gaps.append((cur, a))
        cur = max(cur, b)
    if cur < hi - 1e-4:
        gaps.append((cur, hi))
    return gaps


def add_awning(b_accent, b_trim, w, s, tc, win_w, z1):
    proj = 0.30
    drop = 0.12
    thick = 0.028
    t0 = tc - win_w / 2.0 - 0.09
    t1 = tc + win_w / 2.0 + 0.09
    n0 = 0.078
    n1 = n0 + proj
    zh = z1 + 0.15
    zl = zh - drop
    ux, uy = w["u"]
    nx, ny = w["nl"][0] * s, w["nl"][1] * s

    def pt(t, n, z):
        return (w["x"] + ux * t + nx * n,
                w["y"] + uy * t + ny * n, z)

    top = (pt(t0, n0, zh), pt(t1, n0, zh),
           pt(t1, n1, zl), pt(t0, n1, zl))
    bot = (pt(t0, n0, zh - thick), pt(t1, n0, zh - thick),
           pt(t1, n1, zl - thick), pt(t0, n1, zl - thick))
    front = (pt(t0, n1, zl - thick), pt(t1, n1, zl - thick),
             pt(t1, n1, zl), pt(t0, n1, zl))
    side0 = (pt(t0, n0, zh - thick), pt(t0, n1, zl - thick),
             pt(t0, n1, zl), pt(t0, n0, zh))
    side1 = (pt(t1, n0, zh - thick), pt(t1, n1, zl - thick),
             pt(t1, n1, zl), pt(t1, n0, zh))
    add_quad_oriented(b_accent, top, (nx * 0.45, ny * 0.45, 1.0))
    add_quad_oriented(b_accent, bot, (-nx * 0.45, -ny * 0.45, -1.0))
    add_quad_oriented(b_trim, front, (nx, ny, 0.0))
    add_quad_oriented(b_accent, side0, (-ux, -uy, 0.0))
    add_quad_oriented(b_accent, side1, (ux, uy, 0.0))
    add_wall_bevel_box(b_accent, w, s, t0, t1, n1 - 0.016, n1,
                       zl - 0.09, zl, bev=0.005)
    for sign, te in ((-1, t0 + 0.075), (1, t1 - 0.075)):
        add_wall_bevel_box(b_trim, w, s, te - 0.014, te + 0.014,
                           0.078, n1 - 0.035, zl + 0.010, zl + 0.034,
                           bev=0.003)
    register_wall_collision(w, s, t0, t1, n0, n1,
                            zl - 0.09, zh, "awning")


def add_roller_door(d, b_details, b_trim, b_base):
    w = d
    s = d["s_out"]
    dw = d["door_w"]
    hw = dw / 2.0
    # 上方卷帘箱（位于雨棚/门头牌上方、檐口下方）
    add_wall_bevel_box_col(b_base, w, s, -(hw + 0.20), hw + 0.20,
                           0.078, 0.245, 2.29, 2.41,
                           bev=0.008, col_kind="roller_housing")
    for sign in (-1, 1):
        tc = sign * (hw + 0.21)
        add_wall_bevel_box_col(b_trim, w, s, tc - 0.018, tc + 0.018,
                               0.078, 0.255, 2.275, 2.415,
                               bev=0.004, col_kind="roller_housing")
    add_wall_quad_tiled(b_details, w, s, -(hw + 0.15), hw + 0.15,
                        0.247, 2.315, 2.395, "hazard")
    # 门头下沿警示带
    add_wall_quad_tiled(b_details, w, s, -(hw + 0.10), hw + 0.10,
                        0.157, 2.006, 2.056, "hazard")
    # 两侧导轨（洞口净宽之外）
    for sign in (-1, 1):
        tc = sign * (hw + 0.155)
        add_wall_bevel_box_col(b_base, w, s, tc - 0.025, tc + 0.025,
                               0.078, 0.145, 0.0, 2.0,
                               bev=0.005, col_kind="roller_guide")
    # 装卸口两侧防撞垫
    bw = 0.24 if dw > 1.5 else 0.18
    for sign in (-1, 1):
        tc = sign * (hw + 0.36)
        add_wall_bevel_box_col(b_base, w, s, tc - bw / 2.0, tc + bw / 2.0,
                               0.078, 0.225, 0.30, 0.68,
                               bev=0.010, col_kind="dock_bumper")
        add_wall_bevel_box_col(b_trim, w, s, tc - bw / 2.0 - 0.01,
                               tc + bw / 2.0 + 0.01, 0.078, 0.235,
                               0.66, 0.70, bev=0.004, col_kind="dock_bumper")


def add_door_batch_details(doors, b_details, b_trim, b_accent, b_base):
    for d in doors:
        w = d
        s = d["s_out"]
        dw = d["door_w"]
        dh = d["door_h"]
        # 门外地面门垫（薄贴面，行走/通行无障碍，不加碰撞）
        add_wall_box(b_base, w, s, -(dw / 2.0 - 0.02), dw / 2.0 - 0.02,
                     0.43, 0.80, 0.0, 0.006)
        add_wall_box(b_accent, w, s, -(dw / 2.0 - 0.08), dw / 2.0 - 0.08,
                     0.47, 0.76, 0.006, 0.009)
        # 雨棚下方两盏灯（灯壳 + 发光罩）
        ux, uy = w["u"]
        nx, ny = w["nl"][0] * s, w["nl"][1] * s
        for sign in (-1, 1):
            tc = sign * (dw * 0.24)
            add_wall_box(b_base, w, s, tc - 0.09, tc + 0.09,
                         0.35, 0.46, 2.025, 2.060,
                         collide=True, col_kind="canopy_light")

            def pt(t, n, z):
                return (w["x"] + ux * t + nx * n,
                        w["y"] + uy * t + ny * n, z)

            pts = (pt(tc - 0.07, 0.37, 2.023),
                   pt(tc + 0.07, 0.37, 2.023),
                   pt(tc + 0.07, 0.44, 2.023),
                   pt(tc - 0.07, 0.44, 2.023))
            add_oriented_quad_uv(b_details, pts, (0.0, 0.0, -1.0),
                                 "lamp_lens")
        if d["name"] in ("Wall_108", "Wall_111", "Wall_118"):
            for sign in (-1, 1):
                tc = sign * (dw / 2.0 + 0.105)
                n0, n1 = 0.10, 0.46
                z0, z1 = 0.04, dh - 0.04
                add_wall_box(b_accent, w, s, tc - 0.0175, tc + 0.0175,
                             n0, n1, z0, z1)
                for fsign in (-1, 1):
                    tf = tc + fsign * 0.0175
                    ta, tb = sorted((tf, tf + fsign * 0.008))
                    add_wall_box(b_trim, w, s, ta, tb,
                                 n0 + 0.06, n1 - 0.05,
                                 z0 + 0.20, z1 - 0.18)
                    add_wall_box(b_trim, w, s, ta, tb,
                                 n0 + 0.02, n1 - 0.02,
                                 z0 + 0.04, z0 + 0.22)
                face = tc - sign * 0.0175
                ha, hb = sorted((face, face - sign * 0.035))
                add_wall_box(b_base, w, s, ha, hb,
                             n1 - 0.10, n1 - 0.04, 0.96, 1.14)
                for z in (0.28, 0.96, 1.64):
                    add_wall_box(b_base, w, s, tc - 0.024, tc + 0.024,
                                 n0 - 0.005, n0 + 0.06,
                                 z - 0.045, z + 0.045)
                ca, cb = sorted((tc + sign * 0.0175,
                                 tc - sign * 0.0525))
                ca = min(ca, tc - 0.032)
                cb = max(cb, tc + 0.032)
                register_wall_collision(w, s, ca, cb, n0, n1,
                                        z0, z1, "door_leaf")
        elif d["name"] in ("Wall_12", "Wall_18"):
            add_roller_door(d, b_details, b_trim, b_base)


def add_window_batch_details(windows, wall_signs, segments, existing,
                             base_np, W, H, b_details, b_trim,
                             b_accent, b_base):
    sign_walls = {r["w"]["name"] for r in wall_signs}
    stats = {"awnings": 0, "flowerboxes": 0, "shutters": 0,
             "posters": 0, "pilasters": 0, "quoins": 0}
    ext_wins = [r for r in windows
                if r["style"] == "exterior" and r["win_w"] >= 0.60]
    ext_wins.sort(key=lambda r: (r["w"]["id"], round(r["tc"], 3)))

    # 1) 遮阳篷（避开挂墙标识牌所在墙）
    aw_pool = [r for r in ext_wins if r["w"]["name"] not in sign_walls]
    used = set()
    for r in select_even(aw_pool, 12):
        w, s = r["w"], r["s"]
        add_awning(b_accent, b_trim, w, s, r["tc"], r["win_w"], r["z1"])
        used.add((w["id"], s, round(r["tc"], 3)))
        stats["awnings"] += 1

    # 2) 窗下花箱
    fl_pool = [r for r in ext_wins
               if (r["w"]["id"], r["s"], round(r["tc"], 3)) not in used]
    for r in select_even(fl_pool, 10):
        w, s, tc, win_w = r["w"], r["s"], r["tc"], r["win_w"]
        th = win_w / 2.0 + 0.04
        n0, n1 = 0.078, 0.225
        z0, z1 = r["z0"] - 0.20, r["z0"] - 0.045
        add_wall_box(b_trim, w, s, tc - th, tc + th, n0, n1, z0, z1,
                     collide=True, col_kind="flowerbox")
        add_wall_box(b_base, w, s, tc - th + 0.03, tc + th - 0.03,
                     n0 + 0.03, n1 - 0.03, z1, z1 + 0.012)
        add_wall_quad(b_details, w, s, tc, win_w,
                      z0 + 0.012, z1 - 0.008, n1 + 0.004,
                      tile=tile_uv(TILE_RECTS["flowerbox"]))
        used.add((w["id"], s, round(tc, 3)))
        stats["flowerboxes"] += 1

    # 3) 窗侧百叶/窗扇
    sh_pool = [r for r in ext_wins
               if (r["w"]["id"], r["s"], round(r["tc"], 3)) not in used]
    for r in select_even(sh_pool, 10):
        w, s, tc, win_w = r["w"], r["s"], r["tc"], r["win_w"]
        for sign in (-1, 1):
            t_c = tc + sign * (win_w / 2.0 + 0.10)
            add_wall_box(b_accent, w, s, t_c - 0.07, t_c + 0.07,
                         0.078, 0.118, r["z0"] - 0.02, r["z1"] + 0.02,
                         collide=True, col_kind="shutter")
            add_wall_box(b_trim, w, s, t_c - 0.045, t_c + 0.045,
                         0.118, 0.124,
                         (r["z0"] + r["z1"]) / 2.0 - 0.03,
                         (r["z0"] + r["z1"]) / 2.0 + 0.03)
        used.add((w["id"], s, round(tc, 3)))
        stats["shutters"] += 1

    # 按墙/侧汇总窗洞区间，用于空白处公告栏与竖向装饰条
    win_map = {}
    for rec in windows:
        win_map.setdefault((rec["w"]["id"], rec["s"]), []).append(
            (rec["tc"], rec["win_w"] / 2.0))
    poster_places = []
    for w in segments:
        if w["L"] < 0.9 or w["name"] in sign_walls:
            continue
        for s in (1, -1):
            if sample_style(w, s, base_np, W, H) != "exterior":
                continue
            intervals = win_map.get((w["id"], s), [])
            for ga, gb in seg_gaps(w, intervals, margin=0.12, edge=0.22):
                glen = gb - ga
                if glen < 0.58:
                    continue
                poster_places.append({"w": w, "s": s,
                                      "tc": (ga + gb) / 2.0,
                                      "avail": glen})
    poster_places.sort(key=lambda p: (-p["avail"], p["w"]["id"], p["s"]))
    chosen_posters = []
    for p in poster_places:
        if len(chosen_posters) >= 3:
            break
        if any(c["w"]["id"] == p["w"]["id"] and c["s"] == p["s"]
               for c in chosen_posters):
            continue
        chosen_posters.append(p)
    for idx, p in enumerate(chosen_posters):
        w, s, tc = p["w"], p["s"], p["tc"]
        width = min(0.52, p["avail"] - 0.10)
        z0 = 1.02
        z1 = z0 + width * 1.5
        if z1 > 1.84:
            z1 = 1.84
        add_wall_box(b_base, w, s, tc - width / 2.0, tc + width / 2.0,
                     0.078, 0.125, z0, z1,
                     collide=True, col_kind="poster_frame")
        tile_name = "poster_a" if idx % 2 == 0 else "poster_b"
        add_wall_quad(b_details, w, s, tc, width - 0.07,
                      z0 + 0.035, z1 - 0.035, 0.128,
                      tile=tile_uv(TILE_RECTS[tile_name]))
        stats["posters"] += 1

    # 窗间竖向装饰条
    pil_places = []
    for w in segments:
        if w["L"] < 1.0 or w["name"] in sign_walls:
            continue
        for s in (1, -1):
            if sample_style(w, s, base_np, W, H) != "exterior":
                continue
            intervals = win_map.get((w["id"], s), [])
            for ga, gb in seg_gaps(w, intervals, margin=0.10, edge=0.20):
                glen = gb - ga
                if glen < 0.44:
                    continue
                tc = (ga + gb) / 2.0
                if any(pp["w"]["id"] == w["id"] and pp["s"] == s
                       and abs(pp["tc"] - tc) < 0.08 + pp["avail"] / 2.0
                       for pp in chosen_posters):
                    continue
                if existing_blocked(existing, w, s, tc - 0.09, tc + 0.09):
                    continue
                pil_places.append({"w": w, "s": s, "tc": tc})
    for p in select_even(pil_places, 8):
        w, s, tc = p["w"], p["s"], p["tc"]
        add_wall_bevel_box_col(b_trim, w, s, tc - 0.065, tc + 0.065,
                               0.078, 0.145, 0.18, 2.34,
                               bev=0.006, col_kind="pilaster")
        stats["pilasters"] += 1

    # 建筑转角石质隅柱：找彼此垂直且端点相接的外墙
    ext_entries = []
    for w in segments:
        for s in (1, -1):
            st = sample_style(w, s, base_np, W, H)
            if st in ("exterior", "warehouse_ext"):
                ext_entries.append((w, s))
    quoin_cands = []
    for w, s in ext_entries:
        for end in (-1, 1):
            px = w["x"] + w["u"][0] * end * w["L"] / 2.0
            py = w["y"] + w["u"][1] * end * w["L"] / 2.0
            for ow, os_ in ext_entries:
                if ow["id"] == w["id"]:
                    continue
                if abs(w["u"][0] * ow["u"][0]
                       + w["u"][1] * ow["u"][1]) > 0.5:
                    continue
                hit = False
                for oe in (-1, 1):
                    ox = ow["x"] + ow["u"][0] * oe * ow["L"] / 2.0
                    oy = ow["y"] + ow["u"][1] * oe * ow["L"] / 2.0
                    if math.hypot(px - ox, py - oy) < 0.35:
                        hit = True
                        break
                if hit:
                    quoin_cands.append((w, s, end))
                    break
    for w, s, end in select_even(quoin_cands, 16):
        tc = end * (w["L"] / 2.0 - 0.11)
        if existing_blocked(existing, w, s, tc - 0.12, tc + 0.12):
            continue
        add_wall_bevel_box_col(b_trim, w, s, tc - 0.09, tc + 0.09,
                               0.078, 0.160, 0.18, 2.40,
                               bev=0.008, col_kind="quoin")
        stats["quoins"] += 1
    return stats


def add_warehouse_batch_details(segments, windows, existing, base_np, W, H,
                                b_details, b_trim, b_base):
    stats = {"wh_lamps": 0, "conduits": 0, "vents": 0}
    wh = []
    for w in segments:
        for s in (1, -1):
            if sample_style(w, s, base_np, W, H) == "warehouse_ext":
                wh.append((w, s))
    wh.sort(key=lambda e: (e[0]["id"], e[1]))
    win_map = {}
    for rec in windows:
        win_map.setdefault((rec["w"]["id"], rec["s"]), []).append(
            (rec["tc"], rec["win_w"] / 2.0))

    # 仓库外墙灯（高 z，避开窗/信号/空调/落水管）
    lamp_pool = []
    for w, s in wh:
        if w["L"] < 2.5:
            continue
        if existing_blocked(existing, w, s, -0.28, 0.28, pad=0.05):
            continue
        lamp_pool.append((w, s))
    for w, s in select_even(lamp_pool, 4):
        add_wall_bevel_box_col(b_base, w, s, -0.07, 0.07, 0.078, 0.12,
                               2.10, 2.30, bev=0.005, col_kind="wall_light")
        add_wall_bevel_box_col(b_base, w, s, -0.09, 0.09, 0.12, 0.235,
                               2.18, 2.30, bev=0.006, col_kind="wall_light")
        add_wall_quad(b_details, w, s, 0.0, 0.13, 2.20, 2.28, 0.237,
                      tile=tile_uv(TILE_RECTS["lamp_lens"]))
        existing.append({"w": w, "s": s, "tc": 0.0, "half": 0.12})
        stats["wh_lamps"] += 1

    # 水平线管 + 接线盒
    conduit_pool = []
    for w, s in wh:
        if w["L"] < 2.6:
            continue
        t0 = -w["L"] / 2.0 + 0.30
        t1 = w["L"] / 2.0 - 0.30
        if existing_blocked(existing, w, s, t0, t1, pad=0.05):
            continue
        conduit_pool.append((w, s, t0, t1))
    for w, s, t0, t1 in select_even(conduit_pool, 2):
        add_wall_bevel_box_col(b_base, w, s, t0, t1, 0.078, 0.118,
                               2.05, 2.10, bev=0.006, col_kind="conduit")
        for frac in (0.32, 0.68):
            tc = t0 + (t1 - t0) * frac
            add_wall_bevel_box_col(b_base, w, s, tc - 0.09, tc + 0.09,
                                   0.078, 0.140, 1.98, 2.16,
                                   bev=0.004, col_kind="junction_box")
        stats["conduits"] += 1

    # 百叶通风口（放在仓库高窗之间的大空隙）
    vent_count = 0
    for w, s in wh:
        if vent_count >= 3:
            break
        intervals = win_map.get((w["id"], s), [])
        gaps = seg_gaps(w, intervals, margin=0.10, edge=0.24)
        for ga, gb in sorted(gaps, key=lambda g: g[0] - g[1]):
            glen = gb - ga
            if glen < 0.85:
                continue
            tc = (ga + gb) / 2.0
            width = min(0.72, glen - 0.14)
            if existing_blocked(existing, w, s,
                                tc - width / 2.0, tc + width / 2.0, pad=0.04):
                continue
            add_wall_bevel_box_col(b_base, w, s, tc - width / 2.0,
                                   tc + width / 2.0, 0.078, 0.125,
                                   1.41, 1.81, bev=0.006,
                                   col_kind="louver_vent")
            add_wall_quad(b_details, w, s, tc, width - 0.05,
                          1.44, 1.78, 0.128,
                          tile=tile_uv(TILE_RECTS["vent"]))
            existing.append({"w": w, "s": s, "tc": tc,
                             "half": width / 2.0})
            stats["vents"] += 1
            vent_count += 1
            break
    return stats


def add_batch2_details(b_details, b_trim, b_base, b_accent, b_trunk):
    """第二批校园细节：所有新增立体实体均带简化碰撞；平面贴片不加碰撞。"""
    stats = {
        "banners": 0, "wheel_stops": 0, "bay_decals": 0, "ev_chargers": 0,
        "corner_flags": 0, "scoreboards": 0, "canopies": 0,
        "pier": 0, "lifebuoy": 0, "bollards": 0, "lilies": 0,
        "wayfinders": 0, "floor_labels": 0,
    }

    # 1) 路灯道旗：挂在既有 8 盏路灯杆上（z 0.56-0.96，位于车体/相机上方）
    for i, (lx, ly, yaw_deg) in enumerate(S.CAMPUS_STREET_LAMPS):
        yaw = math.radians(yaw_deg)
        tile = "banner_a" if i % 2 == 0 else "banner_b"
        add_campus_box(b_base, lx, ly, yaw, -0.045, 0.045, -0.045, 0.045,
                       0.90, 0.99)
        add_campus_box(b_base, lx, ly, yaw, 0.045, 0.42, -0.014, 0.014,
                       0.955, 0.975)
        add_campus_box(b_base, lx, ly, yaw, 0.045, 0.42, -0.014, 0.014,
                       0.535, 0.555)
        add_campus_box(b_trim, lx, ly, yaw, 0.405, 0.42, -0.010, 0.010,
                       0.54, 0.97)
        for side in (-1, 1):
            pts = ((0.12, side * 0.008, 0.56), (0.40, side * 0.008, 0.56),
                   (0.40, side * 0.008, 0.96), (0.12, side * 0.008, 0.96))
            add_campus_quad_plane(b_details, lx, ly, yaw, pts,
                                  (0.0, side, 0.0), tile)
        register_local_collision(lx, ly, yaw, 0.045, 0.42, -0.02, 0.02,
                                 0.535, 0.975, "lamp_banner")
        stats["banners"] += 1

    # 2) 停车位：限位器、地面编号
    for wx, wy in ((23.96, 2.36), (23.90, 6.26), (23.96, 7.50)):
        add_campus_box(b_trim, wx, wy, 0.0, -0.05, 0.05, -0.23, 0.23, 0.0, 0.07)
        for sy in (-1, 1):
            add_campus_box(b_base, wx, wy, 0.0, -0.056, 0.056,
                           sy * 0.20, sy * 0.24, 0.0, 0.075)
        add_campus_box(b_accent, wx, wy, 0.0, -0.035, 0.035,
                       -0.16, 0.16, 0.07, 0.074)
        register_local_collision(wx, wy, 0.0, -0.056, 0.056,
                                 -0.24, 0.24, 0.0, 0.075, "wheel_stop")
        stats["wheel_stops"] += 1
    for tile, bx, by in (("bay_1", 24.47, 3.00), ("bay_2", 24.47, 4.30),
                         ("bay_3", 24.47, 6.90)):
        add_campus_quad_h(b_details, bx, by, 0.0, -0.21, 0.21,
                          -0.14, 0.14, 0.004, tile)
        stats["bay_decals"] += 1
    # 3) 运动场：4 个角旗、北侧记分牌、看台间既有长椅的遮阳棚
    def tri_both(b, p0, p1, p2):
        b.add((p0, p1, p2))
        b.add((p0, p2, p1))

    for fx, fy, fyaw in ((-20.65, 7.20, 0.0), (-10.75, 7.20, math.pi),
                         (-20.65, 13.40, 0.0), (-10.75, 13.40, math.pi)):
        add_cyl_smooth(b_base, fx, fy, 0.0, 0.92, 0.020, 0.014, sides=8)
        add_campus_bevel_box(b_trim, fx, fy, 0.0, -0.06, 0.06,
                             -0.06, 0.06, 0.0, 0.035, bev=0.006)
        add_campus_bevel_box(b_trim, fx, fy, 0.0, -0.025, 0.025,
                             -0.025, 0.025, 0.92, 0.95, bev=0.004)
        ux, uy = math.cos(fyaw), math.sin(fyaw)
        p0 = (fx, fy, 0.93)
        q1 = campus_point(fx, fy, fyaw, 0.27, 0.0)
        q2 = campus_point(fx, fy, fyaw, 0.0, 0.0)
        p1 = (q1[0], q1[1], 0.83)
        p2 = (q2[0], q2[1], 0.71)
        tri_both(b_accent, p0, p1, p2)
        register_local_collision(fx, fy, 0.0, -0.06, 0.06, -0.06, 0.06,
                                 0.0, 0.035, "corner_flag_base")
        register_local_collision(fx, fy, 0.0, -0.03, 0.03, -0.03, 0.03,
                                 0.035, 0.95, "corner_flag_pole")
        register_local_collision(fx, fy, fyaw, 0.0, 0.27, -0.012, 0.012,
                                 0.71, 0.93, "corner_flag_cloth")
        stats["corner_flags"] += 1

    sx, sy = -14.0, 16.17
    for px in (-0.62, 0.62):
        add_campus_bevel_box(b_trim, sx, sy, 0.0, px - 0.08, px + 0.08,
                             -0.10, 0.08, 0.0, 0.07, bev=0.008)
        add_campus_bevel_box(b_base, sx, sy, 0.0, px - 0.04, px + 0.04,
                             -0.04, 0.04, 0.07, 1.52, bev=0.006)
        register_local_collision(sx, sy, 0.0, px - 0.08, px + 0.08,
                                 -0.10, 0.08, 0.0, 0.07, "scoreboard_base")
        register_local_collision(sx, sy, 0.0, px - 0.04, px + 0.04,
                                 -0.04, 0.04, 0.07, 1.52, "scoreboard_post")
    add_campus_bevel_box(b_base, sx, sy, 0.0, -0.78, 0.78, -0.07, 0.0,
                         1.02, 1.76, bev=0.010)
    add_campus_bevel_box(b_accent, sx, sy, 0.0, -0.80, 0.80,
                         -0.078, -0.02, 1.74, 1.79, bev=0.008)
    add_campus_bevel_box(b_trim, sx, sy, 0.0, -0.78, 0.78, -0.045, 0.0,
                         0.99, 1.03, bev=0.006)
    pts = ((-0.72, -0.073, 1.08), (0.72, -0.073, 1.08),
           (0.72, -0.073, 1.70), (-0.72, -0.073, 1.70))
    add_campus_quad_plane(b_details, sx, sy, 0.0, pts,
                          (0.0, -1.0, 0.0), "scoreboard")
    register_local_collision(sx, sy, 0.0, -0.80, 0.80, -0.08, 0.0,
                             1.02, 1.79, "scoreboard_panel")
    stats["scoreboards"] += 1

    # 看台南侧既有长椅遮阳棚（位于两看台间，避开长椅与既有碰撞）
    cx, cy = -16.50, 4.20
    add_campus_bevel_box(b_accent, cx, cy, 0.0, -0.64, 0.64, -0.38, 0.24,
                         1.56, 1.63, bev=0.010)
    add_campus_bevel_box(b_trim, cx, cy, 0.0, -0.66, 0.66, 0.20, 0.25,
                         1.53, 1.645, bev=0.006)
    add_campus_bevel_box(b_trim, cx, cy, 0.0, -0.58, 0.58, -0.32, -0.25,
                         1.48, 1.56, bev=0.006)
    for px in (-0.48, 0.48):
        add_campus_bevel_box(b_base, cx, cy, 0.0, px - 0.028, px + 0.028,
                             -0.32, -0.25, 0.05, 1.50, bev=0.004)
        add_campus_bevel_box(b_trim, cx, cy, 0.0, px - 0.075, px + 0.075,
                             -0.34, -0.21, 0.0, 0.05, bev=0.004)
        add_campus_bevel_box(b_base, cx, cy, 0.0, px - 0.025, px + 0.025,
                             -0.30, 0.20, 1.48, 1.53, bev=0.004)
        register_local_collision(cx, cy, 0.0, px - 0.075, px + 0.075,
                                 -0.34, -0.21, 0.0, 0.05, "bench_canopy_foot")
        register_local_collision(cx, cy, 0.0, px - 0.028, px + 0.028,
                                 -0.32, -0.25, 0.05, 1.50, "bench_canopy_post")
    register_local_collision(cx, cy, 0.0, -0.66, 0.66, -0.38, 0.25,
                             1.48, 1.645, "bench_canopy_roof")
    stats["canopies"] += 1

    # 4) 湖岸：东岸木栈桥（伸入湖面 1.85m）、救生圈架、岸桩、8 株粉/白睡莲
    px0, py0, pyaw = 8.0, 4.25, math.pi
    add_campus_bevel_box(b_base, px0, py0, pyaw, -0.30, 1.85, -0.40, 0.40,
                         0.02, 0.055, bev=0.005)
    for i in range(7):
        xa = -0.28 + i * 0.30
        add_campus_bevel_box(b_trunk, px0, py0, pyaw, xa, xa + 0.28,
                             -0.44, 0.44, 0.055, 0.13, bev=0.008)
    register_local_collision(px0, py0, pyaw, -0.30, 1.85, -0.44, 0.44,
                             0.02, 0.13, "pier_deck")
    for px in (-0.18, 0.78, 1.74):
        for ly in (-0.38, 0.38):
            wx, wy = campus_point(px0, py0, pyaw, px, ly)
            add_cyl_smooth(b_trunk, wx, wy, -0.18, 0.06, 0.060, 0.055, sides=10)
            add_cyl_smooth(b_trunk, wx, wy, 0.05, 0.58, 0.055, 0.048, sides=10)
            add_cyl_smooth(b_trim, wx, wy, 0.58, 0.61, 0.055, 0.045, sides=10)
            register_local_collision(px0, py0, pyaw, px - 0.055, px + 0.055,
                                     ly - 0.055, ly + 0.055, 0.05, 0.61,
                                     "pier_post")
    add_campus_bevel_box(b_trunk, px0, py0, pyaw, -0.20, 1.74, -0.44,
                         -0.395, 0.46, 0.54, bev=0.006)
    add_campus_bevel_box(b_trunk, px0, py0, pyaw, -0.20, 1.74, 0.395,
                         0.44, 0.46, 0.54, bev=0.006)
    add_campus_bevel_box(b_trunk, px0, py0, pyaw, 1.70, 1.755, -0.44,
                         0.44, 0.46, 0.54, bev=0.006)
    add_campus_bevel_box(b_trim, px0, py0, pyaw, -0.45, -0.30, -0.28,
                         0.28, 0.0, 0.075, bev=0.008)
    register_local_collision(px0, py0, pyaw, -0.20, 1.74, -0.44, -0.395,
                             0.46, 0.54, "pier_rail")
    register_local_collision(px0, py0, pyaw, -0.20, 1.74, 0.395, 0.44,
                             0.46, 0.54, "pier_rail")
    register_local_collision(px0, py0, pyaw, 1.70, 1.755, -0.44, 0.44,
                             0.46, 0.54, "pier_rail")
    stats["pier"] += 1

    # 救生圈挂板：固定在栈桥北侧护栏外侧，不再占用湖岸道路
    def add_ring_xz(b_a, b_t, cx, cy, yaw, cz, r_in, r_out, thick_y, segs=12):
        ux, uy = math.cos(yaw), math.sin(yaw)
        vx, vy = -uy, ux

        def qquad(b, pts_l, want_l):
            pts = tuple((cx + ux * lx + vx * ly, cy + uy * lx + vy * ly, z)
                        for lx, ly, z in pts_l)
            wx = ux * want_l[0] + vx * want_l[1]
            wy = uy * want_l[0] + vy * want_l[1]
            add_quad_oriented(b, pts, (wx, wy, want_l[2]))

        ht = thick_y / 2.0
        for k in range(segs):
            a0 = 2.0 * math.pi * k / segs
            a1 = 2.0 * math.pi * (k + 1) / segs
            am = (a0 + a1) / 2.0
            b = b_a if k % 3 == 0 else b_t
            c0, s0 = math.cos(a0), math.sin(a0)
            c1, s1 = math.cos(a1), math.sin(a1)
            cm, sm = math.cos(am), math.sin(am)
            qquad(b, ((r_in * c0, -ht, cz + r_in * s0),
                      (r_out * c0, -ht, cz + r_out * s0),
                      (r_out * c1, -ht, cz + r_out * s1),
                      (r_in * c1, -ht, cz + r_in * s1)), (0.0, -1.0, 0.0))
            qquad(b, ((r_in * c0, ht, cz + r_in * s0),
                      (r_in * c1, ht, cz + r_in * s1),
                      (r_out * c1, ht, cz + r_out * s1),
                      (r_out * c0, ht, cz + r_out * s0)), (0.0, 1.0, 0.0))
            qquad(b, ((r_out * c0, -ht, cz + r_out * s0),
                      (r_out * c0, ht, cz + r_out * s0),
                      (r_out * c1, ht, cz + r_out * s1),
                      (r_out * c1, -ht, cz + r_out * s1)), (cm, 0.0, sm))
            qquad(b, ((r_in * c0, -ht, cz + r_in * s0),
                      (r_in * c1, -ht, cz + r_in * s1),
                      (r_in * c1, ht, cz + r_in * s1),
                      (r_in * c0, ht, cz + r_in * s0)), (-cm, 0.0, -sm))

    lb_lx, lb_ly = 0.25, -0.44
    lb_wx, lb_wy = campus_point(px0, py0, pyaw, lb_lx, lb_ly)
    add_campus_box(b_trunk, px0, py0, pyaw, lb_lx - 0.30, lb_lx + 0.30,
                   lb_ly - 0.04, lb_ly, 0.50, 1.10)
    add_campus_box(b_base, px0, py0, pyaw, lb_lx - 0.30, lb_lx + 0.30,
                   lb_ly - 0.048, lb_ly - 0.036, 1.08, 1.12)
    add_ring_xz(b_accent, b_trim, lb_wx, lb_wy + 0.0675, 0.0, 0.80,
                0.19, 0.25, 0.055)
    register_local_collision(px0, py0, pyaw, lb_lx - 0.31, lb_lx + 0.31,
                             lb_ly - 0.095, lb_ly, 0.50, 1.12,
                             "lifebuoy_mount")
    stats["lifebuoy"] += 1

    for bx, by in ((8.40, 3.85), (8.40, 4.65)):
        add_cyl_smooth(b_trunk, bx, by, 0.0, 0.42, 0.062, 0.052, sides=12)
        add_cyl_smooth(b_trim, bx, by, 0.42, 0.46, 0.066, 0.055, sides=12)
        register_local_collision(bx, by, 0.0, -0.07, 0.07, -0.07, 0.07,
                                 0.0, 0.46, "shore_bollard")
        stats["bollards"] += 1

    for tile, gx, gy in (
            ("lily_pink", 1.82, 4.20), ("lily_white", 0.58, 4.20),
            ("lily_white", -1.58, 4.80), ("lily_pink", -2.82, 4.80),
            ("lily_pink", 5.42, 4.60), ("lily_white", 4.18, 4.60),
            ("lily_white", 2.82, 7.80), ("lily_pink", 1.58, 7.80)):
        add_campus_quad_h(b_details, gx, gy, 0.0, -0.16, 0.16,
                          -0.11, 0.11, 0.028, tile)
        petal_tile = "petal_pink" if tile == "lily_pink" else "petal_white"
        for k in range(5):
            a = 2.0 * math.pi * k / 5.0 + (0.25 if gx > 0 else -0.1)
            ca, sa = math.cos(a), math.sin(a)
            tx, ty = -sa, ca

            def lpt(r, t, z):
                return (gx + ca * r + tx * t, gy + sa * r + ty * t, z)

            petal = (lpt(0.012, 0.0, 0.038), lpt(0.058, 0.034, 0.074),
                     lpt(0.112, 0.0, 0.060), lpt(0.058, -0.034, 0.074))
            add_uv_quad_rect(b_details, petal, (0.0, 0.0, 1.0),
                             TILE_RECTS[petal_tile])
            add_uv_quad_rect(b_details, petal, (0.0, 0.0, -1.0),
                             TILE_RECTS[petal_tile])
        add_campus_quad_h(b_details, gx, gy, 0.0, -0.028, 0.028,
                          -0.028, 0.028, 0.080, "petal_yellow")
        register_collision_box(gx, gy, 0.040, 0.30, 0.20, 0.080, 0.0,
                               "water_lily")
        stats["lilies"] += 1

    # 5) 指路立牌（三向箭头叶片）与室内地面区域编号贴片
    for wx, wy, yaw_deg in ((16.0, -2.0, 10.0), (-2.35, 8.25, -20.0),
                            (5.65, -9.65, 150.0)):
        yaw = math.radians(yaw_deg)
        add_campus_bevel_box(b_trim, wx, wy, yaw, -0.09, 0.09, -0.09, 0.09,
                             0.0, 0.07, bev=0.010)
        add_cyl_smooth(b_base, wx, wy, 0.07, 1.12, 0.028, 0.028, sides=10)
        add_cyl_smooth(b_accent, wx, wy, 1.12, 1.19, 0.045, 0.045, sides=10)
        register_local_collision(wx, wy, yaw, -0.09, 0.09, -0.09, 0.09,
                                 0.0, 0.07, "wayfind_base")
        register_local_collision(wx, wy, yaw, -0.03, 0.03, -0.03, 0.03,
                                 0.07, 1.19, "wayfind_post")
        for off, tile, zc in ((0.0, "wayfind_a", 0.64),
                              (62.0, "wayfind_b", 0.81),
                              (-58.0, "wayfind_a", 0.98)):
            ang = yaw + math.radians(off)
            r0, r1 = 0.045, 0.475
            half = (r1 - r0) / 2.0
            cz = campus_point(wx, wy, ang, (r0 + r1) / 2.0, 0.0)
            bx, by = cz
            add_campus_bevel_box(b_accent, bx, by, ang, -half, half,
                                 -0.012, 0.012, zc - 0.0775, zc + 0.0775,
                                 bev=0.004)
            for side in (-1, 1):
                pts = ((-half * 0.94, side * 0.0135, zc - 0.070),
                       (half * 0.94, side * 0.0135, zc - 0.070),
                       (half * 0.94, side * 0.0135, zc + 0.070),
                       (-half * 0.94, side * 0.0135, zc + 0.070))
                add_campus_quad_plane(b_details, bx, by, ang, pts,
                                      (0.0, side, 0.0), tile)
            register_local_collision(bx, by, ang, -half, half, -0.012, 0.012,
                                     zc - 0.0775, zc + 0.0775, "wayfind_blade")
        stats["wayfinders"] += 1

    for tile, fx, fy in (("floor_a", 11.80, 13.30),
                         ("floor_b", 18.50, 8.20),
                         ("floor_c", 18.20, 2.50),
                         ("floor_wh", -13.05, -5.65),
                         ("floor_b2", 3.50, -12.20)):
        w = 1.10 if tile == "floor_wh" else 1.50
        h = 0.76 if tile == "floor_wh" else 1.04
        add_campus_quad_h(b_details, fx, fy, 0.0, -w / 2.0, w / 2.0,
                          -h / 2.0, h / 2.0, 0.006, tile)
        stats["floor_labels"] += 1
    return stats


def add_batch3_details(segments, base_np, W, H, b_details, b_trim, b_base,
                       b_accent, b_trunk):
    """第三批细节：室内家具、仓储陈设、场地标线与室外设施；立体实体带简化碰撞。"""
    stats = {
        "tables": 0, "chairs": 0, "stools": 0, "bookshelves": 0,
        "cabinets": 0, "pallet_truck": 0, "crate_stacks": 0,
        "fire_cabinets": 0, "floor_hatches": 0, "floor_line_dashes": 0,
        "track_lanes": 0, "vending": 0, "waste_bins": 0,
    }

    def add_table(cx, cy, yaw, w, d, kind="table"):
        add_campus_bevel_box(b_trunk, cx, cy, yaw, -w / 2.0, w / 2.0,
                             -d / 2.0, d / 2.0, 0.575, 0.62, bev=0.010)
        add_campus_bevel_box(b_trim, cx, cy, yaw, -w / 2.0 + 0.05,
                             w / 2.0 - 0.05, -d / 2.0 + 0.04,
                             d / 2.0 - 0.04, 0.52, 0.575, bev=0.004)
        for px in (-w / 2.0 + 0.07, w / 2.0 - 0.07):
            for py in (-d / 2.0 + 0.06, d / 2.0 - 0.06):
                add_campus_bevel_box(b_base, cx, cy, yaw, px - 0.025,
                                     px + 0.025, py - 0.025, py + 0.025,
                                     0.0, 0.52, bev=0.004)
        for py in (-d / 2.0 + 0.06, d / 2.0 - 0.06):
            add_campus_bevel_box(b_base, cx, cy, yaw, -w / 2.0 + 0.11,
                                 w / 2.0 - 0.11, py - 0.016, py + 0.016,
                                 0.14, 0.18, bev=0.003)
        register_local_collision(cx, cy, yaw, -w / 2.0, w / 2.0,
                                 -d / 2.0, d / 2.0, 0.0, 0.62, kind)
        stats["tables"] += 1

    def add_chair(cx, cy, yaw, back=b_accent):
        for px in (-0.14, 0.14):
            for py in (-0.13, 0.13):
                add_campus_bevel_box(b_base, cx, cy, yaw, px - 0.017,
                                     px + 0.017, py - 0.017, py + 0.017,
                                     0.0, 0.31, bev=0.004)
        for px in (-0.14, 0.14):
            add_campus_bevel_box(b_base, cx, cy, yaw, px - 0.013,
                                 px + 0.013, -0.11, 0.11, 0.12, 0.15,
                                 bev=0.003)
        add_campus_bevel_box(b_trunk, cx, cy, yaw, -0.17, 0.17, -0.16,
                             0.16, 0.31, 0.35, bev=0.008)
        add_campus_bevel_box(back, cx, cy, yaw, -0.16, 0.16, 0.13, 0.17,
                             0.35, 0.65, bev=0.008)
        register_local_collision(cx, cy, yaw, -0.18, 0.18, -0.17, 0.18,
                                 0.0, 0.65, "chair")
        stats["chairs"] += 1

    def add_stool(cx, cy):
        add_cyl_smooth(b_base, cx, cy, 0.0, 0.032, 0.16, 0.15, sides=16)
        add_cyl_smooth(b_base, cx, cy, 0.032, 0.40, 0.036, 0.028,
                       sides=12, caps=False)
        add_cyl_smooth(b_trunk, cx, cy, 0.40, 0.445, 0.15, 0.15, sides=18)
        add_cyl_smooth(b_accent, cx, cy, 0.445, 0.46, 0.13, 0.13, sides=18)
        register_local_collision(cx, cy, 0.0, -0.15, 0.15, -0.15, 0.15,
                                 0.0, 0.46, "stool")
        stats["stools"] += 1

    def add_bookshelf(cx, cy, yaw, w=1.0, d=0.32, h=1.28):
        for px in (-w / 2.0 + 0.025, w / 2.0 - 0.025):
            add_campus_bevel_box(b_trunk, cx, cy, yaw, px - 0.025,
                                 px + 0.025, -d / 2.0, d / 2.0, 0.0, h,
                                 bev=0.004)
        add_campus_bevel_box(b_trunk, cx, cy, yaw, -w / 2.0, w / 2.0,
                             -d / 2.0, d / 2.0, 0.0, 0.04, bev=0.005)
        add_campus_bevel_box(b_trunk, cx, cy, yaw, -w / 2.0, w / 2.0,
                             -d / 2.0, d / 2.0, h - 0.04, h, bev=0.005)
        add_campus_bevel_box(b_trunk, cx, cy, yaw, -w / 2.0, w / 2.0,
                             d / 2.0 - 0.025, d / 2.0, 0.04, h - 0.04,
                             bev=0.004)
        pts = ((-w / 2.0 + 0.06, d / 2.0 - 0.075, 0.06),
               (w / 2.0 - 0.06, d / 2.0 - 0.075, 0.06),
               (w / 2.0 - 0.06, d / 2.0 - 0.075, h - 0.05),
               (-w / 2.0 + 0.06, d / 2.0 - 0.075, h - 0.05))
        add_campus_quad_plane(b_details, cx, cy, yaw, pts,
                              (0.0, -1.0, 0.0), "books")
        for zs in tuple(0.06 + (h - 0.11) * f for f in (0.25, 0.50, 0.75)):
            add_campus_bevel_box(b_trim, cx, cy, yaw, -w / 2.0 + 0.03,
                                 w / 2.0 - 0.03, -d / 2.0 + 0.015,
                                 d / 2.0 - 0.03, zs - 0.02, zs + 0.02,
                                 bev=0.003)
        register_local_collision(cx, cy, yaw, -w / 2.0, w / 2.0,
                                 -d / 2.0, d / 2.0, 0.0, h, "bookshelf")
        stats["bookshelves"] += 1

    def add_cabinet(cx, cy, yaw, w=0.9, d=0.35, h=0.95):
        add_campus_bevel_box(b_base, cx, cy, yaw, -w / 2.0, w / 2.0,
                             -d / 2.0, d / 2.0, 0.0, 0.06, bev=0.004)
        add_campus_bevel_box(b_trim, cx, cy, yaw, -w / 2.0, w / 2.0,
                             -d / 2.0, d / 2.0, 0.06, h, bev=0.006)
        add_campus_bevel_box(b_trunk, cx, cy, yaw, -w / 2.0 - 0.015,
                             w / 2.0 + 0.015, -d / 2.0 - 0.015,
                             d / 2.0 + 0.015, h, h + 0.035, bev=0.005)
        for dx0, dx1 in ((-w / 2.0 + 0.012, -0.006), (0.006, w / 2.0 - 0.012)):
            add_campus_bevel_box(b_trim, cx, cy, yaw, dx0, dx1,
                                 -d / 2.0 - 0.010, -d / 2.0 - 0.001,
                                 0.085, h - 0.015, bev=0.004)
        add_campus_bevel_box(b_base, cx, cy, yaw, -0.006, 0.006,
                             -d / 2.0 - 0.0095, -d / 2.0 - 0.006,
                             0.085, h - 0.015, bev=0.001)
        for px in (-0.09, 0.09):
            add_campus_bevel_box(b_base, cx, cy, yaw, px - 0.012, px + 0.012,
                                 -d / 2.0 - 0.032, -d / 2.0 - 0.010,
                                 0.48, 0.54, bev=0.003)
        register_local_collision(cx, cy, yaw, -w / 2.0, w / 2.0,
                                 -d / 2.0, d / 2.0, 0.0, h + 0.035, "cabinet")
        stats["cabinets"] += 1

    # 1) A 栋会议室：长桌 + 4 椅 + 靠东墙书架
    add_table(15.30, 13.35, 0.0, 1.30, 0.70)
    for cx_, cy_, yaw_ in ((14.95, 12.78, math.pi),
                           (15.65, 12.78, math.pi),
                           (14.95, 13.92, 0.0),
                           (15.65, 13.92, 0.0)):
        add_chair(cx_, cy_, yaw_)
    add_bookshelf(18.37, 13.30, -math.pi / 2.0)

    # 2) B 栋办公室：办公桌 + 椅 + 文件柜
    add_table(20.90, 9.97, 0.0, 1.15, 0.55, kind="desk")
    add_chair(20.90, 9.42, math.pi)
    add_cabinet(18.00, 10.07, 0.0, w=0.85, d=0.35, h=0.92)

    # 3) C 栋实验/会议区：操作台 + 2 凳 + 储物柜
    add_table(20.50, 2.95, 0.0, 1.30, 0.60, kind="lab_bench")
    add_stool(20.20, 2.35)
    add_stool(20.80, 2.35)
    add_cabinet(18.00, 4.87, 0.0, w=0.90, d=0.35, h=0.92)

    # 4) 下层 B：培训桌 + 4 椅 + 靠南墙储物柜
    add_table(7.05, -12.25, 0.0, 1.30, 0.60)
    for cx_, cy_, yaw_ in ((6.70, -12.78, math.pi),
                           (7.40, -12.78, math.pi),
                           (6.70, -11.72, 0.0),
                           (7.40, -11.72, 0.0)):
        add_chair(cx_, cy_, yaw_)
    add_cabinet(1.00, -14.50, math.pi, w=1.00, d=0.35, h=0.92)

    # 5) 仓库陈设：装卸门西侧暂存区内的手动托盘车、木箱堆、壁挂灭火器柜
    px, py, pyaw = -19.65, -13.55, 0.0
    for ly0, ly1 in ((-0.17, -0.08), (0.08, 0.17)):
        add_campus_bevel_box(b_base, px, py, pyaw, -0.28, 1.06, ly0, ly1,
                             0.055, 0.115, bev=0.006)
        add_campus_bevel_box(b_trim, px, py, pyaw, 1.06, 1.10, ly0, ly1,
                             0.055, 0.115, bev=0.004)
    for rx, ry in ((-0.12, -0.12), (-0.12, 0.12),
                   (0.88, -0.12), (0.88, 0.12)):
        add_cyl_smooth_y(b_trunk, px, py, pyaw, rx, ry - 0.030,
                         ry + 0.030, 0.032, 0.032, sides=10)
    add_campus_bevel_box(b_trim, px, py, pyaw, -0.42, -0.20, -0.11, 0.11,
                         0.04, 0.30, bev=0.010)
    add_campus_bevel_box(b_base, px, py, pyaw, -0.40, -0.34, -0.025, 0.025,
                         0.24, 1.10, bev=0.006)
    add_campus_bevel_box(b_accent, px, py, pyaw, -0.45, -0.29, -0.18, 0.18,
                         1.08, 1.14, bev=0.008)
    register_local_collision(px, py, pyaw, -0.45, 1.10, -0.22, 0.22,
                             0.0, 1.14, "pallet_truck")
    stats["pallet_truck"] += 1

    cx, cy, cyaw = -20.95, -13.55, 0.0
    for lx0, lx1, ly0, ly1, z0, z1 in (
            (-0.34, 0.34, -0.26, 0.26, 0.0, 0.42),
            (-0.30, 0.28, -0.24, 0.22, 0.42, 0.80),
            (-0.18, 0.24, -0.20, 0.16, 0.80, 1.06)):
        add_campus_bevel_box(b_trunk, cx, cy, cyaw, lx0, lx1, ly0, ly1,
                             z0, z1, bev=0.010)
        zm = (z0 + z1) / 2.0
        add_campus_bevel_box(b_base, cx, cy, cyaw, lx0 - 0.008, lx1 + 0.008,
                             ly0 - 0.008, ly1 + 0.008,
                             zm - 0.028, zm + 0.028, bev=0.003)
        for px in (lx0, lx1):
            for py in (ly0, ly1):
                add_campus_box(b_trim, cx, cy, cyaw, px - 0.020,
                               px + 0.020, py - 0.020, py + 0.020, z0, z1)
    register_local_collision(cx, cy, cyaw, -0.36, 0.36, -0.28, 0.28,
                             0.0, 1.06, "crate_stack")
    stats["crate_stacks"] += 1

    fire_wall = None
    for w in segments:
        if w["id"] == "Wall_5_0":
            fire_wall = w
            break
    if fire_wall is None:
        for w in segments:
            for s in (1, -1):
                if (w["L"] > 2.0
                        and sample_style(w, s, base_np, W, H) == "warehouse_int"):
                    fire_wall = w
                    break
            if fire_wall is not None:
                break
    if fire_wall is not None:
        s = 1
        tc = 0.0
        add_wall_bevel_box_col(b_base, fire_wall, s, tc - 0.19, tc + 0.19,
                               0.078, 0.20, 0.98, 1.44,
                               bev=0.008, col_kind="fire_cabinet")
        add_wall_bevel_box(b_trim, fire_wall, s, tc - 0.21, tc + 0.21,
                           0.074, 0.205, 0.94, 0.98, bev=0.006)
        add_wall_bevel_box(b_trim, fire_wall, s, tc - 0.21, tc + 0.21,
                           0.074, 0.205, 1.44, 1.48, bev=0.006)
        for hz in (1.05, 1.37):
            add_wall_bevel_box(b_trim, fire_wall, s, tc + 0.155, tc + 0.185,
                               0.198, 0.214, hz - 0.035, hz + 0.035,
                               bev=0.003)
        add_wall_quad(b_details, fire_wall, s, tc, 0.34, 1.01, 1.41, 0.203,
                      tile=tile_uv(TILE_RECTS["fire_cab"]))
        stats["fire_cabinets"] += 1

    # 6) 仓库与运动场地面标线（平面贴片，不加碰撞）
    add_campus_quad_h(b_details, -20.4, -13.55, 0.0, -1.0, 1.0,
                      -0.6, 0.6, 0.006, "floor_hatch")
    stats["floor_hatches"] += 1
    for i, (ly, tile) in enumerate(zip(
            (6.45, 6.175, 5.925, 5.65),
            ("lane_1", "lane_2", "lane_3", "lane_4"))):
        add_campus_quad_h(b_details, -17.6, ly, 0.0, -0.11, 0.11,
                          -0.11, 0.11, 0.004, tile)
        stats["track_lanes"] += 1

    # 7) 室内设施：C 栋门厅自动售货机；看台旁分类垃圾桶
    vx, vy, vyaw = 18.15, 0.655, math.pi
    add_campus_bevel_box(b_trim, vx, vy, vyaw, -0.32, 0.32, -0.23, 0.23,
                         0.0, 0.08, bev=0.006)
    add_campus_bevel_box(b_base, vx, vy, vyaw, -0.31, 0.31, -0.22, 0.22,
                         0.08, 1.00, bev=0.010)
    add_campus_bevel_box(b_accent, vx, vy, vyaw, -0.32, 0.32, -0.23, 0.23,
                         1.00, 1.06, bev=0.008)
    add_campus_bevel_box(b_base, vx, vy, vyaw, -0.29, 0.29, -0.229, -0.22,
                         0.10, 0.94, bev=0.004)
    for sx in (-1, 1):
        add_campus_bevel_box(b_trim, vx, vy, vyaw,
                             sx * 0.292, sx * 0.312, -0.242, -0.229,
                             0.09, 0.97, bev=0.003)
    pts = ((-0.27, -0.230, 0.12), (0.27, -0.230, 0.12),
           (0.27, -0.230, 0.92), (-0.27, -0.230, 0.92))
    add_campus_quad_plane(b_details, vx, vy, vyaw, pts,
                          (0.0, -1.0, 0.0), "vending")
    register_local_collision(vx, vy, vyaw, -0.33, 0.33, -0.24, 0.24,
                             0.0, 1.06, "vending_machine")
    stats["vending"] += 1

    bx, by, byaw = -15.35, 4.15, 0.0
    add_campus_bevel_box(b_base, bx, by, byaw, -0.23, 0.23, -0.15, 0.15,
                         0.0, 0.48, bev=0.010)
    add_campus_bevel_box(b_trim, bx, by, byaw, -0.245, 0.245, -0.165, 0.165,
                         0.48, 0.54, bev=0.006)
    add_campus_bevel_box(b_accent, bx, by, byaw, -0.22, -0.01, -0.13, 0.13,
                         0.54, 0.57, bev=0.006)
    add_campus_bevel_box(b_base, bx, by, byaw, 0.01, 0.22, -0.13, 0.13,
                         0.54, 0.565, bev=0.006)
    add_campus_bevel_box(b_accent, bx, by, byaw, -0.19, -0.03, -0.159,
                         -0.148, 0.20, 0.40, bev=0.003)
    add_campus_bevel_box(b_trim, bx, by, byaw, 0.03, 0.19, -0.159, -0.148,
                         0.20, 0.40, bev=0.003)
    register_local_collision(bx, by, byaw, -0.25, 0.25, -0.17, 0.17,
                             0.0, 0.57, "waste_bin")
    stats["waste_bins"] += 1
    return stats


def add_batch4_details(segments, b_details, b_trim, b_base, b_accent,
                       b_trunk, b_dark, b_mid):
    """第四批视觉细节增强：室内墙面板/桌面设备/绿植/演讲台、仓储 drums/防撞柱、
    室外旗帜与湖面小船；新增立体实体带简化碰撞。"""
    stats = {
        "projector_screens": 0, "whiteboards": 0, "notice_boards": 0,
        "safety_boards": 0, "wall_clocks": 0, "indoor_plants": 0,
        "water_dispensers": 0, "laptops": 0, "monitors": 0, "keyboards": 0,
        "pc_towers": 0, "microscopes": 0, "tube_racks": 0, "podiums": 0,
        "indoor_bins": 0, "warehouse_drums": 0, "safety_bollards": 0,
        "packing_cartons": 0, "dock_stripes": 0, "flagpoles": 0,
        "rowboats": 0,
    }
    walls_by_id = {w["id"]: w for w in segments}

    def get_wall(wid):
        w = walls_by_id.get(wid)
        if w is None:
            raise RuntimeError(f"batch4 wall missing: {wid}")
        return w

    def wall_tc(w, wx, wy):
        return (wx - w["x"]) * w["u"][0] + (wy - w["y"]) * w["u"][1]

    def add_wall_panel(wid, s, wx, wy, width, z0, z1, tile, frame_b,
                       stat_key, kind, frame_margin=0.035, thick=0.032):
        w = get_wall(wid)
        tc = wall_tc(w, wx, wy)
        t_out0, t_out1 = tc - width / 2.0 - frame_margin, tc + width / 2.0 + frame_margin
        t_in0, t_in1 = tc - width / 2.0, tc + width / 2.0
        z_out0, z_out1 = z0 - frame_margin, z1 + frame_margin
        n0, n1 = 0.078, 0.078 + thick
        register_wall_collision(w, s, t_out0, t_out1, n0, n1,
                                z_out0, z_out1, kind)
        rail_bev = min(0.004, frame_margin * 0.25, thick * 0.22)
        add_wall_bevel_box(frame_b, w, s, t_out0, t_out1, n0, n1,
                           z1, z_out1, bev=rail_bev)
        add_wall_bevel_box(frame_b, w, s, t_out0, t_out1, n0, n1,
                           z_out0, z0, bev=rail_bev)
        add_wall_bevel_box(frame_b, w, s, t_out0, t_in0, n0, n1,
                           z0, z1, bev=rail_bev)
        add_wall_bevel_box(frame_b, w, s, t_in1, t_out1, n0, n1,
                           z0, z1, bev=rail_bev)
        recess = max(0.004, thick * 0.34)
        add_wall_quad(b_details, w, s, tc, width, z0, z1,
                      n1 - recess, tile=tile_uv(TILE_RECTS[tile]))
        stats[stat_key] += 1
        return w, tc

    # 1) 室内墙面：A 投影幕与挂钟、B 公告栏与挂钟、C 实验室安全板与挂钟、
    #    B2 白板与挂钟、仓库安全板
    add_wall_panel("Wall_128_0", 1, 18.65, 14.72, 1.55, 1.00, 1.82,
                   "slide_screen", b_base, "projector_screens",
                   "projector_screen", frame_margin=0.04, thick=0.036)
    w_a = get_wall("Wall_128_0")
    tc_a = wall_tc(w_a, 18.65, 14.72)
    add_wall_box(b_trim, w_a, 1, tc_a - 0.81, tc_a + 0.81,
                 0.080, 0.132, 1.82, 1.87)
    add_wall_panel("Wall_128_0", 1, 18.65, 12.25, 0.38, 1.42, 1.80,
                   "clock_face", b_base, "wall_clocks", "wall_clock",
                   frame_margin=0.025, thick=0.026)
    add_wall_panel("Wall_124_0", 1, 19.35, 10.36, 1.50, 1.05, 1.80,
                   "notice_board", b_trunk, "notice_boards", "notice_board")
    add_wall_panel("Wall_124_0", 1, 22.05, 10.36, 0.38, 1.42, 1.80,
                   "clock_face", b_base, "wall_clocks", "wall_clock",
                   frame_margin=0.025, thick=0.026)
    add_wall_panel("Wall_120_0", 1, 20.50, 5.16, 1.30, 1.15, 1.80,
                   "safety_board", b_base, "safety_boards", "safety_board")
    add_wall_panel("Wall_119_0", 1, 22.90, 3.80, 0.38, 1.42, 1.80,
                   "clock_face", b_base, "wall_clocks", "wall_clock",
                   frame_margin=0.025, thick=0.026)
    add_wall_panel("Wall_51_0", -1, 10.08, -12.25, 1.60, 1.05, 1.85,
                   "whiteboard", b_base, "whiteboards", "whiteboard")
    add_wall_panel("Wall_51_0", -1, 10.08, -10.85, 0.38, 1.42, 1.80,
                   "clock_face", b_base, "wall_clocks", "wall_clock",
                   frame_margin=0.025, thick=0.026)
    add_wall_panel("Wall_12_1", 1, -14.40, -15.28, 1.30, 1.05, 1.70,
                   "safety_board", b_base, "safety_boards", "safety_board")

    # 2) 室内绿植、饮水机、演讲台、实验/办公桌面设备
    def add_indoor_plant(cx, cy, seed=9101):
        add_cyl_smooth(b_trunk, cx, cy, 0.0, 0.27, 0.115, 0.165, sides=16)
        add_cyl_smooth(b_trim, cx, cy, 0.255, 0.30, 0.176, 0.176, sides=16)
        add_cyl_smooth(b_base, cx, cy, 0.295, 0.32, 0.155, 0.155, sides=16)
        add_cyl_smooth(b_trunk, cx, cy, 0.31, 0.62, 0.022, 0.016,
                       sides=10, caps=False)
        add_ico(b_mid, cx, cy, 0.72, 0.19, 0.17, 0.19, seed,
                jitter=0.09, smooth=True)
        add_ico(b_dark, cx + 0.05, cy - 0.04, 0.87, 0.15, 0.14, 0.15,
                seed + 1, jitter=0.10, smooth=True)
        add_ico(b_mid, cx - 0.07, cy + 0.04, 0.62, 0.13, 0.12, 0.13,
                seed + 2, jitter=0.09, smooth=True)
        add_ico(b_dark, cx + 0.02, cy + 0.08, 0.80, 0.12, 0.11, 0.12,
                seed + 3, jitter=0.10, smooth=True)
        register_local_collision(cx, cy, 0.0, -0.21, 0.21, -0.21, 0.21,
                                 0.0, 1.04, "indoor_plant")
        stats["indoor_plants"] += 1

    add_indoor_plant(17.20, 11.80, 9101)
    add_indoor_plant(9.60, -14.42, 9111)

    wd_x, wd_y, wd_yaw = 17.10, 10.06, 0.0
    add_campus_bevel_box(b_trim, wd_x, wd_y, wd_yaw, -0.19, 0.19, -0.19,
                         0.19, 0.0, 0.92, bev=0.008)
    add_campus_bevel_box(b_trim, wd_x, wd_y, wd_yaw, -0.20, 0.20, -0.20,
                         0.20, 0.92, 0.97, bev=0.005)
    add_campus_bevel_box(b_base, wd_x, wd_y, wd_yaw, -0.17, 0.17, -0.198,
                         -0.185, 0.12, 0.88, bev=0.004)
    add_campus_bevel_box(b_accent, wd_x, wd_y, wd_yaw, -0.12, 0.12, -0.203,
                         -0.192, 0.64, 0.80, bev=0.002)
    for tx in (-0.075, 0.075):
        add_campus_bevel_box(b_base, wd_x, wd_y, wd_yaw, tx - 0.025,
                             tx + 0.025, -0.225, -0.195, 0.45, 0.50,
                             bev=0.004)
    add_campus_bevel_box(b_base, wd_x, wd_y, wd_yaw, -0.13, 0.13, -0.238,
                         -0.19, 0.26, 0.29, bev=0.004)
    add_cyl_smooth(b_accent, wd_x, wd_y, 0.97, 1.22, 0.112, 0.138, sides=16)
    add_cyl_smooth(b_accent, wd_x, wd_y, 1.22, 1.34, 0.138, 0.080, sides=16)
    for rz in (1.055, 1.145):
        add_cyl_smooth(b_accent, wd_x, wd_y, rz, rz + 0.016, 0.142, 0.142,
                       sides=16, caps=False)
    add_cyl_smooth(b_trim, wd_x, wd_y, 0.97, 1.005, 0.146, 0.146, sides=16)
    add_cyl_smooth(b_base, wd_x, wd_y, 1.34, 1.365, 0.057, 0.057, sides=12)
    register_local_collision(wd_x, wd_y, wd_yaw, -0.21, 0.21, -0.21, 0.21,
                             0.0, 1.36, "water_dispenser")
    stats["water_dispensers"] += 1

    pd_x, pd_y, pd_yaw = 8.85, -12.25, -math.pi / 2.0
    add_campus_bevel_box(b_base, pd_x, pd_y, pd_yaw, -0.34, 0.34, -0.26,
                         0.26, 0.0, 0.08, bev=0.008)
    add_campus_bevel_box(b_trunk, pd_x, pd_y, pd_yaw, -0.30, 0.30, -0.22,
                         0.22, 0.08, 0.98, bev=0.012)
    add_campus_bevel_box(b_trim, pd_x, pd_y, pd_yaw, -0.34, 0.34, -0.27,
                         0.24, 0.98, 1.05, bev=0.007)
    add_campus_bevel_box(b_accent, pd_x, pd_y, pd_yaw, -0.22, 0.22, -0.232,
                         -0.219, 0.55, 0.78, bev=0.004)
    register_local_collision(pd_x, pd_y, pd_yaw, -0.34, 0.34, -0.27, 0.27,
                             0.0, 1.05, "podium")
    stats["podiums"] += 1

    # A 会议室桌面：笔记本电脑、笔记本/文件与笔
    ax, ay, az = 15.30, 13.35, 0.62
    add_campus_bevel_box(b_base, ax, ay, 0.0, 0.02, 0.36, -0.11, 0.11,
                         az, az + 0.022, bev=0.004)
    add_campus_bevel_box(b_base, ax, ay, 0.0, 0.03, 0.35, 0.085, 0.105,
                         az + 0.022, az + 0.25, bev=0.004)
    add_campus_bevel_box(b_trim, ax, ay, 0.0, 0.05, 0.33, 0.078, 0.088,
                         az + 0.010, az + 0.026, bev=0.002)
    add_campus_quad_plane(b_details, ax, ay, 0.0,
                          ((0.04, 0.083, az + 0.04),
                           (0.34, 0.083, az + 0.04),
                           (0.34, 0.083, az + 0.23),
                           (0.04, 0.083, az + 0.23)),
                          (0.0, -1.0, 0.0), "monitor_ui")
    register_local_collision(ax, ay, 0.0, 0.02, 0.36, -0.12, 0.12,
                             az, az + 0.25, "laptop")
    stats["laptops"] += 1
    add_campus_bevel_box(b_accent, ax, ay, 0.0, -0.46, -0.20, 0.01, 0.19,
                         az, az + 0.012, bev=0.002)
    add_campus_bevel_box(b_trim, ax, ay, 0.0, -0.45, -0.21, 0.02, 0.18,
                         az + 0.012, az + 0.020, bev=0.002)
    add_campus_bevel_box(b_base, ax, ay, 0.0, -0.40, -0.15, 0.06, 0.10,
                         az + 0.020, az + 0.030, bev=0.002)

    def add_desk_monitor(cx, cy, yaw, lx, ly, z, w, h, kind):
        add_campus_bevel_box(b_base, cx, cy, yaw, lx - w * 0.40, lx + w * 0.40,
                             ly - 0.055, ly + 0.055, z, z + 0.02, bev=0.006)
        add_campus_bevel_box(b_base, cx, cy, yaw, lx - 0.035, lx + 0.035,
                             ly - 0.01, ly + 0.035, z + 0.02, z + 0.075,
                             bev=0.004)
        add_campus_bevel_box(b_base, cx, cy, yaw, lx - w * 0.5, lx + w * 0.5,
                             ly - 0.02, ly + 0.03, z + 0.065,
                             z + 0.065 + h, bev=0.006)
        add_campus_bevel_box(b_base, cx, cy, yaw, lx - w * 0.34, lx + w * 0.34,
                             ly + 0.028, ly + 0.042, z + 0.105,
                             z + 0.065 + h - 0.025, bev=0.003)
        add_campus_quad_plane(
            b_details, cx, cy, yaw,
            ((lx - w / 2.0 + 0.02, ly - 0.022, z + 0.078),
             (lx + w / 2.0 - 0.02, ly - 0.022, z + 0.078),
             (lx + w / 2.0 - 0.02, ly - 0.022, z + 0.047 + h),
             (lx - w / 2.0 + 0.02, ly - 0.022, z + 0.047 + h)),
            (0.0, -1.0, 0.0), "monitor_ui")
        register_local_collision(cx, cy, yaw, lx - w * 0.5, lx + w * 0.5,
                                 ly - 0.055, ly + 0.055, z, z + 0.065 + h,
                                 kind)
        stats["monitors"] += 1

    # B 办公室桌面：显示器、键盘、鼠标、文件与主机
    bx, by, bz = 20.90, 9.97, 0.62
    add_desk_monitor(bx, by, 0.0, -0.25, 0.13, bz, 0.36, 0.25,
                     "office_monitor")
    add_campus_bevel_box(b_base, bx, by, 0.0, -0.47, -0.07, -0.075, 0.02,
                         bz, bz + 0.018, bev=0.003)
    for row in range(3):
        yy = -0.068 + row * 0.021
        add_campus_bevel_box(b_trim, bx, by, 0.0, -0.458, -0.082,
                             yy, yy + 0.014, bz + 0.018, bz + 0.023,
                             bev=0.0015)
    for x0, x1 in ((-0.458, -0.285), (-0.265, -0.082)):
        add_campus_bevel_box(b_trim, bx, by, 0.0, x0, x1, -0.005, 0.010,
                             bz + 0.018, bz + 0.023, bev=0.0015)
    register_local_collision(bx, by, 0.0, -0.47, -0.07, -0.075, 0.02,
                             bz, bz + 0.025, "keyboard")
    stats["keyboards"] += 1
    add_campus_bevel_box(b_base, bx, by, 0.0, -0.04, 0.02, -0.06, 0.01,
                         bz, bz + 0.022, bev=0.006)
    add_campus_bevel_box(b_accent, bx, by, 0.0, -0.01, 0.00, -0.032, -0.020,
                         bz + 0.018, bz + 0.024, bev=0.001)
    add_campus_bevel_box(b_accent, bx, by, 0.0, 0.05, 0.23, -0.16, 0.10,
                         bz, bz + 0.012, bev=0.003)
    add_campus_bevel_box(b_trim, bx, by, 0.0, 0.06, 0.22, -0.15, 0.09,
                         bz + 0.012, bz + 0.020, bev=0.002)
    add_campus_bevel_box(b_base, bx, by, 0.0, 0.09, 0.19, -0.12, 0.06,
                         bz + 0.020, bz + 0.028, bev=0.002)
    add_campus_bevel_box(b_base, bx, by, 0.0, 0.30, 0.46, -0.10, 0.20,
                         bz + 0.012, bz + 0.40, bev=0.010)
    add_campus_bevel_box(b_base, bx, by, 0.0, 0.32, 0.44, -0.106, -0.098,
                         bz + 0.34, bz + 0.386, bev=0.003)
    add_campus_bevel_box(b_accent, bx, by, 0.0, 0.33, 0.38, -0.111, -0.10,
                         bz + 0.27, bz + 0.33, bev=0.003)
    add_campus_bevel_box(b_trim, bx, by, 0.0, 0.39, 0.41, -0.112, -0.10,
                         bz + 0.05, bz + 0.08, bev=0.002)
    for px0, px1 in ((0.31, 0.35), (0.41, 0.45)):
        add_campus_bevel_box(b_base, bx, by, 0.0, px0, px1, -0.09, 0.19,
                             0.0, 0.012, bev=0.003)
    register_local_collision(bx, by, 0.0, 0.30, 0.46, -0.10, 0.20,
                             bz, bz + 0.40, "pc_tower")
    stats["pc_towers"] += 1

    # C 实验室操作台：显示器、显微镜、试管架
    lx0, ly0, lz0 = 20.50, 2.95, 0.62
    add_desk_monitor(lx0, ly0, 0.0, -0.38, 0.12, lz0, 0.34, 0.24,
                     "lab_monitor")
    mx, my = 0.29, 0.05
    add_campus_bevel_box(b_base, lx0, ly0, 0.0, mx - 0.13, mx + 0.13,
                         my - 0.11, my + 0.10, lz0, lz0 + 0.03, bev=0.006)
    add_campus_bevel_box(b_base, lx0, ly0, 0.0, mx + 0.07, mx + 0.12,
                         my - 0.02, my + 0.09, lz0 + 0.03, lz0 + 0.26,
                         bev=0.006)
    add_campus_bevel_box(b_base, lx0, ly0, 0.0, mx - 0.09, mx + 0.02,
                         my - 0.03, my + 0.06, lz0 + 0.09, lz0 + 0.12,
                         bev=0.004)
    add_campus_bevel_box(b_trim, lx0, ly0, 0.0, mx - 0.07, mx + 0.01,
                         my - 0.02, my + 0.05, lz0 + 0.12, lz0 + 0.128,
                         bev=0.002)
    add_cyl_smooth(b_base, lx0 + mx - 0.03, ly0 + my + 0.012,
                   lz0 + 0.14, lz0 + 0.30, 0.024, 0.020, sides=14)
    add_cyl_smooth(b_base, lx0 + mx - 0.03, ly0 + my + 0.012,
                   lz0 + 0.085, lz0 + 0.145, 0.018, 0.022, sides=14)
    add_cyl_smooth(b_trim, lx0 + mx - 0.03, ly0 + my + 0.012,
                   lz0 + 0.21, lz0 + 0.235, 0.028, 0.028, sides=14)
    add_cyl_smooth(b_accent, lx0 + mx - 0.03, ly0 + my + 0.012,
                   lz0 + 0.30, lz0 + 0.315, 0.021, 0.021, sides=14)
    for kx in (-0.035, 0.035):
        add_campus_bevel_box(b_base, lx0, ly0, 0.0, mx + 0.015 + kx - 0.018,
                             mx + 0.015 + kx + 0.018, my - 0.032, my - 0.008,
                             lz0 + 0.145, lz0 + 0.195, bev=0.005)
    add_campus_bevel_box(b_accent, lx0, ly0, 0.0, mx - 0.045, mx - 0.015,
                         my - 0.005, my + 0.025, lz0 + 0.135, lz0 + 0.155,
                         bev=0.002)
    register_local_collision(lx0, ly0, 0.0, mx - 0.14, mx + 0.14,
                             my - 0.12, my + 0.11, lz0, lz0 + 0.31,
                             "microscope")
    stats["microscopes"] += 1
    rx, ry = -0.02, -0.08
    add_campus_bevel_box(b_trunk, lx0, ly0, 0.0, rx - 0.15, rx + 0.13,
                         ry - 0.11, ry + 0.03, lz0, lz0 + 0.02, bev=0.004)
    add_campus_bevel_box(b_trim, lx0, ly0, 0.0, rx - 0.15, rx + 0.13,
                         ry - 0.105, ry + 0.025, lz0 + 0.02, lz0 + 0.032,
                         bev=0.002)
    for rail_y in (ry - 0.085, ry + 0.005):
        add_campus_bevel_box(b_trunk, lx0, ly0, 0.0, rx - 0.14, rx + 0.12,
                             rail_y - 0.012, rail_y + 0.012,
                             lz0 + 0.14, lz0 + 0.168, bev=0.003)
    for k, tb in enumerate((b_accent, b_trim, b_accent, b_base)):
        tx = rx - 0.11 + k * 0.07
        add_cyl_smooth(tb, lx0 + tx, ly0 + ry - 0.053,
                       lz0 + 0.032, lz0 + 0.185, 0.012, 0.012, sides=10)
        add_cyl_smooth(b_trim, lx0 + tx, ly0 + ry - 0.053,
                       lz0 + 0.175, lz0 + 0.193, 0.015, 0.015, sides=10,
                       caps=False)
    register_local_collision(lx0, ly0, 0.0, rx - 0.16, rx + 0.14,
                             ry - 0.12, ry + 0.04, lz0, lz0 + 0.19,
                             "lab_rack")
    stats["tube_racks"] += 1

    # C 实验室废液/耗材桶
    cb_x, cb_y = 21.55, 2.90
    add_cyl_smooth(b_base, cb_x, cb_y, 0.0, 0.42, 0.13, 0.158, sides=16)
    add_cyl_smooth(b_accent, cb_x, cb_y, 0.18, 0.30, 0.162, 0.166,
                   sides=16, caps=False)
    add_cyl_smooth(b_accent, cb_x, cb_y, 0.42, 0.48, 0.168, 0.168, sides=16)
    add_cyl_smooth(b_base, cb_x, cb_y, 0.48, 0.50, 0.13, 0.13, sides=16)
    add_campus_bevel_box(b_trim, cb_x, cb_y, 0.0, -0.10, -0.03, -0.168,
                         -0.158, 0.18, 0.34, bev=0.003)
    register_local_collision(cb_x, cb_y, 0.0, -0.18, 0.18, -0.18, 0.18,
                             0.0, 0.50, "lab_waste_bin")
    stats["indoor_bins"] += 1

    # 3) 仓库：打包台纸箱、钢桶、装卸门防撞柱、门内警示门槛
    pk_x, pk_y = -18.50, -0.85

    def add_packing_carton(lx, ly, w, d, h, z):
        add_campus_bevel_box(b_trunk, pk_x, pk_y, 0.0,
                             lx - w / 2.0, lx + w / 2.0,
                             ly - d / 2.0, ly + d / 2.0, z, z + h,
                             bev=0.008)
        add_campus_bevel_box(b_trim, pk_x, pk_y, 0.0,
                             lx - w / 2.0, lx + w / 2.0,
                             ly - 0.016, ly + 0.016, z + h, z + h + 0.007,
                             bev=0.002)
        add_campus_bevel_box(b_trim, pk_x, pk_y, 0.0,
                             lx - 0.016, lx + 0.016,
                             ly - d / 2.0, ly + d / 2.0, z + h, z + h + 0.008,
                             bev=0.002)
        add_campus_bevel_box(b_trim, pk_x, pk_y, 0.0,
                             lx - 0.10, lx - 0.04,
                             ly - d / 2.0 - 0.004, ly - d / 2.0 + 0.002,
                             z + h * 0.42, z + h * 0.72, bev=0.001)
        register_local_collision(pk_x, pk_y, 0.0, lx - w / 2.0,
                                 lx + w / 2.0, ly - d / 2.0, ly + d / 2.0,
                                 z, z + h, "packing_carton")
        stats["packing_cartons"] += 1

    add_packing_carton(-0.18, 0.02, 0.34, 0.30, 0.24, 0.44)
    add_packing_carton(0.20, -0.03, 0.28, 0.30, 0.20, 0.44)

    for dx, dy, body in ((-23.00, -14.45, b_accent),
                         (-22.35, -14.55, b_base)):
        add_cyl_smooth(body, dx, dy, 0.0, 0.68, 0.22, 0.22, sides=16)
        for hz0, hz1 in ((0.04, 0.085), (0.26, 0.31), (0.50, 0.55)):
            add_cyl_smooth(b_trim, dx, dy, hz0, hz1, 0.23, 0.23,
                           sides=16, caps=False)
        add_cyl_smooth(b_trim, dx, dy, 0.68, 0.72, 0.225, 0.225, sides=16)
        add_cyl_smooth(b_base if body is not b_base else b_trim, dx, dy,
                       0.72, 0.74, 0.18, 0.18, sides=16)
        register_local_collision(dx, dy, 0.0, -0.24, 0.24, -0.24, 0.24,
                                 0.0, 0.74, "warehouse_drum")
        stats["warehouse_drums"] += 1

    def add_safety_bollard(cx, cy):
        add_cyl_smooth(b_base, cx, cy, 0.0, 0.035, 0.115, 0.105, sides=16)
        add_cyl_smooth(b_base, cx, cy, 0.035, 0.065, 0.065, 0.065, sides=16)
        add_cyl_smooth_uv(b_details, cx, cy, 0.065, 0.68, 0.065, 16,
                          "hazard_post")
        add_cyl_smooth(b_trim, cx, cy, 0.68, 0.72, 0.075, 0.075, sides=16)
        register_local_collision(cx, cy, 0.0, -0.13, 0.13, -0.13, 0.13,
                                 0.0, 0.035, "safety_bollard_base")
        register_local_collision(cx, cy, 0.0, -0.062, 0.062, -0.062, 0.062,
                                 0.035, 0.72, "safety_bollard")
        stats["safety_bollards"] += 1

    add_safety_bollard(-18.00, -14.25)
    add_safety_bollard(-15.15, -14.25)
    add_campus_quad_h(b_details, -16.59, -14.55, 0.0, -0.90, 0.90,
                      -0.15, 0.15, 0.005, "hazard")
    stats["dock_stripes"] += 1

    # 4) 室外：C 楼西侧草坪三根旗杆与旗帜、东岸栈桥旁小木船
    for i, (fx, fy, tile) in enumerate((
            (10.35, 1.55, "flag_a"), (10.35, 2.60, "flag_b"),
            (10.35, 3.65, "flag_c"))):
        add_cyl_smooth(b_base, fx, fy, 0.0, 0.045, 0.175, 0.175, sides=12)
        add_cyl_smooth(b_trim, fx, fy, 0.045, 0.12, 0.125, 0.085, sides=12)
        add_cyl_smooth(b_base, fx, fy, 0.12, 0.18, 0.065, 0.065, sides=12)
        add_cyl_smooth(b_trim, fx, fy, 0.18, 2.42, 0.035, 0.026,
                       sides=12, caps=False)
        add_ico(b_trim, fx, fy, 2.44, 0.045, 0.045, 0.045, 9200 + i,
                jitter=0.05, smooth=True)
        register_local_collision(fx, fy, 0.0, -0.18, 0.18, -0.18, 0.18,
                                 0.0, 0.12, "flagpole_base")
        register_local_collision(fx, fy, 0.0, -0.05, 0.05, -0.05, 0.05,
                                 0.12, 2.47, "flagpole")
        rect = TILE_RECTS[tile]
        nseg = 6
        sw = rect[2] / nseg
        xs = tuple(0.04 + 0.57 * j / nseg for j in range(nseg + 1))
        top_pts, bot_pts = [], []
        for j in range(nseg + 1):
            t = j / nseg
            wy = (0.012 + 0.038 * t) * math.sin(t * 2.4 * math.pi)
            zt = 2.33 + 0.010 * t * math.sin(t * 2.4 * math.pi + 0.6)
            zb = 1.99 + 0.008 * t * math.sin(t * 2.4 * math.pi + 0.6)
            top_pts.append((fx + xs[j], fy + wy, zt))
            bot_pts.append((fx + xs[j], fy + wy, zb))
        for j in range(nseg):
            pts = (top_pts[j], top_pts[j + 1],
                   bot_pts[j + 1], bot_pts[j])
            sub = (rect[0] + j * sw, rect[1], sw, rect[3])
            add_uv_quad_rect(b_details, pts, (0.0, -1.0, 0.0), sub)
            add_uv_quad_rect(b_details, pts, (0.0, 1.0, 0.0), sub)
        stats["flagpoles"] += 1

    boat_x, boat_y = 5.85, 3.15
    stations = [
        (-0.76, 0.06, 0.195), (-0.70, 0.16, 0.225),
        (-0.45, 0.255, 0.242), (-0.15, 0.27, 0.248),
        (0.15, 0.27, 0.248), (0.45, 0.255, 0.242),
        (0.68, 0.16, 0.225), (0.78, 0.03, 0.200),
    ]
    tvals = (-1.0, -0.62, 0.0, 0.62, 1.0)

    def hull_pt(st, t, inner=False):
        lx, hw, zg = st
        zk = 0.035 if inner else 0.025
        z = zg - (zg - zk) * (abs(t) ** 1.7)
        y = hw * t
        if inner:
            y *= 0.86
            z = max(zk, z - 0.012)
        return (boat_x + lx, boat_y + y, z)

    for si in range(len(stations) - 1):
        s0, s1 = stations[si], stations[si + 1]
        for k in range(len(tvals) - 1):
            t0, t1 = tvals[k], tvals[k + 1]
            tm = (t0 + t1) / 2.0
            want = (0.0, tm, -(1.0 - abs(tm)))
            pts = (hull_pt(s0, t0), hull_pt(s0, t1),
                   hull_pt(s1, t1), hull_pt(s1, t0))
            add_quad_oriented(b_trunk, pts, want)
            ipts = (hull_pt(s0, t0, True), hull_pt(s0, t1, True),
                    hull_pt(s1, t1, True), hull_pt(s1, t0, True))
            add_quad_oriented(b_trunk, ipts, (-want[0], -want[1], -want[2]))
        for sign in (-1.0, 1.0):
            o0, o1 = hull_pt(s0, sign), hull_pt(s1, sign)
            i0, i1 = hull_pt(s0, sign, True), hull_pt(s1, sign, True)
            add_quad_oriented(b_trim, (o0, o1, i1, i0), (0.0, 0.0, 1.0))
    add_campus_bevel_box(b_trunk, boat_x, boat_y, 0.0, -0.55, 0.52,
                         -0.075, 0.075, 0.038, 0.055, bev=0.004)
    for tx, hw in ((-0.42, 0.235), (-0.05, 0.258), (0.32, 0.245)):
        add_campus_bevel_box(b_trunk, boat_x, boat_y, 0.0, tx - 0.055,
                             tx + 0.055, -hw, hw, 0.155, 0.185,
                             bev=0.010)
    for oy in (-0.17, 0.17):
        add_cyl_smooth_x(b_trunk, boat_x, boat_y, 0.0, -0.38, 0.44,
                         oy, 0.235, 0.012, sides=8)
        add_campus_bevel_box(b_trim, boat_x, boat_y, 0.0, 0.44, 0.62,
                             oy - 0.065, oy + 0.065, 0.222, 0.238,
                             bev=0.006)
    for oy in (-0.265, 0.265):
        add_campus_bevel_box(b_trim, boat_x, boat_y, 0.0, -0.03, 0.03,
                             oy - 0.016, oy + 0.016, 0.242, 0.268,
                             bev=0.004)
    register_local_collision(boat_x, boat_y, 0.0, -0.78, 0.78, -0.29, 0.29,
                             0.0, 0.27, "rowboat")
    stats["rowboats"] += 1
    return stats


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


def validate_collision_door_clearance(doors):
    for col in SCENE_COLLISIONS:
        z0 = col["z"] - col["sz"] / 2.0
        z1 = col["z"] + col["sz"] / 2.0
        ca, sa = math.cos(col["yaw"]), math.sin(col["yaw"])
        hx, hy = col["sx"] / 2.0, col["sy"] / 2.0
        for d in doors:
            if z1 <= 0.025 or z0 >= d["door_h"] - 0.02:
                continue
            ts, ns = [], []
            for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                px = col["x"] + sx * hx * ca - sy * hy * sa
                py = col["y"] + sx * hx * sa + sy * hy * ca
                dx, dy = px - d["x"], py - d["y"]
                ts.append(dx * d["u"][0] + dy * d["u"][1])
                ns.append(dx * d["nl"][0] + dy * d["nl"][1])
            if (max(ts) > -d["door_w"] / 2.0 + 0.02
                    and min(ts) < d["door_w"] / 2.0 - 0.02
                    and max(ns) > -0.20 and min(ns) < 0.20):
                raise RuntimeError(
                    f"collision blocks door {d['name']}: "
                    f"{col['kind']} ({col['x']:.3f},{col['y']:.3f},"
                    f"{col['z']:.3f})")
    return len(SCENE_COLLISIONS)


def validate_roof_hidden(builders):
    max_z = -1e9
    high_h_area = 0.0
    for b in builders:
        for base, count in b.f:
            idx = [base - 1 + k for k in range(count)]
            for k in range(1, count - 1):
                p0 = b.v[idx[0]]
                p1 = b.v[idx[k]]
                p2 = b.v[idx[k + 1]]
                max_z = max(max_z, p0[2], p1[2], p2[2])
                e1 = (p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2])
                e2 = (p2[0] - p0[0], p2[1] - p0[1], p2[2] - p0[2])
                nx = e1[1] * e2[2] - e1[2] * e2[1]
                ny = e1[2] * e2[0] - e1[0] * e2[2]
                nz = e1[0] * e2[1] - e1[1] * e2[0]
                ln = math.sqrt(nx * nx + ny * ny + nz * nz)
                if ln < 1e-8:
                    continue
                if (abs(nz) / ln > 0.92
                        and min(p0[2], p1[2], p2[2]) > 2.2):
                    high_h_area += 0.5 * ln
    if max_z > 2.60:
        raise RuntimeError(f"roof geometry still present: max_z={max_z:.3f}")
    if high_h_area > 380.0:
        raise RuntimeError(
            f"large high horizontal surface remains: {high_h_area:.1f} m2")
    return max_z, high_h_area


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


def add_ico(b, cx, cy, cz, rx, ry, rz, seed, jitter=0.12, smooth=False):
    rng = random.Random(seed)
    a = rng.uniform(0, math.pi * 2)
    ca, sa = math.cos(a), math.sin(a)
    vs = []
    ns = []
    for x, y, z in ICO_VERTS:
        f = 1.0 + rng.uniform(-jitter, jitter)
        x, y, z = x * rx * f, y * ry * f, z * rz * f
        vs.append((cx + x * ca - y * sa, cy + x * sa + y * ca, cz + z))
        if smooth:
            nx, ny, nz = x / (rx * rx), y / (ry * ry), z / (rz * rz)
            ns.append((nx * ca - ny * sa, nx * sa + ny * ca, nz))
    for i0, i1, i2 in ICO_FACES:
        pts = (vs[i0], vs[i1], vs[i2])
        if smooth:
            want = tuple(ns[i0][k] + ns[i1][k] + ns[i2][k] for k in range(3))
            add_tri_oriented(b, pts, want,
                             smooth_normals=(ns[i0], ns[i1], ns[i2]))
        else:
            b.add(pts)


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
    SCENE_COLLISIONS.clear()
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
    windows = []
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
            add_windows(w, s, style, b_details, b_trim, windows=windows)
            if style in ("exterior", "warehouse_ext"):
                # 开放屋顶：仅保留外挑檐口/排水沟环
                add_wall_box(b_base, w, s, -w["L"] / 2.0 - 0.01,
                             w["L"] / 2.0 + 0.01, 0.075, 0.275,
                             2.42, 2.50, collide=True, col_kind="eave")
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
            if style in ("exterior", "warehouse_ext"):
                add_wall_box(b_base, w, s, -w["L"] / 2.0 - 0.01,
                             w["L"] / 2.0 + 0.01, 0.075, 0.275,
                             2.42, 2.50, collide=True, col_kind="eave")
        paint = b_concrete if styles[1].startswith("warehouse") else b_plaster
        for end in (-1, 1):
            add_end_cap(paint, w, end, w["z0"], w["z1"], 0.0005)
        add_wall_box(b_trim, w, 1, -w["L"] / 2.0 - 0.025,
                     w["L"] / 2.0 + 0.025, -w["W"] / 2.0 - 0.03,
                     w["W"] / 2.0 + 0.03, 2.50, 2.57)
    for d in doors:
        add_door_portal(d, b_details, b_trim, b_accent, b_base,
                        base_np, W, H)
    wall_signs = add_signs(segments, b_details, base_np, W, H)
    if BUILD_ROOFS:
        n_roof_rects, n_roof_units = add_roofs_and_units(
            walls, base_img, b_base, b_trim)
    else:
        n_roof_rects, n_roof_units = 0, 0
    n_pipes, n_ac, pipe_entries, ac_entries = add_downspouts_and_units(
        segments, doors, base_np, W, H, b_base, b_trim)
    existing = list(pipe_entries) + list(ac_entries)
    add_door_batch_details(doors, b_details, b_trim, b_accent, b_base)
    win_stats = add_window_batch_details(
        windows, wall_signs, segments, existing, base_np, W, H,
        b_details, b_trim, b_accent, b_base)
    wh_stats = add_warehouse_batch_details(
        segments, windows, existing, base_np, W, H,
        b_details, b_trim, b_base)
    batch2_stats = add_batch2_details(
        b_details, b_trim, b_base, b_accent, b_trunk)
    batch3_stats = add_batch3_details(
        segments, base_np, W, H, b_details, b_trim, b_base, b_accent, b_trunk)
    batch4_stats = add_batch4_details(
        segments, b_details, b_trim, b_base, b_accent, b_trunk, b_dark, b_mid)
    n_doors = validate_door_clearance(
        doors, [b_plaster, b_concrete, b_trim, b_base, b_accent, b_details])
    n_cols = validate_collision_door_clearance(doors)
    max_z, high_h_area = validate_roof_hidden(
        [b_plaster, b_concrete, b_trim, b_base, b_accent, b_details])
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
    collisions = []
    for i, c in enumerate(SCENE_COLLISIONS):
        collisions.append(f"""        <collision name="solid_{i:03d}">
          <pose>{c['x']:.4f} {c['y']:.4f} {c['z']:.4f} 0 0 {c['yaw']:.4f}</pose>
          <geometry><box><size>{c['sx']:.4f} {c['sy']:.4f} {c['sz']:.4f}</size></box></geometry>
        </collision>""")
    coll_xml = ("\n" + "\n".join(collisions)) if collisions else ""
    sdf = f"""<?xml version="1.0"?>
<sdf version="{SDF_VERSION}">
  <!-- 校园视觉增强：开放屋顶（仅女儿墙/檐口排水沟）、建筑立面与三批建筑/室内家具/
       仓储陈设/停车/运动场/湖岸/指路/地面标识细节、地面贴图、远景树线。新增立体实体带简化碰撞、全静态、关闭投影。 -->
  <model name="campus_scene">
    <static>true</static>
    <link name="link">
{chr(10).join(visuals)}
{coll_xml}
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
  <description>校园视觉增强：开放屋顶/建筑立面/三批建筑、室内家具、仓储陈设、停车、运动场、湖岸、指路与地面标识细节（含简化碰撞）/地面细节/远景树线</description>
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
          f"max_z={max_z:.2f} high_h_area={high_h_area:.1f} "
          f"pipes={n_pipes} ac={n_ac} collisions={n_cols} "
          f"win_details={win_stats} wh_details={wh_stats} "
          f"batch2={batch2_stats} "
          f"batch3={batch3_stats} "
          f"batch4={batch4_stats} "
          f"far_trees={n_far} windows/signs={len(b_details.f)}")


def main():
    walls = load_walls()
    base_path = os.path.join(GROUND_TEX, "campus_map_v2.png")
    if not os.path.exists(base_path):
        base_path = os.path.join(GROUND_TEX, "campus_map.png")
    base_img = Image.open(base_path).convert("RGB")
    ground_scale = float(os.environ.get("CAMPUS_GROUND_SCALE", "1.5"))
    gw = int(round(2560 * ground_scale))
    gh = int(round(gw * 40.0 / 60.0))
    if base_img.size != (gw, gh):
        base_img = base_img.resize((gw, gh), Image.LANCZOS)
    out_path = os.path.join(GROUND_TEX, "campus_map_v3.png")
    enhanced = enhance_ground(base_img, walls)
    enhanced.save(out_path, optimize=True)
    atlas = build_atlas()
    write_scene(walls, base_img, atlas)
    print(f"[build_campus_scene] ground={out_path} {enhanced.size} wall_boxes={len(walls)}")


if __name__ == "__main__":
    main()
