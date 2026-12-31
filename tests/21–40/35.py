# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Issue.BgTaskRecorder import BgTaskRecorder
from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner as AgTurnScanner
from Df.Harness.Platform.Codex.TurnScanner import TurnScanner as CodexTurnScanner
from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner as OcTurnScanner
from Df.Harness.Platform.SubagentAnchorResolver import SubagentAnchorResolver
from Df.Harness.Receipt.AuxTddReceiptAdapter import AuxTddReceiptAdapter
from Df.Harness.Tdd.CommandInspector import CommandInspector
from Df.Harness.Tdd.Evaluator import Evaluator
from Df.Harness.Tdd.EventsExtractor import EventsExtractor
from Df.Harness.Tdd.Exemption import Exemption
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
from Df.Harness.lib.ag_inputs import dfh_extract_subagent_step_anchors, dfh_extract_subagent_uuids
from Df.Harness.lib.trace_effects import dfh_init_turn_accumulator
from agent_tools import issue_first_gate, tdd_gate
import tempfile
import unittest
# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
class T35(unittest.TestCase):
	_C1 = '11111111-1111-4111-8111-111111111111'
	_C2 = '22222222-2222-4222-8222-222222222222'
	_C3 = '33333333-3333-4333-8333-333333333333'
	_G1 = '44444444-4444-4444-8444-444444444444'
	_GG1 = '55555555-5555-4555-8555-555555555555'
	_PARENT = '00000000-0000-4000-8000-000000000000'
	_WARM = (CommandInspector, Exemption, OutcomeParser, issue_first_gate, tdd_gate)
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		seg = self._ag_segment(extra_rows=[{'step_index': 825, 'tool_calls': [{'args': {'Message': 'r2', 'Recipient': self._C2}, 'name': 'send_message'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'<SYSTEM_MESSAGE>\n[Message] timestamp=t sender={self._C3} content=ok\n</SYSTEM_MESSAGE>', 'type': 'SYSTEM_MESSAGE'}])
		raw = dfh_extract_subagent_step_anchors(seg)
		self.assertEqual({self._C1: 159, self._C2: 825, self._C3: None}, raw)
		self.assertEqual([self._C1, self._C2, self._C3], dfh_extract_subagent_uuids(seg))
		anc = SubagentAnchorResolver.antigravity_anchors(seg)
		self.assertEqual(159, SubagentAnchorResolver.resolve(anc, self._C1.upper(), self._PARENT, 825))
		self.assertEqual(159, SubagentAnchorResolver.resolve(anc, self._G1, self._C1, 825))
		SubagentAnchorResolver.record(anc, self._G1, 159)
		self.assertEqual(159, SubagentAnchorResolver.resolve(anc, self._GG1, self._G1, 825))
		self.assertEqual(825, SubagentAnchorResolver.resolve(anc, self._C3, self._PARENT, 825))
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			seg, ev_res = self._run_ag_scenario(td)
			c1_steps = {ev['step'] for ev in seg['tdd_events'] if self._C1 == ev.get('subagent_id')}
			c2_steps = {v['step'] for v in seg['exec5_violations'] if self._C2 == v.get('subagent_id')}
			self.assertEqual({159}, c1_steps)
			self.assertEqual({823}, c2_steps)
			self.assertTrue(ev_res['verified'], ev_res['violations'])
			if_steps = [ev['step'] for ev in seg['issue_first_events']]
			self.assertEqual(sorted(if_steps), if_steps)
			self.assertEqual((100, 159, 615), (if_steps[0], if_steps[1], if_steps[-1]))
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		recs = [{'outputs': [f'{{"agent_id": "{self._C1}"}}'], 'step': 10, 'target_subagents': [], 'tools': ['spawn_agent']}, {'outputs': ['done'], 'step': 15, 'target_subagents': [self._C1], 'tools': ['wait_agent']}, {'outputs': [f'{{"agent_id": "{self._C2}"}}'], 'step': 40, 'target_subagents': [], 'tools': ['spawn_agent']}]
		seeds, anc = SubagentAnchorResolver.codex_seeds_and_anchors(self._PARENT, recs, [self._C3])
		self.assertEqual([(self._C3, False, self._PARENT), (self._C1, False, self._PARENT), (self._C1, False, self._PARENT), (self._C2, False, self._PARENT)], seeds)
		self.assertEqual({self._C1: 15, self._C2: 40}, anc)
		sc = CodexTurnScanner.__new__(CodexTurnScanner)
		sc._TurnScanner__root_p, sc._TurnScanner__conversation_id, sc._TurnScanner__child = (Path('.').resolve(), self._PARENT, False)
		sc._TurnScanner__home, sc._TurnScanner__paths, sc._TurnScanner__ops = (Path('.'), {}, {})
		sc._TurnScanner__turn_entries, sc._TurnScanner__completed_turn_sub_ids = ([({}, {})], set())
		sc._TurnScanner__child_parent_map, sc._TurnScanner__indexed_subagents = ({self._PARENT: [self._G1, self._C3], self._C1: [self._G1]}, True)
		sc._TurnScanner__thread_parent_map = {self._C1: self._PARENT, self._C2: self._PARENT, self._C3: self._PARENT, self._G1: self._C1}
		seen: dict[str, int] = {}
		# @used-by :meth:`T35.t3()`
		def _fake_resolve(sid: str, _rows: list, anchor: int, _t: dict, _a: dict) -> list[str]:
			seen[sid] = anchor
			return []
		acc = dfh_init_turn_accumulator(extra={'subagent_steps': [10, 15, 40], 'tool_records': recs})
		with patch('Df.Harness.Platform.Codex.TurnScanner.dfh_codex_trace', return_value=({}, Path('.'), None, [])), patch.object(CodexTurnScanner, '_TurnScanner__visit_subagent_rows', side_effect=_fake_resolve):
			sc._TurnScanner__collect_subagent_bfs(0, {'start_step': 1}, acc)
		self.assertEqual({self._C1: 15, self._C2: 40, self._C3: 40, self._G1: 15}, seen)
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		sc = OcTurnScanner.__new__(OcTurnScanner)
		sc._TurnScanner__root_p, sc._TurnScanner__conversation_id, sc._TurnScanner__child, sc._TurnScanner__db_path = (Path('.').resolve(), 'ses_Root', False, Path('.'))
		sc._TurnScanner__db_children, sc._TurnScanner__turn_entries, sc._TurnScanner__completed_turn_sub_ids = ([{'id': 'ses_Grand1'}, {'id': 'ses_DbOnly'}], [({}, {})], set())
		acc = dfh_init_turn_accumulator(extra={'spawned_child_anchors': {}, 'spawned_child_ids': [], 'subagent_steps': [12, 50]})
		sc._TurnScanner__record_subagent_spawns(12, 'subagent', {}, {'metadata': {'sessionID': 'ses_Alpha1'}}, '', acc)
		sc._TurnScanner__handle_synthetic_msg(18, {'metadata': {'childID': 'ses_Alpha1', 'source': 'subagent'}, 'text': ''}, {'issue_actions': []}, acc)
		sc._TurnScanner__record_subagent_spawns(50, 'subagent', {}, {'metadata': {'sessionID': 'ses_Beta2'}}, '', acc)
		self.assertEqual(['ses_Alpha1', 'ses_Beta2'], acc['spawned_child_ids'])
		smap = {'ses_Alpha1': 'ses_Root', 'ses_Beta2': 'ses_Root', 'ses_DbOnly': 'ses_Root', 'ses_Grand1': 'ses_Alpha1'}
		seen: dict[str, int] = {}
		# @used-by :meth:`T35.t4()`
		def _fake_oc(sid: str, _m: list, _p: dict, anchor: int, _t: dict, _a: dict) -> list[str]:
			seen[sid] = anchor
			return []
		with patch('Df.Harness.Platform.OpenCode.TurnScanner.dfh_oc_session_messages_and_parts', side_effect=lambda _d, sid: ({'agent': 'self', 'parent_id': smap[sid]}, [], {})), patch('Df.Harness.Platform.OpenCode.TurnScanner.dfh_oc_child_sessions', side_effect=lambda _d, sid: [{'id': 'ses_Grand1'}] if 'ses_Alpha1' == sid else []), patch.object(OcTurnScanner, '_TurnScanner__visit_subagent_parts', side_effect=_fake_oc):
			sc._TurnScanner__collect_subagent_bfs(0, {'start_step': 1}, acc)
		self.assertEqual({'ses_Alpha1': 18, 'ses_Beta2': 50, 'ses_DbOnly': 50, 'ses_Grand1': 18}, seen)
		self.assertEqual({'ses_alpha1': 18, 'ses_beta2': 50}, acc['spawned_child_anchors'])
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			extra = [{'step_index': 700, 'tool_calls': [{'args': {'Message': 'more edits', 'Recipient': self._C1}, 'name': 'send_message'}], 'type': 'PLANNER_RESPONSE'}]
			seg, ev_res = self._run_ag_scenario(td, extra_rows=extra)
			c1_steps = {ev['step'] for ev in seg['tdd_events'] if self._C1 == ev.get('subagent_id')}
			self.assertEqual({700}, c1_steps)
			self.assertFalse(ev_res['verified'])
			self.assertTrue(any(('TDD-FULL-GATE' in msg for msg in ev_res['violations'])))
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			wt = root / '\ua616/data/worktrees/wt-cln'
			p_file = wt / 'scripts/mod.py'
			merged = [{'classification': 'production', 'kind': 'file_write', 'path': str(p_file), 'scope': str(wt), 'step': 159, 'sub_step': 0, 'subagent_id': self._C1, 'tool': 'edit_file'}, {'cmd': f'python harness.py worktree-cleanup "{wt}"', 'cwd': str(root), 'is_git_commit': False, 'kind': 'command', 'outcome': {'exit_code': 0, 'is_failure': False, 'is_pass': True}, 'step': 159, 'sub_step': 1, 'subagent_id': self._C1, 'test_info': {'is_test_cmd': False}}, {'classification': 'production', 'kind': 'file_write', 'non_executable': False, 'path': str(p_file), 'scope': str(wt), 'step': 159, 'sub_step': 2, 'subagent_id': self._C1, 'tool': 'write_file'}]
			recs = [{'actor_conversation_id': self._C1, 'conversation_id': self._PARENT, 'kind': 'write_classification', 'non_executable': True, 'path': str(p_file), 'tool': 'edit_file', 'ts': '2026-12-26T08:00:05+00:00'}, {'actor_conversation_id': self._C1, 'conversation_id': self._PARENT, 'kind': 'worktree_cleanup', 'main_repo': str(root), 'merged': False, 'ok': True, 'scope_key': f'{root}::wt:wt-cln', 'ts': '2026-12-26T08:00:06+00:00', 'worktree_path': str(wt)}]
			AuxTddReceiptAdapter.merge_aux_receipts(merged, recs, ts_pairs=[(156, 1798272000.0), (160, 1798272020.0)], default_step=823, self_actor_id=self._PARENT, subagent_steps=[156, 823])
			self.assertEqual((True, 'receipt'), (merged[0].get('non_executable'), merged[0].get('non_executable_source')))
			cln_ev = next((e for e in merged if 'worktree_cleanup' == e.get('kind')))
			self.assertEqual((159, 1, True), (cln_ev['step'], cln_ev['sub_step'], cln_ev['same_step_concurrent']))
			self.assertFalse(Evaluator(merged, require_final_full_green=True, project_root=root).evaluate()['verified'])
			dm = [dict(merged[0])]
			dm[0].pop('non_executable', None)
			dm[0].pop('non_executable_source', None)
			AuxTddReceiptAdapter.merge_aux_receipts(dm, [recs[0]], ts_pairs=[(156, 1798272000.0)], self_actor_id=self._PARENT, denied_writes=[(159, str(p_file), self._C1)])
			self.assertNotIn('non_executable', dm[0])
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		seg = self._ag_segment(extra_rows=[{'step_index': 156, 'tool_calls': [{'args': {'TypeName': 'self'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'{{"conversationId": "{self._PARENT.upper()}"}}', 'step_index': 157, 'type': 'GENERIC'}])
		anc = SubagentAnchorResolver.antigravity_anchors(seg, self._PARENT.upper())
		self.assertNotIn(self._PARENT, anc)
		self.assertEqual(823, SubagentAnchorResolver.resolve(anc, self._G1, self._PARENT, 823))
		self.assertNotIn(self._G1, anc)
		recs = [{'outputs': [f'{{"agent_id": "{self._PARENT.upper()}"}}'], 'step': 10, 'target_subagents': [self._PARENT.upper()], 'tools': ['spawn_agent']}]
		seeds, c_anc = SubagentAnchorResolver.codex_seeds_and_anchors(self._PARENT, recs, [self._PARENT.upper()])
		self.assertEqual(([], {}), (seeds, c_anc))
		evs = [{'kind': 'issue_action', 'step': 615}, {'kind': 'code_write', 'step': 159, 'sub_step': 1}, {'kind': 'issue_action', 'step': 159, 'sub_step': 0}]
		SubagentAnchorResolver.sort_issue_first_events(evs)
		self.assertEqual([(159, 0), (159, 1), (615, None)], [(e['step'], e.get('sub_step')) for e in evs])
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			wt = root / '\ua616/data/worktrees/wt-prim'
			merged = [{'cmd': f'python harness.py worktree-cleanup "{wt}"', 'cwd': str(root), 'is_git_commit': False, 'kind': 'command', 'outcome': {'exit_code': 0, 'is_failure': False, 'is_pass': True}, 'step': 10, 'sub_step': 0, 'test_info': {'is_test_cmd': False}}, {'cmd': f'python harness.py worktree-cleanup "{wt}"', 'cwd': str(root), 'is_git_commit': False, 'kind': 'command', 'outcome': {'exit_code': 0, 'is_failure': False, 'is_pass': True}, 'step': 20, 'sub_step': 0, 'test_info': {'is_test_cmd': False}}]
			recs = [{'actor_conversation_id': self._PARENT, 'conversation_id': self._PARENT, 'kind': 'worktree_cleanup', 'main_repo': str(root), 'merged': False, 'ok': True, 'scope_key': f'{root}::wt:wt-prim', 'ts': '2026-12-26T08:00:05+00:00', 'worktree_path': str(wt)}]
			AuxTddReceiptAdapter.merge_aux_receipts(merged, recs, ts_pairs=[(10, 1798272000.0), (20, 1798272020.0)], default_step=20, self_actor_id=self._PARENT)
			cln = next((e for e in merged if 'worktree_cleanup' == e.get('kind')))
			self.assertEqual((10, 0, True), (cln['step'], cln['sub_step'], cln['same_step_concurrent']))
	# 2026-12-31
	# "Delegate subagent background task completion to BgTaskRecorder":
	# https://github.com/dmitry-ai/harness/issues/1492
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			seg, ev_res = self._run_bg_issue(td)
			self.assertTrue(ev_res['verified'], ev_res['violations'])
			act_ev = next((e for e in seg['issue_first_events'] if 'issue_action' == e.get('kind')))
			wr_ev = next((e for e in seg['issue_first_events'] if 'code_write' == e.get('kind')))
			self.assertEqual((self._C1, 'create', 49), (act_ev.get('subagent_id'), act_ev.get('action'), act_ev.get('number')))
			self.assertLess(act_ev['sub_step'], wr_ev['sub_step'])
			self.assertEqual((1, 2), (act_ev['sub_step'], wr_ev['sub_step']))
			self.assertEqual([(159, self._C1, 49)], [(a['step'], a.get('subagent_id'), a['number']) for a in seg['issue_actions']])
	# 2026-12-31
	# "Delegate subagent background task completion to BgTaskRecorder":
	# https://github.com/dmitry-ai/harness/issues/1492
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			nr, log_f = (root / 'newrepo', root / 'bg.log')
			log_f.write_text('{"ok": true, "action": "create", "repo": "owner/repo", "number": 77, "html_url": "https://github.com/owner/repo/issues/77", "state": "open"}\n', encoding='utf-8')
			cev = {'cmd': 'python "scripts/df_github_issue.py" create --repo owner/repo', 'cwd': str(root), 'outcome': {'background_log_path': str(log_f)}, 'step': 10, 'sub_step': 0}
			seg = {'bg_tdd_index': {'p/t1': cev}, 'issue_actions': [], 'issue_first_events': []}
			BgTaskRecorder('Task id "p/t1" finished with result:\nCommand exited with code 0.\n', 12, seg, tdd_gate.parse_command_outcome).record()
			self.assertEqual([(12, None, None)], [(e['step'], e.get('sub_step'), e.get('subagent_id')) for e in seg['issue_first_events']])
			self.assertEqual([(12, None)], [(a['step'], a.get('subagent_id')) for a in seg['issue_actions']])
			init_cev = {'cmd': f'git init "{nr}"', 'cwd': str(root), 'outcome': {}, 'step': 159, 'sub_step': 2}
			sub_seg = {'issue_actions': [], 'issue_first_events': []}
			init_msg = f'Task id "s/t2" finished with result:\nCommand exited with code 0.\nInitialized empty Git repository in {nr.as_posix()}/.git/\n'
			BgTaskRecorder.record_subagent(init_msg, 159, sub_seg, {'bg_index': {'s/t2': init_cev}, 'parse_outcome': tdd_gate.parse_command_outcome, 'subagent_id': self._C1})
			self.assertEqual([(159, 2, self._C1, 'repo_init')], [(e['step'], e.get('sub_step'), e.get('subagent_id'), e.get('kind')) for e in sub_seg['issue_first_events']])
	# 2026-12-31
	# "Delegate subagent background task completion to BgTaskRecorder":
	# https://github.com/dmitry-ai/harness/issues/1492
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			seg, ev_res = self._run_bg_issue(td, raced=True)
			self.assertFalse(ev_res['verified'])
			self.assertTrue(any(('EXEC-5 ISSUE-FIRST-GATE' in v for v in ev_res['violations'])))
			act_ev = next((e for e in seg['issue_first_events'] if 'issue_action' == e.get('kind')))
			wr_ev = next((e for e in seg['issue_first_events'] if 'code_write' == e.get('kind')))
			self.assertEqual((2, 1), (act_ev['sub_step'], wr_ev['sub_step']))
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`T35._run_ag_scenario()`
	# @used-by :meth:`T35._run_bg_issue()`
	@classmethod
	def _ag_scanner(cls, root: Path, brain: Path, child_rows: dict[str, list[dict]]) -> AgTurnScanner:
		sc = AgTurnScanner.__new__(AgTurnScanner)
		sc._TurnScanner__ops = {'read_jsonl_objects': lambda p: child_rows[p.parents[2].name]}
		sc._TurnScanner__root = str(root)
		sc._TurnScanner__root_p = root
		sc._TurnScanner__conversation_id = cls._PARENT
		sc._TurnScanner__paths = {'backend_dir': str(brain.parent), 'brain_dir': str(brain), 'conversations_db': str(brain / 'missing.db')}
		sc._TurnScanner__boundaries = [0]
		sc._TurnScanner__completed_turn_cids = set()
		return sc
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`T35._run_ag_scenario()`
	# @used-by :meth:`T35._run_bg_issue()`
	# @used-by :meth:`T35.t1()`
	# @used-by :meth:`T35.t7()`
	@classmethod
	def _ag_segment(cls, *, extra_rows: list[dict] | None=None) -> list[dict]:
		rows = [{'step_index': 156, 'tool_calls': [{'args': {'TypeName': 'self'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'{{"conversationId": "{cls._C1}"}}', 'step_index': 157, 'type': 'GENERIC'}, {'content': f'<SYSTEM_MESSAGE>\n[Message] timestamp=2026-12-26T08:00:00Z sender={cls._C1} content=done\n</SYSTEM_MESSAGE>', 'step_index': 159, 'type': 'SYSTEM_MESSAGE'}, {'step_index': 823, 'tool_calls': [{'args': {'TypeName': 'arch-auditor'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': f'{{"conversationId": "{cls._C2}"}}', 'step_index': 824, 'type': 'GENERIC'}]
		return rows + list(extra_rows or ())
	# 2026-12-31
	# "Delegate subagent background task completion to BgTaskRecorder":
	# https://github.com/dmitry-ai/harness/issues/1492
	# @used-by :meth:`T35._run_bg_issue()`
	@staticmethod
	def _bg_issue_rows(t_file: Path) -> list[dict]:
		fin_json = '{"ok": true, "action": "create", "repo": "owner/repo", "number": 49, "html_url": "https://github.com/owner/repo/issues/49", "state": "open", "verified": true}'
		return [{'step_index': 1, 'tool_calls': [{'args': {'CommandLine': 'python "scripts/df_github_issue.py" create --repo owner/repo --title "Fix" --body-file "b.md"'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Tool is running as a background task with task id: sub/task-1', 'step_index': 2, 'type': 'GENERIC'}, {'content': f'<SYSTEM_MESSAGE>\nTask id "sub/task-1" finished with result:\nCommand exited with code 0.\n\nCommand output:\n{fin_json}\n</SYSTEM_MESSAGE>', 'step_index': 3, 'type': 'SYSTEM_MESSAGE'}, {'step_index': 4, 'tool_calls': [{'args': {'Content': 'def t1(): pass\n', 'Path': str(t_file)}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Created file.', 'step_index': 5, 'type': 'GENERIC'}]
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`T35._run_ag_scenario()`
	@staticmethod
	def _builder_rows(wt: Path) -> list[dict]:
		t_file, p_file = (wt / 'tests/1–20/1.py', wt / 'scripts/mod.py')
		return [{'step_index': 1, 'tool_calls': [{'args': {'Content': 'def t1(): pass\n', 'Path': str(t_file)}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Created file.', 'step_index': 2, 'type': 'GENERIC'}, {'step_index': 3, 'tool_calls': [{'args': {'CommandLine': f'pytest "{t_file}" -x'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Command exited with code 1.\nFAILED tests/1–20/1.py::T1::t1\n1 failed in 0.01s', 'step_index': 4, 'type': 'GENERIC'}, {'step_index': 5, 'tool_calls': [{'args': {'Content': 'x = 1\n', 'Path': str(p_file)}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Created file.', 'step_index': 6, 'type': 'GENERIC'}, {'step_index': 7, 'tool_calls': [{'args': {'CommandLine': f'pytest "{t_file}" -x'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Command exited with code 0.\n1 passed in 0.01s', 'step_index': 8, 'type': 'GENERIC'}]
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`T35._run_ag_scenario()`
	@staticmethod
	def _init_wt(root: Path) -> Path:
		wt, git_meta = (root / '\ua616/data/worktrees/wt-981', root / '.git/worktrees/wt-981')
		(wt / 'tests/1–20').mkdir(parents=True)
		(wt / 'scripts').mkdir(parents=True)
		git_meta.mkdir(parents=True)
		(root / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/dmitry-ai/harness.git\n', encoding='utf-8')
		(git_meta / 'commondir').write_text('../..\n', encoding='utf-8')
		(wt / '.git').write_text(f'gitdir: {git_meta.as_posix()}\n', encoding='utf-8')
		(wt / 'tests/1–20/1.py').write_text('x = 1\n', encoding='utf-8')
		(wt / 'tests/1–20/2.py').write_text('x = 2\n', encoding='utf-8')
		return wt
	# 2026-12-26 "Anchor subagent trace events to per-child interaction steps across TurnScanners": https://github.com/dmitry-ai/harness/issues/981
	# @used-by :meth:`T35.t2()`
	# @used-by :meth:`T35.t5()`
	@classmethod
	def _run_ag_scenario(cls, td: str, *, extra_rows: list[dict] | None=None) -> tuple[dict, dict]:
		root = Path(td).resolve()
		wt, brain = (cls._init_wt(root), root / 'brain')
		for cid in (cls._C1, cls._C2):
			log_p = brain / cid / '.system_generated/logs/transcript_full.jsonl'
			log_p.parent.mkdir(parents=True)
			log_p.write_text('{}\n', encoding='utf-8')
		c2_rows = [{'step_index': 1, 'tool_calls': [{'args': {'CommandLine': f'git -C "{wt}" status --short'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Command exited with code 0.', 'step_index': 2, 'type': 'GENERIC'}]
		sc = cls._ag_scanner(root, brain, {cls._C1: cls._builder_rows(wt), cls._C2: c2_rows})
		seg = dfh_init_turn_accumulator(extra={'issue_actions': [], 'issue_first_events': [{'action': 'create', 'kind': 'issue_action', 'number': 1, 'repo': 'dmitry-ai/harness', 'state': 'open', 'step': 100}, {'action': 'close', 'kind': 'issue_action', 'number': 1, 'repo': 'dmitry-ai/harness', 'state': 'closed', 'step': 615}], 'subagent_steps': [156, 823]})
		with patch.object(AgTurnScanner, '_TurnScanner__query_child_summary', return_value=(False, 'self', [])):
			sc._TurnScanner__collect_subagent_bfs(0, cls._ag_segment(extra_rows=extra_rows), seg)
		land_out = f'Command exited with code 0.\n{{"landed": true, "main_repo": "{root.as_posix()}", "test_result": {{"exit_code": 0, "ok": true, "selection_mode": "full_anchor", "summary": "Ran 2 tests in 0.01s\\nOK", "total_tests": 2}}, "test_runs": 1, "valid": true, "worktree": "{wt.as_posix()}"}}'
		land_ev = EventsExtractor.build_command_event(612, f'python harness.py worktree-land "{wt}"', [land_out], cwd=root)
		return (seg, Evaluator([*seg['tdd_events'], land_ev], require_final_full_green=True, project_root=root).evaluate())
	# 2026-12-31
	# "Delegate subagent background task completion to BgTaskRecorder":
	# https://github.com/dmitry-ai/harness/issues/1492
	# @used-by :meth:`T35.t11()`
	# @used-by :meth:`T35.t9()`
	@classmethod
	def _run_bg_issue(cls, td: str, *, raced: bool=False) -> tuple[dict, dict]:
		root = Path(td).resolve()
		repo, brain = (root / 'repo', root / 'brain')
		(repo / '.git').mkdir(parents=True)
		(repo / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/owner/repo.git\n', encoding='utf-8')
		log_p = brain / cls._C1 / '.system_generated/logs/transcript_full.jsonl'
		log_p.parent.mkdir(parents=True)
		log_p.write_text('{}\n', encoding='utf-8')
		rows = cls._bg_issue_rows(repo / 'tests/1–20/1.py')
		c_rows = [rows[0], rows[1], rows[3], rows[4], rows[2]] if raced else rows
		sc = cls._ag_scanner(root, brain, {cls._C1: c_rows})
		seg = dfh_init_turn_accumulator(extra={'issue_actions': [], 'subagent_steps': [156]})
		sc._TurnScanner__collect_subagent_bfs(0, cls._ag_segment(), seg)
		return (seg, issue_first_gate.evaluate_issue_first_events(seg['issue_first_events'], project_root=root))