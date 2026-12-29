# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-28
# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
# https://github.com/dmitry-ai/harness/issues/1107
from Df.Harness.Issue.IssueFirstCheckpointStore import IssueFirstCheckpointStore
from Df.Harness.Receipt.CrossRepoReceiptLocator import CrossRepoReceiptLocator
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
from Df.Harness.Tdd.EventsExtractor import EventsExtractor
from Df.Harness.Tdd.TddCheckpointProjection import TddCheckpointProjection
from Df.Harness.Tdd.WorktreeLandParityChecker import WorktreeLandParityChecker
# 2026-12-29 "Wire cross-repo receipt targets into OpenCode _merge_oc_receipts":
# https://github.com/dmitry-ai/harness/issues/1151
from Df.Harness.lib import completion_checks, hook_budget_ops, hook_opencode_pretool_ops
from pathlib import Path
from unittest.mock import patch
import atexit
import importlib
import json
import shutil
import tempfile
import unittest
# 2026-12-28
# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
# https://github.com/dmitry-ai/harness/issues/1107
class T119(unittest.TestCase):
	_CID = 'aaaaaaaa-1107-4111-8111-111111111107'
	_OTHER = 'bbbbbbbb-1107-4111-8111-222222222207'
	_PAIRS: dict[str, tuple[Path, Path, Path, Path]] = {}
	_TMP = Path(tempfile.mkdtemp(prefix='df_t119_')).resolve()
	_WT = Path(__file__).resolve().parents[2]
	_WARM = (CrossRepoReceiptLocator, EventsExtractor, ExecutionReceiptRepository, IssueFirstCheckpointStore, ReceiptEventAdapter, TddCheckpointProjection, WorktreeLandParityChecker, completion_checks, hook_opencode_pretool_ops, hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]), *(importlib.import_module(m) for m in ('agent_tools.issue_first_gate', 'agent_tools.path_registry', 'agent_tools.tdd_gate', 'agent_tools.trace_event_cache', 'Df.Harness.Command.CommandParser', 'Df.Harness.Hook.ActiveSegmentCache', 'Df.Harness.Issue.IssueFirstBgScanner', 'Df.Harness.Issue.IssueFirstPreToolEvaluator', 'Df.Harness.Issue.IssueFirstPreToolReceipt', 'Df.Harness.Tdd.CodeClassifier', 'Df.Harness.Tdd.Evaluator', 'Df.Harness.Tdd.WorktreeScope')), importlib.import_module('agent_tools.path_registry').project_paths(_TMP), completion_checks.dfh_issue_first_status(_TMP, {'issue_first_events': []}), completion_checks.dfh_tdd_status(_TMP, {'tdd_events': []}), TddCheckpointProjection.evaluate_pre_tool(_TMP / 'none.jsonl', cwd=_TMP), IssueFirstCheckpointStore.extract_incremental(_TMP / 'none.jsonl', cwd=_TMP))
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by tests/101–120/119.py
	@classmethod
	def _init_pairs(cls) -> dict[str, tuple[Path, Path, Path, Path]]:
		out: dict[str, tuple[Path, Path, Path, Path]] = {}
		# 2026-12-29 "Wire cross-repo receipt targets into OpenCode _merge_oc_receipts":
		# https://github.com/dmitry-ai/harness/issues/1151
		for name in ('t1', 't2', 't3', 't4', 't5', 't6', 't7', 't8', 't9', 't10', 't11', 't12', 't13', 't14'):
			base = cls._TMP / name
			cli, cli_t = (base / 'client', base / 'client/\ua616/data/turns')
			har_t, wt = (base / 'harness/\ua616/data/turns', base / 'harness/\ua616/data/worktrees/wt-fix')
			for d in (cli_t, har_t, wt / 'scripts', wt / 'tests'):
				d.mkdir(parents=True, exist_ok=True)
			if name in ('t5', 't6', 't7', 't8', 't9', 't10', 't11', 't13', 't14'):
				cls._seed_git(cli, 'acme/client')
				cls._seed_git(wt, 'dmitry-ai/harness')
			out[name] = (cli, cli_t, har_t, wt)
		return out
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`T119.t1()`
	# @used-by :meth:`T119.t10()`
	# @used-by :meth:`T119.t11()`
	# @used-by :meth:`T119.t12()`
	# @used-by :meth:`T119.t13()`
	# @used-by :meth:`T119.t14()`
	# @used-by :meth:`T119.t2()`
	# @used-by :meth:`T119.t3()`
	# @used-by :meth:`T119.t4()`
	# @used-by :meth:`T119.t5()`
	# @used-by :meth:`T119.t6()`
	# @used-by :meth:`T119.t7()`
	# @used-by :meth:`T119.t8()`
	# @used-by :meth:`T119.t9()`
	@classmethod
	def _pair(cls, name: str) -> tuple[Path, Path, Path, Path]:
		return cls._PAIRS[name]
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`T119._init_pairs()`
	@staticmethod
	def _seed_git(repo: Path, slug: str) -> None:
		(repo / '.git/refs/heads').mkdir(parents=True, exist_ok=True)
		(repo / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(repo / '.git/refs/heads/main').write_text('a' * 40 + '\n', encoding='utf-8')
		(repo / '.git/config').write_text(f'[core]\n\trepositoryformatversion = 0\n[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :meth:`T119.t10()`
	# @used-by :meth:`T119.t11()`
	# @used-by :meth:`T119.t12()`
	# @used-by :meth:`T119.t13()`
	# @used-by :meth:`T119.t14()`
	# @used-by :meth:`T119.t2()`
	# @used-by :meth:`T119.t3()`
	# @used-by :meth:`T119.t4()`
	# @used-by :meth:`T119.t5()`
	# @used-by :meth:`T119.t6()`
	# @used-by :meth:`T119.t7()`
	# @used-by :meth:`T119.t8()`
	# @used-by :meth:`T119.t9()`
	@staticmethod
	def _write_receipts(tdir: Path, rows: list[dict]) -> Path:
		rp = tdir / ExecutionReceiptRepository.RECEIPT_FILENAME
		rp.write_bytes(('\n'.join((json.dumps(r) for r in rows)) + '\n').encode('utf-8'))
		return rp
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		cli, cli_t, har_t, wt = self._pair('t1')
		evs = [{'kind': 'file_write', 'path': str(wt / 'tests/1.py'), 'repo': 'dmitry-ai/harness', 'scope': f'{wt}::wt:wt-fix'}]
		pay = {'cwd': str(cli), 'toolCall': {'args': {'Path': str(wt / 'scripts/a.py')}, 'name': 'edit_file'}}
		tgts = CrossRepoReceiptLocator.collect_target_paths(cli, evs, payload=pay)
		self.assertEqual(cli.resolve(), tgts[0])
		dirs = CrossRepoReceiptLocator.resolve_turns_dirs(cli_t, tgts, env={})
		self.assertEqual((cli_t.resolve(), har_t.resolve()), dirs)
		self.assertTrue(all((d.is_relative_to(self._TMP) for d in dirs)))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		cli, cli_t, har_t, wt = self._pair('t2')
		r_p = {'conversation_id': self._CID, 'exit_code': 1, 'kind': 'test_run', 'pid': 1, 'run_id': 'r1', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-cli'}
		r_p_bad = {'conversation_id': self._CID, 'exit_code': 0, 'kind': 'test_run', 'pid': 2, 'run_id': 'r2', 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-old'}
		r_f = {'conversation_id': self._CID, 'exit_code': 1, 'kind': 'test_run', 'pid': 3, 'run_id': 'r3', 'ts': '2026-12-28T01:00:03+00:00', 'turn_key': 'tk-har'}
		r_f_other = {'conversation_id': self._OTHER, 'exit_code': 0, 'kind': 'test_run', 'pid': 4, 'run_id': 'r4', 'ts': '2026-12-28T01:00:04+00:00', 'turn_key': 'tk-har'}
		self._write_receipts(cli_t, [r_p, r_p_bad])
		self._write_receipts(har_t, [r_p, r_f, r_f_other])
		got = ExecutionReceiptRepository.query(turns_dir=cli_t, target_path=(cli, wt), kind='test_run', conversation_id=self._CID, turn_key='tk-cli', start_ts='2026-12-28T01:00:00+00:00', env={})
		self.assertEqual(['r1', 'r3'], [x['run_id'] for x in got])
		no_cid = ExecutionReceiptRepository.query(turns_dir=cli_t, target_path=(cli, wt), kind='test_run', turn_key='tk-cli', env={})
		self.assertEqual(['r1'], [x['run_id'] for x in no_cid])
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		cli, cli_t, har_t, wt = self._pair('t3')
		self._write_receipts(har_t, [
			{'action': 'create', 'conversation_id': self._CID, 'exit_code': 0, 'kind': 'issue_action', 'number': 1107, 'pid': 10, 'repo': 'dmitry-ai/harness', 'state': 'open', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-har'},
			{'actor_conversation_id': self._CID, 'conversation_id': self._CID, 'exit_code': 1, 'failed': 1, 'kind': 'test_run', 'passed': 0, 'pid': 11, 'run_id': 'red1', 'scope_root': str(wt), 'targets': [str(wt / 'tests/1.py')], 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-har'},
			{'action': 'create', 'conversation_id': self._OTHER, 'exit_code': 0, 'kind': 'issue_action', 'number': 9999, 'pid': 12, 'repo': 'dmitry-ai/harness', 'state': 'open', 'ts': '2026-12-28T01:00:03+00:00', 'turn_key': 'tk-har'},
		])
		iss = ReceiptEventAdapter.load_issue_receipts(target_path=(cli, wt), turns_dir=cli_t, conversation_id=self._CID, turn_key='tk-cli')
		tdd = ReceiptEventAdapter.load_tdd_receipts(target_path=(cli, wt), turns_dir=cli_t, conversation_id=self._CID, turn_key='tk-cli')
		self.assertEqual([1107], [x['number'] for x in iss])
		self.assertEqual(['red1'], [x['run_id'] for x in tdd])
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		cli, cli_t, har_t, wt = self._pair('t4')
		self.assertEqual([None, None], CrossRepoReceiptLocator.receipts_signature(None, self._TMP / 'missing', env={}))
		s0 = CrossRepoReceiptLocator.receipts_signature(cli_t, (cli, wt), env={})
		self._write_receipts(har_t, [{'kind': 'test_run', 'ts': '2026-12-28T01:00:01+00:00'}])
		s1 = CrossRepoReceiptLocator.receipts_signature(cli_t, (cli, wt), env={})
		self.assertNotEqual(s0, s1)
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		cli, cli_t, har_t, wt = self._pair('t5')
		tp = cli / f'brain/{self._CID}/transcript_full.jsonl'
		tp.parent.mkdir(parents=True, exist_ok=True)
		tf, pf = (wt / 'tests/test_a.py', wt / 'scripts/mod.py')
		tf.write_text('def test_x():\n\tassert False\n', encoding='utf-8')
		rows = [{'content': 'fix', 'created_at': '2026-12-28T01:00:00+00:00', 'step_index': 0, 'type': 'USER_INPUT'}, {'created_at': '2026-12-28T01:00:01+00:00', 'step_index': 1, 'tool_calls': [{'args': {'Content': 'def test_x():\n\tassert False\n', 'Path': str(tf)}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}, {'created_at': '2026-12-28T01:00:02+00:00', 'step_index': 3, 'tool_calls': [{'args': {'CommandLine': f'pytest "{tf}"'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'done', 'step_index': 4, 'type': 'GENERIC'}]
		tp.write_bytes(('\n'.join((json.dumps(r) for r in rows)) + '\n').encode('utf-8'))
		pay = {'conversationId': self._CID, 'cwd': str(cli), 'toolCall': {'args': {'Path': str(pf)}, 'name': 'edit_file'}, 'turn_key': 'tk-cli'}
		res0 = TddCheckpointProjection.evaluate_pre_tool(tp, cwd=cli, payload=pay, turns_dir=cli_t, turn_key='tk-cli')
		self.assertEqual(['TEST_WRITTEN'], [s['state'] for s in res0['scopes'].values()])
		self._write_receipts(har_t, [{'conversation_id': self._CID, 'exit_code': 1, 'failed': 1, 'kind': 'test_run', 'passed': 0, 'pid': 20, 'run_id': 'r-red', 'scope_root': str(wt), 'started_ts': '2026-12-28T01:00:02+00:00', 'targets': [str(tf)], 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-har'}])
		res1 = TddCheckpointProjection.evaluate_pre_tool(tp, cwd=cli, payload=pay, turns_dir=cli_t, turn_key='tk-cli')
		self.assertEqual(['RED_VERIFIED'], [s['state'] for s in res1['scopes'].values()])
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		cli, cli_t, har_t, wt = self._pair('t6')
		tp = cli / f'brain/{self._CID}/transcript_full.jsonl'
		tp.parent.mkdir(parents=True, exist_ok=True)
		pf = wt / 'scripts/mod.py'
		pf.write_text('x = 1\n', encoding='utf-8')
		rows = [{'content': 'fix', 'created_at': '2026-12-28T01:00:00+00:00', 'step_index': 0, 'type': 'USER_INPUT'}, {'created_at': '2026-12-28T01:00:01+00:00', 'step_index': 1, 'tool_calls': [{'args': {'CommandLine': 'python df_github_issue.py create'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}]
		tp.write_bytes(('\n'.join((json.dumps(r) for r in rows)) + '\n').encode('utf-8'))
		pay = {'conversationId': self._CID, 'cwd': str(cli), 'toolCall': {'args': {'Path': str(pf)}, 'name': 'write_file'}, 'turn_key': 'tk-cli'}
		evs0, _ = IssueFirstCheckpointStore.extract_incremental(tp, cwd=cli, payload=pay, turn_key='tk-cli', turns_dir=cli_t)
		self.assertEqual([], [e for e in evs0 if 'issue_action' == e.get('kind')])
		self._write_receipts(har_t, [{'action': 'create', 'conversation_id': self._CID, 'exit_code': 0, 'kind': 'issue_action', 'number': 1107, 'pid': 30, 'repo': 'dmitry-ai/harness', 'state': 'open', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-har'}])
		evs1, _ = IssueFirstCheckpointStore.extract_incremental(tp, cwd=cli, payload=pay, turn_key='tk-cli', turns_dir=cli_t)
		self.assertEqual([1107], [e['number'] for e in evs1 if 'issue_action' == e.get('kind')])
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		cli, _, har_t, wt = self._pair('t7')
		tf, pf = (wt / 'tests/test_a.py', wt / 'scripts/mod.py')
		tf.write_text('def test_a():\n\tassert True\n', encoding='utf-8')
		pf.write_text('x = 1\n', encoding='utf-8')
		self._write_receipts(har_t, [
			{'conversation_id': self._CID, 'exit_code': 1, 'failed': 1, 'kind': 'test_run', 'passed': 0, 'pid': 40, 'run_id': 'r-red', 'scope_root': str(wt), 'started_ts': '2026-12-28T01:00:02+00:00', 'targets': [str(tf)], 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-har'},
			{'conversation_id': self._CID, 'exit_code': 0, 'failed': 0, 'is_full_suite': True, 'kind': 'test_run', 'passed': 5, 'pid': 41, 'run_id': 'r-grn', 'scope_root': str(wt), 'started_ts': '2026-12-28T01:00:04+00:00', 'targets': [str(tf)], 'ts': '2026-12-28T01:00:04+00:00', 'turn_key': 'tk-har'},
		])
		turn = {'conversation_id': self._CID, 'request_timestamp': '2026-12-28T01:00:00+00:00', 'start_step': 0, 'step_timestamps': {'1': '2026-12-28T01:00:01+00:00', '2': '2026-12-28T01:00:02+00:00', '3': '2026-12-28T01:00:03+00:00', '4': '2026-12-28T01:00:04+00:00'}, 'tdd_events': [EventsExtractor.build_file_write_event(1, tf, cwd=cli, non_executable=False), EventsExtractor.build_command_event(2, f'pytest "{tf}"', 'done', cwd=cli), EventsExtractor.build_file_write_event(3, pf, cwd=cli, non_executable=False), EventsExtractor.build_command_event(4, f'pytest "{wt}/tests"', 'done', cwd=cli)], 'turn_key': 'tk-cli'}
		self.assertTrue(completion_checks.dfh_tdd_status(cli, turn, conversation_id=self._CID, turn_key='tk-cli')['verified'])
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		cli, _, har_t, wt = self._pair('t8')
		pf = wt / 'scripts/mod.py'
		pf.write_text('x = 1\n', encoding='utf-8')
		self._write_receipts(har_t, [{'action': 'create', 'conversation_id': self._CID, 'exit_code': 0, 'kind': 'issue_action', 'number': 1107, 'pid': 30, 'repo': 'dmitry-ai/harness', 'state': 'open', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-har'}])
		turn = {'conversation_id': self._CID, 'issue_first_events': [{'kind': 'code_write', 'path': str(pf), 'rel_path': 'scripts/mod.py', 'repo_root': str(wt), 'repo_slug': 'dmitry-ai/harness', 'step': 3}], 'request_timestamp': '2026-12-28T01:00:00+00:00', 'start_step': 0, 'step_timestamps': {'1': '2026-12-28T01:00:01+00:00'}, 'turn_key': 'tk-cli'}
		self.assertTrue(completion_checks.dfh_issue_first_status(cli, turn, conversation_id=self._CID, turn_key='tk-cli')['verified'])
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		cli, cli_t, har_t, wt = self._pair('t9')
		tp = cli / f'brain/{self._CID}/transcript_full.jsonl'
		tp.parent.mkdir(parents=True, exist_ok=True)
		tf = wt / 'tests/test_a.py'
		tf.write_text('def test_x():\n\tassert False\n', encoding='utf-8')
		rows = [{'content': 'fix', 'created_at': '2026-12-28T01:00:00+00:00', 'step_index': 0, 'type': 'USER_INPUT'}, {'created_at': '2026-12-28T01:00:01+00:00', 'step_index': 1, 'tool_calls': [{'args': {'Content': 'def test_x():\n\tassert False\n', 'Path': str(tf)}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}, {'created_at': '2026-12-28T01:00:02+00:00', 'step_index': 3, 'tool_calls': [{'args': {'CommandLine': f'pytest "{tf}"'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'done', 'step_index': 4, 'type': 'GENERIC'}]
		tp.write_bytes(('\n'.join((json.dumps(r) for r in rows)) + '\n').encode('utf-8'))
		self._write_receipts(har_t, [{'conversation_id': self._CID, 'exit_code': 1, 'failed': 1, 'kind': 'test_run', 'passed': 0, 'pid': 20, 'run_id': 'r-red', 'scope_root': str(wt), 'started_ts': '2026-12-28T01:00:02+00:00', 'targets': [str(tf)], 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-har'}])
		pay = {'conversationId': self._CID, 'cwd': str(cli), 'turn_key': 'tk-cli'}
		evs = EventsExtractor(tp, cwd=cli, payload=pay, turns_dir=cli_t, turn_key='tk-cli').extract()
		self.assertTrue(any((e.get('from_receipt') and (e.get('outcome') or {}).get('is_failure') for e in evs)))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		cli, cli_t, har_t, wt = self._pair('t10')
		tp, tf, pf = (cli / f'brain/{self._CID}/transcript_full.jsonl', wt / 'tests/test_a.py', wt / 'scripts/mod.py')
		tp.parent.mkdir(parents=True, exist_ok=True)
		tf.write_text('def test_x():\n\tassert False\n', encoding='utf-8')
		self._write_receipts(cli_t, [{'conversation_id': self._CID, 'exit_code': 0, 'kind': 'test_run', 'passed': 1, 'pid': 50, 'run_id': 'p-late', 'scope_root': str(cli), 'started_ts': '2026-12-28T01:00:05+00:00', 'targets': [str(cli / 't.py')], 'ts': '2026-12-28T01:00:05+00:00', 'turn_key': 'tk-cli'}])
		rows = [{'content': 'fix', 'created_at': '2026-12-28T01:00:00+00:00', 'step_index': 0, 'type': 'USER_INPUT'}, {'created_at': '2026-12-28T01:00:01+00:00', 'step_index': 1, 'tool_calls': [{'args': {'Content': 'def test_x():\n\tassert False\n', 'Path': str(tf)}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}, {'created_at': '2026-12-28T01:00:02+00:00', 'step_index': 3, 'tool_calls': [{'args': {'CommandLine': f'pytest "{tf}"'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'done', 'step_index': 4, 'type': 'GENERIC'}]
		tp.write_bytes(('\n'.join((json.dumps(r) for r in rows)) + '\n').encode('utf-8'))
		pay = {'conversationId': self._CID, 'cwd': str(cli), 'toolCall': {'args': {'Path': str(pf)}, 'name': 'edit_file'}, 'turn_key': 'tk-cli'}
		res0 = TddCheckpointProjection.evaluate_pre_tool(tp, cwd=cli, payload=pay, turns_dir=cli_t, turn_key='tk-cli')
		self.assertEqual(['TEST_WRITTEN'], [s['state'] for s in res0['scopes'].values()])
		self._write_receipts(har_t, [{'conversation_id': self._CID, 'exit_code': 1, 'failed': 1, 'kind': 'test_run', 'passed': 0, 'pid': 51, 'run_id': 'f-early', 'scope_root': str(wt), 'started_ts': '2026-12-28T01:00:02+00:00', 'targets': [str(tf)], 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-har'}])
		rows.extend([{'created_at': '2026-12-28T01:00:06+00:00', 'step_index': 5, 'tool_calls': [{'args': {'CommandLine': 'echo hi'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'hi', 'step_index': 6, 'type': 'GENERIC'}])
		tp.write_bytes(('\n'.join((json.dumps(r) for r in rows)) + '\n').encode('utf-8'))
		res1 = TddCheckpointProjection.evaluate_pre_tool(tp, cwd=cli, payload=pay, turns_dir=cli_t, turn_key='tk-cli')
		self.assertEqual(['RED_VERIFIED'], [s['state'] for s in res1['scopes'].values()])
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		cli, cli_t, har_t, wt = self._pair('t11')
		tp, pf = (cli / f'brain/{self._CID}/transcript_full.jsonl', wt / 'scripts/mod.py')
		tp.parent.mkdir(parents=True, exist_ok=True)
		self._write_receipts(cli_t, [{'action': 'fetch', 'conversation_id': self._CID, 'exit_code': 0, 'kind': 'issue_action', 'number': 9, 'pid': 60, 'repo': 'acme/client', 'state': 'open', 'ts': '2026-12-28T01:00:05+00:00', 'turn_key': 'tk-cli'}])
		rows = [{'content': 'fix', 'created_at': '2026-12-28T01:00:00+00:00', 'step_index': 0, 'type': 'USER_INPUT'}, {'created_at': '2026-12-28T01:00:02+00:00', 'step_index': 1, 'tool_calls': [{'args': {'CommandLine': 'python df_github_issue.py create'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}]
		tp.write_bytes(('\n'.join((json.dumps(r) for r in rows)) + '\n').encode('utf-8'))
		pay = {'conversationId': self._CID, 'cwd': str(cli), 'toolCall': {'args': {'Path': str(pf)}, 'name': 'write_file'}, 'turn_key': 'tk-cli'}
		evs0, _ = IssueFirstCheckpointStore.extract_incremental(tp, cwd=cli, payload=pay, turn_key='tk-cli', turns_dir=cli_t)
		self.assertEqual([9], [e['number'] for e in evs0 if 'issue_action' == e.get('kind')])
		self._write_receipts(har_t, [{'action': 'create', 'conversation_id': self._CID, 'exit_code': 0, 'kind': 'issue_action', 'number': 1107, 'pid': 61, 'repo': 'dmitry-ai/harness', 'state': 'open', 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-har'}])
		rows.extend([{'created_at': '2026-12-28T01:00:06+00:00', 'step_index': 3, 'tool_calls': [{'args': {'CommandLine': 'echo hi'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'hi', 'step_index': 4, 'type': 'GENERIC'}])
		tp.write_bytes(('\n'.join((json.dumps(r) for r in rows)) + '\n').encode('utf-8'))
		evs1, _ = IssueFirstCheckpointStore.extract_incremental(tp, cwd=cli, payload=pay, turn_key='tk-cli', turns_dir=cli_t)
		self.assertEqual([1107, 9], sorted((e['number'] for e in evs1 if 'issue_action' == e.get('kind')), reverse=True))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		cli, _, har_t, wt = self._pair('t12')
		missing_cli, iso = (cli.parent / 'no-turns', cli.parent / 'iso-turns')
		missing_cli.mkdir(parents=True, exist_ok=True)
		iso.mkdir(parents=True, exist_ok=True)
		self._write_receipts(har_t, [{'conversation_id': self._CID, 'exit_code': 1, 'kind': 'test_run', 'pid': 70, 'run_id': 'r-f3', 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-har'}])
		got = ExecutionReceiptRepository.query(turns_dir=None, target_path=(missing_cli, wt), kind='test_run', conversation_id=self._CID, turn_key='tk-cli', env={})
		self.assertEqual(['r-f3'], [x['run_id'] for x in got])
		self.assertEqual((iso.resolve(),), CrossRepoReceiptLocator.resolve_turns_dirs(None, wt, env={'HARNESS_EXECUTION_RECEIPTS_DIR': str(iso)}))
		self.assertEqual((), CrossRepoReceiptLocator.resolve_turns_dirs(None, wt, env={'HARNESS_EXECUTION_RECEIPTS_DIR': str(cli.parent / 'absent')}))
		tgts = CrossRepoReceiptLocator.collect_target_paths(cli, [{'path': 'tests/test_login.py'}], payload={'args': {'FilePath': str(wt / 'b.py'), 'filePath': str(wt / 'a.py')}})
		self.assertIn((cli / 'tests/test_login.py').resolve(), tgts)
		self.assertIn((wt / 'a.py').resolve(), tgts)
		self.assertIn((wt / 'b.py').resolve(), tgts)
		self.assertEqual((), CrossRepoReceiptLocator.collect_target_paths(None, [{'path': 'tests/test_login.py'}]))
	# 2026-12-28
	# "Aggregate cross-repository execution receipts in ReceiptEventAdapter":
	# https://github.com/dmitry-ai/harness/issues/1107
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		cli, _, har_t, wt = self._pair('t13')
		tf = wt / 'tests/test_a.py'
		tf.write_text('def test_x():\n\tassert False\n', encoding='utf-8')
		self._write_receipts(har_t, [{'conversation_id': self._CID, 'exit_code': 1, 'failed': 1, 'kind': 'test_run', 'passed': 0, 'pid': 80, 'run_id': 'r-wl', 'scope_root': str(wt), 'started_ts': '2026-12-28T01:00:02+00:00', 'targets': [str(tf)], 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-har'}])
		fake_nat = {'turns': [{'request_timestamp': '2026-12-28T01:00:00+00:00', 'start_step': 0, 'step_timestamps': {'1': '2026-12-28T01:00:01+00:00', '2': '2026-12-28T01:00:02+00:00'}, 'tdd_events': [EventsExtractor.build_file_write_event(1, tf, cwd=cli, non_executable=False), EventsExtractor.build_command_event(2, f'pytest "{tf}"', 'done', cwd=cli)], 'turn_id': 't1'}]}
		checker = WorktreeLandParityChecker(wt, wt, project_root=cli, env={})
		with patch('Df.Harness.lib.completion_core.dfh_native_scan', return_value=fake_nat):
			got = checker._WorktreeLandParityChecker__extract_events(cli, 'antigravity', self._CID, 'tk-cli', {'native_turn_id': 't1'})
		self.assertTrue(any((e.get('from_receipt') and (e.get('outcome') or {}).get('is_failure') for e in got)))
	# 2026-12-29 "Wire cross-repo receipt targets into OpenCode _merge_oc_receipts":
	# https://github.com/dmitry-ai/harness/issues/1151
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		cli, _, har_t, wt = self._pair('t14')
		tf, pf = (wt / 'tests/test_a.py', wt / 'scripts/mod.py')
		tf.write_text('def test_x():\n\tassert False\n', encoding='utf-8')
		self._write_receipts(har_t, [
			{'action': 'create', 'conversation_id': self._CID, 'exit_code': 0, 'kind': 'issue_action', 'number': 1151, 'pid': 90, 'repo': 'dmitry-ai/harness', 'state': 'open', 'ts': '2026-12-28T01:00:01+00:00', 'turn_key': 'tk-har'},
			{'conversation_id': self._CID, 'exit_code': 1, 'failed': 1, 'kind': 'test_run', 'passed': 0, 'pid': 91, 'run_id': 'r-oc', 'scope_root': str(wt), 'started_ts': '2026-12-28T01:00:02+00:00', 'targets': [str(tf)], 'ts': '2026-12-28T01:00:02+00:00', 'turn_key': 'tk-har'},
		])
		pay = {'cwd': str(cli), 'toolCall': {'args': {'Path': str(pf)}, 'name': 'edit_file'}, 'turn_key': 'tk-cli'}
		sts = {1: '2026-12-28T01:00:01+00:00', 2: '2026-12-28T01:00:02+00:00'}
		iss = hook_opencode_pretool_ops._merge_oc_receipts('issue', [], pay, cli, None, self._CID, None, '2026-12-28T01:00:00+00:00', sts)
		self.assertEqual([1151], [e['number'] for e in iss if 'issue_action' == e.get('kind')])
		tdd_in = [EventsExtractor.build_file_write_event(1, tf, cwd=cli, non_executable=False), EventsExtractor.build_command_event(2, f'pytest "{tf}"', 'done', cwd=cli)]
		tdd = hook_opencode_pretool_ops._merge_oc_receipts('tdd', tdd_in, pay, cli, None, self._CID, None, '2026-12-28T01:00:00+00:00', sts)
		self.assertTrue(any((e.get('from_receipt') and (e.get('outcome') or {}).get('is_failure') for e in tdd)))
T119._PAIRS = T119._init_pairs()