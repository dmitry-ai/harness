# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.IssueCommentChecker import IssueCommentChecker
from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
from Df.Harness.Hook.TracePayloadCompactor import TracePayloadCompactor
from Df.Harness.Hook.WorkspaceContextFacade import WorkspaceContextFacade
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.Runtime.CanaryProbe import CanaryProbe
from Df.Harness.Runtime.CanaryStructuralBudget import CanaryStructuralBudget
from Df.Harness.Runtime.CanaryWorkspaceBuilder import CanaryWorkspaceBuilder
from Df.Harness.lib import canary_audit_runner, canary_release_runner, runtime_snapshot_ops, snapshot_canary_ops
from agent_tools import runtime_snapshot, snapshot_canary, snapshot_latency_canary
import atexit
import io
import json
import sqlite3
import sys
import tempfile
import unittest
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
class T72(unittest.TestCase):
	_WARM = (ActivePolicyProjection, ActiveTurnPointer, GateEnforcementPolicy, StageAdapter, MarkdownSlopGate({'conversationId': '00000000-0000-4000-8000-000000000000', 'cwd': str(Path('.')), 'toolCall': {'args': {'Content': '# H\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n', 'Path': 'a.md'}, 'name': 'write_file'}}).run())
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`T72.t1()`
	# @used-by :meth:`T72.t10()`
	# @used-by :meth:`T72.t5()`
	# @used-by :meth:`T72.t8()`
	@staticmethod
	def _fake_git(calls: list[tuple[str, ...]]):
		# @used-by :meth:`T72._fake_git()`
		def _run(repo: Path, *args: str) -> None:
			calls.append(tuple(args))
			if args and 'init' == args[0]:
				(repo / '.git').mkdir(parents=True, exist_ok=True)
				(repo / '.git/config').write_text('[core]\n\trepositoryformatversion = 0\n', encoding='utf-8')
		return _run
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`T72.t1()`
	# @used-by :meth:`T72.t10()`
	# @used-by :meth:`T72.t11()`
	# @used-by :meth:`T72.t2()`
	# @used-by :meth:`T72.t3()`
	# @used-by :meth:`T72.t4()`
	# @used-by :meth:`T72.t5()`
	# @used-by :meth:`T72.t6()`
	# @used-by :meth:`T72.t7()`
	# @used-by :meth:`T72.t8()`
	# @used-by :meth:`T72.t9()`
	@classmethod
	def _tmp_dir(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		out = Path(cls._td.name).resolve() / name
		out.mkdir(parents=True, exist_ok=True)
		return out
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		base = self._tmp_dir('t1')
		calls: list[tuple[str, ...]] = []
		bdr = CanaryWorkspaceBuilder(base / 'small', git_fn=self._fake_git(calls))
		budget = CanaryStructuralBudget.build_budget_dict()
		spec_s = bdr.build_small_scenario(base / 'stg', budget, committed_files=4)
		sp_file = bdr.write_spec(spec_s, 'small.json')
		self.assertEqual(('small', True, True), (spec_s['mode'], sp_file.is_file(), Path(spec_s['transcript']).is_file()))
		self.assertTrue((Path(spec_s['repo']) / CanaryWorkspaceBuilder.CANARY_TEST_REL).is_file())
		self.assertTrue(any(('init' == c[0] for c in calls)) and any(('commit' == c[0] for c in calls)))
		bdr_l = CanaryWorkspaceBuilder(base / 'large', git_fn=self._fake_git(calls))
		spec_l = bdr_l.build_large_scenario(base / 'stg', budget, runs=1, target_bytes=2000)
		db_p = Path(spec_l['policy_grant']['backend']) / 'conversations' / f"{spec_l['policy_grant']['cid']}.db"
		with sqlite3.connect(db_p) as conn:
			row = conn.execute('SELECT idx, step_type, status FROM steps').fetchone()
		self.assertEqual(('large', (0, 14, 3), True), (spec_l['mode'], row, (Path(spec_l['repo']) / '\ua616/KB/Evidence/GitHub/example__canary/issue-1.json').is_file()))
		self.assertEqual([], IssueCommentChecker('src/m_next.py', spec_l['code_payload']['toolCall']['args']['Content'], baseline_source=None, require_new_symbol_comment=True).check())
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		base = self._tmp_dir('t2')
		bdr = CanaryWorkspaceBuilder(base)
		spec_h = bdr.build_hook_spec_scenario(base / 'stg')
		tstate = Path(spec_h['proj']) / '\ua616/data/turns' / f"{spec_h['turn_key']}.json"
		self.assertEqual(('hook_spec', True, True), (spec_h['mode'], Path(spec_h['log']).is_file(), tstate.is_file()))
		self.assertEqual('open', json.loads(tstate.read_text(encoding='utf-8'))['status'])
		spec_v = bdr.build_release_validation_spec(base / 'stg', base / 'canon', ('check_stop_gate.py',))
		self.assertEqual(('validate_release', ['check_stop_gate.py']), (spec_v['mode'], spec_v['entrypoints']))
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		base = self._tmp_dir('t3')
		stub_sdir = base / 'stub/scripts'
		stub_sdir.mkdir(parents=True)
		self.assertEqual((None, [0]), canary_audit_runner.wire_trace_hooks(stub_sdir))
		real_sdir = base / 'real/scripts'
		(real_sdir / 'Df/Harness/lib').mkdir(parents=True)
		(real_sdir / 'Df/Harness/Hook').mkdir(parents=True)
		(real_sdir / 'Df/Harness/lib/hook_trace_cache.py').write_text('x = 1\n', encoding='utf-8')
		(real_sdir / 'Df/Harness/Hook/TracePayloadCompactor.py').write_text('x = 1\n', encoding='utf-8')
		with self.assertRaises(ImportError):
			canary_audit_runner.wire_trace_hooks(real_sdir, import_fn=lambda name: (_ for _ in ()).throw(ImportError(name)))
		class _FakeComp:
			# @used-by :meth:`T72.t3()`
			@classmethod
			def compact_tool_calls(cls, rows):
				return rows
		fake_mods = {'Df.Harness.Hook.TracePayloadCompactor': SimpleNamespace(TracePayloadCompactor=_FakeComp), 'Df.Harness.lib.hook_trace_cache': SimpleNamespace(dfh_clear_in_process_trace_cache=lambda: None)}
		clear_fn, comp_ctr = canary_audit_runner.wire_trace_hooks(real_sdir, import_fn=fake_mods.__getitem__)
		_FakeComp.compact_tool_calls([1])
		self.assertEqual((True, [1]), (callable(clear_fn), comp_ctr))
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		base = self._tmp_dir('t4')
		tx = base / 'transcript_full.jsonl'
		tx.write_text('{}\n', encoding='utf-8')
		idx_f = base / 'abc-trace-index.json'
		hooks: list = []
		st = canary_audit_runner.install_canary_audit(tx, add_audit_hook=hooks.append)
		cleared, comp_ctr = ([0], [0])
		# @used-by :meth:`T72.t4()`
		def _step() -> dict:
			idx_f.write_text('{"n":1}', encoding='utf-8')
			hooks[0]('open', (str(tx), 'r', 0))
			hooks[0]('open', (str(idx_f), 'w', 0))
			hooks[0]('os.replace', (str(idx_f), str(idx_f)))
			hooks[0]('subprocess.Popen', ())
			comp_ctr[0] += 1
			return {'decision': 'allow'}
		m, out = canary_audit_runner.measure_step(st, (base,), _step, (lambda: cleared.__setitem__(0, cleared[0] + 1), comp_ctr))
		self.assertEqual((1, 1, 1, 7, 1, 'allow'), (cleared[0], m['tx_opens'], m['subprocesses'], m['index_bytes_written'], m['compactor_rescans'], out['decision']))
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		base = self._tmp_dir('t5')
		bdr = CanaryWorkspaceBuilder(base / 'w', git_fn=self._fake_git([]))
		spec = bdr.build_large_scenario(Path(__file__).resolve().parents[2], CanaryStructuralBudget.build_budget_dict(), runs=1, target_bytes=200)
		hooks: list = []
		eval_md = lambda p: MarkdownSlopGate(p).run() if str(p['toolCall']['args'].get('Path', '')).endswith('.md') else {'decision': 'allow'}
		with patch.object(TracePayloadCompactor, 'compact_tool_calls', TracePayloadCompactor.compact_tool_calls), patch('Df.Harness.lib.hook_runtime_ops.dfh_read_last_user_segment', side_effect=AssertionError('transcript read during deny lease lookup')):
			res = canary_audit_runner.run_large_spec(spec, eval_fn=eval_md, add_audit_hook=hooks.append)
		self.assertEqual((0, 0, True, True), (res['table_md_opens'], res['scratch_opens'], res['table_deny_verified'], res['table_allow_verified']))
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		base = self._tmp_dir('t6')
		stg = base / 'stg'
		(stg / 'scripts').mkdir(parents=True)
		(stg / 'scripts/ok_ep.py').write_text('VALUE = 1\n', encoding='utf-8')
		with patch.object(sys, 'path', list(sys.path)):
			ok = canary_release_runner.validate_release({'canonical_primary': str(base / 'canon'), 'entrypoints': ['ok_ep.py'], 'staging': str(stg)})
			self.assertEqual([], ok)
			miss = canary_release_runner.validate_release({'canonical_primary': str(base / 'canon'), 'entrypoints': ['missing_ep.py'], 'staging': str(stg)})
			self.assertTrue(any(('missing entrypoint: missing_ep.py' in e for e in miss)))
			(stg / 'scripts/agent_tools').mkdir(parents=True)
			(stg / 'scripts/agent_tools/path_registry.py').write_text(f"from pathlib import Path\n_CODE_ANCHOR = Path({str(base / 'wrong')!r})\n", encoding='utf-8')
			bad_anc = canary_release_runner.validate_release({'canonical_primary': str(base / 'canon'), 'entrypoints': ['ok_ep.py'], 'staging': str(stg)})
		self.assertTrue(any(('anchor mismatch' in e for e in bad_anc)))
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		base = self._tmp_dir('t7')
		seen: list[list[str]] = []
		fake_ok = lambda cmd, **_kw: (seen.append(list(cmd)) or SimpleNamespace(returncode=0, stdout=json.dumps({'cold_code_opens': 0, 'compactor_rescans': 0, 'errors': [], 'hook_modules': {}, 'index_bytes_written': 0, 'scratch_opens': 0, 'subprocesses': 0}), stderr=''))
		with patch.object(CanaryWorkspaceBuilder, 'build_small_scenario', return_value={'mode': 'small'}), patch.object(CanaryWorkspaceBuilder, 'build_large_scenario', return_value={'mode': 'large'}), patch.object(CanaryWorkspaceBuilder, 'build_hook_spec_scenario', return_value={'mode': 'hook_spec'}), patch('Df.Harness.Runtime.CanaryProbe.subprocess.run', side_effect=fake_ok), patch('Df.Harness.lib.snapshot_canary_ops.subprocess.run', side_effect=fake_ok), patch('Df.Harness.lib.runtime_snapshot_ops.subprocess.run', side_effect=fake_ok):
			self.assertTrue(CanaryProbe(base, large_canary_fn=lambda _p: (True, ''), spec_canary_fn=lambda _p: (True, '')).run()[0])
			self.assertTrue(snapshot_canary_ops.dfh_run_large_transcript_latency_canary(base)[0])
			self.assertTrue(snapshot_canary_ops.dfh_run_hook_spec_canary(base)[0])
			self.assertTrue(runtime_snapshot_ops.dfh_validate_staged_release(base, base, ('a.py',), run_canary=False)[0])
		self.assertEqual(4, len(seen))
		self.assertTrue(all(('-I' in c and '-c' not in c and Path(c[2]).is_file() for c in seen)))
		self.assertFalse(any((hasattr(m, a) for m, a in ((snapshot_canary, '_CANARY_PROBE'), (snapshot_latency_canary, '_LARGE_CANARY_PROBE'), (runtime_snapshot, '_VALIDATION_PROBE')))))
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		base = self._tmp_dir('t8')
		bdr = CanaryWorkspaceBuilder(base / 'w', git_fn=self._fake_git([]))
		spec = bdr.build_large_scenario(Path(__file__).resolve().parents[2], CanaryStructuralBudget.build_budget_dict(), runs=1, target_bytes=200)
		hooks: list = []
		with patch.object(TracePayloadCompactor, 'compact_tool_calls', TracePayloadCompactor.compact_tool_calls):
			with self.assertRaises(RuntimeError):
				canary_audit_runner.run_large_spec(spec, eval_fn=lambda _p: {'decision': 'allow'}, add_audit_hook=hooks.append)
			with self.assertRaises(RuntimeError):
				canary_audit_runner.run_large_spec(spec, eval_fn=lambda _p: {'decision': 'deny'}, add_audit_hook=hooks.append)
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		base = self._tmp_dir('t9')
		with patch.object(CanaryWorkspaceBuilder, 'build_small_scenario', side_effect=OSError('git missing')):
			ok_s, msg_s = CanaryProbe(base, large_canary_fn=lambda _p: (True, ''), spec_canary_fn=lambda _p: (True, '')).run()
		with patch.object(CanaryWorkspaceBuilder, 'build_large_scenario', side_effect=OSError('git missing')):
			ok_l, msg_l = snapshot_canary_ops.dfh_run_large_transcript_latency_canary(base)
		self.assertEqual((False, False), (ok_s, ok_l))
		self.assertTrue('git missing' in msg_s and 'git missing' in msg_l)
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		base = self._tmp_dir('t10')
		with patch.object(WorkspaceContextFacade, 'resolve_hook_context', return_value=None):
			self.assertIsNone(GateEnforcementPolicy.resolve_pre_tool_turn_binding({'cwd': str(base)}, settings_fn=lambda: {}))
		stg = base / 'stg'
		(stg / 'scripts').mkdir(parents=True)
		(stg / 'scripts/check_rules_and_server_gate.py').write_text("def _evaluate_payload(p):\n\treturn {'decision': 'allow'}\n", encoding='utf-8')
		bdr = CanaryWorkspaceBuilder(base / 'w', git_fn=self._fake_git([]))
		spec_f = bdr.write_spec(bdr.build_small_scenario(stg, CanaryStructuralBudget.build_budget_dict(), committed_files=2), 'sm.json')
		buf, hooks = (io.StringIO(), [])
		with patch.object(sys, 'path', list(sys.path)), patch.object(canary_audit_runner, 'install_canary_audit', return_value={'active': False, 'appended': set(), 'overwritten': set(), 'replace_bytes': 0, 'replaced': set(), 'subprocesses': 0, 'tx_opens': 0}), redirect_stdout(buf):
			rc = canary_audit_runner.main([str(spec_f)])
		self.assertEqual((0, 0), (rc, json.loads(buf.getvalue())['scratch_opens']))
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		base = self._tmp_dir('t11')
		stg = base / 'stg'
		for rel in ('scripts/check_stop_gate.py', 'scripts/Df/Harness/Upwork/GlobalCustomizationManager.py', 'scripts/Df/Harness/lib/hook_pre_invocation_ops.py', 'scripts/Df/Harness/Hook/PreInvocationGate.py'):
			fp = stg / rel
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text('X = 1\n', encoding='utf-8')
		bdr = CanaryWorkspaceBuilder(base / 'w')
		spec_h = bdr.write_spec(bdr.build_hook_spec_scenario(stg), 'hs.json')
		spec_v = bdr.write_spec(bdr.build_release_validation_spec(stg, base / 'canon', ('check_stop_gate.py',)), 'vr.json')
		fake_mods = {'Df.Harness.Gate.NestedWorkspaceCanarySpecification': SimpleNamespace(NestedWorkspaceCanarySpecification=SimpleNamespace(evaluate_result=lambda _r: [], run_probe=lambda _s: {'returncode': 0})), 'Df.Harness.Upwork.GlobalCustomizationManager': SimpleNamespace(GlobalCustomizationManager=SimpleNamespace(canonical_global_hooks=lambda _s: {})), 'Df.Harness.lib.hook_pre_invocation_ops': SimpleNamespace(dfh_format_turn_begin_message=lambda *_a, **_k: 'ok')}
		fake_proc = SimpleNamespace(returncode=0, stderr='import time: 10 | 20 | json\n', stdout='{}')
		buf = io.StringIO()
		with patch.object(sys, 'path', list(sys.path)), patch('Df.Harness.lib.canary_release_runner.subprocess.run', return_value=fake_proc), patch('Df.Harness.lib.canary_release_runner.importlib.import_module', side_effect=fake_mods.__getitem__), redirect_stdout(buf):
			rc_h = canary_release_runner.main([str(spec_h)])
			rc_v = canary_release_runner.main([str(spec_v)])
		rep = json.loads(buf.getvalue())
		self.assertEqual((0, 0, ['json'], 'ok'), (rc_h, rc_v, rep['hook_modules']['check_stop_gate.py'], rep['turn_begin_message']))
