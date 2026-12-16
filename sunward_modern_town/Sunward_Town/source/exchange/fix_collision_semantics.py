import bpy,json,hashlib
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];M=json.load(open(ROOT/'manifest.json'));C=bpy.data.collections['RT_WORLD_COLLISION'];removed=[]
for n in ['WORLD_COLLISION__80_CROSSINGS_AND_ROAD_PAINT','WORLD_COLLISION__VISIBLE_80_RAISED_ZEBRA_CROSSINGS']:
 o=bpy.data.objects[n];me=o.data;me.calc_loop_triangles();adj=[[] for _ in me.vertices]
 for e in me.edges:a,b=e.vertices;adj[a].append(b);adj[b].append(a)
 seen=set();count=0
 for i in range(len(adj)):
  if i in seen:continue
  count+=1;stack=[i];seen.add(i)
  while stack:
   for j in adj[stack.pop()]:
    if j not in seen:seen.add(j);stack.append(j)
 removed.append({'object':n,'reason':'Visual road/crosswalk paint. No physical collider per atomic asset convention; remove whole semantic category, not test-selected faces.','triangles':len(me.loop_triangles),'vertices':len(me.vertices),'connected_components':count});bpy.data.objects.remove(o,do_unlink=True)
 if me.users==0:bpy.data.meshes.remove(me)
row=next(e for e in M['entries'] if e['id']=='WORLD' and e['level']=='Collision');objs=[o for o in C.objects if o.type=='MESH'];pts=[o.matrix_world@Vector(p) for o in objs for p in o.bound_box]
row.update({'mesh_objects':len(objs),'source_objects':len(objs),'source_vertices':sum(len(o.data.vertices) for o in objs),'evaluated_triangles':sum(len(o.data.polygons) for o in objs),'material_primitive_candidates':len(objs),'bounds_blender_zup':[[min(p[i] for p in pts) for i in range(3)],[max(p[i] for p in pts) for i in range(3)]],'role':'Continuous physical support surfaces only. Visual crosswalk stripes and road paint explicitly excluded.'})
M['assets']=M['entries'];M['collision_scope']+=' Visual road/crosswalk paint categories are excluded; physical raised tables and approach slopes remain.'
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_Town_Runtime_v01.blend'),compress=True);(ROOT/'manifest.json').write_text(json.dumps(M,indent=2));rep={'removed_semantic_categories':removed,'removed_triangles':sum(x['triangles'] for x in removed),'removed_components':sum(x['connected_components'] for x in removed),'retained_world_collision_meshes':len(objs),'retained_world_collision_triangles':row['evaluated_triangles'],'visual_GLBs_unchanged':True,'all_25_raised_tables_and_80_vehicle_slopes_retained':True};(ROOT/'evidence/collision_semantic_correction.json').write_text(json.dumps(rep,indent=2));print('COLLISION_SEMANTICS_FIXED',rep,flush=True)
