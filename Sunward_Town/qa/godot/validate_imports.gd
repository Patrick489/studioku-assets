extends SceneTree
# Real ResourceLoader/PackedScene validation. Never manufactures missing colliders.
# Run only through run_validation.py after recorded model-form approval.

const PhysicsProbe = preload("res://physics_probe.gd")
const StaticProxyAdapter = preload("res://static_proxy_adapter.gd")

var run_manifest: Dictionary = {}
var result: Dictionary = {}
var reports: Array = []

func _init() -> void:
    call_deferred("run_validation")

func vec(value: Vector3) -> Array:
    return [value.x, value.y, value.z]

func read_json(path: String) -> Variant:
    var f := FileAccess.open(path, FileAccess.READ)
    if f == null:
        return null
    return JSON.parse_string(f.get_as_text())

func run_validation() -> void:
    var parsed: Variant = read_json("res://validation_manifest.json")
    if not parsed is Dictionary or not parsed.get("approval_verified_by_runner", false):
        push_error("Missing runner manifest / approval gate; no asset has been loaded.")
        quit(3)
        return
    run_manifest = parsed
    result = {
        "engine": Engine.get_version_info(),
        "supported_gltf_extensions": Array(GLTFDocument.get_supported_gltf_extensions()),
        "utc": Time.get_datetime_string_from_system(true),
        "display_driver": DisplayServer.get_name(),
        "scope": "Actual Godot editor import and PackedScene resource/physics loading",
        "graphics_rendered": false,
        "graphics_performance_tested": false,
        "engine_certification": false,
        "source_manifest_sha256": run_manifest.get("source_manifest_sha256", ""),
        "assets": reports
    }
    for asset in run_manifest.get("assets", []):
        var report: Dictionary = await inspect_asset(asset)
        reports.append(report)
        print("VALIDATED ", asset.get("id", "?"), " ", report.get("status", "error"))
    # Scene variants and proxy files must align with their default district in global space.
    # This catches stale hidden-object transforms even when export/reimport bounds agree.
    var scene_defaults: Dictionary = {}
    for report in reports:
        if report.level == "Scene_LOD1" and report.has("bounds_godot_yup"):
            scene_defaults[report.id] = report
    for report in reports:
        if report.level not in ["Scene_LOD0", "Scene_LOD2", "Collision"] or not scene_defaults.has(report.id) or not report.has("bounds_godot_yup"):
            continue
        var reference: Dictionary = scene_defaults[report.id]
        var tolerance := 2.0
        var inside := true
        for axis in [0, 2]:
            if report.bounds_godot_yup[0][axis] < reference.bounds_godot_yup[0][axis] - tolerance or report.bounds_godot_yup[1][axis] > reference.bounds_godot_yup[1][axis] + tolerance:
                inside = false
        report["default_district_alignment"] = {"reference_id": reference.id, "horizontal_within_default_bounds_plus_m": tolerance, "passed": inside}
        if not inside:
            report.errors.append("Variant/collision footprint lies outside its matching default district; global transforms may be missing")
            report.status = "failed"
    var failed := 0
    var warnings := 0
    var collision_assets := 0
    for report in reports:
        if report.status != "passed":
            failed += 1
        warnings += report.warnings.size()
        if report.collision_shape_count > 0:
            collision_assets += 1
    result["summary"] = {
        "asset_count": reports.size(), "failed": failed, "passed": reports.size() - failed,
        "warnings": warnings, "assets_with_physics_colliders": collision_assets,
        "status": "passed" if failed == 0 and reports.size() > 0 else "failed",
        "coverage_note": "Structural pass is not visual sign-off, gameplay QA, target-device performance, or Unity/Unreal certification. Missing collision contracts remain explicitly unverified."
    }
    var f := FileAccess.open("res://godot_validation_report.json", FileAccess.WRITE)
    if f == null:
        push_error("Cannot write report")
        quit(4)
        return
    f.store_string(JSON.stringify(result, "  "))
    print("VALIDATION_SUMMARY ", JSON.stringify(result.summary))
    quit(0 if failed == 0 and reports.size() > 0 else 2)

func inspect_asset(asset: Dictionary) -> Dictionary:
    var started := Time.get_ticks_usec()
    var report: Dictionary = {
        "id": asset.get("id", ""), "level": asset.get("level", ""),
        "path": asset.path, "source_sha256": asset.get("sha256", ""), "role": asset.get("role", "visual"), "source_material_extensions": asset.get("source_material_extensions", []),
        "errors": [], "warnings": [], "nodes": [], "meshes": [],
        "materials": [], "textures": [], "collisions": [], "ray_probes": [], "physics_shape_tests": [], "collision_adapter_rebases": [],
        "node_count": 0, "mesh_instance_count": 0, "surface_count": 0,
        "vertices": 0, "triangles": 0, "collision_shape_count": 0,
        "static_body_count": 0, "collision_contract": "not_specified",
        "status": "failed"
    }
    var resource := ResourceLoader.load(asset.path, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE)
    if not resource is PackedScene:
        report.errors.append("ResourceLoader did not produce a PackedScene")
        return report
    var instance: Node = resource.instantiate()
    if instance == null:
        report.errors.append("PackedScene instantiation failed")
        return report
    root.add_child(instance)
    report["collision_import_mode"] = "native_scene_nodes"
    if asset.get("role", "visual") == "collision" and asset.get("collision_adapter", "") == "static_trimesh":
        report["collision_import_mode"] = "explicit_static_exact_boxes_else_trimesh_per_connected_component_locally_centered"
        report["collision_adapter_note"] = "Plain GLB proxy geometry is explicitly converted by this harness into locally centered static components. Closed axis-aligned boxes are proven by eight corners, all six face areas and signed volume before equivalent BoxShape3D conversion; other geometry uses ConcavePolygonShape3D. Compensating StaticBody3D transforms preserve world geometry. This does not imply automatically physics-ready GLB or a suitable dynamic-body collider."
        var proxies: Array = [instance]
        while not proxies.is_empty():
            var proxy: Node = proxies.pop_back()
            proxies.append_array(proxy.get_children())
            if proxy is MeshInstance3D and proxy.mesh != null:
                report.collision_adapter_rebases.append_array(StaticProxyAdapter.build(proxy))
    await physics_frame
    await physics_frame
    var seen_materials: Dictionary = {}
    var seen_textures: Dictionary = {}
    var meshes: Array = []
    var shapes: Array = []
    var todo: Array = [instance]
    var world_bounds := AABB()
    var has_bounds := false
    while not todo.is_empty():
        var node: Node = todo.pop_back()
        todo.append_array(node.get_children())
        report.node_count += 1
        report.nodes.append({"name": str(node.name), "class": node.get_class(), "path": str(instance.get_path_to(node))})
        if node is Node3D and not node.transform.is_finite():
            report.errors.append("Non-finite transform: " + str(node.name))
        if node is MeshInstance3D:
            meshes.append(node)
            report.mesh_instance_count += 1
            var detail: Dictionary = inspect_mesh(node, report, seen_materials, seen_textures)
            report.meshes.append(detail)
            if node.mesh != null:
                var bounds: AABB = node.global_transform * node.mesh.get_aabb()
                if not has_bounds:
                    world_bounds = bounds
                    has_bounds = true
                else:
                    world_bounds = world_bounds.merge(bounds)
        if node is StaticBody3D:
            report.static_body_count += 1
        if node is CollisionShape3D:
            shapes.append(node)
            report.collision_shape_count += 1
            var item: Dictionary = {
                "node": str(node.name), "path": str(instance.get_path_to(node)),
                "disabled": node.disabled,
                "shape_class": node.shape.get_class() if node.shape != null else "missing",
                "parent_class": node.get_parent().get_class(),
                "physics_body": node.get_parent() is PhysicsBody3D
            }
            if node.get_parent() is CollisionObject3D:
                item["collision_layer"] = node.get_parent().collision_layer
                item["collision_mask"] = node.get_parent().collision_mask
            if node.shape == null:
                report.errors.append("CollisionShape3D has no Shape3D: " + str(node.name))
            elif node.disabled:
                report.warnings.append("Disabled collision shape: " + str(node.name))
            if not item.physics_body:
                report.warnings.append("CollisionShape3D is not under a physics body: " + str(node.name))
            report.collisions.append(item)
    report.materials = seen_materials.values()
    report.textures = seen_textures.values()
    if report.mesh_instance_count == 0 and asset.get("role", "visual") != "collision":
        report.errors.append("No MeshInstance3D in imported visual asset")
    if report.triangles == 0 and asset.get("role", "visual") != "collision":
        report.errors.append("No triangle geometry in visual asset")
    if asset.get("source_image_count", 0) > 0 and report.textures.is_empty():
        report.errors.append("GLB contains images but no material Texture2D was loaded")
    if asset.has("expected_triangles") and report.triangles != int(asset.expected_triangles):
        report.errors.append("Triangle count differs from explicit expected_triangles")
    elif asset.has("evaluated_triangles") and report.triangles != int(asset.evaluated_triangles):
        report.warnings.append("Visual triangle count differs from Blender evaluated count; check collision-only import suffixes or mesh conversion")
    if has_bounds:
        report["bounds_godot_yup"] = [vec(world_bounds.position), vec(world_bounds.end)]
        report["dimensions_m"] = vec(world_bounds.size)
        if asset.has("bounds_blender_zup"):
            var source: Array = asset.bounds_blender_zup
            var expected_min := Vector3(source[0][0], source[0][2], -source[1][1])
            var expected_max := Vector3(source[1][0], source[1][2], -source[0][1])
            var error_m := 0.0
            for axis in range(3):
                error_m = maxf(error_m, absf(world_bounds.position[axis] - expected_min[axis]))
                error_m = maxf(error_m, absf(world_bounds.end[axis] - expected_max[axis]))
            report["bounds_max_absolute_error_m"] = error_m
            if error_m > float(asset.get("bounds_tolerance_m", 0.01)):
                report.errors.append("Bounds differ after Blender Z-up to glTF/Godot Y-up conversion")
    if asset.has("min_collision_shapes"):
        report.collision_contract = "explicit_minimum"
        if report.collision_shape_count < int(asset.min_collision_shapes):
            report.errors.append("Collision shape count is below explicit minimum")
    elif asset.get("role", "visual") == "collision":
        report.collision_contract = "collision_asset_requires_physics_shape"
        if report.collision_shape_count == 0:
            report.errors.append("Collision GLB loaded as visual geometry, not physics shape")
    elif asset.get("collision_expectation", "") == "separate_proxy_file":
        report.collision_contract = "visual_geometry_with_separately_tested_proxy"
    elif asset.get("collision_expectation", "") == "intentional_soft_or_marking_none":
        report.collision_contract = "intentional_no_collider_soft_foliage_or_marking"
        if report.collision_shape_count != 0:
            report.errors.append("Unexpected collider on intentionally non-solid foliage/marking")
    else:
        report.warnings.append("No per-asset physics collision contract supplied; absence is not certified as correct")
    # Each shape must respond through the physics server, not merely exist in the node tree.
    var successful_shapes := 0
    for shape in shapes:
        var functional := PhysicsProbe.test_physics_shape(shape, shapes)
        report.physics_shape_tests.append(functional)
        if functional.passed:
            successful_shapes += 1
        else:
            report.errors.append("Physics response test failed: " + str(shape.get_path()))
    report["physics_summary"] = {"tested_shapes": shapes.size(), "passed_shapes": successful_shapes, "failed_shapes": shapes.size() - successful_shapes, "method": "Target-isolated surface rays, sphere motion sweeps, and sphere overlap queries; not a full player-navigation or dynamic rigid-body simulation"}
    report["load_and_inspection_seconds"] = (Time.get_ticks_usec() - started) / 1000000.0
    report["status"] = "passed" if report.errors.is_empty() else "failed"
    instance.queue_free()
    await process_frame
    return report

func inspect_mesh(node: MeshInstance3D, report: Dictionary, seen_materials: Dictionary, seen_textures: Dictionary) -> Dictionary:
    var detail: Dictionary = {"name": str(node.name), "surfaces": [], "visible": node.visible, "mesh_class": "missing"}
    if node.mesh == null:
        report.errors.append("MeshInstance3D has no Mesh resource: " + str(node.name))
        return detail
    detail.mesh_class = node.mesh.get_class()
    if node.visible and (str(node.name).to_lower().contains("collision") or str(node.name).begins_with("UCX_")):
        report.warnings.append("Potential collision proxy remains a visual MeshInstance3D: " + str(node.name))
    for surface in range(node.mesh.get_surface_count()):
        report.surface_count += 1
        var arrays: Array = node.mesh.surface_get_arrays(surface)
        if arrays.is_empty():
            report.errors.append("Empty surface arrays: " + str(node.name))
            continue
        var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
        var indices: PackedInt32Array = arrays[Mesh.ARRAY_INDEX]
        var nonfinite := 0
        for vertex in vertices:
            if not vertex.is_finite():
                nonfinite += 1
        var invalid_indices := 0
        for index in indices:
            if index < 0 or index >= vertices.size():
                invalid_indices += 1
        var element_count: int = indices.size() if not indices.is_empty() else vertices.size()
        var primitive: int = node.mesh.surface_get_primitive_type(surface)
        var triangles := 0
        if primitive == Mesh.PRIMITIVE_TRIANGLES:
            triangles = element_count / 3
        elif primitive == Mesh.PRIMITIVE_TRIANGLE_STRIP:
            triangles = maxi(element_count - 2, 0)
        else:
            report.warnings.append("Non-triangle primitive in " + str(node.name))
        var zero_area_triangles := 0
        if primitive == Mesh.PRIMITIVE_TRIANGLES and invalid_indices == 0:
            for offset in range(0, element_count - 2, 3):
                var ai: int = indices[offset] if not indices.is_empty() else offset
                var bi: int = indices[offset + 1] if not indices.is_empty() else offset + 1
                var ci: int = indices[offset + 2] if not indices.is_empty() else offset + 2
                if (vertices[bi] - vertices[ai]).cross(vertices[ci] - vertices[ai]).length_squared() <= 0.00000000000000000001:
                    zero_area_triangles += 1
        if zero_area_triangles > 0:
            report.errors.append("Zero-area imported triangles: " + str(node.name) + " surface " + str(surface) + " count " + str(zero_area_triangles))
        report.vertices += vertices.size()
        report.triangles += triangles
        if nonfinite > 0 or invalid_indices > 0:
            report.errors.append("Invalid mesh vertex/index data: " + str(node.name))
        var material: Material = node.get_active_material(surface)
        if material == null and report.role != "collision":
            report.errors.append("Missing active material: " + str(node.name) + " surface " + str(surface))
        elif material != null:
            inspect_material(material, report, seen_materials, seen_textures)
        detail.surfaces.append({"index": surface, "vertices": vertices.size(), "indices": indices.size(), "triangles": triangles, "primitive": primitive, "nonfinite_vertices": nonfinite, "invalid_indices": invalid_indices, "zero_area_triangles": zero_area_triangles, "material": material.resource_name if material != null else "missing", "has_uv": arrays[Mesh.ARRAY_TEX_UV] != null and arrays[Mesh.ARRAY_TEX_UV].size() > 0, "has_normals": arrays[Mesh.ARRAY_NORMAL] != null and arrays[Mesh.ARRAY_NORMAL].size() > 0})
    return detail

func inspect_material(material: Material, report: Dictionary, seen_materials: Dictionary, seen_textures: Dictionary) -> void:
    var key := str(material.get_instance_id())
    if seen_materials.has(key):
        return
    var detail: Dictionary = {"name": material.resource_name, "class": material.get_class(), "path": material.resource_path, "texture_slots": [], "optical_properties": {}}
    if material is BaseMaterial3D:
        detail["transparency"] = material.transparency
        detail["cull_mode"] = material.cull_mode
        detail["albedo_color"] = str(material.albedo_color)
        detail["metallic"] = material.metallic
        detail["roughness"] = material.roughness
    for property in material.get_property_list():
        var property_name := str(property.name)
        if (property_name.contains("refraction") or property_name.contains("specular") or property_name.contains("ior")) and property.type in [TYPE_BOOL, TYPE_INT, TYPE_FLOAT, TYPE_STRING]:
            detail.optical_properties[property_name] = material.get(property.name)
        if property.type != TYPE_OBJECT:
            continue
        var texture: Variant = material.get(property.name)
        if not texture is Texture2D:
            continue
        var tkey := str(texture.get_instance_id())
        detail.texture_slots.append({"slot": str(property.name), "texture_key": tkey})
        if seen_textures.has(tkey):
            continue
        var image: Image = texture.get_image()
        var item: Dictionary = {"key": tkey, "name": texture.resource_name, "path": texture.resource_path, "class": texture.get_class(), "width": texture.get_width(), "height": texture.get_height(), "cpu_image_decoded": image != null and not image.is_empty()}
        if image != null and not image.is_empty():
            item["image_format"] = image.get_format()
            item["decoded_data_bytes"] = image.get_data_size()
        if item.width <= 0 or item.height <= 0 or not item.cpu_image_decoded:
            report.errors.append("Texture failed size/decode validation: " + str(property.name))
        seen_textures[tkey] = item
    seen_materials[key] = detail

