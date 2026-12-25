# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
from __future__ import annotations
from contextlib import closing
from pathlib import Path
from types import ModuleType
from unittest import mock
import json
import sqlite3
import sys
import tempfile
import time
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.App.AppAspectPreToolGate import AppAspectPreToolGate
from Df.Harness.App.AppBoundarySpecification import AppBoundarySpecification
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Arch.PrePrepareStaticGate import PrePrepareStaticGate
from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.Tdd.Enforcement import Enforcement
# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
# @used-by :meth:`AppRegistryAndBoundariesTests.test_08_app_aspect_pretool_and_select_before_io()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_09_staged_ast_guards_live_policy_and_ratchet()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_10_policy_compiler_and_project_configurator()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_11_payload_uri_args_cmd_turn_fallback_temp_bound_and_owned_owners()`
def _install_demo_checks() -> str:
	from Df.Harness.Aspect.Violation import Violation
	mod = ModuleType('_w0b_demo_aspect_checks')
	mod.DemoHardLock = type('DemoHardLock', (), {'evaluate': lambda self, ctx: (Violation(aspect_id='demo.hard_lock', rule_ref='DEMO-1', message='blocked remote command'),) if 'deploy-raw' in str(ctx.tool_args.get('CommandLine') or '') else ()})
	mod.DemoSoftEdit = type('DemoSoftEdit', (), {'evaluate': lambda self, ctx: (Violation(aspect_id='demo.soft_edit', rule_ref='DEMO-2', message='blocked forbidden token'),) if 'FORBIDDEN_TOKEN' in ctx.raw_text() else ()})
	mod.DemoStagedCheck = type('DemoStagedCheck', (), {'evaluate': lambda self, ctx: (Violation(aspect_id='demo.staged_rule', rule_ref='DEMO-3', message='staged vendor violation'),) if ctx.target.path.startswith('vendor/') and 'BAD_VENDOR' in ctx.raw_text() else ()})
	sys.modules[mod.__name__] = mod
	return mod.__name__
# @used-by :meth:`AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_04_codex_rule_projection_includes_app_rules_only_when_opted_in()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_06_round1_registry_roundtrip_and_confinement()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_07_round1_codex_publish_and_latency_budget()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_08_app_aspect_pretool_and_select_before_io()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_09_staged_ast_guards_live_policy_and_ratchet()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_10_policy_compiler_and_project_configurator()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_11_payload_uri_args_cmd_turn_fallback_temp_bound_and_owned_owners()`
def _mk_ws(base: Path, name: str, apps: list[str] | None=None, *, rules_prim: Path | None=None, extra_meta: dict | None=None, turns: bool=False) -> Path:
	ws = base / name
	(ws / ('\ua616/data/turns' if turns else '\ua616')).mkdir(parents=True, exist_ok=True)
	if None is not apps or None is not extra_meta:
		(ws / '\ua616/project.json').write_text(json.dumps({**(extra_meta or {}), **({'apps': apps} if None is not apps else {})}), encoding='utf-8')
	if None is not rules_prim:
		(ws / '.agents/rules').mkdir(parents=True, exist_ok=True)
		(ws / '.agents/rules/90-local.md').write_text('---\ntrigger: always_on\n---\n# Local\nRule.  \n', encoding='utf-8')
		(ws / '.agents/rules.json').write_text(json.dumps({'entries': [{'path': rules_prim.joinpath('rules').as_posix()}, {'path': 'rules'}]}), encoding='utf-8')
	return ws
# @used-by :meth:`AppRegistryAndBoundariesTests.test_01_app_registry_selective_loading_and_aspect_roundtrip()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_04_codex_rule_projection_includes_app_rules_only_when_opted_in()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_06_round1_registry_roundtrip_and_confinement()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_07_round1_codex_publish_and_latency_budget()`
def _seed_fake_primary(base: Path) -> Path:
	prim = base / 'primary'
	for sub in ('rules', 'platforms', 'skills', 'apps/magento/rules', 'apps/magento/skills/magento-deploy'):
		(prim / sub).mkdir(parents=True, exist_ok=True)
	aspects = [{'allowed_surfaces': ['any', 'code_file'], 'class_name': 'ForeignVendorPatchCheck', 'default_lifetime': 'turn', 'id': 'magento.foreign_vendor_patch', 'module_path': 'Df.Apps.Magento.Aspect.ForeignVendorPatchCheck', 'polarity': 'DEFAULT_ENFORCED', 'priority': 145, 'ratchet_legacy': False, 'rule_ref': 'MAGENTO-1', 'stages': ['GIT_STAGED', 'PRE_TOOL'], 'tool_selector': ['edit_file', 'run_command', 'write_file'], 'waivable': True}, {'allowed_surfaces': ['any'], 'class_name': 'MagentoDeployLockdownCheck', 'default_lifetime': 'turn', 'id': 'magento.deploy_lockdown', 'module_path': 'Df.Apps.Magento.Aspect.MagentoDeployLockdownCheck', 'polarity': 'HARD_INVARIANT', 'priority': 48, 'ratchet_legacy': False, 'rule_ref': 'MAGENTO-2', 'stages': ['PRE_TOOL'], 'tool_selector': ['run_command'], 'waivable': False}]
	for rel, txt in (('rules/00-scope.md', '---\ntrigger: always_on\n---\n# Scope\n## SCOPE-1\nCore rule.  \n'), ('platforms/codex.md', '# Codex\nAdapter.  \n'), ('runtime.json', json.dumps({'platforms': {'codex': {'enabled': False}}, 'version': 2, 'workspace_root': base.joinpath('other_root').as_posix()})), ('apps/magento/rules/20-magento-boundaries.md', '---\ntrigger: always_on\n---\n# Magento\n## MAGENTO-1\nBoundary rule.  \n'), ('apps/magento/skills/magento-deploy/SKILL.md', '---\nname: magento-deploy\ndescription: "Deploy Magento."\n---\n# Deploy\nRun deploy.  \n'), ('apps/magento/app.json', json.dumps({'aspects': aspects, 'entrypoints': {'sample_registry': 'Df.Harness.Aspect.AspectRegistry:AspectRegistry'}, 'id': 'magento', 'rules_dir': 'rules', 'schema_version': 1, 'skills_dir': 'skills'}, indent='\t'))):
		(prim / rel).write_text(txt, encoding='utf-8')
	return prim
# @used-by :meth:`AppRegistryAndBoundariesTests.test_11_payload_uri_args_cmd_turn_fallback_temp_bound_and_owned_owners()`
def _seed_session_dbs(base: Path, mag: Path, launch: Path, other: Path, ext: Path) -> tuple[Path, Path]:
	ag_tx, oc_db = (base / 'ag_be/brain/22222222-2222-2222-2222-222222222222/.system_generated/logs/transcript.jsonl', base / 'opencode.db')
	ag_tx.parent.mkdir(parents=True)
	ag_tx.write_text('', encoding='utf-8')
	ag_rows = [('11111111-1111-1111-1111-111111111111', '', json.dumps([mag.as_uri()])), ('22222222-2222-2222-2222-222222222222', '11111111-1111-1111-1111-111111111111', '[]'), ('33333333-3333-3333-3333-333333333333', '', json.dumps([other.as_uri(), launch.as_uri()])), ('44444444-4444-4444-4444-444444444444', '', json.dumps([other.as_uri()])), ('55555555-5555-5555-5555-555555555555', '44444444-4444-4444-4444-444444444444', json.dumps([other.as_uri()]))]
	oc_rows = [('ses_parent', '', str(mag)), ('ses_child', 'ses_parent', str(ext)), ('ses_lp', '', str(launch)), ('ses_lc', 'ses_lp', str(other))]
	for db_p, ddl, ins, rows in ((base / 'ag_be/conversation_summaries.db', 'CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT, workspace_uris TEXT)', 'INSERT INTO conversation_summaries VALUES(?,?,?)', ag_rows), (oc_db, 'CREATE TABLE session_v2(id TEXT, parent_id TEXT, directory TEXT)', 'INSERT INTO session_v2 VALUES(?,?,?)', oc_rows)):
		with closing(sqlite3.connect(db_p)) as conn:
			conn.execute(ddl)
			conn.executemany(ins, rows)
			conn.commit()
	return (ag_tx, oc_db)
# @used-by :meth:`AppRegistryAndBoundariesTests.test_08_app_aspect_pretool_and_select_before_io()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_09_staged_ast_guards_live_policy_and_ratchet()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_10_policy_compiler_and_project_configurator()`
# @used-by :meth:`AppRegistryAndBoundariesTests.test_11_payload_uri_args_cmd_turn_fallback_temp_bound_and_owned_owners()`
def _write_demo_app(apps_root: Path, app_id: str, mod_name: str, *, include_pre: bool=True, include_staged: bool=True, ratchet_staged: bool=False, only_hard_pre: bool=False, pfx: str='demo') -> None:
	app_dir = apps_root / app_id
	for sub in ('rules', 'skills/demo-skill'):
		(app_dir / sub).mkdir(parents=True, exist_ok=True)
	(app_dir / 'rules/20-demo.md').write_text('---\ntrigger: always_on\ndescription: "Demo"\n---\n# Demo\n', encoding='utf-8')
	aspects = [a for cond, a in ((include_pre, {'allowed_surfaces': ['any'], 'class_name': 'DemoHardLock', 'default_lifetime': 'turn', 'id': f'{pfx}.hard_lock', 'module_path': mod_name, 'polarity': 'HARD_INVARIANT', 'priority': 10, 'ratchet_legacy': False, 'rule_ref': 'DEMO-1', 'stages': ['PRE_TOOL'], 'tool_selector': ['run_command'], 'waivable': False}), (include_pre and (not only_hard_pre), {'allowed_surfaces': ['any'], 'class_name': 'DemoSoftEdit', 'default_lifetime': 'turn', 'id': f'{pfx}.soft_edit', 'module_path': mod_name, 'polarity': 'DEFAULT_ENFORCED', 'priority': 20, 'ratchet_legacy': True, 'rule_ref': 'DEMO-2', 'stages': ['PRE_TOOL'], 'tool_selector': ['edit_file', 'write_file'], 'waivable': True}), (include_staged, {'allowed_surfaces': ['any'], 'class_name': 'DemoStagedCheck', 'default_lifetime': 'turn', 'id': f'{pfx}.staged_rule', 'module_path': mod_name, 'polarity': 'DEFAULT_ENFORCED', 'priority': 30, 'ratchet_legacy': ratchet_staged, 'rule_ref': 'DEMO-3', 'stages': ['GIT_STAGED'], 'tool_selector': None, 'waivable': True})) if cond]
	(app_dir / 'app.json').write_text(json.dumps({'aspects': aspects, 'entrypoints': {}, 'id': app_id, 'rules_dir': 'rules', 'skills_dir': 'skills'}), encoding='utf-8')
# @used-by :mod:`unittest`
class AppRegistryAndBoundariesTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_app_registry_selective_loading_and_aspect_roundtrip(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim, plain_ws, mag_ws = (_seed_fake_primary(base), _mk_ws(base, 'plain_ws', extra_meta={'name': 'Plain'}), _mk_ws(base, 'mag_ws', ['magento', 'magento', '../bad'], extra_meta={'name': 'NGP'}))
			self.assertEqual(((), (), (), False), (AppRegistry.active_app_ids(plain_ws), AppRegistry.rule_files_for_root(plain_ws, prim), AppRegistry.skill_dirs_for_root(plain_ws, prim), any((m.startswith('Df.Apps') for m in sys.modules))))
			sub = mag_ws / '\u2c0f/\u227b/\u2655/\u26ef/\ud835\udc16'
			sub.mkdir(parents=True)
			self.assertEqual((('magento',), ('magento',), 1, 1, ('magento.deploy_lockdown', 'magento.foreign_vendor_patch')), (AppRegistry.active_app_ids(sub), AppRegistry.active_app_ids_for_payload({'cwd': str(sub)}), len(AppRegistry.rule_files_for_root(mag_ws, prim)), len(AppRegistry.skill_dirs_for_root(mag_ws, prim)), tuple(sorted((s.id for s in AppRegistry.aspect_specs_for_apps(('magento',), primary=prim))))))
			merged = AppRegistry.merged_registry_for_root(mag_ws, AspectRegistry(), primary=prim)
			self.assertEqual((True, frozenset({'magento.foreign_vendor_patch'}), 2, AspectRegistry), (None is not merged.get('magento.foreign_vendor_patch'), merged.waivable_ids(), len(AppRegistry.sub_registry_for_apps(('magento',), primary=prim).all_specs()), AppRegistry.load_symbol('magento', 'sample_registry', primary=prim)))
	# @used-by :mod:`unittest`
	def test_02_app_boundary_specification_enforces_one_way_ast_imports(self) -> None:
		self.assertEqual([], AppBoundarySpecification.evaluate_source('from Df.Core.lib.fs import df_path_posix\nfrom Df.Apps.Magento.Common.Foo import Foo\nclass Bar:\n\tpass\n', rel_path='scripts/Df/Apps/Magento/Deploy/Bar.py'))
		for code, rel, marker in (('from Df.Apps.Magento.Common.Foo import Foo\nclass BadCore:\n\tpass\n', 'scripts/Df/Harness/Deploy/BadCore.py', 'APP_REVERSE_LAYER_IMPORT'), ("import importlib\ndef load():\n\treturn importlib.import_module('Df.Apps.Magento.Deploy.Foo')\n", 'scripts/agent_tools/bad_loader.py', 'APP_REVERSE_LAYER_IMPORT'), ("from importlib import import_module as im\ndef load2():\n\treturn im('Df.Apps.Magento.Deploy.Foo')\n", 'scripts/agent_tools/bad_loader2.py', 'APP_REVERSE_LAYER_IMPORT'), ('from Df.Apps.Shopify.Deploy.Shop import Shop\nclass CrossBad:\n\tpass\n', 'scripts/Df/Apps/Magento/Deploy/CrossBad.py', 'APP_CROSS_BOUNDARY_IMPORT'), ('from ...Shopify.Deploy.Shop import Shop\nclass RelCross:\n\tpass\n', 'scripts/Df/Apps/Magento/Deploy/RelCross.py', 'APP_CROSS_BOUNDARY_IMPORT')):
			self.assertTrue(any((marker in e for e in AppBoundarySpecification.evaluate_source(code, rel_path=rel))), rel)
		with tempfile.TemporaryDirectory() as td:
			tree_root = Path(td).resolve()
			for rel, src in (('scripts/Df/Harness/App/CleanCore.py', 'class CleanCore:\n\tpass\n'), ('scripts/Df/Apps/Magento/Common/CleanApp.py', 'from Df.Harness.App.CleanCore import CleanCore\nclass CleanApp:\n\tpass\n')):
				(tree_root / rel).parent.mkdir(parents=True, exist_ok=True)
				(tree_root / rel).write_text(src, encoding='utf-8')
			self.assertEqual([], AppBoundarySpecification.scan_tree(tree_root))
	# @used-by :mod:`unittest`
	def test_03_arch_tier0_gates_govern_df_apps_single_class_worktree_and_genealogy(self) -> None:
		from Df.Harness.Arch.SymbolContractVerifier import SymbolContractVerifier
		from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			bad_rel, app_rel, thin_rel = ('scripts/Df/Apps/Magento/Common/TwoClasses.py', 'scripts/Df/Apps/Magento/Common/OneClass.py', 'scripts/agent_tools/magento_one.py')
			for rel, txt in ((bad_rel, 'class TwoClasses:\n\tpass\nclass Extra:\n\tpass\n'), (app_rel, 'class OneClass:\n\tpass\n'), (thin_rel, 'from Df.Apps.Magento.Common.OneClass import OneClass\ndef get_cls():\n\treturn OneClass\n')):
				(repo / rel).parent.mkdir(parents=True, exist_ok=True)
				(repo / rel).write_text(txt, encoding='utf-8')
			self.assertTrue(any(('SINGLE_CLASS_MODULE_VIOLATION' in v for v in PrePrepareStaticGate.check('code_diff', repo=repo, target_rels=(bad_rel,))['violations'])))
			spec_md = '- **Pattern:** Specification\n- **Category:** Behavioral\n- **Intent:** Test.\n- **Participants:** `scripts/Df/Apps/Magento/Common/PlannedMod.py` (`PlannedMod`, `ExtraClass`)\n- **Collaboration:** Calls `PlannedMod`.\n- **Consequences:** Clean.\n'
			self.assertTrue(any(('PLANNED_SINGLE_CLASS_VIOLATION' in e for e in SymbolContractVerifier.verify(repo, spec_md, kind='design'))))
			self.assertEqual(1, WorktreeAuditPolicy.logical_unit_count(repo, {app_rel, thin_rel}))
			gh_dir = repo / '\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
			gh_dir.mkdir(parents=True, exist_ok=True)
			for idx in (1, 2):
				(gh_dir / f'issue-{9900 + idx}.json').write_text(json.dumps({'body': 'Defect in scripts/Df/Apps/Magento/Deploy/Foo.py', 'html_url': f'https://github.com/dmitry-ai/harness/issues/{9900 + idx}', 'labels': ['bug'], 'state': 'open', 'title': f'Fix bug {idx}'}), encoding='utf-8')
			self.assertTrue(RegressionGenealogySpecification.find_sibling_clusters(repo, target_paths=('scripts/Df/Apps/Magento/Deploy/Bar.py',))['escalated'])
	# @used-by :mod:`unittest`
	def test_04_codex_rule_projection_includes_app_rules_only_when_opted_in(self) -> None:
		from Df.Harness.Config.NativeBuilder import NativeBuilder
		from Df.Harness.lib.config_codex import dfh_project_rule_paths
		with tempfile.TemporaryDirectory() as td:
			prim = _seed_fake_primary(Path(td).resolve())
			plain, mag = (_mk_ws(Path(td).resolve(), 'plain_proj', rules_prim=prim), _mk_ws(Path(td).resolve(), 'mag_proj', ['magento'], rules_prim=prim))
			self.assertEqual((['90-local.md'], ['90-local.md', '20-magento-boundaries.md'], True), ([p.name for p in dfh_project_rule_paths(plain, prim)], [p.name for p in dfh_project_rule_paths(mag, prim)], NativeBuilder(mag, prim, settings_fn=lambda _p=None: {'platforms': {'codex': {'enabled': False}}, 'workspace_root': str(mag)}).run()['valid']))
			self.assertIn('20-magento-boundaries.md', (mag / 'AGENTS.md').read_text(encoding='utf-8'))
	# @used-by :mod:`unittest`
	def test_05_round1_boundary_preprepare_and_genealogy_contracts(self) -> None:
		for code, rel, marker in (('from   ...Shopify.Deploy.Shop import Shop\nclass Spaced:\n\tpass\n', 'scripts/Df/Apps/Magento/Deploy/Spaced.py', 'APP_CROSS_BOUNDARY_IMPORT'), ("def late():\n\treturn importlib.import_module(name='Df.Apps.Magento.Common.Foo')\nimport importlib\n", 'scripts/agent_tools/late_dyn.py', 'APP_REVERSE_LAYER_IMPORT'), ("import importlib\ndef cross():\n\treturn importlib.import_module('...Shopify.Deploy', __package__)\n", 'scripts/Df/Apps/Magento/Deploy/RelDyn.py', 'APP_CROSS_BOUNDARY_IMPORT'), ("import importlib\ndef rev():\n\treturn importlib.import_module('.Apps.Magento.Foo', package='Df')\n", 'scripts/agent_tools/pkg_dyn.py', 'APP_REVERSE_LAYER_IMPORT')):
			self.assertTrue(any((marker in e for e in AppBoundarySpecification.evaluate_source(code, rel_path=rel))), rel)
		with tempfile.TemporaryDirectory() as td:
			base, bad_mod = (Path(td).resolve(), 'scripts/Df/Harness/Config/BadImport.py')
			(base / bad_mod).parent.mkdir(parents=True, exist_ok=True)
			(base / bad_mod).write_text('from Df.Apps.Magento.Common.Foo import Foo\nclass BadImport:\n\tpass\n', encoding='utf-8')
			self.assertTrue(any(('APP_REVERSE_LAYER_IMPORT' in v for v in PrePrepareStaticGate.check('code_diff', repo=base, target_rels=(bad_mod,))['violations'])))
			gh_dir = base / 'gen_ws/\ua616/KB/Evidence/GitHub/dmitry-ai__harness'
			gh_dir.mkdir(parents=True, exist_ok=True)
			for idx in (1, 2):
				(gh_dir / f'issue-{9950 + idx}.json').write_text(json.dumps({'body': 'Defect in scripts/Df/Apps/Magento/Deploy/Foo.py', 'html_url': f'https://github.com/dmitry-ai/harness/issues/{9950 + idx}', 'labels': ['bug'], 'state': 'open', 'title': f'Fix bug {idx}'}), encoding='utf-8')
			self.assertEqual((False, True), (RegressionGenealogySpecification.find_sibling_clusters(base / 'gen_ws', target_paths=('scripts/Df/Apps/Magento/Common/Other.py',))['escalated'], RegressionGenealogySpecification.find_sibling_clusters(base / 'gen_ws', target_paths=('scripts/Df/Apps/Magento/Deploy/Other.py',))['escalated']))
	# @used-by :mod:`unittest`
	def test_06_round1_registry_roundtrip_and_confinement(self) -> None:
		from Df.Harness.Aspect.AspectSpec import AspectSpec
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Aspect.Stage import Stage
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim, mag_ws = (_seed_fake_primary(base), _mk_ws(base, 'mag_ws2', ['magento']))
			m_path = prim / 'apps/magento/app.json'
			m_doc = json.loads(m_path.read_text(encoding='utf-8'))
			m_doc['aspects'].append(AspectSpec(id='magento.empty_surf', rule_ref='MAGENTO-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset(), module_path='Df.Apps.Magento.Aspect.ForeignVendorPatchCheck', class_name='ForeignVendorPatchCheck').to_metadata())
			m_path.write_text(json.dumps(m_doc, indent='\t'), encoding='utf-8')
			loaded = {s.id: s for s in AppRegistry.aspect_specs_for_apps(('magento',), primary=prim)}
			dup_reg = AspectRegistry()
			dup_reg.register(loaded['magento.empty_surf'])
			self.assertEqual(frozenset(), loaded['magento.empty_surf'].allowed_surfaces)
			with self.assertRaises(ValueError):
				AppRegistry.merged_registry_for_root(mag_ws, dup_reg, primary=prim)
			wt_in_mag = mag_ws / '\ua616/data/worktrees/wt1'
			for sub in ('.agents', '\ua616'):
				(wt_in_mag / sub).mkdir(parents=True)
			self.assertEqual(('magento',), AppRegistry.active_app_ids(wt_in_mag))
			m_path.write_text(json.dumps({**m_doc, 'rules_dir': '../../outside'}, indent='\t'), encoding='utf-8')
			with self.assertRaises(ValueError):
				AppRegistry.rule_dirs_for_root(mag_ws, prim)
	# @used-by :mod:`unittest`
	def test_07_round1_codex_publish_and_latency_budget(self) -> None:
		from Df.Harness.lib.config_codex import dfh_configure_codex_project
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim = _seed_fake_primary(base)
			mag_ws, plain_ws = (_mk_ws(base, 'mag_codex', ['magento'], rules_prim=prim), _mk_ws(base, 'bench_plain', extra_meta={'name': 'Bench'}))
			self.assertEqual((True, True), (dfh_configure_codex_project(mag_ws, prim, settings_fn=lambda _p=None: {'platforms': {'codex': {'enabled': False}}, 'workspace_root': str(base / 'other_root')})['valid'], '20-magento-boundaries.md' in (mag_ws / '.codex/config.toml').read_text(encoding='utf-8')))
			AppRegistry.active_app_ids_for_repo(plain_ws)
			t0 = time.perf_counter()
			for _ in range(200):
				AppRegistry.active_app_ids_for_repo(plain_ws)
			self.assertGreater(0.1, (time.perf_counter() - t0) * 1000.0 / 200.0)
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :mod:`unittest`
	def test_08_app_aspect_pretool_and_select_before_io(self) -> None:
		from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
		from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
		from agent_tools.gates import app_aspects
		self.assertEqual((frozenset({'edit_file', 'run_command', 'write_file'}), True, False), (PreToolRegistry.BUILTIN_TOOLS_MANIFEST['app_aspects'], 'app_aspects' in GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES, GateEnforcementPolicy.can_defer_pre_tool_module('app_aspects')))
		mod_name = _install_demo_checks()
		with tempfile.TemporaryDirectory() as td:
			base, apps_root = (Path(td).resolve(), Path(td).resolve() / 'apps')
			for aid, kw in (('demo_app', {}), ('staged_app', {'include_pre': False, 'pfx': 'staged'}), ('hard_app', {'include_staged': False, 'only_hard_pre': True})):
				_write_demo_app(apps_root, aid, mod_name, **kw)
			plain, opted, staged_only, proj_hard = (_mk_ws(base, 'plain'), _mk_ws(base, 'opted', ['demo_app']), _mk_ws(base, 'staged_only', ['staged_app']), _mk_ws(base, 'proj_hard', ['hard_app']))
			edit_f, leg_f = (opted / 'sample.php', opted / 'legacy.php')
			edit_f.write_text('<?php\necho "ok";\n', encoding='utf-8')
			leg_f.write_text('FORBIDDEN_TOKEN\n', encoding='utf-8')
			with mock.patch.object(AppRegistry, 'apps_root', return_value=apps_root):
				self.assertEqual((None, None, None, None), (app_aspects.check('run_command', {'CommandLine': 'deploy-raw'}, {'cwd': str(plain)}), AppAspectPreToolGate.check('run_command', {'CommandLine': 'deploy-raw'}, {'cwd': str(staged_only)}), app_aspects.check('write_file', {'Content': 'clean', 'Path': str(opted / 'new.php')}, {'cwd': str(opted)}), AppAspectPreToolGate.check('edit_file', {'Path': str(leg_f), 'Replacement': 'x', 'Target': 'NO_MATCH'}, {'cwd': str(opted)})))
				self.assertIn('blocked remote command', str(app_aspects.check('run_command', {'CommandLine': 'deploy-raw'}, {'cwd': str(opted)})))
				self.assertIn('blocked forbidden token', str(app_aspects.check('edit_file', {'Path': str(edit_f), 'Replacement': 'FORBIDDEN_TOKEN', 'Target': 'ok'}, {'cwd': str(staged_only)})))
				waived = TurnAspectPolicy.from_dict({'effective': {'grants': {'demo.hard_lock': ['any'], 'demo.soft_edit': ['any']}, 'restrictions': {}}, 'presets': []})
				with mock.patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=waived):
					self.assertIsNone(app_aspects.check('edit_file', {'Path': str(edit_f), 'Replacement': 'FORBIDDEN_TOKEN', 'Target': 'ok'}, {'cwd': str(opted)}))
					self.assertIn('blocked remote command', str(app_aspects.check('run_command', {'CommandLine': 'deploy-raw'}, {'cwd': str(opted)})))
				with mock.patch.object(Enforcement, 'compute_edited_content') as spy_ed, mock.patch.object(StageAdapter, 'resolve_policy_for_pre_tool') as spy_pol:
					self.assertIsNone(AppAspectPreToolGate.check('edit_file', {'Path': str(proj_hard / 'a.txt'), 'Replacement': 'x', 'Target': 'y'}, {'cwd': str(proj_hard)}))
					self.assertIn('blocked remote command', str(AppAspectPreToolGate.check('run_command', {'CommandLine': 'deploy-raw'}, {'cwd': str(proj_hard)})))
					self.assertEqual((0, 0), (spy_ed.call_count, spy_pol.call_count))
	# @used-by :mod:`unittest`
	def test_09_staged_ast_guards_live_policy_and_ratchet(self) -> None:
		from Df.Harness.Aspect.Checks.StagedAstGuardsCheck import StagedAstGuardsCheck
		self.assertTrue(any(('APP_REVERSE_LAYER_IMPORT' in v.message for v in StagedAstGuardsCheck().evaluate(StageAdapter.for_git_staged('scripts/Df/Harness/CoreBad.py', 'from Df.Apps.Magento.Deploy import X\n')[1]))))
		self.assertTrue(any(('APP_CROSS_BOUNDARY_IMPORT' in v.message for v in StagedAstGuardsCheck().evaluate(StageAdapter.for_git_staged('scripts/Df/Apps/Other/Bad.py', 'import Df.Apps.Magento.Common\n')[1]))))
		self.assertEqual((), StagedAstGuardsCheck().evaluate(StageAdapter.for_git_staged('scripts/Df/Apps/Magento/Ok.py', 'import Df.Apps.Magento.Common\n')[1]))
		mod_name = _install_demo_checks()
		with tempfile.TemporaryDirectory() as td:
			base, apps_root = (Path(td).resolve(), Path(td).resolve() / 'apps')
			for aid, kw in (('demo_app', {}), ('pre_app', {'include_staged': False}), ('ratchet_app', {'ratchet_staged': True})):
				_write_demo_app(apps_root, aid, mod_name, **kw)
			plain, opted, pre_only, r_proj, h_proj = (_mk_ws(base, 'plain'), _mk_ws(base, 'opted', ['demo_app']), _mk_ws(base, 'pre_only', ['pre_app']), _mk_ws(base, 'r_proj', ['ratchet_app'], turns=True), _mk_ws(base, 'h_proj', turns=True))
			for rdir in (plain, opted, pre_only, r_proj):
				(rdir / 'vendor/acme').mkdir(parents=True)
				(rdir / 'vendor/acme/file.txt').write_text('BAD_VENDOR\n', encoding='utf-8')
			with mock.patch.object(AppRegistry, 'apps_root', return_value=apps_root):
				with mock.patch.object(Enforcement, 'git_index_text') as spy_idx:
					self.assertEqual(([], [], 0), (StagedGates(plain, ['vendor/acme/file.txt'], use_index=True).verify_per_file(), StagedGates(pre_only, ['vendor/acme/file.txt'], use_index=True).verify_per_file(), spy_idx.call_count))
				self.assertTrue(any(('staged vendor violation' in e for e in StagedGates(opted, ['vendor/acme/file.txt'], use_index=False).verify_per_file())))
				self.assertEqual([], StagedGates(opted, ['vendor/acme/file.txt'], use_index=False, policy=TurnAspectPolicy.from_dict({'effective': {'grants': {'demo.staged_rule': ['any']}, 'restrictions': {}}, 'presets': []})).verify_per_file())
				with mock.patch.object(Enforcement, 'git_head_text', return_value='BAD_VENDOR\n'):
					self.assertEqual([], StagedGates(r_proj, ['vendor/acme/file.txt'], use_index=False).verify_per_file())
				with mock.patch.object(Enforcement, 'git_head_text', return_value='CLEAN\n'):
					self.assertTrue(StagedGates(r_proj, ['vendor/acme/file.txt'], use_index=False).verify_per_file())
					(r_proj / '\ua616/data/turns/tk-live.json').write_text(json.dumps({'status': 'open'}), encoding='utf-8')
					ActiveTurnPointer.write(r_proj / '\ua616/data/turns', 'cid-live', {'role': 'primary', 'turn_key': 'tk-live'})
					ActivePolicyProjection.sync(r_proj / '\ua616/data/turns', 'cid-live', 'tk-live', {'effective': {'grants': {'demo.staged_rule': ['any']}, 'restrictions': {}}, 'policy_sha256': 's', 'presets': [], 'registry_version': 'v'})
					with mock.patch.dict('os.environ', {'ANTIGRAVITY_CONVERSATION_ID': 'cid-live'}, clear=False):
						self.assertEqual([], StagedGates(r_proj, ['vendor/acme/file.txt'], use_index=False).verify_per_file())
					ActiveTurnPointer.write(r_proj / '\ua616/data/turns', 'cid-ho', {'handoff_target_root': str(h_proj), 'role': 'primary', 'turn_key': 'tk-ho'})
					ActiveTurnPointer.write(h_proj / '\ua616/data/turns', 'cid-ho', {'role': 'primary', 'turn_key': 'tk-ho2'})
					(h_proj / '\ua616/data/turns/tk-ho2.json').write_text(json.dumps({'status': 'delivered'}), encoding='utf-8')
					with mock.patch.dict('os.environ', {'ANTIGRAVITY_CONVERSATION_ID': 'cid-ho'}, clear=False):
						self.assertTrue(StagedGates(r_proj, ['vendor/acme/file.txt'], use_index=False).verify_per_file())
	# @used-by :mod:`unittest`
	def test_10_policy_compiler_and_project_configurator(self) -> None:
		from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
		from Df.Harness.Upwork.ProjectConfigurator import ProjectConfigurator
		mod_name = _install_demo_checks()
		extractor = type('_E', (), {'extract': lambda self, p, timeout=5.0: {'latency_ms': 1, 'model': 'fake', 'platform': 'antigravity', 'raw_text': json.dumps({'deltas': [{'action': 'GRANT', 'aspect_id': 'demo.soft_edit', 'lifetime': 'turn', 'native_step': 1, 'quote': 'Allow demo.soft_edit', 'source_kind': 'user_input', 'surfaces': ['any']}], 'package_sha256': p.split('package_sha256: ', 1)[1].splitlines()[0].strip(), 'presets': [], 'schema_version': 1})}})()
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			old_p, new_p, proj, plain, other_turns, ov_turns = (base / 'old_p', base / 'new_p', _mk_ws(base, 'proj', ['demo_app'], turns=True), _mk_ws(base, 'plain'), base / 'other_turns', base / 'ov_turns')
			for pr in (old_p, new_p):
				for kind in ('agents', 'rules', 'skills'):
					(pr / kind).mkdir(parents=True)
				for aid in ('demo_app', 'old_app'):
					_write_demo_app(pr / 'apps', aid, mod_name)
			for d in (other_turns, ov_turns):
				d.mkdir(parents=True)
			(ov_turns / 'tk-ov.json').write_text(json.dumps({'conversation_id': 'cid-ov', 'key': 'tk-ov', 'project_root': str(proj)}), encoding='utf-8')
			val, reqs = ({'conversation_id': 'cid-1', 'key': 'tk-1', 'platform': 'antigravity', 'status': 'open'}, [{'native_step': 1, 'text': 'Allow demo.soft_edit for this turn.'}])
			with mock.patch.object(AppRegistry, 'apps_root', return_value=new_p / 'apps'):
				PolicyCompilerService.compile_in_begin(proj, {'conversation_id': 'cid-1', 'platform': 'antigravity'}, {'requests': reqs, 'start_step': 1}, val, ops={'policy_extractor': extractor})
				self.assertEqual((['any'], ['any'], ['any'], True), (val['aspect_policy']['effective']['grants'].get('demo.soft_edit'), PolicyCompilerService.compile_turn_policy(proj / '\ua616/data/turns', 'tk-2', conversation_id='cid-2', platform='antigravity', requests=reqs, extractor=extractor, persist=False)['effective']['grants'].get('demo.soft_edit'), PolicyCompilerService.compile_turn_policy(ov_turns, 'tk-ov', conversation_id='cid-ov', platform='antigravity', requests=reqs, extractor=extractor, persist=False)['effective']['grants'].get('demo.soft_edit'), PolicyCompilerService.compile_turn_policy(other_turns, 'tk-3', conversation_id='cid-3', platform='antigravity', requests=reqs, extractor=extractor, persist=False)['pending_retry']))
			ProjectConfigurator(proj, old_p, settings_fn=lambda *a: {'platforms': {}}).configure()
			with mock.patch('agent_tools.path_registry.relocated_harness_code_dirs', return_value=[old_p]):
				ProjectConfigurator(proj, new_p, settings_fn=lambda *a: {'platforms': {}}).configure()
			re1, se1 = ([e['path'] for e in json.loads((proj / '.agents/rules.json').read_text(encoding='utf-8'))['entries']], [e['path'] for e in json.loads((proj / '.agents/skills.json').read_text(encoding='utf-8'))['entries']])
			self.assertEqual((False, True, True), ((old_p / 'apps/demo_app/rules').resolve().as_posix() in re1, (new_p / 'apps/demo_app/rules').resolve().as_posix() in re1, (new_p / 'apps/demo_app/skills').resolve().as_posix() in se1))
			(proj / '\ua616/project.json').write_text(json.dumps({'apps': ['old_app']}), encoding='utf-8')
			AppRegistry._AppRegistry__PROJECT_APPS_CACHE.clear()
			ProjectConfigurator(proj, new_p, settings_fn=lambda *a: {'platforms': {}}).configure()
			re2 = [e['path'] for e in json.loads((proj / '.agents/rules.json').read_text(encoding='utf-8'))['entries']]
			self.assertEqual((True, False), ((new_p / 'apps/old_app/rules').resolve().as_posix() in re2, (new_p / 'apps/demo_app/rules').resolve().as_posix() in re2))
			ProjectConfigurator(plain, new_p, settings_fn=lambda *a: {'platforms': {}}).configure()
			self.assertEqual([(new_p / 'rules').resolve().as_posix(), 'rules'], [e['path'] for e in json.loads((plain / '.agents/rules.json').read_text(encoding='utf-8'))['entries']])
	# @used-by :mod:`unittest`
	def test_11_payload_uri_args_cmd_turn_fallback_temp_bound_and_owned_owners(self) -> None:
		from Df.Harness.Path.Registry import Registry
		mod_name, p_cid, c_cid, l_cid, n_cid, nc_cid = (_install_demo_checks(), '11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222222', '33333333-3333-3333-3333-333333333333', '44444444-4444-4444-4444-444444444444', '55555555-5555-5555-5555-555555555555')
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			apps_root, mag, launch, other, ext, solo = (base / 'apps', _mk_ws(base, 'my magento', ['demo_app'], turns=True), _mk_ws(base, 'launch', turns=True), _mk_ws(base, 'other_ws', turns=True), base / 'external_dir', base / 'solo_tmp')
			_write_demo_app(apps_root, 'demo_app', mod_name)
			for d in (ext, solo / 'src', mag / 'sub', launch / 'deep/sub'):
				d.mkdir(parents=True)
			(mag / 'sub/a.php').write_text('<?php\necho "ok";\n', encoding='utf-8')
			self.assertEqual((('demo_app',), mag), AppAspectPreToolGate.resolve_payload_apps({'workspacePaths': [mag.as_uri()]}))
			for args in ({'Cwd': str(mag)}, {'DirectoryPath': str(mag)}, {'workdir': str(mag)}, {'CommandLine': f'scp "{mag.as_posix()}/vendor/acme/Foo.php" u@h:/tmp/'}, {'command': f'"{mag.as_posix()}/bin/magento" status'}):
				self.assertEqual((('demo_app',), mag), AppAspectPreToolGate.resolve_payload_apps({'cwd': str(ext), 'toolCall': {'args': args, 'name': 'run_command'}}), args)
			ag_tx, oc_db = _seed_session_dbs(base, mag, launch, other, ext)
			for ws_d, cid_k, doc in ((launch, p_cid, {'handoff_target_root': str(mag), 'role': 'primary', 'turn_key': 'tk-h'}), (launch, l_cid, {'handoff_target_root': str(mag), 'role': 'primary', 'turn_key': 'tk-l'}), (launch, 'ses_lp', {'handoff_target_root': str(mag), 'role': 'primary', 'turn_key': 'tk-oc'}), (other, l_cid, {'role': 'primary', 'turn_key': 'tk-poison'}), (other, n_cid, {'role': 'primary', 'turn_key': 'tk-n'})):
				ActiveTurnPointer.write(ws_d / '\ua616/data/turns', cid_k, doc)
			for pay in ({'conversationId': c_cid, 'cwd': str(ext), 'toolCall': {'args': {'CommandLine': f'python "{launch.as_posix()}/a.py"'}, 'name': 'run_command'}, 'transcriptPath': str(ag_tx)}, {'conversationId': l_cid, 'cwd': str(ext), 'toolCall': {'args': {'CommandLine': f'python "{other.as_posix()}/a.py"'}, 'name': 'run_command'}, 'transcriptPath': str(ag_tx)}, {'cwd': str(ext), 'dbPath': str(oc_db), 'sessionId': 'ses_child', 'toolCall': {'args': {'CommandLine': 'ssh u@h "ls"'}, 'name': 'run_command'}}, {'cwd': str(ext), 'dbPath': str(oc_db), 'sessionId': 'ses_lc', 'toolCall': {'args': {'CommandLine': 'ssh u@h "ls"'}, 'name': 'run_command'}}, {'conversationId': c_cid, 'cwd': str(launch / 'deep/sub'), 'toolCall': {'args': {'CommandLine': 'ssh u@h "ls"'}, 'name': 'run_command'}, 'transcriptPath': str(ag_tx)}):
				self.assertEqual((('demo_app',), mag), AppAspectPreToolGate.resolve_payload_apps(pay))
			with mock.patch.object(sqlite3, 'connect', wraps=sqlite3.connect) as spy_sql, mock.patch.object(ActiveTurnPointer, 'read', wraps=ActiveTurnPointer.read) as spy_ptr:
				self.assertEqual(((), None), AppAspectPreToolGate.resolve_payload_apps({'conversationId': n_cid, 'cwd': str(other), 'toolCall': {'args': {'CommandLine': 'echo hi'}, 'name': 'run_command'}, 'transcriptPath': str(ag_tx)}))
				self.assertEqual((0, 1), (spy_sql.call_count, spy_ptr.call_count))
				self.assertEqual(((), None), AppAspectPreToolGate.resolve_payload_apps({'conversationId': nc_cid, 'cwd': str(other), 'toolCall': {'args': {'CommandLine': 'echo hi'}, 'name': 'run_command'}, 'transcriptPath': str(ag_tx)}))
				self.assertEqual((1, 3), (spy_sql.call_count, spy_ptr.call_count))
			with mock.patch.object(AppRegistry, 'apps_root', return_value=apps_root):
				self.assertIn('blocked forbidden token', str(AppAspectPreToolGate.check('edit_file', {'DirectoryPath': 'sub', 'Path': 'a.php', 'Replacement': 'FORBIDDEN_TOKEN', 'Target': 'ok'}, {'cwd': str(mag)})))
				self.assertIn('blocked forbidden token', str(AppAspectPreToolGate.check('edit_file', {'Path': (mag / 'sub/a.php').as_uri(), 'Replacement': 'FORBIDDEN_TOKEN', 'Target': 'ok'}, {'cwd': str(ext)})))
				(mag / '\ua616/data/turns/tk-g.json').write_text(json.dumps({'status': 'open'}), encoding='utf-8')
				ActiveTurnPointer.write(mag / '\ua616/data/turns', p_cid, {'role': 'primary', 'turn_key': 'tk-g'})
				ActivePolicyProjection.sync(mag / '\ua616/data/turns', p_cid, 'tk-g', {'effective': {'grants': {'demo.soft_edit': ['any']}, 'restrictions': {}}, 'policy_sha256': 's', 'presets': [], 'registry_version': 'v'})
				self.assertIsNone(AppAspectPreToolGate.check('edit_file', {'DirectoryPath': str(mag / 'sub'), 'Path': 'a.php', 'Replacement': 'FORBIDDEN_TOKEN', 'Target': 'ok'}, {'conversationId': p_cid, 'cwd': str(ext)}))
			(mag / '\ua616/data/turns/tk-bad.json').write_text('{bad', encoding='utf-8')
			self.assertFalse(StagedGates._StagedGates__is_live_turn(mag / '\ua616/data/turns', 'tk-bad'))
			tmp_root, orig_is_dir, probed = (Path(tempfile.gettempdir()).resolve(), Path.is_dir, [])
			with mock.patch.object(Path, 'is_dir', lambda p: (probed.append(p), orig_is_dir(p))[1]):
				self.assertEqual(((), None), AppAspectPreToolGate.resolve_payload_apps({'cwd': str(solo), 'toolCall': {'args': {'TargetFile': str(solo / 'src/a.py')}, 'name': 'edit_file'}, 'workspacePaths': [str(solo)]}))
			self.assertFalse(any((p == tmp_root or p == tmp_root.parent for p in probed)))
		owners = Registry(WT_ROOT / 'paths.json', json.loads((WT_ROOT / 'paths.json').read_text(encoding='utf-8'))).owned_github_owners
		self.assertEqual((True, True), ('innomuebles' in owners, 'smokeday-com' in owners))
if '__main__' == __name__:
	unittest.main()