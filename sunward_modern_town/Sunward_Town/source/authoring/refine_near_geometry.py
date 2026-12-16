"""Scene-level near inspection fixes: grounded plinths, planted soil, legible signs,
matched balcony decks/guardrails and visible closed balcony doors. Source assets untouched.
"""
import bpy,math,json
from pathlib import Path
from mathutils import Vector,Matrix
ROOT=Path(__file__).resolve().parents[1];S=bpy.context.scene;PLAN=json.load(open(ROOT.parent.parent/'evidence/large_town_plan_v1.json'))
src=(ROOT/'source/build_town.py').read_text();M={n:bpy.data.materials['TOWN_'+n] for n in ['stone','soil','teal','metal','glass','linen']};PALETTE={'warm_cream':bpy.data.materials['TOWN_warm_cream']};LIB={}
exec(src[src.index('class Mesh:'):src.index('\ndef mat(')])
exec(src[src.index('def low_bay('):src.index('\ndef perimeter(')])
changes={'plinths':[],'soil_wells':[],'shop_signs':[],'balcony_pairs':[]}
# The old plinth ended 5cm below the wall base. Close this actual gap with the same solid base.
for o in S.objects:
 if o.name.endswith('_continuous_roofs_and_plinth'):
  vs=[v for v in o.data.vertices if abs(v.co.z-.11)<1e-5]
  for v in vs:v.co.z=.16
  if vs:o.data.update();changes['plinths'].append({'object':o.name,'old_top':.11,'new_top':.16,'wall_base':.16})
# Identify hardscape at each plant, then give it real contained soil above that paving.
def zone_at(x,y):
 for p in PLAN['parcels']:
  xx,yy,w,d=p['rectangle_xywh_m']
  if xx<x<xx+w and yy<y<yy+d:return p
 return None
def needs_soil(o,p):
 if '_bed_' in o.name:return False
 x,y=o.location[:2]
 for f in PLAN['public_features_and_reservations']:
  if 'rectangle_xywh_m' not in f:continue
  xx,yy,w,d=f['rectangle_xywh_m']
  if xx<=x<=xx+w and yy<=y<=yy+d:return f.get('surface') not in ['garden','rain_garden','lawn']
 return p['zone'] in ['commercial','mixed','workshop','civic','plaza']
wellcache={}
for o in list(S.objects):
 aid=o.get('source_asset','')
 if not aid.startswith(('tree_','shrub_','grass_','flowers_','fern_')):continue
 p=zone_at(o.location.x,o.location.y)
 if not p or not needs_soil(o,p):continue
 tree=aid.startswith('tree_');size=2.0 if tree else 1.15;key='tree' if tree else 'small'
 if key not in wellcache:
  mm=Mesh();mm.box((0,0,.10),(size-.12,size-.12,.12),M['soil'])
  for x,y,w,d in [(-size/2,0,.12,size+.12),(size/2,0,.12,size+.12),(0,-size/2,size-.12,.12),(0,size/2,size-.12,.12)]:mm.box((x,y,.13),(w,d,.22),M['stone'])
  wellcache[key]=mm.data('SHARED_REAL_SOIL_WELL_'+key)
 col=bpy.data.collections[p['id']+'_SURFACES_AND_LANDSCAPE'];well=obj(p['id']+'_planted_soil_well',wellcache[key],col,(o.location.x,o.location.y,0));well['assembly_structure']=True;well['plant_object']=o.name;o.location.z=.16
 changes['soil_wells'].append({'plant':o.name,'well':well.name,'size_m':size,'soil_top_m':.16,'rim_top_m':.24})
# Hang retail name fascia clear of the brace plane at the front canopy edge (2.53m underside).
for b in PLAN['buildings']:
 band=bpy.data.objects.get(b['id']+'_sign_band');letters=bpy.data.objects.get(b['id']+'_legible_shop_name')
 if not band or not letters or b['recipe_id'] not in ['shop_awning','shop_corner','live_work','market_hall','arcade_shop']:continue
 a=band.rotation_euler.z;normal=Vector((math.sin(a),-math.cos(a),0));pt=Vector((*b['entrance']['facade_point_xy_m'],2.70));loc=pt+normal*1.40
 band.location=loc;band.scale.z=.5;letters.location=loc+normal*.073;letters.data.size=.27
 mm=Mesh();width=max(3.6,len(letters.data.body)*.26)
 for x in [-width*.33,width*.33]:mm.box((x,0,2.96),(.035,.035,.20),M['metal'])
 ob=mm.obj(b['id']+'_sign_hangers',bpy.data.collections[b['block_id']+'_BUILDING_STRUCTURE']);ob.location=(*loc[:2],0);ob.rotation_euler.z=a
 changes['shop_signs'].append({'building':b['id'],'face_clear_of_wall_m':1.4,'center_z_m':2.7,'bottom_z_m':2.53})
# Balcony sources already pair at a 1.1m projection. Add missing side returns and closed balcony doors.
mm=Mesh()
for x in [-.95,.95]:
 for y in [-.05,-1.05]:mm.box((x,y,.52),(.045,.045,1.04),M['teal'])
 mm.box((x,-.55,1.02),(.045,1.05,.045),M['teal']);mm.box((x,-.55,.13),(.035,1.05,.035),M['teal'])
 for j in range(1,6):mm.box((x,-.05-j/6,.55),(.025,.025,.88),M['teal'])
side=mm.data('SHARED_BALCONY_SIDE_RETURNS');walls=[o for o in S.objects if o.get('building_id') and '_F' in o.name and o.type=='MESH']
rails=[o for o in S.objects if o.get('source_asset')=='balcony_railing']
for platform in [o for o in S.objects if o.get('source_asset')=='balcony_platform']:
 deckz=platform.location.z+.7125;rail=min(rails,key=lambda r:(r.location-platform.location).length)
 ob=obj('balcony_side_returns',side,platform.users_collection[0],(platform.location.x,platform.location.y,deckz),platform.rotation_euler.z)
 # Closest actual facade bay at this storey, replacing the window with a real framed closed door.
 candidates=[o for o in walls if abs(o.location.z-(deckz-.0125))<.03 and (Vector(o.location[:2])-Vector(platform.location[:2])).length<1.05]
 for wall in candidates:
  if 'window' not in wall.name:continue
  width=max(v.co.x for v in wall.data.vertices)-min(v.co.x for v in wall.data.vertices);width=2. if abs(width-2)<.25 else round(width,3)
  wall.data=low_bay('entry',width,1.2);wall['balcony_access']='visible closed exterior door, interior omitted'
 changes['balcony_pairs'].append({'deck':platform.name,'front_guard':rail.name,'deck_top_z_m':round(deckz,5),'guard_bottom_z_m':round(rail.location.z,5),'vertical_gap_m':round(rail.location.z-deckz,5),'projection_m':1.1,'closed_door_bays':len(candidates),'side_guards':ob.name})
S['near_geometry_review']='Grounded wall bases; contained soil in hardscape; projecting legible shop fascias; balcony side returns and visible closed access doors.'
for name in ['refine_near_geometry.py','audit_town.py']:
 tx=bpy.data.texts.get(name) or bpy.data.texts.new(name);tx.clear();tx.write((ROOT/'source'/name).read_text())
json.dump(changes,open(ROOT/'evidence/near_geometry_refinements.json','w'),indent=2)
bpy.context.view_layer.update();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_400m_Town_v07.blend'));print('NEAR_REFINED',{k:len(v) for k,v in changes.items()},flush=True)
