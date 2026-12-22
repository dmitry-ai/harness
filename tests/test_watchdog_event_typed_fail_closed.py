# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement event-typed fail-closed watchdog timeout policy in hook runner": https://github.com/dmitry-ai/harness/issues/837
from __future__ import annotations
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
for _p in (WT_ROOT / 'scripts', WT_ROOT / 'tests'):
	if str(_p) not in sys.path:
		sys.path.insert(0, str(_p))
_HUNG_STUB = 'import sys, time\nsys.stdin.read()\ntime.sleep(30.0)\n'
# @used-by :meth:`WatchdogEventTypedFailClosedTests.test_01_pretool_mutating_dispatch_and_malformed_json_fail_closed()`
# @used-by :meth:`WatchdogEventTypedFailClosedTests.test_02_pretool_readonly_and_recovery_allowlist_pass_while_chaining_denied()`
# @used-by :meth:`WatchdogEventTypedFailClosedTests.test_03_pre_invocation_emits_empty_json_and_stop_never_emits_deny()`
def _run_raw(runner: Path, store: Path, script: str, raw_stdin: str) -> subprocess.CompletedProcess:
	env = {**os.environ, 'HARNESS_HOOK_WATCHDOG_SECONDS': '0.12', 'HARNESS_RUNTIME_STORE': str(store)}
	env.pop('HARNESS_DEV_LIVE_HOOKS', None)
	return subprocess.run([sys.executable, str(runner), script], input=raw_stdin, text=True, encoding='utf-8', capture_output=True, env=env, timeout=15, check=False)
# @used-by :meth:`WatchdogEventTypedFailClosedTests.test_01_pretool_mutating_dispatch_and_malformed_json_fail_closed()`
# @used-by :meth:`WatchdogEventTypedFailClosedTests.test_02_pretool_readonly_and_recovery_allowlist_pass_while_chaining_denied()`
# @used-by :meth:`WatchdogEventTypedFailClosedTests.test_03_pre_invocation_emits_empty_json_and_stop_never_emits_deny()`
def _stage_hung_runner(base: Path) -> tuple[Path, Path]:
	from Df.Harness.Runtime.LauncherRenderer import LauncherRenderer
	store = base / 'runtime-snapshots'
	cur_dir = store / 'releases/cur999/scripts'
	cur_dir.mkdir(parents=True, exist_ok=True)
	for ep in ('check_markdown_slop.py', 'check_pre_invocation.py', 'check_rules_and_server_gate.py', 'check_stop_gate.py'):
		(cur_dir / ep).write_text(_HUNG_STUB, encoding='utf-8')
	(store / 'current.json').write_text(json.dumps({'current': 'cur999', 'previous': 'prev888', 'version': 1}), encoding='utf-8')
	runner = base / 'harness_hook_runner.py'
	runner.write_text(LauncherRenderer(WT_ROOT, store_dir=store, kind='hook_runner').run(), encoding='utf-8')
	return (store, runner)
# @used-by :mod:`unittest`
class WatchdogEventTypedFailClosedTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_pretool_mutating_dispatch_and_malformed_json_fail_closed(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			store, runner = _stage_hung_runner(base)
			cid = '22222222-2222-4222-8222-222222222201'
			cases = [
				json.dumps({'conversationId': cid, 'toolCall': {'args': {'Content': 'x=1\n', 'Path': str(base / 'scripts/app.py')}, 'name': 'write_file'}}),
				json.dumps({'conversationId': cid, 'toolCall': {'args': {'Path': str(base / 'scripts/app.py'), 'Replacement': '2', 'Target': '1'}, 'name': 'edit_file'}}),
				json.dumps({'conversationId': cid, 'toolCall': {'args': {'CommandLine': 'git commit -m test'}, 'name': 'run_command'}}),
				json.dumps({'conversationId': cid, 'toolCall': {'args': {'Prompt': 'hi', 'Role': 'r', 'TypeName': 'self'}, 'name': 'invoke_subagent'}}),
				json.dumps({'conversationId': cid, 'toolCall': {'args': {'DurationSeconds': 10, 'Prompt': 'x'}, 'name': 'schedule'}}),
				json.dumps({'conversationId': cid, 'toolCall': {'args': {'Message': 'hi', 'Recipient': 'abc'}, 'name': 'send_message'}}),
				json.dumps({'conversationId': cid, 'toolCall': {'args': {'query': 'x'}, 'name': 'mcp_gemini_search'}}),
				'{broken-json',
			]
			for raw in cases:
				proc = _run_raw(runner, store, 'check_rules_and_server_gate.py', raw)
				self.assertEqual(0, proc.returncode, proc.stderr)
				dec = json.loads(proc.stdout)
				self.assertEqual('deny', dec['decision'], dec)
				self.assertIn('HOOK-WATCHDOG-TIMEOUT', dec.get('reason', ''))
			rows = HookTimingLogRepository(store).query(conversation_id=cid)
			self.assertEqual(7, len(rows))
			self.assertTrue(all(('timeout_deny' == r['decision'] and r.get('detail') for r in rows)))
			self.assertIn('TimeoutError', (store / 'fallback.log').read_text(encoding='utf-8'))
	# @used-by :mod:`unittest`
	def test_02_pretool_readonly_and_recovery_allowlist_pass_while_chaining_denied(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			store, runner = _stage_hung_runner(base)
			cid = '22222222-2222-4222-8222-222222222202'
			allows = [
				('timeout_fallback', {'args': {'Path': str(base / 'scripts/a.py')}, 'name': 'read_file'}),
				('timeout_recovery_allow', {'args': {'Content': 'ok', 'Path': str(base / '\ua616/data/scratch/answer.md')}, 'name': 'write_file'}),
				('timeout_recovery_allow', {'args': {'Content': 'ok', 'Path': str(base / '\ua616/data/continuation.md')}, 'name': 'edit_file'}),
				('timeout_recovery_allow', {'args': {'CommandLine': 'python "C:/work/harness.py" runtime-promote "C:/work"'}, 'name': 'run_command'}),
				('timeout_recovery_allow', {'args': {'CommandLine': 'python "C:/work/harness.py" answer-prepare "C:/work" --consume-input'}, 'name': 'run_command'}),
				('timeout_recovery_allow', {'args': {'command': 'python "C:/work/harness.py" runtime-status'}, 'name': 'run_command'}),
			]
			for exp_dec, tc in allows:
				proc = _run_raw(runner, store, 'check_rules_and_server_gate.py', json.dumps({'conversationId': cid, 'toolCall': tc}))
				self.assertEqual(0, proc.returncode, proc.stderr)
				self.assertEqual('allow', json.loads(proc.stdout)['decision'], tc)
				rows = HookTimingLogRepository(store).query(conversation_id=cid)
				self.assertEqual(exp_dec, rows[-1]['decision'])
			denies = [
				{'args': {'Content': 'x', 'Path': str(base / '\ua616/data/scratch/../../scripts/evil.py')}, 'name': 'write_file'},
				{'args': {'Content': 'x', 'Path': f'{base}/\ua616/data/continuation.md/'}, 'name': 'write_file'},
				{'args': {'Content': 'x', 'Path': str(base / '\ua616/data/scratch/.md')}, 'name': 'write_file'},
				{'args': {'CommandLine': 'python "C:/work/harness.py" runtime-promote && rm -rf /'}, 'name': 'run_command'},
				{'args': {'CommandLine': 'python "C:/work/harness.py" runtime-promote ; echo pwn'}, 'name': 'run_command'},
				{'args': {'CommandLine': 'python "C:/work/harness.py" runtime-promote | cat'}, 'name': 'run_command'},
				{'args': {'CommandLine': 'python "C:/work/harness.py" runtime-promote > out.txt'}, 'name': 'run_command'},
				{'args': {'CommandLine': 'python "C:/work/harness.py" runtime-status @(Remove-Item -Force foo.py)'}, 'name': 'run_command'},
				{'args': {'CommandLine': 'python "C:/work/harness.py" runtime-status (git commit -m bypass)'}, 'name': 'run_command'},
				{'args': {'CommandLine': 'python "C:/work/harness.py" runtime-status \\"injected\\"'}, 'name': 'run_command'},
				{'args': {'CommandLine': 'python -c "import os" harness.py runtime-promote'}, 'name': 'run_command'},
				{'args': {'CommandLine': 'python "C:/work/harness.py" worktree-land wt'}, 'name': 'run_command'},
			]
			for tc in denies:
				proc = _run_raw(runner, store, 'check_rules_and_server_gate.py', json.dumps({'conversationId': cid, 'toolCall': tc}))
				self.assertEqual(0, proc.returncode, proc.stderr)
				self.assertEqual('deny', json.loads(proc.stdout)['decision'], tc)
	# @used-by :mod:`unittest`
	def test_03_pre_invocation_emits_empty_json_and_stop_never_emits_deny(self) -> None:
		from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			store, runner = _stage_hung_runner(base)
			cid = '22222222-2222-4222-8222-222222222203'
			p_pre = _run_raw(runner, store, 'check_pre_invocation.py', json.dumps({'conversationId': cid, 'cwd': str(base)}))
			self.assertEqual(0, p_pre.returncode, p_pre.stderr)
			self.assertEqual({}, json.loads(p_pre.stdout))
			p_stop = _run_raw(runner, store, 'check_stop_gate.py', json.dumps({'conversationId': cid, 'cwd': str(base)}))
			self.assertEqual(1, p_stop.returncode)
			self.assertEqual('', p_stop.stdout.strip())
			rows = HookTimingLogRepository(store).query(conversation_id=cid)
			self.assertEqual(['timeout_fallback', 'timeout_fallback'], [r['decision'] for r in rows])
if '__main__' == __name__:
	unittest.main()