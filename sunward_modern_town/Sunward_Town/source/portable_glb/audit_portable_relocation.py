"""Run canonical full actual-import audit with strictly scoped external images.
No new renders, no canonical file edits, and no cached import results.
"""
from pathlib import Path
import datetime,hashlib,importlib.util,json,sys,urllib.parse
import bpy
PROJECT=Path(__file__).resolve().parents[4]
PORTABLE=PROJECT/'evidence/portable_relocation_validation_20261019/portable_exchange'
CANON=PROJECT/'runtime/town_glb_v01'
ORIGINAL_SCRIPT=PROJECT/'source/audit_town_glb_roundtrip.py'
spec=importlib.util.spec_from_file_location('canonical_roundtrip',str(ORIGINAL_SCRIPT))
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
original_load=audit.load_glb;original_image=audit.image_payload;original_roundtrip=audit.roundtrip
active_path=None
uri_checks=[]
def load_portable(path):
    global active_path
    active_path=path.resolve();assert active_path.is_relative_to(PORTABLE)
    return original_load(path)
def image_payload(doc,binary,im):
    if 'bufferView' in im or im.get('uri','').startswith('data:'):return original_image(doc,binary,im)
    uri=im['uri'];parts=urllib.parse.urlsplit(uri)
    assert not parts.scheme and not parts.netloc and not parts.query and not parts.fragment
    assert '\\' not in uri and not Path(uri).is_absolute()
    p=(active_path.parent/urllib.parse.unquote(parts.path)).resolve()
    assert p.is_relative_to(PORTABLE/'textures') and p.is_file(),(active_path,uri)
    payload=p.read_bytes();assert hashlib.sha256(payload).hexdigest()==p.stem
    uri_checks.append({'glb':str(active_path.relative_to(PORTABLE)),'uri':uri,'resolved_path':str(p.relative_to(PORTABLE)),'sha256':hashlib.sha256(payload).hexdigest(),'resolved_inside_relocated_package':True})
    return payload
def roundtrip_no_duplicate_blend(row,path,output_dir,save_representative,source_semantics=None):
    return original_roundtrip(row,path,output_dir,False,source_semantics)
audit.load_glb=load_portable;audit.image_payload=image_payload;audit.roundtrip=roundtrip_no_duplicate_blend
sys.argv=['audit_portable_relocation.py','--','--manifest',str(PORTABLE/'export_manifest.json')]
audit.main()
report_path=PORTABLE/'qa/roundtrip_validation.json';report=json.loads(report_path.read_text())
baseline=json.loads((CANON/'qa/roundtrip_validation.json').read_text());base_by_name={x['source_manifest_row']['path']:x for x in baseline['results']}
def actual_fingerprint(item):
    actual=item['actual_blender_reimport']
    keys=('mesh_objects','unique_meshes','triangles_expanded','vertices_expanded_seam_split_not_source','unique_mesh_vertices_seam_split_not_source','bounds_blender_zup','missing_uv','zero_area_triangles','nonfinite')
    return {k:actual[k] for k in keys}
def mats(item):
    return sorted([{'name':x['name'],'use_nodes':x['use_nodes'],'principled':x['principled'],'image_sha256':x['image_sha256']} for x in item['actual_blender_reimport']['materials']],key=lambda x:x['name'])
def images(item):
    keys=('size','channels','color_space','pixel_sha256','channel_sha256','packed','sha256','has_data')
    return sorted([{k:x[k] for k in keys} for x in item['actual_blender_reimport']['images']],key=lambda x:(x['sha256'],x['color_space']))
checks=[]
for item in report['results']:
    name=item['source_manifest_row']['path'];base=base_by_name[name]
    compare={'path':name,'pass':item['pass'],'fresh_actual_blender_import':not item.get('verified_unchanged_since_prior_audit',False),'binary_geometry_material_images_identical':item['glb_binary']==base['glb_binary'],'actual_geometry_bounds_identical':actual_fingerprint(item)==actual_fingerprint(base),'actual_material_pbr_ior_and_texture_bindings_identical':mats(item)==mats(base),'actual_decoded_images_identical':images(item)==images(base),'source_scalar_checks_pass':all(x['pass'] for m in item['source_material_fidelity'] for x in m['scalar_checks']),'source_texture_checks_pass':all(x['pass'] for m in item['source_material_fidelity'] for x in m['texture_checks']),'source_uv_checks_pass':all(x['pass'] for x in item['source_uv_fidelity'])}
    compare['pass']=all(v for k,v in compare.items() if isinstance(v,bool));checks.append(compare)
    print('PORTABLE_BASELINE_COMPARE',name,compare['pass'],flush=True)
summary={'schema':'sunward.portable-relocated-blender-audit.v1','generated_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'blender_version':bpy.app.version_string,'pass':report['pass'] and all(x['pass'] for x in checks),'actual_imported_file_count':len(report['results']),'fresh_import_count':sum(x['fresh_actual_blender_import'] for x in checks),'passed_file_count':sum(x['pass'] for x in checks),'failed_file_count':sum(not x['pass'] for x in checks),'relocated_package':str(PORTABLE.relative_to(PROJECT)),'external_image_uri_resolutions':len(uri_checks),'all_image_uris_resolve_inside_relocated_package':all(x['resolved_inside_relocated_package'] for x in uri_checks),'canonical_baseline_sha256':hashlib.sha256((CANON/'qa/roundtrip_validation.json').read_bytes()).hexdigest(),'canonical_validator_sha256':hashlib.sha256(ORIGINAL_SCRIPT.read_bytes()).hexdigest(),'portable_wrapper_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'rendered_new_images':False,'checks':checks,'uri_checks':uri_checks}
(PORTABLE/'qa/relocation_validation.json').write_text(json.dumps(summary,indent=2)+'\n')
print('PORTABLE_RELOCATION_FINISHED',json.dumps({k:v for k,v in summary.items() if k not in ('checks','uri_checks')}),flush=True)
if not summary['pass']:raise SystemExit(2)
