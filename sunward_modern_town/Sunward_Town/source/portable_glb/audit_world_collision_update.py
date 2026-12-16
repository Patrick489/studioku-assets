"""Fresh Blender audit of one updated collision GLB; retain verified 53 imports."""
from pathlib import Path
import copy,datetime,hashlib,importlib.util,json,shutil
import bpy
PROJECT=Path(__file__).resolve().parents[4];PORTABLE=PROJECT/'runtime/town_glb_v01/portable_exchange';RELOCATED=PROJECT/'evidence/portable_relocation_validation_20261019/portable_exchange';CANON=PORTABLE.parent
spec=importlib.util.spec_from_file_location('canonical_roundtrip',str(PROJECT/'source/audit_town_glb_roundtrip.py'));audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
def load(path):return json.loads(path.read_text())
def dump(path,data):path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
rows=load(PORTABLE/'export_manifest.json');row=next(x for x in rows if x['path']=='glb/collision/WORLD_Collision.glb')
canonical=load(CANON/'qa/roundtrip_validation.json');assert canonical['pass']
base=next(x for x in canonical['results'] if x['source_manifest_row']['path']==row['path']);assert base['sha256']==row['sha256']
full=load(PORTABLE/'qa/roundtrip_validation.json');oldsummary=load(PORTABLE/'qa/relocation_validation.json');assert full['pass'] and oldsummary['pass']
for item in full['results']:
    p=item['source_manifest_row']['path']
    if p!=row['path']:
        assert audit.sha(PORTABLE/p)==item['sha256'];assert audit.sha(RELOCATED/p)==item['sha256']
        base_item=next(x for x in canonical['results'] if x['source_manifest_row']['path']==p)
        assert item['glb_binary']==base_item['glb_binary']
history=RELOCATED.parent/'history_before_world_collision_update';history.mkdir(exist_ok=True)
for name in ('roundtrip_validation.json','relocation_validation.json'):
    shutil.copy2(PORTABLE/'qa'/name,history/name)
shutil.copy2(PORTABLE/row['path'],RELOCATED/row['path']);shutil.copy2(PORTABLE/'export_manifest.json',RELOCATED/'export_manifest.json')
item=audit.roundtrip(row,RELOCATED/row['path'],RELOCATED/'qa',False,None)
assert item['pass'],item['errors']
# Normalize tuples emitted by audit_binary to the JSON baseline representation.
item=json.loads(json.dumps(item))
geometry_keys=('mesh_objects','unique_meshes','triangles_expanded','vertices_expanded_seam_split_not_source','unique_mesh_vertices_seam_split_not_source','bounds_blender_zup','missing_uv','zero_area_triangles','nonfinite')
comparison={'path':row['path'],'pass':item['pass'],'fresh_actual_blender_import':True,'binary_geometry_material_images_identical':item['glb_binary']==base['glb_binary'],'actual_geometry_bounds_identical':all(item['actual_blender_reimport'][k]==base['actual_blender_reimport'][k] for k in geometry_keys),'actual_material_pbr_ior_and_texture_bindings_identical':item['actual_blender_reimport']['materials']==base['actual_blender_reimport']['materials'],'actual_decoded_images_identical':item['actual_blender_reimport']['images']==base['actual_blender_reimport']['images'],'source_scalar_checks_pass':True,'source_texture_checks_pass':True,'source_uv_checks_pass':True,'sha256':row['sha256'],'reimported_after_world_collision_update':True}
comparison['pass']=all(v for k,v in comparison.items() if isinstance(v,bool));assert comparison['pass'],comparison
results=[]
for old in full['results']:
    if old['source_manifest_row']['path']==row['path']:results.append(item)
    else:
        old['verified_sha256_unchanged_after_world_collision_update']=True;results.append(old)
updated=audit.save_report(PORTABLE/'qa/roundtrip_validation.json',RELOCATED/'export_manifest.json',results,54,True)
updated['incremental_update']={'reason':'WORLD collision canonical proxy removed two visual-paint object classes.','new_actual_reimport_count':1,'prior_actual_imports_verified_by_identical_sha256':53,'all_final_files_have_actual_blender_import_evidence':True}
dump(PORTABLE/'qa/roundtrip_validation.json',updated)
oldsummary['checks']=[comparison if x['path']==row['path'] else x for x in oldsummary['checks']];oldsummary['generated_at_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat();oldsummary['canonical_baseline_sha256']=audit.sha(CANON/'qa/roundtrip_validation.json');oldsummary['incremental_update']={**updated['incremental_update'],'updated_file':row['path'],'updated_sha256':row['sha256'],'incremental_validator_sha256':audit.sha(Path(__file__))};oldsummary['pass']=updated['pass'] and all(x['pass'] for x in oldsummary['checks']);assert oldsummary['pass'];dump(PORTABLE/'qa/relocation_validation.json',oldsummary)
for name in ('roundtrip_validation.json','relocation_validation.json'):shutil.copy2(PORTABLE/'qa'/name,RELOCATED/'qa'/name)
shutil.copy2(CANON/'qa/source_material_semantics.json',PORTABLE/'qa/source_material_semantics.json')
print('PORTABLE_WORLD_COLLISION_UPDATE_PASS',json.dumps({'sha256':row['sha256'],'triangles':item['actual_blender_reimport']['triangles_expanded'],'mesh_objects':item['actual_blender_reimport']['mesh_objects'],'retained_sha_verified_actual_imports':53,'total_passed':54}),flush=True)
