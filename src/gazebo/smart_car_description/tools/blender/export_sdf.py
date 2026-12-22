"""从 props/spec.py 生成 Gazebo Classic 11 兼容 SDF 模型（SDF 1.7，货架 + 8 类货物，多色网格视觉）。

设计：SDF 负责静态/碰撞/材质颜色；视觉由 Blender 导出分角色 OBJ 网格：
  body（主色，沿用 CARGO_COLORS）/ secondary（辅色）/ trim（结构五金色）。
货物碰撞/惯性/static/落点/尺寸包络保持不变；仅升级视觉与配色。
输出目录：worlds/shelf_2tier/、worlds/cargo_<type>_<color>/
用法：python3 tools/blender/export_sdf.py
【Humble 版】SDF 版本固定 1.7（Classic 11 / libsdformat9），且不用 <pbr>/<ellipsoid>。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', '..', 'props'))
import spec as S  # noqa: E402

PKG = os.path.dirname(os.path.dirname(HERE))
WORLDS = os.path.join(PKG, 'worlds')
SDF_VERSION = "1.7"


def mat(color, specular=0.12):
    r, g, b = color
    return (f'<ambient>{r} {g} {b} 1</ambient>\n'
            f'          <diffuse>{r} {g} {b} 1</diffuse>\n'
            f'          <specular>{specular} {specular} {specular} 1</specular>')


def mesh_visual(name, uri, color):
    return (f'      <visual name="{name}">\n'
            f'        <pose>0 0 0 0 0 0</pose>\n'
            f'        <geometry><mesh><uri>{uri}</uri></mesh></geometry>\n'
            f'        <material>{mat(color)}</material>\n'
            f'      </visual>')


def box_collision(name, size, at):
    sx, sy, sz = size
    x, y, z = at
    return (f'      <collision name="{name}">\n'
            f'        <pose>{x} {y} {z} 0 0 0</pose>\n'
            f'        <geometry><box><size>{sx} {sy} {sz}</size></box></geometry>\n'
            f'        <max_contacts>10</max_contacts>\n'
            f'      </collision>')


def config(name, desc):
    return (f'<?xml version="1.0"?>\n<model>\n'
            f'  <name>{name}</name>\n  <version>1.0</version>\n'
            f'  <sdf version="{SDF_VERSION}">model.sdf</sdf>\n'
            f'  <description>{desc}</description>\n</model>\n')


def write_model(dirname, name, desc, body):
    d = os.path.join(WORLDS, dirname)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'model.sdf'), 'w', encoding='utf-8') as f:
        f.write(body)
    with open(os.path.join(d, 'model.config'), 'w', encoding='utf-8') as f:
        f.write(config(name, desc))


def build_meshes():
    """调用 Blender 导出分角色 OBJ 到临时目录，返回 (临时目录, 统计)。"""
    out_dir = tempfile.mkdtemp(prefix="cargo_mesh_")
    blender = shutil.which("blender")
    if not blender:
        raise RuntimeError("需要 Blender 生成货物网格：未找到 blender 可执行文件")
    script = os.path.join(HERE, "export_cargo_meshes.py")
    r = subprocess.run(
        [blender, "-b", "-P", script, "--", out_dir],
        capture_output=True, text=True)
    if r.returncode != 0:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise RuntimeError(
            "Blender 导出货物网格失败：\n" + (r.stdout + r.stderr)[-2000:])
    stats_path = os.path.join(out_dir, "stats.json")
    with open(stats_path, encoding="utf-8") as f:
        stats = json.load(f)
    return out_dir, stats


def install_meshes(src_root, dirname, model_key, roles):
    mesh_dir = os.path.join(WORLDS, dirname, "meshes")
    os.makedirs(mesh_dir, exist_ok=True)
    for fn in os.listdir(mesh_dir):
        if fn.endswith((".obj", ".mtl")):
            os.remove(os.path.join(mesh_dir, fn))
    for role in roles:
        shutil.copy2(os.path.join(src_root, model_key, role + ".obj"),
                     os.path.join(mesh_dir, role + ".obj"))


def build_shelf(out_root):
    L = S.SHELF_L
    P, T = S.SHELF_POST, S.SHELF_BOARD_T
    B = S.SHELF_BOARD_SIZE
    z2, zt = S.SHELF_TIER2_Z, S.SHELF_TOP_Z
    post_off = (L - P) / 2
    vs, cs = [], []
    for name, z_face in (('board_tier1', 0.0), ('board_tier2', z2)):
        cs.append(box_collision(name + '_coll', (B, B, T),
                                (0, 0, z_face + T / 2)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            tag = f'{"e" if sx > 0 else "w"}{"n" if sy > 0 else "s"}'
            at = (sx * post_off, sy * post_off, zt / 2)
            cs.append(box_collision(f'post_{tag}_coll', (P, P, zt), at))
    roles = ("board", "frame", "trim")
    install_meshes(out_root, "shelf_2tier", "shelf_2tier", roles)
    for role in roles:
        vs.append(mesh_visual(
            role,
            f"model://shelf_2tier/meshes/{role}.obj",
            S.SHELF_COLORS[role]))
    body = f'''<?xml version="1.0"?>
<sdf version="{SDF_VERSION}">
  <!-- 双层开放式货架（v3）：正方形 {L}×{L}，四面全空。
       仅 2 块搁板（板面 z={S.SHELF_TIER1_Z} / {z2}，厚 {T}）
       + 4 根 {P} 方角柱（0~{zt}），无侧板、无顶板、无挡条。
       视觉升级为 Blender 多色网格（浅灰层板 / 深灰柱与翻沿 / 深色五金），
       碰撞仍按"板 + 4 柱"6 个简化盒，不变。 -->
  <model name="shelf_2tier">
    <static>true</static>
    <link name="link">
{chr(10).join(cs)}
{chr(10).join(vs)}
    </link>
  </model>
</sdf>
'''
    write_model('shelf_2tier', 'shelf_2tier',
                '双层开放式方货架（v3 四面全空，1.80×1.80，多色网格）', body)


def build_cargo(tname, size, default_color, color_name, color, out_root):
    L, W, H = size
    coll = (f'<cylinder><radius>{L / 2}</radius><length>{H}</length></cylinder>'
            if tname == 'oil_drum' else f'<box><size>{L} {W} {H}</size></box>')
    roles = ("body", "secondary", "trim")
    model_name = f'cargo_{tname}_{color_name}'
    install_meshes(out_root, model_name, tname, roles)
    colors = {
        "body": color,
        "secondary": S.CARGO_COLORWAYS[color_name]["secondary"],
        "trim": S.CARGO_COLORWAYS[color_name]["trim"],
    }
    vs = [mesh_visual(role, f"model://{model_name}/meshes/{role}.obj",
                      colors[role]) for role in roles]
    body = f'''<?xml version="1.0"?>
<sdf version="{SDF_VERSION}">
  <!-- 货物 {tname} / {color_name}：Blender 低模网格 + 多色配色
       （主色 / 辅色 / 结构五金色），碰撞用单个简化几何体。
       尺寸与 CARGO_COLORS 来自 props/spec.py；碰撞/static/落点保持不变。
       static={str(S.CARGO_STATIC).lower()}：货物摆在货架上不需要搬运。 -->
  <model name="{model_name}">
    <static>{str(S.CARGO_STATIC).lower()}</static>
    <link name="link">
{'' if S.CARGO_STATIC else f"""      <inertial>
        <mass>0.8</mass>
        <inertia><ixx>0.004</ixx><ixy>0</ixy><ixz>0</ixz>
                 <iyy>0.004</iyy><iyz>0</iyz><izz>0.004</izz></inertia>
      </inertial>
"""}      <collision name="collision">
        <pose>0 0 {H/2} 0 0 0</pose>
        <geometry>{coll}</geometry>
        <max_contacts>10</max_contacts>
      </collision>
{chr(10).join(vs)}
    </link>
  </model>
</sdf>
'''
    write_model(model_name, model_name,
                f'货物 {tname} / {color_name}（多色网格，v3 仓储场景）', body)


def main():
    out_root, stats = build_meshes()
    try:
        print('[export_sdf] 生成 SDF 模型：')
        build_shelf(out_root)
        print('  shelf_2tier')
        for tname, size, color, _ in S.CARGO_TYPES:
            for cname, cval in S.CARGO_COLORS.items():
                build_cargo(tname, size, color, cname, cval, out_root)
        print(f'  共 {1 + len(S.CARGO_TYPES) * len(S.CARGO_COLORS)} 个模型')
        for k in sorted(stats):
            print(f'  mesh {k}: tris={sum(v["tris"] for v in stats[k].values())}')
    finally:
        shutil.rmtree(out_root, ignore_errors=True)


if __name__ == '__main__':
    main()
