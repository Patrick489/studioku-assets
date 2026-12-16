import bpy,json,math,random
from pathlib import Path
from mathutils import Vector,Matrix
ROOT=Path(__file__).resolve().parents[1];PROJECT=ROOT.parent.parent;S=bpy.context.scene;P=json.load(open(PROJECT/'evidence/large_town_plan_v1.json'));R=random.Random(281)
src=(ROOT/'source/build_town.py').read_text();M={'stone':bpy.data.materials['TOWN_stone']};exec(src[src.index('class Mesh:'):src.index('\ndef mat(',src.index('class Mesh:'))])
for n in ['B3_market_reserve','B3_seating']:
 if n in bpy.data.objects:bpy.data.objects.remove(bpy.data.objects[n],do_unlink=True)
# These semantic reservations already lie within the single square paving surface.
NATURE={}
for o in S.objects:
 if o.get('source_asset') and o.type=='MESH':NATURE[o['source_asset']]=o.data
soil=bpy.data.materials.get('TOWN_soil')
if not soil:
 soil=bpy.data.materials.new('TOWN_soil');soil.use_nodes=True;soil.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.29,.22,.13,1)
BBOX=[tuple(cp['world_rectangle_xywh_m']) for b in P['buildings'] for cp in b['mass_components'] if cp['base_z_m']==0]
paths=[(a,b,p['clear_width_m']/2) for p in P['pedestrian_paths'] for a,b in zip(p['polyline_xy_m'][:-1],p['polyline_xy_m'][1:])]
def dist(x,y,a,b):
 dx,dy=b[0]-a[0],b[1]-a[1];ll=dx*dx+dy*dy;t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/ll)) if ll else 0;return math.hypot(x-a[0]-t*dx,y-a[1]-t*dy)
def clear(x,y):
 if any(xx-3<x<xx+w+3 and yy-3<y<yy+d+3 for xx,yy,w,d in BBOX):return False
 if any(dist(x,y,a,b)<width+3 for a,b,width in paths):return False
 for f in P['public_features_and_reservations']:
  if 'rectangle_xywh_m' in f:
   xx,yy,w,d=f['rectangle_xywh_m']
   if xx-3<x<xx+w+3 and yy-3<y<yy+d+3:return False
 return True
beds=[]
for p in P['parcels']:
 if p['zone'] not in ['commercial','mixed','civic','campus','workshop','residential']:continue
 bid=p['id'];x,y,w,d=p['rectangle_xywh_m'];col=bpy.data.collections[bid+'_SURFACES_AND_LANDSCAPE'];chosen=[]
 for attempt in range(400):
  xx=x+R.uniform(8,w-8);yy=y+R.uniform(8,d-8)
  if not clear(xx,yy) or any(math.hypot(xx-a,yy-b)<8 for a,b in chosen):continue
  mm=Mesh()
  for cx,cy,ww,dd in [(xx-1.7,yy,.18,4.2),(xx+1.7,yy,.18,4.2),(xx,yy-2.1,3.4,.18),(xx,yy+2.1,3.4,.18)]:mm.box((cx,cy,.22),(ww,dd,.42),M['stone'])
  mm.box((xx,yy,.17),(3.3,4.1,.24),soil);mm.obj(bid+'_community_planting_bed',col)
  for k,(dx,dy) in enumerate([(-.8,-1.1),(.8,-1.1),(-.8,1.1),(.8,1.1),(0,0)]):
   aid='shrub_leafy_LOD1' if k%2==0 else 'flowers_meadow_LOD1'
   if aid in NATURE:
    o=obj(bid+'_bed_'+aid,NATURE[aid],col,(xx+dx,yy+dy,.30),R.random()*math.tau,1.4);o['source_asset']=aid
  chosen.append((xx,yy));beds.append({'district':bid,'center':[xx,yy],'size':[3.6,4.4],'purpose':'community planting, clear of public routes and building footprints'})
  if len(chosen)>=3:break
# Ensure default view uses the documented efficient genuine-opening tier.
for c in bpy.data.collections:
 if '_LOD0_CANONICAL_NEAR' in c.name:c.hide_render=True;c.hide_viewport=True
 if '_LOD1_TRUE_OPENINGS' in c.name:c.hide_render=False;c.hide_viewport=False
 if '_LOD2_FAR_SILHOUETTE' in c.name:c.hide_render=True;c.hide_viewport=True
eye=bpy.data.objects['06_street_eye'];eye.location=(156,109,1.75);eye.rotation_euler=(Vector((150,124,2.2))-eye.location).to_track_quat('-Z','Y').to_euler()
S.camera=bpy.data.objects['01_overview'];S.render.resolution_x=1800;S.render.resolution_y=1400;S.render.resolution_percentage=100
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':area.spaces.active.region_3d.view_perspective='CAMERA'
S['structural_fixes']='Closed thick pitched boards and gables; union-outline parapets; one global watertight paving union; duplicate square reserve surfaces removed.'
S['asset_sources']='architecture v03 optimized; nature v02 export materials; modern life v04 empty crate; street furniture v01 final geometry (material upgrade may follow).'
for name in ['build_town.py','dress_town.py','render_town.py','audit_town.py','fix_global_paving.py','finalize_town.py']:
 txt=bpy.data.texts.get(name) or bpy.data.texts.new(name);txt.clear();txt.write((ROOT/'source'/name).read_text())
json.dump({'additional_community_planting_beds':beds,'count':len(beds),'non_new_asset_assembly':True},open(ROOT/'evidence/landscape_programming.json','w'),indent=2)
bpy.context.view_layer.update();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_400m_Town_v05.blend'));print('FINAL_CANDIDATE_SAVED',len(S.objects),len(beds),flush=True)
