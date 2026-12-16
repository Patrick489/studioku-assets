import bpy,bmesh,json,math,collections,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];S=bpy.context.scene;used={o.data.name:o.data for o in S.objects if o.type=='MESH'};out=[]
for name,me in used.items():
 bm=bmesh.new();bm.from_mesh(me)
 boundary=sum(e.is_boundary for e in bm.edges);nonmanifold=sum(not e.is_manifold for e in bm.edges);zero=sum(f.calc_area()<1e-10 for f in bm.faces);bad=sum(not all(math.isfinite(x) for x in v.co) for v in me.vertices)
 if boundary or nonmanifold or zero or bad:out.append({'mesh':name,'boundary_edges':boundary,'nonmanifold_edges':nonmanifold,'zero_area_faces':zero,'nonfinite_vertices':bad,'users':me.users})
 bm.free()
images=[{'name':x.name,'packed':bool(x.packed_file),'path':x.filepath} for x in bpy.data.images if x.source=='FILE'];negative=[o.name for o in S.objects if any(x<=0 for x in o.scale)]
r={'schema':'sunward.native-mesh-integrity.v1','blend_file':Path(bpy.data.filepath).name,'unique_scene_meshes':len(used),'meshes_with_any_flag':len(out),'flags':out,'non_positive_scale_objects':negative,'file_images':len(images),'all_file_images_packed':all(x['packed'] for x in images),'limits':['Edge manifold and area checks do not prove absence of intersections between separate assembly objects.','Source library candidate collision and LOD meshes are authored geometry, not engine-tested collision.']}
json.dump(r,open(ROOT/'evidence/native_mesh_integrity.json','w'),indent=2);print('MESH_INTEGRITY',r['unique_scene_meshes'],r['meshes_with_any_flag'],out[:15],flush=True)
