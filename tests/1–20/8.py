# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Config.NativeBuilder import NativeBuilder
# 2026-12-29
# "Isolate relocated harness directory scans in T8 manifest sync tests":
# https://github.com/dmitry-ai/harness/issues/1282
from Df.Harness.Config.WorkspaceManifestSyncer import WorkspaceManifestSyncer
from Df.Harness.Git.GlobalIgnoreSyncer import GIT_IGNORE_END, GIT_IGNORE_START, HARNESS_GLOBAL_IGNORE_PATTERNS, GlobalIgnoreSyncer
from Df.Harness.Upwork.ConfigurationChecker import ConfigurationChecker
from Df.Harness.Upwork.ProjectConfigurator import ProjectConfigurator
# 2026-12-29
# "Isolate relocated harness directory scans in T8 manifest sync tests":
# https://github.com/dmitry-ai/harness/issues/1282
from Df.Harness.lib.config_codex import dfh_project_rule_paths
from Df.Harness.lib.path_resolve import dfh_project_paths
from agent_tools.git_ignore import finalize_install_result
from git_fixture_cache import clone_template_git_repo
# 2026-12-29
# "Isolate relocated harness directory scans in T8 manifest sync tests":
# https://github.com/dmitry-ai/harness/issues/1282
import atexit
import importlib
import json
import shutil
import tempfile
import unittest
# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
# 2027-01-02
# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
# https://github.com/dmitry-ai/harness/issues/1705
for _mod in ('Df.Harness.App.AppRegistry', 'Df.Harness.Config.NativeBuilder', 'Df.Harness.Config.ProjectionPublisher', 'Df.Harness.Config.WorkspaceManifestSyncer', 'Df.Harness.Project.OnceFileWriter', 'Df.Harness.lib.markdown', 'Df.Harness.lib.native_ag_plan', 'Df.Harness.lib.native_codex_plan', 'Df.Harness.lib.path_resolve', 'Df.Harness.lib.project', 'agent_tools.journal', 'agent_tools.path_registry', 'markdown_it'):
	importlib.import_module(_mod)
importlib.import_module('Df.Harness.lib.path_resolve').dfh_load_registry()
importlib.import_module('Df.Harness.lib.markdown').dfh_markdown_it_parser()
# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
class T8(unittest.TestCase):
	# 2026-12-29
	# "Isolate relocated harness directory scans in T8 manifest sync tests":
	# https://github.com/dmitry-ai/harness/issues/1282
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t8_')).resolve()
	_WARM = dfh_project_paths(_TMP_ROOT, exact_root=True)
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2027-01-02
		# "Trim GlobalIgnoreSyncer to V3 contours and drop legacy dual-prefix paths (Slice A4)":
		# https://github.com/dmitry-ai/harness/issues/1706
		# RATCHET-OK: Issue #1706 trims HARNESS_GLOBAL_IGNORE_PATTERNS to V3 contours (ꘖ/♺/, ꘖ/Ⰿ/♙/)
		self.assertEqual(('ꘖ/♺/', 'ꘖ/Ⰿ/♙/'), HARNESS_GLOBAL_IGNORE_PATTERNS)
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			plain = root / 'plain'
			plain.mkdir()
			skip_res = GlobalIgnoreSyncer.sync_project_gitignore(plain)
			self.assertTrue(skip_res['valid'] and skip_res.get('skipped'))
			repo = clone_template_git_repo(root / 'meta')
			res1 = GlobalIgnoreSyncer.sync_project_gitignore(repo)
			self.assertTrue(res1['valid'] and res1['changed'])
			body = (repo / '.gitignore').read_text(encoding='utf-8')
			self.assertIn(GIT_IGNORE_START, body)
			self.assertIn(GIT_IGNORE_END, body)
			self.assertIn('ꘖ/♺/', body)
			self.assertIn('ꘖ/Ⰿ/♙/', body)
			res2 = GlobalIgnoreSyncer.sync_project_gitignore(repo)
			self.assertTrue(res2['valid'] and (not res2['changed']))
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-29
		# "Isolate relocated harness directory scans in T8 manifest sync tests":
		# https://github.com/dmitry-ai/harness/issues/1282
		prim, old_prim, proj = self._T10
		(proj / '.agents/rules.json').write_text(json.dumps({'entries': [{'path': (old_prim / 'rules').as_posix()}, {'path': (prim / 'apps/oldapp/rules').as_posix()}, {'path': 'custom/rules'}]}), encoding='utf-8')
		with patch('Df.Harness.Config.WorkspaceManifestSyncer.dfh_relocated_harness_code_dirs', return_value=[]):
			self.assertFalse(WorkspaceManifestSyncer(proj, prim, check=True).sync([old_prim])['valid'])
			self.assertTrue(WorkspaceManifestSyncer(proj, prim, check=False).sync([old_prim])['valid'] and WorkspaceManifestSyncer(proj, prim, check=True).sync([old_prim])['valid'])
			self.assertEqual(['custom/rules', (prim / 'rules').as_posix(), 'rules', (prim / 'apps/demo/rules').as_posix()], [e['path'] for e in json.loads((proj / '.agents/rules.json').read_text(encoding='utf-8'))['entries']])
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		# 2026-12-29
		# "Isolate relocated harness directory scans in T8 manifest sync tests":
		# https://github.com/dmitry-ai/harness/issues/1282
		prim, proj, broken = self._T11
		with patch('Df.Harness.Config.WorkspaceManifestSyncer.dfh_relocated_harness_code_dirs', return_value=[]):
			res = WorkspaceManifestSyncer(proj, prim, check=False).sync([prim])
			self.assertTrue(res['valid'] and WorkspaceManifestSyncer(proj, prim, check=True).sync([prim])['valid'])
			r_entries = json.loads((proj / '.agents/rules.json').read_text(encoding='utf-8'))['entries']
			self.assertNotIn({'path': 'rules'}, r_entries)
			self.assertEqual([], dfh_project_rule_paths(proj, prim))
			link_ag = proj / 'linked_agents'
			with patch('Df.Harness.Config.WorkspaceManifestSyncer.dfh_has_linked_ancestor', side_effect=lambda p: link_ag if Path(p) == link_ag else None):
				self.assertFalse(WorkspaceManifestSyncer(proj, prim, agents_dir=link_ag, check=False).sync([])['valid'])
			with patch('Df.Harness.Config.NativeBuilder.dfh_is_linked_path', side_effect=lambda p: Path(p) == broken / '.agents'), patch('Df.Harness.Config.WorkspaceManifestSyncer.dfh_has_linked_ancestor', return_value=broken / '.agents'):
				self.assertFalse(NativeBuilder(broken, prim, check=False, settings_fn=lambda _p=None: {'platforms': {}, 'version': 2, 'workspace_root': str(broken)}).run()['valid'])
	# 2026-12-29
	# "Isolate relocated harness directory scans in T8 manifest sync tests":
	# https://github.com/dmitry-ai/harness/issues/1282
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		prim, proj = self._T12
		rt, ok_sh = ({'platforms': {}, 'version': 2, 'workspace_root': str(proj)}, {'issues': [], 'removed': [], 'valid': True, 'written': []})
		with patch('Df.Harness.lib.native_codex_plan.dfh_build_shared_native', return_value=ok_sh), patch('Df.Harness.Config.WorkspaceManifestSyncer.dfh_relocated_harness_code_dirs', return_value=[]):
			self.assertFalse(NativeBuilder(proj, prim, check=True, settings_fn=lambda _p=None: rt).run()['valid'])
			self.assertTrue(NativeBuilder(proj, prim, check=False, settings_fn=lambda _p=None: rt).run()['valid'] and NativeBuilder(proj, prim, check=True, settings_fn=lambda _p=None: rt).run()['valid'] and (proj / '.agents/skills.json').is_file() and (not (proj / 'ꘖ/data/native-config.json').exists()))
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2027-01-02
		# "Trim GlobalIgnoreSyncer to V3 contours and drop legacy dual-prefix paths (Slice A4)":
		# https://github.com/dmitry-ai/harness/issues/1706
		# RATCHET-OK: Issue #1706 strips raw duplicates of V3 contours (ꘖ/♺/, ꘖ/Ⰿ/♙/) instead of legacy ꘖ/data/* and **/*.lock
		with tempfile.TemporaryDirectory() as td:
			repo = T8._mk_git(Path(td).resolve() / 'meta')
			gi = repo / '.gitignore'
			gi.write_text('/Ⰿ/≻/♕/⛯/\n__pycache__/\n*.py[cod]\n/ꘖ/♺/\n/ꘖ/Ⰿ/♙/\n', encoding='utf-8')
			self.assertFalse(GlobalIgnoreSyncer.sync_project_gitignore(repo, check=True)['valid'])
			res = GlobalIgnoreSyncer.sync_project_gitignore(repo)
			self.assertTrue(res['valid'] and res['changed'])
			lines = gi.read_text(encoding='utf-8').splitlines()
			self.assertEqual(['/Ⰿ/≻/♕/⛯/', '__pycache__/', '*.py[cod]'], lines[:lines.index(GIT_IGNORE_START)])
			self.assertEqual(1, lines.count('ꘖ/♺/'))
			self.assertEqual(1, lines.count('ꘖ/Ⰿ/♙/'))
			self.assertTrue(GlobalIgnoreSyncer.sync_project_gitignore(repo, check=True)['valid'])
			gi.write_text(f'{GIT_IGNORE_START}\nonly-start\n', encoding='utf-8')
			self.assertFalse(GlobalIgnoreSyncer.sync_project_gitignore(repo)['valid'])
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2027-01-02
		# "Trim GlobalIgnoreSyncer to V3 contours and drop legacy dual-prefix paths (Slice A4)":
		# https://github.com/dmitry-ai/harness/issues/1706
		# RATCHET-OK: Issue #1706 drops legacy _/ꘖ dual-repo handling in GlobalIgnoreSyncer
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			dual = root / 'dual'
			T8._mk_git(dual / '_')
			(dual / '_/ꘖ').mkdir(parents=True, exist_ok=True)
			std = T8._mk_git(root / 'std')
			(std / 'ꘖ').mkdir(parents=True, exist_ok=True)
			chk = GlobalIgnoreSyncer.sync_meta_projects(roots=(dual, std), check=True)
			self.assertFalse(chk['valid'])
			res = GlobalIgnoreSyncer.sync_meta_projects(roots=(dual, std), check=False)
			self.assertTrue(res['valid'])
			self.assertEqual(1, res['changed_count'])
			self.assertFalse((dual / '_/.gitignore').exists())
			self.assertTrue((std / '.gitignore').is_file())
			self.assertTrue(GlobalIgnoreSyncer.sync_meta_projects(roots=(dual, std), check=True)['valid'])
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		cfg_fn = lambda *_a: {'platforms': {}}
		# 2027-01-02
		# "Delete journal_upgrade module, CLI subcommand, and legacy-v1-compatibility doc (Slice A3)":
		# https://github.com/dmitry-ai/harness/issues/1705
		with tempfile.TemporaryDirectory() as td, patch('Df.Harness.Upwork.ProjectConfigurator.settings', cfg_fn), patch('Df.Harness.Upwork.ConfigurationChecker.settings', cfg_fn), patch('Df.Harness.Upwork.ProjectConfigurator.DISCOVERY_KINDS', ('rules',)), patch('Df.Harness.Upwork.ConfigurationChecker.DISCOVERY_KINDS', ('rules',)), patch('agent_tools.path_registry.relocated_harness_code_dirs', return_value=[]):
			base = Path(td).resolve()
			prim = T8._seed_primary(base)
			proj = T8._mk_git(base / 'proj')
			(proj / 'ꘖ').mkdir(parents=True, exist_ok=True)
			ProjectConfigurator(proj, primary_agents_dir=prim).configure()
			self.assertIn(GIT_IGNORE_START, (proj / '.gitignore').read_text(encoding='utf-8'))
			self.assertTrue(ConfigurationChecker(proj, primary_agents_dir=prim).check()['valid'])
			(proj / '.gitignore').write_text('__pycache__/\n', encoding='utf-8')
			self.assertFalse(ConfigurationChecker(proj, primary_agents_dir=prim).check()['valid'])
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim = T8._seed_primary(base)
			proj = T8._mk_git(base / 'proj')
			(proj / 'ꘖ').mkdir(parents=True, exist_ok=True)
			(proj / '.gitignore').write_text('__pycache__/\n', encoding='utf-8')
			g_ign = base / 'global-ignore'
			with patch('agent_tools.runtime_snapshot.finalize_native_install', side_effect=lambda r, *_a, **_k: r):
				fin = finalize_install_result({'issues': [], 'valid': True, 'written': []}, [], [], prim, git_ignore_path=g_ign, meta_roots=(proj,))
				skip_fin = finalize_install_result({'issues': [], 'valid': True, 'written': []}, [], [], prim, git_ignore_path=g_ign)
			self.assertTrue(fin['valid'] and fin['meta_git_ignores']['valid'])
			self.assertTrue(skip_fin['meta_git_ignores']['skipped'])
			self.assertIn(GIT_IGNORE_START, (proj / '.gitignore').read_text(encoding='utf-8'))
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2027-01-02
		# "Trim GlobalIgnoreSyncer to V3 contours and drop legacy dual-prefix paths (Slice A4)":
		# https://github.com/dmitry-ai/harness/issues/1706
		# RATCHET-OK: Issue #1706 tests CRLF preservation against V3 ꘖ/♺/ pattern
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			repo = T8._mk_git(base / 'crlf')
			gi = repo / '.gitignore'
			gi.write_bytes('__pycache__/\r\n/ꘖ/♺/\r\n'.encode('utf-8'))
			self.assertTrue(GlobalIgnoreSyncer.sync_project_gitignore(repo)['valid'])
			self.assertIn(b'\r\n', gi.read_bytes())
			chk_msg = GlobalIgnoreSyncer.sync_project_gitignore(T8._mk_git(base / 'stale'), check=True)['issues'][0]['message']
			self.assertIn('configure', chk_msg)
			with patch.object(Path, 'is_symlink', return_value=True):
				self.assertFalse(GlobalIgnoreSyncer.sync_project_gitignore(repo)['valid'])
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			bad_dir, good_dir = (T8._mk_git(base / 'bad'), T8._mk_git(base / 'good'))
			for d, rels in ((good_dir, ('ꘖ/paths.json',)), (bad_dir, ('ꘖ/paths.json', '.agents/paths.json'))):
				for rel in rels:
					fp = d / rel
					fp.parent.mkdir(parents=True, exist_ok=True)
					fp.write_text('{}', encoding='utf-8')
			fake_reg = type('Reg', (), {'overlay_candidates': ('.agents/paths.json', 'ꘖ/paths.json'), 'overlay_discovery_globs': (), 'overlay_discovery_roots': (str(bad_dir), str(good_dir))})()
			ov_fn = lambda rp, _r: (_ for _ in ()).throw(ValueError('conflicting overlay')) if rp == bad_dir else rp / 'ꘖ/paths.json'
			with patch('Df.Harness.lib.path_resolve.dfh_load_registry', return_value=fake_reg), patch('Df.Harness.lib.path_schema.dfh_discover_overlay_file', side_effect=ov_fn):
				found = GlobalIgnoreSyncer._GlobalIgnoreSyncer__discover_meta_roots(None)
			self.assertEqual([good_dir], found)
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			plain = base / 'plain'
			plain.mkdir()
			self.assertEqual([], GlobalIgnoreSyncer.untrack_ignored_ephemeral(plain, apply=True))
			repo = T8._mk_git(base / 'meta')
			(repo / '.git/HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
			tdir = repo / 'ꘖ/data/turns'
			tdir.mkdir(parents=True, exist_ok=True)
			rel = 'ꘖ/data/turns/subagent-concurrency/quota-cache.json'
			ls_ok = SimpleNamespace(returncode=0, stdout=rel.encode('utf-8') + b'\x00')
			with patch('Df.Harness.Git.GlobalIgnoreSyncer.subprocess.run', side_effect=[ls_ok, ls_ok, SimpleNamespace(returncode=0, stdout=b''), ls_ok, SimpleNamespace(returncode=1, stdout=b'')]) as m_run:
				self.assertEqual([rel], GlobalIgnoreSyncer.untrack_ignored_ephemeral(repo, subdir=tdir, apply=False))
				self.assertEqual([rel], GlobalIgnoreSyncer.untrack_ignored_ephemeral(repo, subdir=tdir, apply=True))
				self.assertIn('--cached', m_run.call_args[0][0])
				self.assertTrue({'--ignore-unmatch', '-f'}.issubset(m_run.call_args[0][0]))
				self.assertEqual([], GlobalIgnoreSyncer.untrack_ignored_ephemeral(repo, subdir=tdir, apply=True))
	# 2026-12-27
	# "Add ephemeral deploy staging and rollback directories to GlobalIgnoreSyncer":
	# https://github.com/dmitry-ai/harness/issues/1096
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		# 2027-01-02
		# "Trim GlobalIgnoreSyncer to V3 contours and drop legacy dual-prefix paths (Slice A4)":
		# https://github.com/dmitry-ai/harness/issues/1706
		# RATCHET-OK: Issue #1706 removes all legacy ꘖ/data/* and _/ꘖ/ patterns from GlobalIgnoreSyncer
		self.assertEqual(('ꘖ/♺/', 'ꘖ/Ⰿ/♙/'), HARNESS_GLOBAL_IGNORE_PATTERNS)
		self.assertFalse(any(('ꘖ/data' in p or '*.lock' in p for p in HARNESS_GLOBAL_IGNORE_PATTERNS)))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = T8._mk_git(root / 'meta')
			res = GlobalIgnoreSyncer.sync_project_gitignore(repo)
			body = (repo / '.gitignore').read_text(encoding='utf-8')
			self.assertTrue(res['valid'] and ('ꘖ/♺/' in body) and ('ꘖ/Ⰿ/♙/' in body) and ('ꘖ/data/' not in body))
			dual = T8._mk_git(root / 'dual_top')
			(dual / '_/ꘖ').mkdir(parents=True, exist_ok=True)
			GlobalIgnoreSyncer.sync_project_gitignore(dual)
			d_body = (dual / '.gitignore').read_text(encoding='utf-8')
			self.assertTrue(('ꘖ/♺/' in d_body) and ('_/ꘖ/' not in d_body))
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :meth:`T8._seed_manifest_cases()`
	# @used-by :meth:`T8.t2()`
	# @used-by :meth:`T8.t3()`
	# @used-by :meth:`T8.t4()`
	# @used-by :meth:`T8.t5()`
	# @used-by :meth:`T8.t6()`
	# @used-by :meth:`T8.t7()`
	# @used-by :meth:`T8.t8()`
	# @used-by :meth:`T8.t9()`
	@staticmethod
	def _mk_git(path: Path) -> Path:
		(path / '.git').mkdir(parents=True, exist_ok=True)
		return path
	# 2026-12-29
	# "Isolate relocated harness directory scans in T8 manifest sync tests":
	# https://github.com/dmitry-ai/harness/issues/1282
	# @used-by tests/1–20/8.py
	@classmethod
	def _seed_manifest_cases(cls) -> tuple[tuple[Path, Path, Path], tuple[Path, Path, Path], tuple[Path, Path]]:
		b10, b11, b12 = (cls._TMP_ROOT / 't10', cls._TMP_ROOT / 't11', cls._TMP_ROOT / 't12')
		p10, old10, proj10 = (cls._seed_primary(b10), b10 / 'old_prim', cls._mk_git(b10 / 'proj'))
		app_j = json.dumps({'aspects': [], 'entrypoints': {}, 'id': 'demo', 'rules_dir': 'rules', 'schema_version': 1, 'skills_dir': 'skills'})
		for p, proj in ((p10, proj10), (p12 := cls._seed_primary(b12), proj12 := cls._mk_git(b12 / 'proj'))):
			for d in (p / 'apps/demo/rules', p / 'apps/demo/skills', p / 'apps/oldapp/rules', proj / '.agents/rules', proj / 'ꘖ/data'):
				d.mkdir(parents=True, exist_ok=True)
			(p / 'apps/demo/app.json').write_text(app_j, encoding='utf-8')
			(proj / 'ꘖ/project.json').write_text(json.dumps({'apps': ['demo']}), encoding='utf-8')
		p11, proj11, brk11 = (cls._seed_primary(b11), cls._mk_git(b11 / 'proj'), cls._mk_git(b11 / 'broken'))
		(p11 / 'apps/demo/rules').mkdir(parents=True, exist_ok=True)
		(proj11 / 'ꘖ').mkdir(parents=True, exist_ok=True)
		(p11 / 'apps/demo/app.json').write_text(app_j, encoding='utf-8')
		(proj11 / 'ꘖ/project.json').write_text(json.dumps({'apps': ['demo']}), encoding='utf-8')
		return ((p10, old10, proj10), (p11, proj11, brk11), (p12, proj12))
	# 2026-12-26 "Synchronize Harness ephemeral ignore patterns into meta-project .gitignore files": https://github.com/dmitry-ai/harness/issues/950
	# @used-by :meth:`T8._seed_manifest_cases()`
	# @used-by :meth:`T8.t4()`
	# @used-by :meth:`T8.t5()`
	@staticmethod
	def _seed_primary(base: Path) -> Path:
		prim = base / 'primary'
		for sub in ('agents', 'rules', 'skills'):
			(prim / sub).mkdir(parents=True, exist_ok=True)
		(prim / 'runtime.json').write_text(json.dumps({'platforms': {'antigravity': {'enabled': False}}, 'version': 2, 'workspace_root': str(base)}), encoding='utf-8')
		return prim
# 2026-12-29
# "Isolate relocated harness directory scans in T8 manifest sync tests":
# https://github.com/dmitry-ai/harness/issues/1282
T8._T10, T8._T11, T8._T12 = T8._seed_manifest_cases()
