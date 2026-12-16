from pathlib import Path
import json,hashlib,struct,collections
ROOT=Path(__file__).resolve().parents[1];m=json.load(open(ROOT/'manifest.json'));rows=m['entries'];stats={};images={};payload_instances=[];default_images=set();materials=set();default_materials=set();bufferbytes=collections.Counter();vertexrecords=collections.Counter();image_rgba=collections.Counter()
for level in sorted(set(x['level'] for x in rows)):
 t=[x for x in rows if x['level']==level];stats[level]={k:sum(x[k] for x in t) for k in ['file_bytes','mesh_objects','evaluated_triangles','source_vertices','exported_nodes','exported_meshes','exported_primitives','exported_materials','embedded_images']};stats[level]['file_count']=len(t)
for x in rows:
 raw=(ROOT/x['path']).read_bytes();assert hashlib.sha256(raw).hexdigest()==x['sha256'];l,t=struct.unpack_from('<II',raw,12);d=json.loads(raw[20:20+l]);binary=raw[28+l:];ibv=set()
 vertexrecords[x['level']]+=sum(d['accessors'][p['attributes']['POSITION']]['count'] for me in d.get('meshes',[]) for p in me['primitives'])
 for ma in d.get('materials',[]):
  materials.add(ma.get('name'))
  if x['recommended_default']:default_materials.add(ma.get('name'))
 for im in d.get('images',[]):
  ibv.add(im['bufferView']);v=d['bufferViews'][im['bufferView']];bb=binary[v.get('byteOffset',0):v.get('byteOffset',0)+v['byteLength']];h=hashlib.sha256(bb).hexdigest();images[h]=len(bb);payload_instances.append(len(bb))
  if x['recommended_default']:default_images.add(h)
 bufferbytes[x['level']]+=sum(v['byteLength'] for i,v in enumerate(d.get('bufferViews',[])) if i not in ibv)
 for im in x.get('source_images',[]):image_rgba[x['level']]+=im['size'][0]*im['size'][1]*4
unique_images={im['pixel_sha256']+'_'+im['color_space']:im for x in rows for im in x.get('source_images',[])}
summary={'by_level':stats,'gltf_position_vertex_records_by_level':dict(vertexrecords),'nonimage_buffer_view_bytes_by_level':dict(bufferbytes),'default_unique_material_names':len(default_materials),'all_unique_material_names':len(materials),'all_embedded_image_instances':len(payload_instances),'unique_encoded_image_payload_hashes':len(images),'encoded_image_payload_sum_bytes':sum(payload_instances),'unique_encoded_image_payload_bytes':sum(images.values()),'default_unique_encoded_image_payloads':len(default_images),'rgba8_no_mips_unique_source_images_estimate_bytes':sum(x['size'][0]*x['size'][1]*4 for x in unique_images.values()),'rgba8_no_mips_source_image_instances_estimate_bytes_by_level':dict(image_rgba),'source_authoring_sha256':m['source_authoring_sha256'],'runtime_source_sha256':m['runtime_source_sha256'],'notes':['Buffer-view bytes are serialized geometry storage, not actual engine RAM/VRAM. Engines can repack attributes and indices.','Texture RGBA8 figures are dimensional estimates only, excluding mipmaps, engine compression, image caches and resource sharing. Source 16-bit PNG files do not dictate target GPU format.','GLB files embed independent texture payloads; exact source dedup does not guarantee engine cross-file texture/resource sharing.','Primitive count is a potential render-submission count, not a measured draw-call/FPS result.','Merged geometry expands shared source instances; reduced object count trades increased unique geometry memory for fewer scene nodes.']}
(ROOT/'evidence/export_statistics.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary,indent=2))
