# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import compileall
import importlib
import importlib.util
import json
import subprocess
import sys
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`run_hook_spec()`
def _check_hook_entrypoints(sdir: Path, spec: Mapping[str, Any], staged_startup: Any, out: dict[str, Any]) -> None:
	base, cid, proj, log = (Path(spec['base']), str(spec['cid']), str(spec['proj']), str(spec['log']))
	probes = (
		('check_pre_invocation.py', json.dumps({'conversationId': cid, 'cwd': proj, 'transcriptPath': log})),
		('check_rules_and_server_gate.py', json.dumps({'toolCall': {'args': {'Path': str(base / 'demo.py')}, 'name': 'read_file'}})),
		('check_markdown_slop.py', json.dumps({'toolCall': {'args': {'Path': str(base / 'demo.py')}, 'name': 'edit_file'}})),
		('check_stop_gate.py', '{}'),
	)
	for hname, pay in probes:
		mods, errs = _run_single_hook_probe(sdir, hname, pay, staged_startup)
		if None is not mods:
			out['hook_modules'][hname] = mods
		out['errors'].extend(errs)
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`run_hook_spec()`
def _check_hook_extras(staging: Path, sdir: Path, spec: Mapping[str, Any], out: dict[str, Any]) -> None:
	rg_p = sdir / 'Df/Harness/Hook/RulesServerGate.py'
	rg_src = rg_p.read_text(encoding='utf-8', errors='replace') if rg_p.is_file() else None
	out['rules_server_gate_source'] = rg_src
	_probe_canonical_hooks(staging, sdir, rg_src, out)
	_probe_turn_begin_message(sdir, spec, out)
	if (sdir / 'Df/Harness/Hook/PreInvocationGate.py').is_file():
		try:
			spec_n = importlib.import_module('Df.Harness.Gate.NestedWorkspaceCanarySpecification').NestedWorkspaceCanarySpecification
			nested_res = spec_n.run_probe(staging)
			out['nested_workspace_canary'] = nested_res
			out['errors'].extend(spec_n.evaluate_result(nested_res))
		except Exception as exc:
			out['errors'].append(f'nested_workspace_canary probe failed: {type(exc).__name__}: {exc}')
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`validate_release()`
def _check_optional_release_modules(sdir: Path, canon: Path) -> list[str]:
	errs: list[str] = []
	if (sdir / 'agent_tools/gates/__init__.py').is_file():
		gates_mod = importlib.import_module('agent_tools.gates')
		if hasattr(gates_mod, 'discover_pre_tool_gates'):
			gates_mod.discover_pre_tool_gates()
	if (sdir / 'agent_tools/path_registry.py').is_file():
		pr = importlib.import_module('agent_tools.path_registry') if (sdir / 'agent_tools/__init__.py').is_file() else _load_file_module('_snap_path_registry', sdir / 'agent_tools/path_registry.py')
		if pr._CODE_ANCHOR.resolve() != canon:
			errs.append(f'anchor mismatch: {pr._CODE_ANCHOR} != {canon}')
	if (sdir / 'agent_tools/python_integrity.py').is_file():
		pi = importlib.import_module('agent_tools.python_integrity')
		pi_errs = pi.verify_directory_python_integrity(sdir)
		if pi_errs:
			errs.append('; '.join(pi_errs[:5]))
	return errs
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_check_optional_release_modules()`
# @used-by :func:`validate_release()`
def _load_file_module(mod_name: str, file_path: Path) -> Any:
	spec = importlib.util.spec_from_file_location(mod_name, file_path)
	if None is spec or None is spec.loader:
		raise RuntimeError(f'unresolvable entrypoint: {file_path.name}')
	mod = importlib.util.module_from_spec(spec)
	spec.loader.exec_module(mod)
	return mod
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_run_single_hook_probe()`
def _parse_importtime(stderr_s: str) -> list[str]:
	mods: list[str] = []
	for ln in (stderr_s or '').splitlines():
		if ln.startswith('import time:') and '|' in ln:
			pts = ln.split('|')
			if 3 <= len(pts):
				m = pts[2].strip()
				if m and 'imported package' != m and m not in mods:
					mods.append(m)
	return mods
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_check_hook_extras()`
def _probe_canonical_hooks(staging: Path, sdir: Path, rg_src: str | None, out: dict[str, Any]) -> None:
	if (sdir / 'Df/Harness/Upwork/GlobalCustomizationManager.py').is_file():
		try:
			gcm = importlib.import_module('Df.Harness.Upwork.GlobalCustomizationManager').GlobalCustomizationManager
			hooks = gcm.canonical_global_hooks(staging)
			out['canonical_hooks'] = hooks
			if (sdir / 'Df/Harness/Gate/HookManifestOverlapSpecification.py').is_file():
				spec_m = importlib.import_module('Df.Harness.Gate.HookManifestOverlapSpecification').HookManifestOverlapSpecification
				out['errors'].extend(spec_m.evaluate_manifest(hooks, rg_src, source_label='GlobalCustomizationManager.canonical_global_hooks()'))
		except Exception as exc:
			out['errors'].append(f'canonical_global_hooks probe failed: {type(exc).__name__}: {exc}')
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_check_hook_extras()`
def _probe_turn_begin_message(sdir: Path, spec: Mapping[str, Any], out: dict[str, Any]) -> None:
	if (sdir / 'Df/Harness/lib/hook_pre_invocation_ops.py').is_file():
		try:
			cid, key = (str(spec['cid']), str(spec['turn_key']))
			fmt_fn = importlib.import_module('Df.Harness.lib.hook_pre_invocation_ops').dfh_format_turn_begin_message
			msg = fmt_fn(Path(spec['proj']), {'conversation_id': cid, 'turn_key': key}, conversation_id=cid)
			out['turn_begin_message'] = msg
			if (sdir / 'Df/Harness/Gate/TurnBeginCommandSpecification.py').is_file():
				spec_t = importlib.import_module('Df.Harness.Gate.TurnBeginCommandSpecification').TurnBeginCommandSpecification
				out['errors'].extend(spec_t.evaluate_message(msg, expected_turn_key=key, expected_conversation_id=cid))
		except Exception as exc:
			out['errors'].append(f'dfh_format_turn_begin_message probe failed: {type(exc).__name__}: {exc}')
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`_check_hook_entrypoints()`
def _run_single_hook_probe(sdir: Path, hname: str, pay: str, staged_startup: Any) -> tuple[list[str] | None, list[str]]:
	hp = sdir / hname
	if not hp.is_file():
		r: tuple[list[str] | None, list[str]] = (None, [f'HookStartupBudgetSpecification: missing hook entrypoint {hname}'] if (sdir / 'check_rules_and_server_gate.py').is_file() else [])
	else:
		p = subprocess.run([sys.executable, '-I', '-X', 'importtime', str(hp)], input=pay, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=False, creationflags=NO_WINDOW)
		if 0 != p.returncode:
			r = (None, [f"{hname} exited with code {p.returncode}: {(p.stderr or p.stdout or '').strip()[:200]}"])
		else:
			mods = list(staged_startup.parse_importtime(p.stderr)) if None is not staged_startup else _parse_importtime(p.stderr)
			r = (mods, list(staged_startup.evaluate_importtime(hname, mods)) if None is not staged_startup else [])
	return r
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :mod:`Df.Harness.lib.canary_release_runner`
# @used-by tests/61–80/72.py::T72::t11
def main(argv: Sequence[str] | None=None) -> int:
	args = list(sys.argv[1:] if None is argv else argv)
	if not args:
		raise SystemExit('canary_release_runner requires <spec_json> path')
	spec = json.loads(Path(args[0]).read_text(encoding='utf-8'))
	mode = str(spec.get('mode') or '').strip()
	if 'validate_release' == mode:
		errs = validate_release(spec)
		if errs:
			raise SystemExit('; '.join(errs))
	elif 'hook_spec' == mode:
		print(json.dumps(run_hook_spec(spec), ensure_ascii=False))
	else:
		raise SystemExit(f'Unknown canary_release_runner mode: {mode!r}')
	return 0
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`main()`
def run_hook_spec(spec: Mapping[str, Any]) -> dict[str, Any]:
	staging, cid, key = (Path(spec['staging']).resolve(), str(spec['cid']), str(spec['turn_key']))
	sdir = staging / 'scripts'
	out: dict[str, Any] = {'canonical_hooks': None, 'errors': [], 'hook_modules': {}, 'nested_workspace_canary': None, 'probe_cid': cid, 'probe_turn_key': key, 'rules_server_gate_source': None, 'turn_begin_message': None}
	if sdir.is_dir():
		sdir_s = str(sdir)
		if sdir_s not in sys.path:
			sys.path.insert(0, sdir_s)
		staged_startup = importlib.import_module('Df.Harness.Gate.HookStartupBudgetSpecification').HookStartupBudgetSpecification if (sdir / 'Df/Harness/Gate/HookStartupBudgetSpecification.py').is_file() else None
		_check_hook_entrypoints(sdir, spec, staged_startup, out)
		_check_hook_extras(staging, sdir, spec, out)
	return out
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
# @used-by :func:`main()`
# @used-by tests/61–80/72.py::T72::t6
def validate_release(spec: Mapping[str, Any]) -> list[str]:
	staging, canon = (Path(spec['staging']).resolve(), Path(spec['canonical_primary']).resolve())
	sdir, errs = (staging / 'scripts', [])
	if not compileall.compile_dir(str(sdir), quiet=1, force=True):
		errs.append('compileall failed')
	else:
		sdir_s = str(sdir)
		if sdir_s not in sys.path:
			sys.path.insert(0, sdir_s)
		for idx, name in enumerate(spec.get('entrypoints') or ()):
			ep = sdir / str(name)
			if not ep.is_file():
				errs.append(f'missing entrypoint: {name}')
			else:
				_load_file_module(f'_snap_probe_{idx}_{ep.stem}', ep)
		if not errs:
			errs.extend(_check_optional_release_modules(sdir, canon))
	return errs
if '__main__' == __name__:
	raise SystemExit(main())
