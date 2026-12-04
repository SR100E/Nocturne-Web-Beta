import bpy, os, sys
from pathlib import Path
from collections import defaultdict

argv = sys.argv
args = argv[argv.index('--')+1:] if '--' in argv else []
out = args[args.index('--out')+1] if '--out' in args else '/tmp/export.glb'
max_texture = int(args[args.index('--max-texture')+1]) if '--max-texture' in args else 0
root = Path(os.environ.get('GITHUB_WORKSPACE', Path(bpy.data.filepath).resolve().parents[3])).resolve()
blend_path = Path(bpy.data.filepath).resolve()

IMG_EXTS = {'.png','.jpg','.jpeg','.tga','.tif','.tiff','.bmp','.exr','.hdr','.webp','.dds'}
by_name = defaultdict(list)
for p in root.rglob('*'):
    if p.is_file() and p.suffix.lower() in IMG_EXTS:
        by_name[p.name.lower()].append(p)

def score_candidate(p: Path):
    s = 0
    bp = str(blend_path).lower()
    pp = str(p).lower()
    if 'characters/female' in bp and 'characters/female' in pp: s += 100
    if '/scenes/' in bp and '/scenes/' in pp: s += 100
    try:
        common = os.path.commonpath([str(blend_path.parent), str(p.parent)])
        s += len(Path(common).parts)
    except Exception:
        pass
    if 'copia' in p.name.lower() or p.name.endswith('~'): s -= 10
    return s

relinked=[]; packed=[]; missing=[]
for img in list(bpy.data.images):
    if img.name in {'Render Result','Viewer Node'}:
        continue
    if getattr(img, 'packed_file', None):
        packed.append(img.name)
        continue
    if img.source != 'FILE':
        continue
    raw = bpy.path.abspath(img.filepath) if img.filepath else ''
    p = Path(raw) if raw else None
    if p and p.exists():
        try:
            img.pack(); packed.append(img.name)
        except Exception as e:
            print('PACK_FAIL existing', img.name, e)
        continue
    basename = Path(img.filepath).name.lower() if img.filepath else img.name.lower()
    candidates = by_name.get(basename, [])
    if not candidates:
        candidates = by_name.get(Path(img.name).name.lower(), [])
    if candidates:
        chosen = sorted(candidates, key=score_candidate, reverse=True)[0]
        try:
            img.filepath = str(chosen)
            img.reload()
            img.pack()
            relinked.append((img.name, str(chosen.relative_to(root))))
        except Exception as e:
            print('RELINK_FAIL', img.name, chosen, e)
            missing.append((img.name, img.filepath))
    else:
        missing.append((img.name, img.filepath))

resized=[]
if max_texture > 0:
    for img in list(bpy.data.images):
        if img.name in {'Render Result','Viewer Node'} or img.source != 'FILE':
            continue
        try:
            w,h = int(img.size[0]), int(img.size[1])
            if w <= 0 or h <= 0 or max(w,h) <= max_texture:
                continue
            scale = max_texture / max(w,h)
            nw, nh = max(1, int(round(w*scale))), max(1, int(round(h*scale)))
            img.scale(nw, nh)
            img.pack()
            resized.append((img.name, (w,h), (nw,nh)))
        except Exception as e:
            print('RESIZE_FAIL', img.name, e)

for obj in list(bpy.data.objects):
    if obj.type == 'CAMERA':
        bpy.data.objects.remove(obj, do_unlink=True)

for obj in bpy.context.scene.objects:
    try: obj.hide_set(False)
    except Exception: pass

Path(out).parent.mkdir(parents=True, exist_ok=True)
print('BLEND:', blend_path)
print('OBJECTS:', len(bpy.data.objects), 'MESHES:', len(bpy.data.meshes), 'MATERIALS:', len(bpy.data.materials), 'IMAGES:', len(bpy.data.images))
print('RELINKED_COUNT:', len(relinked))
for x in relinked[:100]: print('RELINKED', x)
print('PACKED_COUNT:', len(packed))
print('MISSING_COUNT:', len(missing))
for x in missing[:100]: print('MISSING', x)
print('RESIZED_COUNT:', len(resized))
for x in resized[:100]: print('RESIZED', x)

bpy.ops.export_scene.gltf(
    filepath=out,
    export_format='GLB',
    export_cameras=False,
    export_lights=True,
    export_materials='EXPORT',
    export_texcoords=True,
    export_normals=True,
    export_tangents=False,
    export_colors=True,
    export_animations=True,
    export_skins=True,
    export_morph=True,
    export_yup=True,
    export_apply=False,
)
print('EXPORTED', out, Path(out).stat().st_size)
