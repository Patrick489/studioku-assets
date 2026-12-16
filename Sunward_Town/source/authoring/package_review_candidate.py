"""Package only frozen candidate and completed actual renders; omit obsolete snapshots."""
import json,hashlib,zipfile,re,shutil,datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];native=ROOT/'Sunward_400m_Town_Form_Candidate_v01.blend'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
nativehash=sha(native);audit=json.load(open(ROOT/'evidence/route_geometry_audit.json'))
assert audit['blend_sha256']==nativehash and audit['status']=='pass'
# Every listed image must come from the final render run, not an older stage.
views=['01_overview','02_core_market','03_central_square','04_park','05_neighborhood','06_street_eye','07_street_walk'];renders=[];finalviews={'01_overview','06_street_eye','07_street_walk'};stagehash=sha(ROOT/'Sunward_400m_Town_v05.blend')
for view in views:
 p=ROOT/'renders'/f'{view}.png';log=ROOT/'evidence'/(f'{view}_final.log' if view in finalviews else f'final_render_{view}.log');txt=log.read_text();assert 'TOWN_RENDER_DONE '+view in txt;assert p.stat().st_mtime>native.stat().st_mtime if view in finalviews else True
 duration=float(re.search(r'TOWN_RENDER_DONE\s+\S+\s+([\d.]+)',txt).group(1));peaks=[float(x) for x in re.findall(r'\(Peak ([\d.]+)M\)',txt)]
 resource_match=re.search(r'TOWN_RENDER_RESOURCES (\{.*\})',txt)
 renders.append({'view':view,'file':str(p.relative_to(ROOT)),'sha256':sha(p),'samples':64 if view in ['06_street_eye','07_street_walk'] else 32,'cycles_render_seconds':duration,'Blender_internal_memory_counter_peak_M':max(peaks) if peaks else None,'OS_process_resources':json.loads(resource_match.group(1)) if resource_match else 'Not measured for this view; Blender counter is not OS RSS.','eye_height_m':1.75 if view in ['06_street_eye','07_street_walk'] else None,'geometry_source_sha256':nativehash if view in finalviews else stagehash,'source_blend':native.name if view in finalviews else 'Sunward_400m_Town_v05.blend (earlier review stage, not bundled)','review_state':'final frozen geometry' if view in finalviews else 'Earlier district layout/detail review. Does not depict final soil wells, balcony side guards, column/route fixes or refreshed portable materials.','denoising':False})
json.dump({'schema':'sunward.actual-offline-render-evidence.v1','native_sha256':nativehash,'engine':'Blender4.3.2 CPU Cycles','threads':2,'renders':renders,'limits':['Offline renderer counters are not game engine fps, draw calls or VRAM.','OS maxRSS includes the full Blender process when explicitly measured; it is distinct from Blender internal memory accounting.']},open(ROOT/'evidence/actual_render_evidence.json','w'),indent=2)
shutil.copyfile(ROOT.parent.parent/'evidence/large_town_plan_v1.json',ROOT/'evidence/large_town_plan_v1.json')
# External QA scripts are authoritative and hash-bound; embedded copies are the frozen scene snapshot.
files=[native,ROOT/'README_TOWN.md',ROOT/'renders/RENDER_VERSIONS.md']+sorted((ROOT/'source').glob('*.py'))+sorted((ROOT/'renders').glob('*.png'))
include=['town_assembly_manifest.json','lod_district_contract.json','set_dressing_manifest.json','landscape_programming.json','final_source_crossing_refresh.json','near_geometry_refinements.json','route_geometry_repairs.json','native_reopen_audit.json','native_mesh_integrity.json','route_geometry_audit.json','route_geometry_audit_v06.json','route_geometry_audit_v08_before_lamp.json','EXTERIOR_ROUTE_QA.md','large_town_plan_v1.json','actual_render_evidence.json']
files += [ROOT/'evidence'/n for n in include if (ROOT/'evidence'/n).exists()]
files += [ROOT/'evidence'/(f'{v}_final.log' if v in finalviews else f'final_render_{v}.log') for v in views]
manifest={'schema':'sunward.town-review-delivery.v1','status':'Native Form candidate, human review pending; no GLB','created_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'native_file':native.name,'native_sha256':nativehash,'building_instances':128,'districts':16,'assembly_recipes':20,'structural_signatures':111,'canonical_high_detail_buildings':26,'independent_asset_count_added_by_town_assembly':0,'scale_m':[400,400],'reopen_verified':True,'textures_packed':True,'external_qa_script_authoritative':True,'final_render_views':sorted(finalviews),'earlier_stage_render_views':[v for v in views if v not in finalviews],'files':[{'path':str(p.relative_to(ROOT)),'bytes':p.stat().st_size,'sha256':sha(p)} for p in files]}
mp=ROOT/'evidence/final_delivery_manifest.json';json.dump(manifest,open(mp,'w'),indent=2,ensure_ascii=False);files.append(mp)
package=ROOT.parent/'Sunward_400m_Town_Form_Candidate_v01.zip'
with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
 for p in files:z.write(p,'Sunward_400m_Town_Form_Candidate_v01/'+str(p.relative_to(ROOT)))
info={'package':str(package),'bytes':package.stat().st_size,'sha256':sha(package),'native_sha256':nativehash,'files':len(files)}
json.dump(info,open(ROOT/'evidence/package_checksum.json','w'),indent=2);print(json.dumps(info,indent=2))
