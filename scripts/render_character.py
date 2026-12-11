"""Headless Blender: render an Animated Characters Bundle character to pixel-art frames.

Loads an animation .blend (contains "Root" armature + character mesh + actions),
injects a skin texture into the "skin" material, and renders 8 directions x N frames
with an orthographic camera, transparent background, screen-fixed NW key light.

Usage:
  blender -b -P scripts/render_character.py -- \
      --blend "imports/.../Animations/Source/idle.blend" \
      --skin  "imports/.../Skins/fantasyMaleA.png" \
      --out renders --size 48 --actions idle --frames 4 --dirs 8

Output: <out>/<action>_d<dir>_f<frame>.png   (dir 0 = facing camera/south, clockwise)
"""
import argparse, math, os, re, sys

# job action name -> actual action name when they differ beyond case/separators
ALIASES = {"racingleft": "steerleft", "racingright": "steerright"}

def _norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())
import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--blend", required=True)
ap.add_argument("--skin", required=True, help="skin texture png (1024x1024 atlas)")
ap.add_argument("--out", default="renders")
ap.add_argument("--size", type=int, default=64)
ap.add_argument("--actions", default="idle")
ap.add_argument("--frames", type=int, default=4)
ap.add_argument("--dirs", type=int, default=8)
ap.add_argument("--elev", type=float, default=30.0, help="camera pitch down, degrees")
ap.add_argument("--ortho", type=float, default=4.0, help="ortho_scale (world units across)")
a = ap.parse_args(argv)
# bpy.data.images.load resolves relative paths against the .blend's dir, not CWD
a.skin = os.path.abspath(a.skin)
a.out = os.path.abspath(a.out)
os.makedirs(a.out, exist_ok=True)

bpy.ops.wm.open_mainfile(filepath=a.blend)

# hide control shapes / helpers from render
for o in bpy.data.objects:
    if o.type == "MESH" and o.name.endswith("CtrlShape"):
        o.hide_render = True

# inject skin: the bundle's materials ship untextured, so wire a TEX_IMAGE
# node into the Principled BSDF base color ourselves
skin_img = bpy.data.images.load(a.skin)
for mat in bpy.data.materials:
    nt = getattr(mat, "node_tree", None)
    if not nt:
        continue
    tex = next((n for n in nt.nodes if n.type == "TEX_IMAGE"), None)
    if tex is None:
        tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = skin_img
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf is None:
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    # ensure the active output shades through the BSDF, not the raw image
    for out in nt.nodes:
        if out.type == "OUTPUT_MATERIAL" and out.is_active_output:
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

sc = bpy.context.scene
for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE", "BLENDER_WORKBENCH"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        pass
sc.render.resolution_x = sc.render.resolution_y = a.size
sc.render.resolution_percentage = 100
sc.render.film_transparent = True
sc.render.filter_size = 0.01            # ~no AA; quantise step hardens alpha anyway
sc.render.image_settings.color_mode = "RGBA"
sc.view_settings.view_transform = "Standard"

# single key light from upper-left (NW), screen-fixed
sun = bpy.data.objects.new("Key", bpy.data.lights.new("Key", "SUN"))
sun.data.energy = 3.0
sc.collection.objects.link(sun)
if sc.world is None:
    sc.world = bpy.data.worlds.new("W")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.6
cam = bpy.data.objects.new("Cam", bpy.data.cameras.new("Cam"))
cam.data.type = "ORTHO"
cam.data.ortho_scale = a.ortho
sc.collection.objects.link(cam)
sc.camera = cam
el = math.radians(a.elev)
d = 12
cam.location = (0, -d * math.cos(el), 1.45 + d * math.sin(el))
cam.rotation_euler = (math.pi / 2 - el, 0, 0)
sun.rotation_euler = (math.radians(50), math.radians(-35), math.radians(-30))

root = bpy.data.objects["Root"]
norm_index = {_norm(act.name): act for act in bpy.data.actions}
for act_name in a.actions.split(","):
    act = norm_index.get(_norm(act_name))
    if act is None and _norm(act_name) in ALIASES:
        act = norm_index.get(ALIASES[_norm(act_name)])
    if act is None:
        print("SKIP missing action", act_name)
        continue
    if root.animation_data is None:
        root.animation_data_create()
    root.animation_data.action = act
    # Mute NLA tracks so the base action drives the pose (some blends ship a
    # "T Pose" strip that otherwise overrides the animation).
    for tr in root.animation_data.nla_tracks:
        tr.mute = True
    f0, f1 = act.frame_range
    for di in range(a.dirs):
        for fi in range(a.frames):
            f = f0 + (f1 - f0) * fi / a.frames
            sc.frame_set(int(round(f)))
            # rotate model, not camera, so lighting stays screen-fixed (NW)
            root.rotation_euler = (0, 0, -2 * math.pi * di / a.dirs)
            sc.render.filepath = os.path.join(a.out, f"{act_name}_d{di}_f{fi}.png")
            bpy.ops.render.render(write_still=True)
print("RENDER_DONE", a.out)