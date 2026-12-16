import bpy,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];PROJECT=ROOT.parents[1];OUT=ROOT/'portable_exchange';N=OUT/'native_runtime';R=json.load(open(ROOT/'evidence/portable_native_parts.json'));M=json.load(open(ROOT/'manifest.json'))
bpy.ops.wm.read_factory_settings(use_empty=True);S=bpy.context.scene;S.name='SUNWARD_PORTABLE_RUNTIME';S.unit_settings.system='METRIC';S.unit_settings.scale_length=1.
for part in R['parts']:
 with bpy.data.libraries.load(str(OUT/part['path']),link=True) as (a,b):b.collections=[part['collection']]
 c=b.collections[0];S.collection.children.link(c);S.view_layers[0].layer_collection.children[c.name].exclude=not part['default']
# Only camera, light and world are copied from editable authoring, without geometry.
AUTHOR=PROJECT/'production/town/Sunward_400m_Town_Form_Candidate_v01.blend'
with bpy.data.libraries.load(str(AUTHOR),link=False) as (a,b):b.objects=['Sun','01_overview'];b.worlds=[a.worlds[0]]
for o in b.objects:S.collection.objects.link(o)
S.camera=next(o for o in b.objects if o.type=='CAMERA');S.world=b.worlds[0]
S.render.engine='CYCLES';S.cycles.use_denoising=False;S.cycles.samples=20;S.render.threads_mode='FIXED';S.render.threads=2;S.view_settings.view_transform='AgX';S.view_settings.look='AgX - Medium High Contrast';S['FULL_RUNTIME_SHA256']=R['full_runtime_sha256'];S['LOD_RULE']=M['lod_activation'];S['EDITING']='Open per-district/LOD scenes under districts/. Keep native_textures in the delivered root. Main scene uses linked libraries and local layer exclusions.'
bpy.data.orphans_purge(do_local_ids=True,do_linked_ids=True,do_recursive=True)
# Appending local camera/light can leave an unused source-library record.
for lib in list(bpy.data.libraries):
 if 'Form_Candidate' in lib.filepath:
  users=[d.name for ids in [bpy.data.objects,bpy.data.meshes,bpy.data.materials,bpy.data.images,bpy.data.cameras,bpy.data.lights,bpy.data.worlds,bpy.data.collections,bpy.data.node_groups] for d in ids if d.library==lib]
  assert not users,('Unexpected authoring-linked IDs',users)
  bpy.data.batch_remove(ids=[lib])
main=N/'Sunward_Town_Open_Me.blend';bpy.ops.wm.save_as_mainfile(filepath=str(main),compress=True);bpy.ops.file.make_paths_relative();bpy.ops.wm.save_as_mainfile(filepath=str(main),compress=True)
missing=[{'type':type(d).__name__,'name':d.name} for ids in [bpy.data.materials,bpy.data.meshes,bpy.data.images,bpy.data.objects] for d in ids if d.is_missing]
rep={'main':str(main.relative_to(OUT)),'bytes':main.stat().st_size,'sha256':hashlib.sha256(main.read_bytes()).hexdigest(),'missing_datablocks_in_build':missing,'libraries':[{'path':l.filepath,'parent':l.parent.filepath if l.parent else None} for l in bpy.data.libraries]};(ROOT/'evidence/portable_native_loader.json').write_text(json.dumps(rep,indent=2));print('PORTABLE_LOADER_CREATED',len(bpy.data.libraries),len(bpy.data.materials),'MISSING',len(missing),flush=True);assert not missing
