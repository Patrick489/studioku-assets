extends SceneTree
# Supplemental read-only inspection of already imported PackedScene caches.
# Never invoke the editor/importer, add instances to the scene tree, or run physics.

const ZERO_THRESHOLD := 1.0e-20
const SMALL_THRESHOLD := 1.0e-12
const REPORT_PATH := "res://imported_triangle_scan.json"

func _init() -> void:
    call_deferred("scan")

func read_json(path: String) -> Variant:
    var handle := FileAccess.open(path, FileAccess.READ)
    return JSON.parse_string(handle.get_as_text()) if handle != null else null

func vector_array(v: Vector3) -> Array:
    return [v.x, v.y, v.z]

func scan() -> void:
    if FileAccess.file_exists(REPORT_PATH):
        push_error("Refusing to overwrite an existing supplemental report")
        quit(4)
        return
    var manifest: Variant = read_json("res://validation_manifest.json")
    var approval: Variant = read_json("res://model_form_approval.json")
    if not manifest is Dictionary or not manifest.get("approval_verified_by_runner", false):
        push_error("Manifest approval gate failed")
        quit(3)
        return
    if not approval is Dictionary or approval.get("approved", false) != true:
        push_error("Form approval file missing or not approved")
        quit(3)
        return
    var prior: Variant = read_json("res://godot_validation_report.json")
    var prior_passes: Dictionary = {}
    if prior is Dictionary:
        for entry in prior.get("assets", []):
            prior_passes[str(entry.get("level", "")) + "/" + str(entry.get("id", ""))] = entry.get("status", "")
    var reports: Array = []
    var total_triangles := 0
    var total_zero := 0
    var total_exact_zero := 0
    var total_small := 0
    var total_meshes := 0
    var total_surfaces := 0
    var failed := 0
    var levels: Dictionary = {}
    for asset in manifest.get("assets", []):
        var report := inspect_asset(asset, prior_passes)
        reports.append(report)
        total_triangles += int(report.triangles)
        total_zero += int(report.degenerate_triangles)
        total_exact_zero += int(report.exact_zero_triangles)
        total_small += int(report.small_nonzero_triangles)
        total_meshes += int(report.mesh_count)
        total_surfaces += int(report.surface_count)
        if report.status != "passed":
            failed += 1
        var level: String = report.level
        if not levels.has(level):
            levels[level] = {"assets": 0, "failed_assets": 0, "triangles": 0, "degenerate_triangles": 0, "exact_zero_triangles": 0, "small_nonzero_triangles": 0}
        levels[level].assets += 1
        levels[level].failed_assets += 0 if report.status == "passed" else 1
        levels[level].triangles += report.triangles
        levels[level].degenerate_triangles += report.degenerate_triangles
        levels[level].exact_zero_triangles += report.exact_zero_triangles
        levels[level].small_nonzero_triangles += report.small_nonzero_triangles
        print("TRIANGLE_SCAN ", report.level, "/", report.id, " ", report.status, " triangles=", report.triangles, " degenerate=", report.degenerate_triangles, " exact_zero=", report.exact_zero_triangles, " small_nonzero=", report.small_nonzero_triangles)
    var result := {
        "utc": Time.get_datetime_string_from_system(true),
        "engine": Engine.get_version_info(),
        "scope": "Supplemental read-only scan of 175 freshly imported PackedScene caches, after explicit force_disable_compression=true import and original structural/static-physics validation. This scan does not reimport or rerun physics.",
        "method": "For every MeshInstance3D and triangular base surface, retrieve Mesh.ARRAY_VERTEX and Mesh.ARRAY_INDEX via surface_get_arrays; indexed triples, or consecutive nonindexed triples, are evaluated in mesh-local coordinates using (b-a).cross(c-a).length_squared(). Engine-generated internal LOD index buffers and shadow meshes are outside this base-surface scan.",
        "degenerate_cross_length_squared_threshold": ZERO_THRESHOLD,
        "small_nonzero_cross_length_squared_upper_threshold": SMALL_THRESHOLD,
        "small_nonzero_definition": "ZERO_THRESHOLD < cross.length_squared() <= SMALL_THRESHOLD; informational only.",
        "failure_definition": "Any triangle at or below ZERO_THRESHOLD, a nonfinite cross value, missing cache, invalid indices, missing mesh/surface, unsupported primitive, or prior-status mismatch fails this supplemental scan.",
        "previous_reports_untouched": "The portable helper records exact source/copy SHA-256 checks and an all-three-phases success gate in reproduction_summary.json. Historical evidence is not overwritten.",
        "approval_sha256": manifest.get("approval_sha256", ""),
        "source_manifest_sha256": manifest.get("source_manifest_sha256", ""),
        "summary": {"status": "passed" if failed == 0 and reports.size() == 175 else "failed", "assets": reports.size(), "passed_assets": reports.size() - failed, "failed_assets": failed, "mesh_instances": total_meshes, "surfaces": total_surfaces, "triangles": total_triangles, "degenerate_triangles": total_zero, "exact_zero_triangles": total_exact_zero, "small_nonzero_triangles": total_small},
        "levels": levels,
        "assets": reports,
        "limitations": "Does not expand the old structural PASS into visual approval, render/performance certification, physics coverage, or a compression-causality claim. It tests actual cached triangle coordinates only."
    }
    var output := FileAccess.open(REPORT_PATH, FileAccess.WRITE)
    if output == null:
        push_error("Unable to create supplemental report")
        quit(4)
        return
    output.store_string(JSON.stringify(result, "  "))
    output.close()
    print("TRIANGLE_SCAN_SUMMARY ", JSON.stringify(result.summary))
    quit(0 if result.summary.status == "passed" else 2)

func inspect_asset(asset: Dictionary, prior_passes: Dictionary) -> Dictionary:
    var report := {"id": str(asset.get("id", "")), "level": str(asset.get("level", "")), "role": asset.get("role", ""), "path": str(asset.path), "source_sha256": asset.get("sha256", ""), "cached_scene_path": "", "import_force_disable_compression": null, "errors": [], "meshes": [], "mesh_count": 0, "surface_count": 0, "triangles": 0, "degenerate_triangles": 0, "exact_zero_triangles": 0, "small_nonzero_triangles": 0, "status": "failed"}
    var key: String = report.level + "/" + report.id
    if prior_passes.get(key, "") != "passed":
        report.errors.append("Asset was not recorded as passed in this new run structural/static-physics report")
        return report
    var config := ConfigFile.new()
    if config.load(str(asset.path) + ".import") != OK:
        report.errors.append("Cannot read existing .import mapping")
        return report
    var cached: String = str(config.get_value("remap", "path", ""))
    report.cached_scene_path = cached
    report.import_force_disable_compression = config.get_value("params", "meshes/force_disable_compression", null)
    if report.import_force_disable_compression != true:
        report.errors.append("Expected meshes/force_disable_compression=true was not preserved by the importer")
    if not cached.begins_with("res://.godot/imported/") or not FileAccess.file_exists(cached):
        report.errors.append("Missing or unexpected existing cached scene; no fallback import attempted")
        return report
    var resource := ResourceLoader.load(cached, "PackedScene", ResourceLoader.CACHE_MODE_IGNORE)
    if not resource is PackedScene:
        report.errors.append("Existing cached resource is not a PackedScene")
        return report
    var instance: Node = resource.instantiate()
    if instance == null:
        report.errors.append("Existing cached scene could not instantiate")
        return report
    var pending: Array = [instance]
    while not pending.is_empty():
        var node: Node = pending.pop_back()
        pending.append_array(node.get_children())
        if not node is MeshInstance3D:
            continue
        report.mesh_count += 1
        var mesh_record := {"name": str(node.name), "node_path": str(instance.get_path_to(node)), "surfaces": []}
        report.meshes.append(mesh_record)
        if node.mesh == null:
            report.errors.append("Missing mesh: " + str(node.name))
            continue
        for surface in range(node.mesh.get_surface_count()):
            var detail := scan_surface(node.mesh, surface)
            mesh_record.surfaces.append(detail)
            report.surface_count += 1
            report.triangles += detail.triangles
            report.degenerate_triangles += detail.degenerate_triangles
            report.exact_zero_triangles += detail.exact_zero_triangles
            report.small_nonzero_triangles += detail.small_nonzero_triangles
            for problem in detail.errors:
                report.errors.append(str(node.name) + " surface " + str(surface) + ": " + str(problem))
    instance.free()
    if report.mesh_count == 0 or report.surface_count == 0:
        report.errors.append("No mesh surfaces found")
    if report.degenerate_triangles > 0:
        report.errors.append("Degenerate triangles detected in actual imported vertex/index arrays")
    report.status = "passed" if report.errors.is_empty() else "failed"
    return report

func scan_surface(mesh: Mesh, surface: int) -> Dictionary:
    var detail := {"surface": surface, "primitive": mesh.surface_get_primitive_type(surface), "format": mesh.surface_get_format(surface), "compression_flag_enabled": (mesh.surface_get_format(surface) & Mesh.ARRAY_FLAG_COMPRESS_ATTRIBUTES) != 0, "vertices": 0, "indices": 0, "triangles": 0, "degenerate_triangles": 0, "exact_zero_triangles": 0, "small_nonzero_triangles": 0, "minimum_positive_cross_length_squared": null, "degenerate_samples": [], "small_nonzero_samples": [], "errors": []}
    if detail.compression_flag_enabled:
        detail.errors.append("Imported surface still has compressed attributes despite required uncompressed import")
    if detail.primitive != Mesh.PRIMITIVE_TRIANGLES:
        detail.errors.append("Unsupported non-triangle primitive")
        return detail
    var arrays: Array = mesh.surface_get_arrays(surface)
    if arrays.size() <= Mesh.ARRAY_INDEX or not arrays[Mesh.ARRAY_VERTEX] is PackedVector3Array:
        detail.errors.append("Missing vertex/index arrays")
        return detail
    var vertices: PackedVector3Array = arrays[Mesh.ARRAY_VERTEX]
    var indices := PackedInt32Array()
    if arrays[Mesh.ARRAY_INDEX] != null:
        indices = arrays[Mesh.ARRAY_INDEX]
    detail.vertices = vertices.size()
    detail.indices = indices.size()
    var element_count: int = indices.size() if indices.size() > 0 else vertices.size()
    if element_count % 3 != 0:
        detail.errors.append("Triangle element count is not divisible by three")
    var minimum_positive := INF
    for offset in range(0, element_count - 2, 3):
        var triple: Array = [indices[offset], indices[offset + 1], indices[offset + 2]] if indices.size() > 0 else [offset, offset + 1, offset + 2]
        var valid := true
        for index in triple:
            if index < 0 or index >= vertices.size():
                valid = false
        detail.triangles += 1
        if not valid:
            detail.errors.append("Invalid index at triangle " + str(offset / 3))
            continue
        var a: Vector3 = vertices[triple[0]]
        var b: Vector3 = vertices[triple[1]]
        var c: Vector3 = vertices[triple[2]]
        var squared: float = (b - a).cross(c - a).length_squared()
        if not is_finite(squared):
            detail.errors.append("Nonfinite triangle cross at triangle " + str(offset / 3))
            continue
        if squared > 0.0:
            minimum_positive = minf(minimum_positive, squared)
        var sample := {"triangle": int(offset / 3), "indices": triple, "cross_length_squared": squared, "positions": [vector_array(a), vector_array(b), vector_array(c)]}
        if squared <= ZERO_THRESHOLD:
            detail.degenerate_triangles += 1
            if squared == 0.0:
                detail.exact_zero_triangles += 1
            if detail.degenerate_samples.size() < 8:
                detail.degenerate_samples.append(sample)
        elif squared <= SMALL_THRESHOLD:
            detail.small_nonzero_triangles += 1
            if detail.small_nonzero_samples.size() < 4:
                detail.small_nonzero_samples.append(sample)
    if is_finite(minimum_positive):
        detail.minimum_positive_cross_length_squared = minimum_positive
    return detail
