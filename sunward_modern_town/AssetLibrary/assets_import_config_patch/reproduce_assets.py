#!/usr/bin/env python3
"""Reproduce the Godot import-config patch against exact-hash relocated GLBs.
Python 3.10+ and the recorded Godot editor build must already be installed.
Creates a fresh project; never edits source GLBs or historical evidence.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
EXPECTED_GODOT = '4.6.3.stable.official.7d41c59c4'
EXPECTED_ASSETS = 175
EXPECTED_PHYSICS_FILES = 65
EXPECTED_PHYSICS_SHAPES = 282
EXPECTED_PHYSICS_SAMPLES = 846
EXPECTED_TRIANGLES = 395326


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    return json.loads(path.read_text()) if path.exists() else {}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--assets-root', required=True, type=Path, help='Unzipped Assets tree; family subdirectories supported')
    parser.add_argument('--output', type=Path, help='New, nonexistent project directory')
    parser.add_argument('--godot', default=shutil.which('godot'), help='Existing Godot editor executable')
    parser.add_argument('--check-inputs', action='store_true', help='Only locate exact-hash inputs; do not copy or run Godot')
    parser.add_argument('--timeout', type=int, default=900, help='Per-phase timeout in seconds')
    parser.add_argument('--xdg-root', type=Path, help='Optional existing data/cache/config parent; defaults to OUTPUT/.local')
    args = parser.parse_args()
    assets_root = args.assets_root.resolve(strict=True)
    record = read_json(HERE / 'validation_manifest.json')
    approval = read_json(HERE / 'model_form_approval.json')
    if approval.get('approved') is not True or not record.get('approval_verified_by_runner'):
        raise ValueError('Historical form approval provenance is missing; no engine run started')
    if digest(HERE / 'model_form_approval.json') != record.get('approval_sha256'):
        raise ValueError('Approval provenance checksum mismatch')
    assets = record.get('assets', [])
    keys = [(item['id'], item['level']) for item in assets]
    if len(keys) != EXPECTED_ASSETS or len(set(keys)) != EXPECTED_ASSETS:
        raise ValueError('Manifest must contain the exact 175 unique asset/level entries')
    if len({item['path'] for item in assets}) != EXPECTED_ASSETS:
        raise ValueError('Manifest contains duplicate destination paths')
    by_name = {}
    for file in assets_root.rglob('*.glb'):
        by_name.setdefault(file.name, []).append(file)
    located = []
    for item in assets:
        basename = Path(item['path']).name
        candidates = {file for name in {basename, f"{item['id']}_{item['level']}.glb"} for file in by_name.get(name, [])}
        matches = [file for file in candidates if digest(file) == item['sha256']]
        if not matches:
            raise ValueError(f"Missing or changed input: {item['id']}/{item['level']}, SHA-256 {item['sha256']}")
        relative = Path(item['path'].removeprefix('res://'))
        if not item['path'].startswith('res://assets/') or relative.is_absolute() or '..' in relative.parts:
            raise ValueError(f'Unsafe destination path: {relative}')
        located.append((item, sorted(matches)[0], relative))
    print(f'Exact-hash inputs verified: {len(located)}/{EXPECTED_ASSETS}', flush=True)
    if args.check_inputs:
        return 0
    if not args.output:
        parser.error('--output is required unless --check-inputs is used')
    if not args.godot:
        parser.error('Provide an existing Godot editor through --godot')
    out = args.output.resolve()
    xdg_root = args.xdg_root.resolve() if args.xdg_root else out / '.local'
    env = os.environ.copy()
    for key, suffix in [('XDG_DATA_HOME', 'data'), ('XDG_CACHE_HOME', 'cache'), ('XDG_CONFIG_HOME', 'config')]:
        env[key] = str(xdg_root / suffix)
    version = subprocess.run([args.godot, '--version'], env=env, capture_output=True, text=True, timeout=30)
    if version.returncode or EXPECTED_GODOT not in version.stdout.splitlines():
        raise ValueError(f'Expected {EXPECTED_GODOT}; received {version.stdout.strip()!r}')
    out.mkdir(parents=True, exist_ok=False)
    for key in ('XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_CONFIG_HOME'):
        Path(env[key]).mkdir(parents=True, exist_ok=True)
    for name in ['project.godot', 'validate_imports.gd', 'physics_probe.gd', 'scan_imported_triangles.gd', 'model_form_approval.json']:
        shutil.copy2(HERE / name, out / name)
    import_config = '[remap]\n\nimporter="scene"\nimporter_version=1\ntype="PackedScene"\n\n[params]\n\nmeshes/force_disable_compression=true\n'
    for item, source, relative in located:
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if digest(target) != item['sha256']:
            raise ValueError(f'Copied input checksum mismatch: {source}')
        Path(str(target) + '.import').write_text(import_config)
        item['source_path'] = str(source)
    record['reproduction'] = {
        'source_evidence_directory': str(HERE),
        'relocated_assets_root': str(assets_root),
        'exact_hash_inputs_verified': len(located),
        'import_parameter_override': {'meshes/force_disable_compression': True},
        'scope': 'New import-config validation only; original GLB bytes and historical PASS scope are unchanged.'
    }
    (out / 'validation_manifest.json').write_text(json.dumps(record, indent=2) + '\n')
    commands = [
        ([args.godot, '--headless', '--path', str(out), '--import'], 'godot_import.log'),
        ([args.godot, '--headless', '--path', str(out), '--script', 'validate_imports.gd'], 'godot_runtime.log'),
        ([args.godot, '--headless', '--path', str(out), '--script', 'scan_imported_triangles.gd'], 'imported_triangle_scan.log'),
    ]
    phases = []
    for command, name in commands:
        started = time.monotonic()
        timeout = False
        with (out / name).open('x') as log:
            try:
                process = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=args.timeout)
                exit_code = process.returncode
            except subprocess.TimeoutExpired:
                exit_code = None
                timeout = True
        errors = [line for line in (out / name).read_text(errors='replace').splitlines() if re.search(r'(^|\s)(?:SCRIPT )?ERROR:', line)]
        phases.append({'command': command, 'exit_code': exit_code, 'timeout': timeout, 'seconds': round(time.monotonic() - started, 3), 'error_lines': errors, 'log': name})
        print(f'{name}: exit={exit_code}, timeout={timeout}, error_lines={len(errors)}', flush=True)
        if exit_code != 0 or errors:
            break
    report = read_json(out / 'godot_validation_report.json')
    scan = read_json(out / 'imported_triangle_scan.json')
    physics_assets = [asset for asset in report.get('assets', []) if asset.get('physics_shape_tests')]
    shapes = [shape for asset in physics_assets for shape in asset['physics_shape_tests']]
    samples = [sample for shape in shapes for sample in shape.get('samples', [])]
    physics = {
        'files': len(physics_assets), 'shapes': len(shapes),
        'passed_shapes': sum(shape.get('passed') is True for shape in shapes),
        'outward_closed_shapes': sum(shape.get('surface_orientation', {}).get('closed_manifold') is True and shape.get('surface_orientation', {}).get('outward_godot_clockwise') is True for shape in shapes),
        'surface_samples': len(samples), 'passed_surface_samples': sum(sample.get('passed') is True for sample in samples),
        'method': 'Original explicit static concave trimesh adapter, sampled-surface ray, sphere sweep and overlap. No town/dynamic adapter.'
    }
    copied_inputs_unchanged = all(digest(out / relative) == item['sha256'] for item, source, relative in located)
    source_inputs_unchanged = all(digest(source) == item['sha256'] for item, source, relative in located)
    input_integrity = {'exact_hash_inputs': len(located), 'copied_inputs_unchanged': copied_inputs_unchanged, 'source_inputs_unchanged': source_inputs_unchanged}
    godot_summary = report.get('summary', {})
    scan_summary = scan.get('summary', {})
    actual_configs = scan.get('assets', [])
    surfaces = [surface for asset in actual_configs for mesh in asset.get('meshes', []) for surface in mesh.get('surfaces', [])]
    original_keys = set(keys)
    report_keys = {(asset.get('id'), asset.get('level')) for asset in report.get('assets', [])}
    scan_keys = {(asset.get('id'), asset.get('level')) for asset in actual_configs}
    gates = {
        'three_phases_completed': len(phases) == 3,
        'all_phase_exits_zero_without_errors': len(phases) == 3 and all(phase['exit_code'] == 0 and not phase['error_lines'] for phase in phases),
        'exact_175_structural_passes': godot_summary.get('status') == 'passed' and godot_summary.get('asset_count') == EXPECTED_ASSETS and godot_summary.get('passed') == EXPECTED_ASSETS and godot_summary.get('failed') == 0 and len(report.get('assets', [])) == EXPECTED_ASSETS and report_keys == original_keys,
        'full_static_physics_coverage': physics['files'] == EXPECTED_PHYSICS_FILES and physics['shapes'] == physics['passed_shapes'] == physics['outward_closed_shapes'] == EXPECTED_PHYSICS_SHAPES and physics['surface_samples'] == physics['passed_surface_samples'] == EXPECTED_PHYSICS_SAMPLES,
        'exact_175_zeroarea_passes': scan_summary.get('status') == 'passed' and scan_summary.get('assets') == EXPECTED_ASSETS and scan_summary.get('passed_assets') == EXPECTED_ASSETS and scan_summary.get('failed_assets') == 0 and scan_summary.get('degenerate_triangles') == 0 and scan_summary.get('triangles') == EXPECTED_TRIANGLES and len(actual_configs) == EXPECTED_ASSETS and scan_keys == original_keys,
        'all_import_configs_disable_compression': len(actual_configs) == EXPECTED_ASSETS and all(asset.get('import_force_disable_compression') is True for asset in actual_configs),
        'all_scanned_surface_compression_flags_off': len(surfaces) > 0 and all(surface.get('compression_flag_enabled') is False for surface in surfaces),
        'input_bytes_unchanged': source_inputs_unchanged and copied_inputs_unchanged,
    }
    passed = all(gates.values())
    result = {
        'utc': datetime.now(timezone.utc).isoformat(),
        'status': 'passed_structural_static_physics_and_imported_triangle_checks' if passed else 'failed_or_incomplete',
        'godot_version': EXPECTED_GODOT, 'phases': phases, 'gates': gates,
        'godot_summary': godot_summary, 'physics': physics, 'triangle_scan_summary': scan_summary,
        'input_integrity': input_integrity,
        'import_settings': {'meshes/force_disable_compression': True, 'confirmed_assets': sum(asset.get('import_force_disable_compression') is True for asset in actual_configs), 'uncompressed_surfaces': sum(surface.get('compression_flag_enabled') is False for surface in surfaces)},
        'xdg_environment': {key: env[key] for key in ('XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_CONFIG_HOME')},
        'scope': 'Exact-hash 175 GLBs: 72 LOD0, 38 LOD1, 65 collision proxies. Fresh import; original static-physics harness; base-surface imported-triangle scan.',
        'history': 'Original structural/static-physics PASS did not test zero area. Later read-only audit found 24 exact-zero triangles in compressed LOD0/bicycle. This new result applies only to explicit compression-disabled imports and does not rewrite history.',
        'limits': ['KHR_materials_ior is unsupported by this recorded importer; source glass IOR is not applied.', 'No rendered screenshots, GPU/FPS, optical/visual sign-off, dynamic bodies, town navigation, automatic LOD switching or Unity/Unreal certification.', 'Base-surface arrays only; engine-generated internal LOD index buffers and shadow meshes are not included in the triangle scan.'],
    }
    (out / 'reproduction_summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0 if passed else 2


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f'REPRODUCTION_BLOCKED: {error}', file=sys.stderr)
        raise SystemExit(3)
