from pathlib import Path
import bpy,json,struct,math
r=Path(__file__).resolve().parents[1];manifest=json.load(open(r/'exports/export_manifest.json'));report=[]
for row in manifest:
 p=r/row['path'];data=p.read_bytes();magic,version,total=struct.unpack_from('<4sII',data)
 assert magic==b'glTF' and version==2 and total==len(data)
 n,t=struct.unpack_from('<II',data,12);assert t==0x4e4f534a;doc=json.loads(data[20:20+n])
 assert doc['asset']['version']=='2.0'
 external=[im['uri'] for im in doc.get('images',[]) if 'uri' in im and not im['uri'].startswith('data:')]
 assert not external,external
 bpy.ops.wm.read_factory_settings(use_empty=True);bpy.ops.import_scene.gltf(filepath=str(p))
 obs=[o for o in bpy.context.scene.objects if o.type=='MESH'];pts=[];tri=0;uv_missing=[];badfaces=0
 for o in obs:
  me=o.data;me.calc_loop_triangles();tri+=len(me.loop_triangles);pts += [o.matrix_world@v.co for v in me.vertices]
  if not me.uv_layers:uv_missing.append(o.name)
  for face in me.loop_triangles:
   a,b,c=[me.vertices[i].co for i in face.vertices]
   if (b-a).cross(c-a).length<1e-12:badfaces+=1
 bounds=[[min(p[i] for p in pts) for i in range(3)],[max(p[i] for p in pts) for i in range(3)]]
 error=max(abs(bounds[k][i]-row['bounds_blender_zup'][k][i]) for k in range(2) for i in range(3))
 materials=[{'name':m.name,'images':[n.image.name for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image]} for m in bpy.data.materials if m.use_nodes]
 item={'id':row['id'],'level':row['level'],'file':row['path'],'reimported_meshes':len(obs),'triangles':tri,'source_triangles':row['evaluated_triangles'],'bounds_error_m':error,'zero_area_triangles':badfaces,'uv_missing':uv_missing,'embedded_image_count':len(doc.get('images',[])),'materials':materials,'pass':tri==row['evaluated_triangles'] and error<1e-4 and (not uv_missing or row['level']=='Collision') and badfaces==0}
 report.append(item)
(r/'exports/roundtrip_validation.json').write_text(json.dumps(report,indent=2));print('ROUNDTRIP',len(report),'PASS',sum(x['pass'] for x in report))
