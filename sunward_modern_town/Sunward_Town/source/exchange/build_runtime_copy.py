"""Approved authoring scene -> separate partitioned exchange/runtime source. No source overwrite."""
import bpy,json,math,re,hashlib,array,collections,time,bmesh
from pathlib import Path
from mathutils import Vector,Matrix
ROOT=Path(__file__).resolve().parents[1];PROJECT=ROOT.parents[1];AUTHOR=PROJECT/'production/town/Sunward_400m_Town_Form_Candidate_v01.blend'
assert json.load(open(PROJECT/'evidence/model_form_approval.json'))['approved'] is True
SOURCE_HASH=hashlib.sha256(AUTHOR.read_bytes()).hexdigest();P=json.load(open(PROJECT/'evidence/large_town_plan_v1.json'));OLD=bpy.context.scene;START=time.time()
# Hidden source collections are not evaluated by the new scene depsgraph. Compute
# the authored transform chain explicitly instead of reading stale matrix_world.
def authored_world(o):
 assert not o.constraints, ('Unsupported transform constraint',o.name)
 return authored_world(o.parent) @ o.matrix_parent_inverse @ o.matrix_basis if o.parent else o.matrix_basis.copy()
SOURCE_MATRICES={o.name:authored_world(o) for o in OLD.objects}
DEGENERATE_REMOVALS=[]

# Exact pixel content plus color interpretation. Packed-file names/bytes alone are not identities.
imagekeys={};imagecanonical={};imchanges=[]
for im in list(bpy.data.images):
 if im.source not in ['FILE','GENERATED'] or im.type!='IMAGE':continue
 vals=array.array('f',[0])*len(im.pixels);im.pixels.foreach_get(vals)
 h=hashlib.sha256(vals.tobytes()).hexdigest();key=(tuple(im.size),im.channels,im.colorspace_settings.name,im.alpha_mode,h);imagekeys[im.name]=key
 if key in imagecanonical:
  target=imagecanonical[key];imchanges.append({'from':im.name,'to':target.name,'pixel_sha256':h,'color_space':im.colorspace_settings.name});im.user_remap(target)
 else:imagecanonical[key]=im
print('IMAGES_DEDUP',len(imagekeys),len(imagecanonical),flush=True)
def scalar(v):
 try:return [round(float(x),8) for x in v]
 except:return v if isinstance(v,(str,bool,int)) else round(float(v),8) if isinstance(v,float) else str(v)
def nodekey(node,stack=()):
 if node in stack:return ('CYCLE',node.bl_idname)
 props={}
 for attr in ['operation','blend_type','interpolation','extension','projection','space','uv_map','attribute_name','data_type']:
  if hasattr(node,attr):props[attr]=scalar(getattr(node,attr))
 if node.type=='TEX_IMAGE':props['image']=imagekeys.get(node.image.name) if node.image else None
 if node.type=='GROUP':props['group_name']=node.node_tree.name if node.node_tree else None
 ins=[]
 for i in node.inputs:
  ins.append((i.identifier,[(l.from_socket.identifier,nodekey(l.from_node,stack+(node,))) for l in i.links] if i.is_linked else scalar(getattr(i,'default_value',None))))
 return [node.bl_idname,props,ins]
matcanonical={};matchanges=[]
for ma in list(bpy.data.materials):
 output=next((n for n in ma.node_tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output),None) if ma.use_nodes else None
 sig={'nodes':nodekey(output) if output else None,'diffuse':scalar(ma.diffuse_color) if not ma.use_nodes else None,'backface':ma.use_backface_culling,'render':getattr(ma,'surface_render_method','')}
 key=hashlib.sha256(json.dumps(sig,sort_keys=True).encode()).hexdigest()
 if key in matcanonical:target=matcanonical[key];matchanges.append({'from':ma.name,'to':target.name,'graph_hash':key});ma.user_remap(target)
 else:matcanonical[key]=ma
print('MATERIALS_DEDUP',len(matcanonical)+len(matchanges),len(matcanonical),flush=True)
S=bpy.data.scenes.new('SUNWARD_RUNTIME_PARTITIONED_V01');bpy.context.window.scene=S;S.unit_settings.system='METRIC';S.unit_settings.scale_length=1.;S.render.engine='CYCLES';S.cycles.use_denoising=False;S.render.threads_mode='FIXED';S.render.threads=2
S.world=OLD.world.copy();EXPORTS=[];MERGES=[]
def col(name):
 c=bpy.data.collections.new(name);S.collection.children.link(c);return c
def empty(name,c,parent=None,loc=(0,0,0)):
 o=bpy.data.objects.new(name,None);c.objects.link(o);o.parent=parent;o.location=loc;return o
def arch_key(o,bid):
 if o.get('building_id'):return o['building_id']
 m=re.match(r'([A-D][1-4]_\d\d)',o.name)
 if m:return m.group(1)
 # Canonical balcony/canopy/column/HVAC additions are bound to their nearest footprint.
 x,y=o.location[:2];best=None
 for b in P['buildings']:
  if b['block_id']!=bid:continue
  ds=[]
  for cp in b['mass_components']:
   a,bb,w,d=cp['world_rectangle_xywh_m'];ds.append(max(a-x,0,x-a-w)**2+max(bb-y,0,y-bb-d)**2)
  k=(min(ds),b['id'])
  if best is None or k<best:best=k
 return best[1]
def static_key(o):
 if o.get('source_asset'):return 'ASSET_'+o['source_asset']
 name=re.sub(r'\.\d+$','',o.name)
 if 'community_planting_bed' in name:return 'COMMUNITY_PLANTING_BEDS'
 if 'planted_soil_well' in name:return 'PLANTED_SOIL_WELLS'
 if 'threshold_apron' in name:return 'GROUNDED_ENTRY_APRONS'
 return name

def merged(groups,c,parent,anchor,label,collision=False):
 results=[]
 for gi,(key,originals) in enumerate(sorted(groups.items())):
  copies=[]
  bpy.ops.object.select_all(action='DESELECT')
  for src in originals:
   if src.type not in ['MESH','CURVE','FONT']:continue
   o=src.copy();o.data=src.data.copy() if src.type!='MESH' else src.data;c.objects.link(o);o.parent=None;o.matrix_world=Matrix.Translation(Vector((-anchor[0],-anchor[1],0)))@SOURCE_MATRICES[src.name];o.hide_render=False;o.hide_viewport=False;o.hide_set(False);o.select_set(True);copies.append(o)
  if not copies:continue
  bpy.context.view_layer.objects.active=copies[0]
  if any(o.type!='MESH' for o in copies):bpy.ops.object.convert(target='MESH');copies=list(bpy.context.selected_objects)
  active=copies[0];active.data=active.data.copy();bpy.context.view_layer.objects.active=active
  if len(copies)>1:bpy.ops.object.join()
  bpy.ops.object.transform_apply(location=True,rotation=True,scale=True)
  active.name=label+'__'+key;active.parent=parent;active['partition']=label;active['merge_source_count']=len(originals);active['semantic_group']=key;active['collision_candidate_only']=collision
  if collision:active.data.materials.clear()
  # Explicit final triangulation makes exchange triangle topology auditable.
  bm=bmesh.new();bm.from_mesh(active.data);bmesh.ops.triangulate(bm,faces=list(bm.faces))
  bad=[f for f in bm.faces if f.calc_area()<1e-12]
  if bad:
   DEGENERATE_REMOVALS.append({'object':active.name,'removed_zero_area_triangles':len(bad),'threshold_area_m2':1e-12})
   bmesh.ops.delete(bm,geom=bad,context='FACES_ONLY')
  bm.to_mesh(active.data);bm.free();active.data.update()
  active.data.calc_loop_triangles();tri=len(active.data.loop_triangles)
  # Remove repeated slots after join; material identity is already graph-deduplicated.
  mats=list(active.data.materials);uniq=[];remap={}
  for i,m in enumerate(mats):
   if m not in uniq:uniq.append(m)
   remap[i]=uniq.index(m)
  mids=[remap.get(p.material_index,0) for p in active.data.polygons]
  active.data.materials.clear()
  for m in uniq:active.data.materials.append(m)
  for p,mi in zip(active.data.polygons,mids):p.material_index=mi
  results.append(active);MERGES.append({'object':active.name,'partition':label,'group':key,'source_objects':len(originals),'source_object_names':[o.name for o in originals],'triangles':tri,'material_slots':len(uniq)})
  if gi%30==0:print('MERGE',label,gi,len(groups),flush=True)
 return results

def stats(objects):
 bpy.context.view_layer.update();pts=[];t=0;v=0;mats=set();prim=0
 for o in objects:
  if o.type!='MESH':continue
  o.data.calc_loop_triangles();t+=len(o.data.loop_triangles);v+=len(o.data.vertices);pts.extend(o.matrix_world@Vector(p) for p in o.bound_box);used=set(p.material_index for p in o.data.polygons);prim+=max(1,len(used));mats.update(sl.material.name for sl in o.material_slots if sl.material)
 return {'evaluated_triangles':t,'source_vertices':v,'source_objects':len(objects),'mesh_objects':len(objects),'material_count':len(mats),'material_names':sorted(mats),'material_primitive_candidates':prim,'bounds_blender_zup':[[min(p[i] for p in pts) for i in range(3)],[max(p[i] for p in pts) for i in range(3)]]}

def register(id,level,c,objs,path,default=False,role=''):
 entry={'id':id,'level':level,'collection':c.name,'path':path,'recommended_default':default,'role':role,**stats(objs)};EXPORTS.append(entry);c['export_level']=level;c['default_enabled']=default;return entry

# World is continuous, exported once. No district slicing can introduce pavement cracks.
c=col('RT_WORLD_LOD1');root=empty('WORLD_CONTINUOUS_NETWORK',c);wg=collections.defaultdict(list)
worldsrc=[o for o in bpy.data.collections['00_WORLD_AND_CONNECTED_STREETS'].objects if o.type=='MESH' and not o.hide_render]
for o in worldsrc:
 key='RAISED_TABLES' if o.name.startswith('RAISED_TABLE_') else 'LEVEL_CORNERS' if o.name.startswith('LEVEL_CORNER_') else 'VEHICLE_APPROACH_SLOPES' if o.name.startswith('VEHICLE_APPROACH_SLOPE_') else o.name
 wg[key].append(o)
wo=merged(wg,c,root,(0,0),'WORLD_LOD1');register('WORLD','Scene_LOD1',c,wo,'glb/world/World_LOD1.glb',True,'Continuous ground, connected roads, complete walk-network, crossings and ramp geometry')
# World collision is an explicit separate proxy, never displayed as visual geometry.
c=col('RT_WORLD_COLLISION');root=empty('COLLISION_WORLD',c);co=merged(wg,c,root,(0,0),'WORLD_COLLISION',True);register('WORLD','Collision',c,co,'glb/collision/WORLD_Collision.glb',False,'Full continuous support surface candidate; overlapping solid layers retained from authoring')
for parcel in P['parcels']:
 bid=parcel['id'];anchor=parcel['rectangle_xywh_m'][:2];dc=bpy.data.collections[bid+'_'+parcel['zone']]
 structure=list(bpy.data.collections[bid+'_BUILDING_STRUCTURE'].objects);l1=list(bpy.data.collections[bid+'_LOD1_TRUE_OPENINGS'].objects);l0=list(bpy.data.collections[bid+'_LOD0_CANONICAL_NEAR'].objects);l2=list(bpy.data.collections[bid+'_LOD2_FAR_SILHOUETTE'].objects)
 rest=list(bpy.data.collections[bid+'_SURFACES_AND_LANDSCAPE'].objects)+list(bpy.data.collections[bid+'_LIFE_AND_STREET_FURNITURE'].objects)
 architectural=[o for o in rest if re.match(r'[A-D][1-4]_\d\d_(sign_band|legible_shop_name|terrace_shading_structure|sign_hangers)',o.name)]
 rest=[o for o in rest if o not in architectural]
 for level,wall in [('LOD1',l1)]+([('LOD0',l0)] if l0 else [])+[('LOD2',l2)]:
  c=col('RT_'+bid+'_'+level);root=empty('D_'+bid+'_'+level,c,loc=(*anchor,0));arch=empty('ARCH_'+bid+'_'+level,c,root);groups=collections.defaultdict(list)
  geom=structure+architectural+wall if level!='LOD2' else [o for o in structure if o.name.endswith('_continuous_roofs_and_plinth')]+wall
  for o in geom:groups[arch_key(o,bid)].append(o)
  obs=merged(groups,c,arch,anchor,bid+'_'+level)
  if level=='LOD1':
   static=empty('STATIC_'+bid,c,root);sg=collections.defaultdict(list)
   for o in rest:sg[static_key(o)].append(o)
   obs+=merged(sg,c,static,anchor,bid+'_STATIC')
  path=f'glb/districts/{bid}_LOD1.glb' if level=='LOD1' else f'glb/lod/{bid}_Buildings_{level}.glb'
  register(bid,'Scene_'+level,c,obs,path,level=='LOD1','Complete default district (architecture plus static props)' if level=='LOD1' else 'Architecture replacement only. Disable ARCH_'+bid+'_LOD1 when activating; keep STATIC_'+bid+' and WORLD.')
 c=col('RT_'+bid+'_COLLISION');root=empty('COLLISION_'+bid,c,loc=(*anchor,0));cg=collections.defaultdict(list)
 for o in bpy.data.collections['80_COLLISION_CANDIDATES'].objects:
  if o.name.startswith('COL_'+bid+'_'):cg[o.name].append(o)
 obs=merged(cg,c,root,anchor,bid+'_COLLISION',True);register(bid,'Collision',c,obs,f'glb/collision/{bid}_Collision.glb',False,'Existing closed building-mass collision candidates only, excludes props and soft vegetation; no interior access')
 print('DISTRICT_BUILT',bid,len(S.objects),time.time()-START,flush=True)
 # Useful stage recovery without overwriting the authoring source.
 if bid in ['B4','D4']:bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_Town_Runtime_stage.blend'),compress=True)
# Source hierarchy no longer needed; remove old scene and only its unused objects/collections.
bpy.data.scenes.remove(OLD)
keep=set()
def walk(c):
 keep.add(c)
 for cc in c.children:walk(cc)
walk(S.collection)
for c in list(bpy.data.collections):
 if c not in keep:bpy.data.collections.remove(c)
keepobjects=set(S.objects)
for o in list(bpy.data.objects):
 if o not in keepobjects:bpy.data.objects.remove(o)
for ds in [bpy.data.meshes,bpy.data.materials,bpy.data.images,bpy.data.curves]:
 for d in ds:d.use_fake_user=False
bpy.data.orphans_purge(do_recursive=True)
for im in bpy.data.images:
 if im.source=='FILE' and not im.packed_file:im.pack()
for e in EXPORTS:
 c=bpy.data.collections[e['collection']];c.hide_render=not e['recommended_default'];c.hide_viewport=not e['recommended_default']
S['source_authoring_sha256']=SOURCE_HASH;S['lod_contract']='Default WORLD plus16 Scene_LOD1. LOD0/LOD2 architectural replacements are mutually exclusive with district ARCH_LOD1. STATIC stays loaded. Collision proxies are separate and hidden.'
S['runtime_status']='Generic exchange preparation; no rendered FPS or target-engine acceptance.'
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT/'Sunward_Town_Runtime_v01.blend'),compress=True)
manifest={'schema':'sunward.partitioned-town-glb.v1','source_authoring':str(AUTHOR.relative_to(PROJECT)),'source_authoring_sha256':SOURCE_HASH,'runtime_source':'Sunward_Town_Runtime_v01.blend','coordinate_system':'Blender Z-up metres -> glTF Y-up [x,z,-y]; district roots preserve global town placement','default_partition_ids':['WORLD']+[p['id'] for p in P['parcels']],'entries':EXPORTS,'assets':EXPORTS,'lod_activation':'Load recommended_default entries only. A district LOD0/LOD2 file contains ARCH replacement only; hide matching ARCH_{district}_LOD1, retain STATIC_{district}. Never stack LOD variants.','collision_scope':'Separate original building-mass candidates plus full continuous WORLD support geometry. Props and vegetation are not provided as district collision proxy candidates. Do not treat this as a complete physics/navmesh system.'}
json.dump(manifest,open(ROOT/'manifest.json','w'),indent=2)
json.dump({'source_images':len(imagekeys),'retained_unique_pixel_colorspace_images':len(imagecanonical),'image_remaps':imchanges,'source_materials':len(matcanonical)+len(matchanges),'unique_material_graphs':len(matcanonical),'material_remaps':matchanges,'pixel_hash_note':'float32 decoded pixel buffers plus dimensions/channels/colorspace/alpha interpretation; not names or packed byte hash','merges':MERGES,'degenerate_triangle_cleanup':DEGENERATE_REMOVALS,'transform_method':'Explicit authored matrix_basis and parent chain; no hidden-depsgraph matrix_world cache','source_authoring_unchanged':hashlib.sha256(AUTHOR.read_bytes()).hexdigest()==SOURCE_HASH},open(ROOT/'evidence/runtime_copy_build.json','w'),indent=2)
print('RUNTIME_COPY_COMPLETE',len(EXPORTS),len(S.objects),time.time()-START,flush=True)
