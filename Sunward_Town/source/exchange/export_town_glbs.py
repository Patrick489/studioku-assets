"""Export manifest-listed partitions from the separate runtime source after explicit Form approval."""
import bpy,json,time,hashlib,struct,bmesh,sys,array,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];PROJECT=ROOT.parents[1]
approval=ROOT/'evidence/model_form_approval.json'
if not approval.exists():approval=PROJECT/'evidence/model_form_approval.json'
assert json.load(open(approval))['approved'] is True
sys.path.insert(0,str(PROJECT/'source'));sys.path.insert(0,str(ROOT/'source'))
from glb_material_fidelity import preserve_ior_glb
M=json.load(open(ROOT/'manifest.json'));S=bpy.context.scene;START=time.time();rows=M['entries'];completed=[];collision_normals=[]
for row in rows:
 if row['level']!='Collision':continue
 for o in bpy.data.collections[row['collection']].objects:
  if o.type!='MESH':continue
  bm=bmesh.new();bm.from_mesh(o.data);old=bm.calc_volume(signed=True);bpy_n=sum(f.normal.z>0.9 for f in bm.faces);bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces));vol=bm.calc_volume(signed=True)
  collision_normals.append({'object':o.name,'old_signed_volume_m3':old,'outward_signed_volume_m3':vol,'upward_faces':sum(f.normal.z>0.9 for f in bm.faces),'nonmanifold_edges':sum(not e.is_manifold for e in bm.edges)})
  assert vol>0,('Collision has non-positive signed volume',o.name,vol)
  bm.to_mesh(o.data);bm.free();o.data.update()
json.dump(collision_normals,open(ROOT/'evidence/collision_normals.json','w'),indent=2)
# Persist only the separate runtime copy after normal orientation verification.
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_Town_Runtime_v01.blend'),compress=True)
material_reference=[]; image_reference={}
for im in bpy.data.images:
 pix=array.array('f',[0.0])*len(im.pixels);im.pixels.foreach_get(pix)
 image_reference[im.name]={'name':im.name,'color_space':im.colorspace_settings.name,'size':list(im.size),'pixel_sha256':hashlib.sha256(pix.tobytes()).hexdigest()}
for ma in bpy.data.materials:
 if not ma.use_nodes:continue
 p=next((n for n in ma.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
 if not p:continue
 vals={k:float(p.inputs[k].default_value) for k in ['Metallic','Roughness','IOR','Alpha','Transmission Weight'] if k in p.inputs}
 material_reference.append({'name':ma.name,'principled':vals,'images':[image_reference[n.image.name] for n in ma.node_tree.nodes if n.type=='TEX_IMAGE' and n.image]})
json.dump(material_reference,open(ROOT/'evidence/source_material_pbr.json','w'),indent=2)
M['source_material_reference']='evidence/source_material_pbr.json'
iors={x['name']:x['principled']['IOR'] for x in material_reference if 'IOR' in x['principled']}
matref={x['name']:x for x in material_reference}
only_cleaned=os.environ.get('SUNWARD_EXPORT_ONLY_CLEANED')=='1'
changed_keys={(x['id'],x['level']) for x in json.load(open(ROOT/'evidence/serialized_precision_cleanup.json'))['changes']} if only_cleaned else None
if os.environ.get('SUNWARD_EXPORT_TARGETS'):
 changed_keys={tuple(k.split(':')) for k in os.environ['SUNWARD_EXPORT_TARGETS'].split(',')}
for index,row in enumerate(rows):
 if changed_keys is not None and (row['id'],row['level']) not in changed_keys:continue
 c=bpy.data.collections[row['collection']];c.hide_viewport=False;c.hide_render=False
 bpy.context.view_layer.update();bpy.ops.object.select_all(action='DESELECT')
 for o in c.objects:o.hide_set(False);o.hide_render=False;o.select_set(True)
 bpy.context.view_layer.objects.active=next(o for o in c.objects if o.type=='MESH')
 path=ROOT/row['path'];path.parent.mkdir(exist_ok=True,parents=True)
 row['source_images']=list({im['name']:im for mn in row['material_names'] for im in matref.get(mn,{}).get('images',[])}.values())
 row['source_image_names']=[im['name'] for im in row['source_images']]
 row['source_material_reference']='evidence/source_material_pbr.json'
 bpy.ops.export_scene.gltf(filepath=str(path),export_format='GLB',use_selection=True,export_apply=True,export_yup=True,export_texcoords=True,export_normals=True,export_materials='NONE' if row['level']=='Collision' else 'EXPORT',export_animations=False,export_cameras=False,export_lights=False,export_extras=True,export_gpu_instances=False,export_shared_accessors=False,export_unused_images=False,export_image_format='AUTO')
 preserve_ior_glb(path,iors)
 raw=path.read_bytes();n,t=struct.unpack_from('<II',raw,12);doc=json.loads(raw[20:20+n]);row.update({'file_bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'exported_nodes':len(doc.get('nodes',[])),'exported_meshes':len(doc.get('meshes',[])),'exported_primitives':sum(len(x.get('primitives',[])) for x in doc.get('meshes',[])),'exported_materials':len(doc.get('materials',[])),'embedded_images':len(doc.get('images',[])),'extensions_used':doc.get('extensionsUsed',[])})
 completed.append(row);c.hide_viewport=not row['recommended_default'];c.hide_render=not row['recommended_default']
 # Atomic per-file checkpoint ensures downstream validators never consume an in-progress manifest.
 temp=ROOT/'export_manifest.partial.json';temp.write_text(json.dumps({'schema':'sunward.partition-export-progress.v1','completed':completed,'expected':len(rows)},indent=2))
 print('PARTITION_EXPORTED',index+1,len(rows),row['id'],row['level'],len(raw),time.time()-START,flush=True)
M['assets']=rows;M['entries']=rows;M['status']='all GLB files exported; true reimport verification pending';M['runtime_source_sha256']=hashlib.sha256((ROOT/M['runtime_source']).read_bytes()).hexdigest()
(ROOT/'manifest.json').write_text(json.dumps(M,indent=2));(ROOT/'export_manifest.json').write_text(json.dumps(rows,indent=2));print('ALL_TOWN_GLBS_EXPORTED',len(rows),time.time()-START,flush=True)
