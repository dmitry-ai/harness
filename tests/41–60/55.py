# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import closing, contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.App.AppBoundarySpecification import AppBoundarySpecification
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
# 2026-12-30
# "Pre-warm lazy PreToolRegistry collaborators in T55 to prevent PER-TEST-DURATION-GATE breach":
# https://github.com/dmitry-ai/harness/issues/1357
from Df.Harness.Gate import EmergencyOverrideStore, FreestyleReadOnlyGuard, UnresolvedActionLedger
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeCleaner import WorktreeCleaner
from Df.Harness.Git.WorktreeCreator import WorktreeCreator
from Df.Harness.Git.WorktreeRegistryLock import WorktreeRegistryLock
from Df.Harness.Git.WorktreeRemovalGuard import WorktreeRemovalGuard
from Df.Harness.lib import cli_registry_defs, hook_budget_ops
import argparse
import importlib
import json
import sqlite3
import tempfile
import unittest
# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
class T55(unittest.TestCase):
	_CID = '11111111-2222-4333-8444-555555555555'
	_ONLY_GATE = [g for g in PreToolRegistry.discover(tool_name='write_file') if 'agent_tools.gates.on_demand_rule_read' == g['module']]
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# 2026-12-30
	# "Pre-warm lazy PreToolRegistry collaborators in T55 to prevent PER-TEST-DURATION-GATE breach":
	# https://github.com/dmitry-ai/harness/issues/1357
	_WARM = (AspectCatalog.build_registry(), EmergencyOverrideStore, FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.fast_path_decision('write_file', {'Path': 'a.py'}, {}, loader=lambda _n: None), UnresolvedActionLedger, StageAdapter.for_pre_tool({'toolCall': {'args': {'Path': 'a.py'}, 'name': 'write_file'}}), tuple((importlib.import_module(m) for m in ('Df.Core.Codec.FileUriCodec', 'Df.Harness.App.AppManifestCatalog', 'Df.Harness.App.AppRegistry', 'Df.Harness.Arch.WorktreeAuditPolicy', 'Df.Harness.Command.CommandParser', 'Df.Harness.Command.ShellWriteTargetInspector', 'Df.Harness.Completion.CompactionHashVerifier', 'Df.Harness.Gate.HookWorkspaceLocator', 'Df.Harness.Gate.RepoTouchLedger', 'Df.Harness.Gate.RuleReadWindowStore', 'Df.Harness.Hook.TraceEventCache', 'Df.Harness.Hook.TranscriptSpanReader', 'Df.Harness.Platform.OpenCode.PreToolSnapshotCache', 'Df.Harness.Receipt.ExecutionReceiptRepository', 'Df.Harness.Tdd.CodeClassifier', 'Df.Harness.Tdd.CommandInspector', 'Df.Harness.Tdd.Enforcement', 'Df.Harness.Tdd.WriteClassificationReceipt', 'Df.Harness.lib.storage', 'agent_tools.gates.on_demand_rule_read'))), importlib.import_module('Df.Core.Codec.FileUriCodec').FileUriCodec.decode_file_uri('file:///C:/a'), importlib.import_module('Df.Harness.Command.CommandParser').CommandParser.parse_all('python harness.py magento-deploy'), importlib.import_module('Df.Harness.Tdd.CommandInspector').CommandInspector.shell_write_targets('echo a'), importlib.import_module('Df.Harness.Tdd.CodeClassifier').CodeClassifier.is_software_code_file(Path('a.py')), AppBoundarySpecification.evaluate_source('x = 1\n', rel_path='scripts/a.py'), CommandRegexBanSpecification.evaluate_source('x = 1\n', rel_path='scripts/a.py'), NlParserBanSpecification.evaluate_source('x = 1\n', rel_path='scripts/a.py'))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual('rules/11-code-formatting.md', OnDemandRuleReadGate.canonical_rule_id('C:/repo/rules/11-code-formatting.md'))
		self.assertEqual('rules/11-code-formatting.md', OnDemandRuleReadGate.canonical_rule_id('C:/proj/ꘖ/data/worktrees/w1/rules/11-code-formatting.md'))
		self.assertEqual('apps/magento/rules/20-magento-boundaries.md', OnDemandRuleReadGate.canonical_rule_id('C:/repo/apps/magento/rules/20-magento-boundaries.md'))
		self.assertIsNone(OnDemandRuleReadGate.canonical_rule_id('C:/proj/.agents/rules/90-project.md'))
		self.assertIsNone(OnDemandRuleReadGate.canonical_rule_id('C:/proj/docs/readme.md'))
		with tempfile.TemporaryDirectory() as td:
			tdir, tk = (Path(td).resolve() / 'turns', 'b' * 40)
			tdir.mkdir()
			self.assertFalse(OnDemandRuleReadGate.has_rule_read(tdir, tk, 'rules/11-code-formatting.md', watermark=0))
			OnDemandRuleReadGate.record_rule_read(tdir, tk, 'rules/11-code-formatting.md', watermark=0)
			self.assertTrue(OnDemandRuleReadGate.has_rule_read(tdir, tk, 'rules/11-code-formatting.md', watermark=0))
			self.assertFalse(OnDemandRuleReadGate.has_rule_read(tdir, tk, 'rules/11-code-formatting.md', watermark=5))
			OnDemandRuleReadGate.record_rule_read(tdir, tk, 'rules/11-code-formatting.md', watermark=5)
			self.assertTrue(OnDemandRuleReadGate.has_rule_read(tdir, tk, 'rules/11-code-formatting.md', watermark=5))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		from agent_tools.gates import on_demand_rule_read as odr_gate
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, prim, binding = self._seed_workspace(base, with_magento=True)
			other, oc_patch, oc_pay = (base / 'other_repo', '*** Begin Patch\n*** Update File: scripts/rel.py\n@@\n+x = 1\n*** End Patch\n', {'sessionId': 'ses_demo1', 'workspacePaths': [proj.as_uri()]})
			(other / 'scripts').mkdir(parents=True)
			self.assertTrue(odr_gate._should_delegate('patch', {'patchText': oc_patch}, oc_pay))
			self.assertTrue(odr_gate._should_delegate('write', {'file_path': 'scripts/rel.py'}, oc_pay))
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=binding):
				self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('patch', {'patchText': oc_patch}, oc_pay, primary=prim) or ''))
				gnu_diff = '--- a/scripts/rel.py\t2026-12-27 00:00:00 +0000\n+++ b/scripts/rel.py\t2026-12-27 00:01:00 +0000\n@@ -1 +1 @@\n+x = 1\n'
				self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('patch', {'diff': gnu_diff}, oc_pay, primary=prim) or ''))
				self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write', {'file_path': 'scripts/rel.py', 'workdir': str(other)}, {'sessionId': 'ses_demo1'}, primary=prim) or ''))
				OnDemandRuleReadGate.record_allowed_read(str(prim / 'rules/11-code-formatting.md'), {'ByteOffset': 12}, oc_pay)
				self.assertFalse(OnDemandRuleReadGate.has_rule_read(binding['turns_dir'], binding['turn_key'], 'rules/11-code-formatting.md', watermark=0))
				OnDemandRuleReadGate.record_allowed_read(str(prim / 'rules/11-code-formatting.md'), {'EndLine': 100, 'StartLine': 1}, oc_pay)
				self.assertTrue(OnDemandRuleReadGate.has_rule_read(binding['turns_dir'], binding['turn_key'], 'rules/11-code-formatting.md', watermark=0))
				self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(other / 'scripts/ok.py')}, {'conversationId': self._CID, 'cwd': str(proj)}, primary=prim))
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo, wt, sep, wt2, events = (base / 'repo', base / 'w1', base / 'sep_git', base / 'w2', [])
			for d, g in ((wt, repo / '.git/worktrees/w1'), (wt2, sep / 'worktrees/w2')):
				g.mkdir(parents=True)
				d.mkdir()
				(d / '.git').write_text(f'gitdir: {g.as_posix()}\n', encoding='utf-8')
			(sep / 'worktrees/w2/commondir').write_text('../..\n', encoding='utf-8')
			expected = (repo / '.git' / WorktreeRegistryLock.LOCK_FILENAME).resolve()
			self.assertEqual((expected, expected, (sep / WorktreeRegistryLock.LOCK_FILENAME).resolve()), (WorktreeRegistryLock(repo).lock_path(), WorktreeRegistryLock(wt).lock_path(), WorktreeRegistryLock(wt2).lock_path()))
			self.assertEqual(Path('C:/work/r'), WorktreeRegistryLock._WorktreeRegistryLock__normalize_git_path('/cygdrive/c/work/r'))
			reg_lk = WorktreeRegistryLock(repo, lock_fn=lambda p, timeout=30.0: T55._trace_lock(events, p, timeout))
			with reg_lk.hold() as outer, reg_lk.hold() as inner:
				self.assertEqual((expected, expected), (outer, inner))
			self.assertEqual([('enter', expected, 30.0), ('exit', expected, 30.0)], events)
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo, wts, ev, rb, rb_pre = (Path(td).resolve() / 'repo', Path(td).resolve() / 'wts', [], [], [])
			(repo / '.git').mkdir(parents=True)
			# @used-by :meth:`T55.t12()`
			def _git(_r, *a):
				ev.append(':'.join(a[:2]))
				if ('worktree', 'add') == a[:2]:
					Path(a[4]).mkdir(parents=True, exist_ok=True)
					(Path(a[4]) / '.git').write_text(f"gitdir: {(repo / '.git/worktrees/t1').as_posix()}\n", encoding='utf-8')
				return SimpleNamespace(returncode=1 if 'show-ref' == a[0] else 0, stderr='', stdout='')
			with patch('Df.Harness.Git.WorktreeCreator.dfh_prepare_worktrees_base_dir', return_value=(wts, {})), patch.object(WorktreeRegistryLock, 'hold', T55._trace_hold(ev)), patch.object(RepoGate, 'git', return_value=b'a' * 40), patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'task/t1\n')):
				self.assertTrue(WorktreeCreator(repo, 't1', worktrees_dir=wts, git_exec_fn=_git).begin()['valid'])
			for task, exists, log in (('t2', False, rb), ('t3', True, rb_pre)):
				with patch('Df.Harness.Git.WorktreeCreator.dfh_prepare_worktrees_base_dir', return_value=(wts, {})), patch.object(WorktreeRegistryLock, 'hold', T55._trace_hold(log)), self.assertRaises(RuntimeError):
					WorktreeCreator(repo, task, worktrees_dir=wts, git_exec_fn=T55._fail_creator_git(log, exists=exists)).begin()
			self.assertEqual(['lock_enter', 'show-ref:--verify', 'worktree:add', 'worktree:lock', 'lock_exit'], ev)
			self.assertEqual(['lock_enter', 'show-ref:--verify', 'worktree:add', 'worktree:lock', 'worktree:unlock', 'worktree:remove:--force:--force', 'worktree:prune', 'branch:-D', 'lock_exit'], rb)
			self.assertEqual(['lock_enter', 'show-ref:--verify', 'worktree:add', 'worktree:unlock', 'worktree:remove:--force:--force', 'worktree:prune', 'lock_exit'], rb_pre)
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo, wt, ev, ev2, ev3, out = (Path(td).resolve() / 'repo', Path(td).resolve() / 'w1', [], [], [], [])
			(repo / '.git/worktrees/w1').mkdir(parents=True)
			wt.mkdir()
			(wt / '.git').write_text(f"gitdir: {(repo / '.git/worktrees/w1').as_posix()}\n", encoding='utf-8')
			mk_git = lambda log, urc=0: (lambda _r, *a: (log.append(':'.join(a[:2])) or SimpleNamespace(returncode=urc if ('worktree', 'unlock') == a[:2] else 0, stderr='', stdout='')))
			mk_rem = lambda log, ok=True: (lambda _s: (log.append('guard:remove') or {'error': '' if ok else 'busy', 'locking_processes': [], 'ok': ok, 'removal_errors': []}))
			for tgt, log, ok, urc in ((wt, ev, True, 128), (wt, ev2, False, 0), (repo.parent / 'gone_wt', ev3, True, 0)):
				with patch.object(WorktreeRegistryLock, 'hold', T55._trace_hold(log)), patch.object(WorktreeRemovalGuard, 'remove', mk_rem(log, ok)), patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'task/w1\n')):
					out.append(WorktreeCleaner(repo, tgt, merged=True, git_exec_fn=mk_git(log, urc)).cleanup())
			self.assertTrue(out[0]['valid'] and out[0]['branch_deleted'] and (not out[1]['valid']) and out[2]['valid'])
			self.assertEqual(['lock_enter', 'worktree:unlock', 'guard:remove', 'worktree:prune', 'lock_exit', 'branch:-d'], ev)
			self.assertEqual(['lock_enter', 'worktree:unlock', 'guard:remove', 'worktree:lock', 'lock_exit'], ev2)
			self.assertEqual(['lock_enter', 'worktree:unlock', 'guard:remove', 'worktree:prune', 'lock_exit'], ev3)
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		from agent_tools.gates import on_demand_rule_read as odr_gate
		with patch.object(OnDemandRuleReadGate, 'check_pre_tool') as m_chk:
			self.assertIsNone(odr_gate.check('write_file', {'Path': 'C:/p/a.py', 'Content': 'x=1\n'}, {}))
			self.assertIsNone(odr_gate.check('write_file', {'Path': 'C:/p/notes.md', 'Content': 'hi\n'}, {'conversationId': self._CID}))
			self.assertIsNone(odr_gate.check('run_command', {'CommandLine': 'pytest -x'}, {'conversationId': self._CID}))
			self.assertFalse(m_chk.called)
		with tempfile.TemporaryDirectory() as td:
			proj, prim, binding = self._seed_workspace(Path(td).resolve())
			pay = {'conversationId': self._CID, 'cwd': str(proj)}
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=binding):
				self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/app.py'), 'Content': 'x = 1\n'}, pay, primary=prim) or ''))
				wt_py = proj / 'ꘖ/data/worktrees/w1/scripts/app.py'
				self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(wt_py), 'Content': 'x = 1\n'}, pay, primary=prim) or ''))
				self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'ꘖ/data/state.json'), 'Content': '{}'}, pay, primary=prim))
				OnDemandRuleReadGate.record_allowed_read(str(prim / 'rules/11-code-formatting.md'), {'EndLine': 5, 'StartLine': 1}, pay)
				self.assertIsNotNone(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/app.py'), 'Content': 'x = 1\n'}, pay, primary=prim))
				OnDemandRuleReadGate.record_allowed_read(str(prim / 'rules/11-code-formatting.md'), {}, pay)
				self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/app.py'), 'Content': 'x = 1\n'}, pay, primary=prim))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, prim, binding = self._seed_workspace(Path(td).resolve(), with_magento=True)
			pay = {'conversationId': self._CID, 'cwd': str(proj)}
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=binding):
				OnDemandRuleReadGate.record_allowed_read(str(prim / 'rules/11-code-formatting.md'), {}, pay)
				self.assertIn('20-magento-boundaries.md', str(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/mod.php'), 'Content': '<?php\n'}, pay, primary=prim) or ''))
				OnDemandRuleReadGate.record_allowed_read(str(prim / 'apps/magento/rules/20-magento-boundaries.md'), {}, pay)
				self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/mod.php'), 'Content': '<?php\n'}, pay, primary=prim))
				self.assertIn('21-magento-deploy-lockdown.md', str(OnDemandRuleReadGate.check_pre_tool('run_command', {'CommandLine': 'python harness.py magento-deploy run proj'}, pay, primary=prim) or ''))
				self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('run_command', {'CommandLine': 'echo magento-deploy'}, pay, primary=prim))
				OnDemandRuleReadGate.record_allowed_read(str(prim / 'apps/magento/rules/21-magento-deploy-lockdown.md'), {}, pay)
				self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('run_command', {'CommandLine': 'python harness.py magento-sync pull-snapshot proj'}, pay, primary=prim))
				(binding['turns_dir'] / f"{binding['turn_key']}-checkpoint-recovery.json").write_text(json.dumps({'covered_checkpoint_step': 42}), encoding='utf-8')
				self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/mod.php'), 'Content': '<?php\n'}, pay, primary=prim) or ''))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, prim, binding = self._seed_workspace(Path(td).resolve())
			pay, reg = ({'conversationId': self._CID, 'cwd': str(proj)}, PreToolRegistry())
			# 2026-12-30
			# "Pre-warm lazy PreToolRegistry collaborators in T55 to prevent PER-TEST-DURATION-GATE breach":
			# https://github.com/dmitry-ai/harness/issues/1357
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=binding), patch.object(StageAdapter, 'refresh_on_pre_tool_denial', return_value=None):
				with patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE), patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=None):
					with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
						# 2026-12-31
						# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
						# https://github.com/dmitry-ai/harness/issues/1520
						d_adv = reg.run('write_file', {'Path': str(proj / 'scripts/a.py'), 'Content': 'x = 1\n'}, pay, record_stall=False)
						self.assertTrue('allow' == d_adv['decision'] and '[HARNESS HINT]' in d_adv['reason'] and 'ON-DEMAND-RULE-READ-GATE' in d_adv['reason'])
						self.assertTrue(OnDemandRuleReadGate.has_rule_read(binding['turns_dir'], binding['turn_key'], 'rules/11-code-formatting.md', watermark=0))
					with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
						self.assertEqual({'decision': 'allow'}, reg.run('write_file', {'Path': str(proj / 'scripts/a.py'), 'Content': 'x = 1\n'}, pay, record_stall=False))
				with patch.object(PreToolRegistry, 'discover', return_value=[]):
					self.assertEqual('allow', reg.run('read_file', {'Path': str(prim / 'rules/11-code-formatting.md')}, pay, record_stall=False)['decision'])
				with patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE), patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
					self.assertEqual('allow', reg.run('write_file', {'Path': str(proj / 'scripts/a.py'), 'Content': 'x = 1\n'}, pay, record_stall=False)['decision'])
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		parser = argparse.ArgumentParser()
		sub = parser.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='worktree-begin'))
		parsed = parser.parse_args(['worktree-begin', 'C:/repo', '--task', 't1', '--include-code-rules'])
		self.assertTrue(parsed.include_code_rules)
		with tempfile.TemporaryDirectory() as td:
			proj, prim, binding = self._seed_workspace(Path(td).resolve())
			res = {'branch': 'task/t1', 'main_repo': str(proj), 'valid': True, 'worktree': str(proj / 'ꘖ/data/worktrees/t1')}
			out = WorktreeCreator.attach_code_rules(res, include_code_rules=True, primary=prim, conversation_id=self._CID)
			self.assertEqual('rules/11-code-formatting.md', out['code_rules_digest']['rule_id'])
			self.assertIn('CODE-1', out['code_rules_digest']['content'])
			self.assertTrue(out['code_rules_precredited'])
			self.assertTrue(OnDemandRuleReadGate.has_rule_read(binding['turns_dir'], binding['turn_key'], 'rules/11-code-formatting.md', watermark=0))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj, prim, binding = self._seed_workspace(Path(td).resolve())
			pay = {'conversationId': self._CID, 'cwd': str(proj)}
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=binding):
				self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('edit_file', {'Path': 'scripts/rel.py', 'Replacement': 'x=2', 'Target': 'x=1'}, pay, primary=prim) or ''))
				patch_py = '*** Begin Patch\n*** Update File: scripts/rel.py\n@@\n+x = 1\n*** End Patch\n'
				self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('apply_patch', {'input': patch_py}, pay, primary=prim) or ''))
				patch_md = '*** Begin Patch\n*** Update File: README.md\n@@\n+hi\n*** End Patch\n'
				self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('apply_patch', {'input': patch_md}, pay, primary=prim))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		reg = AspectCatalog.build_registry()
		spec = reg.get('gate.on_demand_rule_read')
		self.assertIsNotNone(spec)
		self.assertEqual(('SCOPE-4', Polarity.DEFAULT_ENFORCED, True), (spec.rule_ref, spec.polarity, spec.waivable))
		self.assertEqual(('gate.on_demand_rule_read',), HarnessGateSpecs.aspect_ids_for_pre_tool('on_demand_rule_read'))
		self.assertIn('on_demand_rule_read', PreToolRegistry.BUILTIN_TOOLS_MANIFEST)
		self.assertTrue(GateEnforcementPolicy.can_defer_pre_tool_module('on_demand_rule_read'))
		rel = 'scripts/Df/Harness/Gate/OnDemandRuleReadGate.py'
		src = (self._WT / rel).read_text(encoding='utf-8')
		self.assertEqual([], CommandRegexBanSpecification.evaluate_source(src, rel_path=rel))
		self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=rel))
		# 2026-12-27
		# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
		# https://github.com/dmitry-ai/harness/issues/1112
		self.assertEqual([], AppBoundarySpecification.evaluate_source(src, rel_path=rel))
		roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, roots))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		from Df.Harness.lib import storage
		with tempfile.TemporaryDirectory() as td:
			proj, prim, tgt, t_turns, t_tk = self._seed_handoff(Path(td).resolve())
			seen_to: list[float] = []
			orig_lock = storage.dfh_locked
			with patch.object(storage, 'dfh_locked', side_effect=lambda p, timeout=30.0: (seen_to.append(float(timeout)), orig_lock(p, timeout=timeout))[1]):
				out = WorktreeCreator.attach_code_rules({'main_repo': str(proj), 'valid': True}, include_code_rules=True, primary=prim, conversation_id=self._CID)
			self.assertTrue(out['code_rules_precredited'])
			self.assertTrue(seen_to and 0.0 < seen_to[0])
			self.assertTrue(OnDemandRuleReadGate.has_rule_read(t_turns, t_tk, 'rules/11-code-formatting.md', watermark=77))
			with patch('Df.Harness.lib.path_resolve.dfh_var_value', return_value=str(prim)), patch.object(OnDemandRuleReadGate, 'resolve_primary', return_value=prim):
				out2 = WorktreeCreator.attach_code_rules({'main_repo': str(tgt), 'valid': True}, include_code_rules=True, conversation_id=self._CID)
			self.assertEqual('rules/11-code-formatting.md', out2['code_rules_digest']['rule_id'])
			other = tgt.parent / 'other_with_turns'
			(other / 'ꘖ/data/turns').mkdir(parents=True)
			with patch.object(Path, 'cwd', return_value=tgt):
				out3 = WorktreeCreator.attach_code_rules({'main_repo': str(other), 'valid': True}, include_code_rules=True, primary=prim, conversation_id=self._CID)
			self.assertTrue(out3['code_rules_precredited'])
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			proj, prim, binding = self._seed_workspace(base)
			tp_pay = {'cwd': str(proj), 'transcriptPath': str(base / f'{self._CID}/transcript.jsonl')}
			reg = PreToolRegistry()
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=binding), patch.object(PreToolRegistry, 'discover', return_value=[]):
				self.assertEqual('allow', reg.run('read', {'file_path': str(prim / 'rules/11-code-formatting.md')}, tp_pay, record_stall=False)['decision'])
			self.assertTrue(OnDemandRuleReadGate.has_rule_read(binding['turns_dir'], binding['turn_key'], 'rules/11-code-formatting.md', watermark=0))
			oc_db = base / 'opencode.db'
			with closing(sqlite3.connect(oc_db)) as conn:
				conn.execute('CREATE TABLE session_message (session_id TEXT, type TEXT, seq INTEGER)')
				conn.executemany('INSERT INTO session_message VALUES (?, ?, ?)', [('ses_demo1', 'user', 1), ('ses_demo1', 'compaction', 19)])
				conn.commit()
			oc_bind = {**binding, 'db_path': oc_db, 'native_start_step': 1, 'platform': 'opencode', 'rows': [{'content': 'hi', 'step_index': 1, 'type': 'USER_INPUT'}], 'session_id': 'ses_demo1'}
			self.assertEqual(19, OnDemandRuleReadGate.current_watermark(binding['turns_dir'], binding['turn_key'], binding=oc_bind))
			with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=oc_bind):
				self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write', {'file_path': str(proj / 'scripts/x.py')}, {'sessionId': 'ses_demo1', 'cwd': str(proj)}, primary=prim) or ''))
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`T55.t12()`
	@staticmethod
	def _fail_creator_git(log: list[str], *, exists: bool):
		# @used-by :meth:`T55._fail_creator_git()`
		def _fn(_r, *a):
			log.append(':'.join(a[:4] if ('worktree', 'remove') == a[:2] else a[:2]))
			if ('worktree', 'unlock') == a[:2]:
				raise OSError('unlock err')
			rc = (0 if exists else 1) if 'show-ref' == a[0] else (128 if exists and ('worktree', 'add') == a[:2] else (1 if ('worktree', 'lock') == a[:2] else 0))
			return SimpleNamespace(returncode=rc, stderr='err', stdout='')
		return _fn
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`T55.t8()`
	@classmethod
	def _seed_handoff(cls, base: Path) -> tuple[Path, Path, Path, Path, str]:
		proj, prim, _ = cls._seed_workspace(base)
		tgt = base / 'handoff_proj'
		t_turns = tgt / 'ꘖ/data/turns'
		t_turns.mkdir(parents=True)
		t_tk, t_log = ('c' * 40, base / 'transcript.jsonl')
		t_log.write_text('{"step_index": 1, "type": "USER_INPUT"}\n{"step_index": 77, "type": "CHECKPOINT"}\n', encoding='utf-8')
		ActiveTurnPointer.write(proj / 'ꘖ/data/turns', cls._CID, {'canon_root': str(proj), 'conversation_id': cls._CID, 'handoff_target_root': str(tgt), 'role': 'primary', 't_path': str(t_log), 'turn_key': 'a' * 40, 'turns_dir': str(t_turns)})
		ActiveTurnPointer.write(t_turns, cls._CID, {'canon_root': str(tgt), 'conversation_id': cls._CID, 'role': 'primary', 't_path': str(t_log), 'turn_key': t_tk, 'turns_dir': str(t_turns)})
		return (proj, prim, tgt, t_turns, t_tk)
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	# @used-by :meth:`T55._seed_handoff()`
	# @used-by :meth:`T55.t10()`
	# @used-by :meth:`T55.t2()`
	# @used-by :meth:`T55.t3()`
	# @used-by :meth:`T55.t4()`
	# @used-by :meth:`T55.t5()`
	# @used-by :meth:`T55.t6()`
	# @used-by :meth:`T55.t9()`
	@classmethod
	def _seed_workspace(cls, base: Path, *, with_magento: bool=False) -> tuple[Path, Path, dict]:
		proj, prim = (base / 'proj', base / 'prim')
		tdir = proj / 'ꘖ/data/turns'
		for d in (tdir, prim / 'rules', prim / 'apps/magento/rules', proj / 'scripts'):
			d.mkdir(parents=True, exist_ok=True)
		(prim / 'rules/11-code-formatting.md').write_text('---\ntrigger: model_decision\ndescription: "Code"\n---\n# Code\n## CODE-1\nTabs.\n', encoding='utf-8', newline='\n')
		(prim / 'apps/magento/app.json').write_text(json.dumps({'aspects': [], 'deploy_rules': ['rules/21-magento-deploy-lockdown.md'], 'deploy_subcommands': ['magento-deploy', 'magento-sync'], 'entrypoints': {}, 'id': 'magento', 'rules_dir': 'rules', 'schema_version': 1, 'skills_dir': 'skills'}), encoding='utf-8')
		(prim / 'apps/magento/rules/20-magento-boundaries.md').write_text('---\ntrigger: model_decision\ndescription: "Magento"\n---\n# Magento\n', encoding='utf-8', newline='\n')
		(prim / 'apps/magento/rules/21-magento-deploy-lockdown.md').write_text('---\ntrigger: model_decision\ndescription: "Deploy"\n---\n# Deploy\n', encoding='utf-8', newline='\n')
		if with_magento:
			(proj / 'ꘖ/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
		tk = 'a' * 40
		(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cls._CID, 'key': tk, 'status': 'open'}), encoding='utf-8')
		ActiveTurnPointer.write(tdir, cls._CID, {'canon_root': str(proj), 'conversation_id': cls._CID, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(tdir)})
		binding = {'canon_root': proj, 'log_file': None, 'rows': [], 'session_id': cls._CID, 'turn_id': f'ag-{cls._CID}-1', 'turn_key': tk, 'turns_dir': tdir}
		return (proj, prim, binding)
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`T55.t12()`
	# @used-by :meth:`T55.t13()`
	@staticmethod
	def _trace_hold(events: list[str]):
		# @used-by :meth:`T55._trace_hold()`
		@contextmanager
		def _hold(self_lk):
			events.append('lock_enter')
			try:
				yield self_lk.lock_path()
			finally:
				events.append('lock_exit')
		return _hold
	# 2026-12-29
	# "Serialize git worktree registry mutations with WorktreeRegistryLock":
	# https://github.com/dmitry-ai/harness/issues/1267
	# @used-by :meth:`T55.t11()`
	@staticmethod
	@contextmanager
	def _trace_lock(events: list, path: Path, timeout: float):
		events.append(('enter', path, timeout))
		try:
			yield
		finally:
			events.append(('exit', path, timeout))