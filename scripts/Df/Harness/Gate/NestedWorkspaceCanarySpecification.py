# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add hermetic NestedWorkspaceCanarySpecification to snapshot promotion canary": https://github.com/dmitry-ai/harness/issues/599
from __future__ import annotations
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path
from typing import Any
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
class NestedWorkspaceCanarySpecification:
	PROBE_CID = '22222222-3333-4444-8555-666666666666'
	# @used-by :meth:`NestedWorkspaceCanarySpecification.evaluate_result()`
	@staticmethod
	def __has_turn_begin_step(payload: Mapping[str, Any]) -> bool:
		steps = payload.get('injectSteps')
		r = False
		if isinstance(steps, list):
			for step in steps:
				sm = step.get('systemMessage') if isinstance(step, Mapping) else None
				msg = sm.get('systemMessage') if isinstance(sm, Mapping) else None
				if isinstance(msg, str) and 'turn-begin initialized' in msg:
					r = True
					break
		return r
	# @used-by :meth:`NestedWorkspaceCanarySpecification.run_probe()`
	@staticmethod
	def __parse_stdout_json(raw_out: str) -> Any:
		try:
			r = json.loads(raw_out) if raw_out else None
		except ValueError:
			r = None
		return r
	# @used-by :meth:`NestedWorkspaceCanarySpecification.run_probe()`
	@classmethod
	def __run_pre_invocation_cmd(cls, staging: Path, paths_file: Path, child: Path, log: Path, timeout_seconds: float) -> subprocess.CompletedProcess:
		nw = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
		env = {**os.environ, 'HARNESS_PATHS_FILE': str(paths_file), 'HARNESS_TEST_NO_FSYNC': '1'}
		env.pop('HARNESS_COMPANION_RUNTIME_JSON', None)
		env.pop('HARNESS_RUNTIME_STORE', None)
		pay = json.dumps({'conversationId': cls.PROBE_CID, 'cwd': str(child), 'transcriptPath': str(log)})
		return subprocess.run([sys.executable, '-I', str(staging / 'scripts/check_pre_invocation.py')], input=pay, capture_output=True, text=True, encoding='utf-8', errors='replace', env=env, timeout=timeout_seconds, check=False, creationflags=nw)
	# @used-by :meth:`NestedWorkspaceCanarySpecification.run_probe()`
	@classmethod
	def __seed_antigravity_store(cls, ag_home: Path, child: Path, cid: str) -> Path:
		backend = ag_home / '.gemini/antigravity'
		proj_dir = ag_home / '.gemini/config/projects'
		(backend / 'conversations').mkdir(parents=True)
		proj_dir.mkdir(parents=True)
		(proj_dir / 'nested-canary-app.json').write_text(json.dumps({'id': 'nested-canary-app', 'name': 'Nested Canary App', 'projectResources': {'resources': [{'folderUri': child.as_uri()}]}}), encoding='utf-8')
		log = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log.parent.mkdir(parents=True)
		log.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Canary nested workspace turn.'}) + '\n', encoding='utf-8')
		with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
			conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER, agent_name TEXT)')
			conn.execute('INSERT INTO conversation_summaries VALUES(?,?,?,?,?,?,?,?)', (cid, '', json.dumps([child.as_uri()]), 'CASCADE_RUN_STATUS_RUNNING', 1, 0, 0, 'primary'))
			conn.commit()
		with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as conn:
			conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
			conn.execute('INSERT INTO steps VALUES(0, 14, 3, 0, ?)', (cls.__wire(19, cls.__wire(2, b'Canary nested workspace turn.')),))
			conn.commit()
		return log
	# @used-by :meth:`NestedWorkspaceCanarySpecification.run_probe()`
	@classmethod
	def __seed_hermetic_harness(cls, staging: Path, base: Path, ag_home: Path) -> Path:
		hc = base / 'canary_harness'
		(hc / 'rules').mkdir(parents=True)
		(hc / 'platforms').mkdir(parents=True)
		for rel in ('rules/01-file-boundaries.md', 'rules/04-statement-structure.md', 'rules/08-execution-and-tools.md', 'platforms/antigravity.md'):
			(hc / rel).write_text(f'# {rel}\n', encoding='utf-8')
		paths_file = cls.__seed_hermetic_paths(staging, base, hc)
		cls.__seed_hermetic_runtime(staging, base, hc, ag_home)
		return paths_file
	# @used-by :meth:`NestedWorkspaceCanarySpecification.__seed_hermetic_harness()`
	@staticmethod
	def __seed_hermetic_paths(staging: Path, base: Path, hc: Path) -> Path:
		raw_paths = json.loads((staging / 'paths.json').read_text(encoding='utf-8-sig'))
		raw_paths.setdefault('variables', {})['HARNESS_ROOT'] = (base / 'canary_harness_root').as_posix()
		raw_paths['variables']['HARNESS_CODE'] = hc.as_posix()
		raw_paths['variables']['HARNESS_SCRIPTS_DIR'] = (staging / 'scripts').as_posix()
		raw_paths['relocations'] = {}
		raw_paths['similar_projects'] = []
		cands = raw_paths.get('project_overlays', {}).get('candidates', ['.agents/paths.json', '_/\ua616/paths.json', '\ua616/paths.json'])
		raw_paths['project_overlays'] = {'candidates': cands, 'discovery_globs': [], 'discovery_roots': []}
		paths_file = hc / 'paths.json'
		paths_file.write_text(json.dumps(raw_paths, indent='\t'), encoding='utf-8')
		return paths_file
	# @used-by :meth:`NestedWorkspaceCanarySpecification.__seed_hermetic_harness()`
	@staticmethod
	def __seed_hermetic_runtime(staging: Path, base: Path, hc: Path, ag_home: Path) -> None:
		raw_rt = json.loads((staging / 'runtime.json').read_text(encoding='utf-8-sig'))
		ag_cfg = raw_rt.setdefault('platforms', {}).setdefault('antigravity', {})
		for key in ('addons_profiles_json', 'folders_json', 'instance_overrides', 'instances_source'):
			ag_cfg.pop(key, None)
		ag_cfg['instances'] = {'A0': {'enabled': True, 'home': ag_home.as_posix(), 'label': 'Canary A0', 'user_data_dir': (base / 'ag_udd').as_posix()}}
		# 2026-12-12 "Register OpenCode platform layout and A0.O/A6.O profile resolution in runtime and paths": https://github.com/dmitry-ai/harness/issues/687
		oc_cfg = raw_rt.get('platforms', {}).get('opencode')
		if isinstance(oc_cfg, dict):
			for key in ('addons_profiles_json', 'instance_overrides', 'instances_source'):
				oc_cfg.pop(key, None)
			oc_cfg['instances'] = {'A0.O': {'enabled': True, 'home': (base / 'oc_home').as_posix(), 'label': 'Canary A0.O', 'primary': True, 'profile_id': 'A0', 'user_data_dir': (base / 'oc_udd').as_posix()}}
		(hc / 'runtime.json').write_text(json.dumps(raw_rt, indent='\t'), encoding='utf-8')
	# @used-by :meth:`NestedWorkspaceCanarySpecification.run_probe()`
	@staticmethod
	def __snapshot_ancestor_files(ancestor: Path) -> set[str]:
		found: set[str] = set()
		for sub in ('\ua616', '\ua66e'):
			root = ancestor / sub
			if root.is_dir():
				for item in root.rglob('*'):
					if item.is_file():
						found.add(item.relative_to(ancestor).as_posix())
		return found
	# @used-by :meth:`NestedWorkspaceCanarySpecification.__seed_antigravity_store()`
	@staticmethod
	def __wire(field: int, payload: bytes) -> bytes:
		out = bytearray()
		for val in ((field << 3) | 2, len(payload)):
			while True:
				b = val & 127
				val >>= 7
				out.append(b | 128 if val else b)
				if not val:
					break
		return bytes(out) + payload
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops._evaluate_hook_spec_report()`
	# @used-by :meth:`NestedWorkspaceCanarySpecification.is_satisfied_by()`
	# @used-by :meth:`test_nested_workspace_canary_spec.NestedWorkspaceCanarySpecTests.test_01_specification_evaluate_result_valid_and_failure_modes()`
	# @used-by :meth:`test_nested_workspace_canary_spec.NestedWorkspaceCanarySpecTests.test_02_canary_probe_passes_live_checkout_and_rejects_hijacking_snapshot()`
	@classmethod
	def evaluate_result(cls, result: Mapping[str, Any] | None) -> list[str]:
		if not isinstance(result, Mapping):
			r = ['NestedWorkspaceCanarySpecification: missing probe result payload']
		else:
			r = []
			rc = result.get('returncode')
			if 0 != rc:
				r.append(f"NestedWorkspaceCanarySpecification: check_pre_invocation.py exited with code {rc}: {str(result.get('stderr') or result.get('stdout') or '').strip()[:200]}")
			payload = result.get('payload')
			if not isinstance(payload, Mapping):
				r.append('NestedWorkspaceCanarySpecification: check_pre_invocation.py emitted non-JSON stdout')
			elif 'terminate' == payload.get('terminationBehavior'):
				r.append(f'NestedWorkspaceCanarySpecification: nested registered workspace terminated on turn 1 ({json.dumps(payload, ensure_ascii=False)[:200]})')
			elif not cls.__has_turn_begin_step(payload):
				r.append('NestedWorkspaceCanarySpecification: check_pre_invocation.py omitted injectSteps with "turn-begin initialized"')
			leaked = list(result.get('ancestor_new_files') or ())
			if leaked:
				r.append(f"NestedWorkspaceCanarySpecification: nested probe wrote into ancestor directory: {', '.join(leaked[:5])}")
		return r
	# @used-by :meth:`test_nested_workspace_canary_spec.NestedWorkspaceCanarySpecTests.test_01_specification_evaluate_result_valid_and_failure_modes()`
	@classmethod
	def is_satisfied_by(cls, result: Mapping[str, Any] | None) -> bool:
		return 0 == len(cls.evaluate_result(result))
	# @used-by :meth:`test_nested_workspace_canary_spec.NestedWorkspaceCanarySpecTests.test_02_canary_probe_passes_live_checkout_and_rejects_hijacking_snapshot()`
	@classmethod
	def run_probe(cls, staging: Path, *, timeout_seconds: float=30.0) -> dict[str, Any]:
		st_dir = Path(staging).resolve()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			ancestor = base / 'ancestor'
			(ancestor / '\ua616/data/turns').mkdir(parents=True)
			(ancestor / '\ua66e').mkdir(parents=True)
			child = ancestor / 'vendor/app'
			child.mkdir(parents=True)
			(child / '.md').write_text('', encoding='utf-8')
			ag_home = base / 'ag_home'
			paths_file = cls.__seed_hermetic_harness(st_dir, base, ag_home)
			log = cls.__seed_antigravity_store(ag_home, child, cls.PROBE_CID)
			before = cls.__snapshot_ancestor_files(ancestor)
			proc = cls.__run_pre_invocation_cmd(st_dir, paths_file, child, log, timeout_seconds)
			after = cls.__snapshot_ancestor_files(ancestor)
			raw_out = (proc.stdout or '').strip()
			r = {'ancestor_new_files': sorted(after - before), 'payload': cls.__parse_stdout_json(raw_out), 'returncode': proc.returncode, 'stderr': (proc.stderr or '').strip()[:300], 'stdout': raw_out[:300]}
		return r
