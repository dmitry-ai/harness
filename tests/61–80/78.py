# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
from Df.Harness.Arch.DiffCohesionSpecification import DiffCohesionSpecification
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Git.WorktreeRebaseVerifier import WorktreeRebaseVerifier
import tempfile
import unittest
# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
# @used-by :mod:`unittest`
class T78(unittest.TestCase):
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :meth:`T78.t1()`
	# @used-by :meth:`T78.t2()`
	# @used-by :meth:`T78.t3()`
	# @used-by :meth:`T78.t4()`
	@staticmethod
	def _write_mods(root: Path, files: dict[str, str]) -> list[str]:
		for rel, txt in files.items():
			fp = root / rel
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(txt, encoding='utf-8')
		return sorted(files)
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			conn = self._write_mods(root, {
				'scripts/Df/Harness/Alpha/A.py': 'class A:\n\tdef run(self):\n\t\treturn 1\n',
				'scripts/Df/Harness/Alpha/B.py': 'from .A import A\nimport Df.Harness.Beta.C\nclass B:\n\tdef run(self):\n\t\treturn A().run()\n',
				'scripts/Df/Harness/Beta/C.py': '# @uses :meth:`Df.Harness.Alpha.B.B.run()`\nclass C:\n\tdef run(self):\n\t\treturn 2\n',
			})
			self.assertEqual([], DiffCohesionSpecification.check_preflight(root, conn, {'policy': TurnAspectPolicy.empty()}))
			hub_split = self._write_mods(root, {
				'scripts/Df/Harness/Aspect/AspectCatalog.py': 'from Df.Harness.Alpha.A import A\nfrom Df.Harness.Gamma.G import G\nclass AspectCatalog:\n\tdef run(self):\n\t\treturn (A, G)\n',
				'scripts/Df/Harness/Gamma/G.py': 'from Df.Harness.Aspect.StageAdapter import StageAdapter\nclass G:\n\tdef run(self):\n\t\treturn StageAdapter\n',
			})
			errs = DiffCohesionSpecification.check_preflight(root, [*hub_split, 'scripts/Df/Harness/Alpha/A.py'], {'policy': TurnAspectPolicy.empty()})
			self.assertEqual(1, len(errs))
			self.assertTrue('DISJOINT_DIFF_COMPONENTS' in errs[0] and 'Alpha/A.py' in errs[0] and 'Gamma/G.py' in errs[0])
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			same_plat = self._write_mods(root, {f'scripts/Df/Harness/Platform/{p}/Adapter.py': 'class Adapter:\n\tdef run(self):\n\t\treturn 1\n' for p in ('Antigravity', 'Codex', 'OpenCode')})
			checks = self._write_mods(root, {'scripts/Df/Harness/Aspect/Checks/ACheck.py': 'class ACheck:\n\tdef run(self):\n\t\treturn 1\n', 'scripts/Df/Harness/Aspect/Checks/BCheck.py': 'class BCheck:\n\tdef run(self):\n\t\treturn 2\n'})
			xrefs = self._write_mods(root, {f'scripts/Df/Harness/Xref/{lang}/Syncer.py': 'class Syncer:\n\tdef run(self):\n\t\treturn 1\n' for lang in ('Java', 'Js', 'Python')})
			diff_plat = self._write_mods(root, {'scripts/Df/Harness/Platform/Antigravity/One.py': 'class One:\n\tdef run(self):\n\t\treturn 1\n', 'scripts/Df/Harness/Platform/Codex/Two.py': 'class Two:\n\tdef run(self):\n\t\treturn 2\n'})
			empty = {'policy': TurnAspectPolicy.empty()}
			self.assertEqual(([], [], []), (DiffCohesionSpecification.check_preflight(root, same_plat, empty), DiffCohesionSpecification.check_preflight(root, checks, empty), DiffCohesionSpecification.check_preflight(root, xrefs, empty)))
			self.assertTrue(any(('DISJOINT_DIFF_COMPONENTS' in e for e in DiffCohesionSpecification.check_preflight(root, diff_plat, empty))))
			self.assertEqual([], DiffCohesionSpecification.check_preflight(root, diff_plat, {'base_texts': {'scripts/Df/Harness/Platform/Codex/Two.py': '# comment\nclass Two:\n\tdef run(self):\n\t\treturn 2\n'}, 'policy': TurnAspectPolicy.empty()}))
			waived = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'code_file'})})
			self.assertEqual([], DiffCohesionSpecification.check_preflight(root, diff_plat, {'policy': waived}))
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			rels = self._write_mods(root, {
				'scripts/Df/Harness/Alpha/One.py': 'class One:\n\tdef run(self):\n\t\treturn 1\n',
				'scripts/Df/Harness/Beta/Two.py': 'class Two:\n\tdef run(self):\n\t\treturn 2\n',
			})
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				bad = PrePrepareStaticGate.check('code_diff', repo=root, root=root, target_rels=rels)
			self.assertTrue((not bad['valid']) and any(('DISJOINT_DIFF_COMPONENTS' in v for v in bad['violations'])))
			waive = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'code_file'})})
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=waive):
				ok_w = PrePrepareStaticGate.check('code_diff', repo=root, root=root, target_rels=rels)
			self.assertEqual([], ok_w['violations'])
			(root / 'scripts/Df/Harness/Beta/Two.py').write_text('from Df.Harness.Alpha.One import One\nclass Two:\n\tdef run(self):\n\t\treturn One().run()\n', encoding='utf-8')
			with patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				ok_c = PrePrepareStaticGate.check('code_diff', repo=root, root=root, target_rels=rels)
			self.assertEqual([], ok_c['violations'])
	# 2026-12-27 "Enforce AST and Xref diff cohesion in PrePrepareStaticGate and WorktreeRebaseVerifier": https://github.com/dmitry-ai/harness/issues/1052
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			(root / '.git').mkdir()
			rels = self._write_mods(root, {
				'scripts/Df/Harness/Alpha/One.py': 'class One:\n\tdef run(self):\n\t\treturn 1\n',
				'scripts/Df/Harness/Beta/Two.py': 'class Two:\n\tdef run(self):\n\t\treturn 2\n',
			})
			with patch('Df.Harness.Arch.DiffCohesionSpecification.df_git_read_text', return_value='\n'.join(rels)), patch.object(GitBatchBlobReader, 'read_batch_text', return_value={}), patch.object(StageAdapter, 'resolve_live_policy', return_value=TurnAspectPolicy.empty()):
				err_wt = DiffCohesionSpecification.check_worktree(root, 'main', {'project_root': root})
				self.assertTrue(None is not err_wt and 'DISJOINT_DIFF_COMPONENTS' in err_wt)
				ver = WorktreeRebaseVerifier(root, root, 'task/demo', 'main', run_tests=True, workers=1)
				plan = {'blocked_error': None, 'diff_info': {'executable_files': rels, 'is_executable': True}, 'should_run_tests': True}
				with patch('agent_tools.tdd.diff_executability.resolve_land_test_plan', return_value=plan), patch.object(WorktreeRebaseVerifier, '_WorktreeRebaseVerifier__missing_regression_test_error', return_value=None):
					fail, runs, _, _ = ver._WorktreeRebaseVerifier__run_land_checks()
				self.assertTrue(None is not fail and 'diff_cohesion' == fail['stage'] and 0 == runs)
			with patch('Df.Harness.Arch.DiffCohesionSpecification.df_git_read_text', return_value=rels[0]):
				self.assertIsNone(DiffCohesionSpecification.check_worktree(root, 'main', {'project_root': root}))
if '__main__' == __name__:
	unittest.main()