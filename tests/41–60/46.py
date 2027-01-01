# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
# 2026-12-27
# "Separate expected environment config diffs in MagentoSnapshotReconciler.audit_drift":
# https://github.com/dmitry-ai/harness/issues/1130
from Df.Apps.Magento.Sync.CoreModificationAuditor import CoreModificationAuditor
# 2026-12-27
# "Add confined remote log pruning to magento-sync":
# https://github.com/dmitry-ai/harness/issues/1116
from Df.Apps.Magento.Sync.MagentoLogPruner import MagentoLogPruner
from Df.Apps.Magento.Sync.MagentoSnapshotReconciler import MagentoSnapshotReconciler
from Df.Apps.Magento.Sync.SnapshotPolicySpecification import SnapshotPolicySpecification
# 2026-12-29
# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
# https://github.com/dmitry-ai/harness/issues/1201
from Df.Apps.Magento.Sync.SnapshotPullRequest import SnapshotPullRequest
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
from Df.Harness.lib import cli_registry_defs
from unittest.mock import patch
import argparse
# 2026-12-29
# "Eliminate per-test TemporaryDirectory and lazy-import duration spikes in T21":
# https://github.com/dmitry-ai/harness/issues/1294
import atexit
# 2026-12-30
# "Extract MagentoLogPruner remote PHP blob into prune_logs.php":
# https://github.com/dmitry-ai/harness/issues/1367
import base64
import io
import json
import re
import shutil
import tarfile
import tempfile
import unittest
# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
class T46(unittest.TestCase):
	# 2026-12-29
	# "Eliminate per-test TemporaryDirectory and lazy-import duration spikes in T21":
	# https://github.com/dmitry-ai/harness/issues/1294
	_ROOT = Path(tempfile.mkdtemp(prefix='df_t46_')).resolve()
	atexit.register(shutil.rmtree, _ROOT, True)
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._dir('t1')
		store, ref_root, cfg = self._seed_store(root)
		inv = {'core_version': '2.4.8-p5', 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}
		tar_gz = self._make_tar_gz({'./composer.lock': json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.8-p5'}]}).encode('utf-8'), './app/code/Inno/New.php': b'<?php\n'})
		rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport(inv, tar_gz), local_versions_root=ref_root)
		with self.assertRaises(TypeError):
			rec.pull_snapshot('production', snapshot_name='2026-12-26')
		with self.assertRaises(TypeError):
			rec.pull_snapshot('production', target_dir=root / 'other')
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		res = rec.pull_snapshot('production', SnapshotPullRequest(apply_win_adaptations=False, reconcile_gitignore=False))
		siblings = sorted((p.name for p in store.parent.parent.iterdir()))
		self.assertTrue(res['valid'] and store.as_posix() == res['target_dir'] and (store / 'app/code/Inno/New.php').is_file() and ['2025-09-03'] == siblings)
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._dir('t2')
		store, ref_root, cfg = self._seed_store(root, local_ver='2.4.3', ref_ver='2.4.8-p5')
		stale = store / 'app/code/Stale/KeepDuringDryRun.php'
		stale.parent.mkdir(parents=True, exist_ok=True)
		stale.write_text('<?php\n', encoding='utf-8')
		calls: list[str] = []
		inv = {'core_version': '2.4.8-p5', 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}
		rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport(inv, b'', calls), local_versions_root=ref_root)
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		dry = rec.pull_snapshot('production', SnapshotPullRequest(dry_run=True))
		self.assertTrue(dry['valid'] and dry['dry_run'] and ['run'] == calls and store.as_posix() == dry['target_dir'] and stale.is_file())
		self.assertEqual(('2.4.3', '2.4.8-p5', False), (dry['local_core_version'], dry['remote_core_version'], dry['core_version_match']))
		inv_bad = {**inv, 'top_level': [{'bytes': 0, 'name': 'rogue_dir', 'type': 'dir'}]}
		rec_bad = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport(inv_bad, b''), local_versions_root=ref_root)
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		self.assertFalse(rec_bad.pull_snapshot('production', SnapshotPullRequest(dry_run=True))['valid'])
		self.assertTrue(rec_bad.pull_snapshot('production', SnapshotPullRequest(allow_anomalies=True, dry_run=True))['valid'])
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, store, ref_root, cfg, items, tar_gz = self._T3_FIX
		inv = {'core_version': '2.4.8-p5', 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}
		rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport(inv, tar_gz), local_versions_root=ref_root)
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		res = rec.pull_snapshot('production', SnapshotPullRequest(apply_win_adaptations=False, mode='delta', reconcile_gitignore=False))
		kept_keys = ('env', 'auth', 'dotenv', 'git', 'nested_git', 'nested_file', 'idea', 'var', 'gen', 'media', 'static', 'gi')
		self.assertTrue(res['valid'] and (store / 'app/code/Inno/Fresh.php').is_file() and (store / 'vendor/magento/module-email/Clean.php').is_file())
		self.assertTrue(all((items[k].is_file() for k in kept_keys)))
		self.assertTrue(all((not items[k].exists() for k in ('stale_app', 'stale_vendor', 'stale_err'))))
		self.assertEqual(3, res['pruned_files'])
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		root = self._dir('t4')
		store, ref_root, cfg = self._seed_store(root)
		existing = store / 'app/code/Keep/Existing.php'
		existing.parent.mkdir(parents=True, exist_ok=True)
		existing.write_text('<?php\n', encoding='utf-8')
		inv = {'core_version': '2.4.8-p5', 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}
		evil_tar = self._make_tar_gz({'./app/code/New/A.php': b'<?php\n', '../escape.txt': b'bad'})
		rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport(inv, evil_tar), local_versions_root=ref_root)
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		res = rec.pull_snapshot('production', SnapshotPullRequest(apply_win_adaptations=False, reconcile_gitignore=False))
		self.assertTrue((not res['valid']) and existing.is_file() and (not (store / 'app/code/New/A.php').exists()))
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		p = argparse.ArgumentParser()
		sub = p.add_subparsers(dest='cmd')
		cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='magento-sync')
		ns = p.parse_args(['magento-sync', 'pull-snapshot', 'proj', '--env', 'production', '--mode', 'delta', '--dry-run'])
		self.assertTrue('delta' == ns.mode and ns.dry_run and (not hasattr(ns, 'snapshot')) and (not hasattr(ns, 'target_dir')))
		for bad_flag in ('--snapshot', '--target-dir'):
			with self.assertRaises(SystemExit):
				p.parse_args(['magento-sync', 'pull-snapshot', 'proj', '--env', 'production', bad_flag, '2026-12-26'])
		root = self._dir('t5')
		store, ref_root, cfg = self._seed_store(root)
		inv = {'core_version': '2.4.8-p5', 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}
		rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport(inv, b''), local_versions_root=ref_root)
		cli_res = MagentoCliAdapter.exec_sync(SimpleNamespace(action='pull-snapshot', dry_run=True, env='production', m2_versions_root=ref_root, mode='delta', project=root, store_root=store), reconciler_factory=lambda *a, **k: rec)
		self.assertTrue(cli_res['valid'] and cli_res['dry_run'] and store.as_posix() == cli_res['target_dir'])
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		pol = SnapshotPolicySpecification(extra_includes=('pub', 'var', 'custom'))
		self.assertEqual((False, 'DENIED_SEGMENT'), pol.is_path_allowed('.idea/workspace.xml'))
		self.assertEqual((False, 'DENIED_SEGMENT'), pol.is_path_allowed('app/code/.idea/misc.xml'))
		self.assertEqual((False, 'OUTSIDE_ALLOWLIST'), pol.is_path_allowed('.gitignore'))
		self.assertEqual((False, 'OUTSIDE_ALLOWLIST'), pol.is_path_allowed('.editorconfig'))
		self.assertTrue('.gitignore' not in pol.allowlist_roots() and '.editorconfig' not in pol.allowlist_roots() and '.gitignore' in pol.KNOWN_TOP_LEVEL_NAMES and '.editorconfig' in pol.KNOWN_TOP_LEVEL_NAMES)
		self.assertEqual((False, 'DENIED_PREFIX'), pol.is_path_allowed('pub/media/a.jpg'))
		self.assertEqual((False, 'DENIED_PREFIX'), pol.is_path_allowed('pub/static/a.js'))
		self.assertEqual((False, 'DENIED_PREFIX'), pol.is_path_allowed('var/log/a.log'))
		self.assertEqual((False, 'DENIED_JUNK_SUFFIX'), pol.is_path_allowed('custom/dump.sql'))
		self.assertTrue(pol.is_path_allowed('pub/static/.htaccess')[0] and pol.is_path_allowed('custom/tool.php')[0])
		prunes = SnapshotPolicySpecification.build_find_prune_args(SshPosixTransport.posix_quote)
		self.assertTrue("'.idea'" in prunes and "'.git'" in prunes and "'pub/static'" in prunes and "'pub/media'" in prunes)
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root = self._dir('t7')
		store, ref_root, cfg = self._seed_store(root, local_ver='2.4.8-p5', ref_ver='2.4.8-p5')
		items = self._seed_protected_and_stale(store)
		extra_files = {'nested_sub': store / 'vendor/ngp/core/etc/local.xml', 'ec': store / '.editorconfig', 'junk': store / 'app/code/Custom/dump.sql', 'real_f': store / 'vendor/ngp/core/etc/Sub/Keep.php', 'link_f': store / 'custom_link/Sub/Dummy.php'}
		for k, fp in extra_files.items():
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(f'keep-{k}\n', encoding='utf-8')
		seen: list[str] = []
		inv = {'core_version': '2.4.8-p5', 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': [{'bytes': 10, 'name': '.gitignore', 'type': 'file'}, {'bytes': 10, 'name': '.editorconfig', 'type': 'file'}]}
		tar_ok = self._make_tar_gz({'./composer.lock': json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.8-p5'}]}).encode('utf-8'), './app/code/Inno/New.php': b'<?php\n'})
		rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport(inv, tar_ok, seen=seen), local_versions_root=ref_root)
		orig_resolve, orig_sym, link_root, real_root = (Path.resolve, Path.is_symlink, store / 'custom_link', store / 'vendor/ngp/core/etc')
		with patch.object(Path, 'resolve', autospec=True, side_effect=lambda p, *a, **k: orig_resolve(real_root / p.relative_to(link_root), *a, **k) if p == link_root or link_root in p.parents else orig_resolve(p, *a, **k)), patch.object(Path, 'is_symlink', autospec=True, side_effect=lambda p: True if p == link_root else orig_sym(p)):
			# 2026-12-29
			# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
			# https://github.com/dmitry-ai/harness/issues/1201
			res = rec.pull_snapshot('production', SnapshotPullRequest(apply_win_adaptations=False, include_paths=('pub', 'var', 'vendor/ngp/core/etc', 'custom_link/Sub'), mode='full', reconcile_gitignore=False))
		self.assertTrue(res['valid'] and any(("'.idea'" in s or '".idea"' in s for s in seen)) and extra_files['nested_sub'].is_file() and extra_files['ec'].is_file() and extra_files['junk'].is_file() and extra_files['real_f'].is_file() and items['media'].is_file() and items['static'].is_file() and items['var'].is_file() and items['gi'].is_file())
		bad_tar = self._make_tar_gz({'./.gitignore': b'overwritten\n'})
		# 2026-12-29
		# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
		# https://github.com/dmitry-ai/harness/issues/1201
		res_gi = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport(inv, bad_tar), local_versions_root=ref_root).pull_snapshot('production', SnapshotPullRequest(apply_win_adaptations=False, mode='full', reconcile_gitignore=False))
		self.assertTrue((not res_gi['valid']) and 'keep-gi\n' == items['gi'].read_text(encoding='utf-8'))
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		reg = SimpleNamespace(get=lambda _n: {'confinement_prefix': '/home/u/site/html', 'deploy_key': '', 'env_vars': {}, 'root_dir': '/home/u/site/html', 'ssh_options': (), 'ssh_target': 'u@host'})
		calls: list[str] = []
		seen: list[str] = []
		out = {'deleted_files': ['var/log/mage2.pro/a.log'], 'missing_files': ['var/report/b.log'], 'rejected_files': []}
		pruner = MagentoLogPruner(Path('.'), registry=reg, transport=self._transport(out, b'', calls=calls, seen=seen))
		paths = ('var/log/mage2.pro/a.log', 'var/report/b.log')
		dry = pruner.prune_logs('production', paths, dry_run=True)
		self.assertTrue(dry['valid'] and dry['dry_run'] and [] == calls and list(paths) == dry['planned_files'])
		live = pruner.prune_logs('production', paths, dry_run=False)
		self.assertTrue(live['valid'] and (not live['dry_run']) and ['run'] == calls)
		self.assertEqual(['var/log/mage2.pro/a.log'], live['deleted_files'])
		self.assertEqual(['var/report/b.log'], live['missing_files'])
		# 2026-12-30
		# "Extract MagentoLogPruner remote PHP blob into prune_logs.php":
		# https://github.com/dmitry-ai/harness/issues/1367
		dec8 = [base64.b64decode(m.group(1)).decode('utf-8') for s in seen if ' -r ' not in s and (m := re.search(r"printf '%s' '([A-Za-z0-9+/=]+)'", s))]
		self.assertTrue(any(('is_link' in d and 'unlink' in d for d in dec8)))
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		p = argparse.ArgumentParser()
		sub = p.add_subparsers(dest='cmd')
		cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='magento-sync')
		ns = p.parse_args(['magento-sync', 'prune-logs', 'proj', '--env', 'production', '--path', 'var/log/mage2.pro/x.log', '--dry-run'])
		self.assertTrue('prune-logs' == ns.action and ns.dry_run and ['var/log/mage2.pro/x.log'] == ns.path)
		reg = SimpleNamespace(get=lambda _n: {'confinement_prefix': '/home/u/site/html', 'deploy_key': '', 'env_vars': {}, 'root_dir': '/home/u/site/html', 'ssh_options': (), 'ssh_target': 'u@host'})
		pruner = MagentoLogPruner(Path('.'), registry=reg, transport=self._transport({'deleted_files': [], 'missing_files': [], 'rejected_files': []}, b''))
		for bad in ((), ('app/etc/env.php',), ('var/log/system.log',), ('var/log/mage2.pro/*.log',), ('var/log/mage2.pro/../env.php',), ('var/report/',)):
			res = pruner.prune_logs('production', bad, dry_run=True)
			self.assertFalse(res['valid'], bad)
		cli_res = MagentoCliAdapter.exec_sync(SimpleNamespace(action='prune-logs', dry_run=True, env='production', path=['var/log/mage2.pro/x.log'], project=Path('.'), store_root=None), pruner_factory=lambda *a, **k: pruner)
		self.assertTrue(cli_res['valid'] and cli_res['dry_run'] and ['var/log/mage2.pro/x.log'] == cli_res['planned_files'])
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		reg = SimpleNamespace(get=lambda _n: {'confinement_prefix': '/home/u/site', 'deploy_key': '', 'env_vars': {}, 'root_dir': '/home/u/site/html', 'ssh_options': (), 'ssh_target': 'u@host'})
		seen: list[str] = []
		pruner = MagentoLogPruner(Path('.'), registry=reg, transport=self._transport({'deleted_files': ['var/log/mage2.pro/a.log'], 'missing_files': [], 'rejected_files': []}, b'', seen=seen))
		for bad in (('/var/log/mage2.pro/a.log',), ('///var/report/123',), ('.//var/report/123',), ('\\var\\log\\mage2.pro\\a.log',)):
			self.assertFalse(pruner.prune_logs('production', bad, dry_run=True)['valid'], bad)
		ok = pruner.prune_logs('production', ('var/log/mage2.pro/a.log',), dry_run=False)
		# 2026-12-30
		# "Extract MagentoLogPruner remote PHP blob into prune_logs.php":
		# https://github.com/dmitry-ai/harness/issues/1367
		self.assertTrue(ok['valid'] and any(('/home/u/site' in s and ' -r ' not in s and '( _df_php=$(mktemp); trap \'rm -f "$_df_php"\' EXIT;' in s and 'php -f "$_df_php" --' in s and (m := re.search(r"printf '%s' '([A-Za-z0-9+/=]+)'", s)) and (d := base64.b64decode(m.group(1)).decode('utf-8')) and d.startswith('<?php') and 'explode' in d and '$rp !== $cur' in d and 'exit(2)' in d for s in seen)))
		# 2027-01-01
		# "Refactor prune_logs.php into LogPruner class": https://github.com/dmitry-ai/harness/issues/1660
		php_dir = (Path(__file__).resolve().parents[2] / 'scripts/Df/Apps/Magento/Php').resolve()
		self.assertTrue((php_dir / 'LogPruner.php').is_file() and (not (php_dir / 'prune_logs.php').exists()) and any(('final class LogPruner' in base64.b64decode(m.group(1)).decode('utf-8') for s in seen if (m := re.search(r"printf '%s' '([A-Za-z0-9+/=]+)'", s)))))
		paths = ('var/log/mage2.pro/a.log', 'var/report/b.log')
		for bad_out in ({}, {'deleted_files': 'var/log/mage2.pro/a.log', 'missing_files': [], 'rejected_files': []}, {'deleted_files': [1], 'missing_files': [], 'rejected_files': []}, {'deleted_files': ['var/log/mage2.pro/a.log'], 'missing_files': [], 'rejected_files': []}, {'deleted_files': ['var/log/mage2.pro/a.log'], 'missing_files': ['var/log/mage2.pro/a.log'], 'rejected_files': []}):
			bad_p = MagentoLogPruner(Path('.'), registry=reg, transport=self._transport(bad_out, b''))
			self.assertFalse(bad_p.prune_logs('production', paths, dry_run=False)['valid'], bad_out)
	# 2026-12-27
	# "Separate expected environment config diffs in MagentoSnapshotReconciler.audit_drift":
	# https://github.com/dmitry-ai/harness/issues/1130
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		root = self._dir('t11')
		store, ref_root, cfg = self._seed_store(root, local_ver='2.4.7-p4', ref_ver='2.4.7-p4')
		env_p = root / 'ꘖ/environments.json'
		envs = json.loads(env_p.read_text(encoding='utf-8'))
		envs['environments']['production']['expected_env_drift'] = ['pub/custom.ini']
		env_p.write_text(json.dumps(envs), encoding='utf-8')
		(store / 'pub').mkdir(parents=True, exist_ok=True)
		(store / '.gitignore').write_text('*\n!*/\n!/pub/.htaccess\n!/pub/custom.ini\n!/pub/get.php', encoding='utf-8', newline='\n')
		for rel, body in (('pub/.htaccess', 'local-ht\n'), ('pub/custom.ini', 'local-ini\n'), ('pub/get.php', '<?php\n')):
			(store / rel).write_text(body, encoding='utf-8', newline='\n')
		get_sha = CoreModificationAuditor.sha256_lf('pub/get.php', b'<?php\n')
		ok_res = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport({'core_version': '2.4.7-p4', 'hashes': {'pub/.htaccess': 'r1', 'pub/custom.ini': 'r2', 'pub/get.php': get_sha}}, b''), local_versions_root=ref_root).audit_drift('production')
		self.assertEqual((True, ('pub/.htaccess', 'pub/custom.ini'), (), ()), (ok_res['valid'], ok_res['env_specific_files'], ok_res['modified_files'], ok_res['missing_remote']))
		bad_res = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport({'core_version': '2.4.7-p4', 'hashes': {'pub/custom.ini': 'r2', 'pub/get.php': 'diff'}}, b''), local_versions_root=ref_root).audit_drift('production')
		self.assertEqual((False, ('pub/custom.ini',), ('pub/get.php',), ('pub/.htaccess',)), (bad_res['valid'], bad_res['env_specific_files'], bad_res['modified_files'], bad_res['missing_remote']))
		err_res = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=SshPosixTransport(ssh_exe='ssh', runner_fn=lambda *a, **k: SimpleNamespace(returncode=255, stdout='', stderr='down')), local_versions_root=ref_root).audit_drift('production')
		self.assertEqual((False, ()), (err_res['valid'], err_res['env_specific_files']))
	# 2026-12-27
	# "Separate expected environment config diffs in MagentoSnapshotReconciler.audit_drift":
	# https://github.com/dmitry-ai/harness/issues/1130
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root = self._dir('t12')
		store, ref_root, cfg = self._seed_store(root, local_ver='2.4.7-p4', ref_ver='2.4.7-p4')
		env_p = root / 'ꘖ/environments.json'
		base_envs = json.loads(env_p.read_text(encoding='utf-8'))
		for bad_val in (['../bad'], ['pub/dir/'], {'a': 1}, 123, [123]):
			envs = json.loads(json.dumps(base_envs))
			envs['environments']['production']['expected_env_drift'] = bad_val
			env_p.write_text(json.dumps(envs), encoding='utf-8')
			calls: list[str] = []
			rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=self._transport({'core_version': '2.4.7-p4', 'hashes': {}}, b'', calls), local_versions_root=ref_root)
			with self.assertRaises(ValueError):
				rec.audit_drift('production')
			self.assertEqual([], calls, bad_val)
		envs = json.loads(json.dumps(base_envs))
		envs['environments']['production']['expected_env_drift'] = ['/', './', 'pub/custom.ini']
		env_p.write_text(json.dumps(envs), encoding='utf-8')
		exp = MagentoSnapshotReconciler._MagentoSnapshotReconciler__expected_env_drift_set({'expected_env_drift': ['/', './', 'pub/custom.ini']})
		self.assertTrue('' not in exp and 'pub/custom.ini' in exp)
	# 2026-12-29
	# "Eliminate per-test TemporaryDirectory and lazy-import duration spikes in T21":
	# https://github.com/dmitry-ai/harness/issues/1294
	# @used-by :meth:`T46.t1()`
	# @used-by :meth:`T46.t11()`
	# @used-by :meth:`T46.t12()`
	# @used-by :meth:`T46.t2()`
	# @used-by :meth:`T46.t4()`
	# @used-by :meth:`T46.t5()`
	# @used-by :meth:`T46.t7()`
	# @used-by tests/41–60/46.py
	@classmethod
	def _dir(cls, name: str) -> Path:
		d = cls._ROOT / name
		d.mkdir(parents=True, exist_ok=True)
		return d
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`T46.t1()`
	# @used-by :meth:`T46.t4()`
	# @used-by :meth:`T46.t7()`
	# @used-by tests/41–60/46.py
	@staticmethod
	def _make_tar_gz(files: dict[str, bytes]) -> bytes:
		buf = io.BytesIO()
		with tarfile.open(fileobj=buf, mode='w:gz') as tf:
			for name, data in files.items():
				info = tarfile.TarInfo(name=name)
				info.size = len(data)
				tf.addfile(info, io.BytesIO(data))
		return buf.getvalue()
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`T46.t7()`
	# @used-by tests/41–60/46.py
	@staticmethod
	def _seed_protected_and_stale(store: Path) -> dict[str, Path]:
		items = {'env': store / 'app/etc/env.php', 'auth': store / 'auth.json', 'dotenv': store / '.env', 'git': store / '.git/HEAD', 'nested_git': store / 'vendor/ngp/core/.git/HEAD', 'nested_file': store / 'vendor/ngp/core/Local.php', 'idea': store / '.idea/workspace.xml', 'var': store / 'var/log/a.log', 'gen': store / 'generated/code/A.php', 'media': store / 'pub/media/a.jpg', 'static': store / 'pub/static/a.js', 'gi': store / '.gitignore', 'stale_app': store / 'app/code/Stale/Old.php', 'stale_vendor': store / 'vendor/amasty/x/Old.php', 'stale_err': store / 'pub/errors/stale.html'}
		for key, fp in items.items():
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(f'keep-{key}\n', encoding='utf-8')
		return items
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`T46.t1()`
	# @used-by :meth:`T46.t11()`
	# @used-by :meth:`T46.t12()`
	# @used-by :meth:`T46.t2()`
	# @used-by :meth:`T46.t4()`
	# @used-by :meth:`T46.t5()`
	# @used-by :meth:`T46.t7()`
	# @used-by tests/41–60/46.py
	@staticmethod
	def _seed_store(root: Path, local_ver: str='2.4.3', ref_ver: str='2.4.8-p5') -> tuple[Path, Path, MagentoProjectConfig]:
		store, ref_root = (root / 'site/2025-09-03/⛯', root / 'm2v')
		for d in (root / 'ꘖ/apps/magento', store / 'app/etc', store / 'vendor/magento/module-email', store / 'vendor/amasty/x', ref_root / ref_ver / 'vendor/magento/module-email'):
			d.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}), encoding='utf-8')
		(root / 'ꘖ/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'http://localhost.com:2262'}, 'production': {'confinement_prefix': '/home/u/site/html', 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/home/u/site/html', 'ssh_target': 'u@host', 'verify_urls': ['https://example.com/']}}, 'schema_version': 1}), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': local_ver}]}), encoding='utf-8')
		(ref_root / ref_ver / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': ref_ver}]}), encoding='utf-8')
		return (store, ref_root, MagentoProjectConfig.load(root))
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# @used-by :meth:`T46.t1()`
	# @used-by :meth:`T46.t10()`
	# @used-by :meth:`T46.t11()`
	# @used-by :meth:`T46.t12()`
	# @used-by :meth:`T46.t2()`
	# @used-by :meth:`T46.t3()`
	# @used-by :meth:`T46.t4()`
	# @used-by :meth:`T46.t5()`
	# @used-by :meth:`T46.t7()`
	# @used-by :meth:`T46.t8()`
	# @used-by :meth:`T46.t9()`
	@staticmethod
	def _transport(inv: dict, tar_bytes: bytes, calls: list[str] | None=None, seen: list[str] | None=None) -> SshPosixTransport:
		# @used-by :meth:`T46._transport()`
		def _run(argv, input_text=None, timeout=60.0):
			if None is not calls:
				calls.append('run')
			if None is not seen:
				seen.append(str(input_text or ''))
			return SimpleNamespace(returncode=0, stdout=json.dumps(inv), stderr='')
		# @used-by :meth:`T46._transport()`
		def _stream(argv, input_bytes, on_chunk, timeout=60.0):
			if None is not calls:
				calls.append('stream')
			if None is not seen:
				seen.append(input_bytes.decode('utf-8', errors='replace'))
			on_chunk(tar_bytes)
			return (0, '', False)
		return SshPosixTransport(ssh_exe='ssh', runner_fn=_run, stream_runner_fn=_stream)
# 2026-12-29
# "Eliminate per-test TemporaryDirectory and lazy-import duration spikes in T21":
# https://github.com/dmitry-ai/harness/issues/1294
_t3_root = T46._dir('t3')
_t3_store, _t3_ref, _t3_cfg = T46._seed_store(_t3_root, local_ver='2.4.3', ref_ver='2.4.8-p5')
(_t3_ref / '2.4.8-p5/vendor/magento/module-email/Clean.php').write_text('<?php\nreturn 1;\n', encoding='utf-8')
T46._T3_FIX = (_t3_root, _t3_store, _t3_ref, _t3_cfg, T46._seed_protected_and_stale(_t3_store), T46._make_tar_gz({'./composer.lock': json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.8-p5'}]}).encode('utf-8'), './app/code/Inno/Fresh.php': b'<?php\n', './pub/errors/fresh.html': b'ok'}))