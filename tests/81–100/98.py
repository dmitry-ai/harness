# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import closing, nullcontext
from pathlib import Path
from unittest.mock import patch
from Df.Harness.App.AppBoundarySpecification import AppBoundarySpecification
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.CommandRegexBanSpecification import CommandRegexBanSpecification
from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
from Df.Harness.Git.WorktreeCreator import WorktreeCreator
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
from agent_tools.gates import on_demand_rule_read as odr_gate
# 2026-12-30
# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
# https://github.com/dmitry-ai/harness/issues/1327
import atexit
import importlib
import json
import sqlite3
import tempfile
import unittest
# 2026-12-27
# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
# https://github.com/dmitry-ai/harness/issues/1112
class T98(unittest.TestCase):
	_CHILD1 = '22222222-3333-4444-8555-666666666666'
	_CHILD2 = '33333333-4444-4555-8666-777777777777'
	_CID = '11111111-2222-4333-8444-555555555555'
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-30
	# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
	# https://github.com/dmitry-ai/harness/issues/1327
	_WARM = (tuple((importlib.import_module(m) for m in ('Df.Harness.App.AppManifestCatalog', 'Df.Harness.App.AppRegistry', 'Df.Harness.Aspect.StageAdapter', 'Df.Harness.Command.CommandParser', 'Df.Harness.Command.ShellWriteTargetInspector', 'Df.Harness.Completion.CompactionHashVerifier', 'Df.Harness.Gate.FreestyleReadOnlyGuard', 'Df.Harness.Gate.HookWorkspaceLocator', 'Df.Harness.Gate.ReviewerIsolationPreToolGate', 'Df.Harness.Issue.TurnScopeResolver', 'Df.Harness.Path.Registry', 'Df.Harness.Tdd.CodeClassifier', 'Df.Harness.Tdd.CommandInspector', 'Df.Harness.lib.path_resolve', 'Df.Harness.lib.storage', 'agent_tools.gates.reviewer_isolation', 'agent_tools.path_registry'))), importlib.import_module('Df.Harness.Tdd.CodeClassifier').CodeClassifier.is_software_code_file(Path('a.py')), importlib.import_module('Df.Harness.Command.CommandParser').CommandParser.parse_all('python harness.py demo-push'), importlib.import_module('Df.Harness.Tdd.CommandInspector').CommandInspector.shell_write_targets('echo a'), AppBoundarySpecification.evaluate_source('x = 1\n', rel_path='scripts/a.py'), CommandRegexBanSpecification.evaluate_source('x = 1\n', rel_path='scripts/a.py'), NlParserBanSpecification.evaluate_source('x = 1\n', rel_path='scripts/a.py'), sqlite3.connect(':memory:').close())
	# 2026-12-30
	# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
	# https://github.com/dmitry-ai/harness/issues/1327
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		proj, prim, binding, c1_log, c2_log = self._SEEDS['t1']
		p_pay = {'conversationId': self._CID, 'cwd': str(proj)}
		c1_pay = {'conversationId': self._CHILD1, 'cwd': str(proj), 'transcriptPath': str(c1_log)}
		c2_pay = {'conversationId': self._CHILD2, 'cwd': str(proj), 'transcriptPath': str(c2_log)}
		res_fn = lambda pay, **_k: binding if self._CID == str((pay or {}).get('conversationId') or '').lower() else None
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', side_effect=res_fn), patch('Df.Harness.lib.storage.dfh_locked', lambda *_a, **_k: nullcontext()):
			OnDemandRuleReadGate.record_allowed_read(str(prim / 'rules/11-code-formatting.md'), {}, p_pay)
			self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/a.py')}, p_pay, primary=prim))
			self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/b.py')}, c1_pay, primary=prim) or ''))
			self.assertTrue(OnDemandRuleReadGate.record_allowed_read(str(prim / 'rules/11-code-formatting.md'), {}, c1_pay))
			self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/b.py')}, c1_pay, primary=prim))
			self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/c.py')}, c2_pay, primary=prim) or ''))
	# 2026-12-27
	# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
	# https://github.com/dmitry-ai/harness/issues/1137
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		proj, prim, binding, oc_db = self._SEEDS['t10']
		tdir = binding['turns_dir']
		(tdir / 'ses_child1-active-context.json').write_text(json.dumps({'canon_root': str(proj), 'conversation_id': 'ses_child1', 'db_path': str(oc_db), 'role': 'child', 'turns_dir': str(tdir)}), encoding='utf-8')
		p_oc = {**binding, 'db_path': oc_db, 'native_start_step': 1, 'platform': 'opencode', 'session_id': 'ses_prim1'}
		res_fn = lambda pay, **_k: p_oc if 'ses_prim1' == str((pay or {}).get('sessionId') or '') else (binding if self._CID == str((pay or {}).get('conversationId') or '').lower() else None)
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', side_effect=res_fn), patch('Df.Harness.lib.storage.dfh_locked', lambda *_a, **_k: nullcontext()), patch.dict('os.environ', {'ANTIGRAVITY_CONVERSATION_ID': '', 'ANTIGRAVITY_TRAJECTORY_ID': '', 'OPENCODE_DB_PATH': ''}, clear=False):
			out_oc = WorktreeCreator.attach_code_rules({'main_repo': str(proj), 'valid': True}, include_code_rules=True, primary=prim, conversation_id='ses_child1')
			self.assertTrue(out_oc['code_rules_precredited'])
			self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write', {'file_path': str(proj / 'scripts/b.py')}, {'cwd': str(proj), 'dbPath': str(oc_db), 'sessionId': 'ses_child1'}, primary=prim))
		seen_plats: list[str] = []
		cx_res = lambda p, c: (seen_plats.append(p), self._CID)[1]
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', side_effect=res_fn), patch('Df.Harness.lib.storage.dfh_locked', lambda *_a, **_k: nullcontext()), patch('Df.Harness.Gate.HookWorkspaceLocator.HookWorkspaceLocator.active_backend', return_value=None), patch('Df.Harness.Issue.TurnScopeResolver.TurnScopeResolver.resolve_primary_cid', side_effect=cx_res), patch.dict('os.environ', {'ANTIGRAVITY_CONVERSATION_ID': '', 'ANTIGRAVITY_TRAJECTORY_ID': '', 'CODEX_THREAD_ID': self._CHILD1}, clear=False):
			self.assertTrue(WorktreeCreator.attach_code_rules({'main_repo': str(proj), 'valid': True}, include_code_rules=True, primary=prim)['code_rules_precredited'])
		self.assertEqual(['codex'], seen_plats)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		proj, prim, binding, oc_db = self._SEEDS['t2']
		p_bind = {**binding, 'db_path': oc_db, 'native_start_step': 1, 'platform': 'opencode', 'session_id': 'ses_prim1'}
		p_pay = {'cwd': str(proj), 'dbPath': str(oc_db), 'sessionId': 'ses_prim1'}
		c_pay = {'cwd': str(proj), 'dbPath': str(oc_db), 'sessionId': 'ses_child1'}
		res_fn = lambda pay, **_k: p_bind if 'ses_prim1' == str((pay or {}).get('sessionId') or '') else None
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', side_effect=res_fn), patch('Df.Harness.lib.storage.dfh_locked', lambda *_a, **_k: nullcontext()):
			OnDemandRuleReadGate.record_allowed_read(str(prim / 'rules/11-code-formatting.md'), {}, p_pay)
			self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write', {'file_path': str(proj / 'scripts/b.py')}, c_pay, primary=prim) or ''))
			self.assertTrue(OnDemandRuleReadGate.record_allowed_read(str(prim / 'rules/11-code-formatting.md'), {}, c_pay))
			self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write', {'file_path': str(proj / 'scripts/b.py')}, c_pay, primary=prim))
			with closing(sqlite3.connect(oc_db)) as conn:
				conn.execute('PRAGMA synchronous = OFF')
				conn.execute("INSERT INTO session_message VALUES ('ses_child1', 'compaction', 9)")
				conn.commit()
			self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write', {'file_path': str(proj / 'scripts/b.py')}, c_pay, primary=prim) or ''))
			self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write', {'file_path': str(proj / 'scripts/a.py')}, p_pay, primary=prim))
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		base, _, _, binding = self._SEEDS['t3']
		p_log, c_log = (base / 'p.jsonl', base / 'c.jsonl')
		p_log.write_text('{"step_index": 1, "type": "USER_INPUT"}\n{"step_index": 5, "type": "CHECKPOINT"}\n{"step_index": 6, "type": "GENERIC"}\n', encoding='utf-8')
		c_log.write_text('{"step_index": 1, "type": "USER_INPUT"}\n', encoding='utf-8')
		p_b, c_b = ({**binding, 'actor_id': self._CID, 'is_child': False, 'log_file': p_log}, {**binding, 'actor_id': self._CHILD1, 'is_child': True, 'log_file': c_log})
		tdir, tk = (binding['turns_dir'], binding['turn_key'])
		with patch('Df.Harness.Hook.TraceEventCache.TraceEventCache', side_effect=AssertionError('no full scan')), TranscriptSpanReader.session():
			self.assertEqual((5, 5), (RuleReadWindowStore.current_watermark(tdir, tk, binding=p_b), RuleReadWindowStore.current_watermark(tdir, tk, binding=p_b)))
			p_log.write_text(p_log.read_text(encoding='utf-8') + '{"step_index": 12, "type": "CHECKPOINT"}\n', encoding='utf-8')
			self.assertEqual(12, RuleReadWindowStore.current_watermark(tdir, tk, binding=p_b))
			p_log.write_text(p_log.read_text(encoding='utf-8') + '{"step_index": 13, "type": "USER_INPUT"}\n', encoding='utf-8')
			self.assertEqual(0, RuleReadWindowStore.current_watermark(tdir, tk, binding=p_b))
			(tdir / f'{tk}-checkpoint-recovery.json').write_text(json.dumps({'covered_checkpoint_step': 77}), encoding='utf-8')
			self.assertEqual((77, 0), (RuleReadWindowStore.current_watermark(tdir, tk, binding=p_b), RuleReadWindowStore.current_watermark(tdir, tk, binding=c_b)))
			c_log.write_text(c_log.read_text(encoding='utf-8') + '{"step_index": 8, "type": "CHECKPOINT"}\n', encoding='utf-8')
			self.assertEqual(8, RuleReadWindowStore.current_watermark(tdir, tk, binding=c_b))
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		proj, prim, binding = self._SEEDS['t4']
		pay, reg = ({'conversationId': self._CID, 'cwd': str(proj)}, PreToolRegistry())
		self.assertTrue(odr_gate._should_delegate('write_file', {'Path': str(proj / 'CMakeLists.txt')}, pay) and odr_gate._should_delegate('run_command', {'CommandLine': 'echo x > scripts/a.py'}, pay) and odr_gate._should_delegate('run_command', {'CommandLine': 'python harness.py demo-push'}, pay))
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=binding), patch('Df.Harness.lib.storage.dfh_locked', lambda *_a, **_k: nullcontext()):
			self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'CMakeLists.txt')}, pay, primary=prim) or ''))
			self.assertIn('24-demo-code.md', str(OnDemandRuleReadGate.check_pre_tool('run_command', {'CommandLine': 'echo x > scripts/a.py'}, pay, primary=prim) or ''))
			self.assertIn('25-demo-deploy.md', str(OnDemandRuleReadGate.check_pre_tool('run_command', {'CommandLine': 'python harness.py demo-push'}, pay, primary=prim) or ''))
			with patch.object(PreToolRegistry, 'discover', return_value=[]):
				self.assertEqual('allow', reg.run('view_file', {'AbsolutePath': str(prim / 'rules/11-code-formatting.md')}, pay, record_stall=False)['decision'])
				self.assertEqual('allow', reg.run('ide_view_file', {'Path': str(prim / 'apps/demo/rules/24-demo-code.md')}, pay, record_stall=False)['decision'])
				self.assertEqual('allow', reg.run('mcp_fs_read_file', {'Path': str(prim / 'apps/demo/rules/25-demo-deploy.md')}, pay, record_stall=False)['decision'])
			self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'CMakeLists.txt')}, pay, primary=prim))
			self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('run_command', {'CommandLine': 'echo x > scripts/a.py'}, pay, primary=prim))
			self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('run_command', {'CommandLine': 'python harness.py demo-push'}, pay, primary=prim))
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		rel = 'scripts/Df/Harness/Gate/RuleReadWindowStore.py'
		src = (self._WT / rel).read_text(encoding='utf-8')
		self.assertEqual([], AppBoundarySpecification.evaluate_source(src, rel_path=rel), rel)
		self.assertEqual([], CommandRegexBanSpecification.evaluate_source(src, rel_path=rel), rel)
		self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=rel), rel)
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		base, proj, prim, binding, c1_log = self._SEEDS['t6']
		c1_log.with_name('transcript_full.jsonl').write_text('{"step_index": 1, "type": "USER_INPUT"}\n{"step_index": 15, "type": "CHECKPOINT"}\n{"step_index": 16, "type": "USER_INPUT"}\n', encoding='utf-8')
		p_bind = {**binding, 'backend': base / 'ag_be'}
		res_fn = lambda pay, **_k: p_bind if self._CID == str((pay or {}).get('conversationId') or '').lower() else None
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', side_effect=res_fn), patch('Df.Harness.Gate.HookWorkspaceLocator.HookWorkspaceLocator.active_backend', return_value=base / 'ag_be'):
			b_with = RuleReadWindowStore.resolve_actor_binding({'conversationId': self._CHILD1, 'cwd': str(proj), 'transcriptPath': str(c1_log)})
			b_bare = RuleReadWindowStore.resolve_actor_binding({'conversationId': self._CHILD1, 'cwd': str(proj)})
			self.assertTrue(None is not b_with and None is not b_bare)
			self.assertEqual(('transcript_full.jsonl', 'transcript_full.jsonl'), (Path(b_with['log_file']).name, Path(b_bare['log_file']).name))
			self.assertEqual((15, 15), (RuleReadWindowStore.from_binding(b_with).watermark(b_with), RuleReadWindowStore.from_binding(b_bare).watermark(b_bare)))
			RuleReadWindowStore.from_binding(b_bare).record_read('rules/11-code-formatting.md', watermark=0)
			self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/x.py')}, {'conversationId': self._CHILD1, 'cwd': str(proj)}, primary=prim) or ''))
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		pay = {'conversationId': self._CID}
		for cmd in ('cp.exe a.py b.py', 'C:/tools/cygwin/bin/cp.exe a.py b.py', 'mv.exe a.py b.py', 'cp.cmd a.py b.py', 'mv.bat a.py b.py', 'cp\ta.py\tb.py', 'python -c"open (\'scripts/a.py\', \'w\')"', 'python -Ic "open (\'scripts/a.py\', \'w\')"', "@'\nopen ('scripts/a.py', 'w')\n'@ | python -"):
			self.assertTrue(odr_gate._should_delegate('run_command', {'CommandLine': cmd}, pay), cmd)
		self.assertFalse(odr_gate._should_delegate('run_command', {'CommandLine': 'pytest -x'}, pay) or odr_gate._should_delegate('run_command', {'CommandLine': 'git status'}, pay))
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		binding, oc_db = self._SEEDS['t7']
		with closing(sqlite3.connect(oc_db)) as conn:
			conn.execute('PRAGMA synchronous = OFF')
			conn.executemany('INSERT INTO session_message VALUES (?, ?, ?)', [('ses_child1', 'compaction', 9), ('ses_child1', 'user', 10)])
			conn.commit()
		oc_b = {**binding, 'actor_id': 'ses_child1', 'db_path': oc_db, 'is_child': True, 'native_start_step': None, 'platform': 'opencode', 'session_id': 'ses_child1'}
		self.assertEqual(9, RuleReadWindowStore.current_watermark(binding['turns_dir'], binding['turn_key'], binding=oc_b))
		rows = [{'step_index': 1, 'type': 'USER_INPUT'}, {'step_index': 7, 'type': 'CHECKPOINT'}, {'step_index': 8, 'type': 'USER_INPUT'}]
		self.assertEqual((7, 0), (RuleReadWindowStore.current_watermark(binding['turns_dir'], binding['turn_key'], binding={**binding, 'is_child': True, 'rows': rows}), RuleReadWindowStore.current_watermark(binding['turns_dir'], binding['turn_key'], binding={**binding, 'is_child': False, 'rows': rows})))
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		for rel in ('scripts/Df/Harness/Gate/OnDemandRuleReadGate.py', 'scripts/agent_tools/gates/on_demand_rule_read.py'):
			src = (self._WT / rel).read_text(encoding='utf-8')
			self.assertEqual([], AppBoundarySpecification.evaluate_source(src, rel_path=rel), rel)
			self.assertEqual([], CommandRegexBanSpecification.evaluate_source(src, rel_path=rel), rel)
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=rel), rel)
	# 2026-12-27
	# "Extend WorktreeCreator code-rule pre-credit for active apps and calling actors":
	# https://github.com/dmitry-ai/harness/issues/1137
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2026-12-30
		# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
		# https://github.com/dmitry-ai/harness/issues/1327
		proj, prim, binding, be, c1_log, c2_log = self._SEEDS['t9']
		p_bind, par_map = ({**binding, 'backend': be}, {self._CHILD1: self._CID, self._CHILD2: self._CID})
		res_fn = lambda pay, **_k: p_bind if self._CID == str((pay or {}).get('conversationId') or '').lower() else None
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', side_effect=res_fn), patch('Df.Harness.lib.storage.dfh_locked', lambda *_a, **_k: nullcontext()), patch('Df.Harness.Gate.HookWorkspaceLocator.HookWorkspaceLocator.active_backend', return_value=be), patch('Df.Harness.Gate.HookWorkspaceLocator.HookWorkspaceLocator.summary_parent_cid', side_effect=lambda _b, c: par_map.get(c)):
			out_p = WorktreeCreator.attach_code_rules({'main_repo': str(proj), 'valid': True}, include_code_rules=True, primary=prim, conversation_id=self._CID)
			rids = [r['rule_id'] for r in out_p['code_rules_digest'].get('rules', [])]
			self.assertEqual(['rules/11-code-formatting.md', 'apps/demo/rules/24-demo-code.md'], rids)
			self.assertTrue(out_p['code_rules_precredited'] and 'rules/11-code-formatting.md' == out_p['code_rules_digest']['rule_id'])
			self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/a.py')}, {'conversationId': self._CID, 'cwd': str(proj)}, primary=prim))
			self.assertIn('24-demo-code.md', str(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/b.py')}, {'conversationId': self._CHILD1, 'cwd': str(proj), 'transcriptPath': str(c1_log)}, primary=prim) or ''))
			out_c = WorktreeCreator.attach_code_rules({'main_repo': str(proj), 'valid': True}, include_code_rules=True, primary=prim, conversation_id=self._CHILD1)
			self.assertTrue(out_c['code_rules_precredited'])
			self.assertIsNone(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/b.py')}, {'conversationId': self._CHILD1, 'cwd': str(proj), 'transcriptPath': str(c1_log)}, primary=prim))
			self.assertIn('11-code-formatting.md', str(OnDemandRuleReadGate.check_pre_tool('write_file', {'Path': str(proj / 'scripts/c.py')}, {'conversationId': self._CHILD2, 'cwd': str(proj), 'transcriptPath': str(c2_log)}, primary=prim) or ''))
	# 2026-12-30
	# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
	# https://github.com/dmitry-ai/harness/issues/1327
	# @used-by tests/81–100/98.py
	@classmethod
	def _build_seeds(cls) -> dict[str, tuple]:
		b1, b2, b3, b4, b6, b7, b9, b10 = (cls._tmp_root(n) for n in ('t1', 't2', 't3', 't4', 't6', 't7', 't9', 't10'))
		p1, m1, d1 = cls._seed_base(b1)
		c1, c2 = cls._seed_ag_children(b1)
		p2, m2, d2 = cls._seed_base(b2)
		p3, m3, d3 = cls._seed_base(b3)
		p4, m4, d4 = cls._seed_base(b4, with_demo=True)
		(p4 / '\ua616/project.json').write_text(json.dumps({'apps': ['demo']}), encoding='utf-8')
		p6, m6, d6 = cls._seed_base(b6)
		p7, m7, d7 = cls._seed_base(b7)
		p9, m9, d9 = cls._seed_base(b9, with_demo=True)
		(p9 / '\ua616/project.json').write_text(json.dumps({'apps': ['demo']}), encoding='utf-8')
		be9, l1, l2 = (p9.parent / 'ag_be', p9.parent / f'ag_be/brain/{cls._CHILD1}/.system_generated/logs/transcript.jsonl', p9.parent / f'ag_be/brain/{cls._CHILD2}/.system_generated/logs/transcript.jsonl')
		l1.parent.mkdir(parents=True)
		l1.write_text('{"step_index": 1, "type": "USER_INPUT"}\n{"step_index": 11, "type": "CHECKPOINT"}\n', encoding='utf-8')
		p10, m10, d10 = cls._seed_base(b10)
		return {'t1': (p1, m1, d1, c1, c2), 't10': (p10, m10, d10, cls._seed_oc_db(b10 / 'opencode.db')), 't2': (p2, m2, d2, cls._seed_oc_db(b2 / 'opencode.db')), 't3': (b3, p3, m3, d3), 't4': (p4, m4, d4), 't6': (b6, p6, m6, d6, cls._seed_ag_children(b6)[0]), 't7': (d7, cls._seed_oc_db(b7 / 'opencode.db')), 't9': (p9, m9, d9, be9, l1, l2)}
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`T98._build_seeds()`
	@classmethod
	def _seed_ag_children(cls, base: Path) -> tuple[Path, Path]:
		be = base / 'ag_be'
		be.mkdir(parents=True)
		with closing(sqlite3.connect(be / 'conversation_summaries.db')) as conn:
			conn.execute('PRAGMA synchronous = OFF')
			conn.execute('PRAGMA journal_mode = MEMORY')
			conn.execute('CREATE TABLE conversation_summaries (conversation_id TEXT, parent_conversation_id TEXT)')
			conn.executemany('INSERT INTO conversation_summaries VALUES (?, ?)', [(cls._CHILD1, cls._CID), (cls._CHILD2, cls._CID)])
			conn.commit()
		logs = tuple((be / f'brain/{cid}/.system_generated/logs/transcript.jsonl' for cid in (cls._CHILD1, cls._CHILD2)))
		for lf in logs:
			lf.parent.mkdir(parents=True)
			lf.write_text('{"step_index": 1, "type": "USER_INPUT"}\n', encoding='utf-8')
		return logs
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`T98._build_seeds()`
	@classmethod
	def _seed_base(cls, base: Path, *, with_demo: bool=False) -> tuple[Path, Path, dict]:
		proj, prim = (base / 'proj', base / 'prim')
		tdir = proj / '\ua616/data/turns'
		for d in (tdir, prim / 'rules', proj / 'scripts'):
			d.mkdir(parents=True, exist_ok=True)
		(prim / 'rules/11-code-formatting.md').write_text('---\ntrigger: model_decision\ndescription: "Code"\n---\n# Code\n## CODE-1\nTabs.\n', encoding='utf-8', newline='\n')
		if with_demo:
			(prim / 'apps/demo/rules').mkdir(parents=True, exist_ok=True)
			(prim / 'apps/demo/rules/24-demo-code.md').write_text('---\ntrigger: model_decision\ndescription: "Demo code"\n---\n# Code\n', encoding='utf-8', newline='\n')
			(prim / 'apps/demo/rules/25-demo-deploy.md').write_text('---\ntrigger: model_decision\ndescription: "Demo deploy"\n---\n# Deploy\n', encoding='utf-8', newline='\n')
			(prim / 'apps/demo/app.json').write_text(json.dumps({'aspects': [], 'deploy_rules': ['rules/25-demo-deploy.md'], 'deploy_subcommands': ['demo-push'], 'entrypoints': {}, 'id': 'demo', 'rules_dir': 'rules', 'schema_version': 1, 'skills_dir': 'skills'}), encoding='utf-8')
		tk = 'a' * 40
		(tdir / f'{tk}.json').write_text(json.dumps({'conversation_id': cls._CID, 'key': tk, 'status': 'open'}), encoding='utf-8')
		(tdir / f'{cls._CID}-active-context.json').write_text(json.dumps({'canon_root': str(proj), 'conversation_id': cls._CID, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(tdir)}), encoding='utf-8')
		return (proj, prim, {'canon_root': proj, 'log_file': None, 'rows': [], 'session_id': cls._CID, 'turn_id': f'ag-{cls._CID}-1', 'turn_key': tk, 'turns_dir': tdir})
	# 2026-12-27
	# "Isolate per-actor rule-read windows in OnDemandRuleReadGate via RuleReadWindowStore":
	# https://github.com/dmitry-ai/harness/issues/1112
	# @used-by :meth:`T98._build_seeds()`
	@staticmethod
	def _seed_oc_db(db_p: Path) -> Path:
		with closing(sqlite3.connect(db_p)) as conn:
			conn.execute('PRAGMA synchronous = OFF')
			conn.execute('PRAGMA journal_mode = MEMORY')
			conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, parent_id TEXT)')
			conn.execute('CREATE TABLE session_message (session_id TEXT, type TEXT, seq INTEGER)')
			conn.executemany('INSERT INTO session_v2 VALUES (?, ?)', [('ses_prim1', None), ('ses_child1', 'ses_prim1')])
			conn.executemany('INSERT INTO session_message VALUES (?, ?, ?)', [('ses_prim1', 'user', 1), ('ses_child1', 'user', 1)])
			conn.commit()
		return db_p
	# 2026-12-30
	# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
	# https://github.com/dmitry-ai/harness/issues/1327
	# @used-by :meth:`T98._build_seeds()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
# 2026-12-30
# "Eliminate per-test TemporaryDirectory cleanup spikes in T58, T98":
# https://github.com/dmitry-ai/harness/issues/1327
T98._SEEDS = T98._build_seeds()