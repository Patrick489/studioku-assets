from pathlib import Path
import json,shutil,hashlib
R=Path(__file__).resolve().parents[1];PROJECT=R.parents[1];P=R/'portable_exchange';O=PROJECT/'production/town_exchange_delivery';D=R/'metadata_delivery/Sunward_Town';D.mkdir(parents=True,exist_ok=True)
def copy(src,dest):
 q=D/dest;q.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,q)
def tree(src,dest):
 for f in Path(src).rglob('*'):
  if f.is_file() and '__pycache__' not in f.parts:copy(f,Path(dest)/f.relative_to(src))
for n in ['export_manifest.json','portable_manifest.json','glb_files_manifest.json']:copy(P/n,n)
tree(P/'qa','qa/portable_glb');tree(P/'tools','source/portable_glb')
for n in ['roundtrip_validation.json','roundtrip_summary.json','source_material_semantics.json','README_ROUNDTRIP_QA.md','final_collision_roundtrip.log']:copy(R/'qa'/n,'qa/blender/'+n)
for n in ['portable_authoring.json','portable_native_parts.json','portable_native_loader.json','delivery_shared_texture_paths.json','portable_runtime_zip_reopen.json','portable_authoring_zip_reopen.json','portable_runtime_zip_reopen.log','portable_authoring_zip_reopen.log']:copy(R/'evidence'/n,'qa/native/'+n)
for n in ['independent_placement_audit.json','collision_normals.json','collision_semantic_correction.json','serialized_precision_cleanup.json','export_statistics.json','godot_character_sample_routes.json','matched_render_pair.json','approved_masterplan.json']:copy(R/'evidence'/n,'qa/exchange/'+n)
copy(R/'manifest.json','qa/exchange/canonical_manifest.json');copy(O/'independent_data_package_check.json','qa/independent_data_package_check.json')
G=PROJECT/'production/godot_validation/delivery_evidence';tree(G/'town','qa/godot');copy(G/'town_independent_review.json','qa/town_independent_godot_review.json')
for f in (R/'source').glob('*.py'):
 if f.name not in ['build_linked_runtime_delivery.py','verify_linked_runtime_reopen.py','package_exchange.py']:copy(f,'source/exchange/'+f.name)
copy(PROJECT/'source/audit_town_glb_roundtrip.py','source/exchange/audit_town_glb_roundtrip.py');tree(PROJECT/'production/town/source','source/authoring')
for n in ['route_geometry_audit.json','EXTERIOR_ROUTE_QA.md','lod_district_contract.json','presentation_contract.json','native_mesh_integrity.json']:
 f=PROJECT/'production/town/evidence'/n
 if f.exists():copy(f,'qa/authoring/'+n)
for n in ['B2_runtime_before.png','B2_glb_reimport_after.png','B2_matched_roundtrip_comparison.png']:copy(R/'renders'/n,'renders/'+n)
for n in ['01_overview.png','07_street_walk.png']:copy(PROJECT/'production/town/renders'/n,'renders/'+n)
t=(P/'README.md').read_text().replace('portable_exchange 文件夹','Sunward_Town 文件夹').replace('portable_exchange folder','Sunward_Town folder').replace('见 qa/relocation_validation.json 与 qa/roundtrip_validation.json','见 qa/portable_glb/relocation_validation.json 与 qa/portable_glb/roundtrip_validation.json').replace('tools/ 中的脚本','source/portable_glb/ 中的脚本');(D/'GLB_EXCHANGE.md').write_text(t)
idx=json.load(open(O/'PACKAGE_INDEX.json'));idx['metadata_package_pending']=False;idx['metadata_package']={'filename':'Sunward_Town_Readme_QA_01_v01.zip','note':'The external complete PACKAGE_INDEX records this metadata ZIP hash without a circular self-hash.'};(D/'DATA_PACKAGE_INDEX.json').write_text(json.dumps(idx,indent=2))
files=[]
for z in idx['packages']:
 for path in z['paths']:
  f=P/path;files.append({'path':path,'bytes':f.stat().st_size,'sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'category':z['category'],'package':z['filename']})
(D/'DATA_FILES.json').write_text(json.dumps({'files':files,'count':len(files)},indent=2))
(D/'SOURCE_BASELINES.json').write_text(json.dumps({'original_packed_authoring_sha256':'df2838717f03d37259e5b98d56e8bd13e34f90c53577c1eb965e708266b4901a','monolithic_runtime_sha256':'411f79bb86d1decf4bf61e6cfad3fc71c4a902d43ac06e6f905487a7be1f155c','portable_export_manifest_sha256':hashlib.sha256((D/'export_manifest.json').read_bytes()).hexdigest(),'portable_authoring_sha256':json.load(open(R/'evidence/portable_authoring.json'))['portable_sha256'],'portable_runtime_loader_sha256':hashlib.sha256((P/'native_runtime/Sunward_Town_Open_Me.blend').read_bytes()).hexdigest(),'delivery':'Original authoring geometry/UV/transforms retained in external-texture editable copy. Final verified collision belongs to runtime and GLBs, not original authoring auxiliaries. Full runtime delivered as 54 relative editable district libraries plus main scene.'},indent=2))
print('METADATA_PREPARED',D,sum(f.stat().st_size for f in D.rglob('*') if f.is_file()),flush=True)
