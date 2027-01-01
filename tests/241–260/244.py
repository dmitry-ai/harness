# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Completion.JournalReconciler import JournalReconciler
from Df.Harness.Hook.SegmentDeferralSpecification import SegmentDeferralSpecification
from Df.Harness.Hook.SubagentChecker import SubagentChecker
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.Platform.Antigravity.TurnArtifactAdapter import TurnArtifactAdapter
from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
from Df.Harness.lib.clarifications_ops import dfh_build_segment_metadata
from Df.Harness.lib.completion_core import dfh_native_scan
from Df.Harness.lib.journal_core import dfh_state_dir
from Df.Harness.lib.journal_reservations import dfh_reserve_turn_steps
from Df.Harness.lib.journal_sync_ops import dfh_reconcile_foreign_open_reservations, dfh_run_all_open_sweep
from Df.Harness.lib.path_resolve import dfh_load_registry
from agent_tools.platforms import antigravity as ag_adapter
import atexit
import importlib
import json
import sqlite3
import tempfile
import unittest
_REG = dfh_load_registry()
_WARM = (SegmentDeferralSpecification, SubagentChecker, dfh_build_segment_metadata, tuple((importlib.import_module(m) for m in ('Df.Harness.lib.hook_pre_invocation_ops', 'Df.Harness.lib.turn_routing_ops', 'agent_tools.issue_first_gate'))))
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
# 2027-01-01
# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
# https://github.com/dmitry-ai/harness/issues/1617
# @used-by pytest
class T244(unittest.TestCase):
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		from Df.Harness.Platform.Antigravity.IncrementalScanPolicy import IncrementalScanPolicy
		tdir = _TD_ROOT / 't1_turns'
		tdir.mkdir(parents=True, exist_ok=True)
		cid_a, cid_b = ('11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222')
		for tk, st in (('ka1', 42), ('ka2', 15), ('kb1', 5)):
			(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cid_b if 'kb1' == tk else cid_a, 'native_start_step': st}), encoding='utf-8')
		ordered = [('ka1', {'conversation_id': cid_a}), ('ka2', {'conversation_id': cid_a}), ('kb1', {'conversation_id': cid_b})]
		self.assertEqual(15, IncrementalScanPolicy.resolve_foreign_from_step(tdir, ordered, cid_a, T244._read_json))
		(tdir / 'ka3.json').write_text(json.dumps({'conversation_id': cid_a}), encoding='utf-8')
		self.assertEqual(0, IncrementalScanPolicy.resolve_foreign_from_step(tdir, [*ordered, ('ka3', {'conversation_id': cid_a})], cid_a, T244._read_json))
		self.assertTrue(IncrementalScanPolicy.should_skip_delivered(15, 0, 15, {'journal_entry': ('g', 1), 'pending_start': None}))
		self.assertFalse(IncrementalScanPolicy.should_skip_delivered(0, 0, 15, {'journal_entry': ('g', 1), 'pending_start': None}))
		self.assertFalse(IncrementalScanPolicy.should_skip_delivered(15, 0, 15, {'journal_entry': None, 'pending_start': None}))
		self.assertFalse(IncrementalScanPolicy.should_skip_delivered(15, 0, 15, {'journal_entry': ('g', 1), 'pending_start': 0}))
		self.assertFalse(IncrementalScanPolicy.should_skip_delivered(15, 15, None, {'journal_entry': ('g', 1), 'pending_start': None}))
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		root, be, cid, child_cid = _SEED_T2
		seen_steps: list[int] = []
		seen_children: list[str] = []
		# @used-by :meth:`T244.t2()`
		def _rec_eff(*args, **_kw):
			seen_steps.append(args[1])
			if 'invoke_subagent' == args[2]:
				args[5]['subagent_steps'].append(args[1])
			return None
		orig_read = json.loads
		# @used-by :meth:`T244.t2()`
		def _read_jsonl(path: Path, **_kw):
			if child_cid in str(path):
				seen_children.append(str(path))
			return [orig_read(ln) for ln in Path(path).read_text(encoding='utf-8').splitlines() if ln.strip()]
		with patch('Df.Harness.Platform.Antigravity.TurnScanner.dfh_record_normalized_tool_effects', side_effect=_rec_eff), patch('Df.Harness.lib.path_resolve.dfh_load_registry', return_value=_REG):
			sc = TurnScanner(root, cid, backend=be, _ops={'read_jsonl_objects': _read_jsonl, 'settings': lambda: {}})
			out = sc.scan(scan_options={'min_start_step': 10})
		self.assertEqual([11], seen_steps)
		self.assertEqual([], seen_children)
		self.assertEqual(2, len(out['turns']))
		self.assertEqual([], out['turns'][0].get('turn_artifacts'))
		with patch('Df.Harness.Platform.Antigravity.TurnScanner.dfh_record_normalized_tool_effects', side_effect=_rec_eff), patch('Df.Harness.lib.path_resolve.dfh_load_registry', return_value=_REG):
			TurnScanner(root, cid, backend=be, _ops={'read_jsonl_objects': _read_jsonl, 'settings': lambda: {}}).scan()
		self.assertIn(1, seen_steps)
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		cid = '33333333-3333-4333-8333-333333333333'
		rows = [{'step_index': 2, 'tool_calls': [{'args': {'ArtifactMetadata': {'UserFacing': True}, 'Content': 'Plan A', 'Path': f'C:/x/brain/{cid}/implementation_plan.md'}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'step_index': 12, 'tool_calls': [{'args': {'ArtifactMetadata': {'UserFacing': True}, 'Content': 'Plan B', 'Path': f'C:/x/brain/{cid}/walkthrough.md'}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}]
		turns_b = [{'final_step': 5, 'response': 'Done A', 'start_step': 0}, {'final_step': 15, 'response': 'Done B', 'start_step': 10}]
		TurnArtifactAdapter.attach_turns_bounded(turns_b, rows, {'brain_dir': None, 'conversation_id': cid, 'skipped_starts': frozenset({0})})
		self.assertEqual([], turns_b[0]['turn_artifacts'])
		self.assertEqual(['walkthrough.md'], [a['artifact_id'] for a in turns_b[1]['turn_artifacts']])
		turns_f = [{'final_step': 5, 'response': 'Done A', 'start_step': 0}, {'final_step': 15, 'response': 'Done B', 'start_step': 10}]
		TurnArtifactAdapter.attach_turns_bounded(turns_f, rows, {'brain_dir': None, 'conversation_id': cid, 'skipped_starts': frozenset()})
		self.assertEqual(['implementation_plan.md'], [a['artifact_id'] for a in turns_f[0]['turn_artifacts']])
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		from Df.Harness.Platform.Antigravity.IncrementalScanPolicy import IncrementalScanPolicy
		root = _TD_ROOT / 't4_proj'
		tdir, jdir = (root / 'ꘖ/data/turns', root / 'ꙮ')
		tdir.mkdir(parents=True, exist_ok=True)
		jdir.mkdir(parents=True, exist_ok=True)
		cid_f, cid_c = ('44444444-4444-4444-8444-444444444444', '55555555-5555-4555-8555-555555555555')
		(tdir / 'kf1.json').write_text(json.dumps({'conversation_id': cid_f, 'journal': str(jdir), 'key': 'kf1', 'native_start_step': 20, 'platform': 'antigravity', 'status': 'open', 'updated_at': '2027-01-01T00:00:00+00:00'}), encoding='utf-8')
		dfh_reserve_turn_steps(jdir, 'kf1', cid_f, [f'{cid_f}-20'])
		seen_from, seen_hints = ([], [])
		# @used-by :meth:`T244.t4()`
		def _fake_sync(_r, _c, **kw):
			seen_from.append(kw.get('from_step'))
			seen_hints.append(IncrementalScanPolicy.reconciler_scan_options(int(kw.get('from_step') or 0)))
			return {'turns': [{'turn_key': 'kf1'}], 'valid': True}
		with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_IDLE_HAS_COMPLETED):
			dfh_reconcile_foreign_open_reservations(root, cid_c, journal_directory=jdir, folder_fn=lambda _r: tdir, dir_fn=lambda _r, _j: jdir, read_fn=T244._read_json, sync_fn=_fake_sync)
			dfh_run_all_open_sweep(root, jdir, jdir, adopt_conflict=False, from_step=0, folder_fn=lambda _r: tdir, read_fn=T244._read_json, sync_fn=_fake_sync)
		self.assertEqual(([0, 0], [{'min_start_step': 20}, {}]), (seen_from, seen_hints))
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		from Df.Harness.Platform.Antigravity.IncrementalScanPolicy import IncrementalScanPolicy
		root, cid_f, seen_opts = (_TD_ROOT / 't5_proj', '44444444-4444-4444-8444-444444444444', [])
		with patch.object(ag_adapter, 'AntigravityTurnScanner') as m_sc:
			m_sc.return_value.scan.side_effect = lambda **kw: seen_opts.append(dict(kw.get('scan_options') or {})) or {'active_turn_id': None, 'conversation_id': cid_f, 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': [{'aborted': False, 'completed': True, 'owned': True, 'requests': [], 'start_step': 20}]}
			with IncrementalScanPolicy.foreign_scan_scope(20):
				JournalReconciler(root, cid_f, platform='antigravity', from_step=0, _ops={'adapter': lambda _p: ag_adapter, 'platform_name': lambda p: p or 'antigravity'})
			dfh_native_scan(root, cid_f, platform='antigravity', ops={'adapter': lambda _p: ag_adapter, 'platform_name': lambda p: p or 'antigravity', 'scan_options': {'min_start_step': 7}})
		# 2027-01-01
		# "Accelerate TurnScanner delivery scans via runtime memoization":
		# https://github.com/dmitry-ai/harness/issues/1635
		self.assertEqual([{'min_start_step': 20, 'skip_audits_for_prepared': True}, {'min_start_step': 7}], seen_opts)
		merged = {'requests': [{'id': f'{cid_f}-0', 'native_step': 0}, {'id': f'{cid_f}-20', 'native_step': 20}], 'start_step': 0}
		self.assertTrue(IncrementalScanPolicy.turn_meets_from_step(merged, 20))
		self.assertFalse(IncrementalScanPolicy.turn_meets_from_step({'requests': [{'id': f'{cid_f}-0', 'native_step': 0}], 'start_step': 0}, 20))
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :meth:`T244.t1()`
	# @used-by :meth:`T244.t4()`
	@staticmethod
	def _read_json(path: Path) -> dict:
		return json.loads(path.read_text(encoding='utf-8'))
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by tests/241–260/244.py
	@staticmethod
	def _seed_ag_two_turns(tag: str) -> tuple[Path, Path, str, str]:
		root = _TD_ROOT / f'{tag}_proj'
		be, cid, child = (root / 'be', '11111111-aaaa-4111-8111-111111111111', '99999999-bbbb-4999-8999-999999999999')
		bdir, cdir, gdir = (be / 'brain', be / 'conversations', dfh_state_dir(root / 'ꙮ') / 'answer-groups')
		for d in (bdir / cid / '.system_generated/logs', bdir / child / '.system_generated/logs', cdir, gdir, root / 'ꙮ/≻/1–20', root / 'ꙮ/≺/1–20'):
			d.mkdir(parents=True, exist_ok=True)
		(root / 'ꙮ/≻/1–20/1.md').write_text('req0', encoding='utf-8')
		(root / 'ꙮ/≺/1–20/1.md').write_text('Done 0', encoding='utf-8')
		(gdir / 'g1.json').write_text(json.dumps({'request_ids': [f'{cid}-0'], 'status': 'complete', 'steps': [1]}), encoding='utf-8')
		rows = [{'content': 'req0', 'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 1, 'tool_calls': [{'args': {'CommandLine': 'echo hi'}, 'name': 'run_command'}, {'args': {'Prompt': 'sub'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': json.dumps({'conversationId': child}), 'step_index': 2, 'type': 'GENERIC'}, {'content': 'Done 0', 'step_index': 3, 'type': 'PLANNER_RESPONSE'}, {'content': 'req10', 'step_index': 10, 'type': 'USER_INPUT'}, {'step_index': 11, 'tool_calls': [{'args': {'Prompt': 's2'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Done 10', 'step_index': 12, 'type': 'PLANNER_RESPONSE'}]
		(bdir / cid / '.system_generated/logs/transcript.jsonl').write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		(bdir / child / '.system_generated/logs/transcript.jsonl').write_text(json.dumps({'content': 'child', 'step_index': 0, 'type': 'PLANNER_RESPONSE'}) + '\n', encoding='utf-8')
		T244._seed_ag_dbs(be, cdir, cid, child)
		return (root, be, cid, child)
	# 2027-01-01
	# "Bound Antigravity TurnScanner foreign sync via IncrementalScanPolicy":
	# https://github.com/dmitry-ai/harness/issues/1617
	# @used-by :meth:`T244._seed_ag_two_turns()`
	@staticmethod
	def _seed_ag_dbs(be: Path, cdir: Path, cid: str, child: str) -> None:
		with sqlite3.connect(be / 'conversation_summaries.db') as conn:
			conn.execute('PRAGMA synchronous = OFF')
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER)')
			conn.executemany('INSERT INTO conversation_summaries VALUES (?,?,?,?,?,?,?)', [(cid, '', '', 'CASCADE_RUN_STATUS_IDLE', 0, 0, 10), (child, cid, 'research', 'CASCADE_RUN_STATUS_IDLE', 0, 0, 0)])
		with sqlite3.connect(cdir / f'{cid}.db') as conn:
			conn.execute('PRAGMA synchronous = OFF')
			conn.execute('CREATE TABLE steps (idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
			conn.executemany('INSERT INTO steps VALUES (?,?,?,?,?)', [(0, 14, 5, 0, b''), (1, 15, 3, 0, b''), (2, 16, 3, 0, b''), (3, 15, 3, 0, b''), (10, 14, 5, 0, b''), (11, 15, 3, 0, b''), (12, 15, 3, 0, b'')])
_SEED_T2 = T244._seed_ag_two_turns('t2')
