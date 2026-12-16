extends SceneTree
const PhysicsProbe = preload("res://physics_probe.gd")
const StaticProxyAdapter = preload("res://static_proxy_adapter.gd")

func _init() -> void:
    call_deferred("validate_assembly")

func v3(value: Vector3) -> Array:
    return [value.x, value.y, value.z]

func validate_assembly() -> void:
    var manifest: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://validation_manifest.json"))
    if not manifest.get("approval_verified_by_runner", false):
        quit(3)
        return
    var stage := Node3D.new()
    stage.name = "DefaultTownAssembly"
    root.add_child(stage)
    var report: Dictionary = {"scope": "Simultaneously load recommended default files plus explicitly supplied collision proxies; no alternate visual LOD is loaded", "defaults": [], "collision_files": [], "errors": [], "physics_tests": [], "character_contact_tests": [], "character_route_tests": [], "graphics_rendered": false, "fps_tested": false}
    var seen: Dictionary = {}
    for asset in manifest.assets:
        var is_default: bool = asset.get("recommended_default", false)
        var is_collision: bool = asset.get("role", "visual") == "collision"
        if not is_default and not is_collision:
            continue
        if is_default:
            if seen.has(asset.id):
                report.errors.append("Duplicate default district id: " + str(asset.id))
            seen[asset.id] = true
            if asset.level != "Scene_LOD1":
                report.errors.append("Unexpected default visual LOD: " + str(asset.level))
        var packed := load(asset.path) as PackedScene
        if packed == null:
            report.errors.append("Default assembly resource failed: " + str(asset.path))
            continue
        var instance: Node = packed.instantiate()
        instance.name = str(asset.id) + "_" + str(asset.level)
        stage.add_child(instance)
        if is_default:
            report.defaults.append({"id": asset.id, "path": asset.path, "sha256": asset.sha256})
        else:
            report.collision_files.append({"id": asset.id, "path": asset.path, "sha256": asset.sha256, "scope": asset.get("source_role_description", "supplied collision proxy")})
            var candidates: Array = [instance]
            while not candidates.is_empty():
                var candidate: Node = candidates.pop_back()
                candidates.append_array(candidate.get_children())
                if candidate is MeshInstance3D and candidate.mesh != null:
                    StaticProxyAdapter.build(candidate)
    await physics_frame
    await physics_frame
    var shapes: Array = []
    var todo: Array = [stage]
    var counts: Dictionary = {}
    var visible_meshes := 0
    var bounds := AABB()
    var bounded := false
    while not todo.is_empty():
        var node: Node = todo.pop_back()
        todo.append_array(node.get_children())
        var kind := node.get_class()
        counts[kind] = counts.get(kind, 0) + 1
        if node is CollisionShape3D:
            shapes.append(node)
        if node is MeshInstance3D and node.is_visible_in_tree() and node.mesh != null:
            visible_meshes += 1
            var bb: AABB = node.global_transform * node.mesh.get_aabb()
            bounds = bounds.merge(bb) if bounded else bb
            bounded = true
    for shape in shapes:
        var check := PhysicsProbe.test_physics_shape(shape, shapes)
        report.physics_tests.append(check)
        if not check.passed:
            report.errors.append("Assembled collider failed exterior contact test: " + str(shape.get_path()))
    for shape in shapes:
        var is_world: bool = str(shape.get_path()).contains("WORLD_Collision")
        var contact := PhysicsProbe.test_physics_shape(shape, shapes, 0.35, "character_support" if is_world else "character_building")
        report.character_contact_tests.append(contact)
        if not contact.passed:
            report.errors.append("0.35m character-scale support/blocking contact failed: " + str(shape.get_path()))
    var route_file := "res://character_route_samples.json"
    if not FileAccess.file_exists(route_file):
        report.errors.append("Explicit planned-road route samples missing")
    else:
        var route_document: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(route_file))
        var routes: Array = route_document.segments
        for route in routes:
            var space := stage.get_world_3d().direct_space_state
            var start_probe := Vector3(route.start_xy[0], 2.0, -route.start_xy[1])
            var end_probe := Vector3(route.end_xy[0], 2.0, -route.end_xy[1])
            var support_start := space.intersect_ray(PhysicsRayQueryParameters3D.create(start_probe, start_probe - Vector3.UP * 4.0))
            var support_end := space.intersect_ray(PhysicsRayQueryParameters3D.create(end_probe, end_probe - Vector3.UP * 4.0))
            if support_start.is_empty() or support_end.is_empty():
                report.errors.append("Route has no starting/ending support: " + str(route.id))
                continue
            var start: Vector3 = support_start.position + Vector3.UP * 0.40
            var finish: Vector3 = support_end.position + Vector3.UP * 0.40
            var a: Array = [start.x, -start.z, start.y]
            var b: Array = [finish.x, -finish.z, finish.y]
            var heights_expected: bool = support_start.position.y >= route.expected_surface_z_range[0] - 0.002 and support_start.position.y <= route.expected_surface_z_range[1] + 0.002 and support_end.position.y >= route.expected_surface_z_range[0] - 0.002 and support_end.position.y <= route.expected_surface_z_range[1] + 0.002
            var sphere := SphereShape3D.new()
            sphere.radius = 0.35
            var query := PhysicsShapeQueryParameters3D.new()
            query.shape = sphere
            query.transform = Transform3D(Basis.IDENTITY, start)
            query.motion = finish - start
            var start_clear := space.intersect_shape(query).is_empty()
            var fractions := space.cast_motion(query)
            query.transform.origin = finish
            query.motion = Vector3.ZERO
            var end_clear := space.intersect_shape(query).is_empty()
            var ground_start := space.intersect_ray(PhysicsRayQueryParameters3D.create(start, start - Vector3.UP * 2.0))
            var ground_end := space.intersect_ray(PhysicsRayQueryParameters3D.create(finish, finish - Vector3.UP * 2.0))
            var passed: bool = heights_expected and start_clear and end_clear and fractions.size() == 2 and fractions[0] >= 0.999 and not ground_start.is_empty() and not ground_end.is_empty()
            report.character_route_tests.append({"id": route.id, "start_blender_xyz": a, "end_blender_xyz": b, "sphere_radius_m": 0.35, "support_heights_expected": heights_expected, "support_start_y_m": support_start.position.y, "support_end_y_m": support_end.position.y, "start_clear": start_clear, "end_clear": end_clear, "safe_unsafe_motion_fraction": Array(fractions), "ground_below_start": not ground_start.is_empty(), "ground_below_end": not ground_end.is_empty(), "passed": passed})
            if not passed:
                report.errors.append("Character-scale planned-road route sample blocked or unsupported: " + str(route.id))
    report["node_classes"] = counts
    report["visible_mesh_instances"] = visible_meshes
    report["bounds_godot_yup"] = [v3(bounds.position), v3(bounds.end)]
    report["dimensions_m"] = v3(bounds.size)
    report["default_count"] = report.defaults.size()
    report["collision_file_count"] = report.collision_files.size()
    report["physics_shape_count"] = shapes.size()
    report["tested_surface_samples"] = 0
    for check in report.physics_tests:
        report.tested_surface_samples += check.get("tested_surface_samples", 0)
    if not bounded or report.defaults.is_empty():
        report.errors.append("No default visible town geometry was loaded")
    if absf(bounds.size.x - 400.0) > 0.05 or absf(bounds.size.z - 400.0) > 0.05:
        report.errors.append("Default town horizontal bounds are not 400m x 400m")
    report["status"] = "passed" if report.errors.is_empty() else "failed"
    report["limits"] = ["Collision scope is supplied building exterior envelopes plus world support surfaces; props/trees and full player navigation are not certified", "No interiors, automatic streaming, runtime LOD switching, graphics rendering, FPS, or target-device certification tested", "Collision GLBs require explicit StaticBody3D/trimesh construction with local shape centering and compensating transforms shown in this harness"]
    var f := FileAccess.open("res://godot_assembly_report.json", FileAccess.WRITE)
    f.store_string(JSON.stringify(report, "  "))
    print("ASSEMBLY_VALIDATION ", report.status, " defaults=", report.default_count, " shapes=", report.physics_shape_count)
    stage.queue_free()
    await process_frame
    quit(0 if report.errors.is_empty() else 2)
