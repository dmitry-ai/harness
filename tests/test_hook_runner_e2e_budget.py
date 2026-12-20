# 2026-11-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
from contextlib import closing
from pathlib import Path
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
import hashlib
import json
import os
import shutil
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
TESTS_DIR = Path(__file__).resolve().parent
for p in (SCRIPTS, TESTS_DIR):
	if str(p) not in sys.path:
		sys.path.insert(0, str(p))
from agent_tools.runtime_launchers import harness_hook_runner_source
from test_tdd_pre_tool_use_perf import _seed_multicommit_transcript
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
# @used-by :meth:`HookRunnerE2EBudgetTests.test_all_four_hooks_cold_start_budget_and_single_write_dispatch()`
def _configured_hook_specs() -> tuple[dict[str, dict], list[str]]:
	data = json.loads((WT_ROOT / 'platforms/antigravity/hooks.json').read_text(encoding='utf-8'))
	specs: dict[str, dict] = {}
	write_hooks: list[str] = []
	for section in data.values():
		for ev_name, entries in section.items():
			for item in entries or ():
				matcher = str(item.get('matcher') or '') if isinstance(item, dict) else ''
				hooks = item.get('hooks') if isinstance(item, dict) and 'hooks' in item else [item]
				for hk in hooks or ():
					cmd = str(hk.get('command') or '')
					for script in ('check_markdown_slop.py', 'check_pre_invocation.py', 'check_rules_and_server_gate.py', 'check_stop_gate.py'):
						if script in cmd:
							specs[script] = {'command': cmd, 'event': ev_name, 'timeout': float(hk['timeout'])}
					if 'PreToolUse' == ev_name and 'write_file' in matcher:
						write_hooks.append(cmd)
	return (specs, write_hooks)
# @used-by :meth:`HookRunnerE2EBudgetTests.test_cold_start_runner_stays_within_25_percent_of_hooks_json_timeout()`
def _configured_rules_gate_timeout() -> float:
	data = json.loads((WT_ROOT / 'platforms/antigravity/hooks.json').read_text(encoding='utf-8'))
	r: float | None = None
	for group in data.get('rules-and-server-gate', {}).get('PreToolUse') or ():
		for hk in group.get('hooks') or ():
			if 'check_rules_and_server_gate.py' in str(hk.get('command') or ''):
				r = float(hk['timeout'])
				break
	if None is r:
		raise AssertionError('check_rules_and_server_gate.py timeout not found in platforms/antigravity/hooks.json')
	return r
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
# @used-by :meth:`HookRunnerE2EBudgetTests.test_all_four_hooks_cold_start_budget_and_single_write_dispatch()`
def _python_flags_for_command(cmd: str) -> list[str]:
	return ['-X', 'lazy_imports=all'] if '-X lazy_imports=all' in cmd and (3, 15) <= sys.version_info else []
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
# @used-by :meth:`HookRunnerE2EBudgetTests.test_all_four_hooks_cold_start_budget_and_single_write_dispatch()`
def _seed_covered_pre_invocation(base: Path) -> tuple[Path, Path, str]:
	cid = '11111111-2222-4333-8444-555555555555'
	proj = base / 'covered_proj'
	tdir = proj / '\ua616/data/turns'
	tdir.mkdir(parents=True)
	backend = base / 'ag_backend'
	(backend / 'conversations').mkdir(parents=True)
	log = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
	log.parent.mkdir(parents=True)
	log.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Multiply 4879 by 3589.'}) + '\n', encoding='utf-8')
	with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as conn:
		conn.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT)')
		conn.execute('INSERT INTO conversation_summaries VALUES(?, ?)', (cid, ''))
		conn.commit()
	with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as conn:
		conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER)')
		conn.execute('INSERT INTO steps VALUES(0, 14, 3)')
		conn.commit()
	ident = ['antigravity', str(backend.resolve()), cid, f'ag-{cid}-0']
	key = hashlib.sha256((json.dumps(ident, ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
	(tdir / f'{key}.json').write_text(json.dumps({'key': key, 'conversation_id': cid, 'native_turn_id': f'ag-{cid}-0', 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')
	return (proj, log, cid)
# @used-by :meth:`HookRunnerE2EBudgetTests.test_all_four_hooks_cold_start_budget_and_single_write_dispatch()`
# @used-by :meth:`HookRunnerE2EBudgetTests.test_cold_start_runner_stays_within_25_percent_of_hooks_json_timeout()`
def _stage_snapshot_runner(base: Path) -> tuple[Path, Path]:
	store = base / 'snap_store'
	rel = store / 'releases/e2e_snap'
	shutil.copytree(WT_ROOT / 'scripts', rel / 'scripts', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
	for fn in ('paths.json', 'runtime.json'):
		shutil.copy2(WT_ROOT / fn, rel / fn)
	(rel / 'snapshot.json').write_text(json.dumps({'canonical_primary': WT_ROOT.as_posix(), 'commit_sha': 'e2e_snap', 'schema_version': 1}), encoding='utf-8')
	(store / 'current.json').write_text(json.dumps({'canonical_primary': WT_ROOT.as_posix(), 'current': 'e2e_snap', 'previous': None, 'version': 1}), encoding='utf-8')
	runner = base / 'harness_hook_runner.py'
	runner.write_text(harness_hook_runner_source(WT_ROOT, store_dir=store), encoding='utf-8')
	return (runner, store)
# 2026-11-25
# "Add cold-start harness_hook_runner budget test against hooks.json timeout":
# https://github.com/dmitry-ai/harness/issues/254
class HookRunnerE2EBudgetTests(unittest.TestCase):
	# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
	# @used-by :mod:`unittest`
	def test_all_four_hooks_cold_start_budget_and_single_write_dispatch(self) -> None:
		specs, write_hooks = _configured_hook_specs()
		self.assertEqual(1, len(write_hooks), f'Expected single write_file PreToolUse hook, got: {write_hooks}')
		self.assertIn('check_rules_and_server_gate.py', write_hooks[0])
		self.assertNotIn('check_markdown_slop.py', specs)
		for required in ('check_pre_invocation.py', 'check_rules_and_server_gate.py', 'check_stop_gate.py'):
			self.assertIn(required, specs)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			runner, store = _stage_snapshot_runner(base)
			repo, tx = _seed_multicommit_transcript(base, 25)
			proj, log, cid = _seed_covered_pre_invocation(base)
			env = {**os.environ, 'HARNESS_RUNTIME_STORE': str(store)}
			env.pop('HARNESS_DEV_LIVE_HOOKS', None)
			scratch_md = repo / '\ua616/data/scratch/answer-e2e.md'
			cases = (
				('pre_invocation_fast', 'check_pre_invocation.py', specs['check_pre_invocation.py'], {'conversationId': cid, 'cwd': str(proj), 'transcriptPath': str(log)}, {}),
				('rules_write_scratch_md', 'check_rules_and_server_gate.py', specs['check_rules_and_server_gate.py'], {'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(scratch_md), 'Content': 'Answer.  \n'}}}, {'decision': 'allow'}),
				('rules_run_command', 'check_rules_and_server_gate.py', specs['check_rules_and_server_gate.py'], {'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'python -c "print(4879*3589)"'}}}, {'decision': 'allow'}),
				('markdown_slop_scratch_md', 'check_markdown_slop.py', specs['check_rules_and_server_gate.py'], {'toolCall': {'name': 'write_file', 'args': {'Path': str(scratch_md), 'Content': 'Answer.  \n'}}}, {'decision': 'allow'}),
				('stop_gate_empty', 'check_stop_gate.py', specs['check_stop_gate.py'], {}, {'decision': 'allow'}),
			)
			# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
			from Df.Harness.lib.snapshot_canary_ops import dfh_is_parallel_worker_env
			scale = 2.0 if dfh_is_parallel_worker_env() else 1.0
			total_elapsed = 0.0
			for label, script, spec, payload, exp_json in cases:
				flags = _python_flags_for_command(spec['command'])
				timeout_s = float(spec['timeout'])
				budget_s = min(0.2 * timeout_s, 2.0) * scale
				t0 = time.perf_counter()
				proc = subprocess.run([sys.executable, *flags, str(runner), script], input=json.dumps(payload, ensure_ascii=False), text=True, encoding='utf-8', capture_output=True, env=env, timeout=timeout_s, check=False)
				elapsed = time.perf_counter() - t0
				total_elapsed += elapsed
				self.assertEqual(0, proc.returncode, f'{label}: stderr={proc.stderr}')
				self.assertEqual(exp_json, json.loads(proc.stdout), f'{label}: {proc.stdout}')
				self.assertLessEqual(elapsed, budget_s, f'{label}: cold start {elapsed:.3f}s exceeded budget {budget_s:.2f}s')
			self.assertLessEqual(total_elapsed, 5.0 * scale, f'Cumulative cold start across 4 hooks ({total_elapsed:.3f}s) exceeded {5.0 * scale:.2f}s')
	# @used-by :mod:`unittest`
	def test_cold_start_runner_stays_within_25_percent_of_hooks_json_timeout(self) -> None:
		# 2026-12-20 "Enable pytest-xdist worksteal runner by default with single-pass diff coverage": https://github.com/dmitry-ai/harness/issues/795
		from Df.Harness.lib.snapshot_canary_ops import dfh_is_parallel_worker_env
		timeout_s = _configured_rules_gate_timeout()
		budget_s = 0.25 * timeout_s * (2.0 if dfh_is_parallel_worker_env() else 1.0)
		self.assertGreater(timeout_s, 0.0)
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			runner, store = _stage_snapshot_runner(base)
			repo, tx = _seed_multicommit_transcript(base, 25)
			env = {**os.environ, 'HARNESS_RUNTIME_STORE': str(store)}
			env.pop('HARNESS_DEV_LIVE_HOOKS', None)
			cases = (
				('non_code_write', {'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / '\ua616/data/scratch/answer.md'), 'Content': 'Answer.\n'}}}),
				('non_writing_cmd', {'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'python scripts/harness.py answer-prepare . --response-file x.md'}}}),
				('prod_write_red', {'cwd': str(repo), 'transcriptPath': str(tx), 'toolCall': {'name': 'write_file', 'args': {'Path': str(repo / 'src/prod_next.py'), 'Content': 'X = 1\n'}}}),
			)
			for label, payload in cases:
				t0 = time.perf_counter()
				proc = subprocess.run([sys.executable, str(runner), 'check_rules_and_server_gate.py'], input=json.dumps(payload, ensure_ascii=False), text=True, encoding='utf-8', capture_output=True, env=env, timeout=timeout_s, check=False)
				elapsed = time.perf_counter() - t0
				self.assertEqual(0, proc.returncode, f'{label}: stderr={proc.stderr}')
				self.assertEqual('allow', json.loads(proc.stdout)['decision'], f'{label}: {proc.stdout}')
				self.assertLessEqual(elapsed, budget_s, f'{label}: cold start {elapsed:.3f}s exceeded 25% budget ({budget_s:.2f}s of {timeout_s:.1f}s)')
if '__main__' == __name__:
	unittest.main()
