"""离线生成 Gazebo Classic 11 道路行进视觉目标的模型文件、OGRE1 .material 与牌面贴图：
  - 4 种路口语义交通标志牌（road_sign_{slow,ped,dock,keep}）：OGRE1 script + PNG
  - 3 种路面低矮目标（road_hazard_{dropped_parcel,warning_triangle,spill_pad}）：
    总高 ≤ 0.075 m（低于小车单线激光雷达扫描高度），专考行驶中相机视觉检测与避让

用法：
    python3 props/make_road_textures.py
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import spec as S  # noqa: E402

PKG = os.path.dirname(HERE)
WORLDS = os.path.join(PKG, "worlds")
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"


def _write_model(model_dir: str, display_name: str, body_xml: str, desc: str):
    d = os.path.join(WORLDS, model_dir)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "model.config"), "w", encoding="utf-8") as f:
        f.write(f"""<?xml version="1.0"?>
<model>
  <name>{display_name}</name>
  <version>1.0</version>
  <sdf version="1.7">model.sdf</sdf>
  <description>{desc}</description>
</model>
""")
    with open(os.path.join(d, "model.sdf"), "w", encoding="utf-8") as f:
        f.write(f"""<?xml version="1.0"?>
<sdf version="1.7">
  <model name="{model_dir}">
    <static>true</static>
    <link name="link">
{body_xml}
    </link>
  </model>
</sdf>
""")


def _draw_sign_texture(model_dir: str, mat_name: str, title: str, sub: str,
                       bg: tuple, fg: tuple, border: tuple, badge: str):
    tex_dir = os.path.join(WORLDS, model_dir, "materials", "textures")
    scr_dir = os.path.join(WORLDS, model_dir, "materials", "scripts")
    os.makedirs(tex_dir, exist_ok=True)
    os.makedirs(scr_dir, exist_ok=True)

    tex_name = f"{model_dir}.png"
    out = os.path.join(tex_dir, tex_name)
    old_face = os.path.join(tex_dir, "sign_face.png")
    if os.path.exists(old_face):
        os.remove(old_face)
    N = S.ROAD_SIGN_TEX_SIZE
    im = Image.new("RGB", (N, N), bg)
    d = ImageDraw.Draw(im)
    d.rectangle([10, 10, N - 11, N - 11], outline=border, width=22)

    f_big = ImageFont.truetype(FONT_BOLD, 88)
    f_sub = ImageFont.truetype(FONT_BOLD, 66)

    if badge == "SLOW":
        d.ellipse([N // 2 - 115, 55, N // 2 + 115, 285],
                  fill=(245, 245, 245), outline=(210, 35, 35), width=20)
        tb = d.textbbox((0, 0), "0.25", font=f_sub)
        d.text(((N - (tb[2] - tb[0])) // 2, 130), "0.25", font=f_sub, fill=(20, 20, 20))
    elif badge == "PED":
        pts = [(N // 2, 55), (N // 2 - 125, 265), (N // 2 + 125, 265)]
        d.polygon(pts, fill=(250, 210, 30), outline=(20, 20, 20), width=14)
        d.ellipse([N // 2 - 22, 120, N // 2 + 22, 164], fill=(20, 20, 20))
        d.rectangle([N // 2 - 14, 168, N // 2 + 14, 238], fill=(20, 20, 20))
    elif badge == "ARROW":
        d.rectangle([95, 135, 315, 195], fill=(255, 255, 255))
        d.polygon([(305, 85), (430, 165), (305, 245)], fill=(255, 255, 255))
    elif badge == "KEEP":
        d.rectangle([85, 95, N - 85, 235], fill=(220, 35, 35),
                    outline=(255, 255, 255), width=8)
        tb = d.textbbox((0, 0), "STAY", font=f_sub)
        d.text(((N - (tb[2] - tb[0])) // 2, 128), "STAY", font=f_sub, fill=(255, 255, 255))

    tb1 = d.textbbox((0, 0), title, font=f_big)
    d.text(((N - (tb1[2] - tb1[0])) // 2, 295), title, font=f_big, fill=fg)
    tb2 = d.textbbox((0, 0), sub, font=f_sub)
    d.text(((N - (tb2[2] - tb2[0])) // 2, 398), sub, font=f_sub, fill=fg)
    im.save(out)

    # Classic 11 / OGRE1 材质脚本（独立脚本名与贴图名，避免共用 General 资源组同名覆盖）
    old_mat = os.path.join(scr_dir, "road_sign.material")
    if os.path.exists(old_mat):
        os.remove(old_mat)
    mat_path = os.path.join(scr_dir, f"{model_dir}.material")
    with open(mat_path, "w", encoding="utf-8") as f:
        f.write(f"""material {mat_name}
{{
  technique
  {{
    pass
    {{
      ambient 1.0 1.0 1.0 1.0
      diffuse 1.0 1.0 1.0 1.0
      specular 0.05 0.05 0.05 1.0 0.5
      texture_unit
      {{
        texture {tex_name}
        filtering trilinear
        scale 1.0 1.0
      }}
    }}
  }}
}}
""")
    print(f"[make_road_textures(Classic)] {out} + {mat_name}")


def build_signs():
    specs = [
        ("road_sign_slow", "RoadSign/Slow", "SLOW", "0.25 m/s",
         (245, 200, 30), (20, 20, 20), (20, 20, 20), "SLOW", "限速慢行标志牌"),
        ("road_sign_ped", "RoadSign/Ped", "YIELD", "PED ZONE",
         (30, 95, 200), (255, 255, 255), (255, 255, 255), "PED", "注意行人让行标志牌"),
        ("road_sign_dock", "RoadSign/Dock", "DOCK ->", "N-EAST",
         (20, 135, 65), (255, 255, 255), (255, 255, 255), "ARROW", "东北码头引导标志牌"),
        ("road_sign_keep", "RoadSign/Keep", "KEEP", "ON ROAD",
         (245, 245, 245), (200, 25, 25), (210, 30, 30), "KEEP", "禁止压草地警示牌"),
    ]
    pw, pt, ph = S.ROAD_SIGN_PANEL_SIZE
    pz = S.ROAD_SIGN_PANEL_Z
    post_h = S.ROAD_SIGN_POST_H

    for mdir, mat_name, t1, t2, bg, fg, border, badge, desc in specs:
        _draw_sign_texture(mdir, mat_name, t1, t2, bg, fg, border, badge)
        body = f"""      <collision name="post_collision">
        <pose>0 0 {post_h / 2:.3f} 0 0 0</pose>
        <geometry><cylinder><radius>0.025</radius><length>{post_h:.3f}</length></cylinder></geometry>
      </collision>
      <visual name="post_visual">
        <pose>0 0 {post_h / 2:.3f} 0 0 0</pose>
        <geometry><cylinder><radius>0.025</radius><length>{post_h:.3f}</length></cylinder></geometry>
        <material><ambient>0.45 0.45 0.48 1</ambient><diffuse>0.45 0.45 0.48 1</diffuse></material>
      </visual>
      <collision name="panel_collision">
        <pose>0 0 {pz:.3f} 0 0 0</pose>
        <geometry><box><size>{pw:.3f} {pt:.3f} {ph:.3f}</size></box></geometry>
      </collision>
      <visual name="panel_visual">
        <pose>0 0 {pz:.3f} 0 0 0</pose>
        <geometry><box><size>{pw:.3f} {pt:.3f} {ph:.3f}</size></box></geometry>
        <material>
          <script>
            <uri>model://{mdir}/materials/scripts</uri>
            <uri>model://{mdir}/materials/textures</uri>
            <name>{mat_name}</name>
          </script>
        </material>
      </visual>"""
        _write_model(mdir, mdir, body, desc)


def build_hazards():
    body_parcel = """      <collision name="collision">
        <pose>0 0 0.035 0 0 0</pose>
        <geometry><box><size>0.34 0.26 0.070</size></box></geometry>
      </collision>
      <visual name="box">
        <pose>0 0 0.035 0 0 0</pose>
        <geometry><box><size>0.34 0.26 0.070</size></box></geometry>
        <material><ambient>0.92 0.46 0.12 1</ambient><diffuse>0.92 0.46 0.12 1</diffuse></material>
      </visual>
      <visual name="tape_x">
        <pose>0 0 0.036 0 0 0</pose>
        <geometry><box><size>0.345 0.045 0.072</size></box></geometry>
        <material><ambient>0.12 0.72 0.85 1</ambient><diffuse>0.12 0.72 0.85 1</diffuse></material>
      </visual>
      <visual name="label">
        <pose>0.08 -0.06 0.071 0 0 0</pose>
        <geometry><box><size>0.10 0.07 0.004</size></box></geometry>
        <material><ambient>0.96 0.96 0.94 1</ambient><diffuse>0.96 0.96 0.94 1</diffuse></material>
      </visual>"""
    _write_model("road_hazard_dropped_parcel", "road_hazard_dropped_parcel",
                 body_parcel, "路面低矮遗落快递盒（高 0.070 m，低于激光扫面）")

    body_tri = """      <collision name="collision">
        <pose>0 0 0.0375 0 0 0</pose>
        <geometry><box><size>0.36 0.26 0.075</size></box></geometry>
      </collision>
      <visual name="base">
        <pose>0 0 0.012 0 0 0</pose>
        <geometry><box><size>0.36 0.26 0.024</size></box></geometry>
        <material><ambient>0.18 0.18 0.20 1</ambient><diffuse>0.18 0.18 0.20 1</diffuse></material>
      </visual>
      <visual name="red_bar_l">
        <pose>-0.06 0 0.048 0 0.35 0</pose>
        <geometry><box><size>0.16 0.22 0.030</size></box></geometry>
        <material><ambient>0.92 0.12 0.12 1</ambient><diffuse>0.92 0.12 0.12 1</diffuse></material>
      </visual>
      <visual name="red_bar_r">
        <pose>0.06 0 0.048 0 -0.35 0</pose>
        <geometry><box><size>0.16 0.22 0.030</size></box></geometry>
        <material><ambient>0.92 0.12 0.12 1</ambient><diffuse>0.92 0.12 0.12 1</diffuse></material>
      </visual>
      <visual name="yellow_core">
        <pose>0 0 0.042 0 0 0</pose>
        <geometry><box><size>0.12 0.16 0.035</size></box></geometry>
        <material><ambient>0.98 0.84 0.10 1</ambient><diffuse>0.98 0.84 0.10 1</diffuse></material>
      </visual>"""
    _write_model("road_hazard_warning_triangle", "road_hazard_warning_triangle",
                 body_tri, "路面低矮三角警示标（高 0.075 m，低于激光扫面）")

    body_pad = """      <collision name="collision">
        <pose>0 0 0.016 0 0 0</pose>
        <geometry><box><size>0.44 0.34 0.032</size></box></geometry>
      </collision>
      <visual name="pad_base">
        <pose>0 0 0.014 0 0 0</pose>
        <geometry><box><size>0.44 0.34 0.028</size></box></geometry>
        <material><ambient>0.96 0.78 0.08 1</ambient><diffuse>0.96 0.78 0.08 1</diffuse></material>
      </visual>
      <visual name="stripe_1">
        <pose>-0.11 0 0.017 0 0 0.55</pose>
        <geometry><box><size>0.06 0.30 0.030</size></box></geometry>
        <material><ambient>0.12 0.12 0.12 1</ambient><diffuse>0.12 0.12 0.12 1</diffuse></material>
      </visual>
      <visual name="stripe_2">
        <pose>0.0 0 0.017 0 0 0.55</pose>
        <geometry><box><size>0.06 0.30 0.030</size></box></geometry>
        <material><ambient>0.12 0.12 0.12 1</ambient><diffuse>0.12 0.12 0.12 1</diffuse></material>
      </visual>
      <visual name="stripe_3">
        <pose>0.11 0 0.017 0 0 0.55</pose>
        <geometry><box><size>0.06 0.30 0.030</size></box></geometry>
        <material><ambient>0.12 0.12 0.12 1</ambient><diffuse>0.12 0.12 0.12 1</diffuse></material>
      </visual>"""
    _write_model("road_hazard_spill_pad", "road_hazard_spill_pad",
                 body_pad, "路面施工警示垫（高 0.032 m，低于激光扫面）")


def main():
    build_signs()
    build_hazards()
    print("[make_road_textures] Humble/Classic 11 道路视觉模型与材质脚本生成完成")


if __name__ == "__main__":
    main()
