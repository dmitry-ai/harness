# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.FreestyleOverrideCli import FreestyleOverrideCli
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
import atexit
import os
import shutil
import tempfile
import unittest
# 2026-12-31
# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
# https://github.com/dmitry-ai/harness/issues/1474
class T206(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t205_')).resolve()
	_WT = Path(__file__).resolve().parents[2]
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		from Df.Harness.Gate.FreestylePyAstScanner import FreestylePyAstScanner
		base, tdir, cid = self._seed('t1', '11111111-2050-4111-8111-111111111111')
		self.assertTrue(FreestylePyAstScanner.check_py_ast("from pathlib import Path; Path('x.py').write_text('a')", (base, base, True)))
		self.assertFalse(FreestylePyAstScanner.check_py_ast('import ast; print(len(ast.parse("x=1").body))', (base, base, True)))
		self.assertTrue(FreestylePyAstScanner.py_invokes_freestyle_enable('FreestyleOverrideStore.enable(d, c)'))
		self.assertTrue({'browser_mcp', 'cdp_bypass', 'journal_write'} <= GateEnforcementPolicy.FREESTYLE_PRESERVED_PRE_TOOL_MODULES)
		FreestyleOverrideStore.enable(tdir, cid, reason='research', options={'trigger_source': 'slash_command'})
		pay = {'conversationId': cid, 'cwd': str(base)}
		with patch.object(PreToolRegistry, 'discover', side_effect=AssertionError('discover must be skipped')):
			self.assertEqual('allow', PreToolRegistry().run('run_command', {'CommandLine': 'cat ꙮ/≺/1–20/1.md'}, pay, record_stall=False)['decision'])
			self.assertEqual('deny', PreToolRegistry().run('run_command', {'CommandLine': 'curl http://127.0.0.1:9222/json/list'}, pay, record_stall=False)['decision'])
			self.assertEqual('deny', PreToolRegistry().run('run_command', {'CommandLine': 'python harness.py freestyle-enable . --reason x'}, pay, record_stall=False)['decision'])
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		base, tdir, cid = self._seed('t2', '22222222-2050-4222-8222-222222222222')
		EmergencyOverrideStore.enable(tdir, cid, reason='outage', options={'trigger_source': 'agent_cli'})
		pay = {'conversationId': cid, 'cwd': str(base)}
		self.assertEqual('emergency', FreestyleReadOnlyGuard.classify_payload(pay))
		with patch.object(PreToolRegistry, 'discover', side_effect=AssertionError('discover must be skipped')):
			self.assertEqual('allow', PreToolRegistry().run('run_command', {'CommandLine': 'git status'}, pay, record_stall=False)['decision'])
			self.assertEqual('deny', PreToolRegistry().run('run_command', {'CommandLine': 'curl http://127.0.0.1:9222/json/list'}, pay, record_stall=False)['decision'])
			# 2027-01-01
			# "Record PRETOOL-MUTATION-BYPASS only on mutating Emergency tool calls in FreestyleReadOnlyGuard":
			# https://github.com/dmitry-ai/harness/issues/1642
			# RATCHET-OK: Issue #1642 replaces blanket EMERGENCY-FAST-PATH on read-only calls with PRETOOL-MUTATION-BYPASS strictly on mutating calls
			self.assertEqual([], (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('bypassed_gates'))
			self.assertEqual('allow', PreToolRegistry().run('write_file', {'Content': 'x=1\n', 'Path': str(base / 'a.py')}, pay, record_stall=False)['decision'])
		gates = (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('bypassed_gates') or ()
		self.assertEqual(['PRETOOL-MUTATION-BYPASS'], list(gates))
		with patch.object(EmergencyOverrideStore, 'record_bypassed_for_payload', side_effect=AssertionError('must not re-record')):
			self.assertEqual('allow', PreToolRegistry().run('run_command', {'CommandLine': 'git commit -m ok'}, pay, record_stall=False)['decision'])
		res_c = '22222222-2050-4222-8222-222222222288'
		ActiveTurnPointer.write(tdir, res_c, {'agent': 'research', 'canon_root': str(base), 'conversation_id': res_c, 'parent_cid': cid, 'role': 'child', 'turns_dir': str(tdir)})
		self.assertEqual('strict', FreestyleReadOnlyGuard.classify_payload({'conversationId': res_c, 'cwd': str(base)}))
		strat = '22222222-2050-4222-8222-222222222299'
		ActiveTurnPointer.write(tdir, strat, {'agent': 'arch-strategist', 'canon_root': str(base), 'conversation_id': strat, 'parent_cid': cid, 'role': 'child', 'turns_dir': str(tdir)})
		self.assertEqual('intrinsic_freestyle', FreestyleReadOnlyGuard.classify_payload({'conversationId': strat, 'cwd': str(base)}))
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		ok_cmds = (
			'python harness.py emergency-enable C:/proj --reason "Site 503" 2>&1',
			'python harness.py emergency-status C:/proj && python harness.py emergency-disable C:/proj --reason "Fixed"',
			'python harness.py emergency-status C:/proj; python harness.py emergency-enable C:/proj --reason "Outage" 2>&1',
		)
		for cmd in ok_cmds:
			self.assertTrue(EmergencyOverrideStore.is_clean_emergency_cli(cmd), cmd)
		bad_cmds = (
			'python harness.py emergency-status C:/proj && rm -rf /',
			'python harness.py emergency-enable C:/proj --reason ok 2>&1 > evil.txt',
			'python harness.py emergency-status C:/proj || python harness.py doctor',
			'python harness.py emergency-status C:/proj | cat',
		)
		for cmd in bad_cmds:
			self.assertFalse(EmergencyOverrideStore.is_clean_emergency_cli(cmd), cmd)
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		base, _, cid = self._seed('t4', '66666666-2050-4666-8666-666666666666')
		clean_env = dict.fromkeys(FreestyleOverrideCli.AGENT_ENV_KEYS, '')
		with patch.dict(os.environ, {**clean_env, 'HARNESS_AGENT_GIT': '1'}, clear=False), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid):
			res_env = FreestyleOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=base, reason='Agent attempt'))
		self.assertFalse(res_env['valid'] or res_env['enabled'])
		with patch.dict(os.environ, clean_env, clear=False), patch.object(FreestyleOverrideCli, '_is_user_tty', return_value=False), patch.object(TurnScopeResolver, 'resolve_primary_cid', return_value=cid), patch('Df.Harness.Git.AgentContextDetector.AgentContextDetector.detect', return_value=True):
			res_proc = FreestyleOverrideCli.exec_enable(SimpleNamespace(backend=None, conversation=cid, project=base, reason='Agent no-turn attempt'))
		self.assertFalse(res_proc['valid'] or res_proc['enabled'])
	# 2026-12-31
	# "Short-circuit workflow CLI gates in O(1) for freestyle and emergency sessions":
	# https://github.com/dmitry-ai/harness/issues/1474
	# @used-by :meth:`T206.t1()`
	# @used-by :meth:`T206.t2()`
	# @used-by :meth:`T206.t4()`
	@classmethod
	def _seed(cls, name: str, cid: str) -> tuple[Path, Path, str]:
		base = cls._TMP / name
		tdir = base / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		ActiveTurnPointer.write(tdir, cid, {'canon_root': str(base), 'conversation_id': cid, 'role': 'primary', 'turns_dir': str(tdir)})
		return (base, tdir, cid)
if '__main__' == __name__:
	unittest.main()