# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import MagicMock
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_NO_WIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# @used-by :meth:`DfHarnessS11Wave2bTddCov2Tests.test_enforcement_pretool_and_staged_diff()`
# @used-by :meth:`DfHarnessS11Wave2bTddCov2Tests.test_exemption_mechanical_and_ratchet_guard()`
def _init_sample_repo(repo: Path) -> None:
	for args in (('init',), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'T')):
		subprocess.run(['git', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False, timeout=30, creationflags=_NO_WIN)
	(repo / 'scripts').mkdir()
	(repo / 'tests').mkdir()
	(repo / 'scripts/a.py').write_text('x = 1\n', encoding='utf-8')
	(repo / 'tests/test_a.py').write_text('import unittest\nclass A(unittest.TestCase):\n\tdef test_x(self):\n\t\tself.assertEqual(1, 1)\n', encoding='utf-8')
	for args in (('add', '.'), ('commit', '-m', 'init')):
		subprocess.run(['git', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, check=False, timeout=30, creationflags=_NO_WIN)
# 2026-11-26 "Move verification gate subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/381
# @used-by :mod:`unittest`
class DfHarnessS11Wave2bTddCov2Tests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_enforcement_pretool_and_staged_diff(self) -> None:
		from Df.Harness.Tdd.Enforcement import Enforcement
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			_init_sample_repo(repo)
			self.assertTrue(Enforcement.active_turn_issue_urls('# https://github.com/o/r/issues/1\nx = 2\n', 'x = 1\n'))
			(repo / 'scripts/a.py').write_text('x = 2\n', encoding='utf-8')
			subprocess.run(['git', '-C', str(repo), 'add', 'scripts/a.py'], stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=30, creationflags=_NO_WIN)
			self.assertTrue(Enforcement.verify_staged_diff(repo, ['scripts/a.py'], use_index=True))
			enf = Enforcement(event_extractor=lambda _p, _c: [])
			self.assertIsNotNone(enf.evaluate_pre_tool_use('write_file', {'Path': str(repo / 'scripts/a.py'), 'Content': 'x = 3\n'}, {'cwd': str(repo)}))
			self.assertIsNotNone(enf.evaluate_pre_tool_use('write_file', {'Path': str(repo / 'tests/test_a.py'), 'Content': 'def test_x():\n\tpass\n'}, {'cwd': str(repo)}))
			self.assertIsNotNone(enf.evaluate_pre_tool_use('run_command', {'CommandLine': f'echo x > "{repo}/scripts/a.py"'}, {'cwd': str(repo)}))
			self.assertIsNotNone(enf.evaluate_pre_tool_use('run_command', {'CommandLine': f'rm "{repo}/tests/test_a.py"'}, {'cwd': str(repo)}))
	# @used-by :mod:`unittest`
	def test_evaluator_and_events_extractor_with_bg_tasks(self) -> None:
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			wt = root / '\ua616/data/worktrees/w1'
			(wt / 'scripts').mkdir(parents=True)
			(wt / 'tests').mkdir(parents=True)
			tx = root / 'tx.jsonl'
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'Fix bug'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(wt / 'tests/test_x.py'), 'Content': 'def test_a(): assert 1 == 1'}}, {'name': 'run_command', 'args': {'CommandLine': f'python -m pytest -x "{wt}/tests/test_x.py"'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': 'Created file.'},
				{'step_index': 3, 'type': 'GENERIC', 'content': 'Tool is running as a background task with task id: c1/task-3'},
				{'step_index': 4, 'type': 'SYSTEM_MESSAGE', 'content': 'sender=c1/task-3 Task id "c1/task-3" finished with result:\nCommand exited with code 1.\n1 failed in 0.2s'},
				{'step_index': 5, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(wt / 'scripts/x.py'), 'Content': 'x = 1\n'}}, {'name': 'run_command', 'args': {'CommandLine': 'git commit -m "https://github.com/o/r/issues/1"'}}]},
				{'step_index': 6, 'type': 'GENERIC', 'content': 'tool call denied by pre-tool hook: REJECTED'},
				{'step_index': 7, 'type': 'GENERIC', 'content': 'Command exited with code 0.'},
				{'step_index': 8, 'type': 'PLANNER_RESPONSE', 'content': 'Done.'},
			]
			tx.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			evs = EventsExtractor(tx, cwd=wt).extract()
			self.assertTrue(evs)
			self.assertFalse(EventsExtractor.antigravity_segment_is_interrupted(rows))
			denied = EventsExtractor.is_denied_write_output(['tool call denied by pre-tool hook: REJECTED'])
			self.assertTrue(denied)
			norm_a = EventsExtractor.normalize_args_dict('{"a": "1"}')
			self.assertEqual({'a': '1'}, norm_a)
			unwrapped = EventsExtractor.unwrap_arg_value('"v"')
			self.assertEqual('v', unwrapped)
			ev_rep = Evaluator(evs, require_final_full_green=True, project_root=root, is_exempt_fn=lambda _p, _s, **_kw: False).evaluate()
			self.assertIn('verified', ev_rep)
			self.assertIsInstance(Evaluator.git_main_repo_root(WT_ROOT), Path)
	# @used-by :mod:`unittest`
	def test_exemption_mechanical_and_ratchet_guard(self) -> None:
		from Df.Harness.Tdd.Exemption import Exemption
		from Df.Harness.Tdd.MechanicalExemption import MechanicalExemption
		from Df.Harness.Tdd.RatchetGuard import RatchetGuard
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			_init_sample_repo(repo)
			rdir = repo / '\ua616/data/turns'
			rdir.mkdir(parents=True, exist_ok=True)
			(repo / 'scripts/a.py').write_text('x = 2\n', encoding='utf-8')
			subprocess.run(['git', '-C', str(repo), 'add', 'scripts/a.py'], stdin=subprocess.DEVNULL, capture_output=True, check=False, timeout=30, creationflags=_NO_WIN)
			rec = MechanicalExemption.record_exemption(repo, repo=repo, issue_url='https://github.com/o/r/issues/1', pattern='x = 1', replacement='x = 2', reason='Mechanical constant migration approved for test coverage', turn_key='tk1')
			self.assertTrue(rec['valid'])
			self.assertTrue(MechanicalExemption.is_mechanical_diff_exempt('x = 1\n', 'x = 2\n', repo_root=repo, message='https://github.com/o/r/issues/1', project_root=repo))
			self.assertTrue(MechanicalExemption.is_git_file_exempt(repo, 'scripts/a.py', use_index=True, message='https://github.com/o/r/issues/1', project_root=repo))
			self.assertTrue(Exemption.is_git_path_exempt(repo, 'scripts/a.py', use_index=True, message='https://github.com/o/r/issues/1', project_root=repo))
			self.assertTrue(Exemption.is_write_event_exempt(repo / 'scripts/a.py', str(repo), project_root=repo))
			self.assertEqual([], Exemption.filter_repo_turn_issue_urls(set(), {}, 'o/r'))
			gate = MagicMock(root=repo)
			gate._extract_added_diff_urls.return_value = {'https://github.com/o/r/issues/1'}
			staged_urls = Exemption.verify_staged_issue_urls(gate, ['scripts/a.py'], 'https://github.com/o/r/issues/1', project_root=repo)
			self.assertIsInstance(staged_urls, set)
			# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
			(rdir / 't1.json').write_text(json.dumps({'status': 'open'}), encoding='utf-8')
			(rdir / 't1-ratchet-ok.json').write_text(json.dumps({'approvals': [{'file': 'tests/test_a.py', 'reason': 'Audited expectation update with full justification text'}]}), encoding='utf-8')
			self.assertTrue(RatchetGuard.load_turn_receipts(repo))
			self.assertIsNotNone(RatchetGuard.find_approval('tests/test_a.py', repo_root=repo, project_root=repo))
			self.assertTrue(RatchetGuard.match_target('tests/test_a.py', repo / 'tests/test_a.py'))
			self.assertTrue(RatchetGuard.parse_ratchet_ok_lines('RATCHET-OK: tests/test_a.py | Audited expectation update for test coverage'))
			r_ok, _ = RatchetGuard.validate_reason('Audited expectation update for test coverage')
			self.assertTrue(r_ok)
	# @used-by :mod:`unittest`
	def test_outcome_service_substantive_and_worktree_scope(self) -> None:
		from Df.Harness.Tdd.OutcomeParser import OutcomeParser
		from Df.Harness.Tdd.ServiceExempt import ServiceExempt
		from Df.Harness.Tdd.SubstantiveTestChecker import SubstantiveTestChecker
		from Df.Harness.Tdd.WorktreeScope import WorktreeScope
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			wt = root / '\ua616/data/worktrees/w1'
			log_f = root / 't.log'
			log_f.write_text('2 passed in 0.1s\n', encoding='utf-8')
			self.assertEqual(0, OutcomeParser([], task_log_paths=[log_f]).parse()['exit_code'])
			self.assertEqual(0, OutcomeParser.infer_exit_code_from_log_text('Ran 2 tests in 0.1s\nOK\n'))
			self.assertIsNotNone(OutcomeParser.uri_to_local_path('file:///C:/demo/a.log'))
			svc_ok = ServiceExempt().is_exempt('run_command', {'CommandLine': 'python harness.py answer-prepare .'}, {})
			self.assertTrue(svc_ok)
			py_bad = 'from pathlib import Path\nROOT = Path(__file__).resolve().parents[1]\ndef _rd(p):\n\treturn (ROOT / p).read_text()\ndef test_src():\n\ttxt = _rd("scripts/a.py")\n\tself.assertIn("def f", txt)\n'
			self.assertTrue(SubstantiveTestChecker.source_text_assertion_issues('tests/test_bad.py', py_bad.splitlines(), full_content=py_bad))
			self.assertTrue(SubstantiveTestChecker.source_text_assertion_issues('tests/bad.test.js', ['const s = fs.readFileSync("src/a.js", "utf8"); expect(s).toContain("x");']))
			self.assertEqual(root, WorktreeScope.canonical_scope_path(f'{root.as_posix()}::wt:w1'))
			self.assertEqual((root, 'w1'), WorktreeScope.split_key(f'{root.as_posix()}::wt:w1'))
			self.assertTrue(WorktreeScope.scope_matches_commit(f'{root.as_posix()}::wt:w1', str(wt)))
			wt_match = WorktreeScope.worktree_command_matches({'cwd': str(wt), 'cmd': f'pytest "{wt}/tests/test_x.py"'}, f'{root.as_posix()}::wt:w1', False)
			self.assertIsNone(wt_match)
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :mod:`unittest`
	def test_payload_child_subagent_and_stale_pointer_scoping(self) -> None:
		from contextlib import closing
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		from Df.Harness.Tdd.RatchetGuard import RatchetGuard
		from Df.Harness.Tdd.RatchetTurnScope import RatchetTurnScope
		from unittest.mock import patch
		import os
		import sqlite3
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			rdir = repo / '\ua616/data/turns'
			rdir.mkdir(parents=True, exist_ok=True)
			reason = 'Audited expectation update with full justification text'
			p_cid, c_cid = ('11111111-aaaa-4444-8888-111111111111', '22222222-bbbb-4444-8888-222222222222')
			(rdir / 'stale1.json').write_text(json.dumps({'conversation_id': p_cid, 'status': 'delivered'}), encoding='utf-8')
			ActiveTurnPointer.write(rdir, p_cid, {'conversation_id': p_cid, 'role': 'primary', 'turn_key': 'stale1'})
			(rdir / 'live1.json').write_text(json.dumps({'conversation_id': p_cid, 'status': 'open'}), encoding='utf-8')
			(rdir / 'live1-ratchet-ok.json').write_text(json.dumps({'approvals': [{'file': 'tests/test_child.py', 'reason': reason}], 'turn_key': 'live1'}), encoding='utf-8')
			self.assertIsNotNone(RatchetGuard.find_approval('tests/test_child.py', repo_root=repo, project_root=repo))
			self.assertIsNotNone(RatchetGuard.find_approval('tests/test_child.py', repo_root=repo, project_root=repo, payload={'conversation_id': p_cid}))
			self.assertIsNone(RatchetGuard.find_approval('tests/test_child.py', repo_root=repo, project_root=repo, payload={'conversation_id': '33333333-cccc-4444-8888-333333333333'}))
			self.assertIsNone(RatchetGuard.find_approval('tests/test_child.py', repo_root=repo, project_root=repo, payload={'session_id': '44444444-dddd-4444-8888-444444444444'}))
			be = repo / 'ag_home/.gemini/antigravity'
			tx = be / 'brain' / c_cid / '.system_generated/logs/transcript.jsonl'
			tx.parent.mkdir(parents=True, exist_ok=True)
			tx.write_text('{}\n', encoding='utf-8')
			with closing(sqlite3.connect(be / 'conversation_summaries.db')) as conn:
				conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT)')
				conn.execute('INSERT INTO conversation_summaries VALUES (?, ?)', (c_cid, p_cid))
				conn.commit()
			ActiveTurnPointer.write(rdir, p_cid, {'conversation_id': p_cid, 'role': 'primary', 'turn_key': 'live1'})
			self.assertIsNotNone(RatchetGuard.find_approval('tests/test_child.py', repo_root=repo, project_root=repo, payload={'conversationId': c_cid, 'cwd': str(repo), 'transcriptPath': str(tx)}))
			with patch('Df.Harness.lib.hook_opencode_pretool_ops.dfh_oc_root_parent_cid', return_value=p_cid):
				self.assertIsNotNone(RatchetGuard.find_approval('tests/test_child.py', repo_root=repo, project_root=repo, payload={'db_path': str(repo / 'oc.db'), 'session_id': 'ses_child1'}))
			with patch.dict(os.environ, {'CODEX_THREAD_ID': p_cid, 'HARNESS_ALLOW_HOST_SESSION': '1', 'HARNESS_TEST_IN_WORKER': '0', 'HARNESS_TEST_NO_FSYNC': '0'}, clear=True), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=p_cid):
				self.assertEqual(('', 'codex', p_cid, p_cid), RatchetTurnScope.caller_identity(None, None))
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :mod:`unittest`
	def test_turn_key_scoping_blocks_parallel_and_zombie_receipts(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Tdd.RatchetGuard import RatchetGuard
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			rdir = repo / '\ua616/data/turns'
			rdir.mkdir(parents=True, exist_ok=True)
			reason = 'Audited expectation update with full justification text'
			cid_a7, cid_a0 = ('aaaa1111-5900-4b6f-ad9d-065b683ea218', '9166d0ae-1111-2222-3333-444444444444')
			for key, cid, target in (('zombie1', '00000000-0000-0000-0000-000000000001', 'tests/test_zombie.py'), ('ad93aa16', cid_a0, 'tests/test_foreign.py'), ('60f18f97', cid_a7, 'tests/test_mine.py')):
				(rdir / f'{key}.json').write_text(json.dumps({'conversation_id': cid, 'status': 'open'}), encoding='utf-8')
				(rdir / f'{key}-ratchet-ok.json').write_text(json.dumps({'approvals': [{'file': target, 'reason': reason}], 'turn_key': key}), encoding='utf-8')
			self.assertIsNone(RatchetGuard.find_approval('tests/test_zombie.py', repo_root=repo, project_root=repo))
			ActiveTurnPointer.write(rdir, cid_a7, {'conversation_id': cid_a7, 'role': 'primary', 'turn_key': '60f18f97'})
			self.assertIsNone(RatchetGuard.find_approval('tests/test_zombie.py', repo_root=repo, project_root=repo))
			self.assertIsNotNone(RatchetGuard.find_approval('tests/test_mine.py', repo_root=repo, project_root=repo))
			ActiveTurnPointer.write(rdir, cid_a0, {'conversation_id': cid_a0, 'role': 'primary', 'turn_key': 'ad93aa16'})
			self.assertIsNone(RatchetGuard.find_approval('tests/test_foreign.py', repo_root=repo, project_root=repo))
			self.assertIsNone(RatchetGuard.find_approval('tests/test_mine.py', repo_root=repo, project_root=repo))
			self.assertIsNone(RatchetGuard.find_approval('tests/test_foreign.py', repo_root=repo, project_root=repo, turn_key='60f18f97'))
			self.assertIsNotNone(RatchetGuard.find_approval('tests/test_mine.py', repo_root=repo, project_root=repo, turn_key='60f18f97'))
			self.assertIsNotNone(RatchetGuard.find_approval('tests/test_mine.py', repo_root=repo, project_root=repo, payload={'turnKey': '60f18f97'}))
	# 2026-12-25 "Reject wildcard RATCHET-OK targets and closed-turn receipts in RatchetGuard": https://github.com/dmitry-ai/harness/issues/926
	# @used-by :mod:`unittest`
	def test_wildcard_and_closed_turn_ratchet_rejection(self) -> None:
		from Df.Harness.Tdd.RatchetGuard import RatchetGuard
		from Df.Harness.lib.completion_recovery import dfh_ratchet_ok
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			rdir = repo / '\ua616/data/turns'
			rdir.mkdir(parents=True, exist_ok=True)
			for wild in ('*', 'all', 'tests/*', 'tests', ''):
				self.assertTrue(RatchetGuard.is_wildcard_target(wild))
				self.assertFalse(RatchetGuard.match_target(wild, 'tests/test_a.py'))
				with self.assertRaises(ValueError):
					dfh_ratchet_ok(repo, wild, 'Audited expectation update with full justification text')
			self.assertEqual([], RatchetGuard.parse_ratchet_ok_lines('RATCHET-OK: * — Emergency wildcard bypass must fail closed'))
			self.assertEqual([('tests/test_a.py', 'Audited expectation update for test coverage')], RatchetGuard.parse_ratchet_ok_lines('RATCHET-OK: tests/test_a.py | Audited expectation update for test coverage'))
			reason = 'Audited expectation update with full justification text'
			(rdir / 'closed1.json').write_text(json.dumps({'status': 'delivered'}), encoding='utf-8')
			(rdir / 'closed1-ratchet-ok.json').write_text(json.dumps({'approvals': [{'file': 'tests/test_a.py', 'reason': reason}]}), encoding='utf-8')
			(rdir / 'prep1.json').write_text(json.dumps({'prepared': {'response_sha256': 'abc'}, 'status': 'open'}), encoding='utf-8')
			(rdir / 'prep1-ratchet-ok.json').write_text(json.dumps({'approvals': [{'file': 'tests/test_prep.py', 'reason': reason}]}), encoding='utf-8')
			(rdir / 'orphan1-ratchet-ok.json').write_text(json.dumps({'approvals': [{'file': 'tests/test_a.py', 'reason': reason}]}), encoding='utf-8')
			(rdir / 'open1.json').write_text(json.dumps({'status': 'open'}), encoding='utf-8')
			(rdir / 'open1-ratchet-ok.json').write_text(json.dumps({'turn_key': 'open1', 'approvals': [{'file': '*', 'reason': reason}, {'file': 'tests/test_b.py', 'reason': reason}]}), encoding='utf-8')
			self.assertIsNone(RatchetGuard.find_approval('tests/test_a.py', repo_root=repo, project_root=repo))
			self.assertIsNone(RatchetGuard.find_approval('tests/test_prep.py', repo_root=repo, project_root=repo))
			self.assertIsNotNone(RatchetGuard.find_approval('tests/test_b.py', repo_root=repo, project_root=repo))
			extra_d = repo / 'custom_turns'
			extra_d.mkdir()
			(extra_d / 'c1-ratchet-ok.json').write_text(json.dumps({'turn_key': 'c1', 'approvals': [{'file': 'all', 'reason': reason}]}), encoding='utf-8')
			self.assertEqual(2, RatchetGuard.prune_wildcard_receipts(repo, extra_dirs=(extra_d,)))
			kept = json.loads((rdir / 'open1-ratchet-ok.json').read_text(encoding='utf-8'))['approvals']
			self.assertEqual(['tests/test_b.py'], [it['file'] for it in kept])
			cid = '11111111-2222-3333-4444-555555555555'
			fake_nat = {'active_turn_id': 't0', 'backend': str(repo), 'conversation_id': cid, 'native_backend': str(repo), 'platform': 'codex', 'primary': True, 'source_file': str(repo / 'rollout.jsonl'), 'turns': [{'aborted': False, 'owned': True, 'requests': [{'id': 'r1', 'native_step': 0, 'text': 'hi'}], 'start_step': 0, 'turn_id': 't0'}]}
			dfh_ratchet_ok(repo, 'tests/test_fresh.py', reason, cid, ops={'key': lambda _n, _t: 'fresh1', 'native': lambda *_a, **_k: fake_nat, 'now': lambda: '2026-12-25T00:00:00Z'})
			self.assertTrue((rdir / 'fresh1.json').is_file())
			self.assertIsNone(RatchetGuard.find_approval('tests/test_fresh.py', repo_root=repo, project_root=repo))
			self.assertIsNotNone(RatchetGuard.find_approval('tests/test_fresh.py', repo_root=repo, project_root=repo, turn_key='fresh1'))
if '__main__' == __name__:
	unittest.main()
