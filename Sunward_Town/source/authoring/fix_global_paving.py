import bpy,json,math,collections
from mathutils import Vector,Matrix
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];PROJECT=ROOT.parent.parent;S=bpy.context.scene;PLAN=json.load(open(PROJECT/'evidence/large_town_plan_v1.json'));M={n:bpy.data.materials['TOWN_'+n] for n in ['stone','grass','asphalt','white','paving','path']};WORLD=bpy.data.collections['00_WORLD_AND_CONNECTED_STREETS'];BLOCKS={}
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

for o in list(S.objects):
 if '_UNION_CONTINUOUS_WALK_NETWORK' in o.name or o.name=='CONNECTED_6M_CARRIAGEWAY_10_STREETS':bpy.data.objects.remove(o,do_unlink=True)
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

road=Mesh();xs=[10,105,200,295,390]
for x in xs:
 road.box((x,200,-.025),(6,386,.05),M['asphalt'])
 for j in range(4):
  lo,hi=xs[j]+3,xs[j+1]-3;road.box(((lo+hi)/2,x,-.025),(hi-lo,6,.05),M['asphalt'])
road.obj('CONNECTED_6M_CARRIAGEWAY_10_STREETS',WORLD)
bpy.context.view_layer.update();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_400m_Town_v04.blend'));print('GLOBAL_PATH_UNION_FIXED')
