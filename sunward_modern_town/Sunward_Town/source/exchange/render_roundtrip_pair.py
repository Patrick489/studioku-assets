"""One matched actual source/runtime-vs-import render pair. No image synthesis."""
import bpy,hashlib,json,sys,time,resource
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];PROJECT=ROOT.parents[1]
AUTHOR=PROJECT/'production/town/Sunward_400m_Town_Form_Candidate_v01.blend'
S=bpy.context.scene; start=time.time()
with bpy.data.libraries.load(str(AUTHOR),link=False) as (a,b):
 b.objects=[x for x in ['Sun','06_street_eye'] if x in a.objects]
helpers=list(b.objects)
for o in helpers:S.collection.objects.link(o)
cam=next(o for o in helpers if o.type=='CAMERA'); sun=next(o for o in helpers if o.type=='LIGHT'); world=S.world.copy()
def setup(s,label):
 s.camera=cam;s.world=world;s.render.engine='CYCLES';s.cycles.samples=32;s.cycles.seed=17;s.cycles.use_denoising=False;s.cycles.max_bounces=6
 s.render.threads_mode='FIXED';s.render.threads=2;s.render.resolution_x=960;s.render.resolution_y=660;s.render.resolution_percentage=100
 s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
 s.render.image_settings.file_format='PNG';s.render.filepath=str(ROOT/'renders'/f'B2_{label}.png')
for c in bpy.data.collections:
 if c.name.startswith('RT_'):c.hide_render=c.name not in ['RT_WORLD_LOD1','RT_B2_LOD1'];c.hide_viewport=c.hide_render
setup(S,'runtime_before');bpy.context.view_layer.update();bpy.ops.render.render(write_still=True)
print('BEFORE_RENDER_COMPLETE',time.time()-start,flush=True)
S2=bpy.data.scenes.new('ACTUAL_GLB_REIMPORT_B2_WORLD');bpy.context.window.scene=S2
for o in helpers:S2.collection.objects.link(o)
for file in ['glb/world/World_LOD1.glb','glb/districts/B2_LOD1.glb']:
 bpy.ops.import_scene.gltf(filepath=str(ROOT/file))
setup(S2,'glb_reimport_after');bpy.context.view_layer.update();bpy.ops.render.render(write_still=True)
meta={'source_authoring_sha256':hashlib.sha256(AUTHOR.read_bytes()).hexdigest(),'runtime_sha256':hashlib.sha256((ROOT/'Sunward_Town_Runtime_v01.blend').read_bytes()).hexdigest(),'imported_files':[{'path':p,'sha256':hashlib.sha256((ROOT/p).read_bytes()).hexdigest()} for p in ['glb/world/World_LOD1.glb','glb/districts/B2_LOD1.glb']],'camera_name':cam.name,'actual_scene':'B2 LOD1 plus continuous world network, same lighting/camera/seed','renderer':'Blender Cycles CPU, 2 threads, 32 samples, no denoiser','resolution':[960,660],'elapsed_seconds':time.time()-start,'process_max_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'scope':'Visual material/geometry roundtrip spot-check only, not engine FPS/performance measurement.'}
(ROOT/'evidence/matched_render_pair.json').write_text(json.dumps(meta,indent=2))
print('MATCHED_GLB_PAIR_COMPLETE',meta,flush=True)
