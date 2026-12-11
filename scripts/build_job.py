#!/usr/bin/env python3
"""Build sprite sheets from job definitions.

Usage:
    python scripts/build_job.py jobs/sheets.jsonl          # build all entries
    python scripts/build_job.py jobs/sheets.jsonl idle_alienA   # build one by id

Each job entry: { id, action, skin, label? }
  action -> imports/.../Animations/Source/<action>.blend
  skin   -> imports/.../Skins/<skin>.png

Pipeline per entry: render (8 dirs x N frames) -> quantize to skin palette
-> pack sheet -> register in out/sheets.json manifest.
"""
import argparse, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE = os.path.join(ROOT, "imports", "Animated Characters Bundle")
ANIM_DIR = os.path.join(BUNDLE, "Animations", "Source")
SKIN_DIR = os.path.join(BUNDLE, "Skins")
RENDERS = os.path.join(ROOT, "renders")
QUANT = os.path.join(ROOT, "quantized")
OUT = os.path.join(ROOT, "out")
MANIFEST = os.path.join(OUT, "sheets.json")

SIZE = 64
FRAMES = 4
DIRS = 8
ORTHO = 4.0
SCALE = 4


def run(cmd):
    print("+", " ".join(str(c) for c in cmd))
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        sys.exit(f"command failed ({r.returncode}): {' '.join(map(str, cmd))}")


def build(entry):
    jid = entry["id"]
    action = entry["action"]
    skin = entry["skin"]
    label = entry.get("label", f"{action} / {skin}")

    blend = os.path.join(ANIM_DIR, f"{action}.blend")
    skin_png = os.path.join(SKIN_DIR, f"{skin}.png")
    for p, what in ((blend, "animation blend"), (skin_png, "skin")):
        if not os.path.exists(p):
            sys.exit(f"missing {what}: {p}")

    rdir = os.path.join(RENDERS, jid)
    qdir = os.path.join(QUANT, jid)
    os.makedirs(rdir, exist_ok=True)
    os.makedirs(qdir, exist_ok=True)

    # 1. render (needs blender.exe, which provides the bpy module)
    run(["blender", "-b", "-noaudio", "--python", os.path.join(ROOT, "scripts", "render_character.py"), "--",
         "--blend", blend, "--skin", skin_png, "--out", rdir,
         "--size", str(SIZE), "--actions", action,
         "--frames", str(FRAMES), "--dirs", str(DIRS), "--ortho", str(ORTHO)])

    # 2. quantize to the skin's palette
    frames = [os.path.join(rdir, f) for f in sorted(os.listdir(rdir)) if f.endswith(".png")]
    run([sys.executable, os.path.join(ROOT, "scripts", "quantize.py"),
         *frames, "--palette-from", skin_png, "--out-dir", qdir])

    # 3. pack sheet
    run([sys.executable, os.path.join(ROOT, "scripts", "make_sheet.py"),
         qdir, "--out", os.path.join(OUT, jid), "--scale", str(SCALE)])

    # 4. register in manifest (preserves {"sheets": [...]} shape)
    manifest = []
    if os.path.exists(MANIFEST):
        with open(MANIFEST) as f:
            data = json.load(f)
        manifest = data["sheets"] if isinstance(data, dict) else data
    manifest = [m for m in manifest if m.get("id") != jid]
    manifest.append({"id": jid, "label": label})
    os.makedirs(OUT, exist_ok=True)
    with open(MANIFEST, "w") as f:
        json.dump({"sheets": manifest}, f, indent=2)
    print(f"== built {jid} -> out/{jid}.png")
    return {"id": jid, "label": label}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jobs", help="job JSONL: one JSON entry per line")
    ap.add_argument("ids", nargs="*", help="optional: only build these ids")
    a = ap.parse_args()

    entries = []
    with open(a.jobs) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            entries.append(json.loads(line))
    if a.ids:
        entries = [e for e in entries if e["id"] in a.ids]
    if not entries:
        sys.exit("no matching job entries")

    built = [build(e) for e in entries]

    # per-build manifest so the viewer can review just what was built this run
    build_path = os.path.join(OUT, "last_build.json")
    with open(build_path, "w") as f:
        json.dump({"sheets": built}, f, indent=2)
    print(f"[manifest] wrote {build_path} ({len(built)} sheet(s))")


if __name__ == "__main__":
    main()