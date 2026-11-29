"""生成信息牌（OCR 目标）的牌面贴图。

牌面文字来自 props/spec.py 的 BOARD_TEXT —— 换题只需改那里再重跑本脚本，
不需要动 model.sdf。

用法：
    python3 props/make_board_texture.py
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spec as S  # noqa: E402

PKG = os.path.dirname(HERE)
OUT = os.path.join(
    PKG, "worlds", "info_board", "materials", "textures", "board_face.png"
)

FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_SIZE_TITLE = 62
FONT_SIZE_LINE = 62
MARGIN_LEFT = 95
LINE_START_Y = 200
LINE_STEP = 122


def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)

    W, H = S.BOARD_TEX_W, S.BOARD_TEX_H
    im = Image.new("RGB", (W, H), (248, 248, 245))
    d = ImageDraw.Draw(im)

    # 外框（让 OCR 有明确的版面边界，也方便人工目视定位）
    d.rectangle([0, 0, W - 1, H - 1], outline=(30, 30, 30), width=10)
    d.rectangle([16, 16, W - 17, H - 17], outline=(90, 90, 90), width=3)

    f_title = ImageFont.truetype(FONT_BOLD, FONT_SIZE_TITLE)
    f_line = ImageFont.truetype(FONT_BOLD, FONT_SIZE_LINE)

    title = "DELIVERY"
    tw = d.textbbox((0, 0), title, font=f_title)[2]
    d.text(((W - tw) // 2, 46), title, font=f_title, fill=(20, 20, 20))
    d.line([(90, 150), (W - 90, 150)], fill=(60, 60, 60), width=4)

    y = LINE_START_Y
    for line in S.BOARD_TEXT:
        d.text((MARGIN_LEFT, y), line, font=f_line, fill=(15, 15, 15))
        y += LINE_STEP

    im.save(OUT)
    print(f"[make_board_texture] {OUT}  {im.size}")
    for line in S.BOARD_TEXT:
        print(f"    {line}")


if __name__ == "__main__":
    main()
