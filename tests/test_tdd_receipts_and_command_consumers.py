# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import os
import sys
import tempfile
import unittest
_SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
# 2026-12-07 "Add PytestReceiptPlugin, TDD/worktree receipts, and migrate remaining consumers to CommandParser": https://github.com/dmitry-ai/harness/issues/566
class TestTddReceiptsAndCommandConsumers(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_cdp_bypass_trace_review_and_gate_consumers_quine_safe(self) -> None:
		from Df.Harness.Gate.BatchSynthesisGate import BatchSynthesisGate
		from Df.Harness.Gate.BrowserMcpGate import BrowserMcpGate
		from Df.Harness.Gate.CdpBypassGate import CdpBypassGate
		from Df.Harness.Gate.ExternalWriteGate import ExternalWriteGate
		from Df.Harness.Gate.FailfastGate import FailfastGate
		from Df.Harness.Gate.JournalWriteGate import JournalWriteGate
		from Df.Harness.Gate.RecoveryExemptionPolicy import RecoveryExemptionPolicy
		from Df.Harness.Gate.ServerHygieneGate import ServerHygieneGate
		from Df.Harness.Git.CdpBypassAudit import CdpBypassAudit
		from Df.Harness.lib import trace_review
		from agent_tools.shell_audit import has_cdp_protocol_target
		self.assertTrue(CdpBypassAudit.has_cdp_protocol_target('http://127.0.0.1:9222/json/list'))
		self.assertTrue(has_cdp_protocol_target('http://127.0.0.1:9222/json/list'))
		self.assertTrue(CdpBypassAudit('curl http://127.0.0.1:9222').detect())
		self.assertFalse(CdpBypassAudit.has_cdp_protocol_target('http://127.0.0.1:8080/health'))
		self.assertIsNotNone(BrowserMcpGate().check('invoke_subagent', {'TypeName': 'browser', 'Prompt': 'check http://127.0.0.1:9222/json/list'}))
		self.assertIsNotNone(CdpBypassGate().check('run_command', {'CommandLine': 'curl http://127.0.0.1:9222/json/list'}))
		self.assertEqual([], trace_review._check_isolation_call(Path.cwd(), Path.cwd().parent, 'run_command', {}, 'python -c "import pathlib; txt = pathlib.Path(\'a.py\').read_text(); print(\'Set-Content\' in txt, \'write_text\' in txt)"'))
		self.assertTrue(trace_review._check_isolation_call(Path.cwd(), Path.cwd().parent, 'run_command', {}, 'Set-Content out.txt "hi"'))
		self.assertTrue(trace_review._check_isolation_call(Path.cwd(), Path.cwd().parent, 'run_command', {}, 'python -c "import pathlib; pathlib.Path(\'out.txt\').write_text(\'x\')"'))
		# 2026-12-09 "Retire TurnBudgetPreToolGate and record post-allow telemetry via TurnTelemetryRecorder": https://github.com/dmitry-ai/harness/issues/642
		self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': 'python -X lazy_imports=all scripts/harness.py answer-prepare .'}))
		self.assertIsNotNone(ExternalWriteGate().check('run_command', {'CommandLine': 'gh issue create --title x'}))
		self.assertIsNotNone(JournalWriteGate().check('run_command', {'CommandLine': 'python -X utf8 scripts/record_step.py'}))
		self.assertIsNone(JournalWriteGate().check('run_command', {'CommandLine': 'git rm scripts/record_step.py'}))
		srv_cmd = 'ssh ' + 'nxcli' + '.io "cp a.php a.php' + '.bak"'
		self.assertIsNotNone(ServerHygieneGate().check('run_command', {'CommandLine': srv_cmd}))
		self.assertIsNotNone(BatchSynthesisGate().check('run_command', {'CommandLine': 'python -X utf8 scripts/build_analyses.py'}))
		self.assertIsNotNone(FailfastGate.missing_failfast_flag('python -X lazy_imports=all -m pytest tests/test_a.py'))
		self.assertIsNotNone(BrowserMcpGate().check('mcp_chrome_new_page', {'url': 'https://example.com'}))
		self.assertIsNotNone(BrowserMcpGate().check('write_file', {'Path': 'a/mcp_config.json', 'Content': '{"cmd":"chrome-devtools --auto' + 'Connect"}'}))
		self.assertIsNotNone(ExternalWriteGate().check('run_command', {'CommandLine': 'gh api -X POST repos/a/b/issues'}))
		self.assertIsNone(FailfastGate.missing_timeout_guard('pytest --timeout=60 tests/test_a.py'))
		self.assertIsNotNone(JournalWriteGate().check('write_file', {'Path': 'p/\ua66e/\u227a/1\u201320/1.md', 'Content': 'x'}))
		self.assertIsNotNone(ServerHygieneGate().check('write_file', {'Path': 'run.sh', 'Content': 'nxcli' + '.io a' + '.bak'}))
	# @used-by :mod:`unittest`
	def test_command_inspector_and_service_exempt_with_cpython_x_and_w_flags(self) -> None:
		from Df.Harness.Tdd.CommandInspector import CommandInspector
		from Df.Harness.Tdd.ServiceExempt import ServiceExempt
		land = CommandInspector('python -X lazy_imports=all -W ignore "scripts/harness.py" worktree-land "wt/a" --push').classify_test_command()
		self.assertTrue(land['has_worktree_land'])
		self.assertTrue(land['is_full_suite'])
		rt = CommandInspector('python -I -X lazy_imports=all "scripts/harness.py" run-tests tests').classify_test_command()
		self.assertTrue(rt['is_test_cmd'])
		self.assertTrue(rt['ordinary_full_suite'])
		pt = CommandInspector('python -X lazy_imports=all -m pytest -x tests/test_one.py').classify_test_command()
		self.assertTrue(pt['is_test_cmd'])
		self.assertFalse(pt['is_full_suite'])
		wd = CommandInspector('python -X lazy_imports=all scripts/harness.py test-watchdog --timeout 60 -- python -X lazy_imports=all -m unittest discover -s tests -f').classify_test_command()
		self.assertTrue(wd['is_test_cmd'])
		self.assertTrue(wd['ordinary_full_suite'])
		self.assertTrue(ServiceExempt().is_exempt('run_command', {'CommandLine': 'python -X lazy_imports=all scripts/harness.py answer-prepare .'}))
		self.assertTrue(ServiceExempt().is_exempt('run_command', {'CommandLine': 'python -X lazy_imports=all -W ignore scripts/df_github_issue.py fetch --repo a/b --issue 1'}))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			targets = CommandInspector.shell_write_targets('python -c "from pathlib import Path; Path(\'app.py\').write_text(\'x=1\')"', cwd=root)
			self.assertEqual([root / 'app.py'], targets)
			hs = "@'\nfoo > fake.py\n'@ | Write-Host"
			self.assertEqual([], CommandInspector.shell_write_targets(hs, cwd=root))
			self.assertEqual([root / 'b.py'], CommandInspector.shell_write_targets("python -c \"open('b.py', 'w').write('x')\"", cwd=root))
			self.assertEqual([root / 'c.py'], CommandInspector.shell_write_targets('tee c.py', cwd=root))
	# @used-by :mod:`unittest`
	def test_git_experiment_doc5_timesheet_and_shadow_consumers(self) -> None:
		from Df.Harness.Git.GitReadAudit import GitReadAudit
		from Df.Harness.Git.GitSegmentExtractor import GitSegmentExtractor
		from Df.Harness.Git.ShellInspector import ShellInspector
		from Df.Harness.Git.ShellSegmenter import ShellSegmenter
		from Df.Harness.Git.WorktreeCommandGuard import WorktreeCommandGuard
		from Df.Harness.Grounding.Doc5RequirementChecker import Doc5RequirementChecker
		from Df.Harness.Perf.TimesheetCommon import TimesheetCommon
		from Df.Harness.lib import hook_verif_ops, shadow_command
		self.assertEqual(['echo "a;b"', 'git status'], ShellSegmenter('echo "a;b"; git status').split())
		self.assertEqual([], GitReadAudit('$env:GIT_OPTIONAL_LOCKS = "0"; git status').detect())
		self.assertEqual(1, len(GitSegmentExtractor('git --no-optional-locks status').extract()))
		self.assertEqual([], ShellInspector().unpersisted_http_fetch_commands('python -X lazy_imports=all scripts/harness.py collect https://example.com'))
		self.assertTrue(ShellInspector().unpersisted_http_fetch_commands('curl https://example.com'))
		self.assertTrue(WorktreeCommandGuard('git worktree remove wt/a').check(mode='remove'))
		self.assertTrue(WorktreeCommandGuard('$w = "\ua616/data/worktrees/a"; Remove-Item -Recurse -Force $w').check(mode='delete'))
		self.assertIsNotNone(Doc5RequirementChecker._EXCLUDED_CLI_RE.search('python -X lazy_imports=all scripts/harness.py arch-check .'))
		self.assertIsNone(Doc5RequirementChecker._EXCLUDED_CLI_RE.search('python -X lazy_imports=all scripts/harness.py answer-prepare .'))
		self.assertEqual('github_issue_cli', TimesheetCommon.classify_command('python -X lazy_imports=all scripts/df_github_issue.py fetch --issue 1'))
		self.assertTrue(hook_verif_ops.dfh_is_shadow_replay_cmd('python -X lazy_imports=all scripts/harness.py shadow-replay .'))
		self.assertFalse(hook_verif_ops.dfh_is_shadow_replay_cmd('echo "harness.py shadow-replay"'))
		argv = shadow_command._build_command_argv('python harness.py answer-check "{project}"', Path('P'), None)
		self.assertEqual('answer-check', argv[2])
		argv_unq = shadow_command._build_command_argv('rename-project {project} --domain example.com', Path('P'), None)
		self.assertEqual(['rename-project', 'P', '--domain', 'example.com'], argv_unq[2:])
		from Df.Harness.Experiment.PreregistrationAuditor import PreregistrationAuditor
		self.assertTrue(any(('prepare-experiment' in c for c in PreregistrationAuditor._PreregistrationAuditor__extract_plan_cmds({'code': 'await tools.exec_command({cmd:"python upwork_project.py prepare-experiment --spec p.json"});'}))))
	# @used-by :mod:`unittest`
	def test_pytest_receipt_plugin_emits_receipt_and_suppresses_in_test_items(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.PytestReceiptPlugin import PytestReceiptPlugin
		with tempfile.TemporaryDirectory() as td:
			turns = Path(td).resolve() / '\ua616/data/turns'
			turns.mkdir(parents=True)
			cid = '11111111-1111-4111-8111-111111111111'
			plugin = PytestReceiptPlugin(target_path=turns.parents[2], turns_dir=turns, conversation_id=cid)
			item = SimpleNamespace(nodeid='tests/test_sample.py::test_ok')
			with patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': ''}, clear=False):
				plugin.pytest_runtest_setup(item)
				self.assertEqual('1', os.environ.get('HARNESS_RECEIPT_SUPPRESS'))
				self.assertTrue(ExecutionReceiptRepository.is_suppressed())
				plugin.pytest_runtest_logreport(SimpleNamespace(when='call', passed=True, failed=False, skipped=False, nodeid=item.nodeid))
				plugin.pytest_runtest_teardown(item, None)
				plugin.pytest_sessionfinish(SimpleNamespace(config=SimpleNamespace(args=['tests/test_sample.py'])), 0)
			recs = ExecutionReceiptRepository.query(turns_dir=turns, kind='test_run', conversation_id=cid)
			self.assertEqual(1, len(recs))
			self.assertEqual((1, 0, 0), (recs[0]['passed'], recs[0]['failed'], recs[0]['exit_code']))
	# @used-by :mod:`unittest`
	def test_remaining_consumer_helpers_and_trace_tracking(self) -> None:
		from Df.Harness.Grounding.Doc5RequirementChecker import Doc5RequirementChecker
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		from Df.Harness.lib.completion_child_trace import dfh_scan_child_trace_turn
		from Df.Harness.lib.trace_effects import dfh_init_turn_accumulator, dfh_record_normalized_tool_effects
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self.assertTrue(EventsExtractor.is_git_commit_command(f'python -X lazy_imports=all safe_commit.py --execute --repo "{root}"', cwd=root)[0])
			self.assertIsNotNone(WorktreeScope.resolve_command_scope_key(None, {'cmd': f'git -C "{root}" commit -m x', 'cwd': str(root)}))
			tx = root / 'transcript.jsonl'
			rows = [
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-07T00:00:01+00:00', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python -X lazy_imports=all scripts/harness.py answer-prepare .'}}]}
				,{'step_index': 2, 'type': 'GENERIC', 'created_at': '2026-12-07T00:00:02+00:00', 'content': 'Command exited with code 2.\n{"valid": false}'}
			]
			tx.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			self.assertEqual(1, Doc5RequirementChecker.failure_anchor({'start_step': 0}, {'source_file': str(tx)})[0])
			child_turn = dfh_scan_child_trace_turn(root, '44444444-4444-4444-8444-444444444444', {'source_file': str(tx)})
			self.assertIn(1, child_turn.get('step_timestamps', {}))
			acc = dfh_init_turn_accumulator()
			dfh_record_normalized_tool_effects(root, 1, 'run_command', {'CommandLine': 'python -X lazy_imports=all scripts/harness.py answer-prepare .'}, '{}', acc, track_turn_steps=True)
			self.assertIn(1, acc['completion_service_steps'])
	# @used-by :mod:`unittest`
	def test_runners_and_diff_coverage_receipt_isolation(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.DiffCoverageHook import DiffCoverageHook
		from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
		from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
		from Df.Harness.TestRunner.WatchdogRunner import WatchdogRunner
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			turns = root / '\ua616/data/turns'
			turns.mkdir(parents=True)
			tests_d = root / 'tests'
			tests_d.mkdir()
			(tests_d / 'test_mini.py').write_text('import unittest\nclass T(unittest.TestCase):\n\tdef test_ok(self):\n\t\tself.assertTrue(True)\n', encoding='utf-8')
			cov_env, _ = DiffCoverageHook(root, {'a.py': []}, root / 'w').prepare_env()
			self.assertEqual(('1', '1'), (cov_env.get('HARNESS_TEST_IN_WORKER'), cov_env.get('HARNESS_RECEIPT_SUPPRESS')))
			cid = '22222222-2222-4222-8222-222222222222'
			with patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns), 'ANTIGRAVITY_CONVERSATION_ID': cid, 'HARNESS_RECEIPT_SUPPRESS': ''}, clear=False):
				ParallelRunner(tests_d, workers=1, runner='unittest', emit_receipt=False).run()
				self.assertEqual([], ExecutionReceiptRepository.query(turns_dir=turns, kind='test_run'))
				WatchdogRunner([sys.executable, '-c', 'import sys; sys.exit(0)'], timeout=10, cwd=root).run()
				recs = ExecutionReceiptRepository.query(turns_dir=turns, kind='test_run')
				self.assertEqual(1, len(recs))
				ParallelRunner(tests_d, workers=1, runner='unittest', emit_receipt=True).run()
				SuiteRunner(tests_d, workers=1, runner='unittest').run()
				self.assertEqual(3, len(ExecutionReceiptRepository.query(turns_dir=turns, kind='test_run')))
	# @used-by :mod:`unittest`
	def test_tdd_receipt_adapter_enforces_red_green_and_enforcement_mock_compat(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.Enforcement import Enforcement
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.lib.completion_checks import dfh_tdd_status
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			turns = proj / '\ua616/data/turns'
			turns.mkdir(parents=True)
			(proj / 'tests').mkdir()
			(proj / 'scripts').mkdir()
			(proj / 'tests/test_x.py').write_text('def test_x(): assert True\n', encoding='utf-8')
			(proj / 'scripts/x.py').write_text('X = 1\n', encoding='utf-8')
			cid = '33333333-3333-4333-8333-333333333333'
			with patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns), 'ANTIGRAVITY_CONVERSATION_ID': cid}, clear=False):
				ExecutionReceiptRepository.record('test_run', {'runner': 'pytest', 'scope_root': str(proj), 'is_full_suite': False, 'exit_code': 1, 'passed': 0, 'failed': 1, 'skipped': 0, 'targets': [str(proj / 'tests/test_x.py')]}, turns_dir=turns, conversation_id=cid)
				ExecutionReceiptRepository.record('worktree_land', {'main_repo': str(proj), 'worktree_path': str(proj), 'ok': True, 'test_runs': 1, 'exit_code': 0}, turns_dir=turns, conversation_id=cid)
				tx = proj / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
				tx.parent.mkdir(parents=True)
				rows = [
					{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix x', 'created_at': '2026-12-07T00:00:00+00:00'}
					,{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-07T00:00:01+00:00', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(proj / 'tests/test_x.py'), 'Content': 'def test_x(): assert False\n'}}]}
					,{'step_index': 2, 'type': 'GENERIC', 'content': 'Created file.'}
					,{'step_index': 3, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-07T00:00:02+00:00', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'Invoke-CustomTest'}}]}
					,{'step_index': 4, 'type': 'GENERIC', 'content': 'Command exited with code 1.\n(truncated)'}
				]
				tx.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
				evs = EventsExtractor(tx, cwd=proj, payload={'conversationId': cid}, turns_dir=turns).extract()
				self.assertTrue(any((e.get('from_receipt') and e.get('outcome', {}).get('is_failure') for e in evs)))
				called = []
				enf = Enforcement(event_extractor=lambda tp, cwd=None: (called.append(tp), [])[1])
				enf.evaluate_pre_tool_use('write_file', {'Path': str(proj / 'scripts/x.py'), 'Content': 'X = 2\n'}, {'cwd': str(proj), 'transcriptPath': str(tx), 'conversationId': cid})
				self.assertEqual([tx], called)
				turn_obj = {'conversation_id': cid, 'request_timestamp': '2026-12-07T00:00:00+00:00', 'tdd_events': [{'kind': 'file_write', 'step': 1, 'path': str(proj / 'tests/test_x.py'), 'scope': str(proj), 'classification': 'test'}, {'kind': 'file_write', 'step': 2, 'path': str(proj / 'scripts/x.py'), 'scope': str(proj), 'classification': 'production'}], 'step_timestamps': {1: '2026-12-07T00:00:01+00:00', 2: '2026-12-07T00:00:02+00:00'}}
				self.assertIn('scopes', dfh_tdd_status(proj, turn_obj, conversation_id=cid))
if '__main__' == __name__:
	unittest.main()
