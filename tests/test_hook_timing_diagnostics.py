# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add conditional diagnostic fields to HookTimingLogRepository and hook runner telemetry": https://github.com/dmitry-ai/harness/issues/597
from __future__ import annotations
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_ALLOW_STUB = 'import json, sys\nsys.stdin.read()\nsys.stdout.write(json.dumps({"decision": "allow"}))\n'
_ERR_EMPTY_STUB = 'import sys\nsys.stdin.read()\nraise SystemExit(3)\n'
_ERR_TEXT_STUB = 'import sys\nsys.stdin.read()\nsys.stdout.write("fatal non-json boom\\n")\nraise SystemExit(2)\n'
_LKG_REASON_STUB = 'import json, sys\nsys.stdin.read()\nsys.stdout.write(json.dumps({"decision": "deny", "reason": "lkg reason"}))\n'
_SLEEP_STUB = 'import sys, time\nsys.stdin.read()\ntime.sleep(3.0)\n'
_TERM_MULTI_STEP_STUB = 'import json, sys\nsys.stdin.read()\nsys.stdout.write(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": "note"}}, {"errorMessage": {"userMessage": "Harness PreInvocation turn-begin blocked: expected_root=A, observed_root=B"}}], "terminationBehavior": "terminate"}))\n'
_TERM_REASON_STUB = 'import json, sys\nsys.stdin.read()\nsys.stdout.write(json.dumps({"terminationBehavior": "terminate", "reason": "ws mismatch"}))\n'
# @used-by :meth:`HookTimingDiagnosticsTests.test_02_launcher_renderer_and_runner_capture_terminate_and_error_diagnostics()`
# @used-by :meth:`HookTimingDiagnosticsTests.test_03_watchdog_timeout_fallback_preserves_detail_override_over_lkg_reason()`
def _run_hook(runner: Path, store: Path, script: str, payload: dict, *, extra_env: dict[str, str] | None=None) -> subprocess.CompletedProcess:
	env = {**os.environ, 'HARNESS_RUNTIME_STORE': str(store), **(extra_env or {})}
	env.pop('HARNESS_DEV_LIVE_HOOKS', None)
	return subprocess.run([sys.executable, str(runner), script], input=json.dumps(payload), text=True, encoding='utf-8', capture_output=True, env=env, timeout=15, check=False)
# @used-by :meth:`HookTimingDiagnosticsTests.test_02_launcher_renderer_and_runner_capture_terminate_and_error_diagnostics()`
# @used-by :meth:`HookTimingDiagnosticsTests.test_03_watchdog_timeout_fallback_preserves_detail_override_over_lkg_reason()`
def _stage_store(base: Path, scripts: dict[str, str], *, prev_scripts: dict[str, str] | None=None) -> tuple[Path, Path]:
	from Df.Harness.Runtime.LauncherRenderer import LauncherRenderer
	store = base / 'runtime-snapshots'
	cur_dir = store / 'releases/cur123/scripts'
	cur_dir.mkdir(parents=True, exist_ok=True)
	for name, src in scripts.items():
		(cur_dir / name).write_text(src, encoding='utf-8')
	prev_sha = None
	if None is not prev_scripts:
		prev_sha = 'prev456'
		prev_dir = store / 'releases/prev456/scripts'
		prev_dir.mkdir(parents=True, exist_ok=True)
		for name, src in prev_scripts.items():
			(prev_dir / name).write_text(src, encoding='utf-8')
	(store / 'current.json').write_text(json.dumps({'current': 'cur123', 'previous': prev_sha, 'version': 1}), encoding='utf-8')
	runner = base / 'harness_hook_runner.py'
	runner.write_text(LauncherRenderer(WT_ROOT, store_dir=store, kind='hook_runner').run(), encoding='utf-8')
	return (store, runner)
class HookTimingDiagnosticsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_repository_diagnostic_constants_and_conditional_enrichment(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		self.assertEqual(('cwd', 'detail'), HookTimingLogRepository.OPTIONAL_DIAGNOSTIC_FIELDS)
		# 2026-12-22 "Implement event-typed fail-closed watchdog timeout policy in hook runner": https://github.com/dmitry-ai/harness/issues/837
		# 2026-12-24 "Raise hook watchdog budget with worktree self-repair allowlist and fast watchdog tests": https://github.com/dmitry-ai/harness/issues/879
		self.assertEqual(('terminate', 'error', 'timeout_fallback', 'timeout_deny', 'timeout_recovery_allow', 'timeout_self_repair_allow'), HookTimingLogRepository.DIAGNOSTIC_DECISIONS)
		self.assertEqual(400, HookTimingLogRepository.MAX_DIAGNOSTIC_CHARS)
		with tempfile.TemporaryDirectory() as td:
			store = Path(td).resolve()
			repo = HookTimingLogRepository(store)
			cid = '11111111-2222-4333-8444-555555555551'
			legacy_line = json.dumps({'ts': '2026-12-08T00:10:00.000Z', 'script': 'check_stop_gate.py', 'event': 'Stop', 'conversation_id': cid, 'elapsed_ms': 12.0, 'decision': 'allow', 'snapshot_sha': 's0'}) + '\n'
			repo.log_path().write_text(legacy_line, encoding='utf-8')
			long_detail = '  ' + ('x' * 500) + '  '
			self.assertTrue(repo.append_record({'ts': '2026-12-08T00:11:00.000Z', 'script': 'check_pre_invocation.py', 'event': 'PreInvocation', 'conversation_id': cid, 'elapsed_ms': 50.0, 'decision': 'terminate', 'snapshot_sha': 's1', 'cwd': '  C:/work/proj  ', 'detail': long_detail}))
			self.assertTrue(repo.append_record({'ts': '2026-12-08T00:12:00.000Z', 'script': 'check_pre_invocation.py', 'event': 'PreInvocation', 'conversation_id': cid, 'elapsed_ms': 20.0, 'decision': 'terminate', 'snapshot_sha': 's1', 'cwd': '   ', 'detail': None}))
			self.assertTrue(repo.append_record({'ts': '2026-12-08T00:13:00.000Z', 'script': 'check_stop_gate.py', 'event': 'Stop', 'conversation_id': cid, 'elapsed_ms': 15.0, 'decision': 'allow', 'snapshot_sha': 's1', 'cwd': 'C:/work/proj', 'detail': 'should_drop'}))
			rows = repo.query(conversation_id=cid)
			self.assertEqual(4, len(rows))
			self.assertEqual(HookTimingLogRepository.SCHEMA_FIELDS, tuple(rows[0].keys()))
			self.assertEqual('C:/work/proj', rows[1]['cwd'])
			self.assertEqual(400, len(rows[1]['detail']))
			self.assertEqual('x' * 400, rows[1]['detail'])
			self.assertEqual(HookTimingLogRepository.SCHEMA_FIELDS, tuple(rows[2].keys()))
			self.assertEqual(HookTimingLogRepository.SCHEMA_FIELDS, tuple(rows[3].keys()))
			summary = HookTimingLogRepository.summarize(rows)
			self.assertEqual('C:/work/proj', summary['invocations'][1]['cwd'])
			self.assertEqual(400, len(summary['invocations'][1]['detail']))
	# @used-by :mod:`unittest`
	def test_02_launcher_renderer_and_runner_capture_terminate_and_error_diagnostics(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		from Df.Harness.Runtime.LauncherRenderer import LauncherRenderer
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			store, runner = _stage_store(base, {'check_pre_invocation.py': _TERM_MULTI_STEP_STUB, 'check_stop_gate.py': _ALLOW_STUB, 'check_rules_and_server_gate.py': _ERR_TEXT_STUB, 'check_markdown_slop.py': _ERR_EMPTY_STUB, 'term_reason.py': _TERM_REASON_STUB})
			src = runner.read_text(encoding='utf-8')
			self.assertTrue(src.isascii())
			for tok in ('TIMING_OPTIONAL_DIAGNOSTIC_FIELDS', 'TIMING_DIAGNOSTIC_DECISIONS', 'TIMING_MAX_DIAGNOSTIC_CHARS'):
				self.assertIn(tok, src)
			git_src = LauncherRenderer(WT_ROOT, store_dir=store, kind='git_hook').run()
			self.assertNotIn('TIMING_OPTIONAL_DIAGNOSTIC_FIELDS', git_src)
			cid = '11111111-2222-4333-8444-555555555552'
			self.assertEqual(0, _run_hook(runner, store, 'check_pre_invocation.py', {'conversationId': cid, 'cwd': 'C:/work/Software/Google/Gemini'}).returncode)
			self.assertEqual(0, _run_hook(runner, store, 'term_reason.py', {'conversationId': cid, 'workspacePaths': ['C:/work/ws/only']}).returncode)
			self.assertEqual(2, _run_hook(runner, store, 'check_rules_and_server_gate.py', {'conversationId': cid, 'cwd': 'C:/work/err1'}).returncode)
			self.assertEqual(3, _run_hook(runner, store, 'check_markdown_slop.py', {'conversationId': cid, 'workspacePaths': ['C:/work/err2']}).returncode)
			self.assertEqual(0, _run_hook(runner, store, 'check_stop_gate.py', {'conversationId': cid, 'cwd': 'C:/work/allow'}).returncode)
			rows = HookTimingLogRepository(store).query(conversation_id=cid)
			by_script = {r['script']: r for r in rows}
			self.assertEqual('C:/work/Software/Google/Gemini', by_script['check_pre_invocation.py']['cwd'])
			self.assertIn('expected_root=A, observed_root=B', by_script['check_pre_invocation.py']['detail'])
			self.assertEqual('C:/work/ws/only', by_script['term_reason.py']['cwd'])
			self.assertEqual('ws mismatch', by_script['term_reason.py']['detail'])
			self.assertEqual('C:/work/err1', by_script['check_rules_and_server_gate.py']['cwd'])
			self.assertEqual('fatal non-json boom', by_script['check_rules_and_server_gate.py']['detail'])
			self.assertEqual('C:/work/err2', by_script['check_markdown_slop.py']['cwd'])
			self.assertEqual('rc=3', by_script['check_markdown_slop.py']['detail'])
			self.assertEqual(HookTimingLogRepository.SCHEMA_FIELDS, tuple(by_script['check_stop_gate.py'].keys()))
	# @used-by :mod:`unittest`
	def test_03_watchdog_timeout_fallback_preserves_detail_override_over_lkg_reason(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			store, runner = _stage_store(base, {'check_pre_invocation.py': _SLEEP_STUB}, prev_scripts={'check_pre_invocation.py': _LKG_REASON_STUB})
			cid = '11111111-2222-4333-8444-555555555553'
			proc = _run_hook(runner, store, 'check_pre_invocation.py', {'conversationId': cid, 'workspacePaths': ['C:/work/timeout_proj']}, extra_env={'HARNESS_HOOK_WATCHDOG_SECONDS': '0.15'})
			# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
			# 2026-12-22 "Implement event-typed fail-closed watchdog timeout policy in hook runner": https://github.com/dmitry-ai/harness/issues/837
			self.assertEqual(0, proc.returncode, proc.stderr)
			self.assertEqual({}, json.loads(proc.stdout))
			rows = HookTimingLogRepository(store).query(conversation_id=cid)
			self.assertEqual(1, len(rows))
			self.assertEqual('timeout_fallback', rows[0]['decision'])
			self.assertEqual('C:/work/timeout_proj', rows[0]['cwd'])
			self.assertIn('Hook watchdog timeout after 0.15s', rows[0]['detail'])
			self.assertNotEqual('lkg reason', rows[0]['detail'])
if '__main__' == __name__:
	unittest.main()
