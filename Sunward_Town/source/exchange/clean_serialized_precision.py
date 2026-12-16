"""Clean true degenerate triangles using float64 tests of native float32 positions."""
import bpy,numpy as np,bmesh,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];M=json.load(open(ROOT/'manifest.json'));changes=[]
for row in M['entries']:
 c=bpy.data.collections[row['collection']]
 for o in c.objects:
  if o.type!='MESH':continue
  me=o.data;assert all(len(p.vertices)==3 for p in me.polygons)
  co=np.empty(len(me.vertices)*3,np.float32);me.vertices.foreach_get('co',co);co=co.reshape(-1,3).astype(np.float64)
  ix=np.empty(len(me.loops),np.int32);me.loops.foreach_get('vertex_index',ix);ix=ix.reshape(-1,3);p=co[ix]
  areas=np.linalg.norm(np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0]),axis=1);bad=np.where(areas<1e-12)[0]
  if len(bad):
   changes.append({'object':o.name,'mesh':me.name,'id':row['id'],'level':row['level'],'removed_faces':len(bad),'native_float32_positions_float64_cross_length_max':float(areas[bad].max())})
   bm=bmesh.new();bm.from_mesh(me);bm.faces.ensure_lookup_table();bmesh.ops.delete(bm,geom=[bm.faces[int(i)] for i in bad],context='FACES_ONLY');bm.to_mesh(me);bm.free();me.update()
 row['evaluated_triangles']=sum(len(o.data.polygons) for o in c.objects if o.type=='MESH')
 if changes: print('PRECISION_SCAN',row['id'],row['level'],flush=True)
report={'prior_runtime_sha256':hashlib.sha256((ROOT/'Sunward_Town_Runtime_v01.blend').read_bytes()).hexdigest(),'method':'Double-precision cross product of actual float32 mesh coordinates. Blender bmesh calc_area uses a different numerical computation and missed exact collinearity after triangulation.','cross_length_threshold':1e-12,'changes':changes,'removed_triangle_count':sum(x['removed_faces'] for x in changes)}
if changes:bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_Town_Runtime_v01.blend'),compress=True)
report['clean_runtime_sha256']=hashlib.sha256((ROOT/'Sunward_Town_Runtime_v01.blend').read_bytes()).hexdigest()
(ROOT/'evidence/serialized_precision_cleanup.json').write_text(json.dumps(report,indent=2));M['assets']=M['entries'];(ROOT/'manifest.json').write_text(json.dumps(M,indent=2));print('PRECISION_CLEAN_COMPLETE',json.dumps(report),flush=True)
