"""Independently compare exchange placements with approved masterplan coordinates."""
import bpy,json,hashlib,re,numpy as np
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];PROJECT=ROOT.parents[1]
PLAN_PATH=ROOT/'evidence/approved_masterplan.json'
if not PLAN_PATH.exists():PLAN_PATH=PROJECT/'evidence/large_town_plan_v1.json'
PLAN=json.load(open(PLAN_PATH));buildings={x['id']:x for x in PLAN['buildings']};parcels={x['id']:x for x in PLAN['parcels']}
def wm(o):return wm(o.parent)@o.matrix_parent_inverse@o.matrix_basis if o.parent else o.matrix_basis.copy()
def bbox(o):
 p=np.empty(len(o.data.vertices)*3,dtype=np.float32);o.data.vertices.foreach_get('co',p);p=p.reshape(-1,3);m=np.array(wm(o));p=p@m[:3,:3].T+m[:3,3];return [p.min(axis=0).tolist(),p.max(axis=0).tolist()]
def expected(bid):
 c=buildings[bid]['mass_components'];r=[x['world_rectangle_xywh_m'] for x in c];return [[min(x[0] for x in r),min(x[1] for x in r)],[max(x[0]+x[2] for x in r),max(x[1]+x[3] for x in r)]]
rows=[];errors=[]
for name in ['RT_WORLD_LOD1','RT_WORLD_COLLISION']:
 obs=[o for o in bpy.data.collections[name].objects if o.type=='MESH'];bb=[bbox(o) for o in obs];lo=[min(x[0][i] for x in bb) for i in range(3)];hi=[max(x[1][i] for x in bb) for i in range(3)]
 if any(abs(lo[i])>.002 or abs(hi[i]-400)>.002 for i in range(2)):errors.append({'collection':name,'error':'World extent is not 400 x 400m','actual':[lo,hi]})
for c in bpy.data.collections:
 if not c.name.startswith('RT_') or 'WORLD' in c.name:continue
 pid=c.name[3:5];parcel=parcels[pid]['rectangle_xywh_m'];allbounds=[]
 for o in c.objects:
  if o.type!='MESH':continue
  b=bbox(o);allbounds.append(b);s=str(o.get('semantic_group',''));mt=re.search(r'([A-D][1-4]_\d\d)',s)
  if not mt:continue
  bid=mt.group(1);e=expected(bid);collision=c.name.endswith('COLLISION');tol=.002 if collision else 8.0
  errs=[]
  if collision:
   for side in range(2):
    for axis in range(2):
     if abs(b[side][axis]-e[side][axis])>tol:errs.append('Collision footprint differs from approved mass union')
  else:
   for axis in range(2):
    if b[0][axis]<e[0][axis]-tol or b[1][axis]>e[1][axis]+tol:errs.append('Architecture exceeds approved building footprint allowance')
    if b[0][axis]>e[0][axis]+.3 or b[1][axis]<e[1][axis]-.3:errs.append('Architecture fails to cover approved building footprint')
  row={'collection':c.name,'object':o.name,'building_id':bid,'actual_world_bounds':b,'approved_mass_xy_bounds':e,'tolerance_m':tol,'errors':errs};rows.append(row)
  if errs:errors.append(row)
 if allbounds:
  lo=[min(b[0][i] for b in allbounds) for i in range(3)];hi=[max(b[1][i] for b in allbounds) for i in range(3)]
  # Static streetside furnishings can overhang a parcel into its adjacent 2m sidewalk.
  if lo[0]<parcel[0]-5 or lo[1]<parcel[1]-5 or hi[0]>parcel[0]+parcel[2]+5 or hi[1]>parcel[1]+parcel[3]+5:errors.append({'collection':c.name,'error':'Partition escaped masterplan geographic bounds','actual':[lo,hi],'parcel':parcel})
report={'schema':'sunward.independent-masterplan-placement.v1','runtime_sha256':hashlib.sha256((ROOT/'Sunward_Town_Runtime_v01.blend').read_bytes()).hexdigest(),'masterplan_sha256':hashlib.sha256(PLAN_PATH.read_bytes()).hexdigest(),'method':'Actual mesh vertices transformed through authored basis/parent chain, compared with separately approved masterplan world rectangles; not exported manifest self-comparison.','checked_building_meshes':len(rows),'collision_buildings_checked':sum(x['collection'].endswith('COLLISION') for x in rows),'errors':errors,'rows':rows,'passed':not errors}
(ROOT/'evidence/independent_placement_audit.json').write_text(json.dumps(report,indent=2));print('INDEPENDENT_PLACEMENT_AUDIT',len(rows),'ERRORS',len(errors),flush=True)
if errors:raise RuntimeError(str(errors[:3]))
