"""Headless inspection: dump objects, armature bones, actions, materials, images."""
import sys
import bpy

path = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.open_mainfile(filepath=path)

print("== OBJECTS ==")
for o in bpy.data.objects:
    print(f"{o.type:10} {o.name:30} parent={o.parent.name if o.parent else '-'}")

print("== MESHES ==")
for m in bpy.data.meshes:
    print(m.name, "verts:", len(m.vertices), "mats:", [ms.name if ms else None for ms in m.materials])

print("== ARMATURES ==")
for ob in bpy.data.objects:
    if ob.type == "ARMATURE":
        print(ob.name, "bones:", len(ob.data.bones))
        for b in ob.data.bones:
            print("   ", b.name, "head", tuple(round(v,3) for v in b.head_local))

print("== ACTIONS ==")
for act in bpy.data.actions:
    fr = act.frame_range
    try:
        nf = len(act.fcurves)
    except AttributeError:
        nf = 0
        for l in act.layers:
            for s in l.strips:
                for cb in s.channelbags:
                    nf += len(cb.fcurves)
    print(f"{act.name:30} frames {fr[0]:.0f}-{fr[1]:.0f} fcurves={nf}")

print("== MATERIALS ==")
for mat in bpy.data.materials:
    imgs = []
    if mat.use_nodes:
        for n in mat.node_tree.nodes:
            if n.type == "TEX_IMAGE" and n.image:
                imgs.append((n.image.name, n.image.filepath, tuple(n.image.size)))
    print(mat.name, imgs)

print("== IMAGES ==")
for im in bpy.data.images:
    print(im.name, im.filepath, tuple(im.size))

print("== SCENE ==")
sc = bpy.context.scene
print("frame_range", sc.frame_start, sc.frame_end, "engine", sc.render.engine)