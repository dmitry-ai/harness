# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Completion.JournalReconciler import JournalReconciler
from Df.Harness.Gate.FreestyleCompletionSpecification import FreestyleCompletionSpecification
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
from Df.Harness.Git.CdpBypassAudit import CdpBypassAudit
from Df.Harness.Hook.FreestyleCapturer import FreestyleCapturer
from Df.Harness.Hook.SegmentDeferralSpecification import SegmentDeferralSpecification
from Df.Harness.Hook.SubagentChecker import SubagentChecker
from Df.Harness.Platform.Antigravity.IncrementalScanPolicy import IncrementalScanPolicy
from Df.Harness.Platform.Antigravity.TurnScanner import TurnScanner
from Df.Harness.lib import completion_core, hook_pre_invocation_ops as _warm_hpi, runtime_cache, turn_routing_ops as _warm_tro
from Df.Harness.lib.clarifications_ops import dfh_build_segment_metadata
from Df.Harness.lib.path_resolve import dfh_load_registry
from agent_tools.platforms import antigravity as ag_adapter
import atexit
import json
import sqlite3
import tempfile
import unittest
_REG = dfh_load_registry()
_WARM = (FreestyleCompletionSpecification, SegmentDeferralSpecification, SubagentChecker, dfh_build_segment_metadata, _warm_hpi, _warm_tro)
_TD = tempfile.TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
# 2027-01-01
# "Accelerate TurnScanner delivery scans via runtime memoization":
# https://github.com/dmitry-ai/harness/issues/1635
# @used-by pytest
class T247(unittest.TestCase):
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		calls: list[int] = []
		cfg = {'platforms': {'ag': {'addons': {'code_dir': str(_TD_ROOT / 'addon')}, 'browser': {'cdp_port': 9222}}}}
		fn = lambda: cfg
		rt = SimpleNamespace(_UNPATCHED_SETTINGS=fn, settings=fn)
		with patch.object(runtime_cache, '_load_default_readonly', side_effect=lambda _m: calls.append(1) or (('k', 1), cfg)):
			with runtime_cache.dfh_runtime_scan_memo():
				r1 = runtime_cache.dfh_cached_addon_roots(None, rt, lambda p: p)
				r1.append(Path('C:/mutated'))
				r2 = runtime_cache.dfh_cached_addon_roots(None, rt, lambda p: p)
				p1 = runtime_cache.dfh_cached_browser_perimeter(None, rt)
				p1['ports'].append(1234)
				p2 = runtime_cache.dfh_cached_browser_perimeter(None, rt)
				self.assertEqual((1, 1, [9222]), (len(calls), len(r2), p2['ports']))
				runtime_cache.dfh_clear_runtime_cache()
				runtime_cache.dfh_cached_browser_perimeter(None, rt)
				self.assertEqual(2, len(calls))
			runtime_cache.dfh_cached_browser_perimeter(None, rt)
		self.assertEqual(3, len(calls))
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		cfg = {'platforms': {'ag': {'addons': {'code_dir': str(_TD_ROOT / 'addon_ok')}, 'browser': {'cdp_port': 9222}}}}
		with patch.object(CommandParser, 'parse_all', side_effect=AssertionError('must not parse non-CDP')), patch('Df.Harness.Git.CdpBypassAudit.dfh_cached_addon_roots', side_effect=AssertionError('must not load addon roots')):
			self.assertEqual([], CdpBypassAudit('git status && echo hello && python -V', config=cfg).detect())
		hits = CdpBypassAudit('curl http://127.0.0.1:9222/json/list', config=cfg).detect()
		self.assertEqual(1, len(hits))
		addon_cmd = f'python "{(_TD_ROOT / "addon_ok/helper.py").as_posix()}" http://127.0.0.1:9222/json/list'
		self.assertEqual([], CdpBypassAudit(addon_cmd, config=cfg).detect())
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		root, tdir, cid = (_TD_ROOT / 't3_proj', _TD_ROOT / 't3_proj/ꘖ/data/turns', '11111111-1111-4111-8111-111111111111')
		tdir.mkdir(parents=True, exist_ok=True)
		self.assertTrue(IncrementalScanPolicy.should_skip_tool_audits(IncrementalScanPolicy.FREESTYLE_SCAN_OPTIONS, None, tdir, cid))
		self.assertTrue(IncrementalScanPolicy.should_skip_tool_audits({'skip_audits_for_prepared': True}, {'exec5_check': {'verified': True}, 'status': 'prepared'}, tdir, cid))
		self.assertFalse(IncrementalScanPolicy.should_skip_tool_audits({'skip_audits_for_prepared': True}, {'status': 'prepared'}, tdir, cid))
		FreestyleOverrideStore.enable(tdir, cid, reason='User /df--freestyle', options={'activated_step': 0, 'trigger_source': 'slash_command'})
		self.assertTrue(IncrementalScanPolicy.should_skip_tool_audits({'skip_audits_for_prepared': True}, {'status': 'open'}, tdir, cid))
		FreestyleOverrideStore.revoke(tdir, cid, reason='User /df--strict', revoked_step=5)
		self.assertFalse(IncrementalScanPolicy.should_skip_tool_audits({'skip_audits_for_prepared': True}, {'status': 'open'}, tdir, cid))
		FreestyleOverrideStore.enable(tdir, cid, reason='Re-enabled', options={'activated_step': 6, 'trigger_source': 'slash_command'})
		self.assertFalse(IncrementalScanPolicy.should_skip_tool_audits({'skip_audits_for_prepared': True}, {'status': 'open'}, tdir, cid))
		seen_fs: list[dict] = []
		with patch.object(completion_core, 'dfh_native_scan', side_effect=lambda *_a, **kw: seen_fs.append(dict((kw.get('ops') or {}).get('scan_options') or {})) or {'turns': []}):
			FreestyleCapturer(root, cid, 0, {'last_planner_text': 'Hi', 'platform': 'antigravity'}).run()
		seen_jr: list[dict] = []
		with patch.object(ag_adapter, 'AntigravityTurnScanner') as m_sc:
			m_sc.return_value.scan.side_effect = lambda **kw: seen_jr.append(dict(kw.get('scan_options') or {})) or {'active_turn_id': None, 'conversation_id': cid, 'platform': 'antigravity', 'primary': True, 'source_file': str(root / 'tx.jsonl'), 'turns': []}
			JournalReconciler(root, cid, platform='antigravity', _ops={'adapter': lambda _p: ag_adapter, 'platform_name': lambda p: p or 'antigravity'})
		self.assertEqual(([{'scan_tool_audits': False}], [{'skip_audits_for_prepared': True}]), (seen_fs, seen_jr))
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		root, be, cid, child_cid = _SEED_T4
		eff_calls, child_reads, memo_states = ([], [], [])
		orig_loads = json.loads
		# @used-by :meth:`T247.t4()`
		def _read_jsonl(path: Path, **_kw):
			memo_states.append(None is not runtime_cache._SCAN_MEMO.get())
			if child_cid in str(path):
				child_reads.append(str(path))
			return [orig_loads(ln) for ln in Path(path).read_text(encoding='utf-8').splitlines() if ln.strip()]
		with patch('Df.Harness.Platform.Antigravity.TurnScanner.dfh_record_normalized_tool_effects', side_effect=lambda *a, **k: eff_calls.append(a[1])), patch('Df.Harness.lib.path_resolve.dfh_load_registry', return_value=_REG):
			out = TurnScanner(root, cid, backend=be, _ops={'read_jsonl_objects': _read_jsonl, 'settings': lambda: {}}).scan(scan_options={'scan_tool_audits': False})
		turn = out['turns'][0]
		self.assertEqual(([], [], [True], None), (eff_calls, child_reads, memo_states, runtime_cache._SCAN_MEMO.get()))
		self.assertEqual(([1], 'Done', 'm1'), (turn['delegation']['tool_steps'], turn['response'], turn['model']))
		self.assertEqual([1635], [a['number'] for a in turn['issue_actions']])
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		cfg = {'platforms': {'ag': {'addons': {'code_dir': 'X'}}}}
		fn = lambda: cfg
		rt = SimpleNamespace(_UNPATCHED_SETTINGS=fn, settings=fn)
		with runtime_cache.dfh_runtime_scan_memo():
			with patch.object(runtime_cache, '_load_default_readonly', return_value=(('k5', 1), cfg)):
				a = runtime_cache.dfh_cached_addon_roots(None, rt, lambda s: str(_TD_ROOT / 'dir_a' / s))
				b = runtime_cache.dfh_cached_addon_roots(None, rt, lambda s: str(_TD_ROOT / 'dir_b' / s))
			stub_roots = runtime_cache.dfh_cached_addon_roots(None, None, lambda s: s)
			stub_perim = runtime_cache.dfh_cached_browser_perimeter(None, SimpleNamespace())
		self.assertEqual(([_TD_ROOT / 'dir_a/X'], [_TD_ROOT / 'dir_b/X']), (a, b))
		self.assertEqual(([], {'active_port_files': [], 'ports': [], 'profile_dirs': []}), (stub_roots, stub_perim))
	# 2027-01-01
	# "Accelerate TurnScanner delivery scans via runtime memoization":
	# https://github.com/dmitry-ai/harness/issues/1635
	# @used-by tests/241–260/247.py
	@staticmethod
	def _seed_ag_issue_turn() -> tuple[Path, Path, str, str]:
		root = _TD_ROOT / 't4_proj'
		be, cid, child = (root / 'be', '22222222-aaaa-4222-8222-222222222222', '88888888-bbbb-4888-8888-888888888888')
		bdir, cdir = (be / 'brain', be / 'conversations')
		for d in (bdir / cid / '.system_generated/logs', bdir / child / '.system_generated/logs', cdir, root / 'ꙮ'):
			d.mkdir(parents=True, exist_ok=True)
		iss_out = json.dumps({'action': 'create', 'html_url': 'https://github.com/dmitry-ai/harness/issues/1635', 'number': 1635, 'ok': True, 'repo': 'dmitry-ai/harness', 'verified': True})
		rows = [{'content': 'do work', 'step_index': 0, 'type': 'USER_INPUT'}, {'model': 'm1', 'step_index': 1, 'tool_calls': [{'args': {'CommandLine': 'python df_github_issue.py create --repo dmitry-ai/harness'}, 'name': 'run_command'}, {'args': {'Prompt': 'sub'}, 'name': 'invoke_subagent'}], 'type': 'PLANNER_RESPONSE'}, {'content': iss_out, 'step_index': 2, 'type': 'GENERIC'}, {'content': json.dumps({'conversationId': child}), 'step_index': 3, 'type': 'GENERIC'}, {'content': 'Done', 'model': 'm1', 'step_index': 4, 'type': 'PLANNER_RESPONSE'}]
		(bdir / cid / '.system_generated/logs/transcript.jsonl').write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		(bdir / child / '.system_generated/logs/transcript.jsonl').write_text(json.dumps({'content': 'child', 'step_index': 0, 'type': 'PLANNER_RESPONSE'}) + '\n', encoding='utf-8')
		with sqlite3.connect(be / 'conversation_summaries.db') as conn:
			conn.execute('PRAGMA synchronous = OFF')
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT, agent_name TEXT, status TEXT, not_fully_idle INTEGER, killed INTEGER, last_user_input_step_index INTEGER)')
			conn.executemany('INSERT INTO conversation_summaries VALUES (?,?,?,?,?,?,?)', [(cid, '', '', 'CASCADE_RUN_STATUS_IDLE', 0, 0, 0), (child, cid, 'research', 'CASCADE_RUN_STATUS_IDLE', 0, 0, 0)])
		with sqlite3.connect(cdir / f'{cid}.db') as conn:
			conn.execute('PRAGMA synchronous = OFF')
			conn.execute('CREATE TABLE steps (idx INTEGER, step_type INTEGER, status INTEGER, step_format INTEGER, step_payload BLOB)')
			conn.executemany('INSERT INTO steps VALUES (?,?,?,?,?)', [(0, 14, 5, 0, b''), (1, 15, 3, 0, b''), (2, 16, 3, 0, b''), (3, 16, 3, 0, b''), (4, 15, 3, 0, b'')])
		return (root, be, cid, child)
_SEED_T4 = T247._seed_ag_issue_turn()