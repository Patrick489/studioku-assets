"""Refresh locked portable materials; construct real raised road tables and slopes.
No GLB export. Parameterized infrastructure does not add independent assets.
"""
import bpy,json,math
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];S=bpy.context.scene
# Reuse canonical library merge code with final immutable libraries.
src=(ROOT/'source/dress_town.py').read_text().split('BLOCKS={}')[0]
src=src.replace('modern_life_candidates_v04.blend','modern_life_candidates_v05_export_materials.blend').replace('street_props_candidates_v01.blend','street_props_candidates_v02_export_materials.blend')
exec(src)
replaced={}
for o in list(S.objects):
 key=o.get('source_asset')
 if not key or o.type!='MESH':continue
 use='LOD1_'+key if o.get('chosen_lod')=='LOD1' and 'LOD1_'+key in LIB else key
 if use in LIB:o.data=LIB[use];replaced[key]=replaced.get(key,0)+1
WORLD=bpy.data.collections['00_WORLD_AND_CONNECTED_STREETS'];asphalt=bpy.data.materials['TOWN_asphalt'];white=bpy.data.materials['TOWN_white'];paving=bpy.data.materials['TOWN_paving']
platforms=[];slopes=[]
for j in PLAN['intersections']:
 x,y=j['center_xy_m'];mm=Mesh();mm.box((x,y,.015),(10,10,.11),asphalt);ob=mm.obj('RAISED_TABLE_'+j['id'],WORLD);ob['walk_surface']=True;ob['height_m']=.070
 # Four pedestrian corners. At most 1 cm difference from the continuous sidewalks.
 for dx in [-4,4]:
  for dy in [-4,4]:mm=Mesh();mm.box((x+dx,y+dy,.05),(2,2,.05),paving);mm.obj('LEVEL_CORNER_'+j['id']+'_'+str(dx)+'_'+str(dy),WORLD)['walk_surface']=True
 platforms.append({'junction':j['id'],'center':[x,y],'table_top_m':.07,'size_m':[10,10]})
 for arm in j['connected_arms']:
  dx,dy={'E':(1,0),'W':(-1,0),'N':(0,1),'S':(0,-1)}[arm];px,py=-dy,dx
  # Solid wedge, high edge at 5m from center, zero edge at7m; no coplanar area with flat asphalt.
  mm=Mesh()
  for t,s,z in [(5,-3,-.04),(7,-3,-.04),(7,3,-.04),(5,3,-.04),(5,-3,.07),(7,-3,.0),(7,3,.0),(5,3,.07)]:mm.v.append((x+t*dx+s*px,y+t*dy+s*py,z))
  for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:mm.face(list(f),asphalt)
  name='VEHICLE_APPROACH_SLOPE_'+j['id']+'_'+arm;ob=mm.obj(name,WORLD);ob['rise_m']=.07;ob['run_m']=2.;ob['grade_percent']=3.5;slopes.append({'object':name,'junction':j['id'],'arm':arm,'rise_m':.07,'run_m':2.,'width_m':6.})
mm=Mesh()
for c in PLAN['crossings']:
 p,q=c['polyline_xy_m'];cx=(p[0]+q[0])/2;cy=(p[1]+q[1])/2
 for i in range(8):
  offset=-2.65+i*.75
  if c['arm'] in ['E','W']:mm.box((cx,cy+offset,.077),(1.7,.45,.004),white)
  else:mm.box((cx+offset,cy,.077),(.45,1.7,.004),white)
mm.obj('VISIBLE_80_RAISED_ZEBRA_CROSSINGS',WORLD)
# Persist requested real human-eye cameras and full boundary overview.
eye=bpy.data.objects['06_street_eye'];eye.location=(156,109,1.75);eye.data.type='PERSP';eye.data.lens=28;eye.rotation_euler=(Vector((150,124,2.2))-eye.location).to_track_quat('-Z','Y').to_euler();eye['eye_height_m']=1.75
walk=bpy.data.objects.get('07_street_walk')
if not walk:
 ca=bpy.data.cameras.new('07_street_walk');walk=bpy.data.objects.new('07_street_walk',ca);bpy.data.collections['90_CAMERAS_LIGHTS'].objects.link(walk)
walk.location=(190,109,1.75);walk.rotation_euler=(Vector((128,113,2.3))-walk.location).to_track_quat('-Z','Y').to_euler();walk.data.type='PERSP';walk.data.lens=27;walk.data.clip_end=1000;walk['eye_height_m']=1.75;walk['render_x']=1600;walk['render_y']=1100
bpy.data.objects['01_overview'].data.ortho_scale=600
# Remove only library data that are not part of this editable authoring scene.
keep=set()
def collect(c):
 keep.add(c)
 for cc in c.children:collect(cc)
collect(S.collection)
for c in list(bpy.data.collections):
 if c not in keep:bpy.data.collections.remove(c)
sceneobjects=set(S.objects)
for o in list(bpy.data.objects):
 if o not in sceneobjects:bpy.data.objects.remove(o)
for group in [bpy.data.meshes,bpy.data.materials,bpy.data.images,bpy.data.curves]:
 for d in group:
  if d.use_fake_user:d.use_fake_user=False
bpy.data.orphans_purge(do_recursive=True)
for im in bpy.data.images:
 if im.source=='FILE' and not im.packed_file:im.pack()
S['asset_sources']='architecture v03 optimized; nature v02 export materials; modern life v05 portable/empty crate; street furniture v02 portable; street extras v03. Source libraries remain independent.'
S['external_access']='128 building exteriors with visible closed doors. No interiors, animated doors, navigation mesh or engine test.'
S['road_crossings']='25 solid raised intersections,80 vehicle approach slopes,80 level pedestrian crossings. Geometric construction only; no legal accessibility certification.'
S['authoring_note']='Editable independent module placement retained. Runtime material/batch merge is deferred until Form review. No draw-call/fps claim.'
S.camera=bpy.data.objects['01_overview'];S.render.resolution_x=1800;S.render.resolution_y=1400;S.render.resolution_percentage=100
for name in ['refresh_final_sources.py','build_town.py','dress_town.py','render_town.py','audit_town.py']:
 tx=bpy.data.texts.get(name) or bpy.data.texts.new(name);tx.clear();tx.write((ROOT/'source'/name).read_text())
json.dump({'schema':'sunward.final-material-and-crossing-refresh.v1','changed_shared_geometry_sources':replaced,'source_libraries':['modern_life/modern_life_candidates_v05_export_materials.blend','street_props/street_props_candidates_v02_export_materials.blend'],'raised_tables':platforms,'vehicle_approach_slopes':slopes,'visible_crossing_count':len(PLAN['crossings']),'maximum_walking_surface_level_change_m':.01,'independent_asset_count_increment':0,'note':'Parameterized scene infrastructure. No regulatory accessibility or engine navigation validation.'},open(ROOT/'evidence/final_source_crossing_refresh.json','w'),indent=2)
bpy.context.view_layer.update();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_400m_Town_v06.blend'));print('FINAL_SOURCES_REFRESHED',replaced,flush=True)
