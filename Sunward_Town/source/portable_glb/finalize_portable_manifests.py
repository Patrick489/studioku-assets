#!/usr/bin/env python3
"""Freeze GLB-only manifests after true import evidence is complete."""
from pathlib import Path
import datetime,hashlib,json,re
ROOT=Path(__file__).resolve().parents[1];CANON=ROOT.parent

def load(p):return json.loads(p.read_text())
def dump(p,d):p.write_text(json.dumps(d,indent=2,ensure_ascii=False)+'\n')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
m=load(ROOT/'portable_manifest.json');qa=load(ROOT/'qa/relocation_validation.json');full=load(ROOT/'qa/roundtrip_validation.json');canonical=load(CANON/'qa/roundtrip_validation.json')
assert qa['pass'] and full['pass'] and canonical['pass'];assert full['audited_file_count']==54
canon_rows={r['path']:r for r in load(CANON/'export_manifest.json')};portable_rows={r['path']:r for r in load(ROOT/'export_manifest.json')}
for f in m['files']:
 assert sha(ROOT/f['path'])==f['sha256']==portable_rows[f['path']]['sha256'];assert sha(CANON/f['path'])==f['canonical_sha256']==canon_rows[f['path']]['sha256']
 actual=next(x for x in full['results'] if x['source_manifest_row']['path']==f['path']);assert actual['sha256']==f['sha256'] and actual['pass']
 canon=next(x for x in canonical['results'] if x['source_manifest_row']['path']==f['path']);assert canon['sha256']==f['canonical_sha256'] and canon['pass']
 assert actual['glb_binary']==canon['glb_binary']
for f in m['textures']:assert sha(ROOT/f['path'])==f['sha256']
m['canonical_manifest_sha256']=sha(CANON/'export_manifest.json');m['canonical_roundtrip_report_sha256']=sha(CANON/'qa/roundtrip_validation.json');assert qa['canonical_baseline_sha256']==m['canonical_roundtrip_report_sha256']
m['blender_reimport_status']='passed_54_of_54_with_true_relocated_import_evidence';m['finalized_at_utc']=datetime.datetime.now(datetime.timezone.utc).isoformat()
m['qa']={'relocation_report':{'path':'qa/relocation_validation.json','sha256':sha(ROOT/'qa/relocation_validation.json')},'full_roundtrip_report':{'path':'qa/roundtrip_validation.json','sha256':sha(ROOT/'qa/roundtrip_validation.json')},'lossless_preservation_report':{'path':'qa/lossless_preservation.json','sha256':sha(ROOT/'qa/lossless_preservation.json')},'shared_png_integrity_report':{'path':'qa/shared_png_integrity.json','sha256':sha(ROOT/'qa/shared_png_integrity.json')},'source_scalar_comparisons_passed':sum(len(mat['scalar_checks']) for f in full['results'] for mat in f['source_material_fidelity']),'source_texture_role_comparisons_passed':sum(len(mat['texture_checks']) for f in full['results'] for mat in f['source_material_fidelity']),'source_uv_comparisons_passed':sum(len(f['source_uv_fidelity']) for f in full['results'])};dump(ROOT/'portable_manifest.json',m)
paths=[f for folder in ('glb','textures') for f in sorted((ROOT/folder).rglob('*')) if f.is_file()]+[ROOT/'export_manifest.json',ROOT/'portable_manifest.json']
dump(ROOT/'glb_files_manifest.json',{'schema':'sunward.portable-glb-file-inventory.v1','generated_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'54 GLBs, 30 shared PNGs and the two GLB manifests; excludes independently maintained native_* assets.','file_count':len(paths),'files':[{'path':str(f.relative_to(ROOT)),'file_bytes':f.stat().st_size,'sha256':sha(f)} for f in paths]})
readme=(ROOT/'README.md').read_text();readme=readme.replace('原始 canonical GLB、Blender 源文件与原始导出清单均未修改。','便携转换流程不改写 canonical GLB 或 Blender 源；本目录采用当前已完成审计的最终 canonical 基线。');readme=re.sub(r'保留 [0-9,]+ 个非图像 bufferView',f"保留 {sum(x['geometry_segment_count'] for x in m['files']):,} 个非图像 bufferView",readme)
if 'WORLD collision 最终增量修订' not in readme:
 readme+='\n## WORLD collision 最终增量修订\n\ncanonical WORLD_Collision.glb 已移除两类纯视觉标线代理（1,600 个组件、19,200 三角），最终为 8 个 mesh / 127,036 三角；道路、步道、平台与坡板支撑保留。便携副本逐字节复制这个最终文件，SHA256 为 7d9df54206f5b65d323c8e31eba1ada86b0b5cc570973db17b97c3ab9aa50efb。该文件在搬移目录重新真实回导通过；另外 53 份 GLB 的 SHA256 未变，沿用本次早先实际回导证据。最终 54 / 54 通过。\n'
(ROOT/'README.md').write_text(readme)
print(json.dumps({'passed':54,'converted':m['converted_file_count'],'byte_copies':m['byte_identical_file_count'],'images':m['external_unique_image_count'],'geometry_segments':sum(x['geometry_segment_count'] for x in m['files']),'portable_manifest_sha256':sha(ROOT/'portable_manifest.json'),'export_manifest_sha256':sha(ROOT/'export_manifest.json'),'inventory_sha256':sha(ROOT/'glb_files_manifest.json')},indent=2))
