"""重绘 campus_map.png —— 简洁版地图贴图（线性流程，无兜底补丁）。

设计原则
========
1. **只保留三样复杂几何**：道路、建筑、水域，全部从原图按颜色提取掩膜；
   其余一切（草地 / 仓储地坪 / 足球场 / 圆形广场 / 施工区）都用**世界坐标
   纯色区域**重画。这样原图里的文字、箭头、沙发状货架、机械臂、树丛、
   分道线、桥、停车位斜线、锥桶图标会自动消失 —— 它们不属于任何掩膜。
2. **几何严格对齐**：世界 x∈[-30,30]、y∈[-20,20] 线性映射到贴图，
   已用墙体叠加图验证过；仓储中心轮廓直接取墙体 AABB。
3. **保留语义要素**：中央湖 / 足球场 / 施工区是 ideas-v3.md §2.3 依赖的
   "语义禁行区"，只简化不删除。

关键教训（前几版踩过的坑）
==========================
- 不要在原图上"打补丁"式地反复 paste/wipe：多个兜底会互相覆盖，
  旧跑道的深色像素会被误当沥青贴回来，形成黑弧。
- 正确做法：**掩膜先按区域净化**，再一次性重绘，顺序线性、每步只写一次。

用法：
    python3 tools/clean_map.py [--out PATH] [--scale 3072]
"""
import argparse
import json
import math
import os

import numpy as np
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------- 调色板
PAL = {
    'grass':      (150, 196, 92),
    'asphalt':    (72, 76, 80),
    'lane':       (236, 236, 230),
    'building':   (240, 240, 236),
    'edge':       (128, 132, 136),
    'water':      (148, 212, 234),
    'indoor':     (208, 202, 218),
    'sand':       (222, 202, 160),
    'plaza':      (230, 220, 176),
    'plaza_in':   (242, 238, 208),
    'football':   (110, 162, 76),
    'running':    (178, 188, 198),
    'board':      (206, 206, 202),
}


def world_to_px(x, y, w, h):
    return ((x + 30.0) / 60.0 * w, (20.0 - y) / 40.0 * h)


def load_walls():
    here = os.path.dirname(os.path.abspath(__file__))
    path = os.path.join(here, 'wall_geometry.json')
    if not os.path.exists(path):
        return []
    g = json.load(open(path, encoding='utf-8'))
    return g.get('segments') or next(v for v in g.values() if isinstance(v, list))


def color_masks(a):
    """从原图 RGB 提取道路/建筑/水掩膜。"""
    r, g, b = a[:, :, 0], a[:, :, 1], a[:, :, 2]
    mx = a.max(axis=2)
    sat = mx - a.min(axis=2)
    return {
        # 沥青：暗且低饱和
        'road': (mx < 95) & (sat < 45),
        # 建筑：白 + 浅灰
        'building': ((r > 225) & (g > 225) & (b > 218)) |
                    ((r > 195) & (r < 238) & (g > 195) & (g < 238)
                     & (b > 190) & (b < 238) & (sat < 22)),
        # 水：亮蓝
        'water': (b > 200) & (g > 190) & (r < 190),
    }


def paste_mask(base, mask, color, w, h):
    rgb = Image.new('RGB', (w, h), color)
    alpha = Image.fromarray((mask * 255).astype(np.uint8))
    base.paste(rgb, (0, 0), alpha)


def world_poly(d, pts, w, h, **kw):
    d.polygon([world_to_px(x, y, w, h) for x, y in pts], **kw)


def world_ellipse(d, cx, cy, rx, ry, w, h, steps=160, **kw):
    pts = [(cx + rx * math.cos(2 * math.pi * i / steps),
            cy + ry * math.sin(2 * math.pi * i / steps)) for i in range(steps)]
    d.polygon([world_to_px(x, y, w, h) for x, y in pts], **kw)


def ellipse_mask(cx, cy, rx, ry, w, h, steps=160):
    m = Image.new('L', (w, h), 0)
    d = ImageDraw.Draw(m)
    pts = [(cx + rx * math.cos(2 * math.pi * i / steps),
            cy + ry * math.sin(2 * math.pi * i / steps)) for i in range(steps)]
    d.polygon([world_to_px(x, y, w, h) for x, y in pts], fill=255)
    return np.array(m) > 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=None)
    ap.add_argument('--scale', type=int, default=3072)
    args = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    tex_dir = os.path.join(os.path.dirname(here), 'worlds',
                           'my_ground_plane', 'materials', 'textures')
    src = os.path.join(tex_dir, 'campus_map_original.png')
    out = args.out or os.path.join(tex_dir, 'campus_map.png')
    if not os.path.exists(src):
        raise SystemExit(f'找不到原图备份：{src}')

    W = args.scale
    H = int(round(W * 40.0 / 60.0))
    PPM = W / 60.0                       # 每米像素数

    a = np.array(Image.open(src).convert('RGB').resize((W, H), Image.LANCZOS)).astype(np.int16)
    masks = color_masks(a)
    walls = load_walls()

    # ================================================================
    # 1. 掩膜净化
    # ================================================================
    # 道路：闭运算连通，再剔除足球场椭圆（那里的深色像素是旧跑道，不是路）
    road = ndimage.binary_closing(masks['road'], np.ones((9, 9)))
    # 排除足球场与仓储中心：那两处的深色像素是旧装饰线条，不是道路
    stadium_zone = ellipse_mask(-15.0, 10.0, 10.0, 6.4, W, H)
    wh_zone0 = np.zeros((H, W), bool)
    wh_zone0[int((20 - (-1.0)) / 40 * H):int((20 - (-15.5)) / 40 * H),
             int((-26.2 + 30) / 60 * W):int((-8.0 + 30) / 60 * W)] = True
    road = road & ~stadium_zone & ~wh_zone0
    # 只保留大块连通道路
    lab, n = ndimage.label(road)
    if n:
        sizes = ndimage.sum(road, lab, range(1, n + 1))
        road = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s > 0.004 * W * H])

    # 建筑：只保留较大连通块（去掉零散白点）
    # 先腐蚀：细白线（1-3 px）会被抹掉，只留大块实心建筑
    bld = ndimage.binary_erosion(masks['building'], np.ones((5, 5)), iterations=1)
    bld = ndimage.binary_dilation(bld, np.ones((5, 5)), iterations=1)
    bld = ndimage.binary_fill_holes(bld)
    lab, n = ndimage.label(bld)
    if n:
        sizes = ndimage.sum(bld, lab, range(1, n + 1))
        bld = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s > 0.006 * W * H])

    # 水：同理，只保留中央湖大块
    water = ndimage.binary_closing(masks['water'], np.ones((9, 9)))
    water = ndimage.binary_fill_holes(water)
    lab, n = ndimage.label(water)
    if n:
        sizes = ndimage.sum(water, lab, range(1, n + 1))
        water = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s > 0.002 * W * H])

    # ================================================================
    # 2. 底图：全草地（任何不在掩膜/区域里的噪声都在这里被抹掉）
    # ================================================================
    base = Image.new('RGB', (W, H), PAL['grass'])
    d = ImageDraw.Draw(base)

    # ================================================================
    # 3. 按世界坐标重画语义区域（纯色，无噪声）
    # ================================================================
    # 足球场：先把椭圆范围内所有像素统一抹成草地（清掉原图分道线白线/文字）
    paste_mask(base, ellipse_mask(-15.0, 10.0, 10.0, 6.4, W, H),
               PAL['grass'], W, H)
    d = ImageDraw.Draw(base)
    world_ellipse(d, -15.0, 10.0, 9.2, 5.9, W, H, fill=PAL['running'])
    world_ellipse(d, -15.0, 10.0, 6.6, 4.1, W, H, fill=PAL['football'])
    lw = max(2, int(0.10 * PPM))
    d.rectangle([world_to_px(-19.8, 13.0, W, H), world_to_px(-10.2, 7.0, W, H)],
                outline=(240, 240, 234), width=lw)
    d.line([world_to_px(-15.0, 13.0, W, H), world_to_px(-15.0, 7.0, W, H)],
           fill=(240, 240, 234), width=lw)
    d.ellipse([world_to_px(-16.4, 11.4, W, H), world_to_px(-13.6, 8.6, W, H)],
              outline=(240, 240, 234), width=lw)

    # 中央湖：把掩膜填洞（桥、箭头等深色装饰会留洞），得到干净完整的湖形
    water_clean = ndimage.binary_fill_holes(
        ndimage.binary_closing(water, np.ones((41, 41))))
    paste_mask(base, water_clean, PAL['water'], W, H)
    # 湖面上残留的深色装饰（桥、箭头）：在湖形范围内把非水色像素全部抹成水色
    lake_arr = np.array(base).astype(np.int16)
    in_lake = water_clean[..., None]
    is_water = np.all(np.abs(lake_arr - np.array(PAL['water'])) < 12, axis=2)
    junk_in_lake = in_lake[:, :, 0] & ~is_water
    paste_mask(base, junk_in_lake, PAL['water'], W, H)
    d = ImageDraw.Draw(base)

    # 圆形广场：同心圆
    for rr, col in ((4.25, PAL['plaza']), (3.05, PAL['plaza_in']),
                    (1.45, (234, 228, 192))):
        world_ellipse(d, 0.92, -3.68, rr, rr, W, H, fill=col)

    # 施工区：干净色块 + 斜纹
    world_poly(d, [(16.6, -13.4), (23.4, -13.4), (23.4, -8.1), (16.6, -8.1)],
               W, H, fill=PAL['sand'])
    lw2 = max(1, int(0.08 * PPM))
    x = 16.6
    while x < 24.5:
        d.line([world_to_px(x, -13.4, W, H), world_to_px(x + 4.6, -8.1, W, H)],
               fill=(208, 184, 140), width=lw2)
        x += 1.3

    # 仓储中心：取墙体 AABB 画矩形，内部三块干净功能分区
    wh_pts = []
    for sg in walls:
        x1, y1, x2, y2 = sg[:4]
        if -26.5 <= x1 <= -8.0 and -16.0 <= y1 <= -0.5:
            wh_pts += [(x1, y1), (x2, y2)]
    if wh_pts:
        wx0, wx1 = min(p[0] for p in wh_pts), max(p[0] for p in wh_pts)
        wy0, wy1 = min(p[1] for p in wh_pts), max(p[1] for p in wh_pts)
    else:
        wx0, wy0, wx1, wy1 = -25.7, -15.3, -8.4, -0.1
    world_poly(d, [(wx0, wy0), (wx1, wy0), (wx1, wy1), (wx0, wy1)],
               W, H, fill=PAL['indoor'], outline=PAL['edge'],
               width=max(2, int(0.10 * PPM)))
    for (x0, y0), (x1, y1), col in [
        ((-21.4, -3.2), (-14.0, -10.4), (228, 224, 236)),
        ((-13.4, -3.4), (-9.0, -9.6), (234, 231, 238)),
        ((-24.6, -2.0), (-15.4, -7.6), (226, 231, 238)),
    ]:
        world_poly(d, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], W, H, fill=col)

    # ================================================================
    # 4. 建筑（白）+ 道路（沥青 + 路缘白线）
    # ================================================================
    # 建筑层排除仓储中心内部：那里所有白色都是货架/机械臂轮廓，不是建筑
    wh_zone = np.zeros((H, W), bool)
    wh_zone[int((20 - wy1) / 40 * H):int((20 - wy0) / 40 * H),
            int((wx0 + 30) / 60 * W):int((wx1 + 30) / 60 * W)] = True
    # 强制铺白：把建筑块外接矩形内也铺白，避免内部绿斑/文字残留
    bld_show_full = ndimage.binary_fill_holes(
        ndimage.binary_closing(bld, np.ones((21, 21))))
    paste_mask(base, bld_show_full & ~wh_zone & ~stadium_zone,
               PAL['building'], W, H)
    d = ImageDraw.Draw(base)
    # 建筑细描边
    # 不画建筑描边：原图的细白/绿线条会顺着描边残留，纯色块更干净
    bld_show = bld & ~wh_zone & ~stadium_zone

    paste_mask(base, road, PAL['asphalt'], W, H)
    road_edge = ndimage.binary_dilation(road, np.ones((5, 5))) & ~road
    paste_mask(base, road_edge, PAL['lane'], W, H)

    # ================================================================
    # 5. 标注：只留建筑编号（不用原图的乱码文字）
    # ================================================================
    d = ImageDraw.Draw(base)
    try:
        font = ImageFont.truetype(
            '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
            int(0.95 * PPM))
        for text, x, y in [('A', 10.2, 9.2), ('B', 13.6, 4.2),
                           ('C', 14.2, -5.4), ('B', 3.6, -12.0)]:
            px, py = world_to_px(x, y, W, H)
            bb = d.textbbox((0, 0), text, font=font)
            d.text((px - (bb[2] - bb[0]) / 2, py - (bb[3] - bb[1]) / 2),
                   text, font=font, fill=(70, 74, 78))
    except OSError:
        pass

    # ---------- 5b. 东侧楼群/南侧楼周边：整块铺草地，只留建筑白块 ----------
    # 先记录建筑白块，铺草地后再贴回，建筑之间的树木/铺装碎块全部消失
    bld_keep = bld_show_full & ~wh_zone & ~stadium_zone
    # 用掩膜方式：只在"既不是道路、也不是建筑"的空隙里铺草地
    zone = np.zeros((H, W), bool)
    for (x0, y0, x1, y1) in [(8.0, -9.0, 25.5, 14.0),
                              (-1.0, -15.5, 10.5, -9.0)]:
        px0, py0 = world_to_px(x0, y1, W, H)
        px1, py1 = world_to_px(x1, y0, W, H)
        zone[int(py0):int(py1), int(px0):int(px1)] = True
    gap = zone & ~road & ~bld_keep
    paste_mask(base, gap, PAL['grass'], W, H)
    d = ImageDraw.Draw(base)

    # 仓储中心内部最终重铺（避免前面各步骤误伤）
    world_poly(d, [(wx0, wy0), (wx1, wy0), (wx1, wy1), (wx0, wy1)],
               W, H, fill=PAL['indoor'], outline=PAL['edge'],
               width=max(2, int(0.10 * PPM)))
    for (x0, y0), (x1, y1), col in [
        ((-21.4, -3.2), (-14.0, -10.4), (228, 224, 236)),
        ((-13.4, -3.4), (-9.0, -9.6), (234, 231, 238)),
        ((-24.6, -2.0), (-15.4, -7.6), (226, 231, 238)),
    ]:
        world_poly(d, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], W, H, fill=col)

    # ---------- 6. 清除残留的零散杂色小斑块 ----------
    # 设计色只有固定的几种；把画面量化到最近设计色，孤立小斑块自然被吸收
    arr = np.array(base).astype(np.int16)
    design = np.array([PAL['grass'], PAL['asphalt'], PAL['lane'],
                       PAL['building'], PAL['water'], PAL['indoor'],
                       PAL['sand'], PAL['plaza'], PAL['football'],
                       PAL['running'], (240, 240, 234), (70, 74, 78),
                       (208, 184, 140), (226, 231, 238), (234, 231, 238),
                       (228, 224, 236), (234, 228, 192)], dtype=np.int16)
    # 每个像素找最近设计色
    flat = arr.reshape(-1, 1, 3)
    dist = ((flat - design[None, :, :]) ** 2).sum(axis=2)
    idx = dist.argmin(axis=1)
    quant = design[idx].reshape(arr.shape).astype(np.uint8)
    base = Image.fromarray(quant)

    base.save(out)
    print(f'[clean_map] {out}  {base.size}')
    print(f'  road {road.mean()*100:.1f}%  building {bld.mean()*100:.1f}%  '
          f'water {water.mean()*100:.1f}%')


if __name__ == '__main__':
    main()
