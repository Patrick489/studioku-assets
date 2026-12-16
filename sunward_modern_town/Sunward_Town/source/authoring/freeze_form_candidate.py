"""Freeze the editable native scene for unified human Form review, no exchange export."""
import bpy,json,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];S=bpy.context.scene
lamp=bpy.data.objects['street_lamp_A1'];old=list(lamp.location);lamp.location.x-=5
repair=json.load(open(ROOT/'evidence/route_geometry_repairs.json'));repair['relocations_and_support_rearrangements'].append({'object':lamp.name,'reason':'v08 actual triangle audit detected lamp base in relocated A1 bus waiting band','before':old,'after':list(lamp.location)});json.dump(repair,open(ROOT/'evidence/route_geometry_repairs.json','w'),indent=2)
refresh=json.load(open(ROOT/'evidence/final_source_crossing_refresh.json'));refresh['maximum_crossing_to_sidewalk_level_change_m']=refresh.pop('maximum_walking_surface_level_change_m');refresh['entry_apron_step_m']=.085;refresh['note']='Intersection connection height only. Entrance aprons include an 8.5cm step. Parameterized scene infrastructure; no regulatory accessibility or engine navigation validation.';json.dump(refresh,open(ROOT/'evidence/final_source_crossing_refresh.json','w'),indent=2)
S.camera=bpy.data.objects['01_overview'];S.render.resolution_x=1800;S.render.resolution_y=1400;S.render.resolution_percentage=100;S.cycles.samples=64;S.cycles.use_denoising=False;S.render.threads_mode='FIXED';S.render.threads=2
S['route_revision']='See matching evidence/route_geometry_audit.json. Native triangle sweep, not engine or legal accessibility certification.'
S['delivery_state']='Editable native Form candidate; human model Form review pending; no GLB or runtime batching.'
for path in sorted((ROOT/'source').glob('*.py')):
 tx=bpy.data.texts.get(path.name) or bpy.data.texts.new(path.name);tx.clear();tx.write(path.read_text())
for name,path in [('README_TOWN.md',ROOT/'README_TOWN.md'),('APPROVED_MASTERPLAN.json',ROOT.parent.parent/'evidence/large_town_plan_v1.json')]:
 tx=bpy.data.texts.get(name) or bpy.data.texts.new(name);tx.clear();tx.write(path.read_text())
for im in bpy.data.images:
 if im.source=='FILE' and not im.packed_file:im.pack()
bpy.context.view_layer.update();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_400m_Town_Form_Candidate_v01.blend'),compress=True);print('FROZEN_NATIVE_CANDIDATE',len(S.objects),flush=True)
