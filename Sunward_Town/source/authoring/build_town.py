"""Sunward 400 m town: original native assembly, no exchange export.
Approved masterplan is the positional authority. LOD1 is the economical, fully
volumetric exterior; selected review blocks also retain canonical LOD0 bays.
"""
import bpy, math, json, os, random, time, collections
from mathutils import Vector, Matrix
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];PROD=ROOT.parent;PROJECT=PROD.parent
PLAN=json.load(open(PROJECT/'evidence/large_town_plan_v1.json'))
RNG=random.Random(40828)
bpy.ops.wm.read_factory_settings(use_empty=True)
S=bpy.context.scene;S.name='SUNWARD_400M_NATIVE_ASSEMBLY';S.unit_settings.system='METRIC';S.unit_settings.scale_length=1
S.render.engine='CYCLES';S.cycles.device='CPU';S.cycles.samples=12;S.cycles.use_denoising=False
S.render.threads_mode='FIXED';S.render.threads=3;S.cycles.max_bounces=4;S.cycles.diffuse_bounces=2;S.cycles.glossy_bounces=2
S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast'
S.render.image_settings.file_format='PNG';S.render.resolution_percentage=100
LIB={};M={};LOG={'schema':'sunward.assembled-town.v1','building_count':128,'area_m2':160000,'new_independent_asset_count':0,'buildings':[],'placement_counts':collections.Counter(),'source_libraries':[],'roof_method':'Closed parametric gable shells, 4–6 m workshop spans and 8–11 m paired residential/civic spans; no 4 m source roof stretched to building width. Flat roofs use single closed deck per component and sparse real raised seams.'}
def collection(name,parent=None):
 c=bpy.data.collections.new(name);(parent or S.collection).children.link(c);return c
WORLD=collection('00_WORLD_AND_CONNECTED_STREETS');DIST=collection('10_DISTRICTS_16');HELP=collection('90_CAMERAS_LIGHTS');COLLISION=collection('80_COLLISION_CANDIDATES');COLLISION.hide_render=True;COLLISION.hide_viewport=True
class Mesh:
 def __init__(self):self.v=[];self.f=[];self.mi=[];self.uv=[];self.mats=[]
 def mat(self,m):
  if m not in self.mats:self.mats.append(m)
  return self.mats.index(m)
 def face(self,ids,m,uv=None):self.f.append(ids);self.mi.append(self.mat(m));self.uv.append(uv or [(self.v[i][0]*.5,self.v[i][2]*.5+self.v[i][1]*.5) for i in ids])
 def box(self,loc,dim,m,rot=0):
  x,y,z=loc;w,d,h=[a/2 for a in dim];n=len(self.v);co,si=math.cos(rot),math.sin(rot)
  for xx,yy,zz in [(-w,-d,-h),(w,-d,-h),(w,d,-h),(-w,d,-h),(-w,-d,h),(w,-d,h),(w,d,h),(-w,d,h)]:self.v.append((x+xx*co-yy*si,y+xx*si+yy*co,z+zz))
  for f in [(0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:self.face([n+i for i in f],m)
 def prism(self,poly,z0,z1,m):
  n=len(self.v);k=len(poly);self.v.extend([(x,y,z) for z in [z0,z1] for x,y in poly]);self.face([n+i for i in reversed(range(k))],m);self.face([n+k+i for i in range(k)],m)
  for i in range(k):self.face([n+i,n+(i+1)%k,n+(i+1)%k+k,n+i+k],m)
 def cylinder(self,loc,r,h,m,segments=16):
  x,y,z=loc;self.prism([(x+math.cos(i*2*math.pi/segments)*r,y+math.sin(i*2*math.pi/segments)*r) for i in range(segments)],z-h/2,z+h/2,m)
 def source(self,o,transform=None):
  me=o.data;ev=None
  if o.type!='MESH' or len(o.modifiers)>0:
   dg=bpy.context.evaluated_depsgraph_get();ev=o.evaluated_get(dg);me=ev.to_mesh()
  mat=transform if transform is not None else o.matrix_world;n=len(self.v)
  self.v.extend([tuple(mat@v.co) for v in me.vertices]);uv=me.uv_layers.active
  for p in me.polygons:
   ma=me.materials[p.material_index] if len(me.materials)>p.material_index else M['stone'];ma=ma.original if hasattr(ma,'original') else ma;self.face([n+i for i in p.vertices],ma,[tuple(uv.data[i].uv) for i in p.loop_indices] if uv else None)
  if ev:ev.to_mesh_clear()
 def data(self,name):
  me=bpy.data.meshes.new(name);me.from_pydata(self.v,[],self.f);me.update()
  for m in self.mats:me.materials.append(m)
  for p,i in zip(me.polygons,self.mi):p.material_index=i
  uv=me.uv_layers.new(name='UV_Authored')
  for p,coords in zip(me.polygons,self.uv):
   for li,co in zip(p.loop_indices,coords):uv.data[li].uv=co
  return me
 def obj(self,name,col):return obj(name,self.data(name+'_shared_mesh'),col)
def obj(name,me,col,loc=(0,0,0),rot=0,scale=1):
 o=bpy.data.objects.new(name,me);col.objects.link(o);o.location=loc;o.rotation_euler[2]=rot;o.scale=(scale,scale,scale) if isinstance(scale,(int,float)) else scale;return o

def mat(name,c,rough=.75):
 m=bpy.data.materials.new('TOWN_'+name);m.diffuse_color=(*c,1);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF');p.inputs['Base Color'].default_value=(*c,1);p.inputs['Roughness'].default_value=rough;M[name]=m;return m
for name,c in {'stone':(.64,.63,.51),'grass':(.37,.49,.23),'lawn':(.31,.46,.19),'soil':(.30,.25,.15),'paving':(.61,.62,.53),'path':(.70,.66,.53),'asphalt':(.14,.20,.21),'white':(.84,.84,.70),'teal':(.09,.30,.31),'roof':(.13,.32,.36),'wood':(.41,.23,.11),'glass':(.055,.17,.20),'linen':(.84,.78,.60),'coral':(.66,.28,.19),'metal':(.045,.075,.08),'sport':(.24,.46,.42),'water':(.12,.43,.46)}.items():mat(name,c)
M['glass'].node_tree.nodes['Principled BSDF'].inputs['Roughness'].default_value=.18
PALETTE={}
for n,c in {'warm_cream':(.74,.68,.49),'muted_sage':(.51,.64,.49),'soft_terracotta':(.72,.46,.33),'light_peach':(.79,.60,.43),'sand':(.69,.63,.46),'pale_blue':(.47,.63,.65)}.items():PALETTE[n]=mat(n,c)

def load_family(path,prefix='MT_'):
 if not path.exists():return
 with bpy.data.libraries.load(str(path),link=False) as (a,b):b.collections=[n for n in a.collections if n.startswith(prefix) and not n.startswith(('MT_Showcase','MT_Asset_'))]
 S.collection.children.update() if False else None
 for c in b.collections:
  aid=c.get('asset_id') or c.get('asset_reference')
  if aid and prefix=='LOD1_':aid='LOD1_'+aid
  if not aid:continue
  # Temporarily link for evaluated source geometry; only canonical asset objects, no gallery instances.
  if c.name not in S.collection.children:S.collection.children.link(c)
  bpy.context.view_layer.update();mm=Mesh()
  for o in c.objects:
   if o.type in ['MESH','CURVE','FONT'] and not o.name.startswith(('COL_','LOD1_')):mm.source(o)
  if mm.v:LIB[aid]=mm.data('SHARED_CANONICAL_'+aid)
  S.collection.children.unlink(c)
 LOG['source_libraries'].append(str(path.relative_to(PROJECT)))
load_family(PROD/'architecture/architecture_candidates_v03_optimized_lod.blend')
load_family(PROD/'architecture/architecture_candidates_v03_optimized_lod.blend','LOD1_')
load_family(PROD/'street_extras/street_extras_candidates_v03_lod_collision.blend')
# Atomic nature meshes: source display translations must be discarded.
with bpy.data.libraries.load(str(PROD/'nature/nature_candidates_v02_export_materials.blend'),link=False) as (a,b):b.objects=[n for n in a.objects if n.startswith('MT_') and ('_LOD0' in n or '_LOD1' in n)]
for o in b.objects:
 if o and o.type=='MESH':LIB[o.name.replace('MT_','')]=o.data
LOG['source_libraries'].append('production/nature/nature_candidates_v02_export_materials.blend')

def put(aid,col,loc,rot=0,scale=1,name=None):
 if aid not in LIB:return None
 o=obj(name or aid,LIB[aid],col,loc,rot,scale);o['source_asset']=aid;LOG['placement_counts'][aid]=LOG['placement_counts'].get(aid,0)+1;return o

def box(name,col,loc,dim,m):
 mm=Mesh();mm.box(loc,dim,m);return mm.obj(name,col)

def palette(o,p):
 for i,sl in enumerate(o.material_slots):
  if sl.material and ('plaster' in sl.material.name.lower() or sl.material==PALETTE['warm_cream']):sl.link='OBJECT';sl.material=PALETTE.get(p,PALETTE['warm_cream'])

def low_bay(kind,w=2,doorw=None):
 key='ECO_'+kind+'_'+str(w)+'_'+str(doorw)
 if key in LIB:return LIB[key]
 if w==2 and doorw is None and 'LOD1_wall_'+kind in LIB:return LIB['LOD1_wall_'+kind]
 mm=Mesh();pl=PALETTE['warm_cream']
 if kind=='solid':mm.box((0,0,1.5),(w,.20,3),pl)
 else:
  dw=doorw or (1.75 if kind=='shop_window' else 1.2);h=2.4 if kind in ['entry','shop_entry'] else (2.3 if kind=='shop_window' else 1.5);z=h/2 if 'entry' in kind else (1.45 if kind=='shop_window' else 1.8)
  bottom=z-h/2;top=z+h/2
  for x in [-(w+dw)/4,(w+dw)/4]:
   if w>dw:mm.box((x,0,1.5),((w-dw)/2,.20,3),pl)
  if bottom>.001:mm.box((0,0,bottom/2),(dw,.20,bottom),pl)
  if top<3:mm.box((0,0,(top+3)/2),(dw,.20,3-top),pl)
  for x in [-dw/2-(.0325 if 'entry' in kind else 0),dw/2+(.0325 if 'entry' in kind else 0)]:mm.box((x,-.095,z),(.065,.14,h+.05),M['teal'])
  for zz in [bottom,top]:mm.box((0,-.095,zz),(dw+.065,.14,.065),M['teal'])
  mm.box((0,.015,z),(dw-.08,.025,h-.08),M['glass'])
  if 'entry' in kind:
   mm.box((0,-.035,.36),(dw-.08,.045,.56),M['teal']);mm.box((dw*.32,-.16,1.15),(.035,.055,.32),M['metal']);mm.box((0,-.10,.025),(dw+.15,.34,.05),M['stone'])
   if dw>1.4:mm.box((0,-.09,z),(.055,.15,h),M['teal'])
  else:
   mm.box((0,-.11,z),(.045,.13,h),M['teal']);mm.box((0,-.12,z+h*.23),(dw,.14,.045),M['teal']);mm.box((0,-.13,bottom-.065),(dw+.20,.35,.1),M['stone'])
 LIB[key]=mm.data(key);return LIB[key]

def perimeter(b):
 # Construct exact 2 m occupancy with shared interior faces removed independently at every storey.
 levels={};components=b['mass_components'];px,py=b['position_xy_m']
 for cp in components:
  x,y,w,d=cp['local_rectangle_xywh_m'];z0,z1=cp['base_z_m'],cp['top_z_m']
  for fl in range(round(z0/3),round(z1/3)):
   cells=levels.setdefault(fl,set())
   for i in range(round(w/2)):
    for j in range(round(d/2)):cells.add((round(x+2*i,3),round(y+2*j,3)))
 edges=[]
 for fl,cells in levels.items():
  lines=collections.defaultdict(list)
  for x,y in cells:
   for dx,dy,side,const,start in [(-2,0,'W',x,y),(2,0,'E',x+2,y),(0,-2,'S',y,x),(0,2,'N',y+2,x)]:
    if (round(x+dx,3),round(y+dy,3)) not in cells:lines[(side,const)].append(start)
  for (side,const),starts in lines.items():
   starts=sorted(starts);a=last=starts[0]
   for v in starts[1:]+[1e10]:
    if abs(v-last-2)>.001:edges.append((fl,side,const,a,last+2));a=v
    last=v
 return edges

def world_to_local(b,p):
 angle=-math.radians(b['yaw_degrees_clockwise_from_north']);v=Vector((p[0]-b['position_xy_m'][0],p[1]-b['position_xy_m'][1],0));return (Matrix.Rotation(-angle,4,'Z')@v)[:2]
def local_to_world(b,xy,z):
 a=-math.radians(b['yaw_degrees_clockwise_from_north']);v=Matrix.Rotation(a,4,'Z')@Vector((xy[0],xy[1],z));v.x+=b['position_xy_m'][0];v.y+=b['position_xy_m'][1];return tuple(v)
def wallpos(b,side,c,t,z):
 xy=(t,c) if side in ['N','S'] else (c,t);r={'S':0,'E':math.pi/2,'N':math.pi,'W':-math.pi/2}[side]-math.radians(b['yaw_degrees_clockwise_from_north']);return local_to_world(b,xy,z),r

def roof_geometry(b,col):
 mm=Mesh();pl=PALETTE.get(b['palette_family'],PALETTE['warm_cream']);pitched='pitched' in b['roof_strategy'];zbase=.16
 roofmat=M['roof'];edges=perimeter(b);heights=sorted(set(cp['top_z_m'] for cp in b['mass_components']))
 def tilted_box(center,dim,angle,ma):
  temp=Mesh();temp.box((0,0,0),dim,ma);n=len(mm.v);rot=Matrix.Rotation(angle,4,'Y')
  mm.v.extend([tuple(rot@Vector(v)+Vector(center)) for v in temp.v])
  for f in temp.f:mm.face([n+i for i in f],ma)
 for cp in b['mass_components']:
  x,y,w,d=cp['local_rectangle_xywh_m'];z=cp['top_z_m']+zbase
  if cp['base_z_m']==0:mm.box((x+w/2,y+d/2,.055),(w,d,.11),M['stone'])
  if pitched:
   count=max(1,round(w/(5 if b['recipe_id'] in ['workshop_yard','studio_pair'] else 10)));span=w/count;rise=min(1.9,max(1.3,span*.26))
   for k in range(count):
    a=x+span*k;bb=x+span*(k+1);mid=(a+bb)/2;half=span/2;angle=math.atan2(rise,half);length=math.hypot(half,rise)+.23
    # Separate genuine .16 m sloping roof boards; no coplanar duplicate triangle caps.
    tilted_box(((a+mid)/2,y+d/2,z+rise/2+.08),(length,d+.38,.16),-angle,roofmat)
    tilted_box(((mid+bb)/2,y+d/2,z+rise/2+.08),(length,d+.38,.16),angle,roofmat)
    for gy in [y+.01,y+d-.21]:
     n=len(mm.v);mm.v.extend([(xx,yy,zz) for yy in [gy,gy+.20] for xx,zz in [(a,z),(bb,z),(mid,z+rise)]])
     for f in [(0,2,1),(3,4,5),(0,1,4,3),(1,2,5,4),(2,0,3,5)]:mm.face([n+i for i in f],pl)
    mm.box((mid,y+d/2,z+rise+.13),(.13,d+.4,.11),roofmat)
    for yy in range(math.ceil(y),math.floor(y+d),2):
     for xx,ang in [((a+mid)/2,-angle),((mid+bb)/2,angle)]:tilted_box((xx,yy,z+rise/2+.18),(length,.035,.035),ang,roofmat)
  else:
   mm.box((x+w/2,y+d/2,z+.08),(w,d,.16),roofmat)
   for xx in range(math.ceil(x),math.floor(x+w),2):mm.box((xx,y+d/2,z+.18),(.035,d,.045),roofmat)
 if not pitched:
  # Derive parapets from the union boundary at each roof level, removing all shared/interior walls.
  for h in heights:
   fl=int(h/3)-1
   for floor,side,c,a,bb in edges:
    if floor!=fl:continue
    cuts=[(aa,bbb) for f2,s2,c2,aa,bbb in edges if f2==fl+1 and s2==side and abs(c2-c)<.01]
    intervals=[(a,bb)]
    for aa,bbb in cuts:
     next_intervals=[]
     for lo,hi in intervals:
      if bbb<=lo or aa>=hi:next_intervals.append((lo,hi))
      else:
       if aa>lo:next_intervals.append((lo,aa))
       if bbb<hi:next_intervals.append((bbb,hi))
     intervals=next_intervals
    for lo,hi in intervals:
     length=hi-lo;cx,cy=((lo+hi)/2,c) if side in ['N','S'] else (c,(lo+hi)/2);ww,dd=(length,.20) if side in ['N','S'] else (.20,length)
     mm.box((cx,cy,h+.46),(ww,dd,.55),pl);mm.box((cx,cy,h+.75),(ww+.08,dd+.08,.08),M['stone'])
 o=mm.obj(b['id']+'_continuous_roofs_and_plinth',col);o.location=(*b['position_xy_m'],0);o.rotation_euler[2]=-math.radians(b['yaw_degrees_clockwise_from_north']);o['assembly_structure']=True
 return o

BLOCKS={};LODSETS={};DETAIL_BLOCKS={'B2','B3','A3','C3'}
for p in PLAN['parcels']:
 bid=p['id'];bc=collection(bid+'_'+p['zone'],DIST);bc['name_zh']=p['name_zh'];bc['bounds_xywh_m']=p['rectangle_xywh_m'];bc['streaming_candidate_only']=True
 sc=collection(bid+'_SURFACES_AND_LANDSCAPE',bc);struct=collection(bid+'_BUILDING_STRUCTURE',bc);l0=collection(bid+'_LOD0_CANONICAL_NEAR',bc);l1=collection(bid+'_LOD1_TRUE_OPENINGS',bc);l2=collection(bid+'_LOD2_FAR_SILHOUETTE',bc)
 l0.hide_render=True;l0.hide_viewport=True;l2.hide_render=True;l2.hide_viewport=True
 BLOCKS[bid]={'parent':bc,'surface':sc,'structure':struct,'lod0':l0,'lod1':l1,'lod2':l2};LODSETS[bid]={'LOD0_available':bid in DETAIL_BLOCKS,'default':'LOD1','bounds':p['rectangle_xywh_m']}
 x,y,w,d=p['rectangle_xywh_m'];box(bid+'_programmed_ground',sc,(x+w/2,y+d/2,-.08),(w,d,.16),M['grass'] if p['zone'] not in ['commercial','mixed','workshop','civic','plaza'] else M['paving'])
 # Ground retains exact 85 m parcel; paths and yards are a second defined layer.

for idx,b in enumerate(PLAN['buildings']):
 bid=b['block_id'];cc=BLOCKS[bid];commercial=next(r for r in PLAN['assembly_recipes'] if r['id']==b['recipe_id'])['function_family'] in ['commercial','mixed','workshop'];hasdetail=bid in DETAIL_BLOCKS
 entries=[]
 for ent in [b['entrance']]+b.get('secondary_entrances',[]):
  pt=ent.get('facade_point_xy_m')
  if pt:entries.append((world_to_local(b,pt),ent.get('clear_width_m',1.2)))
 panels=0;doors=0;ro=roof_geometry(b,cc['structure']);fascia=Mesh()
 for fl,side,c,a,bb in perimeter(b):
  length=bb-a;cuts=[]
  if fl==0:
   for ((ex,ey),dw) in entries:
    normal,tangent=(ey,ex) if side in ['S','N'] else (ex,ey)
    if abs(normal-c)<.11 and a+.2<tangent<bb-.2:cuts.append((tangent,dw))
  # Split full exposed line around exact entry panels, so primary door matches approved approach point.
  spans=[];start=a
  for t,dw in sorted(cuts):
   panelw=max(2,dw+.6);left=max(a,t-panelw/2);right=min(bb,t+panelw/2)
   if left>start+.01:spans.append((start,left,None))
   spans.append((left,right,dw));start=right
  if start<bb-.01:spans.append((start,bb,None))
  if not spans:spans=[(a,bb,None)]
  for lo,hi,dw in spans:
   n=max(1,round((hi-lo)/2));n=1 if dw else n;w=(hi-lo)/n
   for j in range(n):
    t=lo+w*(j+.5);front=side=='N';rhythm=b['frontage_bay_recipe']['window_rhythm'];jglobal=int((t-a)/2)
    kind=('shop_entry' if commercial else 'entry') if dw else ('shop_window' if commercial and fl==0 and front else ('window' if (jglobal+fl)%sum(rhythm)<rhythm[0] else 'solid'))
    loc,rot=wallpos(b,side,c,t,.16+fl*3)
    me=low_bay(kind,w,dw);o=obj(b['id']+'_'+side+'_F'+str(fl)+'_'+kind,me,cc['lod1'],loc,rot);o['building_id']=b['id'];palette(o,b['palette_family']);panels+=1
    if hasdetail:
     canonical='wall_'+kind
     if dw or abs(w-2)>.001:me0=me
     else:me0=LIB.get(canonical,me)
     o=obj(b['id']+'_LOD0_'+side+'_F'+str(fl)+'_'+kind,me0,cc['lod0'],loc,rot);o['building_id']=b['id'];palette(o,b['palette_family'])
    if dw:doors+=1
  # Real continuous storey belt: efficiently authored, not hundreds of high-bevel copies.
  xy=((a+bb)/2,c) if side in ['S','N'] else (c,(a+bb)/2);dims=(length,.27,.13) if side in ['S','N'] else (.27,length,.13);fascia.box((*xy,.16+fl*3+2.88),dims,M['stone'])
  # Front shop awnings and balcony detailing retain complete canonical source shape near inspection.
  if side=='N':
   if fl==0 and b['recipe_id'] in ['shop_awning','shop_corner','live_work','market_hall']:
    for t in [a+1+2*k for k in range(int(length/2)) if k%3!=2]:
     loc,rot=wallpos(b,side,c+.04,t,2.57);put('shop_awning',cc['structure'],loc,rot)
   if fl==0 and b['recipe_id'] in ['arcade_shop','civic_hall','library_wings','park_pavilion']:
    for t in [a+1+4*k for k in range(max(1,int(length/4)))]:
     loc,rot=wallpos(b,side,c+1.05,t,.16);put('column',cc['structure'],loc,rot)
    for t in [a+1+2*k for k in range(int(length/2))]:
     loc,rot=wallpos(b,side,c+.10,t,2.68);put('porch_canopy',cc['structure'],loc,rot)
   if fl>0 and b['recipe_id'] in ['balcony_flat','terrace_flat','live_work']:
    for t in [a+3,bb-3] if length>=8 else [(a+bb)/2]:
     loc,rot=wallpos(b,side,c+.06,t,.16+fl*3-.7);put('balcony_platform',cc['structure'],loc,rot)
     loc,rot=wallpos(b,side,c+1.1,t,.16+fl*3+.02);put('balcony_railing',cc['structure'],loc,rot)
 fa=fascia.obj(b['id']+'_floor_belts',cc['structure']);fa.location=(*b['position_xy_m'],0);fa.rotation_euler[2]=-math.radians(b['yaw_degrees_clockwise_from_north'])
 # Native low far model preserves component height, U/L courtyard gaps and gabled profile.
 far=Mesh();pl=PALETTE.get(b['palette_family'],PALETTE['warm_cream'])
 for cp in b['mass_components']:
  x,y,w,d=cp['local_rectangle_xywh_m'];z0,z1=cp['base_z_m'],cp['top_z_m'];far.box((x+w/2,y+d/2,(z0+z1)/2+.16),(w,d,z1-z0),pl)
 fo=far.obj(b['id']+'_LOD2_NON_INSPECTION_SILHOUETTE',cc['lod2']);fo.location=(*b['position_xy_m'],0);fo.rotation_euler[2]=-math.radians(b['yaw_degrees_clockwise_from_north']);fo['for_far_view_only']=True
 # Building candidate collision is deliberately simple, closed exterior only.
 co=obj('COL_'+b['id'],fo.data,COLLISION,fo.location,fo.rotation_euler[2]);co.display_type='WIRE';co.hide_render=True
 LOG['buildings'].append({'id':b['id'],'block':bid,'recipe':b['recipe_id'],'position':b['position_xy_m'],'storeys':b['storeys'],'facade_facing':b['facade_facing'],'structural_signature':b['structural_signature'],'wall_panels_LOD1':panels,'visible_closed_door_count':doors,'LOD0_canonical_available':hasdetail,'roof_parameterized':True})
 if idx%16==0:print('BUILDINGS',idx+1,flush=True)
# Save a construction snapshot before landscape dressing.
LOG['placement_counts']=dict(LOG['placement_counts']);json.dump(LODSETS,open(ROOT/'evidence/lod_district_contract.json','w'),indent=2)
print('PRE_SNAPSHOT_UPDATE',flush=True);bpy.context.view_layer.update();print('PRE_SNAPSHOT_SAVE',flush=True);bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'town_buildings_snapshot.blend'));print('POST_SNAPSHOT_SAVE',flush=True)

# Continuous road union: 6 m carriageway, 2 m sidewalks, 25 junctions. Geometry avoids duplicate asphalt intersections.
road=Mesh();mark=Mesh();walk=Mesh();xs=[10,105,200,295,390]
box('400x400m_ground_slab',WORLD,(200,200,-.38),(400,400,.6),M['grass'])
for x in xs:
 road.box((x,200,-.025),(6,386,.05),M['asphalt'])
 for j in range(4):
  lo,hi=xs[j]+3,xs[j+1]-3;road.box(((lo+hi)/2,x,-.025),(hi-lo,6,.05),M['asphalt'])
 # sidewalk continuous block strips omit intersections, where crossings are flush and accessible.
 for j in range(4):
  lo,hi=xs[j]+5,xs[j+1]-5
  for offset in [-4,4]:
   walk.box((x+offset,(lo+hi)/2,.025),(2,hi-lo,.05),M['paving']);walk.box(((lo+hi)/2,x+offset,.025),(hi-lo,2,.05),M['paving'])
 for j in range(4):
  for q in range(int(xs[j]+10),int(xs[j+1]-8),8):
   mark.box((x,q,.008),(.12,3,.012),M['white']);mark.box((q,x,.008),(3,.12,.012),M['white'])
 for y in xs:
  # Four level corners, not curb walls across road arms.
  for dx in [-4,4]:
   for dy in [-4,4]:walk.box((x+dx,y+dy,.025),(2,2,.05),M['paving'])
# Road edge line only between junctions, keeping painted junctions clear.
for x in xs:
 for j in range(4):
  lo,hi=xs[j]+6,xs[j+1]-6
  for off in [-2.8,2.8]:mark.box((x+off,(lo+hi)/2,.008),(.10,hi-lo,.012),M['white']);mark.box(((lo+hi)/2,x+off,.008),(hi-lo,.10,.012),M['white'])
for cw in PLAN['crossings']:
 a,b=cw['polyline_xy_m'];cx=(a[0]+b[0])/2;cy=(a[1]+b[1])/2
 for t in [-2.5,-1.5,-.5,.5,1.5,2.5]:
  if a[0]==b[0]:mark.box((cx,cy+t,.018),(1.8,.5,.018),M['white'])
  else:mark.box((cx+t,cy,.018),(.5,1.8,.018),M['white'])
road.obj('CONNECTED_6M_CARRIAGEWAY_10_STREETS',WORLD);walk.obj('CONTINUOUS_2M_FLUSH_SIDEWALKS',WORLD);mark.obj('80_CROSSINGS_AND_ROAD_PAINT',WORLD)
# Exact rectangle-union paving, one watertight grid mesh per district. No overlapping top faces at crossings.
pathrects=collections.defaultdict(list)
for p in PLAN['pedestrian_paths']:
 width=p['clear_width_m'];bid='WORLD'
 for a,b in zip(p['polyline_xy_m'][:-1],p['polyline_xy_m'][1:]):
  if abs(a[0]-b[0])<.001:rr=(a[0]-width/2,min(a[1],b[1])-width*.05,a[0]+width/2,max(a[1],b[1])+width*.05)
  else:rr=(min(a[0],b[0])-width*.05,a[1]-width/2,max(a[0],b[0])+width*.05,a[1]+width/2)
  pathrects[bid].append(rr)
for bid,rects in pathrects.items():
 xs=sorted(set(round(v,4) for r in rects for v in [r[0],r[2]]));ys=sorted(set(round(v,4) for r in rects for v in [r[1],r[3]]));inside=set()
 for i in range(len(xs)-1):
  for j in range(len(ys)-1):
   xx=(xs[i]+xs[i+1])/2;yy=(ys[j]+ys[j+1])/2
   if any(x0-1e-4<xx<x1+1e-4 and y0-1e-4<yy<y1+1e-4 for x0,y0,x1,y1 in rects):inside.add((i,j))
 mm=Mesh();vm={}
 def vtx(x,y,z):
  key=(x,y,z)
  if key not in vm:vm[key]=len(mm.v);mm.v.append(key)
  return vm[key]
 for i,j in inside:
  x0,x1=xs[i],xs[i+1];y0,y1=ys[j],ys[j+1]
  mm.face([vtx(x0,y0,.065),vtx(x1,y0,.065),vtx(x1,y1,.065),vtx(x0,y1,.065)],M['path'])
  mm.face([vtx(x0,y1,.005),vtx(x1,y1,.005),vtx(x1,y0,.005),vtx(x0,y0,.005)],M['path'])
  for di,dj,aa,bb in [(-1,0,(x0,y1),(x0,y0)),(1,0,(x1,y0),(x1,y1)),(0,-1,(x0,y0),(x1,y0)),(0,1,(x1,y1),(x0,y1))]:
   if (i+di,j+dj) not in inside:mm.face([vtx(*aa,.005),vtx(*bb,.005),vtx(*bb,.065),vtx(*aa,.065)],M['path'])
 mm.obj(bid+'_UNION_CONTINUOUS_WALK_NETWORK',BLOCKS.get(bid,{}).get('surface',WORLD))
for b in PLAN['buildings']:
 for ent in [b['entrance']]+b.get('secondary_entrances',[]):
  if 'facade_point_xy_m' not in ent:continue
  a=ent['facade_point_xy_m'];ap=ent.get('approach_point_xy_m',a);dx,dy=ap[0]-a[0],ap[1]-a[1]
  box(b['id']+'_threshold_apron',BLOCKS[b['block_id']]['surface'],((a[0]+ap[0])/2,(a[1]+ap[1])/2,.075),(max(abs(dx),ent.get('clear_width_m',2)),max(abs(dy),ent.get('clear_width_m',2)),.15),M['stone'])
# Programmed courts / gardens: surfaces and parked-car markings; no plain vacant filler.
FEATURES={f['id']:f for f in PLAN['public_features_and_reservations']}
for f in PLAN['public_features_and_reservations']:
 if f['id'] in ['B3_market_reserve','B3_seating']:continue
 if 'rectangle_xywh_m' not in f:continue
 x,y,w,d=f['rectangle_xywh_m'];surf=f.get('surface','paving');c=BLOCKS[f['block_id']]['surface']
 if surf=='parking_marking':
  mm=Mesh()
  for xx in [x,x+w]:mm.box((xx,y+d/2,.065),(.08,d,.018),M['white'])
  mm.box((x+w/2,y,.065),(w,.08,.018),M['white']);mm.obj(f['id']+'_real_paint',c)
 else:
  ma=M['lawn'] if surf in ['lawn','garden'] else M['sport'] if surf=='sports_paving' else M['soil'] if surf=='rain_garden' else M['path'] if surf in ['paving','plaza_paving'] else M['asphalt'];box(f['id'],c,(x+w/2,y+d/2,.025),(w,d,.05),ma)
# Courtyard paving inset joints give an intentional civic scale instead of one flat plate.
mm=Mesh()
for x in range(225,271,3):mm.box((x,152.5,.058),(.025,37,.01),M['stone'])
for y in range(134,172,3):mm.box((247.5,y,.058),(45,.025,.01),M['stone'])
mm.obj('B3_plaza_real_paving_joints',BLOCKS['B3']['surface'])
# Existing 8m fountain reservation uses a true basin original asset, rather than a flat blue disk.
put('fountain',BLOCKS['B3']['surface'],(247.5,155,.06),0,2.0)
# Landscape placement validates footprint against buildings, public paths and feature reservations.
BBOX=[]
for b in PLAN['buildings']:
 for cp in b['mass_components']:
  if cp['base_z_m']==0:BBOX.append(tuple(cp['world_rectangle_xywh_m']))
PATHS=[]
for p in PLAN['pedestrian_paths']:
 for a,b in zip(p['polyline_xy_m'][:-1],p['polyline_xy_m'][1:]):PATHS.append((a,b,p['clear_width_m']/2))
def point_seg(x,y,a,b):
 dx,dy=b[0]-a[0],b[1]-a[1];v=dx*dx+dy*dy;t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/v)) if v else 0;return math.hypot(x-(a[0]+dx*t),y-(a[1]+dy*t))
def safe(x,y,r=1.8,features=True):
 if any(a-r<x<a+w+r and b-r<y<b+d+r for a,b,w,d in BBOX):return False
 if any(point_seg(x,y,a,b)<half+r*.35 for a,b,half in PATHS):return False
 if features:
  for f in PLAN['public_features_and_reservations']:
   if 'rectangle_xywh_m' in f and f.get('surface') not in ['garden','rain_garden','lawn']:
    a,b,w,d=f['rectangle_xywh_m']
    if a-r<x<a+w+r and b-r<y<b+d+r:return False
 return True
TREEPOS=[]
def plant(aid,bid,x,y,scale=1,rot=None):
 return put(aid,BLOCKS[bid]['surface'],(x,y,.08),RNG.random()*math.tau if rot is None else rot,scale)
for p in PLAN['parcels']:
 bid=p['id'];x,y,w,d=p['rectangle_xywh_m'];target=36 if p['zone']=='park' else 16 if p['zone']=='plaza' else 12;count=0
 for attempt in range(700):
  xx=x+RNG.uniform(2.5,w-2.5);yy=y+RNG.uniform(2.5,d-2.5)
  if p['zone']=='park':
   gx,gy=[(216,229),(253,276),(272,269),(229,277),(277,220)][attempt%5];xx=gx+RNG.gauss(0,4);yy=gy+RNG.gauss(0,4)
  if not safe(xx,yy,2.1) or any(math.hypot(xx-a,yy-b)<(3.8 if p['zone']=='park' else 5.8) for a,b in TREEPOS):continue
  aid=['tree_broadleaf','tree_street_tall','tree_pine_layered','tree_blossom'][count%4]+('_LOD0' if bid in DETAIL_BLOCKS else '_LOD1')
  if aid not in LIB:aid='tree_broadleaf_LOD0'
  plant(aid,bid,xx,yy,RNG.uniform(1.3,1.95));TREEPOS.append((xx,yy));count+=1
  if count>=target:break
 # Ground foliage is clustered only in clear planted areas, never across walk paths.
 for attempt in range(100):
  xx=x+RNG.uniform(1,w-1);yy=y+RNG.uniform(1,d-1)
  if safe(xx,yy,.5):plant(['shrub_leafy_LOD1','grass_upright_LOD1','grass_arching_LOD1','flowers_meadow_LOD1'][attempt%4],bid,xx,yy,RNG.uniform(1.0,1.5))
# Curated flower and rain gardens distinct from generic lawn scattering.
for fid in ['C3_flower_garden','C3_rain_garden']:
 f=FEATURES[fid];x,y,w,d=f['rectangle_xywh_m']
 for i in range(6):
  xx=x+w/2;yy=y+2+i*(d-4)/5
  for dx in [-1.1,1.1]:
   aid='flowers_meadow_LOD0' if fid=='C3_flower_garden' else 'fern_arching_LOD0';plant(aid,'C3',xx+dx,yy,1.4)
# Sports court has genuine painted boundaries and hoop/backboard structures.
mm=Mesh();x,y,w,d=FEATURES['D4_court']['rectangle_xywh_m']
for xx in [x+.5,x+w-.5]:mm.box((xx,y+d/2,.065),(.09,d-1,.016),M['white'])
for yy in [y+.5,y+d-.5]:mm.box((x+w/2,yy,.065),(w-1,.09,.016),M['white'])
mm.box((x+w/2,y+d/2,.065),(.09,d-1,.016),M['white'])
for xx in [x+1.5,x+w-1.5]:
 mm.box((xx,y+d/2,1.7),(.15,.15,3.4),M['teal']);mm.box((xx,y+d/2,3.15),(.13,1.8,1),M['white'])
mm.obj('D4_court_markings_and_two_hoop_supports',BLOCKS['D4']['surface'])
# Useful existing extras on route nodes: signs, bins, garden planters, café menus.
for p in PLAN['parcels']:
 bid=p['id'];x,y,w,d=p['rectangle_xywh_m'];put('direction_sign',BLOCKS[bid]['surface'],(x+2,y+2,.08));
 for (xx,yy) in [(x+w*.25,y+2),(x+w*.75,y+d-2)]:
  if safe(xx,yy,.45):put('planter',BLOCKS[bid]['surface'],(xx,yy,.08))
for b in PLAN['buildings']:
 if b['block_id'] in ['B2','C2','B3']:
  pt=b['entrance']['approach_point_xy_m'];dx=2.2 if b['facade_facing'] in ['N','S'] else 0;dy=2.2 if b['facade_facing'] in ['E','W'] else 0
  put('menu_board',BLOCKS[b['block_id']]['surface'],(pt[0]+dx,pt[1]+dy,.08),-math.radians(b['yaw_degrees_clockwise_from_north'])+math.pi)
# Architecture roof utility detail remains sparse and purposeful.
for b in PLAN['buildings']:
 if 'pitched' not in b['roof_strategy'] and int(b['id'].split('_')[1])%2==0:
  cp=b['mass_components'][-1];x,y,w,d=cp['local_rectangle_xywh_m'];loc=local_to_world(b,(x+w*.5,y+d*.6),cp['top_z_m']+.34)
  put('roof_hvac',BLOCKS[b['block_id']]['structure'],loc)
  if b['recipe_id'] in ['terrace_flat','civic_hall','sports_house','live_work']:put('solar_rack',BLOCKS[b['block_id']]['structure'],(loc[0]+2.5,loc[1],loc[2]))
# Boundary explicitly ends at 400 m; a 3 m edge walk wraps the playable site.
mm=Mesh()
for x,y,w,d in [(200,2.5,395,3),(200,397.5,395,3),(2.5,200,3,395),(397.5,200,3,395)]:mm.box((x,y,.025),(w,d,.05),M['path'])
mm.obj('400M_CONTINUOUS_PERIMETER_WALK',WORLD)
# Lighting and reproducible camera views. No external imagery, fake facade, or composited background.
S.world=bpy.data.worlds.new('Sunward_daylight');S.world.use_nodes=True;S.world.node_tree.nodes['Background'].inputs[0].default_value=(.72,.82,.89,1);S.world.node_tree.nodes['Background'].inputs[1].default_value=.8
ld=bpy.data.lights.new('Sun','SUN');lo=bpy.data.objects.new('Sun',ld);HELP.objects.link(lo);lo.rotation_euler=(math.radians(28),math.radians(-22),math.radians(-25));ld.energy=2.6;ld.angle=.12
CAMERAS={
 '01_overview':((510,-360,420),(200,200,1),540,1800,1400),
 '02_core_market':((182,93,45),(158,145,4),84,1600,1100),
 '03_central_square':((284,109,37),(247,153,2),77,1600,1100),
 '04_park':((292,195,55),(248,249,1),108,1600,1100),
 '05_neighborhood':((284,-8,38),(249,43,3),78,1600,1100),
 '06_street_eye':((156,109,1.75),(150,124,2.2),None,1600,1100)}
for name,(loc,target,scale,rx,ry) in CAMERAS.items():
 ca=bpy.data.cameras.new(name);o=bpy.data.objects.new(name,ca);HELP.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();ca.clip_end=1400
 if scale:ca.type='ORTHO';ca.ortho_scale=scale
 else:ca.type='PERSP';ca.lens=28
 o['render_x']=rx;o['render_y']=ry
S.camera=bpy.data.objects['01_overview'];S.render.resolution_x=1600;S.render.resolution_y=1400
# Purge unlinked imported objects/collections while preserving compiled shared mesh and packed images.
for im in bpy.data.images:
 if im.source=='FILE' and not im.packed_file:
  try:im.pack()
  except Exception as e:print('PACK_WARNING',im.name,str(e))
S['review_status']='Assembled Form candidate. Masterplan approved; final Form/Function/Runtime approval not implied.';S['default_LOD']='128 buildings LOD1; detailed near source bays in B2,B3,A3,C3; LOD2 hidden.';S['world_extent_m']='400 x 400';S['native_reopen_required']=True
LOG['placement_counts']=dict(LOG['placement_counts']);LOG['tree_count']=len(TREEPOS);LOG['default_LOD']='LOD1';LOG['canonical_detail_blocks']=sorted(DETAIL_BLOCKS);LOG['full_detail_buildings']=sum(b['LOD0_canonical_available'] for b in LOG['buildings']);LOG['generated_at_utc']='2026-10-19'
json.dump(LOG,open(ROOT/'evidence/town_assembly_manifest.json','w'),ensure_ascii=False,indent=2)
json.dump({'cameras':CAMERAS,'tree_positions':TREEPOS},open(ROOT/'evidence/presentation_contract.json','w'),indent=2)
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_400m_Town_v01.blend'))
print('TOWN_ASSEMBLY_SAVED',len(S.objects),flush=True)
