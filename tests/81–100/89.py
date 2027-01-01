# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Arch.PreflightSourceGuards import PreflightSourceGuards
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
from Df.Harness.Gate.CodeSizePreToolGate import CodeSizePreToolGate
from Df.Harness.Gate.CodeSizeStagedGate import CodeSizeStagedGate
from Df.Harness.Gate.PythonIntegrity import PythonIntegrity
# 2026-12-27
# "Forward explicit TurnAspectPolicy from RepoGate into CodeSizeStagedGate":
# https://github.com/dmitry-ai/harness/issues/1086
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.lib import code_size_ops, hook_budget_ops
from agent_tools.code_size_gate import check_python_size_violations, verify_staged_code_size_ratchet
from agent_tools.python_integrity import verify_touched_python_files, verify_worktree_python_changes
# 2027-01-01
# "Pre-warm lazy GIT_STAGED_ASPECT_IDS modules in PrePrepareStaticGate tests":
# https://github.com/dmitry-ai/harness/issues/1624
import importlib
import tempfile
import unittest
# 2026-12-27
# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
# https://github.com/dmitry-ai/harness/issues/1074
class T89(unittest.TestCase):
	_BIG_FN = 'def big(x):\n' + ''.join((f'\tx = x + {i}\n' for i in range(22))) + '\treturn x\n'
	_P6_FN = 'def six(a, b, c, d, e, f):\n\treturn a\n'
	_WT = Path(__file__).resolve().parents[2]
	# 2027-01-01
	# "Pre-warm lazy GIT_STAGED_ASPECT_IDS modules in PrePrepareStaticGate tests":
	# https://github.com/dmitry-ai/harness/issues/1624
	_WARM = (AspectCatalog.build_registry(), hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]), *(importlib.import_module(s.module_path) for s in AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS).all_specs() if s.module_path))
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		spec = AspectCatalog.default_registry().get('code4.func_params')
		self.assertIsNotNone(spec)
		desc_l = spec.description.lower()
		for tok in ('python', 'php', 'java'):
			self.assertIn(tok, desc_l)
		self.assertEqual([], code_size_ops.dfh_check_python_size('scripts/p6.py', self._P6_FN))
		self.assertTrue(code_size_ops.dfh_check_python_size('scripts/big.py', self._BIG_FN))
		self.assertTrue(code_size_ops.dfh_check_python_budget('scripts/p6.py', self._P6_FN))
		chk_p6 = CodeSizeChecker('scripts/p6.py', self._P6_FN)
		chk_big = CodeSizeChecker('scripts/big.py', self._BIG_FN)
		self.assertEqual([], chk_p6.check(check_size=True, check_params=False))
		self.assertTrue(chk_p6.check(check_size=False, check_params=True))
		self.assertTrue(chk_big.check(check_size=True, check_params=False))
		self.assertEqual([], chk_big.check(check_size=False, check_params=True))
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		p_waive = TurnAspectPolicy(grants={'code4.func_params': frozenset({'code_file'})}, policy_sha256='p1')
		s_waive = TurnAspectPolicy(grants={'gate.code_size': frozenset({'code_file'})}, policy_sha256='s1')
		gate = CodeSizePreToolGate()
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			fp = repo / 'scripts/demo.py'
			fp.parent.mkdir(parents=True)
			pl = {'conversationId': 'conv-1', 'cwd': str(repo)}
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=p_waive) as m_pol:
					self.assertIsNone(gate.check('write_file', {'Path': str(fp), 'Content': self._P6_FN}, pl))
					self.assertIn('SLOC', str(gate.check('write_file', {'Path': str(fp), 'Content': self._BIG_FN}, pl) or ''))
					self.assertGreaterEqual(m_pol.call_count, 2)
				with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=s_waive):
					self.assertIsNone(gate.check('write_file', {'Path': str(fp), 'Content': self._BIG_FN}, pl))
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		p_waive = TurnAspectPolicy(grants={'code4.func_params': frozenset({'code_file'})}, policy_sha256='p2')
		s_waive = TurnAspectPolicy(grants={'gate.code_size': frozenset({'code_file'})}, policy_sha256='s2')
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			(repo / 'scripts').mkdir()
			(repo / 'scripts/p6.py').write_text(self._P6_FN, encoding='utf-8')
			(repo / 'scripts/big.py').write_text(self._BIG_FN, encoding='utf-8')
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				self.assertEqual([], CodeSizeStagedGate(repo, ['scripts/p6.py'], use_index=False, policy=p_waive).verify())
				self.assertTrue(CodeSizeStagedGate(repo, ['scripts/big.py'], use_index=False, policy=p_waive).verify())
				self.assertEqual([], CodeSizeStagedGate(repo, ['scripts/big.py'], use_index=False, policy=s_waive).verify())
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=p_waive):
					self.assertEqual([], CodeSizeStagedGate(repo, ['scripts/p6.py'], use_index=False).verify())
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		p_waive = TurnAspectPolicy(grants={'code4.func_params': frozenset({'code_file'})}, policy_sha256='p3')
		s_waive = TurnAspectPolicy(grants={'gate.code_size': frozenset({'code_file'})}, policy_sha256='s3')
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'scripts').mkdir()
			(repo / 'scripts/p6.py').write_text(self._P6_FN, encoding='utf-8')
			(repo / 'scripts/big.py').write_text(self._BIG_FN, encoding='utf-8')
			with patch.object(Enforcement, 'git_head_text', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				self.assertTrue(PythonIntegrity.verify_touched(repo, ['scripts/p6.py']))
				self.assertEqual([], PythonIntegrity.verify_touched(repo, ['scripts/p6.py'], policy=p_waive))
				self.assertTrue(PythonIntegrity.verify_touched(repo, ['scripts/big.py'], policy=p_waive))
				self.assertEqual([], PythonIntegrity.verify_touched(repo, ['scripts/big.py'], policy=s_waive))
			with patch('Df.Harness.Gate.PythonIntegrity.df_git_read_text', return_value='scripts/p6.py\x00scripts/big.py\x00'), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={}):
				self.assertEqual([], PythonIntegrity.verify_worktree(repo, 'main', policy=s_waive))
				self.assertEqual(1, len(PythonIntegrity.verify_worktree(repo, 'main', policy=p_waive)))
				with patch.object(StageAdapter, 'resolve_live_policy', return_value=p_waive):
					self.assertEqual(1, len(PythonIntegrity.verify_worktree(repo, 'main')))
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		p_waive = TurnAspectPolicy(grants={'code4.func_params': frozenset({'code_file'})}, policy_sha256='p4')
		nl_waive = TurnAspectPolicy(grants={'staged.ast_guards': frozenset({'code_file'})}, policy_sha256='n4')
		nl_src = "import re\nclass NlDemo:\n\tdef run(self, s):\n\t\treturn re.search(r'(?:разреш|отключ)\\s+гейт', s)\n"
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			for rel, src in (('scripts/p6.py', self._P6_FN), ('scripts/big.py', self._BIG_FN), ('scripts/Df/Harness/Gate/NlDemo.py', nl_src)):
				fp = repo / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(src, encoding='utf-8')
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				self.assertFalse(PrePrepareStaticGate.check('code_diff', repo=repo, root=repo, target_rels=['scripts/p6.py'])['valid'])
				self.assertTrue(any(('NlParserBanSpecification' in v for v in PrePrepareStaticGate.check('code_diff', repo=repo, root=repo, target_rels=['scripts/Df/Harness/Gate/NlDemo.py'])['violations'])))
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=p_waive):
				self.assertTrue(PrePrepareStaticGate.check('code_diff', repo=repo, root=repo, target_rels=['scripts/p6.py'])['valid'])
				self.assertFalse(PrePrepareStaticGate.check('code_diff', repo=repo, root=repo, target_rels=['scripts/big.py'])['valid'])
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=nl_waive):
				self.assertTrue(PrePrepareStaticGate.check('code_diff', repo=repo, root=repo, target_rels=['scripts/Df/Harness/Gate/NlDemo.py'])['valid'])
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		p_waive = TurnAspectPolicy(grants={'code4.func_params': frozenset({'code_file'})}, policy_sha256='p5')
		php5 = '<?php\nfunction bad($a, $b, $c, $d, $e) {}\n'
		php4 = '<?php\nfunction bad($a, $b, $c, $d) {}\n'
		self.assertTrue(PreflightSourceGuards.is_ratchet_target('app/Bad.php'))
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			fp = repo / 'app/Bad.php'
			fp.parent.mkdir(parents=True)
			fp.write_text(php5, encoding='utf-8')
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(PrePrepareStaticGate, '_PrePrepareStaticGate__git_lines', side_effect=[['aaa'], ['bbb'], ['main']]), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={'main:app/Bad.php': php4}) as m_b:
				res_bad = PrePrepareStaticGate.check('code_diff', repo=repo, root=repo, target_rels=['app/Bad.php'])
			self.assertEqual((1, False), (m_b.call_count, res_bad['valid']))
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				self.assertTrue(PrePrepareStaticGate.check('code_diff', repo=repo, root=repo, target_rels=['app/Bad.php'], base_texts={'app/Bad.php': php5})['valid'])
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=p_waive):
				self.assertTrue(PrePrepareStaticGate.check('code_diff', repo=repo, root=repo, target_rels=['app/Bad.php'], base_texts={'app/Bad.php': php4})['valid'])
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
	# 2026-12-27
	# "Forward explicit TurnAspectPolicy from RepoGate into CodeSizeStagedGate":
	# https://github.com/dmitry-ai/harness/issues/1086
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		p_waive = TurnAspectPolicy(grants={'code4.func_params': frozenset({'code_file'})}, policy_sha256='rg1')
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / '.git').mkdir()
			(repo / 'scripts').mkdir()
			(repo / 'scripts/p6.py').write_text(self._P6_FN, encoding='utf-8')
			(repo / 'scripts/big.py').write_text(self._BIG_FN, encoding='utf-8')
			rg = RepoGate(repo)
			with patch.object(Enforcement, 'git_head_text', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()), patch.object(rg, 'verify_issue_workflow'), patch.object(rg, 'verify_tdd_commit'), patch.object(StagedGates, 'verify', return_value=[]):
				self.assertEqual([], verify_staged_code_size_ratchet(repo, ['scripts/p6.py'], use_index=False, policy=p_waive))
				rg.verify_agent_staged(['scripts/p6.py'], use_index=False, policy=p_waive)
				with self.assertRaises(ValueError):
					rg.verify_agent_staged(['scripts/big.py'], use_index=False, policy=p_waive)
	# 2026-12-29
	# "Forward TurnAspectPolicy in PreflightSourceGuards and PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1216
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		p_waive = TurnAspectPolicy(grants={'code4.func_params': frozenset({'code_file'})}, policy_sha256='p9')
		a_waive = TurnAspectPolicy(grants={'gate.arch_audit': frozenset({'code_file'})}, policy_sha256='a9')
		two_cls = 'class A:\n\tpass\nclass B:\n\tpass\n'
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			for rel, src in (('scripts/p6.py', self._P6_FN), ('scripts/Df/Harness/Arch/TwoCls.py', two_cls)):
				fp = repo / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(src, encoding='utf-8')
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()) as m_pol:
				self.assertTrue(PreflightSourceGuards.is_aspect_waived(repo, repo, ('gate.arch_audit',), policy=a_waive))
				self.assertEqual(([], False), PreflightSourceGuards.evaluate_python_modules(repo, ['scripts/Df/Harness/Arch/TwoCls.py'], {'policy': a_waive, 'root': repo}))
				self.assertEqual([], PreflightSourceGuards.evaluate_targets(repo, ['scripts/p6.py'], {'policy': p_waive, 'root': repo}))
				self.assertEqual(0, m_pol.call_count)
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=a_waive) as m_once:
				res = PrePrepareStaticGate.check('code_diff', repo=repo, root=repo, target_rels=['scripts/Df/Harness/Arch/TwoCls.py'])
			self.assertEqual((1, True), (m_once.call_count, res['valid']))
	# 2026-12-29
	# "Forward TurnAspectPolicy in CodeSizeChecker and code_size_gate":
	# https://github.com/dmitry-ai/harness/issues/1217
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		p_waive = TurnAspectPolicy(grants={'code4.func_params': frozenset({'code_file'})}, policy_sha256='p10')
		s_waive = TurnAspectPolicy(grants={'gate.code_size': frozenset({'code_file'})}, policy_sha256='s10')
		m_waive = TurnAspectPolicy(grants={'gate.code_size': frozenset({'markdown_file'})}, policy_sha256='m10')
		self.assertEqual([], CodeSizeChecker('scripts/p6.py', self._P6_FN).check(policy=p_waive))
		self.assertTrue(CodeSizeChecker('scripts/big.py', self._BIG_FN).check(policy=p_waive))
		self.assertEqual([], CodeSizeChecker('scripts/big.py', self._BIG_FN).check(policy=s_waive))
		self.assertEqual([], CodeSizeChecker('scripts/p6.py', self._P6_FN).check(policy=s_waive))
		self.assertTrue(CodeSizeChecker('scripts/p6.py', self._P6_FN).check(policy=m_waive))
		self.assertEqual([], check_python_size_violations('scripts/p6.py', self._P6_FN, policy=p_waive))
		self.assertTrue(check_python_size_violations('scripts/big.py', self._BIG_FN, policy=p_waive))
		self.assertEqual([], check_python_size_violations('scripts/big.py', self._BIG_FN, policy=s_waive))
		self.assertEqual([], check_python_size_violations('scripts/p6.py', self._P6_FN, policy=s_waive))
	# 2026-12-29
	# "Forward TurnAspectPolicy in agent_tools python_integrity":
	# https://github.com/dmitry-ai/harness/issues/1219
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		p_waive = TurnAspectPolicy(grants={'code4.func_params': frozenset({'code_file'})}, policy_sha256='p11')
		s_waive = TurnAspectPolicy(grants={'gate.code_size': frozenset({'code_file'})}, policy_sha256='s11')
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			(repo / 'scripts').mkdir()
			(repo / 'scripts/p6.py').write_text(self._P6_FN, encoding='utf-8')
			(repo / 'scripts/big.py').write_text(self._BIG_FN, encoding='utf-8')
			with patch.object(Enforcement, 'git_head_text', return_value=None), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				self.assertEqual([], verify_touched_python_files(repo, ['scripts/p6.py'], policy=p_waive))
				self.assertTrue(verify_touched_python_files(repo, ['scripts/big.py'], policy=p_waive))
				self.assertEqual([], verify_touched_python_files(repo, ['scripts/big.py'], policy=s_waive))
			with patch('Df.Harness.Gate.PythonIntegrity.df_git_read_text', return_value='scripts/p6.py\x00scripts/big.py\x00'), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={}):
				self.assertEqual([], verify_worktree_python_changes(repo, 'main', policy=s_waive))
				self.assertEqual(1, len(verify_worktree_python_changes(repo, 'main', policy=p_waive)))
if '__main__' == __name__:
	unittest.main()