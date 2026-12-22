# 2026-11-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
from contextlib import closing
from pathlib import Path
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
import hashlib
import json
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
import sqlite3
import subprocess
import sys
import tempfile
import unittest
HARNESS_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = HARNESS_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
# @used-by :meth:`HookLazyImportsTests.test_importtime_cold_start_budgets_across_hooks_package_and_cli()`
# @used-by :meth:`HookLazyImportsTests.test_importtime_cold_start_rules_gate_command_and_scratch_markdown()`
def _matches_prefix(mod: str, prefixes: tuple[str, ...]) -> bool:
	return any((mod == pfx or mod.startswith(f'{pfx}.') for pfx in prefixes))
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
# @used-by :func:`_run_importtime_probe()`
def _parse_importtime(stderr_text: str) -> tuple[str, ...]:
	mods: list[str] = []
	for line in (stderr_text or '').splitlines():
		if line.startswith('import time:') and '|' in line:
			parts = line.split('|')
			if 3 <= len(parts):
				mod = parts[2].strip()
				if mod and 'imported package' != mod and mod not in mods:
					mods.append(mod)
	return tuple(mods)
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
# @used-by :meth:`HookLazyImportsTests.test_importtime_cold_start_budgets_across_hooks_package_and_cli()`
# @used-by :meth:`HookLazyImportsTests.test_importtime_cold_start_rules_gate_command_and_scratch_markdown()`
def _run_importtime_probe(args: list[str] | tuple[str, ...], *, stdin_text: str | None=None, expected_rc: int | tuple[int, ...]=0) -> dict:
	allowed = (expected_rc,) if isinstance(expected_rc, int) else tuple(expected_rc)
	if None is stdin_text:
		proc = subprocess.run([sys.executable, '-I', '-X', 'importtime', *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=False)
	else:
		proc = subprocess.run([sys.executable, '-I', '-X', 'importtime', *args], input=stdin_text, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=False)
	if proc.returncode not in allowed:
		raise AssertionError(f'Probe {args!r} exited with {proc.returncode} (expected {allowed}): {(proc.stderr or proc.stdout)[:400]}')
	return {'modules': _parse_importtime(proc.stderr), 'returncode': proc.returncode, 'stderr': proc.stderr, 'stdout': proc.stdout}
# @used-by :meth:`HookLazyImportsTests.test_cdp_bypass_py_edit_and_read_skip_git_gate_and_still_blocks_loopback()`
# @used-by :meth:`HookLazyImportsTests.test_check_markdown_slop_non_md_edit_skips_domain_imports()`
# @used-by :meth:`HookLazyImportsTests.test_rules_gate_import_and_read_file_and_schedule_skip_heavy_modules()`
def _run_probe(code: str) -> dict:
	proc = subprocess.run([sys.executable, '-I', '-c', code, str(SCRIPTS.resolve())], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=True)
	return json.loads(proc.stdout)
# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
# @used-by :meth:`HookLazyImportsTests.test_importtime_cold_start_budgets_across_hooks_package_and_cli()`
# @used-by :meth:`HookLazyImportsTests.test_importtime_cold_start_rules_gate_command_and_scratch_markdown()`
def _seed_covered_turn(base: Path) -> tuple[Path, Path, str]:
	cid = '11111111-2222-4333-8444-555555555555'
	proj = base / 'proj'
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
# 2026-11-24
# "Convert PreToolUse hook entry points to lazy tool-scoped imports":
# https://github.com/dmitry-ai/harness/issues/187
class HookLazyImportsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_cdp_bypass_py_edit_and_read_skip_git_gate_and_still_blocks_loopback(self) -> None:
		code = (
			'import json, sys\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'from agent_tools.gates import cdp_bypass\n'
			'r1 = cdp_bypass.check("read_file", {"Path": "C:/tmp/mod.py"}, {})\n'
			'r2 = cdp_bypass.check("edit_file", {"Path": "C:/tmp/mod.py", "Target": "a", "Replacement": "b = 2"}, {})\n'
			'loaded = [m for m in ("agent_tools.git_gate", "agent_tools.path_registry", "agent_tools.runtime", "agent_tools.shell_audit") if m in sys.modules]\n'
			'print(json.dumps({"r1": r1, "r2": r2, "loaded": loaded}))\n'
		)
		out = _run_probe(code)
		self.assertIsNone(out['r1'])
		self.assertIsNone(out['r2'])
		self.assertEqual([], out['loaded'], f'Unexpected eager imports in cdp_bypass: {out["loaded"]}')
		from agent_tools.gates.cdp_bypass import check
		with tempfile.TemporaryDirectory() as td:
			other = Path(td).resolve() / 'ext.py'
			self.assertIsNotNone(check('read_file', {'Path': str(Path(td).resolve() / 'DevToolsActivePort')}, {}))
			self.assertIsNotNone(check('write_file', {'Path': str(other), 'Content': 'URL = "http://127.0.0.1:9222/devtools/page/1"\n'}, {}))
	# @used-by :mod:`unittest`
	def test_check_markdown_slop_non_md_edit_skips_domain_imports(self) -> None:
		code = (
			'import json, sys\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'import check_markdown_slop as cms\n'
			'dec = cms._evaluate_payload({"toolCall": {"name": "edit_file", "args": {"Path": "scripts/demo.py", "Target": "x", "Replacement": "y"}}})\n'
			'loaded = [m for m in ("agent_tools.path_registry", "agent_tools.source_grounding", "agent_tools.git_gate") if m in sys.modules]\n'
			'print(json.dumps({"decision": dec, "loaded": loaded}))\n'
		)
		out = _run_probe(code)
		self.assertEqual('allow', out['decision']['decision'])
		self.assertEqual([], out['loaded'], f'check_markdown_slop eagerly imported: {out["loaded"]}')
	# @used-by :mod:`unittest`
	def test_discover_pre_tool_gates_tool_filtering_and_manifest_parity(self) -> None:
		from agent_tools.gates import _BUILTIN_TOOLS_MANIFEST, discover_pre_tool_gates
		read_names = [g['name'] for g in discover_pre_tool_gates(tool_name='read_file')]
		# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
		self.assertEqual(['REVIEWER-ISOLATION-GATE', 'REVIEW-1-BULK-SOURCE-GATE', 'CDP-BYPASS-GATE'], read_names)
		sched_names = [g['name'] for g in discover_pre_tool_gates(tool_name='schedule')]
		self.assertEqual(['EXEC-4-SCHEDULE-GATE'], sched_names)
		all_gates = discover_pre_tool_gates()
		self.assertGreaterEqual(len(all_gates), 14)
		for gate in all_gates:
			stem = gate['module'].rsplit('.', 1)[-1]
			self.assertIn(stem, _BUILTIN_TOOLS_MANIFEST, f'Missing manifest entry for {stem}')
			self.assertEqual(set(_BUILTIN_TOOLS_MANIFEST[stem]), set(gate['tools'] or ()), f'Manifest mismatch for {stem}')
	# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
	# @used-by :mod:`unittest`
	def test_importtime_cold_start_budgets_across_hooks_package_and_cli(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, log, cid = _seed_covered_turn(base)
			scratch_md = proj / '\ua616/data/scratch/answer-deadbeef.md'
			cases = (
				('agent_tools_init', ['-c', f'import sys; sys.path.insert(0, {str(SCRIPTS.resolve())!r}); import agent_tools'], None, 0, 60, ('agent_tools.statements', 'agent_tools.completion', 'agent_tools.runtime', 'agent_tools.workflow', 'Df'), None),
				('check_pre_invocation_fast_exit', [str(SCRIPTS / 'check_pre_invocation.py')], json.dumps({'conversationId': cid, 'cwd': str(proj), 'transcriptPath': str(log)}), 0, 160, ('agent_tools', 'Df'), {}),
				('check_markdown_slop_py', [str(SCRIPTS / 'check_markdown_slop.py')], json.dumps({'toolCall': {'name': 'edit_file', 'args': {'Path': str(base / 'demo.py')}}}), 0, 150, ('agent_tools', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Gate', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Runtime', 'Df.Harness.Tdd'), {'decision': 'allow'}),
				('check_markdown_slop_scratch_md', [str(SCRIPTS / 'check_markdown_slop.py')], json.dumps({'toolCall': {'name': 'write_file', 'args': {'Path': str(scratch_md), 'Content': '4879 x 3589 = 17510731.  \n'}}}), 0, 200, ('agent_tools.completion', 'agent_tools.git_gate', 'agent_tools.path_registry', 'agent_tools.repo_link_gate', 'agent_tools.runtime', 'agent_tools.workflow', 'Df.Harness.Completion', 'Df.Harness.Grounding.LocalSourceAuditor', 'Df.Harness.Runtime', 'Df.Harness.Tdd'), {'decision': 'allow'}),
				('check_stop_gate', [str(SCRIPTS / 'check_stop_gate.py')], '{}', 0, 245, ('agent_tools.completion', 'agent_tools.statements', 'agent_tools.upwork_project', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Arch', 'Df.Harness.Shadow', 'Df.Harness.Upwork'), {'decision': 'allow'}),
				('harness_answer_prepare_help', [str(SCRIPTS / 'harness.py'), 'answer-prepare', '--help'], None, 0, 240, ('agent_tools.completion', 'agent_tools.statements', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Arch', 'Df.Harness.Completion', 'Df.Harness.Runtime.SnapshotPromoter', 'Df.Harness.Shadow'), None),
				('harness_answer_prepare_missing_arg', [str(SCRIPTS / 'harness.py'), 'answer-prepare', str(proj)], None, 2, 240, ('agent_tools.completion', 'agent_tools.statements', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Arch', 'Df.Harness.Completion', 'Df.Harness.Runtime.SnapshotPromoter', 'Df.Harness.Shadow'), None),
			)
			for label, args, stdin_txt, exp_rc, max_mods, forbidden, exp_json in cases:
				with self.subTest(case=label):
					out = _run_importtime_probe(args, stdin_text=stdin_txt, expected_rc=exp_rc)
					mods = out['modules']
					self.assertLessEqual(len(mods), max_mods, f'{label}: {len(mods)} modules exceeded ceiling {max_mods}')
					leaked = sorted({m for m in mods if _matches_prefix(m, forbidden)})
					self.assertEqual([], leaked, f'{label}: leaked forbidden modules: {leaked}')
					if None is not exp_json:
						self.assertEqual(exp_json, json.loads(out['stdout']))
	# 2026-12-07 "Add importtime cold-start probes and non-temp path regression tests": https://github.com/dmitry-ai/harness/issues/560
	# @used-by :mod:`unittest`
	def test_importtime_cold_start_rules_gate_command_and_scratch_markdown(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, log, _ = _seed_covered_turn(base)
			scratch_md = proj / '\ua616/data/scratch/answer-deadbeef.md'
			rg_script = str(SCRIPTS / 'check_rules_and_server_gate.py')
			cases = (
				('rules_gate_read_file', {'toolCall': {'name': 'read_file', 'args': {'Path': str(base / 'demo.py')}}}, 175, ('agent_tools.completion', 'agent_tools.failfast_gate', 'agent_tools.git_gate', 'agent_tools.issue_first_gate', 'agent_tools.path_registry', 'agent_tools.runtime', 'agent_tools.statements', 'agent_tools.tdd_gate', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Completion', 'Df.Harness.Git', 'Df.Harness.Path', 'Df.Harness.Tdd')),
				('rules_gate_run_command', {'cwd': str(proj), 'transcriptPath': str(log), 'toolCall': {'name': 'run_command', 'args': {'CommandLine': 'python -c "print(4879*3589)"'}}}, 400, ('agent_tools.completion', 'agent_tools.statements', 'agent_tools.upwork_project', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Perf', 'Df.Harness.Shadow', 'Df.Harness.Upwork')),
				('rules_gate_write_scratch_md', {'cwd': str(proj), 'transcriptPath': str(log), 'toolCall': {'name': 'write_file', 'args': {'Path': str(scratch_md), 'Content': '4879 x 3589 = 17510731.  \n'}}}, 450, ('agent_tools.completion', 'agent_tools.repo_link_gate', 'agent_tools.upwork_project', 'agent_tools.workflow', 'Df.Harness.Analysis', 'Df.Harness.Completion.AnswerPreparer', 'Df.Harness.Grounding.LocalSourceAuditor', 'Df.Harness.Perf', 'Df.Harness.Shadow', 'Df.Harness.Upwork')),
			)
			for label, payload, max_mods, forbidden in cases:
				with self.subTest(case=label):
					out = _run_importtime_probe([rg_script], stdin_text=json.dumps(payload, ensure_ascii=False))
					mods = out['modules']
					self.assertEqual('allow', json.loads(out['stdout'])['decision'], out['stdout'])
					self.assertLessEqual(len(mods), max_mods, f'{label}: {len(mods)} modules exceeded ceiling {max_mods}')
					leaked = sorted({m for m in mods if _matches_prefix(m, forbidden)})
					self.assertEqual([], leaked, f'{label}: leaked forbidden modules: {leaked}')
	# @used-by :mod:`unittest`
	def test_rules_gate_import_and_read_file_and_schedule_skip_heavy_modules(self) -> None:
		code_imp = (
			'import json, sys\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'import check_rules_and_server_gate as rg\n'
			'loaded = [m for m in ("agent_tools.path_registry", "agent_tools.git_gate", "agent_tools.failfast_gate", "agent_tools.gates") if m in sys.modules]\n'
			'has_lazy = callable(rg.check_rules_budget)\n'
			'print(json.dumps({"loaded": loaded, "has_lazy": has_lazy}))\n'
		)
		out_imp = _run_probe(code_imp)
		self.assertEqual([], out_imp['loaded'], f'check_rules_and_server_gate eagerly imported: {out_imp["loaded"]}')
		self.assertTrue(out_imp['has_lazy'])
		code_read = (
			'import json, sys\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'import check_rules_and_server_gate as rg\n'
			'dec = rg._evaluate_payload({"toolCall": {"name": "read_file", "args": {"Path": "C:/tmp/demo.py"}}})\n'
			'loaded = [m for m in ("agent_tools.git_gate", "agent_tools.path_registry", "agent_tools.runtime", "agent_tools.tdd_gate", "agent_tools.issue_first_gate", "agent_tools.failfast_gate") if m in sys.modules]\n'
			'print(json.dumps({"decision": dec, "loaded": loaded}))\n'
		)
		out_read = _run_probe(code_read)
		self.assertEqual('allow', out_read['decision']['decision'])
		self.assertEqual([], out_read['loaded'], f'read_file loaded heavy modules: {out_read["loaded"]}')
		code_sched = (
			'import json, sys\n'
			'sys.path.insert(0, sys.argv[1])\n'
			'import check_rules_and_server_gate as rg\n'
			'dec = rg._evaluate_payload({"toolCall": {"name": "schedule", "args": {"CronExpression": "*/5 * * * *", "Prompt": "ping"}}})\n'
			'loaded = [m for m in ("agent_tools.git_gate", "agent_tools.path_registry", "agent_tools.gates.cdp_bypass") if m in sys.modules]\n'
			'print(json.dumps({"decision": dec, "loaded": loaded}))\n'
		)
		out_sched = _run_probe(code_sched)
		self.assertEqual('allow', out_sched['decision']['decision'])
		self.assertEqual([], out_sched['loaded'], f'schedule loaded heavy modules: {out_sched["loaded"]}')
if '__main__' == __name__:
	unittest.main()
