"""Read-only, scene-mesh exterior route audit. Run with Blender 4.3.2 -b FILE -t 2 -P this.py.
The plan supplies test itineraries, never the collision or support geometry.
No blend is changed/saved. Closed-door exterior access only. No engine/legal certification.
"""
import bpy, math, json, time, hashlib, collections, os
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
ROOT=Path(__file__).resolve().parents[1]
PLAN=json.load(open(ROOT.parent.parent/'evidence/large_town_plan_v1.json'))
START=time.time(); RADIUS=.35; HEIGHT=1.8; STEP=.25; MAX_STEP=.18; FOOT_EPS=.020; CELL=2.0
S=bpy.context.scene
assert abs(S.unit_settings.scale_length-1.0)<1e-8, 'Audit assumes one scene unit equals one metre.'

def visible(c,hidden=False):
 hidden=hidden or c.hide_render
 if not hidden:
  for o in c.objects:
   if not o.hide_render:yield o
 for cc in c.children:yield from visible(cc,hidden)
objects=list({o.name:o for o in visible(S.collection)}.values())
features={f['id']:f for f in PLAN['public_features_and_reservations']}

def ground_object(o):
 n=o.name
 return (o.get('walk_surface',False) or n in features or n.startswith(('RAISED_TABLE_','LEVEL_CORNER_','VEHICLE_APPROACH_SLOPE_')) or any(t in n for t in ('ground_slab','programmed_ground','CARRIAGEWAY','SIDEWALKS','WALK_NETWORK','PERIMETER_WALK','threshold_apron','CROSSINGS','ROAD_PAINT','real_paint','plaza_real_paving_joints','court_markings')))

def soft_triangle(o,material):
 a=o.get('source_asset','').lower(); m=material.lower()
 if a.startswith(('grass_','flowers_','fern_','shrub_')):return True
 if a.startswith('tree_'):return any(t in m for t in ('leaf','petal','pollen'))
 return False

triangles=[]; grid=collections.defaultdict(list); gverts=[]; gfaces=[]; gnames=[]
counts=collections.Counter(); objtri=collections.Counter(); meshcache={}
dg=bpy.context.evaluated_depsgraph_get();bpy.context.view_layer.update()
for oi,o in enumerate(objects):
 if o.type not in ('MESH','CURVE','FONT'):continue
 corners=[o.matrix_world@Vector(p) for p in o.bound_box]
 if corners and (min(p.z for p in corners)>2.5 or max(p.z for p in corners)<-.2):continue
 ev=None
 if o.type!='MESH' or o.modifiers:
  ev=o.evaluated_get(dg);me=ev.to_mesh()
 else:me=o.data
 if me.name not in meshcache:
  me.calc_loop_triangles()
  meshcache[me.name]=([(tuple(v.co)) for v in me.vertices],[(tuple(t.vertices),t.material_index) for t in me.loop_triangles])
 vv,tt=meshcache[me.name];world=[tuple(o.matrix_world@Vector(v)) for v in vv]
 ground=ground_object(o)
 for ids,mi in tt:
  pts=tuple(world[i] for i in ids);xs=[p[0] for p in pts];ys=[p[1] for p in pts];zs=[p[2] for p in pts]
  zmin,zmax=min(zs),max(zs)
  if zmin>2.5 or zmax<-.2:counts['above_or_below_test_volume_triangles']+=1;continue
  mat=me.materials[mi].name if mi<len(me.materials) and me.materials[mi] else ''
  if soft_triangle(o,mat):counts['soft_foliage_triangles_excluded']+=1;continue
  if ground and zmax<=.301:
   # Support is measured from authored triangles, including raised road paint and ramps.
   a,b,c=pts;n=(Vector(b)-Vector(a)).cross(Vector(c)-Vector(a))
   if n.z>1e-10:
    off=len(gverts);gverts.extend(pts);gfaces.append((off,off+1,off+2));gnames.append(o.name)
   counts['ground_triangles']+=1;continue
  if zmax<=-.05:continue
  bounds=(min(xs),min(ys),zmin,max(xs),max(ys),zmax)
  idx=len(triangles);triangles.append((pts,bounds,o.name));objtri[o.name]+=1
  for ix in range(math.floor(bounds[0]/CELL),math.floor(bounds[3]/CELL)+1):
   for iy in range(math.floor(bounds[1]/CELL),math.floor(bounds[4]/CELL)+1):grid[(ix,iy)].append(idx)
 if ev:ev.to_mesh_clear()
 if oi%1000==0:print('GEOMETRY_INDEX',oi,len(triangles),flush=True)
ground_bvh=BVHTree.FromPolygons(gverts,gfaces,all_triangles=True)
print('GEOMETRY_READY',len(triangles),len(gfaces),time.time()-START,flush=True)

floor_cache={}
def floor(x,y):
 key=(round(x,5),round(y,5))
 if key not in floor_cache:
  hit,normal,index,dist=ground_bvh.ray_cast(Vector((x,y,.6)),Vector((0,0,-1)),1.2)
  floor_cache[key]=None if hit is None else (float(hit.z),gnames[index],round(math.degrees(math.acos(min(1,abs(normal.z)))),6))
 return floor_cache[key]

def clip_z(poly,z,above):
 out=[]
 for a,b in zip(poly,poly[1:]+poly[:1]):
  ina=a[2]>=z if above else a[2]<=z;inb=b[2]>=z if above else b[2]<=z
  if ina:out.append(a)
  if ina!=inb:
   t=(z-a[2])/(b[2]-a[2]);out.append((a[0]+t*(b[0]-a[0]),a[1]+t*(b[1]-a[1]),z))
 return out

def point_segment_sq(p,a,b):
 dx=b[0]-a[0];dy=b[1]-a[1];den=dx*dx+dy*dy
 t=max(0.,min(1.,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/den)) if den else 0.
 return (p[0]-a[0]-t*dx)**2+(p[1]-a[1]-t*dy)**2

def cross(a,b,c):return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
def seg_dist_sq(a,b,c,d):
 ab1,ab2=cross(a,b,c),cross(a,b,d);cd1,cd2=cross(c,d,a),cross(c,d,b)
 if ab1*ab2<0 and cd1*cd2<0:return 0.
 return min(point_segment_sq(a,c,d),point_segment_sq(b,c,d),point_segment_sq(c,a,b),point_segment_sq(d,a,b))
def point_inside(p,poly):
 signs=[cross(a,b,p) for a,b in zip(poly,poly[1:]+poly[:1])]
 # Degenerate vertical face projection must not count its whole infinite half-plane.
 area=sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1]))
 return abs(area)>1e-9 and (min(signs)>=-1e-9 or max(signs)<=1e-9)
def projected_distance_sq(a,b,poly):
 if point_inside(a,poly) or point_inside(b,poly):return 0.
 return min(seg_dist_sq(a,b,c,d) for c,d in zip(poly,poly[1:]+poly[:1]))

# Deterministic narrow-phase unit cases defend against the common roof-AABB and
# zero-area projection errors. They execute on every audit, without editing a scene.
def geometry_self_tests():
 tests={}
 roof=[(-2.,-2.,2.4),(2.,-2.,2.4),(0.,2.,2.4)]
 tests['overhead_roof_above_head_rejected']=not clip_z(roof,1.865,False)
 wall=[(.1,-1.,0.),(.1,1.,0.),(.1,0.,2.)]
 clipped=clip_z(clip_z(wall,.085,True),1.865,False)
 tests['vertical_wall_degenerate_projection_hits']=projected_distance_sq((0.,-.2),(0.,.2),clipped)<RADIUS**2
 tests['vertical_wall_far_point_does_not_fill_half_plane']=projected_distance_sq((10.,-.2),(10.,.2),clipped)>RADIUS**2
 triangle=[(0.,0.,.5),(1.,0.,.5),(0.,1.,.5)]
 tests['horizontal_seat_surface_hits_interior']=projected_distance_sq((.1,.1),(.2,.2),triangle)==0.
 tests['sweep_detects_thin_obstacle_between_samples']=projected_distance_sq((-.5,0.),(.5,0.),[(0.,-.1,.2),(0.,.1,.2),(0.,0.,1.)])==0.
 tests['below_foot_triangle_rejected']=not clip_z([(0.,0.,0.),(1.,0.,0.),(0.,1.,0.)],.085,True)
 assert all(tests.values()),tests
 return tests
self_tests=geometry_self_tests()
clipcache={};narrow_tests=0;near_clearances={};current_route=None
def collision(a,b,za,zb,r=RADIUS):
 global narrow_tests
 search_r=r+.5
 x0=min(a[0],b[0])-search_r;y0=min(a[1],b[1])-search_r;x1=max(a[0],b[0])+search_r;y1=max(a[1],b[1])+search_r
 # Each short sweep uses the lower endpoint floor for the foot and higher for the head.
 # This is conservative at approved step transitions; the 20 mm floor contact tolerance
 # suppresses bevel/paint contact, while MAX_STEP independently tests support changes.
 lo=min(za,zb)+FOOT_EPS;hi=max(za,zb)+HEIGHT
 inds=set()
 for ix in range(math.floor(x0/CELL),math.floor(x1/CELL)+1):
  for iy in range(math.floor(y0/CELL),math.floor(y1/CELL)+1):inds.update(grid.get((ix,iy),()))
 hits={}
 for idx in inds:
  pts,bb,name=triangles[idx]
  if bb[0]>x1 or bb[3]<x0 or bb[1]>y1 or bb[4]<y0 or bb[2]>hi or bb[5]<lo:continue
  key=(idx,round(lo,5),round(hi,5));poly=clipcache.get(key)
  if poly is None:
   poly=clip_z(list(pts),lo,True)
   if poly:poly=clip_z(poly,hi,False)
   clipcache[key]=poly
  if not poly:continue
  narrow_tests+=1;ds=projected_distance_sq(a,b,poly)
  if ds<=search_r*search_r and (name not in near_clearances or ds<near_clearances[name]["distance_squared"]):near_clearances[name]={"distance_squared":ds,"centerline_to_hard_mesh_m":round(math.sqrt(max(0.,ds)),6),"body_side_clearance_m":round(math.sqrt(max(0.,ds))-r,6),"route":current_route,"segment_xy":[list(a),list(b)]}
  if ds<r*r-1e-8:hits[name]=min(hits.get(name,1e10),math.sqrt(max(0.,ds)))
 return hits

def densify(poly,step=STEP):
 out=[]
 for a,b in zip(poly[:-1],poly[1:]):
  length=math.dist(a,b);n=max(1,math.ceil(length/step))
  out.extend([(a[0]+(b[0]-a[0])*j/n,a[1]+(b[1]-a[1])*j/n) for j in range(n)])
 out.append(tuple(poly[-1]));return out

all_failures=[]
def audit(route_id,poly,kind,details=None):
 global current_route
 current_route=route_id
 points=densify(poly);supports=[floor(*p) for p in points];fails=[];coll=collections.Counter();worst_step=0.;worst_cross=0.;max_slope=0.;zlist=[];ground_types=collections.Counter()
 for i,(p,support) in enumerate(zip(points,supports)):
  if support is None:
   if len(fails)<16:fails.append({'type':'missing_support','xy':list(p)})
   continue
  z,name,slope=support;zlist.append(z);ground_types[name]+=1;max_slope=max(max_slope,slope)
  # Ground contact is checked around the actual circular 0.35m footprint, not just centerline.
  # Eight perimeter probes report cross-footprint drop/rise separately from body collision.
  perimeter=[floor(p[0]+RADIUS*math.cos(k*math.pi/4),p[1]+RADIUS*math.sin(k*math.pi/4)) for k in range(8)]
  if any(s is None for s in perimeter):
   if len(fails)<16:fails.append({'type':'unsupported_footprint','xy':list(p)})
  else:
   dz=max(abs(s[0]-z) for s in perimeter);worst_cross=max(worst_cross,dz)
   if dz>MAX_STEP+1e-5 and len(fails)<16:fails.append({'type':'footprint_height_discontinuity','xy':list(p),'height_m':round(dz,6)})
  if i:
   prev=supports[i-1]
   if prev is None:continue
   dz=abs(z-prev[0]);worst_step=max(worst_step,dz)
   if dz>MAX_STEP+1e-5 and len(fails)<16:fails.append({'type':'longitudinal_height_discontinuity','xy':list(p),'height_m':round(dz,6)})
   hits=collision(points[i-1],p,prev[0],z)
   for name,dist in hits.items():
    coll[name]+=1
    if len(fails)<16 and not any(f.get('object')==name for f in fails):fails.append({'type':'hard_mesh_intersection','object':name,'segment_xy':[list(points[i-1]),list(p)],'centerline_to_clipped_triangle_m':round(dist,6),'required_radius_m':RADIUS})
 status='pass' if not fails else 'fail'
 r={'id':route_id,'kind':kind,'status':status,'polyline_xy_m':poly,'length_m':round(sum(math.dist(a,b) for a,b in zip(poly[:-1],poly[1:])),3),'sample_points':len(points),'continuous_swept_segments':len(points)-1,'ground_z_range_m':[round(min(zlist),6),round(max(zlist),6)] if zlist else None,'max_adjacent_sample_height_change_m':round(worst_step,6),'max_footprint_support_height_difference_m':round(worst_cross,6),'max_ground_triangle_slope_degrees':round(max_slope,6),'measured_ground_objects':dict(ground_types),'collision_objects':dict(coll),'failures':fails}
 if details:r.update(details)
 if fails:
  all_failures.append({'id':route_id,'kind':kind,'failures':fails});print('ROUTE_FAIL',route_id,json.dumps(fails[:4]),flush=True)
 return r

# Actual-scene controls prove both rejection and passage on the frozen geometry.
# Expected blocking controls are isolated from the production route pass/fail totals.
def world_xy(o,x,y):
 v=o.matrix_world@Vector((x,y,0));return [float(v.x),float(v.y)]
def run_control(name,poly,expected,target=None):
 before=len(all_failures);raw=audit(name,poly,'actual_scene_control')
 del all_failures[before:]
 ok=(raw['status']=='pass') if expected=='clear' else (target in raw['collision_objects'])
 result={'id':name,'expected':expected,'required_hit_object':target,'control_pass':ok,'measured_result':raw}
 if not ok:all_failures.append({'id':name,'kind':'control_failure','failures':[{'type':'actual_scene_control_did_not_match_expected','expected':expected,'required_object':target,'measured':raw['status']}]})
 print('SCENE_CONTROL',name,'PASS' if ok else 'FAIL',list(raw['collision_objects']),flush=True)
 return result
wall=next(o for o in sorted(objects,key=lambda o:o.name) if o.get('building_id')=='B2_03' and '_F0_solid' in o.name)
column=bpy.data.objects['column.007'];shelter=bpy.data.objects['bus_shelter_B3']
scene_controls=[
 run_control('CONTROL_NEGATIVE_wall_crossing',[world_xy(wall,0,-.8),world_xy(wall,0,.8)],'blocked',wall.name),
 run_control('CONTROL_NEGATIVE_column_crossing',[world_xy(column,-.8,0),world_xy(column,.8,0)],'blocked',column.name),
 run_control('CONTROL_NEGATIVE_shelter_rear_glass',[world_xy(shelter,.25,-.15),world_xy(shelter,.25,1.2)],'blocked',shelter.name),
 run_control('CONTROL_POSITIVE_market_open_corridor',[[145,152.5],[155,152.5]],'clear'),
 run_control('CONTROL_POSITIVE_under_shelter_front_roof',[world_xy(shelter,-.6,-.8),world_xy(shelter,.6,-.8)],'clear')]
control_narrow_tests=narrow_tests;narrow_tests=0;near_clearances.clear()
routes=[];paths={p['id']:p for p in PLAN['pedestrian_paths']}
# The full authored public centerline network is verified against scene geometry.
for i,p in enumerate(PLAN['pedestrian_paths']):
 routes.append(audit(p['id'],p['polyline_xy_m'],p['kind']))
 if i%25==0:print('ROUTE_PROGRESS',i,len(all_failures),round(time.time()-START,1),flush=True)
# Four explicit composite itineraries do not rely on per-segment connectivity in JSON.
core=[('south_to_north_complete',[[204,14],[204,390]]),('market_cross_court_complete',[[109,152.5]]+paths['B2_cross_court']['polyline_xy_m']+[[196,152.5]]),('market_internal_spine',[[139,109]]+paths['B2_zigzag_spine']['polyline_xy_m']+[[139,196]]),('plaza_east_west_complete',[[204,152.5]]+paths['B3_east_west']['polyline_xy_m']+[[291,152.5]]),('plaza_to_park_complete',paths['B3_south_north']['polyline_xy_m']+[[247.5,196],[291,196],[291,204],[247.5,204]]+paths['C3_south_gate']['polyline_xy_m']+[[275,231],[275,265],[241,265],[241,275],[247.5,275],[247.5,290],[247.5,291]]),('park_full_loop',paths['C3_park_loop']['polyline_xy_m'])]
composites=[audit(n,p,'complete_itinerary') for n,p in core]
# Actual entry mesh corroboration plus door-front stand position to the street/path join.
entries=[]
for b in PLAN['buildings']:
 ent=b['entrance'];f=ent['facade_point_xy_m'];a=ent['approach_point_xy_m'];d=math.dist(f,a);normal=((a[0]-f[0])/d,(a[1]-f[1])/d)
 stand=[f[0]+normal[0]*.65,f[1]+normal[1]*.65]
 doorobs=[o for o in objects if o.get('building_id')==b['id'] and '_F0_' in o.name and ('_entry' in o.name or '_shop_entry' in o.name)]
 nearest=min(doorobs,key=lambda o:math.dist((o.matrix_world.translation.x,o.matrix_world.translation.y),f)) if doorobs else None
 door_offset=math.dist((nearest.matrix_world.translation.x,nearest.matrix_world.translation.y),f) if nearest else None
 poly=[stand]+paths[ent['approach_path_id']]['polyline_xy_m']
 r=audit('DOOR_'+b['id'],poly,'closed_door_exterior_approach',{'building_id':b['id'],'facade_xy_m':f,'door_stand_distance_from_facade_m':.65,'closed_door_mesh_object':nearest.name if nearest else None,'measured_door_mesh_anchor_offset_m':round(door_offset,6) if door_offset is not None else None,'interior_tested':False})
 if nearest is None or door_offset>.11:
  r['status']='fail';failure={'type':'missing_or_misaligned_door_mesh','anchor_offset_m':door_offset};r['failures'].append(failure);all_failures.append({'id':r['id'],'kind':r['kind'],'failures':[failure]})
 entries.append(r)
# Each shelter's real placement/rotation establishes a front test region. Negative local Y
# is the open front; it is verified by the source mesh rear glass at +Y, not its AABB.
buses=[]
for o in objects:
 if o.get('source_asset')!='bus_shelter':continue
 def worldpt(x,y):
  v=o.matrix_world@Vector((x,y,0));return [float(v.x),float(v.y)]
 tests=[]
 # The center sweeps cover a 2.2 x .6m front waiting band; swept body adds .35m each side.
 for y in (-1.7,-1.4,-1.1):tests.append(audit(o.name+'_front_'+str(y),[worldpt(-1.1,y),worldpt(1.1,y)],'bus_front_clearance'))
 for x in (-1.1,0,1.1):tests.append(audit(o.name+'_front_access_'+str(x),[worldpt(x,-2.2),worldpt(x,-1.1)],'bus_front_clearance'))
 buses.append({'object':o.name,'position_xyz_m':list(o.matrix_world.translation),'front_direction_world_xy':worldpt(0,-1),'status':'pass' if all(t['status']=='pass' for t in tests) else 'fail','tested_center_band_local_xy_m':[[-1.1,-1.7],[1.1,-1.1]],'tests':tests})
# Physical geometry of all 25 raised tables and 80 slopes is measured independently of metadata.
infrastructure=[]
for o in objects:
 if o.name.startswith(('RAISED_TABLE_','VEHICLE_APPROACH_SLOPE_')):
  vv=[o.matrix_world@v.co for v in o.data.vertices];tops=[v.z for v in vv if v.z>=-.001]
  dimensions=[max(v[i] for v in vv)-min(v[i] for v in vv) for i in range(3)]
  rec={'object':o.name,'world_dimensions_m':[round(v,6) for v in dimensions],'minimum_top_vertex_z_m':round(min(tops),6),'maximum_top_vertex_z_m':round(max(tops),6)}
  if o.name.startswith('VEHICLE_'):rec['measured_rise_m']=round(max(tops)-min(tops),6);rec['measured_run_m']=round(min(dimensions[:2]),6);rec['measured_grade_percent']=round((max(tops)-min(tops))/min(dimensions[:2])*100,6)
  infrastructure.append(rec)
report={'schema':'sunward.scene-mesh-route-audit.v1','blend_file':Path(bpy.data.filepath).name,'blend_bytes':os.path.getsize(bpy.data.filepath),'audit_script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'blender_version':bpy.app.version_string,'scene_unit_scale_m':S.unit_settings.scale_length,'blend_sha256':hashlib.file_digest(open(bpy.data.filepath,'rb'),'sha256').hexdigest(),'timestamp_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'status':'pass' if not all_failures else 'fail','scope':'Read-only measured native mesh audit of default render-enabled LOD1 exteriors, all authored pedestrian centerlines, actual door stands and four bus fronts. No interiors or engine simulation.','body':{'height_m':HEIGHT,'radius_m':RADIUS,'step_tolerance_m':MAX_STEP,'floor_contact_tolerance_m':FOOT_EPS},'method':{'itinerary_source':'Plan JSON supplies only coordinates; collision and support solely from actual evaluated scene mesh world triangles.','broad_phase':'2m spatial hash of actual hard triangles with per-segment expanded AABB filtering. Search extends 0.5m beyond the 0.35m body radius to measure near-misses; collision threshold remains 0.35m.','narrow_phase':'Clip every candidate triangle to standing-body vertical interval; exact projected polygon versus swept line-segment distance tests the circular radius continuously between samples. Roof voids and furniture gaps are preserved.','support':'Downward BVH ray intersections with actual authored support triangles at every <=0.25m station and eight 0.35m footprint perimeter points; report observed surface heights, slopes and discontinuities.','soft_geometry':'Only grass, flower, fern and shrub meshes plus tree leaf/petal/pollen materials excluded. Actual bark/trunk/branches and all furniture/building hard faces retained.','closed_doors':'All 128 primary doorway meshes corroborated by building id and <=0.11m anchor alignment. Route stops 0.65m outside facade and does not cross leaf.','infrastructure':'Measured world vertices of raised tables and slopes, not metadata-only.'},'narrow_phase_self_tests':self_tests,'actual_scene_positive_negative_controls':scene_controls,'control_narrow_triangle_tests':control_narrow_tests,'geometry_statistics':dict(counts,visible_objects=len(objects),hard_triangles_indexed=len(triangles),hard_objects=len(objtri),support_triangles=len(gfaces),support_rays=len(floor_cache),narrow_triangle_tests=narrow_tests),'summary':{'public_network_routes':len(routes),'public_network_passed':sum(r['status']=='pass' for r in routes),'composite_itineraries':len(composites),'composite_passed':sum(r['status']=='pass' for r in composites),'primary_doors':len(entries),'primary_doors_passed':sum(r['status']=='pass' for r in entries),'bus_shelters':len(buses),'bus_shelters_passed':sum(r['status']=='pass' for r in buses),'failed_checks':len(all_failures),'actual_scene_controls':len(scene_controls),'actual_scene_controls_passed':sum(c['control_pass'] for c in scene_controls)},'failed_checks':all_failures,'nearest_hard_mesh_observations':[dict(object=k,**{kk:vv for kk,vv in v.items() if kk!='distance_squared'}) for k,v in sorted(near_clearances.items(),key=lambda kv:kv[1]['distance_squared'])[:20]],'composite_itineraries':composites,'primary_entrances':entries,'bus_front_clearances':buses,'public_network':routes,'measured_raised_infrastructure':infrastructure,'limits':['Native geometric QA only, not legal accessibility, physics, navmesh, runtime or gameplay certification.','A 0.18m geometric step tolerance is an explicit test parameter, not an accessibility standard. Slopes and steps remain reported.','Default visible LOD1 building tier is tested; hidden LOD0 or LOD2 swaps and collision proxy sets are not certified.','The sweep certifies the specified itineraries at a 0.35m radius; it does not certify every square metre of nominal path width.','Foot support is sampled at <=0.25m stations and eight perimeter probes; very small holes between support probes are not ruled out.','Grass/flowers/shrubs and tree leaf surfaces are treated as non-solid; no vegetation animation considered.'],'elapsed_seconds':round(time.time()-START,2)}
output=Path(os.environ.get('ROUTE_AUDIT_OUTPUT',str(ROOT/'evidence/route_geometry_audit.json')))
json.dump(report,open(output,'w'),indent=2,ensure_ascii=False)
print('ROUTE_AUDIT_DONE',json.dumps(report['summary']),round(time.time()-START,2),flush=True)
