# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.PreToolDecisionComposer import PreToolDecisionComposer
from Df.Harness.Gate.PreToolPostAllowRecorder import PreToolPostAllowRecorder
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
from Df.Harness.Gate.TddPreToolGate import TddPreToolGate
from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
from Df.Harness.Hook.RulesServerGate import RulesServerGate
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.CommandInspector import CommandInspector
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.Tdd.MechanicalExemption import MechanicalExemption
from Df.Harness.Tdd.RatchetGuard import RatchetGuard
from Df.Harness.Tdd.ServiceExempt import ServiceExempt
from Df.Harness.Tdd.TddCheckpointProjection import TddCheckpointProjection
from agent_tools import failfast_gate, path_registry
from agent_tools.gates import tdd as tdd_gate
import atexit
import json
import shutil
import tempfile
import unittest
# 2026-12-31
# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
# https://github.com/dmitry-ai/harness/issues/1528
class T220(unittest.TestCase):
	_CID = '11111111-2222-4333-8444-555555555220'
	_ONLY_GATE = [g for g in PreToolRegistry.discover(tool_name='run_command') if 'agent_tools.gates.tdd' == g['module']]
	_TMP = Path(tempfile.mkdtemp(prefix='df_t220_')).resolve()
	_WARM = (AspectCatalog.default_registry(), CodeClassifier, CommandInspector, CommandParser, Enforcement, GateEnforcementPolicy, MechanicalExemption, PreToolDecisionComposer, PreToolPostAllowRecorder, RatchetGuard, RulesServerGate({'cwd': str(_TMP), 'toolCall': {'args': {'CommandLine': 'echo warm'}, 'name': 'run_command'}}).run(), ServiceExempt, StageAdapter, StallCircuitGate, TddCheckpointProjection, TddPreToolGate().check('run_command', {'CommandLine': 'echo x > a.py'}, {'cwd': str(_TMP)}), TranscriptSpanReader, TurnTelemetryRecorder, UnresolvedActionLedger, path_registry.load_registry())
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		exp_tools = ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'})
		self.assertEqual(exp_tools, TddPreToolGate.TOOLS)
		self.assertEqual(exp_tools, tdd_gate.TOOLS)
		proj, repo, tp, bind = self._seed('t1')
		gate = TddPreToolGate()
		pay_repo = {'conversationId': self._CID, 'cwd': str(repo), 'transcriptPath': str(tp)}
		cases = (('run_command', {'CommandLine': 'echo x > app.py'}, pay_repo), ('bash', {'command': 'echo x > app.py'}, pay_repo), ('exec', {'cmd': 'echo x > app.py'}, pay_repo), ('shell', {'cmd': 'echo x > app.py'}, pay_repo), ('exec_command', {'cmd': 'echo x > app.py', 'workdir': 'repo'}, {'conversationId': self._CID, 'cwd': str(proj), 'transcriptPath': str(tp)}), ('exec_command', {'Cwd': str(repo), 'cmd': 'echo x > app.py'}, {'conversationId': self._CID, 'cwd': str(proj), 'transcriptPath': str(tp)}))
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			for tool, args, pay in cases:
				res = gate.check(tool, args, pay)
				self.assertIsInstance(res, dict, tool)
				self.assertEqual(('allow', TddPreToolGate.NAME), (res['decision'], res['advisory']['rule_id']), tool)
				self.assertTrue(res['reason'].startswith('[HARNESS HINT] (EXEC-2-TDD-GATE):'), tool)
				self.assertIn('TDD-RED-GATE', res['advisory']['hint'], tool)
			self.assertIsInstance(tdd_gate.check('exec', {'cmd': 'echo x > app.py'}, pay_repo), dict)
		self.assertFalse(AdvisoryBus.advisories_path(bind['turns_dir'], bind['turn_key']).exists())
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		_, repo, tp, _ = self._seed('t2')
		gate = TddPreToolGate()
		pay = {'conversationId': self._CID, 'cwd': str(repo), 'transcriptPath': str(tp)}
		(repo / 'app.py').write_text('x = 1\n', encoding='utf-8')
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			w_err = gate.check('write_file', {'Content': 'x = 2\n', 'Path': str(repo / 'app.py')}, pay)
			e_err = tdd_gate.check('edit_file', {'Path': str(repo / 'app.py'), 'Replacement': 'x = 2', 'Target': 'x = 1'}, pay)
			raw_err = Enforcement().evaluate_pre_tool_use('run_command', {'CommandLine': 'echo x > app.py'}, pay)
			self.assertIsInstance(w_err, str)
			self.assertIsInstance(e_err, str)
			self.assertIsInstance(raw_err, str)
			self.assertIn('TDD-RED-GATE', w_err)
			self.assertIsNone(gate.check('exec', {'cmd': 'echo ok'}, pay))
			tp_red = self._seed_red_transcript(repo, 't2_red')
			self.assertIsNone(gate.check('bash', {'command': 'echo x > app.py'}, {'conversationId': self._CID, 'cwd': str(repo), 'transcriptPath': str(tp_red)}))
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		_, repo, tp, bind = self._seed('t3')
		pay = {'conversationId': self._CID, 'cwd': str(repo), 'transcriptPath': str(tp)}
		with patch('os.fsync'), patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE):
			r1 = PreToolRegistry().run('exec', {'cmd': 'echo x > app.py'}, pay, record_stall=False)
			r2 = PreToolRegistry().run('bash', {'command': 'echo y > other.py'}, pay, record_stall=False)
		self.assertEqual('allow', r1['decision'])
		self.assertIn('[HARNESS HINT]', r1['reason'])
		self.assertNotIn('advisory', r1)
		self.assertEqual({'decision': 'allow'}, r2)
		self.assertEqual(1, len(AdvisoryBus.advisories_path(bind['turns_dir'], bind['turn_key']).read_text(encoding='utf-8').splitlines()))
		self.assertEqual([], UnresolvedActionLedger.read_unresolved(bind['turns_dir'], bind['turn_key'], conversation_id=self._CID))
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		_, repo, tp, bind = self._seed('t4')
		pay = {'conversationId': self._CID, 'cwd': str(repo), 'toolCall': {'args': {'cmd': 'echo x > app.py'}, 'name': 'exec'}, 'transcriptPath': str(tp)}
		down = {'check': lambda _n, _a, _p: 'downstream blocked', 'module': 'x.down', 'name': 'DOWN-GATE', 'priority': 125, 'tools': frozenset({'run_command'})}
		with patch('os.fsync'), patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=None), patch.object(StageAdapter, 'refresh_on_pre_tool_denial', return_value=None), patch.object(StallCircuitGate, 'record_outcome'), patch.object(PreToolRegistry, 'discover', side_effect=([*self._ONLY_GATE, down], self._ONLY_GATE)), patch.object(failfast_gate, 'evaluate_pre_tool_use_test_failfast', return_value=('failfast blocked', None)):
			d1 = PreToolRegistry().run('exec', {'cmd': 'echo x > app.py'}, pay, record_stall=False)
			d2 = RulesServerGate(pay).run()
		self.assertEqual(('deny', 'deny'), (d1['decision'], d2['decision']))
		self.assertFalse(AdvisoryBus.advisories_path(bind['turns_dir'], bind['turn_key']).exists())
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		_, repo, tp, bind = self._seed('t5')
		pay = {'conversationId': self._CID, 'cwd': str(repo), 'toolCall': {'args': {'cmd': 'echo x > app.py'}, 'name': 'exec'}, 'transcriptPath': str(tp)}
		with patch('os.fsync'), patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=None), patch.object(StageAdapter, 'refresh_on_pre_tool_denial', return_value=None), patch.object(StallCircuitGate, 'record_outcome'), patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE), patch.object(failfast_gate, 'evaluate_pre_tool_use_test_failfast', return_value=(None, None)):
			ok = RulesServerGate(pay).run()
			w_deny = PreToolRegistry().run('write_file', {'Content': 'x = 1\n', 'Path': str(repo / 'app.py')}, pay, record_stall=False)
		self.assertTrue('allow' == ok['decision'] and '[HARNESS HINT]' in ok['reason'] and 'deny' == w_deny['decision'])
		self.assertEqual(1, len(AdvisoryBus.advisories_path(bind['turns_dir'], bind['turn_key']).read_text(encoding='utf-8').splitlines()))
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		proj, _, tp, _ = self._seed('t6')
		ext = self._TMP / 't6_ext_repo'
		(ext / '.git').mkdir(parents=True, exist_ok=True)
		(ext / 'tests').mkdir(parents=True, exist_ok=True)
		gate, pay = (TddPreToolGate(), {'conversationId': self._CID, 'cwd': str(proj), 'transcriptPath': str(tp)})
		cyg = f'/cygdrive/{ext.drive[0].lower()}{ext.as_posix()[2:]}' if ext.drive else str(ext)
		seen_cwds: list[Path | None] = []
		# @used-by :meth:`T220.t6()`
		def fake_eval(_tp: Path, *, cwd: Path | None=None, payload: dict | None=None) -> dict:
			seen_cwds.append(cwd)
			return {'scopes': {}}
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError), patch.object(TddCheckpointProjection, 'evaluate_pre_tool', side_effect=fake_eval), patch.object(Enforcement, 'git_head_text', return_value='def t(): pass\n'), patch.object(RatchetGuard, 'find_approval', return_value=None) as m_app:
			res_cyg = gate.check('exec_command', {'cmd': 'echo x > app.py', 'workdir': cyg}, pay)
			res_uri = gate.check('exec_command', {'DirectoryPath': ext.as_uri(), 'cmd': 'rm tests/test_demo.py'}, pay)
			self.assertTrue(isinstance(res_cyg, dict) and 'app.py' in res_cyg['advisory']['hint'])
			self.assertTrue(isinstance(res_uri, dict) and 'TDD-RATCHET-GATE' in res_uri['advisory']['hint'])
			self.assertEqual([proj.resolve()], seen_cwds)
			self.assertEqual(proj.resolve(), m_app.call_args.kwargs['project_root'])
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	# @used-by :meth:`T220.t1()`
	# @used-by :meth:`T220.t2()`
	# @used-by :meth:`T220.t3()`
	# @used-by :meth:`T220.t4()`
	# @used-by :meth:`T220.t5()`
	# @used-by :meth:`T220.t6()`
	@classmethod
	def _seed(cls, name: str) -> tuple[Path, Path, Path, dict]:
		proj = cls._TMP / name
		repo, tdir = (proj / 'repo', proj / 'ꘖ/data/turns')
		for d in (repo / '.git', tdir):
			d.mkdir(parents=True, exist_ok=True)
		tp = proj / 'transcript.jsonl'
		tp.write_text(json.dumps({'content': 'work', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
		tk = f'tk220_{name}'
		return (proj, repo, tp, {'canon_root': proj, 'log_file': None, 'rows': [], 'session_id': cls._CID, 'turn_id': f'ag-{cls._CID}-1', 'turn_key': tk, 'turns_dir': tdir})
	# 2026-12-31
	# "Convert TddPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1528
	# @used-by :meth:`T220.t2()`
	@staticmethod
	def _seed_red_transcript(repo: Path, name: str) -> Path:
		tp = repo.parent / f'{name}.jsonl'
		test_file = repo / 'tests/test_app.py'
		rows = ({'content': 'work', 'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 1, 'tool_calls': [{'args': {'Content': 'def test_a(): assert False\n', 'Path': str(test_file)}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'step_index': 2, 'tool_calls': [{'args': {'CommandLine': f'pytest -x "{test_file.as_posix()}"'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Command exited with code 1\nFAILED tests/test_app.py::test_a', 'step_index': 3, 'type': 'GENERIC'})
		tp.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		return tp
if '__main__' == __name__:
	unittest.main()
