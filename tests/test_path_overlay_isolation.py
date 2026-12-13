# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from copy import deepcopy
from pathlib import Path
from typing import override
from unittest.mock import patch
import json
import sys
import unittest
for _d in (Path(__file__).resolve().parent, Path(__file__).resolve().parents[1] / 'scripts'):
	if str(_d) not in sys.path:
		sys.path.insert(0, str(_d))
from Df.Harness.Issue.RepoLocator import RepoLocator
from Df.Harness.lib import path_discovery as pd
from Df.Harness.lib.path_template import dfh_path_key
from agent_tools import path_registry as pr
from test_agent_tools import TemporaryCase
# 2026-12-13 "Delete live client path tests and secondary relocations from Harness": https://github.com/dmitry-ai/harness/issues/702
class PathOverlayIsolationTests(TemporaryCase):
	# @used-by :meth:`unittest.TestCase.tearDown()`
	# @used-by :mod:`unittest`
	# @see :meth:`unittest.TestCase.tearDown()`
	@override
	def tearDown(self):
		pr.clear_registry_cache()
		super().tearDown()
	# @used-by :mod:`unittest`
	def test_01_paths_report_check_isolates_harness_from_broken_external_project_overlays(self):
		core_proj = (self.root / 'core_proj').resolve()
		ext_parent = (self.root / 'ext_clients').resolve()
		broken_ext = ext_parent / 'client_a'
		for d in (core_proj / '\ua616', broken_ext / '\ua616'):
			d.mkdir(parents=True)
		(core_proj / '\ua616/paths.json').write_text(json.dumps({'version': 1, 'profile': 'v2'}), encoding='utf-8')
		(broken_ext / '\ua616/paths.json').write_text('{invalid json mid-edit', encoding='utf-8')
		raw_reg = deepcopy(pr.load_registry().raw)
		raw_reg['similar_projects'] = []
		raw_reg['project_overlays']['discovery_roots'] = [core_proj.as_posix()]
		raw_reg['project_overlays']['discovery_globs'] = [f'{ext_parent.as_posix()}/*']
		reg = pr.load_registry(self.put('iso-paths.json', json.dumps(raw_reg)))
		rep = pr.paths_report(check=True, registry=reg)
		self.assertTrue(rep['valid'], rep['issues'])
		self.assertEqual([core_proj.as_posix()], [item['project_root'] for item in rep['discovered_overlays']])
		ext_rep = pr.paths_report(broken_ext, check=True, registry=reg)
		self.assertFalse(ext_rep['valid'])
		self.assertTrue(ext_rep['issues'])
	# @used-by :mod:`unittest`
	def test_02_discovery_globs_filter_non_overlay_dirs_and_repo_locator_skips_non_overlays(self):
		ext_parent = (self.root / 'glob_parent').resolve()
		with_ov, plain_root = (ext_parent / 'with_ov', (self.root / 'explicit_plain').resolve())
		(with_ov / '\ua616').mkdir(parents=True)
		(with_ov / '\ua616/paths.json').write_text(json.dumps({'version': 1, 'profile': 'v2'}), encoding='utf-8')
		plain_root.mkdir(parents=True)
		for idx in range(5):
			(ext_parent / f'plain_{idx}').mkdir(parents=True)
		raw_reg = deepcopy(pr.load_registry().raw)
		raw_reg['similar_projects'] = []
		raw_reg['project_overlays']['discovery_roots'] = [plain_root.as_posix()]
		raw_reg['project_overlays']['discovery_globs'] = [f'{ext_parent.as_posix()}/*']
		reg = pr.load_registry(self.put('glob-filter.json', json.dumps(raw_reg)))
		_, cands = pd.dfh_candidate_discovery_roots(reg)
		self.assertIn(with_ov, cands)
		for idx in range(5):
			self.assertNotIn(ext_parent / f'plain_{idx}', cands)
		seen_calls: list[tuple[Path, bool]] = []
		orig_pp = pr.project_paths
		# @used-by :meth:`PathOverlayIsolationTests.test_02_discovery_globs_filter_non_overlay_dirs_and_repo_locator_skips_non_overlays()`
		def _spy_pp(p, *a, **kw):
			seen_calls.append((Path(p).resolve(), bool(kw.get('exact_root'))))
			return orig_pp(p, *a, **kw)
		with patch.object(pr, 'project_paths', side_effect=_spy_pp):
			RepoLocator._RepoLocator__index_discovery_roots(reg, {})
		self.assertEqual([(with_ov, True)], seen_calls)
	# @used-by :mod:`unittest`
	def test_03_repo_locator_isolates_conflicting_overlay_and_discovers_mid_process_overlay(self):
		ext_parent = (self.root / 'f4_f5_parent').resolve()
		a_bad, b_ok, late_proj, ext_linked = (ext_parent / 'a_conflict', ext_parent / 'b_valid', ext_parent / 'c_late', (self.root / 'late_linked').resolve())
		for d in (a_bad / '.agents', a_bad / '\ua616', b_ok / '\ua616', b_ok / 'repo_b/.git', late_proj, ext_linked):
			d.mkdir(parents=True)
		(a_bad / '.agents/paths.json').write_text(json.dumps({'version': 1, 'profile': 'v2'}), encoding='utf-8')
		(a_bad / '\ua616/paths.json').write_text(json.dumps({'version': 1, 'profile': 'default'}), encoding='utf-8')
		(b_ok / 'repo_b/.git/config').write_text('[remote "origin"]\n\turl = https://github.com/demo/valid-b.git\n', encoding='utf-8')
		(b_ok / '\ua616/paths.json').write_text(json.dumps({'version': 1, 'code_repos': ['${PROJECT_ROOT}/repo_b']}), encoding='utf-8')
		raw_reg = deepcopy(pr.load_registry().raw)
		raw_reg['similar_projects'] = []
		raw_reg['project_overlays']['discovery_roots'] = []
		raw_reg['project_overlays']['discovery_globs'] = [f'{ext_parent.as_posix()}/*']
		reg = pr.load_registry(self.put('f4-f5-paths.json', json.dumps(raw_reg)))
		slugs: dict[str, Path] = {}
		RepoLocator._RepoLocator__index_discovery_roots(reg, slugs)
		self.assertEqual((b_ok / 'repo_b').resolve(), slugs.get('demo/valid-b'))
		before = pd.dfh_refresh_known_overlay_links(reg)
		self.assertNotIn(dfh_path_key(ext_linked), before)
		(late_proj / '\ua616').mkdir(parents=True)
		(late_proj / '\ua616/paths.json').write_text(json.dumps({'version': 1, 'linked_roots': [ext_linked.as_posix()]}), encoding='utf-8')
		after = pd.dfh_refresh_known_overlay_links(reg)
		self.assertEqual(late_proj, after.get(dfh_path_key(ext_linked)))
	# @used-by :mod:`unittest`
	def test_04_repo_locator_handles_stub_registry_without_overlay_candidates(self):
		from types import SimpleNamespace
		repo = (self.root / 'stub_repo').resolve()
		(repo / '.git').mkdir(parents=True)
		(repo / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/demo/stub.git\n', encoding='utf-8')
		reg = SimpleNamespace(source_path=self.root / 'paths.json')
		pp_d = SimpleNamespace(code_repos=[repo], auxiliary_repos={})
		slugs: dict[str, Path] = {}
		with patch('agent_tools.path_registry._candidate_discovery_roots', return_value=([], [self.root])), patch('agent_tools.path_registry.project_paths', return_value=pp_d):
			RepoLocator._RepoLocator__index_discovery_roots(reg, slugs)
		self.assertEqual(repo, slugs.get('demo/stub'))
if '__main__' == __name__:
	unittest.main()