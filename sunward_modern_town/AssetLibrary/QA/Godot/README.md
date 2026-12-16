# Godot 4.6.3 asset verification

Final input: stable export manifest SHA-256 253949dd4d131352ac74c25dcca09601f9a79ac303f9dd90d255c3b262efd4c2.

- 72 independent LOD0 assets, 38 LOD1 variants and 65 collision files: 175/175 actually imported and loaded.
- All mesh indices, finite vertex/transform data, source bounds and material/texture decoding checks passed.
- 65 collision files were explicitly adapted to static concave trimesh bodies. All 282 closed shapes have outward winding; 846/846 exterior surface samples passed sampled-face rays, sphere motion blocking and sphere-overlap checks.
- Seven soft-foliage/marking assets intentionally have no collision proxy: crosswalk_marking, parking_marking, shrub_leafy, fern_arching, grass_upright, grass_arching, flowers_meadow.
- Initial inward-winding proxy failures were caught, retained and corrected in exported copies before this final run.

## Important compatibility limits

Godot's tested importer does not support KHR_materials_ior. Six GLBs retain their glass IOR extension, but the imported StandardMaterial3D values use default dielectric specular and no refraction. This is explicitly recorded in material_compatibility.json. Correct texture/resource loading is not glass optical equivalence.

Headless execution does not render. No Godot screenshot, GPU or rendered-FPS result, optical/visual sign-off, dynamic rigid-body certification, automatic LOD switching, complete town navigation, or Unity/Unreal certification is claimed.

The JSON report and logs are machine-generated evidence for the exact input hashes. The included physics self-test also confirms that zero collision layers and reversed winding fail the checker.

## Reproduce from a relocated package

This evidence folder is not an opening screen or a ready-to-run game project. Its original `validation_manifest.json` records the actual test paths; opening `project.godot` here alone will not reconstruct the asset tree.

The included `reproduce_assets.py` creates a fresh, self-contained validation project from the packaged GLBs, independent of the original cloud run path. It supports the delivered `Assets/{family}/{id}/{id}.glb`, `{id}_LOD1.glb` and `{id}_Collision.glb` naming, plus the original export names. It locates files recursively under `--assets-root` and requires the recorded SHA-256, so family/category subfolders are supported. It preserves historical approval provenance and cannot silently accept replacement asset bytes.

Requirements: Python 3.10+ and an already-installed Godot editor `4.6.3.stable.official.7d41c59c4`. It installs nothing and never launches a graphical display. Run from this evidence folder, replacing the paths as appropriate:

```sh
python reproduce_assets.py --assets-root /path/to/Assets --check-inputs
python reproduce_assets.py --assets-root /path/to/Assets --godot /path/to/godot --output /path/to/new_verification_directory
```

`--output` must not already exist. The script writes the verified GLB copies, actual Godot import/runtime logs, `godot_validation_report.json` and `reproduction_summary.json` there. It does not alter packaged assets or previous evidence. Windows users can provide the full Godot editor `.exe` path. The result is still headless structural/static-physics verification, with the compatibility limits above.

The portable script was also executed end to end in a fresh project from this category/filename layout: 175/175 resources, 282/282 physics shapes and 846/846 exterior surface samples passed. Both actual Godot process exits were 0. See `portable_reproduction_test.json`; no old import cache was reused.
