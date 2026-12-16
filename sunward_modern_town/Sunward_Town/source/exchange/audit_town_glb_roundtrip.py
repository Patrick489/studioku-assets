"""Independent GLB binary + actual Blender re-import audit. Never edits authoring source.

Run: blender -b -t 2 --python source/audit_town_glb_roundtrip.py --
     --manifest runtime/town_glb_v01/manifest.json [--match B2_LOD1] [--resume]

Each GLB is imported into a new factory-empty scene. Default importer vertex
welding is explicitly disabled: GPU seam-split vertices are not source vertices.
"""
from pathlib import Path
import argparse
import base64
import collections
import datetime
import gc
import hashlib
import json
import math
import struct
import sys
import time
import traceback

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

ROOT = Path(__file__).resolve().parents[1]
DTYPES = {5120: '<i1', 5121: '<u1', 5122: '<i2', 5123: '<u2', 5125: '<u4', 5126: '<f4'}
WIDTHS = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT2': 4, 'MAT3': 9, 'MAT4': 16}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pixel_signatures(im):
    values = np.empty(len(im.pixels), dtype=np.float32)
    im.pixels.foreach_get(values)
    values = values.reshape(-1, im.channels)
    return {'name': im.name, 'size': list(im.size), 'channels': im.channels,
            'color_space': im.colorspace_settings.name,
            'pixel_sha256': hashlib.sha256(values.tobytes()).hexdigest(),
            'channel_sha256': [hashlib.sha256(values[:, i].copy().tobytes()).hexdigest() for i in range(im.channels)]}


def uv_summary(me):
    if not me.uv_layers:
        return None
    uv = me.uv_layers.active
    values = np.empty(len(uv.data) * 2, dtype=np.float32)
    uv.data.foreach_get('uv', values)
    values = values.reshape(-1, 2).astype(np.float64)
    return {'loop_count': len(values), 'finite': bool(np.isfinite(values).all()),
            'min': values.min(axis=0).tolist(), 'max': values.max(axis=0).tolist(),
            'mean': values.mean(axis=0).tolist(), 'mean_square': (values * values).mean(axis=0).tolist()}


def source_material_semantics(output_dir):
    images = {im.name: pixel_signatures(im) for im in bpy.data.images if im.type not in {'RENDER_RESULT', 'COMPOSITING'}}
    materials = {}
    mesh_uvs = {o.name: uv_summary(o.data) for o in bpy.context.scene.objects if o.type == 'MESH'}
    def upstream_images(socket, seen=None):
        seen = set() if seen is None else seen
        out = set()
        for link in socket.links:
            node = link.from_node
            if node.as_pointer() in seen:
                continue
            seen.add(node.as_pointer())
            if node.type == 'TEX_IMAGE' and node.image:
                out.add(node.image.name)
            for input_socket in node.inputs:
                out.update(upstream_images(input_socket, seen))
        return out
    for mat in bpy.data.materials:
        if not mat.use_nodes:
            continue
        principled = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if not principled:
            continue
        sockets = {}
        for key in ('Base Color', 'Metallic', 'Roughness', 'IOR', 'Alpha', 'Transmission Weight', 'Normal', 'Emission Color'):
            if key not in principled.inputs:
                continue
            socket = principled.inputs[key]
            value = socket.default_value
            value = list(value) if hasattr(value, '__iter__') else float(value)
            sockets[key] = {'linked': socket.is_linked, 'default_value': value,
                            'images': sorted(upstream_images(socket))}
        materials[mat.name] = sockets
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / 'source_material_semantics.json'
    path.write_text(json.dumps({'source_blend': bpy.data.filepath, 'source_blend_sha256': sha(Path(bpy.data.filepath)),
                               'materials': materials, 'images': images, 'mesh_uv_summaries': mesh_uvs}, indent=2))
    print('SOURCE_MATERIAL_SEMANTICS ' + str(path), flush=True)


def load_glb(path):
    data = path.read_bytes()
    magic, version, total = struct.unpack_from('<4sII', data)
    assert magic == b'glTF' and version == 2 and total == len(data), 'Invalid GLB header'
    offset, chunks = 12, []
    while offset < len(data):
        length, kind = struct.unpack_from('<II', data, offset)
        assert length % 4 == 0 and offset + 8 + length <= len(data), 'Invalid GLB chunk'
        chunks.append((kind, data[offset + 8:offset + 8 + length]))
        offset += 8 + length
    assert offset == len(data) and chunks[0][0] == 0x4E4F534A, 'JSON chunk must be first'
    doc = json.loads(chunks[0][1])
    assert doc['asset']['version'] == '2.0', 'Not glTF 2.0'
    bins = [blob for kind, blob in chunks if kind == 0x004E4942]
    assert len(bins) == 1 and len(doc.get('buffers', [])) == 1, 'Expected one embedded buffer'
    assert not doc['buffers'][0].get('uri'), 'External buffer is not self-contained'
    assert doc['buffers'][0]['byteLength'] <= len(bins[0]), 'Truncated embedded buffer'
    return doc, bins[0]


def accessor(doc, binary, index):
    a = doc['accessors'][index]
    assert not a.get('sparse'), 'Sparse accessor unsupported by this audit'
    view = doc['bufferViews'][a['bufferView']]
    assert view['buffer'] == 0
    dtype = np.dtype(DTYPES[a['componentType']])
    width = WIDTHS[a['type']]
    stride = view.get('byteStride', dtype.itemsize * width)
    offset = view.get('byteOffset', 0) + a.get('byteOffset', 0)
    needed = (a['count'] - 1) * stride + dtype.itemsize * width if a['count'] else 0
    assert a.get('byteOffset', 0) + needed <= view['byteLength'], 'Accessor exceeds bufferView'
    arr = np.ndarray((a['count'], width), dtype=dtype, buffer=binary,
                     offset=offset, strides=(stride, dtype.itemsize))
    assert np.isfinite(arr).all(), 'Non-finite accessor values'
    return arr


def transform(node):
    if 'matrix' in node:
        return np.array(node['matrix'], dtype=np.float64).reshape(4, 4).T
    t = Vector(node.get('translation', [0, 0, 0]))
    r = node.get('rotation', [0, 0, 0, 1])
    q = Quaternion((r[3], r[0], r[1], r[2]))
    s = Vector(node.get('scale', [1, 1, 1]))
    return np.array(Matrix.LocRotScale(t, q, s), dtype=np.float64)


def image_payload(doc, binary, im):
    if 'bufferView' in im:
        v = doc['bufferViews'][im['bufferView']]
        return binary[v.get('byteOffset', 0):v.get('byteOffset', 0) + v['byteLength']]
    assert im.get('uri', '').startswith('data:'), 'External image URI'
    header, payload = im['uri'].split(',', 1)
    assert ';base64' in header, 'Unsupported data image URI'
    return base64.b64decode(payload)


def collect_texture_indices(value):
    out = []
    if isinstance(value, dict):
        for k, v in value.items():
            if k.endswith('Texture') and isinstance(v, dict) and 'index' in v:
                out.append(v['index'])
            else:
                out.extend(collect_texture_indices(v))
    elif isinstance(value, list):
        for v in value:
            out.extend(collect_texture_indices(v))
    return out


def audit_binary(doc, binary, collision):
    errors, warnings, per_mesh = [], [], []
    positions, position_accessors = {}, set()
    for mi, mesh in enumerate(doc.get('meshes', [])):
        stats = {'name': mesh.get('name'), 'primitive_count': 0, 'triangles': 0,
                 'gpu_vertices_per_primitive_sum': 0, 'referenced_gpu_vertices_per_primitive_sum': 0,
                 'zero_area_triangles': 0, 'uv_missing_primitives': [], 'material_indices': []}
        points = []
        for pi, prim in enumerate(mesh['primitives']):
            label = '%s/primitive_%d' % (mesh.get('name', mi), pi)
            assert prim.get('mode', 4) == 4, 'Expected TRIANGLES: ' + label
            attrs = prim['attributes']
            assert 'POSITION' in attrs, 'Missing POSITION: ' + label
            p = accessor(doc, binary, attrs['POSITION'])
            position_accessors.add(attrs['POSITION'])
            if 'indices' in prim:
                indices = accessor(doc, binary, prim['indices']).ravel()
            else:
                indices = np.arange(len(p), dtype=np.uint32)
            assert len(indices) % 3 == 0, 'Invalid triangle indices: ' + label
            assert len(indices) and int(indices.max()) < len(p), 'Index out of range: ' + label
            for semantic, ai in attrs.items():
                att = accessor(doc, binary, ai)
                assert len(att) == len(p), 'Attribute count mismatch: ' + label + '/' + semantic
            if 'NORMAL' not in attrs:
                errors.append('Missing NORMAL: ' + label)
            if 'TEXCOORD_0' not in attrs and not collision:
                stats['uv_missing_primitives'].append(label)
            if 'material' not in prim and not collision:
                errors.append('Missing material: ' + label)
            elif 'material' in prim:
                assert 0 <= prim['material'] < len(doc.get('materials', []))
                stats['material_indices'].append(prim['material'])
            tri = p[indices.reshape(-1, 3)].astype(np.float64)
            areas2 = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
            stats['zero_area_triangles'] += int((areas2 < 1e-12).sum())
            stats['triangles'] += len(indices) // 3
            stats['primitive_count'] += 1
            stats['gpu_vertices_per_primitive_sum'] += len(p)
            stats['referenced_gpu_vertices_per_primitive_sum'] += len(np.unique(indices))
            points.append(p[np.unique(indices)])
        stats['material_indices'] = sorted(set(stats['material_indices']))
        positions[mi] = np.concatenate(points, axis=0)
        per_mesh.append(stats)

    nodes = doc.get('nodes', [])
    scene_index = doc.get('scene', 0)
    roots = doc['scenes'][scene_index].get('nodes', [])
    visited, reachable_mesh_nodes, parent_pairs = [], [], []
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    def walk(ni, parent, ancestor):
        nonlocal low, high
        assert ni not in ancestor, 'Cycle in glTF nodes'
        node = nodes[ni]
        world = parent @ transform(node)
        visited.append(ni)
        if 'mesh' in node:
            mi = node['mesh']
            p = positions[mi]
            q = p @ world[:3, :3].T + world[:3, 3]
            low, high = np.minimum(low, q.min(axis=0)), np.maximum(high, q.max(axis=0))
            reachable_mesh_nodes.append((ni, mi))
        for child in node.get('children', []):
            parent_pairs.append((nodes[child].get('name', str(child)), node.get('name', str(ni))))
            walk(child, world, ancestor | {ni})
    for ri in roots:
        walk(ri, np.eye(4), set())
    assert reachable_mesh_nodes, 'No mesh nodes in active glTF scene'
    if len(set(visited)) != len(visited):
        errors.append('Scene graph references node more than once')
    # Exact axis map glTF Y-up (x,y,z) -> Blender Z-up (x,-z,y).
    bounds_zup = [[float(low[0]), float(-high[2]), float(low[1])],
                  [float(high[0]), float(-low[2]), float(high[1])]]
    images = []
    for ii, im in enumerate(doc.get('images', [])):
        payload = image_payload(doc, binary, im)
        signature_ok = payload.startswith(b'\x89PNG\r\n\x1a\n') or payload.startswith(b'\xff\xd8\xff')
        if not signature_ok:
            errors.append('Unrecognized embedded PNG/JPEG image %d' % ii)
        images.append({'index': ii, 'name': im.get('name'), 'mime_type': im.get('mimeType'),
                       'byte_length': len(payload), 'sha256': hashlib.sha256(payload).hexdigest()})
    materials = []
    for ii, mat in enumerate(doc.get('materials', [])):
        textures = sorted(set(collect_texture_indices(mat)))
        image_indices = []
        for ti in textures:
            tex = doc['textures'][ti]
            assert 'source' in tex, 'Expected normal embedded texture source'
            assert 0 <= tex['source'] < len(images), 'Invalid image source'
            image_indices.append(tex['source'])
        materials.append({'index': ii, 'name': mat.get('name'), 'image_indices': sorted(set(image_indices)),
                          'alpha_mode': mat.get('alphaMode', 'OPAQUE'),
                          'double_sided': mat.get('doubleSided', False),
                          'pbr': mat.get('pbrMetallicRoughness', {})})
    for stats in per_mesh:
        if stats['zero_area_triangles']:
            errors.append('Zero-area triangles: %s = %d' % (stats['name'], stats['zero_area_triangles']))
        if stats['uv_missing_primitives']:
            errors.append('Missing TEXCOORD_0: ' + ', '.join(stats['uv_missing_primitives']))
    totals = {'mesh_definitions': len(per_mesh), 'mesh_node_instances': len(reachable_mesh_nodes),
              'stored_primitive_count': sum(m['primitive_count'] for m in per_mesh),
              'instance_expanded_primitive_count': sum(per_mesh[mi]['primitive_count'] for _, mi in reachable_mesh_nodes),
              'stored_triangles': sum(m['triangles'] for m in per_mesh),
              'instance_expanded_triangles': sum(per_mesh[mi]['triangles'] for _, mi in reachable_mesh_nodes),
              'gpu_vertices_unique_POSITION_accessor_elements': sum(doc['accessors'][i]['count'] for i in position_accessors),
              'gpu_vertices_per_primitive_sum': sum(m['gpu_vertices_per_primitive_sum'] for m in per_mesh),
              'instance_expanded_referenced_gpu_vertices': sum(per_mesh[mi]['referenced_gpu_vertices_per_primitive_sum'] for _, mi in reachable_mesh_nodes)}
    return {'errors': errors, 'warnings': warnings, 'counts': totals, 'bounds_gltf_yup': [low.tolist(), high.tolist()],
            'bounds_blender_zup': bounds_zup, 'root_nodes': [nodes[i].get('name', str(i)) for i in roots],
            'node_parent_pairs': parent_pairs, 'per_mesh': per_mesh, 'materials': materials, 'images': images,
            'extensions_used': doc.get('extensionsUsed', []), 'extensions_required': doc.get('extensionsRequired', [])}


def first_value(row, keys):
    for key in keys:
        if key in row:
            return row[key]
    for nested in ('source', 'runtime', 'stats', 'source_stats', 'runtime_stats'):
        if isinstance(row.get(nested), dict):
            for key in keys:
                if key in row[nested]:
                    return row[nested][key]
    return None


def row_path(row):
    return first_value(row, ('path', 'file', 'glb_path', 'relative_path'))


def manifest_rows(manifest):
    if isinstance(manifest, list):
        return manifest
    for key in ('entries', 'assets', 'files', 'exports', 'artifacts', 'deliverables'):
        if isinstance(manifest.get(key), list):
            return manifest[key]
    raise ValueError('Manifest must be list or have a files/exports/artifacts/deliverables list')


def path_for(row, manifest_path):
    name = row_path(row)
    assert isinstance(name, str), 'Missing row GLB path'
    p = Path(name)
    for candidate in (p, manifest_path.parent / p, ROOT / p):
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(name)


def roundtrip(row, path, output_dir, save_representative, source_semantics=None):
    started = time.time()
    collision = 'collision' in str(row.get('level', '')).lower() or '/collision/' in str(path).lower()
    doc, binary = load_glb(path)
    gltf = audit_binary(doc, binary, collision)
    errors = list(gltf['errors'])
    warnings = list(gltf['warnings'])
    if row.get('sha256') and sha(path) != row['sha256']:
        errors.append('GLB SHA256 differs from final export manifest')
    if row.get('file_bytes') and path.stat().st_size != row['file_bytes']:
        errors.append('GLB byte length differs from final export manifest')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.threads_mode = 'FIXED'
    scene.render.threads = 2
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    result = bpy.ops.import_scene.gltf(filepath=str(path), merge_vertices=False,
                                     import_shading='NORMALS', import_pack_images=True)
    if result != {'FINISHED'}:
        errors.append('Blender import did not finish: ' + str(result))
    objects = [o for o in scene.objects if o.type == 'MESH']
    unique_meshes = {o.data.as_pointer(): o.data for o in objects}
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    mesh_metrics, zero_area, uv_missing, nonfinite, materialless = {}, [], [], [], []
    for ptr, me in unique_meshes.items():
        vs = np.empty(len(me.vertices) * 3, dtype=np.float32)
        me.vertices.foreach_get('co', vs)
        vs = vs.reshape(-1, 3).astype(np.float64)
        me.calc_loop_triangles()
        inds = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
        me.loop_triangles.foreach_get('vertices', inds)
        tri = vs[inds.reshape(-1, 3)]
        area2 = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1)
        bad = int((area2 < 1e-12).sum())
        if bad:
            zero_area.append({'mesh': me.name, 'triangles': bad})
        if not np.isfinite(vs).all():
            nonfinite.append(me.name)
        if not me.uv_layers and not collision:
            uv_missing.append(me.name)
        for uv in me.uv_layers:
            values = np.empty(len(uv.data) * 2, dtype=np.float32)
            uv.data.foreach_get('uv', values)
            if not np.isfinite(values).all():
                nonfinite.append(me.name + '/UV/' + uv.name)
        if not collision and not me.materials:
            materialless.append(me.name)
        mesh_metrics[ptr] = {'vertices': len(me.vertices), 'triangles': len(me.loop_triangles), 'positions': vs}
    object_world_bounds = {}
    for obj in objects:
        coords = mesh_metrics[obj.data.as_pointer()]['positions']
        matrix = np.array(obj.matrix_world, dtype=np.float64)
        world = coords @ matrix[:3, :3].T + matrix[:3, 3]
        object_world_bounds[obj.name] = [world.min(axis=0), world.max(axis=0)]
        low, high = np.minimum(low, world.min(axis=0)), np.maximum(high, world.max(axis=0))
    bounds = [low.tolist(), high.tolist()]
    triangles = sum(mesh_metrics[o.data.as_pointer()]['triangles'] for o in objects)
    vertices = sum(mesh_metrics[o.data.as_pointer()]['vertices'] for o in objects)
    binary_bounds_error = float(np.max(np.abs(np.array(bounds) - gltf['bounds_blender_zup'])))
    source_bounds = first_value(row, ('bounds_blender_zup', 'bounds_zup_m', 'bounds_zup', 'bounds'))
    source_triangles = first_value(row, ('evaluated_triangles', 'source_triangles', 'triangles', 'expanded_triangles'))
    source_vertices = first_value(row, ('source_vertices', 'source_vertex_count', 'vertices'))
    source_objects = first_value(row, ('runtime_mesh_objects', 'mesh_objects', 'source_objects'))
    source_bounds_error = None
    district_placement = None
    if source_bounds is None:
        errors.append('Manifest missing Blender Z-up bounds baseline')
    else:
        assert np.array(source_bounds).shape == (2, 3), 'Unexpected source bounds format'
        source_bounds_error = float(np.max(np.abs(np.array(bounds) - source_bounds)))
        if source_bounds_error > 1e-4:
            errors.append('Source bounds mismatch %.9f m' % source_bounds_error)
    if source_triangles is None:
        errors.append('Manifest missing source triangle baseline')
    elif triangles != int(source_triangles):
        errors.append('Triangle mismatch: source=%s imported=%s' % (source_triangles, triangles))
    if triangles != gltf['counts']['instance_expanded_triangles']:
        errors.append('Triangle mismatch between GLB binary and actual Blender import')
    if len(objects) != gltf['counts']['mesh_node_instances']:
        errors.append('Mesh object count mismatch between GLB binary and Blender import')
    if source_objects is not None and len(objects) != source_objects:
        errors.append('Mesh object count mismatch: source=%s imported=%s' % (source_objects, len(objects)))
    if vertices != gltf['counts']['instance_expanded_referenced_gpu_vertices']:
        errors.append('Imported unmerged vertices differ from referenced primitive vertices')
    if binary_bounds_error > 1e-4:
        errors.append('GLB axis/transform bounds mismatch %.9f m' % binary_bounds_error)
    contract_path = ROOT / 'production/town/evidence/lod_district_contract.json'
    district_id = row.get('id')
    if contract_path.exists() and district_id:
        contract = json.loads(contract_path.read_text())
        if district_id in contract:
            x, y, w, h = contract[district_id]['bounds']
            margin = 1.0
            def has_arch_ancestor(obj):
                parent = obj.parent
                while parent:
                    if parent.name.startswith('ARCH_' + district_id + '_'):
                        return True
                    parent = parent.parent
                return False
            placement_objects = objects if collision else [o for o in objects if has_arch_ancestor(o)]
            assert placement_objects, 'No architectural objects for independent parcel placement audit'
            placement_low = np.min([object_world_bounds[o.name][0] for o in placement_objects], axis=0)
            placement_high = np.max([object_world_bounds[o.name][1] for o in placement_objects], axis=0)
            okay = placement_low[0] >= x - margin and placement_low[1] >= y - margin and placement_high[0] <= x + w + margin and placement_high[1] <= y + h + margin
            district_placement = {'independent_source': str(contract_path.relative_to(ROOT)),
                                  'scope': 'building collision meshes' if collision else 'ARCH parent meshes; static trees and landscape may overhang parcel edges',
                                  'planned_xy_rect_m': [x, y, x + w, y + h], 'tolerance_m': margin,
                                  'actual_architecture_xy_bounds_m': [float(placement_low[0]), float(placement_low[1]), float(placement_high[0]), float(placement_high[1])],
                                  'whole_partition_xy_bounds_including_static_m': [float(low[0]), float(low[1]), float(high[0]), float(high[1])],
                                  'pass': bool(okay)}
            if not okay:
                errors.append('District placement outside independently approved plan parcel: ' + district_id)
    for name, entries in (('Zero-area triangles after import', zero_area), ('Missing UV after import', uv_missing),
                          ('Non-finite geometry or UV', nonfinite), ('Missing materials after import', materialless)):
        if entries:
            errors.append(name + ': ' + str(entries[:10]))
    imported_images, image_hash_by_pointer = [], {}
    for im in bpy.data.images:
        if im.type in {'RENDER_RESULT', 'COMPOSITING'}:
            continue
        digest = hashlib.sha256(bytes(im.packed_file.data)).hexdigest() if im.packed_file else None
        image_hash_by_pointer[im.as_pointer()] = digest
        imported_images.append(dict(pixel_signatures(im), packed=bool(im.packed_file),
                                    sha256=digest, has_data=im.has_data))
        if not im.packed_file or min(im.size) <= 0:
            errors.append('Imported image missing packed data or dimensions: ' + im.name)
    binary_hashes = {im['sha256'] for im in gltf['images']}
    imported_hashes = {im['sha256'] for im in imported_images}
    if not binary_hashes.issubset(imported_hashes):
        errors.append('Embedded image bytes missing or altered after import: ' + str(sorted(binary_hashes - imported_hashes)))
    imported_materials = []
    for mat in bpy.data.materials:
        node_images = [n.image for n in mat.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image] if mat.use_nodes else []
        principled = next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if mat.use_nodes else None
        pbr_values = {k: {'value': float(principled.inputs[k].default_value), 'linked': principled.inputs[k].is_linked}
                      for k in ('Metallic', 'Roughness', 'IOR', 'Alpha', 'Transmission Weight') if principled and k in principled.inputs}
        imported_materials.append({'name': mat.name, 'use_nodes': mat.use_nodes, 'principled': pbr_values,
                                   'images': [im.name for im in node_images],
                                   'image_sha256': sorted(set(image_hash_by_pointer.get(im.as_pointer()) for im in node_images))})
    for mat in gltf['materials']:
        name = mat['name'] or 'Material_%d' % mat['index']
        matches = [m for m in imported_materials if m['name'] == name]
        if not matches:
            errors.append('glTF material absent after import: ' + name)
            continue
        expected_images = {gltf['images'][i]['sha256'] for i in mat['image_indices']}
        actual_images = set(matches[0]['image_sha256'])
        if not expected_images.issubset(actual_images):
            errors.append('Material texture connection missing after import: ' + name)
    expected_material_names = set(row.get('material_names', []))
    gltf_material_names = {m['name'] for m in gltf['materials']}
    if expected_material_names and expected_material_names != gltf_material_names:
        errors.append('Source material set mismatch: missing=%s extra=%s' %
                      (sorted(expected_material_names - gltf_material_names), sorted(gltf_material_names - expected_material_names)))
    source_fidelity = []
    source_uv_fidelity = []
    if source_semantics and not collision:
        imported_by_name = {m['name']: m for m in imported_materials}
        images_by_sha = {m['sha256']: m for m in imported_images}
        for mat_index, gm in enumerate(doc.get('materials', [])):
            name = gm.get('name', 'Material_%d' % mat_index)
            sm = source_semantics['materials'].get(name)
            if sm is None:
                errors.append('Missing source material semantics: ' + name)
                continue
            pbr = gm.get('pbrMetallicRoughness', {})
            ext = gm.get('extensions', {})
            scalars = {'Metallic': pbr.get('metallicFactor', 1.0), 'Roughness': pbr.get('roughnessFactor', 1.0),
                       'IOR': ext.get('KHR_materials_ior', {}).get('ior', 1.5),
                       'Alpha': pbr.get('baseColorFactor', [1, 1, 1, 1])[3],
                       'Transmission Weight': ext.get('KHR_materials_transmission', {}).get('transmissionFactor', 0.0)}
            roles = {'Base Color': pbr.get('baseColorTexture'), 'Roughness': pbr.get('metallicRoughnessTexture'),
                     'Metallic': pbr.get('metallicRoughnessTexture'), 'Normal': gm.get('normalTexture'),
                     'Emission Color': gm.get('emissiveTexture'),
                     'Alpha': pbr.get('baseColorTexture'),
                     'Transmission Weight': ext.get('KHR_materials_transmission', {}).get('transmissionTexture')}
            record = {'name': name, 'scalar_checks': [], 'texture_checks': []}
            for key, actual in scalars.items():
                if key not in sm or sm[key]['linked']:
                    continue
                expected = sm[key]['default_value']
                imported = imported_by_name.get(name, {}).get('principled', {}).get(key, {}).get('value')
                okay = abs(expected - actual) < 1e-6 and imported is not None and abs(expected - imported) < 1e-6
                record['scalar_checks'].append({'property': key, 'source': expected, 'glb': actual, 'reimport': imported, 'pass': okay})
                if not okay:
                    errors.append('Source/GLB/import scalar mismatch %s/%s: %s, %s, %s' % (name, key, expected, actual, imported))
            for role, socket in sm.items():
                if not socket['images']:
                    continue
                texture = roles.get(role)
                if not texture:
                    errors.append('Source texture role missing from GLB: %s/%s' % (name, role))
                    continue
                image_index = doc['textures'][texture['index']]['source']
                actual_image = images_by_sha[gltf['images'][image_index]['sha256']]
                for source_name in socket['images']:
                    source_image = source_semantics['images'][source_name]
                    size_ok = source_image['size'] == actual_image['size']
                    if role == 'Roughness':
                        content_ok = actual_image['channel_sha256'][1] in source_image['channel_sha256'][:3]
                        method = 'roughness G channel matches source scalar channel'
                    elif role == 'Metallic':
                        content_ok = actual_image['channel_sha256'][2] in source_image['channel_sha256'][:3]
                        method = 'metallic B channel matches source scalar channel'
                    else:
                        count = 4 if role == 'Alpha' else 3
                        content_ok = source_image['channel_sha256'][:count] == actual_image['channel_sha256'][:count]
                        method = 'decoded source and imported RGB channel hashes' if count == 3 else 'decoded RGBA channel hashes'
                    check = {'role': role, 'source_image': source_name, 'glb_image': gltf['images'][image_index]['name'],
                             'imported_image': actual_image['name'], 'same_dimensions': size_ok,
                             'decoded_pixels_match': content_ok, 'method': method, 'pass': size_ok and content_ok}
                    record['texture_checks'].append(check)
                    if not size_ok or not content_ok:
                        errors.append('Source texture pixel mismatch %s/%s/%s -> %s' % (name, role, source_name, actual_image['name']))
            source_fidelity.append(record)
        for obj in objects:
            source_uv = source_semantics.get('mesh_uv_summaries', {}).get(obj.name)
            actual_uv = uv_summary(obj.data)
            if source_uv is None:
                errors.append('Missing source UV baseline for object: ' + obj.name)
                continue
            # Triangulated runtime source and reimport have the same corner count.
            # Compare order-independent moments; glTF writes V as 1-V, so float
            # roundtrip tolerance is necessary, and this is not a per-corner proof.
            okay = actual_uv is not None and source_uv['loop_count'] == actual_uv['loop_count']
            maximum = 0.0
            if okay:
                for key in ('min', 'max', 'mean', 'mean_square'):
                    expected, actual = np.array(source_uv[key]), np.array(actual_uv[key])
                    difference = float(np.max(np.abs(expected - actual)))
                    maximum = max(maximum, difference)
                    tolerance = 1e-5 * max(1.0, float(np.max(np.abs(expected))))
                    okay = okay and difference <= tolerance
            source_uv_fidelity.append({'object': obj.name, 'source': source_uv, 'reimport': actual_uv,
                                       'maximum_statistic_difference': maximum, 'pass': bool(okay)})
            if not okay:
                errors.append('Source/reimport UV corner count or range/moment mismatch: ' + obj.name)
    elif not collision and row.get('source_images'):
        warnings.append('Source image baseline exists but extended source semantics not supplied; no source-to-GLB pixel fidelity claim')
    node_names = {o.name for o in scene.objects}
    for root in gltf['root_nodes']:
        if root not in node_names:
            errors.append('Root node missing after import: ' + root)
    district = row.get('id')
    if district and district != 'WORLD' and row.get('level') == 'Scene_LOD1':
        for expected in ('ARCH_%s_LOD1' % district, 'STATIC_%s' % district):
            if expected not in node_names:
                errors.append('Expected LOD/static switching parent missing: ' + expected)
    parent_errors = []
    for child, parent in gltf['node_parent_pairs']:
        ob = scene.objects.get(child)
        if not ob or not ob.parent or ob.parent.name != parent:
            parent_errors.append([child, parent])
    if parent_errors:
        errors.append('Parent hierarchy mismatch: ' + str(parent_errors[:10]))
    saved = None
    if save_representative:
        representative = output_dir / 'B2_LOD1_actual_glb_reimport.blend'
        bpy.ops.wm.save_as_mainfile(filepath=str(representative), check_existing=False)
        saved = str(representative.relative_to(ROOT))
    item = {'file': str(path.relative_to(ROOT)), 'sha256': sha(path), 'file_bytes': path.stat().st_size,
            'audited_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'audit_script_sha256': sha(Path(__file__)),
            'source_runtime_sha256_at_audit': source_semantics.get('source_blend_sha256') if source_semantics else None,
            'collision': collision, 'source_manifest_row': row,
            'source_baseline': {'triangles': source_triangles, 'vertices': source_vertices,
                                'mesh_objects_field': source_objects, 'bounds_blender_zup': source_bounds},
            'glb_binary': gltf, 'actual_blender_reimport': {
                'mesh_objects': len(objects), 'unique_meshes': len(unique_meshes), 'triangles_expanded': triangles,
                'vertices_expanded_seam_split_not_source': vertices,
                'unique_mesh_vertices_seam_split_not_source': sum(m['vertices'] for m in mesh_metrics.values()),
                'bounds_blender_zup': bounds, 'source_bounds_error_m': source_bounds_error,
                'binary_to_import_bounds_error_m': binary_bounds_error, 'missing_uv': uv_missing,
                'zero_area_triangles': zero_area, 'nonfinite': nonfinite, 'materials': imported_materials,
                'images': imported_images, 'representative_blend': saved},
            'source_material_fidelity': source_fidelity,
            'source_uv_fidelity': source_uv_fidelity,
            'independent_district_placement': district_placement,
            'errors': errors, 'warnings': warnings, 'pass': not errors, 'elapsed_seconds': round(time.time() - started, 3)}
    return item


def save_report(path, manifest_path, results, expected_count, completed):
    passed = sum(r.get('pass', False) for r in results)
    report = {'schema': 'sunward.town-glb-roundtrip-audit.v1',
              'generated_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
              'blender_version': bpy.app.version_string, 'audit_script_sha256': sha(Path(__file__)),
              'manifest': str(manifest_path.relative_to(ROOT)), 'manifest_sha256': sha(manifest_path),
              'import_options': {'factory_empty_scene_each_file': True, 'merge_vertices': False,
                                 'import_shading': 'NORMALS', 'import_pack_images': True, 'threads': 2},
              'expected_file_count': expected_count, 'audited_file_count': len(results), 'passed_file_count': passed,
              'failed_file_count': len(results) - passed, 'completed': completed,
              'pass': completed and len(results) == expected_count and passed == expected_count,
              'counting_notes': [
                  'Triangle counts are expanded by every reachable mesh-node instance in the active glTF scene.',
                  'glTF primitive count is a serialized material/mesh partition count, not a measured engine draw-call count.',
                  'GPU POSITION accessor elements and per-primitive vertices include UV/normal/material seam splits; they are not Blender authoring-source vertices.',
                  'Actual reimport vertices are counted with merge_vertices=False; source vertex totals are reported only when supplied by the manifest.',
                  'Unique POSITION accessor counts avoid counting a shared accessor twice; per-primitive sums are separately identified.',
                  'Source/reimport UV comparison checks finite values, triangle-corner count and order-independent ranges and first/second moments; it is not a per-corner UV correspondence proof.',
                  'This checks binary contents and actual Blender reimport. No Unity, Unreal, runtime streaming, collision simulation or FPS validation is claimed.'],
              'results': results}
    tmp = path.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    tmp.replace(path)
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--manifest', default=str(ROOT / 'runtime/town_glb_v01/manifest.json'))
    parser.add_argument('--match')
    parser.add_argument('--resume', action='store_true')
    parser.add_argument('--collect-source-reference', action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    manifest_path = Path(args.manifest).resolve()
    output_dir = manifest_path.parent / 'qa'
    if args.collect_source_reference:
        source_material_semantics(output_dir)
        return
    manifest = json.loads(manifest_path.read_text())
    rows = [r for r in manifest_rows(manifest) if str(row_path(r)).lower().endswith('.glb')]
    if manifest_path.parent.name == 'town_glb_v01':
        districts = {letter + str(number) for letter in 'ABCD' for number in range(1, 5)}
        expected_pairs = {(d, level) for d in districts for level in ('Scene_LOD1', 'Scene_LOD2', 'Collision')}
        expected_pairs.update({(d, 'Scene_LOD0') for d in ('A3', 'B2', 'B3', 'C3')})
        expected_pairs.update({('WORLD', 'Scene_LOD1'), ('WORLD', 'Collision')})
        actual_pairs = {(r.get('id'), r.get('level')) for r in rows}
        assert len(rows) == 54 and actual_pairs == expected_pairs, 'Town manifest has missing/duplicate/unexpected partitions'
        assert len({row_path(r) for r in rows}) == 54, 'Duplicate town GLB paths'
        assert {path_for(r, manifest_path) for r in rows} == {p.resolve() for p in (manifest_path.parent / 'glb').rglob('*.glb')}, 'Unlisted or missing GLB file'
        full_manifest = json.loads((manifest_path.parent / 'manifest.json').read_text())
        assert sha(ROOT / full_manifest['source_authoring']) == full_manifest['source_authoring_sha256'], 'Frozen authoring source changed'
    if args.match:
        rows = [r for r in rows if args.match in str(row_path(r))]
    assert rows, 'No matching GLB manifest entries'
    output_dir.mkdir(parents=True, exist_ok=True)
    semantics_path = output_dir / 'source_material_semantics.json'
    source_semantics = json.loads(semantics_path.read_text()) if semantics_path.exists() else None
    if source_semantics:
        assert sha(Path(source_semantics['source_blend'])) == source_semantics['source_blend_sha256'], 'Source semantics refer to superseded runtime file; collect again'
    report_path = output_dir / ('roundtrip_validation_%s.json' % args.match if args.match else 'roundtrip_validation.json')
    results = []
    if args.resume and report_path.exists():
        old = json.loads(report_path.read_text())
        current_by_path = {str(path_for(row, manifest_path).relative_to(ROOT)): row for row in rows}
        previous_semantics_path = output_dir / 'source_material_semantics_previous.json'
        previous_semantics = json.loads(previous_semantics_path.read_text()) if previous_semantics_path.exists() else None
        material_baseline_unchanged = not source_semantics or (previous_semantics is not None and
            previous_semantics['materials'] == source_semantics['materials'] and previous_semantics['images'] == source_semantics['images'])
        for item in old.get('results', []):
            p = ROOT / item['file']
            current_row = current_by_path.get(item['file'])
            old_row = item.get('source_manifest_row', {})
            critical_keys = ('evaluated_triangles', 'source_vertices', 'mesh_objects', 'bounds_blender_zup',
                             'material_names', 'source_images', 'source_image_names')
            row_unchanged = current_row is not None and all(current_row.get(k) == old_row.get(k) for k in critical_keys)
            uv_baseline_unchanged = not source_semantics or all(
                entry['source'] == source_semantics.get('mesh_uv_summaries', {}).get(entry['object'])
                for entry in item.get('source_uv_fidelity', []))
            if item.get('pass') and row_unchanged and material_baseline_unchanged and uv_baseline_unchanged and p.is_file() and sha(p) == item['sha256']:
                item.setdefault('audit_script_sha256', old['audit_script_sha256'])
                item.setdefault('audited_at_utc', old['generated_at_utc'])
                item.setdefault('source_runtime_sha256_at_audit', previous_semantics.get('source_blend_sha256') if previous_semantics else None)
                item['verified_unchanged_since_prior_audit'] = True
                item['source_manifest_row'] = current_row
                results.append(item)
    done = {r['file'] for r in results}
    # Run representative B2 first so comparison rendering can proceed while remaining files are audited.
    rows.sort(key=lambda r: (0 if Path(str(row_path(r))).name == 'B2_LOD1.glb' else 1, str(row_path(r))))
    for index, row in enumerate(rows):
        path = path_for(row, manifest_path)
        key = str(path.relative_to(ROOT))
        if key in done:
            continue
        print('QA_BEGIN %d/%d %s' % (index + 1, len(rows), key), flush=True)
        try:
            item = roundtrip(row, path, output_dir, path.name == 'B2_LOD1.glb', source_semantics)
        except Exception as exc:
            item = {'file': key, 'sha256': sha(path), 'pass': False,
                    'errors': [repr(exc)], 'traceback': traceback.format_exc()}
        results.append(item)
        save_report(report_path, manifest_path, results, len(rows), False)
        print('QA_RESULT ' + json.dumps({'file': key, 'pass': item['pass'], 'errors': item.get('errors'),
              'representative_blend': item.get('actual_blender_reimport', {}).get('representative_blend')}, ensure_ascii=False), flush=True)
        bpy.ops.wm.read_factory_settings(use_empty=True)
        gc.collect()
    final = save_report(report_path, manifest_path, results, len(rows), True)
    print('QA_FINISHED ' + json.dumps({k: final[k] for k in ('audited_file_count', 'passed_file_count', 'failed_file_count', 'pass')}) + ' ' + str(report_path), flush=True)
    if not final['pass']:
        raise SystemExit(2)


if __name__ == '__main__':
    main()
