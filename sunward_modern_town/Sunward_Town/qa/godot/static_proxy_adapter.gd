extends RefCounted
# Explicit static collision conversion. Each connected surface gets its own
# centered body/shape coordinate system; supplied world geometry is preserved.

static func point_key(point: Vector3) -> String:
    return "%d,%d,%d" % [roundi(point.x * 1000000.0), roundi(point.y * 1000000.0), roundi(point.z * 1000000.0)]

static func find_root(parents: Array[int], i: int) -> int:
    var j := i
    while parents[j] != j:
        j = parents[j]
    while parents[i] != i:
        var next := parents[i]
        parents[i] = j
        i = next
    return j

static func is_exact_outward_box(faces: PackedVector3Array, bounds: AABB) -> bool:
    if faces.size() != 36 or minf(bounds.size.x, minf(bounds.size.y, bounds.size.z)) <= 0.0:
        return false
    var corners: Dictionary = {}
    var areas: Array[float] = [0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    var volume := 0.0
    var origin := bounds.get_center()
    for point in faces:
        corners[point_key(point)] = true
        for axis in range(3):
            if absf(point[axis] - bounds.position[axis]) > 0.000001 and absf(point[axis] - bounds.end[axis]) > 0.000001:
                return false
    if corners.size() != 8:
        return false
    for offset in range(0, faces.size(), 3):
        var a := faces[offset]
        var b := faces[offset + 1]
        var c := faces[offset + 2]
        var cross := (b - a).cross(c - a)
        var assigned := false
        for axis in range(3):
            for side in range(2):
                var coordinate: float = bounds.position[axis] if side == 0 else bounds.end[axis]
                if absf(a[axis] - coordinate) < 0.000001 and absf(b[axis] - coordinate) < 0.000001 and absf(c[axis] - coordinate) < 0.000001:
                    areas[axis * 2 + side] += cross.length() * 0.5
                    assigned = true
        if not assigned:
            return false
        volume += (a - origin).dot((b - origin).cross(c - origin)) / 6.0
    for axis in range(3):
        var expected: float = bounds.size[(axis + 1) % 3] * bounds.size[(axis + 2) % 3]
        for side in range(2):
            if absf(areas[axis * 2 + side] - expected) > maxf(0.00000001, expected * 0.0001):
                return false
    var expected_volume := bounds.size.x * bounds.size.y * bounds.size.z
    return volume < 0.0 and absf(volume + expected_volume) <= maxf(0.00000001, expected_volume * 0.0001)

static func build(proxy: MeshInstance3D) -> Array:
    var original := proxy.mesh.create_trimesh_shape()
    var faces: PackedVector3Array = original.get_faces()
    var count: int = faces.size() / 3
    var parents: Array[int] = []
    for i in range(count):
        parents.append(i)
    var first: Dictionary = {}
    for i in range(count):
        for k in range(3):
            var key := point_key(faces[i * 3 + k])
            if first.has(key):
                parents[find_root(parents, i)] = find_root(parents, int(first[key]))
            else:
                first[key] = i
    var components: Dictionary = {}
    for i in range(count):
        var representative := find_root(parents, i)
        if not components.has(representative):
            components[representative] = PackedVector3Array()
        var part: PackedVector3Array = components[representative]
        part.append(faces[i * 3])
        part.append(faces[i * 3 + 1])
        part.append(faces[i * 3 + 2])
        components[representative] = part
    var records: Array = []
    for representative in components:
        var part: PackedVector3Array = components[representative]
        var bounds := AABB(part[0], Vector3.ZERO)
        for point in part:
            bounds = bounds.expand(point)
        var center := bounds.get_center()
        var exact_box := is_exact_outward_box(part, bounds)
        var error := 0.0
        for i in range(part.size()):
            var before := part[i]
            part[i] -= center
            error = maxf(error, (part[i] + center).distance_to(before))
        var body := StaticBody3D.new()
        body.name = str(proxy.name) + "_StaticComponent_" + str(records.size())
        body.position = center
        var shape := CollisionShape3D.new()
        shape.name = "LocallyCenteredTrimesh"
        if exact_box:
            var resource := BoxShape3D.new()
            resource.size = bounds.size
            shape.shape = resource
        else:
            var resource := ConcavePolygonShape3D.new()
            resource.set_faces(part)
            shape.shape = resource
        body.add_child(shape)
        proxy.add_child(body)
        records.append({"mesh": str(proxy.name), "engine_shape_class": shape.shape.get_class(), "exact_box_geometry_verified": exact_box, "component": records.size(), "triangle_count": part.size() / 3, "local_center": [center.x, center.y, center.z], "max_local_reconstruction_error_m": error})
    proxy.visible = false
    return records
