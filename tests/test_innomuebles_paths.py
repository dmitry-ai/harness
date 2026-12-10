# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from typing import override
import sys
import unittest
for _d in (Path(__file__).resolve().parent, Path(__file__).resolve().parents[1] / 'scripts'):
	if str(_d) not in sys.path:
		sys.path.insert(0, str(_d))
from agent_tools import git_gate, github_issue, journal, path_registry as pr
from test_agent_tools import TemporaryCase
# 2026-12-10
# "Register innomuebles.com V2 root and relocations in paths.json":
# https://github.com/dmitry-ai/harness/issues/665
class InnomueblesPathsTests(TemporaryCase):
	# @used-by :meth:`unittest.TestCase.tearDown()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.tearDown()`
	@override
	def tearDown(self):
		pr.clear_registry_cache()
		super().tearDown()
	# @used-by :mod:`unittest`
	def test_innomuebles_v2_root_discovery_relocations_and_repos(self):
		root = Path('C:/work/clients/innomuebles.com')
		m_code = root / '\u2c0f/\u227b/\u2655/\u26ef/\U0001d416/innomuebles.com/2025-09-03/\u26ef'
		s_code = root / '\u2c0f/\u227b/\u2655/\u26ef/\U0001d412'
		core_mod = m_code / 'vendor/mage2pro/core'
		alignet_mod = m_code / 'vendor/mage2pro/alignet'
		pp = pr.project_paths(root)
		self.assertEqual('v2', pp.profile)
		self.assertEqual(2, pp.fs_version)
		self.assertEqual(3, pp.journal_version)
		self.assertEqual((root / '.idea').resolve(), pp.path('idea_dir'))
		self.assertEqual(s_code.resolve(), pp.path('server_deliverables_dir'))
		self.assertEqual(m_code.resolve(), pp.path('client_code_dir'))
		for legacy in ('m/2020-11-18', 'm/2020-11-18/code', 'm2/2025-09-03', 'm2/2025-09-03/code', 'm2/2025-09-03/code/_my', 's/209.87.158.12', 's/209.87.158.12/code'):
			self.assertEqual(root.resolve(), pr.canonicalize_root_dir(root / legacy))
		for sub in (m_code, s_code, core_mod, alignet_mod):
			self.assertEqual(root.resolve(), pr.canonicalize_root_dir(sub))
			self.assertTrue(git_gate.GitRepoGate(sub).is_issue_tracked())
		self.assertFalse(git_gate.GitRepoGate(root).is_issue_tracked())
		self.assertEqual((root / '\ua66e').resolve(), journal.resolve_journal_dir(root))
		self.assertEqual(m_code.resolve(), github_issue.find_local_code_repo('innomuebles/m2'))
		self.assertEqual(s_code.resolve(), github_issue.find_local_code_repo('innomuebles/s'))
		self.assertEqual(root.resolve(), github_issue.find_local_code_repo('innomuebles/meta'))
		rep = pr.paths_report(check=True)
		self.assertTrue(rep['valid'], rep['issues'])
		by_root = {item['project_root']: item for item in rep['discovered_overlays']}
		self.assertIn(root.as_posix(), by_root)
		self.assertEqual('v2', by_root[root.as_posix()]['profile'])
if '__main__' == __name__:
	unittest.main()
