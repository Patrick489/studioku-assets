#!/usr/bin/env python3
"""Reproduce the archived town checks against exact-hash GLBs in a relocated package.
This is a verification script, not a preassembled runnable game or graphical viewer.
Python 3.10+ and the recorded Godot editor build must already be installed.
"""
from __future__ import annotations
import argparse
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

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--package-root', required=True, type=Path, help='Unzipped town package containing glb and textures directories')
    p.add_argument('--output', type=Path, help='New, nonexistent directory for the reproducible Godot project and results')
    p.add_argument('--godot', default=shutil.which('godot'), help='Existing Godot editor executable, e.g. godot or an absolute path')
    p.add_argument('--check-inputs', action='store_true', help='Only locate exact-hash assets; no copy, import or engine run')
    p.add_argument('--timeout', type=int, default=900)
    a = p.parse_args()
    assets_root = a.package_root.resolve(strict=True)
    record = json.loads((HERE / 'validation_manifest.json').read_text())
    by_name = {}
    for file in assets_root.rglob('*.glb'):
        by_name.setdefault(file.name, []).append(file)
    located = []
    for item in record['assets']:
        basename = Path(item['path']).name
        candidate_names = {basename, Path(item['source_path']).name, f"{item['id']}_{item['level']}.glb"}
        candidates = {f for name in candidate_names for f in by_name.get(name, [])}
        matches = [f for f in candidates if digest(f) == item['sha256']]
        if not matches:
            raise ValueError(f"Missing or modified approved input: {item['id']} / {item['level']} ({basename}, SHA-256 {item['sha256']})")
        selected = sorted(matches)[0]
        for dependency in item.get('external_dependencies', []):
            dependency_source = (selected.parent / dependency['uri']).resolve(strict=True)
            if not dependency_source.is_relative_to(assets_root) or digest(dependency_source) != dependency['sha256']:
                raise ValueError(f'Missing, modified or nonlocal texture dependency: {dependency_source}')
        located.append((item, selected))
    print(f'Exact-hash inputs verified: {len(located)}/{len(record["assets"])}')
    if a.check_inputs:
        return 0
    if not a.output:
        p.error('--output is required unless --check-inputs is used')
    if not a.godot:
        p.error('Godot is not on PATH; provide --godot with the existing editor executable')
    version = subprocess.run([a.godot, '--version'], capture_output=True, text=True, timeout=30)
    if version.returncode or EXPECTED_GODOT not in version.stdout.splitlines():
        raise ValueError(f'Expected recorded build {EXPECTED_GODOT}; received {version.stdout.strip()!r}. This script does not claim results for another engine build.')
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)  # Never replace a prior project or result.
    for name in ['project.godot', 'validate_imports.gd', 'physics_probe.gd', 'static_proxy_adapter.gd', 'validate_default_assembly.gd', 'character_route_samples.json']:
        shutil.copy2(HERE / name, out / name)
    for item, source in located:
        relative = item['path'].removeprefix('res://')
        target = out / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, target)
        if digest(target) != item['sha256']:
            raise ValueError(f'Copy checksum failed: {source}')
        for dependency in item.get('external_dependencies', []):
            dependency_source = (source.parent / dependency['uri']).resolve(strict=True)
            if not dependency_source.is_relative_to(assets_root):
                raise ValueError(f'Dependency escapes package: {dependency_source}')
            if digest(dependency_source) != dependency['sha256']:
                raise ValueError(f'Missing or modified texture dependency: {dependency_source}')
            dependency_target = out / dependency['path'].removeprefix('res://')
            dependency_target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dependency_source, dependency_target)
            if digest(dependency_target) != dependency['sha256']:
                raise ValueError(f'Texture copy checksum failed: {dependency_source}')
        Path(str(target) + '.import').write_text('[remap]\nimporter="scene"\nimporter_version=1\ntype="PackedScene"\n\n[params]\nmeshes/force_disable_compression=true\n')
        item['source_path'] = str(source)
    # Preserve original approval provenance; no new approval is fabricated.
    # Exact input hashes were verified above before any engine execution.
    record['reproduction'] = {'source_evidence_directory': str(HERE), 'relocated_assets_root': str(assets_root), 'exact_hash_inputs_verified': len(located)}
    (out / 'validation_manifest.json').write_text(json.dumps(record, indent=2) + '\n')
    env = os.environ.copy()
    for key, suffix in [('XDG_DATA_HOME', 'data'), ('XDG_CACHE_HOME', 'cache'), ('XDG_CONFIG_HOME', 'config')]:
        folder = out / '.local' / suffix
        folder.mkdir(parents=True, exist_ok=True)
        env[key] = str(folder)
    phases = []
    commands = [([a.godot, '--headless', '--path', str(out), '--import'], 'godot_import.log'), ([a.godot, '--headless', '--path', str(out), '--script', 'validate_imports.gd'], 'godot_runtime.log'), ([a.godot, '--headless', '--path', str(out), '--script', 'validate_default_assembly.gd'], 'godot_assembly.log')]
    for command, name in commands:
        start = time.monotonic()
        with (out / name).open('w') as log:
            result = subprocess.run(command, env=env, stdout=log, stderr=subprocess.STDOUT, timeout=a.timeout)
        errors = [line for line in (out / name).read_text(errors='replace').splitlines() if re.search(r'(^|\s)(?:SCRIPT )?ERROR:', line)]
        phases.append({'command': command, 'exit_code': result.returncode, 'seconds': time.monotonic() - start, 'error_lines': errors, 'log': name})
        if result.returncode or errors:
            break
    report_path = out / 'godot_validation_report.json'
    report = json.loads(report_path.read_text()) if report_path.exists() else {}
    assembly_path = out / 'godot_assembly_report.json'
    assembly = json.loads(assembly_path.read_text()) if assembly_path.exists() else {}
    passed = assembly.get('status') == 'passed' and len(phases) == 3 and all(x['exit_code'] == 0 and not x['error_lines'] for x in phases) and report.get('summary', {}).get('status') == 'passed'
    result = {'status': 'passed_structural_and_static_physics_checks' if passed else 'failed_or_incomplete', 'phases': phases, 'godot_summary': report.get('summary'), 'assembly_summary': {k: v for k, v in assembly.items() if k not in ('physics_tests', 'character_contact_tests')}, 'scope': 'Exact-hash 54 town GLBs and verified texture dependencies; 17 default visual files plus 17 supplied collision files in one scene. Includes deterministic exterior and 0.35m character-scale sampled physics. No complete game/navigation claim', 'limits': ['KHR_materials_ior is unsupported by this recorded build; source glass IOR is not applied', 'No rendered screenshot, GPU/FPS, optical sign-off, dynamic body behavior, automatic LOD switching or Unity/Unreal certification']}
    (out / 'reproduction_summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))
    return 0 if passed else 2

if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        print(f'REPRODUCTION_BLOCKED: {error}', file=sys.stderr)
        raise SystemExit(3)
