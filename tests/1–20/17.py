# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Apps.Magento.ModuleRelease.ModuleReleaseSpecification import ModuleReleaseSpecification
from Df.Apps.Magento.Sync.MagentoSnapshotReconciler import MagentoSnapshotReconciler
from Df.Harness.App.AppBoundarySpecification import AppBoundarySpecification
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
from Df.Harness.Gate.PlanDeliverableSpecification import PlanDeliverableSpecification
from Df.Harness.Git.GitHubReleaseService import GitHubReleaseService
from Df.Harness.Git.IssueCloseVerifier import IssueCloseVerifier
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreePathResolver import WorktreePathResolver
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.ParityAuditor import ParityAuditor
from Df.Harness.Issue.TurnAuditor import TurnAuditor
from Df.Harness.lib import cli_registry_defs, cli_registry_handlers, completion_core, hook_budget_ops, path_resolve
from agent_tools import path_registry, python_integrity, repo_tag_gate, storage
from agent_tools.tdd import diff_executability, exemption
import argparse
import atexit
import json
import tempfile
import unittest
# 2026-12-29
# "Pre-seed T17 and T128 temporary fixtures to eliminate duration jitter":
# https://github.com/dmitry-ai/harness/issues/1300
_TD_17 = tempfile.TemporaryDirectory()
atexit.register(_TD_17.cleanup)
_TMP_17 = Path(_TD_17.name).resolve()
for _tname in (f't{i}' for i in range(1, 18)):
	(_TMP_17 / _tname).mkdir(parents=True, exist_ok=True)
# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
class T17(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
	# 2026-12-26 "Eliminate T17 per-test duration spikes in hook closure and CLI deploy tests": https://github.com/dmitry-ai/harness/issues/976
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# 2026-12-29
	# "Pre-seed T17 and T128 temporary fixtures to eliminate duration jitter":
	# https://github.com/dmitry-ai/harness/issues/1300
	_WARM = (AppRegistry.find_aspect_spec('magento.module_release', primary=_WT), AppRegistry.load_symbol('magento', 'cli_adapter'), AspectCatalog.default_registry(), PlanDeliverableSpecification, StageAdapter, TurnAuditor(_TMP_17 / 't1', {'touched_files': []}).audit(), cli_registry_defs.dfh_ensure_builtin_plugins('magento-deploy'), completion_core, diff_executability, exemption, hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]), path_registry, path_resolve.dfh_load_registry(), python_integrity, repo_tag_gate, storage)
	_LEGACY = (
		'scripts/Df/Harness/Magento/DeployConfig.py',
		'scripts/Df/Harness/Magento/DeployGuard.py',
		'scripts/Df/Harness/Magento/DeployOrchestrator.py',
		'scripts/Df/Harness/Magento/DeployPlanBuilder.py',
		'scripts/Df/Harness/Magento/DeployStateStore.py',
		'scripts/Df/Harness/Git/MagentoComposerLocator.py',
		'scripts/Df/Harness/Git/MagentoModuleReleaseSpecification.py',
	)
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
	# 2026-12-29
	# "Pre-seed T17 and T128 temporary fixtures to eliminate duration jitter":
	# https://github.com/dmitry-ai/harness/issues/1300
	_td: tempfile.TemporaryDirectory[str] | None = _TD_17
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		cls_obj = AppRegistry.load_symbol('magento', 'cli_adapter', primary=self._WT)
		self.assertIs(MagentoCliAdapter, cls_obj)
		checked = ('scripts/Df/Apps/Magento/Cli/MagentoCliAdapter.py', 'scripts/Df/Harness/Git/GitHubReleaseService.py', 'scripts/Df/Harness/Git/IssueCloseVerifier.py', 'scripts/Df/Harness/Issue/TurnAuditor.py', 'scripts/Df/Harness/lib/cli_registry_defs.py', 'scripts/Df/Harness/lib/cli_registry_handlers.py')
		for rel in checked:
			self.assertEqual([], AppBoundarySpecification.evaluate_source((self._WT / rel).read_text(encoding='utf-8'), rel_path=rel), rel)
		for rel in self._LEGACY:
			self.assertFalse((self._WT / rel).exists(), f'Legacy file still exists: {rel}')
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		parser = self._build_parser()
		cmds = set(cli_registry_defs.REGISTRY)
		for c in ('magento-deploy', 'magento-deploy-lease', 'magento-module-release-check', 'magento-sync', 'magento-verify-local'):
			self.assertIn(c, cmds)
		a1 = parser.parse_args(['magento-deploy', 'run', 'proj', '--env', 'production', '--dry-run', '--file', 'app/etc/a.php', '--delete', 'app/etc/old.php'])
		self.assertEqual(('run', 'production', True, ['app/etc/a.php'], ['app/etc/old.php']), (a1.action, a1.env, a1.dry_run, a1.file, a1.delete))
		a2 = parser.parse_args(['magento-deploy-lease', 'clear-quarantine', 'proj', '--env', 'production', '--force', '--reason', 'flock exited'])
		self.assertEqual(('clear-quarantine', 'production', True, 'flock exited'), (a2.action, a2.env, a2.force, a2.reason))
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		a3 = parser.parse_args(['magento-sync', 'pull-snapshot', 'proj', '--env', 'production', '--dry-run'])
		self.assertEqual(('pull-snapshot', 'production', 'delta', True), (a3.action, a3.env, a3.mode, a3.dry_run))
		a4 = parser.parse_args(['magento-verify-local', 'proj', '--url', 'http://localhost.com:2266/', '--format', 'text'])
		self.assertEqual((['http://localhost.com:2266/'], 'text'), (a4.url, a4.format))
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t3')
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			store, _ = self._seed_project(root)
			(store / 'app/etc/a.php').write_text('<?php\nreturn 1;\n', encoding='utf-8')
			staged = cli_registry_handlers.dfh_exec_magento_deploy(SimpleNamespace(action='stage', delete=['app/etc/old.php'], file=['app/etc/a.php'], format='json', project=root, run_id='r1', store_root=None))
			self.assertTrue(staged['valid'] and ('app/etc/a.php',) == staged['upload_paths'] and ('app/etc/old.php',) == staged['delete_paths'])
			self.assertFalse(MagentoCliAdapter.exec_deploy(SimpleNamespace(action='stage', delete=[], file=['missing.php'], project=root, run_id=None, store_root=None))['valid'])
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t4')
		self._seed_project(root)
		st_all = cli_registry_handlers.dfh_exec_magento_deploy_lease(SimpleNamespace(action='status', env='all', force=False, owner='', project=root, reason=''))
		self.assertTrue(st_all['valid'] and 'local' in st_all['envs'] and 'production' in st_all['envs'])
		miss_env = cli_registry_handlers.dfh_exec_magento_deploy_lease(SimpleNamespace(action='release', env='all', force=False, owner='', project=root, reason=''))
		self.assertFalse(miss_env['valid'])
		orch = MagentoDeployOrchestrator(root)
		orch.leases.quarantine('production', owner='w1', reason='timeout')
		clr = cli_registry_handlers.dfh_exec_magento_deploy_lease(SimpleNamespace(action='clear-quarantine', env='production', force=True, owner='', project=root, reason='confirmed exited'))
		self.assertTrue(clr['valid'] and clr['cleared'])
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		adapter = AppRegistry.load_symbol('magento', 'cli_adapter', primary=self._WT)
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t5')
		# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
		store, ref_root = self._seed_project(root, with_ref=True)
		(ref_root / '2.4.7-p4/lib/web/u.js').write_text('a\n', encoding='utf-8', newline='\n')
		(store / 'lib/web/u.js').write_text('b\n', encoding='utf-8', newline='\n')
		(store / '.gitignore').write_text('*\n!*/', encoding='utf-8', newline='\n')
		# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
		chk = cli_registry_handlers.dfh_exec_magento_sync(SimpleNamespace(action='reconcile-gitignore', check=True, dry_run=False, env='', m2_versions_root=ref_root, no_reconcile_gitignore=False, no_win_adaptations=False, path=[], project=root, store_root=store))
		self.assertEqual((False, ('lib/web/u.js',)), (chk['valid'], chk['added']))
		miss = cli_registry_handlers.dfh_exec_magento_sync(SimpleNamespace(action='audit-drift', check=False, dry_run=False, env='', m2_versions_root=ref_root, no_reconcile_gitignore=False, no_win_adaptations=False, path=[], project=root, store_root=store))
		self.assertFalse(miss['valid'])
		rem_ok = json.dumps({'core_version': '2.4.7-p4', 'hashes': {}, 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []})
		tr = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda argv, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout=rem_ok, stderr=''))
		rec_fn = lambda proj, **kw: MagentoSnapshotReconciler(proj, transport=tr, **kw)
		dr = adapter.exec_sync(SimpleNamespace(action='audit-drift', env='production', m2_versions_root=ref_root, path=[], project=root, store_root=store), reconciler_factory=rec_fn)
		self.assertTrue(dr['valid'])
		pull = adapter.exec_sync(SimpleNamespace(action='pull-snapshot', dry_run=True, env='production', m2_versions_root=ref_root, no_reconcile_gitignore=False, no_win_adaptations=False, project=root, store_root=store), reconciler_factory=rec_fn)
		self.assertTrue(pull['valid'] and pull['dry_run'])
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t6')
		res = cli_registry_handlers.dfh_exec_magento_module_release_check(SimpleNamespace(module=[], offline=True, target=root))
		self.assertTrue(res['valid'] and 0 == res['module_count'])
		self.assertIsNone(cli_registry_handlers.dfh_format_magento_module_release_check(res, SimpleNamespace(format='json')))
		txt = cli_registry_handlers.dfh_format_magento_module_release_check(res, SimpleNamespace(format='text'))
		self.assertIn('Magento Composer module release check', str(txt))
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		mod = self._tmp_root('t7') / 'mod'
		mod.mkdir()
		(mod / 'composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.2.3'}), encoding='utf-8')
		svc = GitHubReleaseService(gh_runner=lambda argv, input_text=None: SimpleNamespace(returncode=0, stdout='{}', stderr=''))
		with patch.object(EvidenceWorkspace, 'origin_repo_slug', return_value='o/r'):
			with self.assertRaises(ValueError):
				svc.edit(repo='o/r', repo_root=mod, tag='1.2.3', title='Non-empty title rejected')
		gate = SimpleNamespace(root=mod)
		cache = SimpleNamespace(dirty_referencing_issue=lambda *_a, **_k: [], find_commit_for_issue=lambda *_a, **_k: 'a' * 40, is_commit_on_upstream=lambda *_a, **_k: True)
		with patch.object(EvidenceWorkspace, 'find_tracked_child_issues', return_value=[]), patch('agent_tools.repo_tag_gate.finalize_commit_close_check', return_value={'commit_sha': 'a' * 40, 'pushed': True, 'verified': True}), patch.object(ModuleReleaseSpecification, 'commit_touches_programming', return_value=True), patch.object(ModuleReleaseSpecification, 'verify_release_error', return_value='UNRELEASED_MOD'):
			with self.assertRaises(ValueError) as ctx:
				IssueCloseVerifier(gate).verify('o/r', 1, git_cache=cache)
		self.assertIn('UNRELEASED_MOD', str(ctx.exception))
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		adapter = AppRegistry.load_symbol('magento', 'cli_adapter', primary=self._WT)
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t8')
		store, _ = self._seed_project(root)
		(store / '.git').mkdir()
		(store / 'vendor/ngp/core/.git').mkdir(parents=True)
		heads = adapter.collect_repo_heads(root, store_root=store, head_reader=lambda p: f'sha-{p.name}')
		self.assertEqual(f'sha-{store.name}', heads[store.as_posix()])
		self.assertEqual('sha-core', heads[(store / 'vendor/ngp/core').as_posix()])
		with self.assertRaises(ValueError):
			adapter.exec_deploy(SimpleNamespace(action='unknown', project=root))
		with self.assertRaises(ValueError):
			adapter.exec_sync(SimpleNamespace(action='unknown', project=root))
		txt = adapter.format_deploy_text({'dry_run': False, 'env': 'production', 'errors': ['BOOM'], 'in_sync': False, 'plan': {'strategy': 'HotOverlayPlan'}, 'valid': False})
		self.assertTrue('HotOverlayPlan' in txt and 'BOOM' in txt and 'in_sync=False' in txt)
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		scripts_dir = self._WT / 'scripts'
		# 2026-12-26 "Eliminate T17 per-test duration spikes in hook closure and CLI deploy tests": https://github.com/dmitry-ai/harness/issues/976
		mod_cache: dict[str, str | None] = {}
		for n in ('check_markdown_slop.py', 'check_pre_invocation.py', 'check_rules_and_server_gate.py', 'PreInvocationGate.py'):
			_, mods = hook_budget_ops._walk_hook_closure(self._WT, scripts_dir, hook_budget_ops.HOOK_TRANSITIVE_POLICIES[n]['roots'], mod_cache=mod_cache)
			self.assertEqual([], [m for m in mods if m.startswith('Df.Apps')], f'{n} leaked Df.Apps')
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		base = self._tmp_root('t10')
		mod = base / 'mod'
		mod.mkdir()
		(mod / 'composer.json').write_text(json.dumps({'name': 'ngp/core', 'type': 'magento2-module', 'version': '1.2.3'}), encoding='utf-8')
		aud = TurnAuditor(mod, {'touched_files': [str(mod / 'composer.json')]})
		aud.git_cache = SimpleNamespace(has_dirty_for_paths=lambda *_a, **_k: False, latest_commit_urls_for_files=lambda *_a, **_k: {'https://github.com/o/r/issues/1'})
		with patch('agent_tools.path_registry.project_paths', return_value=SimpleNamespace(code_repos=(), data_dir=mod / 'data', evidence_dir=mod / 'ev', similar_projects=(), turns_dir=mod / 'turns')), patch.object(RepoGate, 'is_issue_tracked', lambda s: s.root == mod), patch.object(RepoGate, 'verify_issue_ready_for_close', return_value={'verified': True}), patch.object(EvidenceWorkspace, 'origin_repo_slug', return_value='o/r'), patch.object(EvidenceWorkspace, 'evidence_issue_files', return_value=[]), patch.object(ParityAuditor, 'audit', return_value={}), patch.object(ModuleReleaseSpecification, 'audit_turn_repo', return_value=['TURN_MOD_ERR']), patch.object(WorktreePathResolver, 'resolve', return_value=(mod, 'composer.json')), patch('agent_tools.tdd.diff_executability.check_touched_mixed_commit_warning', return_value=None):
			res_aud = aud.audit()
		self.assertIn('TURN_MOD_ERR', res_aud['violations'])
		plain = base / 'plain'
		plain.mkdir()
		(plain / 'a.py').write_text('x = 1\n', encoding='utf-8')
		aud2 = TurnAuditor(plain, {'touched_files': [str(plain / 'a.py')]})
		aud2.git_cache = SimpleNamespace(has_dirty_for_paths=lambda *_a, **_k: False, latest_commit_urls_for_files=lambda *_a, **_k: {'https://github.com/o/r/issues/1'})
		with patch('agent_tools.path_registry.project_paths', return_value=SimpleNamespace(code_repos=(), data_dir=plain / 'data', evidence_dir=plain / 'ev', similar_projects=(), turns_dir=plain / 'turns')), patch.object(RepoGate, 'is_issue_tracked', lambda s: s.root == plain), patch.object(RepoGate, 'verify_issue_ready_for_close', return_value={'verified': True}), patch.object(EvidenceWorkspace, 'origin_repo_slug', return_value='o/r'), patch.object(EvidenceWorkspace, 'evidence_issue_files', return_value=[]), patch.object(ParityAuditor, 'audit', return_value={}), patch.object(WorktreePathResolver, 'resolve', return_value=(plain, 'a.py')), patch('agent_tools.tdd.diff_executability.check_touched_mixed_commit_warning', return_value=None), patch.object(AppRegistry, 'load_symbol') as mock_ls:
			aud2.audit()
		mock_ls.assert_not_called()
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t11')
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			store, _ = self._seed_project(root)
			self.assertFalse(MagentoCliAdapter.exec_deploy(self._run_args(root, env=''))['valid'])
			self.assertFalse(MagentoCliAdapter.exec_deploy(self._run_args(root, dry_run=False))['valid'])
			orch = MagentoDeployOrchestrator(root, git_blob_fn=lambda _r, rel: (store / rel).read_bytes() if (store / rel).is_file() else None)
			dry = MagentoCliAdapter.exec_deploy(self._run_args(root, run_id='dry1'), orchestrator_factory=lambda _p: orch, head_reader=lambda _p: 'a' * 40)
			self.assertTrue(dry['valid'] and dry['dry_run'])
			self.assertIsNone(cli_registry_handlers.dfh_format_magento_deploy(dry, SimpleNamespace(format='json')))
			self.assertIn('valid=True', str(cli_registry_handlers.dfh_format_magento_deploy(dry, SimpleNamespace(format='text'))))
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		pol = hook_budget_ops.HOOK_TRANSITIVE_POLICIES['check_stop_gate.py']
		_, mods = hook_budget_ops._walk_hook_closure(self._WT, self._WT / 'scripts', pol['roots'])
		self.assertEqual([], [m for m in mods if m.startswith('Df.Apps')])
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t13')
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			self._seed_project(root)
			ok_ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 128, 'errors': [], 'ok': True, 'status': 200, 'url': u})
			orch = MagentoDeployOrchestrator(root, verifier=ok_ver)
			v_args = SimpleNamespace(action='verify-local', asset_url=[], conversation='cid1', env='local', format='json', http_timeout=15.0, owner='bot', payload_dir=None, project=root, store_root=None, url=['http://localhost.com:2266/'])
			ver = MagentoCliAdapter.exec_verify_local(v_args, orchestrator_factory=lambda _p: orch, verifier_factory=lambda: ok_ver, head_reader=lambda _p: 'b' * 40)
			self.assertTrue(ver['valid'] and 0 == ver['exit_code'] and 'local' == ver['env'] and [] == ver['errors'])
			with patch('Df.Apps.Magento.Cli.MagentoCliAdapter.StorefrontVerifier', return_value=ok_ver):
				via_h = cli_registry_handlers.dfh_exec_magento_verify_local(SimpleNamespace(asset_url=[], conversation='', env='local', http_timeout=30.0, owner='bot', payload_dir=None, project=root, store_root=None, url=[]))
			via_d = MagentoCliAdapter.exec_deploy(SimpleNamespace(action='verify-local', asset_url=[], conversation='', env='local', http_timeout=30.0, owner='bot', payload_dir=None, project=root, store_root=None, url=[]), orchestrator_factory=lambda _p: orch, head_reader=lambda _p: 'b' * 40)
			bad_ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 0, 'errors': ['HTTP_STATUS: 500'], 'ok': False, 'status': 500, 'url': u})
			fail_res = MagentoCliAdapter.exec_verify_local(v_args, orchestrator_factory=lambda _p: orch, verifier_factory=lambda: bad_ver, head_reader=lambda _p: 'b' * 40)
			txt = MagentoCliAdapter.format_deploy_text(fail_res)
			self.assertTrue(via_h['valid'] and via_d['valid'] and (not fail_res['valid']) and 'env=local' in txt and 'HTTP_STATUS: 500' in txt)
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t14')
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			store, _ = self._seed_project(root)
			(store / 'app/etc/a.php').write_text('<?php\nreturn 1;\n', encoding='utf-8')
			ok_ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 64, 'errors': [], 'ok': True, 'status': 200, 'url': u})
			pref = lambda _e, _w, _c: {'core_version': '2.4.7-p4', 'errors': [], 'files': {}, 'installed_packages': {}, 'topology': {}}
			orch = MagentoDeployOrchestrator(root, git_blob_fn=lambda _r, rel: (store / rel).read_bytes() if (store / rel).is_file() else None, preflight_fn=pref, verifier=ok_ver)
			orch_fn = lambda _p: orch
			v_res = MagentoCliAdapter.exec_verify_local(SimpleNamespace(asset_url=[], conversation='', env='local', http_timeout=30.0, owner='bot', payload_dir=None, project=root, store_root=None, url=[]), orchestrator_factory=orch_fn, verifier_factory=lambda: ok_ver, head_reader=lambda _p: 'a' * 40)
			st1 = MagentoCliAdapter.exec_deploy(SimpleNamespace(action='stage', delete=[], file=['app/etc/a.php'], project=root, run_id='s1', store_root=None), orchestrator_factory=orch_fn)
			prod_ok = MagentoCliAdapter.exec_deploy(self._run_args(root, env='production', payload_dir=Path(st1['payload_dir']), run_id='p1'), orchestrator_factory=orch_fn, head_reader=lambda _p: 'a' * 40)
			# 2026-12-26 "Eliminate T17 per-test duration spikes in hook closure and CLI deploy tests": https://github.com/dmitry-ai/harness/issues/976
			self.assertTrue(v_res['valid'] and prod_ok['valid'] and prod_ok['dry_run'])
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t15')
		store = root / 'nested-store'
		(root / '\ua616/apps/magento').mkdir(parents=True, exist_ok=True)
		(store / 'app/etc').mkdir(parents=True, exist_ok=True)
		(store / '.git').mkdir()
		(store / 'vendor/ngp/core/.git').mkdir(parents=True)
		(store / 'app/etc/x.php').write_text('<?php\n', encoding='utf-8')
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'schema_version': 1}), encoding='utf-8')
		(root / '\ua616/environments.json').write_text(json.dumps({'environments': {'production': {'confinement_prefix': '/srv/s', 'kind': 'remote', 'root_dir': '/srv/s/html', 'ssh_target': 'u@h'}}, 'schema_version': 1}), encoding='utf-8')
		fake_pp = SimpleNamespace(code_repos=(), paths_str={'client_code_dir': store.as_posix()}, var=lambda _k: '')
		with patch('agent_tools.path_registry.project_paths', return_value=fake_pp):
			heads = MagentoCliAdapter.collect_repo_heads(root, head_reader=lambda p: f'h-{p.name}')
			st = MagentoCliAdapter.exec_deploy(SimpleNamespace(action='stage', delete=[], file=['app/etc/x.php'], project=root, run_id='fb1', store_root=None))
		self.assertTrue(st['valid'] and store.as_posix() in heads and (store / 'vendor/ngp/core').as_posix() in heads)
	# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t16')
		with patch('Df.Harness.Deploy.SshPosixTransport.tool_path', return_value=Path('C:/tools/cygwin/bin/ssh.exe')) as m_tp:
			tr = SshPosixTransport(project_root=root)
			m_tp.assert_not_called()
			argv1 = tr.build_ssh_argv('u@h')
			argv2 = tr.build_ssh_argv('u@h')
			self.assertEqual(1, m_tp.call_count)
			self.assertEqual('C:/tools/cygwin/bin/ssh.exe', argv1[0])
			self.assertEqual(argv1, argv2)
		cache: dict[str, str | None] = {}
		pol = hook_budget_ops.HOOK_TRANSITIVE_POLICIES['check_pre_invocation.py']
		hook_budget_ops._walk_hook_closure(self._WT, self._WT / 'scripts', pol['roots'], mod_cache=cache)
		self.assertTrue(bool(cache))
		with patch('os.path.isfile', side_effect=AssertionError('uncached stat')) as m_is:
			hook_budget_ops._mod_to_rel(next(iter(cache)), self._WT / 'scripts', self._WT, cache)
		m_is.assert_not_called()
	# 2026-12-26 "Eliminate T17 per-test duration spikes in hook closure and CLI deploy tests": https://github.com/dmitry-ai/harness/issues/976
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
		root = self._tmp_root('t17')
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			store, _ = self._seed_project(root)
			(store / 'app/etc/a.php').write_text('<?php\nreturn 1;\n', encoding='utf-8')
			orch = MagentoDeployOrchestrator(root, git_blob_fn=lambda _r, rel: (store / rel).read_bytes() if (store / rel).is_file() else None)
			run_f = MagentoCliAdapter.exec_deploy(self._run_args(root, file=['app/etc/a.php'], run_id='dry2'), orchestrator_factory=lambda _p: orch, head_reader=lambda _p: 'a' * 40)
			orch.receipts.save('local', repo_heads={}, payload_sha256='1' * 64, valid=True)
			ok_m, msg_m = orch.receipts.verify('local', repo_heads={}, payload_sha256='0' * 64)
			self.assertTrue(run_f['valid'] and run_f['dry_run'] and (not ok_m) and 'payload_sha256 mismatch' in msg_m)
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`T17.t2()`
	@staticmethod
	def _build_parser() -> argparse.ArgumentParser:
		p = argparse.ArgumentParser(prog='harness')
		sub = p.add_subparsers(dest='cmd')
		for cmd in ('magento-deploy', 'magento-deploy-lease', 'magento-module-release-check', 'magento-sync', 'magento-verify-local'):
			cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd=cmd)
		return p
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# @used-by :meth:`T17.t11()`
	# @used-by :meth:`T17.t14()`
	# @used-by :meth:`T17.t17()`
	@staticmethod
	def _run_args(root: Path, **kw) -> SimpleNamespace:
		base = {'action': 'run', 'conversation': '', 'delete': [], 'dry_run': True, 'env': 'local', 'file': [], 'owner': 'bot', 'payload_dir': None, 'project': root, 'run_id': None, 'store_root': None, 'timeout': 60.0, 'ttl': 60.0, 'wait': False}
		base.update(kw)
		return SimpleNamespace(**base)
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# 2026-12-26 "Fix cold-start duration spikes in T17 and T23 via lazy SSH resolution": https://github.com/dmitry-ai/harness/issues/973
	# @used-by :meth:`T17.t11()`
	# @used-by :meth:`T17.t13()`
	# @used-by :meth:`T17.t14()`
	# @used-by :meth:`T17.t17()`
	# @used-by :meth:`T17.t3()`
	# @used-by :meth:`T17.t4()`
	# @used-by :meth:`T17.t5()`
	# @used-by :meth:`T17.t8()`
	@staticmethod
	def _seed_project(root: Path, *, with_ref: bool=False) -> tuple[Path, Path]:
		store, ref_root = (root / 'store', root / 'm2v')
		ref_v = ref_root / '2.4.7-p4'
		dirs = (root / '\ua616/apps/magento', store / 'app/etc', store / 'lib/web', ref_v / 'lib/web') if with_ref else (root / '\ua616/apps/magento', store / 'app/etc')
		for d in dirs:
			d.mkdir(parents=True, exist_ok=True)
		(root / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
		cfg_doc = {'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps(cfg_doc), encoding='utf-8')
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'http://localhost.com:2266', 'verify_urls': ['http://localhost.com:2266/']}, 'production': {'confinement_prefix': '/home/u/site/html', 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/home/u/site/html', 'ssh_target': 'u@host', 'verify_urls': ['https://example.com/']}}, 'schema_version': 1}
		(root / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		lock_doc = {'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]}
		for base in ((store, ref_v) if with_ref else (store,)):
			(base / 'composer.lock').write_text(json.dumps(lock_doc), encoding='utf-8')
		return (store, ref_root)
	# 2026-12-27 "Eliminate per-test TemporaryDirectory cleanup spikes in T10 and T17": https://github.com/dmitry-ai/harness/issues/1022
	# @used-by :meth:`T17.t10()`
	# @used-by :meth:`T17.t11()`
	# @used-by :meth:`T17.t13()`
	# @used-by :meth:`T17.t14()`
	# @used-by :meth:`T17.t15()`
	# @used-by :meth:`T17.t16()`
	# @used-by :meth:`T17.t17()`
	# @used-by :meth:`T17.t3()`
	# @used-by :meth:`T17.t4()`
	# @used-by :meth:`T17.t5()`
	# @used-by :meth:`T17.t6()`
	# @used-by :meth:`T17.t7()`
	# @used-by :meth:`T17.t8()`
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root