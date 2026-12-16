import bpy,sys,json,os,time
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];S=bpy.context.scene
args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
name=args[0] if args else '01_overview';samples=int(args[1]) if len(args)>1 else 16;res=int(args[2]) if len(args)>2 else 100
if (ROOT/'evidence/STOP_ADDITIONAL_RENDERS').exists() and name in ['02_core_market','03_central_square','04_park','05_neighborhood']:
 print('RENDER_SKIPPED_FORM_HOLD',name,flush=True);raise SystemExit(0)
S.render.engine='CYCLES';S.cycles.use_denoising=False;S.cycles.samples=samples;S.render.threads_mode='FIXED';S.render.threads=2;S.render.resolution_percentage=res
if name=='07_street_walk' and name not in bpy.data.objects:
 ca=bpy.data.cameras.new(name);ob=bpy.data.objects.new(name,ca);bpy.data.collections['90_CAMERAS_LIGHTS'].objects.link(ob);ob.location=(190,109,1.75);ob.rotation_euler=(Vector((128,113,2.3))-ob.location).to_track_quat('-Z','Y').to_euler();ca.type='PERSP';ca.lens=27;ca.clip_end=900;ob['render_x']=1600;ob['render_y']=1100
S.camera=bpy.data.objects[name]
if name=='06_street_eye':
 S.camera.location=(156,109,1.75);S.camera.rotation_euler=(Vector((150,124,2.2))-S.camera.location).to_track_quat('-Z','Y').to_euler()
S.render.resolution_x=S.camera.get('render_x',1600);S.render.resolution_y=S.camera.get('render_y',1100)
# Only real high-detail near blocks, explicitly selected for these inspection views.
detail={'02_core_market':['B2'],'03_central_square':['B3'],'04_park':['C3'],'05_neighborhood':['A3'],'06_street_eye':['B2'],'07_street_walk':['B2']}.get(name,[])
for c in bpy.data.collections:
 if '_LOD0_CANONICAL_NEAR' in c.name:c.hide_render=c.name[:2] not in detail;c.hide_viewport=c.hide_render
 if '_LOD1_TRUE_OPENINGS' in c.name:c.hide_render=c.name[:2] in detail;c.hide_viewport=c.hide_render
 if '_LOD2_FAR_SILHOUETTE' in c.name:c.hide_render=True;c.hide_viewport=True
S.render.filepath=str(ROOT/'renders'/f'{name}.png');bpy.context.view_layer.update()
start=time.time();bpy.ops.render.render(write_still=True)
print('TOWN_RENDER_DONE',name,time.time()-start,flush=True)

import resource
rr=resource.getrusage(resource.RUSAGE_SELF)
print('TOWN_RENDER_RESOURCES',json.dumps({'max_rss_kib':rr.ru_maxrss,'user_cpu_seconds':rr.ru_utime,'system_cpu_seconds':rr.ru_stime,'measurement':'Linux getrusage whole Blender process, no engine runtime inference'}),flush=True)
