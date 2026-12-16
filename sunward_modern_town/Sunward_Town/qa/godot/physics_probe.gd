extends RefCounted

static func vec(value: Vector3) -> Array:
    return [value.x, value.y, value.z]


static func test_physics_shape(shape: CollisionShape3D, all_shapes: Array, radius_override: float = 0.0, sample_mode: String = "deterministic") -> Dictionary:
    var output: Dictionary = {"shape_path": str(shape.get_path()), "passed": false, "samples": []}
    if shape.shape == null or shape.disabled or not shape.get_parent() is PhysicsBody3D:
        output["reason"] = "Missing, disabled, or unparented physics shape"
        return output
    var body: PhysicsBody3D = shape.get_parent()
    output["body_path"] = str(body.get_path())
    output["shape_class"] = shape.shape.get_class()
    var exclusions: Array[RID] = []
    for other in all_shapes:
        if other.get_parent() is PhysicsBody3D and other.get_parent() != body:
            var rid: RID = other.get_parent().get_rid()
            if not exclusions.has(rid):
                exclusions.append(rid)
    var faces := PackedVector3Array()
    if shape.shape is ConcavePolygonShape3D:
        faces = shape.shape.get_faces()
    else:
        var mesh: ArrayMesh = shape.shape.get_debug_mesh()
        if mesh != null:
            faces = mesh.get_faces()
    if faces.size() < 3:
        output["reason"] = "No surface triangles available for deterministic physical probe"
        return output
    var topology := inspect_surface_orientation(faces, shape.global_transform)
    output["surface_orientation"] = topology
    if topology.closed_manifold and not topology.outward_godot_clockwise:
        output["reason"] = "Closed collider has inward-facing triangle winding; exterior contact cannot be certified"
        return output
    var triangle_count: int = faces.size() / 3
    var sample_indices: Array[int] = [0, triangle_count / 3, triangle_count * 2 / 3]
    if sample_mode != "deterministic":
        sample_indices = []
        var top_index := -1
        var wall_index := -1
        var top_area := 0.0
        var wall_area := 0.0
        for triangle in range(triangle_count):
            var pa: Vector3 = shape.global_transform * faces[triangle * 3]
            var pb: Vector3 = shape.global_transform * faces[triangle * 3 + 1]
            var pc: Vector3 = shape.global_transform * faces[triangle * 3 + 2]
            var cross: Vector3 = (pb - pa).cross(pc - pa)
            var outward: Vector3 = -cross.normalized()
            var area: float = cross.length()
            if outward.y > 0.5 and area > top_area:
                top_area = area
                top_index = triangle
            if absf(outward.y) < 0.1 and area > wall_area:
                wall_area = area
                wall_index = triangle
        if top_index >= 0:
            sample_indices.append(top_index)
        if sample_mode == "character_building" and wall_index >= 0:
            sample_indices.append(wall_index)
        output["sample_mode"] = sample_mode
        output["radius_override_m"] = radius_override
    var tested_indices: Array[int] = []
    var successful := 0
    var space: PhysicsDirectSpaceState3D = shape.get_world_3d().direct_space_state
    for base_index in sample_indices:
        var index: int = base_index
        var chosen := false
        var a := Vector3.ZERO
        var b := Vector3.ZERO
        var c := Vector3.ZERO
        for step in range(triangle_count):
            index = (base_index + step) % triangle_count
            if tested_indices.has(index):
                continue
            a = shape.global_transform * faces[index * 3]
            b = shape.global_transform * faces[index * 3 + 1]
            c = shape.global_transform * faces[index * 3 + 2]
            if (b - a).cross(c - a).length_squared() > 0.000000000001:
                chosen = true
                tested_indices.append(index)
                break
        if not chosen:
            continue
        var center := (a + b + c) / 3.0
        var normal := (b - a).cross(c - a).normalized()
        var longest_edge := maxf(a.distance_to(b), maxf(b.distance_to(c), c.distance_to(a)))
        var centroid_edge_clearance := (b - a).cross(c - a).length() / (3.0 * longest_edge)
        var radius := radius_override if radius_override > 0.0 else clampf(centroid_edge_clearance * 0.25, 0.0001, 0.02)
        var travel := maxf(0.05, radius * 4.0)
        var sample: Dictionary = {"triangle_index": index, "surface_center": vec(center), "sphere_radius_m": radius, "directions": [], "passed": false}
        for direction in [1.0, -1.0]:
            var n: Vector3 = normal * direction
            var start: Vector3 = center + n * travel
            var end: Vector3 = center - n * travel
            var ray := PhysicsRayQueryParameters3D.create(start, end, body.collision_layer, exclusions)
            ray.hit_back_faces = true
            var hit: Dictionary = space.intersect_ray(ray)
            var ray_target: bool = not hit.is_empty() and hit.get("collider") == body
            var ray_surface: bool = ray_target and hit.position.distance_to(center) <= maxf(0.0002, radius * 0.1)
            var sphere := SphereShape3D.new()
            sphere.radius = radius
            var sweep := PhysicsShapeQueryParameters3D.new()
            sweep.shape = sphere
            sweep.transform = Transform3D(Basis.IDENTITY, start)
            sweep.motion = end - start
            sweep.collision_mask = body.collision_layer
            sweep.exclude = exclusions
            var initially_overlapping := not space.intersect_shape(sweep, 8).is_empty()
            var motion: PackedFloat32Array = space.cast_motion(sweep)
            var blocked: bool = motion.size() == 2 and motion[0] < 0.999 and not initially_overlapping
            sweep.transform = Transform3D(Basis.IDENTITY, center + n * radius * 0.25)
            sweep.motion = Vector3.ZERO
            var overlaps: Array[Dictionary] = space.intersect_shape(sweep, 8)
            var overlap_target := false
            for overlap in overlaps:
                if overlap.get("collider") == body:
                    overlap_target = true
            # Godot uses clockwise triangle winding; -cross is the exterior/front normal.
            # The reverse direction is diagnostic only and must never produce acceptance.
            var passed: bool = direction == -1.0 and ray_surface and blocked and overlap_target
            sample.directions.append({"direction": direction, "intended_exterior_front": direction == -1.0, "ray_target_hit": ray_target, "ray_sampled_surface_hit": ray_surface, "ray_hit_position": vec(hit.position) if not hit.is_empty() else [], "sphere_started_clear": not initially_overlapping, "sphere_sweep_blocked": blocked, "safe_unsafe_motion_fraction": Array(motion), "sphere_overlap_target": overlap_target, "passed": passed})
            if passed:
                sample.passed = true
        if sample.passed:
            successful += 1
        output.samples.append(sample)
    output["successful_surface_samples"] = successful
    output["tested_surface_samples"] = output.samples.size()
    output.passed = successful == output.samples.size() and successful > 0
    return output


static func point_key(point: Vector3) -> String:
    return "%d,%d,%d" % [roundi(point.x * 1000000.0), roundi(point.y * 1000000.0), roundi(point.z * 1000000.0)]

static func inspect_surface_orientation(faces: PackedVector3Array, transform: Transform3D) -> Dictionary:
    var origin := Vector3.ZERO
    for point in faces:
        origin += point
    origin /= maxf(1.0, faces.size())
    var world_origin: Vector3 = transform * origin
    var edges: Dictionary = {}
    var signed_volume := 0.0
    for offset in range(0, faces.size() - 2, 3):
        var a: Vector3 = transform * faces[offset] - world_origin
        var b: Vector3 = transform * faces[offset + 1] - world_origin
        var c: Vector3 = transform * faces[offset + 2] - world_origin
        signed_volume += a.dot(b.cross(c)) / 6.0
        var keys: Array[String] = [point_key(faces[offset]), point_key(faces[offset + 1]), point_key(faces[offset + 2])]
        for i in range(3):
            var pair: Array[String] = [keys[i], keys[(i + 1) % 3]]
            pair.sort()
            var key: String = pair[0] + "|" + pair[1]
            edges[key] = edges.get(key, 0) + 1
    var boundary := 0
    var nonmanifold := 0
    for count in edges.values():
        if count == 1:
            boundary += 1
        elif count != 2:
            nonmanifold += 1
    var closed: bool = boundary == 0 and nonmanifold == 0 and not edges.is_empty()
    return {"closed_manifold": closed, "boundary_edges_after_position_weld": boundary, "nonmanifold_edges_after_position_weld": nonmanifold, "signed_volume_godot_clockwise_m3": signed_volume, "outward_godot_clockwise": signed_volume < -0.000000000001, "note": "Godot clockwise front faces have negative signed volume when outward. Position welding ignores normal/UV seam vertex splitting; open support surfaces do not receive a closed-volume verdict."}
