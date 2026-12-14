# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Record full-file write classification receipts and worktree cleanup retirement": https://github.com/dmitry-ai/harness/issues/749
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import unittest
_MOD_SRC = 'MSG = """\n# inside string\n"""\ndef run() -> int:\n\treturn 1\n'
_SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
# @used-by :func:`_init_repo_with_worktrees()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_02_post_green_comment_edit_and_new_test_file_survive_retroactive_used_by_commit()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_05_live_worktree_land_suppresses_cleanup_receipt_and_retire_resets_scope_and_main_repo()`
def _git(repo: Path, *args: str) -> None:
	proc = subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=30, check=False)
	if 0 != proc.returncode:
		raise AssertionError(f'git {args} failed: {proc.stderr or proc.stdout}')
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_01_all_five_write_tools_full_file_classification_and_multiline_string_guard()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_02_post_green_comment_edit_and_new_test_file_survive_retroactive_used_by_commit()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_03_worktree_cleanup_retires_unmerged_scope_while_merged_land_does_not_retire()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_04_write_only_turn_merges_write_classification_receipts()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_05_live_worktree_land_suppresses_cleanup_receipt_and_retire_resets_scope_and_main_repo()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_06_causal_window_1s_ties_denied_write_barriers_and_heuristic_override()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_07_opencode_write_only_cleanup_anchor_mixed_case_subagent_and_skip_lookup()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_08_chunk_allow_multiple_fail_closed_window_and_cmakelists_guard()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_09_r2_f1_f2_f3_denied_steal_cleanup_future_and_handoff_turns_dir()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_10_r3_f1_f2_opencode_failed_cleanup_exit_and_unmapped_future_denied()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_11_r5_f1_f2_long_earlier_denied_step_and_write_only_cleanup_fallback()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_12_opencode_denied_write_scanner_and_cleanup_main_repo_fallback()`
def _init_repo_with_worktrees(base: Path, wt_names: tuple[str, ...]) -> tuple[Path, dict[str, Path], Path]:
	main_repo = (base / 'repo').resolve()
	main_repo.mkdir(parents=True)
	_git(main_repo, 'init', '-b', 'main')
	_git(main_repo, 'config', 'user.email', 'test@example.com')
	_git(main_repo, 'config', 'user.name', 'Test User')
	(main_repo / 'scripts').mkdir()
	(main_repo / 'tests').mkdir()
	(main_repo / 'scripts/mod.py').write_text(_MOD_SRC, encoding='utf-8')
	(main_repo / 'tests/test_base.py').write_text('def test_base() -> None:\n\tassert True\n', encoding='utf-8')
	_git(main_repo, 'add', '-A')
	_git(main_repo, 'commit', '-m', 'init')
	wts: dict[str, Path] = {}
	for wname in wt_names:
		wt = (base / '\ua616/data/worktrees' / wname).resolve()
		wt.parent.mkdir(parents=True, exist_ok=True)
		_git(main_repo, 'worktree', 'add', '-b', f'task/{wname}', str(wt), 'main')
		wts[wname] = wt
	turns_dir = (base / '\ua616/data/turns').resolve()
	turns_dir.mkdir(parents=True, exist_ok=True)
	return (main_repo, wts, turns_dir)
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_10_r3_f1_f2_opencode_failed_cleanup_exit_and_unmapped_future_denied()`
# @used-by :meth:`TddWriteClassificationAndRetiredWorktreeTests.test_12_opencode_denied_write_scanner_and_cleanup_main_repo_fallback()`
def _init_oc_db(db: Path, sid: str, base: Path, ts_ms: int, parts: list[tuple[int, str, dict, dict | None, str]]) -> None:
	conn = sqlite3.connect(db)
	try:
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
		conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,100,200,100,200,?)', (sid, 'p1', None, base.as_posix(), 't', '2.5.1', 'build', '{}', 'succeeded'))
		conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', sid, 'user', 1, ts_ms - 1000, ts_ms - 1000, json.dumps({'text': 'fix'})))
		conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a1', sid, 'assistant', 2, ts_ms, ts_ms, json.dumps({'finish': 'stop'})))
		for ord_i, name, inp, meta, status in parts:
			st = {'input': inp, 'output': 'done', 'status': status, **({'metadata': meta} if None is not meta else {})}
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('a1', sid, ord_i, 'tool', f'c{ord_i}', ts_ms + ord_i, ts_ms + ord_i, json.dumps({'name': name, 'state': st, 'type': 'tool'})))
		conn.commit()
	finally:
		conn.close()
class TddWriteClassificationAndRetiredWorktreeTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_all_five_write_tools_full_file_classification_and_multiline_string_guard(self) -> None:
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-tools',))
			wt = wts['wt-tools']
			mod = wt / 'scripts/mod.py'
			cases_exec = [('edit_file', {'Path': str(mod), 'Target': '# inside string', 'Replacement': '# edited string'}), ('edit_file', {'Path': str(mod), 'Edits': [{'Target': '# inside string', 'Replacement': '# edited multi'}]}), ('replace_file_content', {'TargetFile': str(mod), 'StartLine': 1, 'EndLine': 3, 'TargetContent': '# inside string', 'ReplacementContent': '# edited rfc'}), ('multi_replace_file_content', {'TargetFile': str(mod), 'ReplacementChunks': [{'StartLine': 1, 'EndLine': 3, 'TargetContent': '# inside string', 'ReplacementContent': '# edited mrfc'}]}), ('write_file', {'Path': str(wt / 'tests/test_new.py'), 'Content': 'def test_ok() -> None:\n\tassert 1 == 1\n'}), ('write_to_file', {'TargetFile': str(wt / 'tests/test_new2.py'), 'CodeContent': 'def test_ok2() -> None:\n\tassert 2 == 2\n'})]
			for tname, targs in cases_exec:
				info = WriteClassificationReceipt.classify_write(tname, targs, Path(targs.get('Path') or targs['TargetFile']), cwd=wt)
				self.assertIsNotNone(info, tname)
				self.assertFalse(info['non_executable'], f'{tname}: {info}')
			cases_comment = [('edit_file', {'Path': str(mod), 'Target': 'def run() -> int:', 'Replacement': '# @used-by :mod:`x`\ndef run() -> int:'}), ('edit_file', {'Path': str(mod), 'Edits': [{'Target': 'def run() -> int:', 'Replacement': '# @used-by :mod:`y`\ndef run() -> int:'}]}), ('replace_file_content', {'TargetFile': str(mod), 'StartLine': 4, 'EndLine': 5, 'TargetContent': 'def run() -> int:', 'ReplacementContent': '# note\ndef run() -> int:'}), ('multi_replace_file_content', {'TargetFile': str(mod), 'ReplacementChunks': [{'StartLine': 4, 'EndLine': 5, 'TargetContent': 'def run() -> int:', 'ReplacementContent': '# note2\ndef run() -> int:'}]}), ('write_file', {'Path': str(mod), 'Content': '# header\n' + _MOD_SRC, 'Overwrite': True}), ('write_to_file', {'TargetFile': str(mod), 'CodeContent': '# header2\n' + _MOD_SRC, 'Overwrite': True})]
			for tname, targs in cases_comment:
				info = WriteClassificationReceipt.classify_write(tname, targs, Path(targs.get('Path') or targs['TargetFile']), cwd=wt)
				self.assertIsNotNone(info, tname)
				self.assertTrue(info['non_executable'], f'{tname}: {info}')
			env = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-2b-1', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False), patch.object(PreToolRegistry, 'discover', return_value=[]):
				reg = PreToolRegistry()
				dec_c = reg.run('edit_file', {'Path': str(mod), 'Target': 'def run() -> int:', 'Replacement': '# c\ndef run() -> int:'}, {'conversationId': 'conv-2b-1', 'cwd': str(wt)}, record_stall=False)
				dec_s = reg.run('replace_file_content', {'TargetFile': str(mod), 'StartLine': 1, 'EndLine': 3, 'TargetContent': '# inside string', 'ReplacementContent': '# changed'}, {'conversationId': 'conv-2b-1', 'cwd': str(wt)}, record_stall=False)
				dec_md = reg.run('write_file', {'Path': str(base / 'notes.md'), 'Content': '# doc\n'}, {'conversationId': 'conv-2b-1', 'cwd': str(base)}, record_stall=False)
			self.assertEqual(('allow', 'allow', 'allow'), (dec_c['decision'], dec_s['decision'], dec_md['decision']))
			recs = ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='write_classification', conversation_id='conv-2b-1')
			self.assertEqual([True, False], [bool(r['non_executable']) for r in recs], recs)
	# @used-by :mod:`unittest`
	def test_02_post_green_comment_edit_and_new_test_file_survive_retroactive_used_by_commit(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.lib.trace_effects import dfh_init_turn_accumulator, dfh_record_normalized_tool_effects
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-retro',))
			wt = wts['wt-retro']
			tf, pf = (wt / 'tests/test_feat.py', wt / 'scripts/mod.py')
			tf.write_text('def test_feat() -> None:\n\tassert True\n', encoding='utf-8')
			_git(wt, 'add', 'tests/test_feat.py')
			_git(wt, 'commit', '-m', 'add test')
			tf.write_text('# @used-by :mod:`unittest`\ndef test_feat() -> None:\n\tassert True\n', encoding='utf-8')
			_git(wt, 'add', 'tests/test_feat.py')
			_git(wt, 'commit', '-m', 'add xref comment')
			acc = dfh_init_turn_accumulator()
			dfh_record_normalized_tool_effects(wt, 1, 'write_file', {'Path': str(tf), 'Content': 'def test_feat() -> None:\n\tassert True\n'}, '', acc)
			self.assertFalse(acc['tdd_events'][0].get('non_executable'))
			tr = base / 'conv-2b-2' / 'transcript_full.jsonl'
			tr.parent.mkdir(parents=True)
			rows = [{'step_index': 1, 'type': 'USER_INPUT', 'created_at': '2026-12-14T10:00:00Z', 'content': 'go'}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:01Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(tf), 'Content': 'def test_feat() -> None:\n\tassert True\n'}}]}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:02Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': f'pytest {tf}'}}]}, {'step_index': 4, 'type': 'GENERIC', 'content': 'FAILED\nExit code: 1\n'}, {'step_index': 5, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:03Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf), 'Target': 'return 1', 'Replacement': 'return 2'}}]}, {'step_index': 6, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:04Z', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'pytest'}}]}, {'step_index': 7, 'type': 'GENERIC', 'content': '2 passed\nExit code: 0\n'}, {'step_index': 8, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:05Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf), 'Target': 'def run', 'Replacement': '# c\ndef run'}}]}]
			tr.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			env = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-2b-2', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False):
				ExecutionReceiptRepository.record('write_classification', {'ts': '2026-12-14T10:00:03.200000+00:00', 'path': str(pf), 'classification': 'production', 'diff_category': 'executable', 'non_executable': False}, target_path=pf, from_runner=True)
				ExecutionReceiptRepository.record('write_classification', {'ts': '2026-12-14T10:00:05.200000+00:00', 'path': str(pf), 'classification': 'production', 'diff_category': 'comment_only', 'non_executable': True}, target_path=pf, from_runner=True)
				evs = EventsExtractor(tr, cwd=wt, payload={'conversationId': 'conv-2b-2'}, turns_dir=turns_dir).extract()
			res_ok = Evaluator(evs, require_final_full_green=True, project_root=wt).evaluate()
			self.assertTrue(res_ok['verified'], res_ok)
			pf_evs = [e for e in evs if 'file_write' == e.get('kind') and Path(e['path']) == pf]
			self.assertEqual([False, True], [e.get('non_executable') for e in pf_evs], pf_evs)
			evs_str = list(evs)
			evs_str[-1] = {**evs_str[-1], 'non_executable': False}
			self.assertFalse(Evaluator(evs_str, require_final_full_green=True, project_root=wt).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_03_worktree_cleanup_retires_unmerged_scope_while_merged_land_does_not_retire(self) -> None:
		from Df.Harness.Git.WorktreeCleaner import WorktreeCleaner
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			main_repo, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-ab', 'wt-ab-2', 'wt-merged'))
			wt_ab, wt_ab2, wt_m = (wts['wt-ab'], wts['wt-ab-2'], wts['wt-merged'])
			env = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-2b-3', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False):
				res_clean = WorktreeCleaner(main_repo, wt_ab, force=True).cleanup()
				res_merged = WorktreeCleaner(main_repo, wt_m, force=True, merged=True).cleanup()
			self.assertTrue(res_clean['valid'] and res_merged['valid'])
			recs = ReceiptEventAdapter.load_tdd_receipts(turns_dir=turns_dir, conversation_id='conv-2b-3')
			c_recs = [r for r in recs if 'worktree_cleanup' == r.get('kind')]
			self.assertEqual(1, len(c_recs), c_recs)
			self.assertEqual(wt_ab.as_posix(), c_recs[0]['worktree_path'])
			evs = [EventsExtractor.build_file_write_event(1, wt_ab / 'scripts/mod.py', cwd=wt_ab, sub_step=0), EventsExtractor.build_file_write_event(2, wt_ab2 / 'scripts/mod.py', cwd=wt_ab2, sub_step=0)]
			evs[0]['non_executable'], evs[1]['non_executable'] = (False, False)
			merged = ReceiptEventAdapter.merge_tdd_events(evs, recs, step_timestamps={1: '2026-12-14T10:00:01Z', 2: '2026-12-14T10:00:02Z'}, has_run_command=False)
			eval_res = Evaluator(merged, require_final_full_green=True, project_root=base).evaluate()
			ab_states = {k: v['state'] for k, v in eval_res['scopes'].items()}
			self.assertTrue(any((k.endswith('::wt:wt-ab') and 'RETIRED' == s for k, s in ab_states.items())), ab_states)
			self.assertFalse(any(('wt-ab"' in v or '/wt-ab/' in v.replace('\\', '/') or '::wt:wt-ab"' in v for v in eval_res['violations'])), eval_res['violations'])
			self.assertTrue(any(('wt-ab-2' in v for v in eval_res['violations'])), eval_res['violations'])
			recreated = list(merged) + [{**EventsExtractor.build_file_write_event(9, wt_ab / 'scripts/mod.py', cwd=wt_ab, sub_step=0), 'non_executable': False}]
			re_res = Evaluator(recreated, require_final_full_green=True, project_root=base).evaluate()
			self.assertTrue(any(('wt-ab' in v and 'wt-ab-2' not in v and 'TDD-RED-GATE' in v for v in re_res['violations'])), re_res['violations'])
			self.assertTrue(any(('wt-ab' in v and 'wt-ab-2' not in v and 'TDD-FULL-GATE' in v for v in re_res['violations'])), re_res['violations'])
			self.assertEqual(1, len(ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='worktree_cleanup', conversation_id='conv-2b-3')))
	# @used-by :mod:`unittest`
	def test_04_write_only_turn_merges_write_classification_receipts(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-wo',))
			wt = wts['wt-wo']
			pf = wt / 'scripts/mod.py'
			tr_wo = base / 'conv-2b-wo' / 'transcript_full.jsonl'
			tr_wo.parent.mkdir(parents=True)
			wo_rows = [{'step_index': 1, 'type': 'USER_INPUT', 'created_at': '2026-12-14T10:00:00Z', 'content': 'comment'}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:01Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf), 'Target': 'def run', 'Replacement': '# c\ndef run'}}]}]
			tr_wo.write_text('\n'.join((json.dumps(r) for r in wo_rows)) + '\n', encoding='utf-8')
			env = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-2b-wo', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False):
				ExecutionReceiptRepository.record('write_classification', {'ts': '2026-12-14T10:00:01.200000+00:00', 'path': str(pf), 'classification': 'production', 'diff_category': 'comment_only', 'non_executable': True}, target_path=pf, from_runner=True)
				wo_evs = EventsExtractor(tr_wo, cwd=wt, payload={'conversationId': 'conv-2b-wo'}, turns_dir=turns_dir).extract()
			self.assertTrue(wo_evs and True is wo_evs[0].get('non_executable'), wo_evs)
			self.assertEqual(1, len(ReceiptEventAdapter.load_tdd_receipts(turns_dir=turns_dir, conversation_id='conv-2b-wo')))
	# @used-by :mod:`unittest`
	def test_05_live_worktree_land_suppresses_cleanup_receipt_and_retire_resets_scope_and_main_repo(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from agent_tools import worktree_flow
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			main_repo, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-live-land', 'wt-shared'))
			wt_land, wt_a = (wts['wt-live-land'], wts['wt-shared'])
			(wt_land / 'README.md').write_text('# landed doc\n', encoding='utf-8')
			_git(wt_land, 'add', 'README.md')
			_git(wt_land, 'commit', '-m', 'doc commit')
			env = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-2b-5', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False):
				land_res = worktree_flow.worktree_land(wt_land, run_tests=False, push=False, remove=True, leases_dir=base / 'leases')
				self.assertTrue(land_res.get('valid') and land_res.get('removed'), land_res)
				self.assertEqual([], ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='worktree_cleanup', conversation_id='conv-2b-5'))
				clean_res = worktree_flow.worktree_cleanup(main_repo, wt_a, force=True)
				self.assertTrue(clean_res.get('valid'), clean_res)
			c_recs = ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='worktree_cleanup', conversation_id='conv-2b-5')
			self.assertEqual(1, len(c_recs), c_recs)
			base_b = base / 'peer'
			_, wts_b, _ = _init_repo_with_worktrees(base_b, ('wt-shared',))
			wt_b = wts_b['wt-shared']
			evs = [EventsExtractor.build_file_write_event(1, wt_a / 'scripts/mod.py', cwd=wt_a, sub_step=0, non_executable=False), EventsExtractor.build_file_write_event(2, wt_b / 'scripts/mod.py', cwd=wt_b, sub_step=0, non_executable=False), EventsExtractor.build_command_event(3, f'python harness.py worktree-cleanup {main_repo} {wt_a} --force', 'ok', cwd=base, sub_step=0), EventsExtractor.build_command_event(4, 'git commit -m unrelated', '[main 123] ok', cwd=base, sub_step=0), EventsExtractor.build_file_write_event(5, wt_a / 'tests/test_new.py', cwd=wt_a, sub_step=0, non_executable=False)]
			merged = ReceiptEventAdapter.merge_tdd_events(evs, c_recs, step_timestamps={1: '2026-12-14T10:00:01Z', 2: '2026-12-14T10:00:02Z', 3: '2026-12-14T10:00:03Z', 4: '2026-12-14T10:00:04Z', 5: '2026-12-14T10:00:05Z'}, has_run_command=True)
			res = Evaluator(merged, require_final_full_green=True, project_root=base).evaluate()
			self.assertFalse(any((wt_a.as_posix().lower() in v.replace('\\', '/').lower() for v in res['violations'])), res['violations'])
			self.assertTrue(any((wt_b.as_posix().lower() in v.replace('\\', '/').lower() for v in res['violations'])), res['violations'])
	# @used-by :mod:`unittest`
	def test_06_causal_window_1s_ties_denied_write_barriers_and_heuristic_override(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.lib.completion_checks import dfh_tdd_status
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-causal',))
			wt = wts['wt-causal']
			pf = wt / 'scripts/mod.py'
			tr = base / 'conv-2b-6' / 'transcript_full.jsonl'
			tr.parent.mkdir(parents=True)
			rows = [{'step_index': 1, 'type': 'USER_INPUT', 'created_at': '2026-12-14T10:00:00Z', 'content': 'edit'}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:05Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(pf), 'Content': '# note\n' + _MOD_SRC}}]}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:06Z', 'tool_calls': [{'name': 'read_file', 'args': {'Path': str(pf)}}]}, {'step_index': 4, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:06Z', 'tool_calls': [{'name': 'write_file', 'args': {'Path': str(pf), 'Content': 'def run() -> int:\n\treturn 9\n'}}]}]
			tr.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			env = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-2b-6', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False):
				ExecutionReceiptRepository.record('write_classification', {'ts': '2026-12-14T10:00:06.200000+00:00', 'path': str(pf), 'classification': 'production', 'diff_category': 'comment_only', 'non_executable': True, 'tool': 'write_file'}, target_path=pf, from_runner=True)
				ExecutionReceiptRepository.record('write_classification', {'ts': '2026-12-14T10:00:06.900000+00:00', 'path': str(pf), 'classification': 'production', 'diff_category': 'executable', 'non_executable': False, 'tool': 'write_file'}, target_path=pf, from_runner=True)
				evs = EventsExtractor(tr, cwd=wt, payload={'conversationId': 'conv-2b-6'}, turns_dir=turns_dir).extract()
			self.assertEqual([True, False], [e.get('non_executable') for e in evs if 'file_write' == e.get('kind')], evs)
			tr_den = base / 'conv-2b-6b' / 'transcript_full.jsonl'
			tr_den.parent.mkdir(parents=True)
			den_rows = [{'step_index': 1, 'type': 'USER_INPUT', 'created_at': '2026-12-14T10:00:00Z', 'content': 'den'}, {'step_index': 2, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:01Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf), 'Target': 'return 1', 'Replacement': 'return 3'}}]}, {'step_index': 3, 'type': 'PLANNER_RESPONSE', 'created_at': '2026-12-14T10:00:02Z', 'tool_calls': [{'name': 'edit_file', 'args': {'Path': str(pf), 'Target': 'def run', 'Replacement': '# c\ndef run'}}]}, {'step_index': 4, 'type': 'GENERIC', 'content': 'Encountered error in tool execution: failed'}]
			tr_den.write_text('\n'.join((json.dumps(r) for r in den_rows)) + '\n', encoding='utf-8')
			env_b = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-2b-6b', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env_b, clear=False):
				ExecutionReceiptRepository.record('write_classification', {'ts': '2026-12-14T10:00:02.250000+00:00', 'path': str(pf), 'classification': 'production', 'diff_category': 'comment_only', 'non_executable': True, 'tool': 'edit_file'}, target_path=pf, from_runner=True)
				evs_b = EventsExtractor(tr_den, cwd=wt, payload={'conversationId': 'conv-2b-6b'}, turns_dir=turns_dir).extract()
				turn_b = {'conversation_id': 'conv-2b-6b', 'denied_writes': [(3, pf.as_posix().lower(), '')], 'request_timestamp': '2026-12-14T10:00:00Z', 'start_step': 1, 'step_timestamps': {1: '2026-12-14T10:00:00Z', 2: '2026-12-14T10:00:01Z', 3: '2026-12-14T10:00:02Z'}, 'tdd_events': [EventsExtractor.build_file_write_event(2, pf, cwd=wt, sub_step=0, tool='edit_file')]}
				st_b = dfh_tdd_status(base, turn_b, conversation_id='conv-2b-6b')
			self.assertIsNot(True, evs_b[0].get('non_executable'), evs_b)
			self.assertFalse(st_b['verified'], st_b)
			no_ts_evs = ReceiptEventAdapter.merge_tdd_events([EventsExtractor.build_file_write_event(2, pf, cwd=wt, sub_step=0, tool='edit_file')], [{'kind': 'write_classification', 'non_executable': True, 'path': str(pf), 'tool': 'edit_file', 'ts': '2026-12-14T10:00:02.250000+00:00'}], step_timestamps={}, has_run_command=False)
			self.assertIsNot(True, no_ts_evs[0].get('non_executable'), no_ts_evs)
			self.assertFalse(Evaluator(evs_b, require_final_full_green=True, project_root=wt).evaluate()['verified'])
	# @used-by :mod:`unittest`
	def test_07_opencode_write_only_cleanup_anchor_mixed_case_subagent_and_skip_lookup(self) -> None:
		from Df.Harness.Issue.SessionDetector import SessionDetector
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
		from Df.Harness.lib import hook_opencode_pretool_ops
		from Df.Harness.lib.trace_effects import dfh_init_turn_accumulator, dfh_record_normalized_tool_effects
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			main_repo, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-oc',))
			wt = wts['wt-oc']
			pf = wt / 'scripts/mod.py'
			acc = dfh_init_turn_accumulator()
			dfh_record_normalized_tool_effects(wt, 1, 'write', {'path': str(pf), 'content': '# c\n' + _MOD_SRC}, '', acc)
			dfh_record_normalized_tool_effects(wt, 2, 'write_file', {'Path': str(pf), 'Content': '# c\n', 'Append': True}, '', acc)
			self.assertEqual([None, None], [e.get('non_executable') for e in acc['tdd_events']], acc['tdd_events'])
			self.assertEqual(('write', 'edit'), (WriteClassificationReceipt.canonical_tool_family('write'), WriteClassificationReceipt.canonical_tool_family('edit_file')))
			cmd_ev = hook_opencode_pretool_ops._build_oc_tdd_cmd_event(2, 1, f'python harness.py worktree-cleanup {main_repo} {wt} --force', [], base)
			self.assertIsNotNone(cmd_ev)
			sub_evs = [EventsExtractor.build_file_write_event(2, pf, cwd=wt, sub_step=0, subagent_id='ses_Child1', non_executable=False), {**cmd_ev, 'subagent_id': 'ses_Child1'}, EventsExtractor.build_file_write_event(2, pf, cwd=wt, sub_step=3, subagent_id='ses_Child1', non_executable=False)]
			c_rec = {'actor_conversation_id': 'ses_child1', 'conversation_id': 'ses_Parent1', 'kind': 'worktree_cleanup', 'main_repo': main_repo.as_posix(), 'merged': False, 'ok': True, 'scope_key': f'{main_repo.as_posix()}::wt:wt-oc', 'ts': '2026-12-14T10:00:02.500000+00:00', 'worktree_path': wt.as_posix()}
			sub_merged = ReceiptEventAdapter.merge_tdd_events(sub_evs, [c_rec], step_timestamps={2: '2026-12-14T10:00:02Z'}, has_run_command=True, self_actor_id='ses_Parent1')
			sub_res = Evaluator(sub_merged, require_final_full_green=True, project_root=base).evaluate()
			self.assertFalse(sub_res['verified'], sub_res)
			self.assertTrue(any(('TDD-RED-GATE' in v for v in sub_res['violations'])), sub_res['violations'])
			env = {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False), patch.object(SessionDetector, 'detect', side_effect=AssertionError('must skip SessionDetector')):
				rec = WriteClassificationReceipt.record_allowed_write('edit_file', {'Path': str(pf), 'Target': 'def run', 'Replacement': '# c\ndef run'}, {'cwd': str(wt), 'platform': 'opencode', 'sessionId': 'ses_MixCase1'}, {'decision': 'allow'})
			self.assertIsNotNone(rec)
			self.assertEqual('ses_MixCase1', rec['conversation_id'])
			self.assertEqual(1, len(ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='write_classification', conversation_id='ses_MixCase1')))
	# @used-by :mod:`unittest`
	def test_08_chunk_allow_multiple_fail_closed_window_and_cmakelists_guard(self) -> None:
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			_, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-chk',))
			wt = wts['wt-chk']
			dup = wt / 'scripts/dup.py'
			dup.write_text('# note\n# note\nx = 1\n# tail\n', encoding='utf-8')
			info_multi = WriteClassificationReceipt.classify_write('replace_file_content', {'TargetFile': str(dup), 'StartLine': 1, 'EndLine': 2, 'TargetContent': '# note', 'ReplacementContent': '# ok', 'AllowMultiple': True}, dup, cwd=wt)
			info_ambig = WriteClassificationReceipt.classify_write('replace_file_content', {'TargetFile': str(dup), 'StartLine': 1, 'EndLine': 2, 'TargetContent': '# note', 'ReplacementContent': '# ok', 'AllowMultiple': False}, dup, cwd=wt)
			info_miss = WriteClassificationReceipt.classify_write('replace_file_content', {'TargetFile': str(dup), 'StartLine': 3, 'EndLine': 4, 'TargetContent': '# note', 'ReplacementContent': '# ok'}, dup, cwd=wt)
			self.assertTrue(info_multi['non_executable'], info_multi)
			self.assertFalse(info_ambig['non_executable'], info_ambig)
			self.assertFalse(info_miss['non_executable'], info_miss)
			cmk = wt / 'CMakeLists.txt'
			cmk.write_text('project(demo)\n', encoding='utf-8')
			env = {'ANTIGRAVITY_CONVERSATION_ID': 'conv-2b-8', 'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False), patch.object(PreToolRegistry, 'discover', return_value=[]):
				PreToolRegistry().run('edit_file', {'Path': str(cmk), 'Target': 'project(demo)', 'Replacement': '# c\nproject(demo)'}, {'conversationId': 'conv-2b-8', 'cwd': str(wt)}, record_stall=False)
			recs = ExecutionReceiptRepository.query(turns_dir=turns_dir, kind='write_classification', conversation_id='conv-2b-8')
			self.assertEqual(1, len(recs), recs)
			self.assertTrue(recs[0]['non_executable'], recs)
	# @used-by :mod:`unittest`
	def test_09_r2_f1_f2_f3_denied_steal_cleanup_future_and_handoff_turns_dir(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
		with tempfile.TemporaryDirectory() as td, tempfile.TemporaryDirectory() as td2:
			base, hand_base = (Path(td).resolve(), Path(td2).resolve())
			main_repo, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-r2',))
			wt = wts['wt-r2']
			pf = wt / 'scripts/mod.py'
			recs_steal = [{'kind': 'write_classification', 'non_executable': True, 'path': str(pf), 'tool': 'edit_file', 'ts': '2026-12-14T10:00:05.100000+00:00'}, {'kind': 'write_classification', 'non_executable': False, 'path': str(pf), 'tool': 'edit_file', 'ts': '2026-12-14T10:00:05.500000+00:00'}]
			m_tie = ReceiptEventAdapter.merge_tdd_events([EventsExtractor.build_file_write_event(3, pf, cwd=wt, sub_step=0, tool='edit_file')], recs_steal, step_timestamps={2: '2026-12-14T10:00:05Z', 3: '2026-12-14T10:00:05Z'}, has_run_command=False, denied_writes=[(2, pf.as_posix().lower(), '')])
			self.assertIsNot(True, m_tie[0].get('non_executable'), m_tie)
			m_sub = ReceiptEventAdapter.merge_tdd_events([EventsExtractor.build_file_write_event(10, pf, cwd=wt, sub_step=1, subagent_id='sub-a', tool='edit_file')], [{**recs_steal[0], 'actor_conversation_id': 'sub-a', 'conversation_id': 'prim-a'}], step_timestamps={10: '2026-12-14T10:00:05Z'}, has_run_command=False, self_actor_id='prim-a', denied_writes=[(10, pf.as_posix().lower(), 'sub-a')])
			self.assertIsNot(True, m_sub[0].get('non_executable'), m_sub)
			evs_cl = [EventsExtractor.build_file_write_event(2, pf, cwd=wt, sub_step=0, non_executable=False), EventsExtractor.build_command_event(2, f'python harness.py worktree-cleanup {main_repo} {wt} --force', 'ok\nExit code: 0\n', cwd=base, sub_step=1), EventsExtractor.build_file_write_event(2, pf, cwd=wt, sub_step=2, non_executable=False), EventsExtractor.build_command_event(2, f'python harness.py worktree-cleanup {main_repo} {wt} --force', 'err\nExit code: 1\n', cwd=base, sub_step=3)]
			c_rec = {'conversation_id': 'p1', 'kind': 'worktree_cleanup', 'main_repo': main_repo.as_posix(), 'merged': False, 'ok': True, 'scope_key': f'{main_repo.as_posix()}::wt:wt-r2', 'ts': '2026-12-14T10:00:02.200000+00:00', 'worktree_path': wt.as_posix()}
			m_cl = ReceiptEventAdapter.merge_tdd_events(evs_cl, [c_rec], step_timestamps={2: '2026-12-14T10:00:02Z'}, has_run_command=True)
			self.assertFalse(Evaluator(m_cl, require_final_full_green=True, project_root=base).evaluate()['verified'])
			fut_cl = ReceiptEventAdapter.merge_tdd_events([EventsExtractor.build_file_write_event(2, pf, cwd=wt, sub_step=0, non_executable=False), EventsExtractor.build_command_event(5, f'python harness.py worktree-cleanup {main_repo} {wt} --force', 'ok\nExit code: 0\n', cwd=base, sub_step=0)], [c_rec], step_timestamps={2: '2026-12-14T10:00:02Z', 5: '2026-12-14T10:00:08Z'}, has_run_command=True)
			self.assertEqual(1, [e for e in fut_cl if 'worktree_cleanup' == e.get('kind')][0]['step'], fut_cl)
			other_wt, other_repo = (base / 'other/\ua616/data/worktrees/wt-r2', base / 'other/repo')
			xrepo_cl = ReceiptEventAdapter.merge_tdd_events([EventsExtractor.build_command_event(2, f'python harness.py worktree-cleanup {other_repo} {other_wt} --force', 'ok\nExit code: 0\n', cwd=base, sub_step=1)], [c_rec], step_timestamps={2: '2026-12-14T10:00:02Z'}, has_run_command=True)
			self.assertFalse([e for e in xrepo_cl if 'worktree_cleanup' == e.get('kind')][0].get('same_step_concurrent'), xrepo_cl)
			proj_p, peer_b, ext_f, peer_f = (hand_base / 'proj_p', hand_base / 'peer_b', hand_base / 'ext_repo/mod.py', hand_base / 'peer_b/mod.py')
			for d in (proj_p / '\ua616/data/turns', peer_b / '\ua616/data/turns', ext_f.parent):
				d.mkdir(parents=True)
			ext_f.write_text('def f() -> int:\n\treturn 1\n', encoding='utf-8')
			peer_f.write_text('def g() -> int:\n\treturn 1\n', encoding='utf-8')
			bind = {'session_id': 'conv-hand', 'turn_key': 'tk-proj-p', 'turns_dir': proj_p / '\ua616/data/turns'}
			clean_env = {k: v for k, v in os.environ.items() if k not in ('HARNESS_EXECUTION_RECEIPTS_DIR', 'HARNESS_RECEIPT_SUPPRESS', 'HARNESS_TEST_IN_WORKER', 'PYTEST_CURRENT_TEST', 'PYTEST_XDIST_WORKER')}
			with patch.dict(os.environ, clean_env, clear=True), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(ExecutionReceiptRepository, 'is_suppressed', return_value=False):
				r_ext = WriteClassificationReceipt.record_allowed_write('edit_file', {'Path': str(ext_f), 'Target': 'def f', 'Replacement': '# c\ndef f'}, {'conversationId': 'conv-hand', 'cwd': str(hand_base)}, {'decision': 'allow'})
				r_peer = WriteClassificationReceipt.record_allowed_write('edit_file', {'Path': str(peer_f), 'Target': 'def g', 'Replacement': '# c\ndef g'}, {'conversationId': 'conv-hand', 'cwd': str(hand_base)}, {'decision': 'allow'})
			self.assertEqual(1, len(ExecutionReceiptRepository.query(turns_dir=proj_p / '\ua616/data/turns', kind='write_classification', conversation_id='conv-hand')))
			self.assertEqual('tk-proj-p', (r_ext or {}).get('turn_key'))
			self.assertIsNone((r_peer or {}).get('turn_key'))
	# @used-by :mod:`unittest`
	def test_10_r3_f1_f2_opencode_failed_cleanup_exit_and_unmapped_future_denied(self) -> None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.lib import hook_opencode_pretool_ops
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			main_repo, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-oc3',))
			wt = wts['wt-oc3']
			pf, db = (wt / 'scripts/mod.py', base / 'opencode.db')
			ts_ms = int(ExecutionReceiptRepository.parse_iso_ts('2026-12-14T10:00:02Z') * 1000)
			cl_cmd = f'python harness.py worktree-cleanup {main_repo} {wt} --force'
			parts = [(0, 'write', {'content': _MOD_SRC, 'path': str(pf)}, None, 'completed'), (1, 'shell', {'command': cl_cmd, 'workdir': str(base)}, {'exit': 1}, 'completed'), (2, 'write', {'content': _MOD_SRC, 'path': str(pf)}, None, 'completed'), (3, 'shell', {'command': cl_cmd, 'workdir': str(base)}, {'exit': 0}, 'completed')]
			_init_oc_db(db, 'ses_OcR3', base, ts_ms, parts)
			env = {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False):
				ExecutionReceiptRepository.record('worktree_cleanup', {'main_repo': main_repo.as_posix(), 'merged': False, 'ok': True, 'scope_key': f'{main_repo.as_posix()}::wt:wt-oc3', 'ts': '2026-12-14T10:00:02.500000+00:00', 'worktree_path': wt.as_posix()}, target_path=wt, conversation_id='ses_OcR3', platform='opencode', from_runner=True, skip_session_lookup=True)
				evs = hook_opencode_pretool_ops.dfh_oc_extract_tdd_events({'cwd': str(base), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_OcR3'}, base)
			cl_evs = [e for e in evs if 'worktree_cleanup' == e.get('kind')]
			self.assertEqual([3], [e.get('sub_step') for e in cl_evs], cl_evs)
			self.assertTrue(Evaluator(evs, require_final_full_green=True, project_root=base).evaluate()['verified'], evs)
			m_fut = ReceiptEventAdapter.merge_tdd_events([EventsExtractor.build_file_write_event(2, pf, cwd=wt, sub_step=0, tool='edit_file')], [{'kind': 'write_classification', 'non_executable': True, 'path': str(pf), 'tool': 'edit_file', 'ts': '2026-12-14T10:00:05.100000+00:00'}], step_timestamps={2: '2026-12-14T10:00:02Z'}, has_run_command=False, denied_writes=[(5, pf.as_posix().lower(), '')])
			self.assertIsNot(True, m_fut[0].get('non_executable'), m_fut)
	# @used-by :mod:`unittest`
	def test_11_r5_f1_f2_long_earlier_denied_step_and_write_only_cleanup_fallback(self) -> None:
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.Evaluator import Evaluator
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			main_repo, wts, _ = _init_repo_with_worktrees(base, ('wt-r5',))
			wt = wts['wt-r5']
			pf = wt / 'scripts/mod.py'
			recs_long = [{'kind': 'write_classification', 'non_executable': True, 'path': str(pf), 'tool': 'edit_file', 'ts': '2026-12-14T10:00:05.100000+00:00'}, {'kind': 'write_classification', 'non_executable': False, 'path': str(pf), 'tool': 'edit_file', 'ts': '2026-12-14T10:00:06.800000+00:00'}]
			m_long = ReceiptEventAdapter.merge_tdd_events([EventsExtractor.build_file_write_event(3, pf, cwd=wt, sub_step=0, tool='edit_file')], recs_long, step_timestamps={2: '2026-12-14T10:00:01Z', 3: '2026-12-14T10:00:05Z'}, has_run_command=False, denied_writes=[(2, pf.as_posix().lower(), '')])
			self.assertIsNot(True, m_long[0].get('non_executable'), m_long)
			m_ok = ReceiptEventAdapter.merge_tdd_events([EventsExtractor.build_file_write_event(4, pf, cwd=wt, sub_step=0, tool='edit_file')], [{'kind': 'write_classification', 'non_executable': True, 'path': str(pf), 'tool': 'edit_file', 'ts': '2026-12-14T10:00:08.200000+00:00'}], step_timestamps={2: '2026-12-14T10:00:01Z', 3: '2026-12-14T10:00:04Z', 4: '2026-12-14T10:00:08Z'}, has_run_command=False, denied_writes=[(2, pf.as_posix().lower(), '')])
			self.assertTrue(m_ok[0].get('non_executable'), m_ok)
			c_rec = {'conversation_id': 'p1', 'kind': 'worktree_cleanup', 'main_repo': main_repo.as_posix(), 'merged': False, 'ok': True, 'scope_key': f'{main_repo.as_posix()}::wt:wt-r5', 'ts': '2026-12-14T10:00:02.200000+00:00', 'worktree_path': wt.as_posix()}
			wo_evs = [EventsExtractor.build_file_write_event(1, pf, cwd=wt, sub_step=0, non_executable=False), EventsExtractor.build_file_write_event(2, pf, cwd=wt, sub_step=0, non_executable=False)]
			m_wo = ReceiptEventAdapter.merge_tdd_events(wo_evs, [c_rec], step_timestamps={1: '2026-12-14T10:00:01Z', 2: '2026-12-14T10:00:02Z'}, has_run_command=False)
			cl_wo = [e for e in m_wo if 'worktree_cleanup' == e.get('kind')]
			self.assertEqual([1], [e.get('step') for e in cl_wo], cl_wo)
			self.assertFalse(Evaluator(m_wo, require_final_full_green=True, project_root=base).evaluate()['verified'], m_wo)
	# @used-by :mod:`unittest`
	def test_12_opencode_denied_write_scanner_and_cleanup_main_repo_fallback(self) -> None:
		from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
		from Df.Harness.Tdd.EventsExtractor import EventsExtractor
		from Df.Harness.lib import hook_opencode_pretool_ops
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			main_repo, wts, turns_dir = _init_repo_with_worktrees(base, ('wt-r12',))
			wt = wts['wt-r12']
			pf, db = (wt / 'scripts/mod.py', base / 'oc_cov.db')
			ts_ms = int(ExecutionReceiptRepository.parse_iso_ts('2026-12-14T10:00:02Z') * 1000)
			parts = [(0, 'edit', {'newString': '# c\ndef run', 'oldString': 'def run', 'path': str(pf)}, None, 'error'), (1, 'edit', {'newString': 'return 2', 'oldString': 'return 1', 'path': str(pf)}, None, 'completed')]
			_init_oc_db(db, 'ses_OcCov1', base, ts_ms, parts)
			scan_res = TurnScanner(base, 'ses_OcCov1', backend=db).scan()
			self.assertEqual([(2, pf.as_posix().lower(), '')], scan_res['turns'][-1].get('denied_writes'), scan_res)
			env = {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns_dir)}
			with patch.dict(os.environ, env, clear=False):
				ExecutionReceiptRepository.record('write_classification', {'classification': 'production', 'diff_category': 'comment_only', 'non_executable': True, 'path': str(pf), 'tool': 'edit', 'ts': '2026-12-14T10:00:02.100000+00:00'}, target_path=pf, conversation_id='ses_OcCov1', platform='opencode', from_runner=True, skip_session_lookup=True)
				oc_evs = hook_opencode_pretool_ops.dfh_oc_extract_tdd_events({'cwd': str(base), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_OcCov1'}, base)
			w_evs = [e for e in oc_evs if 'file_write' == e.get('kind')]
			self.assertEqual(1, len(w_evs), oc_evs)
			self.assertIsNot(True, w_evs[0].get('non_executable'), w_evs)
			c_rec = {'conversation_id': 'p1', 'kind': 'worktree_cleanup', 'main_repo': main_repo.as_posix(), 'merged': False, 'ok': True, 'scope_key': f'{main_repo.as_posix()}::wt:wt-r12', 'ts': '2026-12-14T10:00:02.200000+00:00', 'worktree_path': wt.as_posix()}
			ev_ok = EventsExtractor.build_command_event(2, f'python harness.py worktree-cleanup {main_repo} --force', 'ok\nExit code: 0\n', cwd=base, sub_step=1)
			ev_ok['test_info']['target_paths'] = [str(wt)]
			m_ok = ReceiptEventAdapter.merge_tdd_events([ev_ok], [c_rec], step_timestamps={2: '2026-12-14T10:00:02Z'}, has_run_command=True)
			self.assertTrue([e for e in m_ok if 'worktree_cleanup' == e.get('kind')][0].get('same_step_concurrent'), m_ok)
			other_r = base / 'other'
			ev_bad = EventsExtractor.build_command_event(2, f'python harness.py worktree-cleanup {other_r} --force', 'ok\nExit code: 0\n', cwd=base, sub_step=1)
			ev_bad['test_info']['target_paths'] = [str(wt)]
			m_bad = ReceiptEventAdapter.merge_tdd_events([ev_bad], [c_rec], step_timestamps={2: '2026-12-14T10:00:02Z'}, has_run_command=True)
			self.assertFalse([e for e in m_bad if 'worktree_cleanup' == e.get('kind')][0].get('same_step_concurrent'), m_bad)
if '__main__' == __name__:
	unittest.main()