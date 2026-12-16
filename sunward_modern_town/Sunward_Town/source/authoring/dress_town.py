"""Native set dressing from locked candidate asset libraries. All placements are
editable shared mesh instances. No independent-asset count inflation, no GLB.
"""
import bpy,json,math,random,os
from mathutils import Vector,Matrix
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];PROD=ROOT.parent;PROJECT=PROD.parent;S=bpy.context.scene
PLAN=json.load(open(PROJECT/'evidence/large_town_plan_v1.json'));LIB={};COUNTS={};PLACEMENTS=[]
for n,c in {'linen':(.84,.78,.60),'wood':(.41,.23,.11),'lawn':(.31,.46,.19)}.items():
 if 'TOWN_'+n not in bpy.data.materials:
  ma=bpy.data.materials.new('TOWN_'+n);ma.use_nodes=True;ma.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(*c,1);ma.diffuse_color=(*c,1)
# Definitions copied verbatim from the town's source builder; avoids reexecuting construction.
src=(ROOT/'source/build_town.py').read_text();start=src.index('class Mesh:');end=src.index('\ndef mat(',start);M={'stone':bpy.data.materials['TOWN_stone']};exec(src[start:end])

def load(path,prefix):
 with bpy.data.libraries.load(str(path),link=False) as (a,b):b.collections=[n for n in a.collections if n.startswith(prefix)]
 for c in b.collections:
  print('COMPILING',c.name,flush=True)
  key=c.name[len(prefix):].split('.')[0]
  if prefix=='MT_':key=c.get('asset_id',key)
  if prefix=='LOD1_':key='LOD1_'+key
  if not c.objects:continue
  S.collection.children.link(c);c.hide_render=False;c.hide_viewport=False;bpy.context.view_layer.update();mm=Mesh()
  for o in c.objects:
   if o.type in ['MESH','CURVE','FONT']:mm.source(o)
  if mm.v:LIB[key]=mm.data('SHARED_DRESSED_'+key)
  S.collection.children.unlink(c)
load(PROD/'modern_life/modern_life_candidates_v04.blend','MT_');load(PROD/'modern_life/modern_life_candidates_v04.blend','LOD1_')
load(PROD/'street_props/street_props_candidates_v01.blend','ASSET_');load(PROD/'street_props/street_props_candidates_v01.blend','LOD1_')
BLOCKS={}
for p in PLAN['parcels']:
 c=bpy.data.collections.new(p['id']+'_LIFE_AND_STREET_FURNITURE');bpy.data.collections[p['id']+'_'+p['zone']].children.link(c);BLOCKS[p['id']]=c

def put(key,bid,x,y,z=.08,rot=0,full=False):
 lod='LOD1_'+key
 use=key if full or lod not in LIB else lod
 if use not in LIB:return None
 o=obj(key+'_'+bid,LIB[use],BLOCKS[bid],(x,y,z),rot);o['source_asset']=key;o['chosen_lod']='LOD0' if use==key else 'LOD1';COUNTS[key]=COUNTS.get(key,0)+1;PLACEMENTS.append({'asset':key,'lod':o['chosen_lod'],'district':bid,'position':[x,y,z],'yaw_z_rad':rot});return o

def slab(name,bid,loc,dim,mat):
 mm=Mesh();mm.box(loc,dim,bpy.data.materials['TOWN_'+mat]);return mm.obj(name,BLOCKS[bid])
# Cars occupy approved parking reservations only. Alternating spaces leave clear short-stay operation.
for f in PLAN['public_features_and_reservations']:
 if 'parkbay_' in f['id']:
  x,y,w,d=f['rectangle_xywh_m'];index=int(f['id'].split('_')[-1])
  if index%2==1:put('car_compact',f['block_id'],x+w/2,y+d/2,.075,0 if index<=4 else math.pi)
for bid,x,y,rot in [('A2',166,57.5,0),('B4',358,152.5,0),('A1',72,57.5,0)]:put('delivery_van',bid,x,y,.07,rot)
for bid,x,y in [('A1',63,68),('A2',158,68),('B4',348,163),('C4',348,258)]:put('ev_charger',bid,x,y)
# Café courts: layouts leave the central circulation strip free; chairs face their table.
def cafe(bid,x,y,umbrella=False,full=False):
 put('cafe_table',bid,x,y,full=full)
 for dx,dy,rot in [(0,-1,math.pi),(0,1,0),(-1,0,-math.pi/2)]:put('cafe_chair',bid,x+dx,y+dy,rot=rot,full=full)
 if umbrella:put('patio_umbrella',bid,x+.65,y+.65,full=full)
for bid,positions in [('B2',[(140,143),(146,143),(159,161),(165,161)]),('C2',[(140,238),(146,238),(159,256),(165,256)]),('B3',[(233,163),(239,163),(265,141),(265,147)]),('C3',[(264,280),(270,280)])]:
 for j,(x,y) in enumerate(positions):cafe(bid,x,y,j%2==0,bid in ['B2','B3'])
# Street-side transit stops are in the setback clearances, separated from the 2 m sidewalk.
for bid,x,y,rot in [('B3',211,139,math.pi/2),('C3',283,225,-math.pi/2),('A1',44,18,0),('D2',140,383,math.pi)]:
 put('bus_shelter',bid,x,y,rot=rot,full=bid=='B3');put('bus_stop_sign',bid,x+2.6*math.cos(rot),y+2.6*math.sin(rot),rot=rot);put('bench',bid,x,y+.2,rot=rot)
# Plaza seating on reserved side band, with bins and hydration separated from the central axis.
for y in [141,147,159,165]:put('bench','B3',268,y,rot=-math.pi/2,full=True)
for x,y in [(227,140),(227,165),(268,169)]:put('trash_bin','B3',x,y)
put('drinking_fountain','B3',269,154,rot=-math.pi/2,full=True)
# Park benches follow loop edge and grove openings. Park furniture is real source geometry.
for x,y,rot in [(224,231,0),(241,263,math.pi),(260,264,math.pi),(272,251,-math.pi/2),(221,263,math.pi/2),(246,282,math.pi)]:put('bench','C3',x,y,rot=rot,full=True)
put('drinking_fountain','C3',223,235,full=True);put('trash_bin','C3',224,234);put('notice_board','C3',207.2,247.5,rot=-math.pi/2)
# Courtyard programs: seating, noticeboards, recycling and bike storage placed beside walk corridors.
for p in PLAN['parcels']:
 bid=p['id'];x,y,w,d=p['rectangle_xywh_m']
 if p['zone']=='residential':
  fs=[f for f in PLAN['public_features_and_reservations'] if f['block_id']==bid and f.get('surface')=='garden']
  for f in fs:
   a,b,ww,dd=f['rectangle_xywh_m'];put('bench',bid,a+ww/2,b+1,rot=0);put('notice_board',bid,a+1,b+dd-1,rot=math.pi)
 # shared pair of bins at corners, not in any doorway
 put('trash_bin',bid,x+2.3,y+3.8);put('recycling_bin',bid,x+3.5,y+3.8)
 # Four streetlamps along clear outer strips. Fixed locations do not cross door approach centerlines.
 for xx,yy,rot in [(x+25,y+1.0,0),(x+64,y+1.0,0),(x+25,y+d-1,math.pi),(x+64,y+d-1,math.pi)]:put('street_lamp',bid,xx,yy,rot=rot)
# Mail services are attached to their actual civic buildings; small residents' parcel group uses courtyard.
for bid,x,y,rot in [('B4',319,113.0,0),('B4',303,157,math.pi/2),('A3',234,44,0),('C4',328,239,math.pi/2)]:
 put('post_box',bid,x,y,rot=rot);put('parcel_locker',bid,x+2,y,rot=rot,full=bid=='B4')
# Bicycle rows are in programmed courts, with each bike a separate atomic reusable model.
for bid,x,y in [('B2',166,164),('C2',166,259),('D2',145,334),('D4',325,341),('C3',221,233),('A3',260,69)]:
 for j in range(2):
  put('bicycle_rack',bid,x+j*1.8,y,rot=math.pi/2);put('bicycle',bid,x+j*1.8+.33,y,rot=0,full=bid=='B2')
# Retail service edge: crates, vending and outdoor displays describe use, not generic decoration.
for bid,x,y,rot in [('B2',121,113,0),('B2',187,144,-math.pi/2),('C2',121,209,0),('A2',130,18,0),('A1',34,18,0)]:
 put('shop_crate',bid,x,y,rot=rot,full=bid=='B2');put('shop_crate',bid,x+1.1,y,rot=rot,full=bid=='B2')
for bid,x,y,rot in [('B3',211,136,math.pi/2),('C3',222,210,0),('D4',319,306,0),('A2',151,41,math.pi)]:put('vending_machine',bid,x,y,rot=rot)
# Individually legible building-name bands: text is native extruded geometry on actual facade.
LABELS={'B2_01':'BAKERY','B2_02':'SUNWARD CAFE','B2_03':'BOOKS','B2_04':'MARKET','B2_05':'KITCHEN','B2_06':'FLOWERS','B2_07':'STUDIO','B2_08':'CORNER SHOP','B2_09':'GROCERY','B2_10':'DAILY GOODS','B3_01':'SQUARE CAFE','B3_02':'SUNWARD GALLERY','B3_03':'NEWS & BOOKS','B3_04':'LITTLE DELI','B4_01':'POST','B4_02':'CLINIC','B4_03':'CIVIC HALL','B4_05':'COMMUNITY','D2_01':'SUNWARD LIBRARY','D2_02':'COMMUNITY HALL','C3_01':'PARK SERVICES','C3_02':'GARDEN CAFE'}
for b in PLAN['buildings']:
 if b['id'] not in LABELS:continue
 x,y=b['entrance']['facade_point_xy_m'];a=math.pi-math.radians(b['yaw_degrees_clockwise_from_north']);normal=Vector((math.sin(a),-math.cos(a),0));loc=Vector((x,y,2.83))+normal*.16
 mm=Mesh();mm.box((0,0,0),(max(3.6,len(LABELS[b['id']])*.26),.12,.68),bpy.data.materials['TOWN_teal']);o=mm.obj(b['id']+'_sign_band',BLOCKS[b['block_id']]);o.location=loc;o.rotation_euler[2]=a
 cu=bpy.data.curves.new(b['id']+'_sign_letters','FONT');cu.body=LABELS[b['id']];cu.align_x='CENTER';cu.align_y='CENTER';cu.size=.30;cu.extrude=.008;cu.resolution_u=4
 o=bpy.data.objects.new(b['id']+'_legible_shop_name',cu);BLOCKS[b['block_id']].objects.link(o);o.location=loc+normal*.073;o.rotation_euler=(math.pi/2,0,a);cu.materials.append(bpy.data.materials['TOWN_linen'])
# Roof garden/pergola additions use parameterized structural elements, not new independent asset claims.
for b in PLAN['buildings']:
 if b['recipe_id'] not in ['terrace_flat','civic_hall','live_work']:continue
 cp=b['mass_components'][0];x,y,w,d=cp['local_rectangle_xywh_m'];z=cp['top_z_m']+.35
 if len(b['mass_components'])<2:continue
 mm=Mesh();cx=x+w*.5;yy=y+d-2.2
 for xx in [cx-3,cx+3]:mm.box((xx,yy,z+1.15),(.14,.14,2.3),bpy.data.materials['TOWN_teal'])
 for xx in [cx-3+i*.6 for i in range(11)]:mm.box((xx,yy-.7,z+2.3),(.10,2.2,.15),bpy.data.materials['TOWN_wood'])
 mm.box((cx,yy,z+2.25),(6.2,.17,.2),bpy.data.materials['TOWN_teal']);o=mm.obj(b['id']+'_terrace_shading_structure',BLOCKS[b['block_id']]);o.location=(*b['position_xy_m'],.16);o.rotation_euler[2]=-math.radians(b['yaw_degrees_clockwise_from_north'])
# Real low hedges subdivide domestic gardens without crossing public paths.
for bid,x,y,w in [('A3',234,52,8),('A3',253,67,8),('A4',329,52,8),('B1',44,147,8),('C1',44,242,8),('D1',63,353,8),('D3',234,348,8)]:
 mm=Mesh();mm.box((x+w/2,y,.24),(w,.5,.48),bpy.data.materials['TOWN_stone']);mm.box((x+w/2,y,.6),(w-.1,.55,.5),bpy.data.materials['TOWN_lawn']);mm.obj(bid+'_garden_low_hedge',BLOCKS[bid])
for im in bpy.data.images:
 if im.source=='FILE' and not im.packed_file:
  try:im.pack()
  except:pass
json.dump({'schema':'sunward.town-set-dressing.v1','source_libraries':['production/modern_life/modern_life_candidates_v04.blend','production/street_props/street_props_candidates_v01.blend'],'placement_counts':COUNTS,'placements':PLACEMENTS,'note':'Atomic scene instances; no added independent asset count. Cars are static, interiors closed, no runtime or gameplay certification.'},open(ROOT/'evidence/set_dressing_manifest.json','w'),indent=2)
S.camera=bpy.data.objects['01_overview'];bpy.context.view_layer.update();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_400m_Town_v03.blend'));print('DRESSED_SAVED',COUNTS,flush=True)
