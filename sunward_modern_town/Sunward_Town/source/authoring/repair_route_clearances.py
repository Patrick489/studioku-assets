"""Repair actual mesh QA failures, preserving a documented before/after trail."""
import bpy,json,math
from pathlib import Path
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[1];S=bpy.context.scene;P=json.load(open(ROOT.parent.parent/'evidence/large_town_plan_v1.json'));changes=[]
# Pair columns beside door openings instead of putting one column on the door centerline.
for name,bid in [('column.007','B2_03'),('column.010','B2_08'),('column.018','B4_03'),('column.036','C2_09'),('column.044','C3_02'),('column.058','D2_05')]:
 o=bpy.data.objects[name];before=list(o.location);b=next(b for b in P['buildings'] if b['id']==bid);a=o.rotation_euler.z;tx,ty=math.cos(a),math.sin(a);offset=b['entrance']['clear_width_m']/2+.45
 o.location.x+=tx*offset;o.location.y+=ty*offset
 twin=o.copy();twin.data=o.data;twin.name=name+'_opposite_door_jamb';o.users_collection[0].objects.link(twin);twin.location.x=before[0]-tx*offset;twin.location.y=before[1]-ty*offset
 changes.append({'object':name,'reason':'door centerline obstructed by column','before':before,'after':list(o.location),'paired_support':twin.name})
def move(name,dx,dy):
 o=bpy.data.objects[name];before=list(o.location);o.location.x+=dx;o.location.y+=dy;changes.append({'object':name,'reason':'measured route obstruction','before':before,'after':list(o.location)})
for name in ['bus_shelter_A1','bench_A1','bus_stop_sign_A1']:move(name,-4,0)
for name in ['bus_shelter_D2','bench_D2','bus_stop_sign_D2']:move(name,6,0)
move('bench_C3.001',0,-3);move('notice_board_C3',0,3.5)
move('bicycle_D4.001',-4,0);move('bicycle_rack_D4.001',-4,0);move('bench_B3.004',3,-3)
paths=[(a,b,x['clear_width_m']/2) for x in P['pedestrian_paths'] for a,b in zip(x['polyline_xy_m'][:-1],x['polyline_xy_m'][1:])]
boxes=[cp['world_rectangle_xywh_m'] for b in P['buildings'] for cp in b['mass_components'] if cp['base_z_m']==0]
def dist(x,y,a,b):
 dx,dy=b[0]-a[0],b[1]-a[1];ss=dx*dx+dy*dy;t=max(0,min(1,((x-a[0])*dx+(y-a[1])*dy)/ss)) if ss else 0;return math.hypot(x-a[0]-t*dx,y-a[1]-t*dy)
for name in ['tree_pine_layered_LOD0.001','tree_pine_layered_LOD1.022']:
 o=bpy.data.objects[name];orig=o.location.copy();options=[]
 for dx in range(-8,9):
  for dy in range(-8,9):
   x,y=orig.x+dx,orig.y+dy
   if any(a-2.5<x<a+w+2.5 and b-2.5<y<b+d+2.5 for a,b,w,d in boxes):continue
   if any(dist(x,y,a,b)<max(3.1,w+.8) for a,b,w in paths):continue
   options.append((dx*dx+dy*dy,dx,dy))
 if not options:raise RuntimeError('No clear tree relocation '+name)
 _,dx,dy=min(options);move(name,dx,dy)
 for well in S.objects:
  if well.get('plant_object')==name:well.location.x+=dx;well.location.y+=dy
# Retain contained entrance planting; clear unprogrammed small pots from open paved courts.
# Existing community beds, green gardens and all tree pits are retained.
removed=[];entries=[b['entrance']['facade_point_xy_m'] for b in P['buildings']]
for well in list(S.objects):
 plantname=well.get('plant_object')
 if not plantname:continue
 plant=bpy.data.objects.get(plantname)
 if not plant or plant.get('source_asset','').startswith('tree_'):continue
 if min(math.hypot(plant.location.x-x,plant.location.y-y) for x,y in entries)<=4.0:continue
 removed.append({'plant':plant.name,'soil_well':well.name,'reason':'unprogrammed scattered planting removed from hardscape; maintained planting is in entrance pots or community beds'})
 bpy.data.objects.remove(plant,do_unlink=True);bpy.data.objects.remove(well,do_unlink=True)
json.dump({'schema':'sunward.route-geometry-repair.v1','input_audit':'route_geometry_audit_v06_failures.json','relocations_and_support_rearrangements':changes,'unprogrammed_small_hardscape_planting_pruned':removed,'notes':['Changes are to scene assembly only, canonical independent asset files remain unchanged.','Must rerun real triangle clearance audit on this saved native scene.']},open(ROOT/'evidence/route_geometry_repairs.json','w'),indent=2)
S['route_revision']='v06 genuine mesh failures repaired; awaiting v08 actual geometry retest.'
for name in ['repair_route_clearances.py','audit_routes.py','render_town.py']:
 tx=bpy.data.texts.get(name) or bpy.data.texts.new(name);tx.clear();tx.write((ROOT/'source'/name).read_text())
bpy.context.view_layer.update();bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_400m_Town_v08.blend'));print('ROUTE_FIX_SAVED',len(changes),len(removed),flush=True)
