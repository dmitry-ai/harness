# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from typing import override
import sys
import unittest
for _d in (Path(__file__).resolve().parent, Path(__file__).resolve().parents[1] / 'scripts'):
	if str(_d) not in sys.path:
		sys.path.insert(0, str(_d))
from agent_tools import path_registry as pr
from Df.Harness.Git.VerificationSpecResolver import VerificationSpecResolver
# 2026-12-12
# "Add OpenCode add-ons entries to paths.json with a registry test":
# https://github.com/dmitry-ai/harness/issues/680
class OpenCodeAddonsRegistryTests(unittest.TestCase):
	# @used-by :meth:`unittest.TestCase.setUp()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.setUp()`
	@override
	def setUp(self):
		pr.clear_registry_cache()
		self.root = Path(pr.var_value('OPENCODE_ADDONS_ROOT')).resolve()
		self.ag_root = Path(pr.var_value('ANTIGRAVITY_ADDONS_ROOT')).resolve()
		self.cg_root = Path(pr.var_value('CHATGPT_ADDONS_ROOT')).resolve()
	# @used-by :mod:`unittest`
	def test_variables_expand_to_the_opencode_project_roots(self):
		code = Path(pr.var_value('OPENCODE_ADDONS_CODE')).resolve()
		self.assertEqual(self.root, Path(pr.var_value('AI_PRODUCTS_ROOT')).resolve() / 'OpenCode' / 'Addons')
		self.assertEqual(code, self.root / '\u2c0f' / '\u227b' / '\u2655' / '\u26ef')
		self.assertEqual(Path(pr.var_value('OPENCODE_ADDONS_META')).resolve(), self.root)
	# @used-by :mod:`unittest`
	def test_relocation_maps_the_former_anomaly_location_to_the_current_root(self):
		former = Path(pr.var_value('AI_PRODUCTS_ROOT')) / 'Anomaly' / 'OpenCode' / 'Addons'
		self.assertEqual(pr.canonicalize_root_dir(former), self.root)
	# @used-by :mod:`unittest`
	def test_project_is_a_symmetric_member_of_the_desktop_agent_addons_group(self):
		peers = {path.as_posix() for path in pr.project_paths(self.root).similar_projects}
		self.assertEqual(peers, {self.ag_root.as_posix(), self.cg_root.as_posix()})
		self.assertIn(self.root.as_posix(), {path.as_posix() for path in pr.project_paths(self.ag_root).similar_projects})
		self.assertIn(self.root.as_posix(), {path.as_posix() for path in pr.project_paths(self.cg_root).similar_projects})
	# @used-by :mod:`unittest`
	def test_opencode_file_touch_requires_antigravity_and_chatgpt_parity(self):
		touches = pr.evaluate_similar_project_touches([self.root / '\u2c0f/\u227b/\u2655/\u26ef/Multi-Account/launcher.js'])
		self.assertEqual({item['peer_root'].as_posix() for item in touches}, {self.ag_root.as_posix(), self.cg_root.as_posix()})
		self.assertEqual({item['group_id'] for item in touches}, {'desktop-agent-addons'})
	# @used-by :mod:`unittest`
	def test_project_overlay_is_discovered_from_the_registered_root(self):
		report = pr.paths_report(check=True)
		self.assertTrue(report['valid'], report['issues'])
		self.assertEqual(pr.project_paths(self.root).root, self.root)
	# @used-by :mod:`unittest`
	def test_repo_verification_runs_the_multi_account_node_suite(self):
		spec = VerificationSpecResolver(self.root, slug='dmitry-ai/opencode-addons').resolve()
		self.assertIsNotNone(spec)
		self.assertEqual(spec['test_cwd'], 'Multi-Account')
		self.assertEqual(spec['test_command'][1:3], ['--test', '--test-force-exit'])
		self.assertIn('*.test.js', spec['test_command'])
		self.assertEqual(spec['watch_host_files'], [])
if '__main__' == __name__:
	unittest.main()
