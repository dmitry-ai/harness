# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.GeneratedArtifactSpecification import GeneratedArtifactSpecification
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Gate.IssueFirstPreToolGate import IssueFirstPreToolGate
from Df.Harness.Gate.LandedRepoResolutionSpecification import LandedRepoResolutionSpecification
from Df.Harness.Gate.PreToolDecisionComposer import PreToolDecisionComposer
from Df.Harness.Gate.PreToolPostAllowRecorder import PreToolPostAllowRecorder
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
from Df.Harness.Hook.RulesServerGate import RulesServerGate
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
from Df.Harness.Issue.IssueFirstInheritor import IssueFirstInheritor
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.Policy.DenialPolicyRefresher import DenialPolicyRefresher
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.CommandInspector import CommandInspector
from agent_tools import failfast_gate, path_registry
from agent_tools.gates import issue_first as if_gate
import atexit
import json
import shutil
import tempfile
import unittest
# 2026-12-31
# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
# https://github.com/dmitry-ai/harness/issues/1524
class T219(unittest.TestCase):
	_CID = '11111111-2222-4333-8444-555555555219'
	_ONLY_GATE = [g for g in PreToolRegistry.discover(tool_name='run_command') if 'agent_tools.gates.issue_first' == g['module']]
	_TMP = Path(tempfile.mkdtemp(prefix='df_t219_')).resolve()
	_WARM = (AppWriteContentProjector, AspectCatalog.default_registry(), CodeClassifier, CommandInspector, CommandParser, DenialPolicyRefresher, ExecutionReceiptRepository, GateEnforcementPolicy, GeneratedArtifactSpecification, HookWorkspaceLocator, IssueFirstInheritor, IssueFirstPreToolEvaluator, IssueFirstPreToolGate().check('run_command', {'CommandLine': 'echo x > a.py'}, {'cwd': str(_TMP)}), IssueFirstPreToolReceipt, LandedRepoResolutionSpecification, Linter().lint('# P\nOk.\n'), PolicyCompilerService, PreToolDecisionComposer, PreToolPostAllowRecorder, RulesServerGate({'cwd': str(_TMP), 'toolCall': {'args': {'CommandLine': 'echo warm'}, 'name': 'run_command'}}).run(), StageAdapter, StallCircuitGate, TranscriptSpanReader, TurnScopeResolver, TurnTelemetryRecorder, UnresolvedActionLedger, path_registry.load_registry())
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1524
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		exp_tools = ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'})
		self.assertEqual(exp_tools, IssueFirstPreToolGate.TOOLS)
		self.assertEqual(exp_tools, if_gate.TOOLS)
		proj, repo, tp, bind = self._seed('t1')
		gate = IssueFirstPreToolGate()
		pay_repo = {'conversationId': self._CID, 'cwd': str(repo), 'transcriptPath': str(tp)}
		cases = (('run_command', {'CommandLine': 'echo x > a.py'}, pay_repo), ('bash', {'command': 'echo x > a.py'}, pay_repo), ('exec', {'cmd': 'echo x > a.py'}, pay_repo), ('shell', {'cmd': 'echo x > a.py'}, pay_repo), ('exec_command', {'cmd': 'echo x > a.py', 'workdir': 'repo'}, {'conversationId': self._CID, 'cwd': str(proj), 'transcriptPath': str(tp)}), ('exec_command', {'Cwd': str(repo), 'cmd': 'echo x > a.py'}, {'conversationId': self._CID, 'cwd': str(proj), 'transcriptPath': str(tp)}))
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			for tool, args, pay in cases:
				res = gate.check(tool, args, pay)
				self.assertIsInstance(res, dict, tool)
				self.assertEqual(('allow', IssueFirstPreToolGate.NAME), (res['decision'], res['advisory']['rule_id']), tool)
				self.assertTrue(res['reason'].startswith('[HARNESS HINT] (EXEC-5-ISSUE-FIRST-GATE):'), tool)
			self.assertIsInstance(if_gate.check('exec', {'cmd': 'echo x > a.py'}, pay_repo), dict)
		self.assertFalse(AdvisoryBus.advisories_path(bind['turns_dir'], bind['turn_key']).exists())
	# 2026-12-31
	# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1524
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		_, repo, tp, _ = self._seed('t2')
		gate = IssueFirstPreToolGate()
		pay = {'conversationId': self._CID, 'cwd': str(repo), 'transcriptPath': str(tp)}
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			w_err = gate.check('write_file', {'Content': 'x = 1\n', 'Path': str(repo / 'a.py')}, pay)
			e_err = if_gate.check('edit_file', {'Path': str(repo / 'a.py'), 'Replacement': 'x = 2', 'Target': 'x = 1'}, pay)
			raw_err = IssueFirstPreToolEvaluator('run_command', {'CommandLine': 'echo x > a.py'}, pay).evaluate()
			self.assertIsInstance(w_err, str)
			self.assertIsInstance(e_err, str)
			self.assertIsInstance(raw_err, str)
			self.assertIn('dmitry-ai/demo', w_err)
			self.assertIsNone(gate.check('exec', {'cmd': 'echo ok'}, pay))
			tp_ok = self._seed_open_issue(repo.parent, 't2_ok')
			self.assertIsNone(gate.check('bash', {'command': 'echo x > a.py'}, {'conversationId': self._CID, 'cwd': str(repo), 'transcriptPath': str(tp_ok)}))
	# 2026-12-31
	# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1524
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		_, repo, tp, bind = self._seed('t3')
		pay = {'conversationId': self._CID, 'cwd': str(repo), 'transcriptPath': str(tp)}
		with patch('os.fsync'), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE):
			r1 = PreToolRegistry().run('exec', {'cmd': 'echo x > a.py'}, pay, record_stall=False)
			r2 = PreToolRegistry().run('bash', {'command': 'echo y > b.py'}, pay, record_stall=False)
		self.assertEqual('allow', r1['decision'])
		self.assertIn('[HARNESS HINT]', r1['reason'])
		self.assertNotIn('advisory', r1)
		self.assertEqual({'decision': 'allow'}, r2)
		self.assertEqual(1, len(AdvisoryBus.advisories_path(bind['turns_dir'], bind['turn_key']).read_text(encoding='utf-8').splitlines()))
		self.assertEqual([], UnresolvedActionLedger.read_unresolved(bind['turns_dir'], bind['turn_key'], conversation_id=self._CID))
	# 2026-12-31
	# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1524
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		_, repo, tp, bind = self._seed('t4')
		pay = {'conversationId': self._CID, 'cwd': str(repo), 'toolCall': {'args': {'cmd': 'echo x > "$p/a.py"'}, 'name': 'exec'}, 'transcriptPath': str(tp)}
		down = {'check': lambda _n, _a, _p: 'downstream blocked', 'module': 'x.down', 'name': 'DOWN-GATE', 'priority': 125, 'tools': frozenset({'run_command'})}
		with patch('os.fsync'), patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=None), patch.object(StageAdapter, 'refresh_on_pre_tool_denial', return_value=None), patch.object(StallCircuitGate, 'record_outcome'), patch.object(PreToolRegistry, 'discover', side_effect=([*self._ONLY_GATE, down], self._ONLY_GATE)), patch.object(failfast_gate, 'evaluate_pre_tool_use_test_failfast', return_value=('failfast blocked', None)):
			d1 = PreToolRegistry().run('exec', {'cmd': 'echo x > "$p/a.py"'}, pay, record_stall=False)
			d2 = RulesServerGate(pay).run()
		self.assertEqual(('deny', 'deny'), (d1['decision'], d2['decision']))
		self.assertFalse(AdvisoryBus.advisories_path(bind['turns_dir'], bind['turn_key']).exists())
	# 2026-12-31
	# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1524
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		_, repo, tp, bind = self._seed('t5')
		pay = {'conversationId': self._CID, 'cwd': str(repo), 'toolCall': {'args': {'cmd': 'echo x > "$p/a.py"'}, 'name': 'exec'}, 'transcriptPath': str(tp)}
		with patch('os.fsync'), patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=None), patch.object(StageAdapter, 'refresh_on_pre_tool_denial', return_value=None), patch.object(StallCircuitGate, 'record_outcome'), patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE), patch.object(failfast_gate, 'evaluate_pre_tool_use_test_failfast', return_value=(None, None)):
			ok = RulesServerGate(pay).run()
			w_deny = PreToolRegistry().run('write_file', {'Content': 'x = 1\n', 'Path': str(repo / 'a.py')}, pay, record_stall=False)
		self.assertTrue('allow' == ok['decision'] and '[HARNESS HINT]' in ok['reason'] and 'deny' == w_deny['decision'])
		self.assertEqual(1, len(AdvisoryBus.advisories_path(bind['turns_dir'], bind['turn_key']).read_text(encoding='utf-8').splitlines()))
	# 2026-12-31
	# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1524
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		proj, _, tp, bind = self._seed('t6')
		ext, par_cid = (self._TMP / 't6_ext_repo', '99999999-2222-4333-8444-555555555219')
		(ext / '.git').mkdir(parents=True, exist_ok=True)
		(ext / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/dmitry-ai/ext.git\n', encoding='utf-8')
		gate, pay = (IssueFirstPreToolGate(), {'conversationId': self._CID, 'cwd': str(proj), 'parentConversationId': par_cid, 'transcriptPath': str(tp)})
		cyg = f'/cygdrive/{ext.drive[0].lower()}{ext.as_posix()[2:]}' if ext.drive else str(ext)
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			res_cyg = gate.check('exec_command', {'cmd': 'echo x > a.py', 'workdir': cyg}, pay)
			self.assertTrue(isinstance(res_cyg, dict) and 'dmitry-ai/ext' in res_cyg['advisory']['hint'])
			ev_p = proj / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__ext/issue-9.json'
			ev_p.parent.mkdir(parents=True, exist_ok=True)
			ev_p.write_text(json.dumps({'body': '# Problem\nReal parent.\n', 'number': 9, 'state': 'open'}), encoding='utf-8')
			(bind['turns_dir'] / f"{bind['turn_key']}.json").write_text(json.dumps({'conversation_id': par_cid, 'github_issues': {'https://github.com/dmitry-ai/ext/issues/9': {'number': 9, 'repo': 'dmitry-ai/ext', 'state': 'open'}}, 'key': bind['turn_key'], 'status': 'open'}), encoding='utf-8')
			self.assertIsNone(gate.check('exec_command', {'Cwd': str(ext), 'cmd': 'echo x > a.py'}, pay))
			self.assertIsNone(gate.check('exec_command', {'DirectoryPath': ext.as_uri(), 'cmd': 'echo x > a.py'}, pay))
	# 2026-12-31
	# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1524
	# @used-by :meth:`T219.t1()`
	# @used-by :meth:`T219.t2()`
	# @used-by :meth:`T219.t3()`
	# @used-by :meth:`T219.t4()`
	# @used-by :meth:`T219.t5()`
	# @used-by :meth:`T219.t6()`
	@classmethod
	def _seed(cls, name: str) -> tuple[Path, Path, Path, dict]:
		proj = cls._TMP / name
		repo, tdir = (proj / 'repo', proj / 'ꘖ/data/turns')
		for d in (repo / '.git', tdir):
			d.mkdir(parents=True, exist_ok=True)
		(repo / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/dmitry-ai/demo.git\n', encoding='utf-8')
		tp = proj / 'transcript.jsonl'
		tp.write_text(json.dumps({'content': 'work', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
		tk = f'tk219_{name}'
		return (proj, repo, tp, {'canon_root': proj, 'log_file': None, 'rows': [], 'session_id': cls._CID, 'turn_id': f'ag-{cls._CID}-1', 'turn_key': tk, 'turns_dir': tdir})
	# 2026-12-31
	# "Convert IssueFirstPreToolGate shell checks to deferred AdvisoryBus hints":
	# https://github.com/dmitry-ai/harness/issues/1524
	# @used-by :meth:`T219.t2()`
	@staticmethod
	def _seed_open_issue(proj: Path, name: str) -> Path:
		tp = proj / f'{name}.jsonl'
		rows = ({'content': 'work', 'step_index': 0, 'type': 'USER_INPUT'}, {'step_index': 1, 'tool_calls': [{'args': {'CommandLine': 'python df_github_issue.py create --repo dmitry-ai/demo'}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': json.dumps({'action': 'create', 'html_url': 'https://github.com/dmitry-ai/demo/issues/7', 'number': 7, 'ok': True, 'repo': 'dmitry-ai/demo', 'state': 'open', 'verified': True}), 'step_index': 2, 'type': 'GENERIC'})
		tp.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
		return tp
if '__main__' == __name__:
	unittest.main()