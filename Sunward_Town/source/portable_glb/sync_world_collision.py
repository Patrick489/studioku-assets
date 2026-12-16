#!/usr/bin/env python3
"""Incrementally copy finalized canonical WORLD collision into portable variant.
Run only after canonical export_manifest and roundtrip baseline are finalized.
"""
from pathlib import Path
import copy,datetime,hashlib,importlib.util,json,shutil
ROOT=Path(__file__).resolve().parents[1];CANON=ROOT.parent
spec=importlib.util.spec_from_file_location('prepare',str(ROOT/'tools/prepare_portable_exchange.py'));prepare=importlib.util.module_from_spec(spec);spec.loader.exec_module(prepare)

def load(path):return json.loads(path.read_text())
def dump(path,data):path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')
def main():
    manifest=load(CANON/'export_manifest.json');row=next(x for x in manifest if x['path']=='glb/collision/WORLD_Collision.glb')
    m=load(ROOT/'portable_manifest.json');old=next(x for x in m['files'] if x['path']==row['path'])
    for x in m['files']:
        if x['path']!=row['path']:assert prepare.sha((CANON/x['path']).read_bytes())==x['canonical_sha256'],('Unexpected other canonical change',x['path'])
    data=(CANON/row['path']).read_bytes();assert prepare.sha(data)==row['sha256'];doc,bin=prepare.parse(data);assert not doc.get('images') and not doc.get('materials')
    shutil.copy2(CANON/row['path'],ROOT/row['path']);proof=[]
    for i,bv,payload in prepare.segments(doc,bin):
        proof.append({'canonical_bufferView':i,'portable_bufferView':i,'canonical_byteOffset':bv.get('byteOffset',0),'portable_byteOffset':bv.get('byteOffset',0),'byteLength':len(payload),'canonical_sha256':prepare.sha(payload),'portable_sha256':prepare.sha(payload),'byte_identical':True})
    size=prepare.zip_size(data,'portable_exchange/'+row['path']);assert size<prepare.LIMIT
    new={**old,'canonical_bytes':len(data),'canonical_sha256':row['sha256'],'file_bytes':len(data),'sha256':row['sha256'],'canonical_single_file_zip_deflate_6_bytes':size,'single_file_zip_deflate_6_bytes':size,'geometry_segment_count':len(proof),'ordered_geometry_segment_hash_sha256':prepare.sha(b''.join(bytes.fromhex(x['canonical_sha256']) for x in proof)),'geometry_segments':proof,'canonical_file_unchanged':True}
    m['files']=[new if x['path']==row['path'] else x for x in m['files']];m['canonical_glb_bytes']=sum(x['canonical_bytes'] for x in m['files']);m['portable_glb_bytes']=sum(x['file_bytes'] for x in m['files']);m['canonical_manifest_sha256']=prepare.sha((CANON/'export_manifest.json').read_bytes());m['canonical_roundtrip_report_sha256']=prepare.sha((CANON/'qa/roundtrip_validation.json').read_bytes());m['blender_reimport_status']='pending_world_collision_incremental_reimport';m['world_collision_update']={'generated_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'previous_sha256':old['sha256'],'current_sha256':row['sha256'],'reason':'Canonical collision correction: remove visual road-paint and raised-zebra marking meshes from collision proxy; retain support geometry.','other_53_glbs_unchanged':True}
    dump(ROOT/'portable_manifest.json',m)
    rows=load(ROOT/'export_manifest.json');newrow={**copy.deepcopy(row),'embedded_images':0,'external_images':0,'portable_storage_mode':'canonical_byte_copy','canonical_sha256':row['sha256'],'image_dependencies':[]};rows=[newrow if x['path']==row['path'] else x for x in rows];dump(ROOT/'export_manifest.json',rows)
    lp=load(ROOT/'qa/lossless_preservation.json');lp['files']=[{k:v for k,v in new.items() if k!='image_dependencies'} if x['path']==row['path'] else x for x in lp['files']];dump(ROOT/'qa/lossless_preservation.json',lp)
    cm=load(ROOT/'qa/canonical_zip_measurements.json');cm['files']=[prepare.first_measure(row) if x['path']==row['path'] else x for x in cm['files']];dump(ROOT/'qa/canonical_zip_measurements.json',cm)
    print(json.dumps({'file':row['path'],'sha256':row['sha256'],'file_bytes':len(data),'zip_bytes':size,'triangles':row['evaluated_triangles'],'mesh_objects':row['mesh_objects'],'geometry_segment_count':len(proof)},indent=2))
if __name__=='__main__':main()
