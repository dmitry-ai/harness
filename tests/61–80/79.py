# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.RepoLinkGate import RepoLinkGate
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Gate.XrefStagedGate import XrefStagedGate
from Df.Harness.Git.DiffPlanePuritySpecification import DiffPlanePuritySpecification
from Df.Harness.Tdd.DiffContract import DiffContract
import tempfile
import unittest
# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
# @used-by :mod:`unittest`
class T79(unittest.TestCase):
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			prod, doc_ok, doc_bad = ('scripts/Df/Harness/Arch/ArchReportContract.py', 'agents/arch-protocol.md', 'rules/03-language-lexicon.md')
			p_old, p_new = ("class ArchReportContract:\n\tCLASSES = frozenset({'missing_pattern'})\n", "class ArchReportContract:\n\tCLASSES = frozenset({'bundled_concerns', 'missing_pattern'})\n")
			blobs_ok = {f'HEAD:{prod}': p_old, f':{prod}': p_new, f'HEAD:{doc_ok}': '# Protocol\nCheck missing_pattern.\n', f':{doc_ok}': '# Protocol\nCheck missing_pattern and bundled_concerns.\n'}
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs_ok) as m_ok:
				self.assertEqual([], DiffPlanePuritySpecification.verify_staged(root, [prod, doc_ok], use_index=True))
			self.assertEqual(1, m_ok.call_count)
			blobs_bad = {f'HEAD:{prod}': p_old, f':{prod}': p_new, f'HEAD:{doc_bad}': '# Lexicon\nUse guillemets.\n', f':{doc_bad}': '# Lexicon\nUse Russian guillemets everywhere.\n'}
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs_bad) as m_bad:
				errs = DiffPlanePuritySpecification.verify_staged(root, [prod, doc_bad], use_index=True)
			self.assertEqual((1, 1), (m_bad.call_count, len(errs)))
			self.assertIn('UNRELATED_NORMATIVE_DOC_DIFF', errs[0])
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			(root / 'scripts/agent_tools').mkdir(parents=True)
			(root / 'scripts/agent_tools/wrap_alpha.py').write_text('from Df.Harness.Alpha.Parser import Parser\n', encoding='utf-8')
			prod, t_imp, t_wrap, t_bad, t_cmt = ('scripts/Df/Harness/Alpha/Parser.py', 'tests/1\u201320/1.py', 'tests/1\u201320/2.py', 'tests/1\u201320/10.py', 'tests/1\u201320/11.py')
			blobs = {f'HEAD:{prod}': 'class Parser:\n\tdef run(self):\n\t\treturn 1\n', f':{prod}': 'class Parser:\n\tdef run(self):\n\t\treturn 2\n', f'HEAD:{t_imp}': 'import unittest\n', f':{t_imp}': 'from Df.Harness.Alpha.Parser import Parser\nimport unittest\n', f'HEAD:{t_wrap}': 'import unittest\n', f':{t_wrap}': 'from agent_tools.wrap_alpha import Parser\nimport unittest\n', f'HEAD:{t_cmt}': 'from Df.Harness.Beta.Other import Other\n', f':{t_cmt}': '# @used-by :mod:`unittest`\nfrom Df.Harness.Beta.Other import Other\n', f'HEAD:{t_bad}': 'from Df.Harness.Beta.Other import Other\n', f':{t_bad}': 'from Df.Harness.Beta.Other import Other\nX = 2\n'}
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
				self.assertEqual([], DiffPlanePuritySpecification.verify_staged(root, [prod, t_imp, t_wrap, t_cmt], use_index=True))
				errs = DiffPlanePuritySpecification.verify_staged(root, [prod, t_bad], use_index=True)
			self.assertTrue(1 == len(errs) and 'UNRELATED_TEST_REFACTOR_DIFF' in errs[0])
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			prod = 'scripts/Df/Harness/Alpha/Parser.py'
			cmts = [f'scripts/Df/Harness/Alpha/M{i}.py' for i in range(21)]
			blobs = {f'HEAD:{prod}': 'x = 1\n', f':{prod}': 'x = 2\n'}
			for c in cmts:
				blobs[f'HEAD:{c}'] = 'y = 1\n'
				blobs[f':{c}'] = '# @used-by :meth:`Parser.run()`\ny = 1\n'
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
				self.assertEqual([], DiffPlanePuritySpecification.verify_staged(root, [prod, *cmts[:20]], use_index=True))
				errs = DiffPlanePuritySpecification.verify_staged(root, [prod, *cmts], use_index=True)
			self.assertTrue(1 == len(errs) and 'MIXED_BULK_COMMENT_AND_EXECUTABLE_COMMIT' in errs[0])
	# 2026-12-27 "Enforce single-pass staged diff plane purity in StagedGates": https://github.com/dmitry-ai/harness/issues/1053
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			prod, doc = ('scripts/Df/Harness/Alpha/Parser.py', 'rules/03-language-lexicon.md')
			for rel, txt in ((prod, '# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nclass Parser:\n\t# @used-by unused\n\tdef run(self) -> int:\n\t\treturn 1\n'), (doc, '# Lexicon\nUnrelated prose update.\n')):
				fp = root / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(txt, encoding='utf-8')
			with patch.object(RulesAuditor, 'verify_staged', return_value=[]), patch.object(RulesAuditor, 'verify_staged_semantic_ratchet', return_value=[]), patch.object(RepoLinkGate, 'verify_staged', return_value=[]), patch.object(XrefStagedGate, 'verify', return_value=[]), patch('Df.Harness.Gate.StagedGates.verify_staged_arch_audit', return_value=[]), patch.object(DiffContract, 'check_staged_mixed_commit_warning', side_effect=AssertionError('duplicate mixed check')):
				bad = StagedGates(root, [prod, doc], use_index=False, policy=TurnAspectPolicy.empty()).verify()
				self.assertTrue(any(('UNRELATED_NORMATIVE_DOC_DIFF' in e for e in bad)), bad)
				waive = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'any'})}, policy_sha256='w6')
				self.assertEqual([], StagedGates(root, [prod, doc], use_index=False, policy=waive).verify())
			self.assertTrue(callable(DiffContract.check_staged_mixed_commit_warning))
	# 2026-12-31
	# "Resolve C# and PowerShell test references in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1496
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			prod, t_cs, t_ps, bad_cs, bad_ps = ('scripts/shim/git_shim_launcher.cs', 'tests/shim/GitShimLauncherTest.cs', 'tests/shim/build.ps1', 'tests/shim/OtherTest.cs', 'tests/shim/other.ps1')
			blobs = {f'HEAD:{prod}': 'internal static class GitShimLauncher { }\n', f':{prod}': 'internal static class GitShimLauncher { int X() { return 1; } }\n', f'HEAD:{t_cs}': None, f':{t_cs}': 'class GitShimLauncherTest { void Run() { GitShimLauncher.X(); } }\n', f'HEAD:{t_ps}': None, f':{t_ps}': '& csc.exe scripts\\shim\\git_shim_launcher.cs tests\\shim\\GitShimLauncherTest.cs\n', f'HEAD:{bad_cs}': None, f':{bad_cs}': 'class OtherTest { void Run() { OtherHelper.Y(); } }\n', f'HEAD:{bad_ps}': None, f':{bad_ps}': '& csc.exe scripts\\shim\\unrelated.cs\n'}
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
				self.assertEqual([], DiffPlanePuritySpecification.verify_staged(root, [prod, t_cs, t_ps], use_index=True))
				e_cs = DiffPlanePuritySpecification.verify_staged(root, [prod, bad_cs], use_index=True)
				e_ps = DiffPlanePuritySpecification.verify_staged(root, [prod, bad_ps], use_index=True)
			self.assertTrue(1 == len(e_cs) and 'UNRELATED_TEST_REFACTOR_DIFF' in e_cs[0])
			self.assertTrue(1 == len(e_ps) and 'UNRELATED_TEST_REFACTOR_DIFF' in e_ps[0])
	# 2026-12-31
	# "Resolve C# and PowerShell test references in DiffPlanePuritySpecification":
	# https://github.com/dmitry-ai/harness/issues/1496
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			prod = 'scripts/shim/git.cs'
			p_src = '// Helper class for git\ninternal static class GitShim<T, U> where T : class\n\twhere U : struct { const string S = "class FakeType"; }\n'
			blobs = {
				f'HEAD:{prod}': '', f':{prod}': p_src,
				'HEAD:tests/shim/ForLoopTest.cs': None, ':tests/shim/ForLoopTest.cs': 'class ForLoopTest { void R() { for (int i = 0; i < 1; i++) {} } }\n',
				'HEAD:tests/shim/CommentOnlyTest.cs': None, ':tests/shim/CommentOnlyTest.cs': '// GitShim\nclass CommentOnlyTest { const string S = "GitShim"; }\n',
				'HEAD:tests/shim/ProjTest.ps1': None, ':tests/shim/ProjTest.ps1': '& msbuild scripts\\shim\\git.csproj other_scripts\\shim\\git.cs\n',
				'HEAD:tests/shim/CommentTest.ps1': None, ':tests/shim/CommentTest.ps1': '# scripts\\shim\\git.cs\n<# scripts/shim/git.cs #>\nWrite-Output ok\n',
			}
			with patch.object(GitBatchBlobReader, 'read_batch_text', return_value=blobs):
				for bad in ('tests/shim/ForLoopTest.cs', 'tests/shim/CommentOnlyTest.cs', 'tests/shim/ProjTest.ps1', 'tests/shim/CommentTest.ps1'):
					errs = DiffPlanePuritySpecification.verify_staged(root, [prod, bad], use_index=True)
					self.assertTrue(1 == len(errs) and 'UNRELATED_TEST_REFACTOR_DIFF' in errs[0], (bad, errs))
if '__main__' == __name__:
	unittest.main()