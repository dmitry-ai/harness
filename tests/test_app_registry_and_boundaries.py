# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import time
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# @used-by :meth:`AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_04_codex_rule_projection_includes_app_rules_only_when_opted_in()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_06_round1_registry_roundtrip_and_confinement()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_07_round1_codex_publish_and_latency_budget()`
def _seed_fake_primary(base: Path) -> Path:
	prim = base / 'primary'
	(prim / 'rules').mkdir(parents=True, exist_ok=True)
	(prim / 'rules/00-scope.md').write_text('---\ntrigger: always_on\n---\n# Scope\n## SCOPE-1\nCore rule.  \n', encoding='utf-8')
	(prim / 'platforms').mkdir(parents=True, exist_ok=True)
	(prim / 'platforms/codex.md').write_text('# Codex\nAdapter.  \n', encoding='utf-8')
	(prim / 'runtime.json').write_text(json.dumps({'platforms': {'codex': {'enabled': False}}, 'version': 2, 'workspace_root': base.joinpath('other_root').as_posix()}), encoding='utf-8')
	(prim / 'skills').mkdir(parents=True, exist_ok=True)
	app_dir = prim / 'apps/magento'
	(app_dir / 'rules').mkdir(parents=True, exist_ok=True)
	(app_dir / 'skills/magento-deploy').mkdir(parents=True, exist_ok=True)
	(app_dir / 'rules/20-magento-boundaries.md').write_text('---\ntrigger: always_on\n---\n# Magento\n## MAGENTO-1\nBoundary rule.  \n', encoding='utf-8')
	(app_dir / 'skills/magento-deploy/SKILL.md').write_text('---\nname: magento-deploy\ndescription: "Deploy Magento."\n---\n# Deploy\nRun deploy.  \n', encoding='utf-8')
	manifest = {
		'aspects': [
			{
				'allowed_surfaces': ['any', 'code_file'],
				'class_name': 'ForeignVendorPatchCheck',
				'default_lifetime': 'turn',
				'id': 'magento.foreign_vendor_patch',
				'module_path': 'Df.Apps.Magento.Aspect.ForeignVendorPatchCheck',
				'polarity': 'DEFAULT_ENFORCED',
				'priority': 145,
				'ratchet_legacy': False,
				'rule_ref': 'MAGENTO-1',
				'stages': ['GIT_STAGED', 'PRE_TOOL'],
				'tool_selector': ['edit_file', 'run_command', 'write_file'],
				'waivable': True,
			},
			{
				'allowed_surfaces': ['any'],
				'class_name': 'MagentoDeployLockdownCheck',
				'default_lifetime': 'turn',
				'id': 'magento.deploy_lockdown',
				'module_path': 'Df.Apps.Magento.Aspect.MagentoDeployLockdownCheck',
				'polarity': 'HARD_INVARIANT',
				'priority': 48,
				'ratchet_legacy': False,
				'rule_ref': 'MAGENTO-2',
				'stages': ['PRE_TOOL'],
				'tool_selector': ['run_command'],
				'waivable': False,
			},
		],
		'entrypoints': {
			'sample_registry': 'Df.Harness.Aspect.AspectRegistry:AspectRegistry',
		},
		'id': 'magento',
		'rules_dir': 'rules',
		'schema_version': 1,
		'skills_dir': 'skills',
	}
	(app_dir / 'app.json').write_text(json.dumps(manifest, indent='\t'), encoding='utf-8')
	return prim
class AppRegistryAndBoundariesTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_app_registry_selective_loading_and_aspect_roundtrip(self) -> None:
		from Df.Harness.App.AppRegistry import AppRegistry
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim = _seed_fake_primary(base)
			plain_ws = base / 'plain_ws'
			(plain_ws / '\ua616').mkdir(parents=True)
			(plain_ws / '\ua616/project.json').write_text(json.dumps({'name': 'Plain'}), encoding='utf-8')
			self.assertEqual((), AppRegistry.active_app_ids(plain_ws))
			self.assertEqual((), AppRegistry.rule_files_for_root(plain_ws, prim))
			self.assertEqual((), AppRegistry.skill_dirs_for_root(plain_ws, prim))
			self.assertFalse(any((m.startswith('Df.Apps') for m in sys.modules)))
			mag_ws = base / 'mag_ws'
			(mag_ws / '\ua616').mkdir(parents=True)
			(mag_ws / '\ua616/project.json').write_text(json.dumps({'apps': ['magento', 'magento', '../bad'], 'name': 'NGP'}), encoding='utf-8')
			sub = mag_ws / '\u2c0f/\u227b/\u2655/\u26ef/\ud835\udc16'
			sub.mkdir(parents=True)
			self.assertEqual(('magento',), AppRegistry.active_app_ids(sub))
			self.assertEqual(('magento',), AppRegistry.active_app_ids_for_payload({'cwd': str(sub)}))
			self.assertEqual(1, len(AppRegistry.rule_files_for_root(mag_ws, prim)))
			self.assertEqual(1, len(AppRegistry.skill_dirs_for_root(mag_ws, prim)))
			specs = AppRegistry.aspect_specs_for_apps(('magento',), primary=prim)
			self.assertEqual(('magento.deploy_lockdown', 'magento.foreign_vendor_patch'), tuple(sorted((s.id for s in specs))))
			base_reg = AspectRegistry()
			merged = AppRegistry.merged_registry_for_root(mag_ws, base_reg, primary=prim)
			self.assertIsNotNone(merged.get('magento.foreign_vendor_patch'))
			self.assertEqual(frozenset({'magento.foreign_vendor_patch'}), merged.waivable_ids())
			sub_reg = AppRegistry.sub_registry_for_apps(('magento',), primary=prim)
			self.assertEqual(2, len(sub_reg.all_specs()))
			sym = AppRegistry.load_symbol('magento', 'sample_registry', primary=prim)
			self.assertIs(AspectRegistry, sym)
	# @used-by :mod:`unittest`
	def test_02_app_boundary_specification_enforces_one_way_ast_imports(self) -> None:
		from Df.Harness.App.AppBoundarySpecification import AppBoundarySpecification
		ok_src = 'from Df.Core.lib.fs import df_path_posix\nfrom Df.Apps.Magento.Common.Foo import Foo\nclass Bar:\n\tpass\n'
		self.assertEqual([], AppBoundarySpecification.evaluate_source(ok_src, rel_path='scripts/Df/Apps/Magento/Deploy/Bar.py'))
		rev_src = 'from Df.Apps.Magento.Common.Foo import Foo\nclass BadCore:\n\tpass\n'
		rev_errs = AppBoundarySpecification.evaluate_source(rev_src, rel_path='scripts/Df/Harness/Deploy/BadCore.py')
		self.assertTrue(any(('APP_REVERSE_LAYER_IMPORT' in e for e in rev_errs)))
		dyn_src = "import importlib\ndef load():\n\treturn importlib.import_module('Df.Apps.Magento.Deploy.Foo')\n"
		dyn_errs = AppBoundarySpecification.evaluate_source(dyn_src, rel_path='scripts/agent_tools/bad_loader.py')
		self.assertTrue(any(('APP_REVERSE_LAYER_IMPORT' in e for e in dyn_errs)))
		from_dyn = "from importlib import import_module as im\ndef load2():\n\treturn im('Df.Apps.Magento.Deploy.Foo')\n"
		self.assertTrue(any(('APP_REVERSE_LAYER_IMPORT' in e for e in AppBoundarySpecification.evaluate_source(from_dyn, rel_path='scripts/agent_tools/bad_loader2.py'))))
		cross_src = 'from Df.Apps.Shopify.Deploy.Shop import Shop\nclass CrossBad:\n\tpass\n'
		cross_errs = AppBoundarySpecification.evaluate_source(cross_src, rel_path='scripts/Df/Apps/Magento/Deploy/CrossBad.py')
		self.assertTrue(any(('APP_CROSS_BOUNDARY_IMPORT' in e for e in cross_errs)))
		rel_cross = 'from ...Shopify.Deploy.Shop import Shop\nclass RelCross:\n\tpass\n'
		rel_errs = AppBoundarySpecification.evaluate_source(rel_cross, rel_path='scripts/Df/Apps/Magento/Deploy/RelCross.py')
		self.assertTrue(any(('APP_CROSS_BOUNDARY_IMPORT' in e for e in rel_errs)))
		with tempfile.TemporaryDirectory() as td:
			tree_root = Path(td).resolve()
			(tree_root / 'scripts/Df/Harness/App').mkdir(parents=True)
			(tree_root / 'scripts/Df/Apps/Magento/Common').mkdir(parents=True)
			(tree_root / 'scripts/Df/Harness/App/CleanCore.py').write_text('class CleanCore:\n\tpass\n', encoding='utf-8')
			(tree_root / 'scripts/Df/Apps/Magento/Common/CleanApp.py').write_text('from Df.Harness.App.CleanCore import CleanCore\nclass CleanApp:\n\tpass\n', encoding='utf-8')
			self.assertEqual([], AppBoundarySpecification.scan_tree(tree_root))
	# @used-by :mod:`unittest`
	def test_03_arch_tier0_gates_govern_df_apps_single_class_worktree_and_genealogy(self) -> None:
		from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
		from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
		from Df.Harness.Arch.SymbolContractVerifier import SymbolContractVerifier
		from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			bad_rel = 'scripts/Df/Apps/Magento/Common/TwoClasses.py'
			(repo / bad_rel).parent.mkdir(parents=True, exist_ok=True)
			(repo / bad_rel).write_text('class TwoClasses:\n\tpass\nclass Extra:\n\tpass\n', encoding='utf-8')
			res = PrePrepareStaticGate.check('code_diff', repo=repo, target_rels=(bad_rel,))
			self.assertTrue(any(('SINGLE_CLASS_MODULE_VIOLATION' in v for v in res['violations'])))
			spec_md = '- **Pattern:** Specification\n- **Category:** Behavioral\n- **Intent:** Test.\n- **Participants:** `scripts/Df/Apps/Magento/Common/PlannedMod.py` (`PlannedMod`, `ExtraClass`)\n- **Collaboration:** Calls `PlannedMod`.\n- **Consequences:** Clean.\n'
			sym_errs = SymbolContractVerifier.verify(repo, spec_md, kind='design')
			self.assertTrue(any(('PLANNED_SINGLE_CLASS_VIOLATION' in e for e in sym_errs)))
			app_rel = 'scripts/Df/Apps/Magento/Common/OneClass.py'
			thin_rel = 'scripts/agent_tools/magento_one.py'
			(repo / app_rel).write_text('class OneClass:\n\tpass\n', encoding='utf-8')
			(repo / thin_rel).parent.mkdir(parents=True, exist_ok=True)
			(repo / thin_rel).write_text('from Df.Apps.Magento.Common.OneClass import OneClass\ndef get_cls():\n\treturn OneClass\n', encoding='utf-8')
			self.assertEqual(1, WorktreeAuditPolicy.logical_unit_count(repo, {app_rel, thin_rel}))
			gh_dir = repo / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
			gh_dir.mkdir(parents=True, exist_ok=True)
			for idx in (1, 2):
				iss = {'body': 'Defect in scripts/Df/Apps/Magento/Deploy/Foo.py', 'html_url': f'https://github.com/dmitry-ai/harness/issues/{9900 + idx}', 'labels': ['bug'], 'state': 'open', 'title': f'Fix bug {idx} in Magento deploy'}
				(gh_dir / f'issue-{9900 + idx}.json').write_text(json.dumps(iss), encoding='utf-8')
			sib = RegressionGenealogySpecification.find_sibling_clusters(repo, target_paths=('scripts/Df/Apps/Magento/Deploy/Bar.py',))
			self.assertTrue(sib['escalated'])
	# @used-by :mod:`unittest`
	def test_04_codex_rule_projection_includes_app_rules_only_when_opted_in(self) -> None:
		from Df.Harness.Config.NativeBuilder import NativeBuilder
		from Df.Harness.lib.config_codex import dfh_project_rule_paths
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim = _seed_fake_primary(base)
			plain = base / 'plain_proj'
			(plain / '\ua616').mkdir(parents=True)
			(plain / '.agents/rules').mkdir(parents=True)
			(plain / '.agents/rules/90-local.md').write_text('---\ntrigger: always_on\n---\n# Local\nRule.  \n', encoding='utf-8')
			(plain / '.agents/rules.json').write_text(json.dumps({'entries': [{'path': prim.joinpath('rules').as_posix()}, {'path': 'rules'}]}), encoding='utf-8')
			plain_paths = [p.name for p in dfh_project_rule_paths(plain, prim)]
			self.assertEqual(['90-local.md'], plain_paths)
			mag = base / 'mag_proj'
			(mag / '\ua616').mkdir(parents=True)
			(mag / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
			(mag / '.agents/rules').mkdir(parents=True)
			(mag / '.agents/rules/90-local.md').write_text('---\ntrigger: always_on\n---\n# Local\nRule.  \n', encoding='utf-8')
			(mag / '.agents/rules.json').write_text(json.dumps({'entries': [{'path': prim.joinpath('rules').as_posix()}, {'path': 'rules'}]}), encoding='utf-8')
			mag_paths = [p.name for p in dfh_project_rule_paths(mag, prim)]
			self.assertEqual(['90-local.md', '20-magento-boundaries.md'], mag_paths)
			settings_fn = lambda _p=None: {'platforms': {'codex': {'enabled': False}}, 'workspace_root': str(mag)}
			built = NativeBuilder(mag, prim, settings_fn=settings_fn).run()
			self.assertTrue(built['valid'])
			self.assertIn('20-magento-boundaries.md', (mag / 'AGENTS.md').read_text(encoding='utf-8'))
	# @used-by :mod:`unittest`
	def test_05_round1_boundary_preprepare_and_genealogy_contracts(self) -> None:
		from Df.Harness.App.AppBoundarySpecification import AppBoundarySpecification
		from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
		from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
		spaced_cross = 'from   ...Shopify.Deploy.Shop import Shop\nclass Spaced:\n\tpass\n'
		self.assertTrue(any(('APP_CROSS_BOUNDARY_IMPORT' in e for e in AppBoundarySpecification.evaluate_source(spaced_cross, rel_path='scripts/Df/Apps/Magento/Deploy/Spaced.py'))))
		lex_above = "def late():\n\treturn importlib.import_module(name='Df.Apps.Magento.Common.Foo')\nimport importlib\n"
		self.assertTrue(any(('APP_REVERSE_LAYER_IMPORT' in e for e in AppBoundarySpecification.evaluate_source(lex_above, rel_path='scripts/agent_tools/late_dyn.py'))))
		rel_dyn = "import importlib\ndef cross():\n\treturn importlib.import_module('...Shopify.Deploy', __package__)\n"
		self.assertTrue(any(('APP_CROSS_BOUNDARY_IMPORT' in e for e in AppBoundarySpecification.evaluate_source(rel_dyn, rel_path='scripts/Df/Apps/Magento/Deploy/RelDyn.py'))))
		pkg_dyn = "import importlib\ndef rev():\n\treturn importlib.import_module('.Apps.Magento.Foo', package='Df')\n"
		self.assertTrue(any(('APP_REVERSE_LAYER_IMPORT' in e for e in AppBoundarySpecification.evaluate_source(pkg_dyn, rel_path='scripts/agent_tools/pkg_dyn.py'))))
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			bad_mod = 'scripts/Df/Harness/Config/BadImport.py'
			(base / bad_mod).parent.mkdir(parents=True, exist_ok=True)
			(base / bad_mod).write_text('from Df.Apps.Magento.Common.Foo import Foo\nclass BadImport:\n\tpass\n', encoding='utf-8')
			gate_res = PrePrepareStaticGate.check('code_diff', repo=base, target_rels=(bad_mod,))
			self.assertTrue(any(('APP_REVERSE_LAYER_IMPORT' in v for v in gate_res['violations'])))
			gh_dir = base / 'gen_ws/\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
			gh_dir.mkdir(parents=True, exist_ok=True)
			for idx in (1, 2):
				iss = {'body': 'Defect in scripts/Df/Apps/Magento/Deploy/Foo.py', 'html_url': f'https://github.com/dmitry-ai/harness/issues/{9950 + idx}', 'labels': ['bug'], 'state': 'open', 'title': f'Fix bug {idx}'}
				(gh_dir / f'issue-{9950 + idx}.json').write_text(json.dumps(iss), encoding='utf-8')
			self.assertFalse(RegressionGenealogySpecification.find_sibling_clusters(base / 'gen_ws', target_paths=('scripts/Df/Apps/Magento/Common/Other.py',))['escalated'])
			self.assertTrue(RegressionGenealogySpecification.find_sibling_clusters(base / 'gen_ws', target_paths=('scripts/Df/Apps/Magento/Deploy/Other.py',))['escalated'])
	# @used-by :mod:`unittest`
	def test_06_round1_registry_roundtrip_and_confinement(self) -> None:
		from Df.Harness.App.AppRegistry import AppRegistry
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim = _seed_fake_primary(base)
			empty_surf = AspectSpec(id='magento.empty_surf', rule_ref='MAGENTO-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset(), module_path='Df.Apps.Magento.Aspect.ForeignVendorPatchCheck', class_name='ForeignVendorPatchCheck')
			m_path = prim / 'apps/magento/app.json'
			m_doc = json.loads(m_path.read_text(encoding='utf-8'))
			m_doc['aspects'].append(empty_surf.to_metadata())
			m_path.write_text(json.dumps(m_doc, indent='\t'), encoding='utf-8')
			loaded = {s.id: s for s in AppRegistry.aspect_specs_for_apps(('magento',), primary=prim)}
			self.assertEqual(frozenset(), loaded['magento.empty_surf'].allowed_surfaces)
			dup_reg = AspectRegistry()
			dup_reg.register(loaded['magento.empty_surf'])
			mag_ws = base / 'mag_ws2'
			(mag_ws / '\ua616').mkdir(parents=True)
			(mag_ws / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
			with self.assertRaises(ValueError):
				AppRegistry.merged_registry_for_root(mag_ws, dup_reg, primary=prim)
			wt_in_mag = mag_ws / '\ua616/data/worktrees/wt1'
			(wt_in_mag / '.agents').mkdir(parents=True)
			self.assertEqual(('magento',), AppRegistry.active_app_ids(wt_in_mag))
			m_path.write_text(json.dumps({**m_doc, 'rules_dir': '../../outside'}, indent='\t'), encoding='utf-8')
			with self.assertRaises(ValueError):
				AppRegistry.rule_dirs_for_root(mag_ws, prim)
	# @used-by :mod:`unittest`
	def test_07_round1_codex_publish_and_latency_budget(self) -> None:
		from Df.Harness.App.AppRegistry import AppRegistry
		from Df.Harness.lib.config_codex import dfh_configure_codex_project
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim = _seed_fake_primary(base)
			mag_ws = base / 'mag_codex'
			(mag_ws / '\ua616').mkdir(parents=True)
			(mag_ws / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
			(mag_ws / '.agents/rules').mkdir(parents=True)
			(mag_ws / '.agents/rules.json').write_text(json.dumps({'entries': [{'path': prim.joinpath('rules').as_posix()}, {'path': 'rules'}]}), encoding='utf-8')
			settings_fn = lambda _p=None: {'platforms': {'codex': {'enabled': False}}, 'workspace_root': str(base / 'other_root')}
			self.assertTrue(dfh_configure_codex_project(mag_ws, prim, settings_fn=settings_fn)['valid'])
			self.assertIn('20-magento-boundaries.md', (mag_ws / '.codex/config.toml').read_text(encoding='utf-8'))
			plain_ws = base / 'bench_plain'
			(plain_ws / '\ua616').mkdir(parents=True)
			(plain_ws / '\ua616/project.json').write_text(json.dumps({'name': 'Bench'}), encoding='utf-8')
			AppRegistry.active_app_ids_for_repo(plain_ws)
			t0 = time.perf_counter()
			for _ in range(200):
				AppRegistry.active_app_ids_for_repo(plain_ws)
			self.assertGreater(0.1, (time.perf_counter() - t0) * 1000.0 / 200.0)
if '__main__' == __name__:
	unittest.main()
