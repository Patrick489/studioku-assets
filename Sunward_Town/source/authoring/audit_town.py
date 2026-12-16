import bpy,json,os,math,hashlib,collections,time
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
ROOT=Path(__file__).resolve().parents[1];S=bpy.context.scene;PLAN=json.load(open(ROOT.parent.parent/'evidence/large_town_plan_v1.json'));M=json.load(open(ROOT/'evidence/town_assembly_manifest.json'))
tri={};verts={}
for me in bpy.data.meshes:me.calc_loop_triangles();tri[me.name]=len(me.loop_triangles);verts[me.name]=len(me.vertices)
def vis(c,hidden=False):
 hidden=hidden or c.hide_render
 if not hidden:
  for o in c.objects:
   if not o.hide_render:yield o
 for cc in c.children:yield from vis(cc,hidden)
def snapshot():
 oo=list({o.name:o for o in vis(S.collection)}.values());meshes=[o for o in oo if o.type=='MESH'];uniq={o.data.name:o.data for o in meshes};return {'render_enabled_mesh_objects':len(meshes),'expanded_triangles_before_camera_culling':sum(tri[o.data.name] for o in meshes),'unique_mesh_datablocks':len(uniq),'unique_mesh_triangles':sum(tri[n] for n in uniq),'unique_mesh_vertices':sum(verts[n] for n in uniq),'estimated_raw_mesh_buffer_bytes_32B_vertex_12B_triangle':sum(verts[n]*32+tri[n]*12 for n in uniq)},meshes
baseline,objs=snapshot();baseline['unique_materials']=len({sl.material.name for o in objs for sl in o.material_slots if sl.material});baseline['material_slot_assignments_across_objects']=sum(len(o.material_slots) for o in objs);baseline['source_asset_object_count']=sum(bool(o.get('source_asset')) for o in objs);basecols={c.name:c.hide_render for c in bpy.data.collections};renders=[]
for view,detail in [('01_overview',[]),('02_core_market',['B2']),('03_central_square',['B3']),('04_park',['C3']),('05_neighborhood',['A3']),('06_street_eye',['B2']),('07_street_walk',['B2'])]:
 for c in bpy.data.collections:
  if '_LOD0_CANONICAL_NEAR' in c.name:c.hide_render=c.name[:2] not in detail
  if '_LOD1_TRUE_OPENINGS' in c.name:c.hide_render=c.name[:2] in detail
 sc,obs=snapshot();camera=bpy.data.objects[view];S.camera=camera;S.render.resolution_x=camera.get('render_x',1600);S.render.resolution_y=camera.get('render_y',1100);bpy.context.view_layer.update();inview=[]
 for o in obs:
  pts=[world_to_camera_view(S,camera,o.matrix_world@Vector(p)) for p in o.bound_box]
  if max(p.x for p in pts)>=0 and min(p.x for p in pts)<=1 and max(p.y for p in pts)>=0 and min(p.y for p in pts)<=1 and max(p.z for p in pts)>0:inview.append(o)
 sc.update({'view':view,'canonical_LOD0_districts':detail,'estimated_frustum_triangles_upper_bound_no_occlusion':sum(tri[o.data.name] for o in inview),'frustum_mesh_objects':len(inview),'camera_culling_method':'conservative projected AABB overlap, not occlusion, not engine profiler'});renders.append(sc)
for c in bpy.data.collections:c.hide_render=basecols.get(c.name,False)
images=[]
for im in bpy.data.images:
 if im.type!='IMAGE' or im.source not in ['FILE','GENERATED']:continue
 size=list(im.size);packed=im.packed_file
 images.append({'name':im.name,'size':size,'packed':bool(packed),'packed_bytes':packed.size if packed else 0,'estimated_RGBA8_bytes':size[0]*size[1]*4,'sha256':hashlib.sha256(packed.data).hexdigest() if packed else None})
uniq={x['sha256'] or x['name']:x for x in images}
perdistrict=[]
for p in PLAN['parcels']:
 c=bpy.data.collections[p['id']+'_'+p['zone']];oo=[o for o in vis(c) if o.type=='MESH'];perdistrict.append({'id':p['id'],'zone':p['zone'],'buildings':len(p['building_ids']),'default_render_enabled_triangles':sum(tri[o.data.name] for o in oo),'mesh_objects':len(oo)})
# Opening contract is geometry-authored, source/mesh-level verification rather than engine traversal.
entry=[x for x in M['buildings'] if x['visible_closed_door_count']>0]
R={'schema':'sunward.native-town-reopen-audit.v1','status':'native reopened and measured; no engine/runtime claim','blend_file':str(Path(bpy.data.filepath).name),'file_bytes':os.path.getsize(bpy.data.filepath),'total_scene_objects':len(S.objects),'building_count':len(M['buildings']),'district_count':len(PLAN['parcels']),'recipe_count':len(set(x['recipe'] for x in M['buildings'])),'structural_signature_count':len(set(x['structural_signature'] for x in M['buildings'])),'building_with_visible_door_count':len(entry),'door_instances':sum(x['visible_closed_door_count'] for x in M['buildings']),'full_detail_buildings':sum(x['LOD0_canonical_available'] for x in M['buildings']),'metres':S.unit_settings.scale_length,'ground_extent_m':[400,400],'default_render_enabled_set':baseline,'render_view_sets':renders,'per_district':perdistrict,'textures':{'image_datablocks':len(images),'unique_packed_content_count':len(uniq),'all_file_images_packed':all(x['packed'] for x in images),'unique_RGBA8_estimate_bytes':sum(x['estimated_RGBA8_bytes'] for x in uniq.values()),'unique_packed_bytes':sum(x['packed_bytes'] for x in uniq.values()),'RGBA8_all_image_datablocks_estimate_bytes':sum(x['estimated_RGBA8_bytes'] for x in images),'packed_bytes_all_datablocks':sum(x['packed_bytes'] for x in images),'allocation_note':'Unique-content estimate assumes explicit content deduplication. Current authoring retains separate same-content datablocks; engines need not deduplicate them.','images':images},'limits':['Raw mesh and RGBA8 numbers are allocation estimates, exclude Blender overhead, BVH, GPU alignment, mipmaps and engine upload behavior. UV seams, hard normals, tangents and per-corner attributes may split source vertices into additional GPU buffers.','LOD0 bays exist only in selected 26 buildings across four review districts. All 128 have true-thickness LOD1 exterior walls and actual apertures.','LOD2 is a hidden silhouette tier for far views, not near Form inspection. No HLOD streaming implementation or real-time performance test.','Closed visible doors do not imply usable interiors. Vehicles and street props are static.','Parametric building structure, roofs and signage do not increment the 72 independent asset-library count.']}
R['all_scene_mesh_objects']=sum(o.type=='MESH' for o in S.objects);R['all_scene_unique_meshes']=len({o.data.name for o in S.objects if o.type=='MESH'});R['all_scene_materials']=len({sl.material.name for o in S.objects if o.type=='MESH' for sl in o.material_slots if sl.material});R['material_compatibility']={'procedural_node_materials': [m.name for m in bpy.data.materials if m.use_nodes and any(n.type in ['MIX_RGB','TEX_NOISE','TEX_VORONOI','VALTORGB'] for n in m.node_tree.nodes)],'note':'Scene material node presence check, no exchange roundtrip certification'};
json.dump(R,open(ROOT/'evidence/native_reopen_audit.json','w'),indent=2,ensure_ascii=False);print(json.dumps({k:R[k] for k in ['file_bytes','building_count','district_count','recipe_count','structural_signature_count','door_instances','default_render_enabled_set']},indent=2));print('NATIVE_AUDIT_DONE')
