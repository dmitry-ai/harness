# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Sync.CoreModificationAuditor import CoreModificationAuditor
from Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer import GitignoreRegistrySynchronizer
from Df.Apps.Magento.Sync.MagentoSnapshotReconciler import MagentoSnapshotReconciler
from Df.Apps.Magento.Sync.SnapshotPolicySpecification import SnapshotPolicySpecification
# 2026-12-29
# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
# https://github.com/dmitry-ai/harness/issues/1201
from Df.Apps.Magento.Sync.SnapshotPullRequest import SnapshotPullRequest
from Df.Harness.Deploy.SshPosixTransport import SshPosixTransport
# 2026-12-30
# "Extract MagentoSnapshotReconciler remote PHP blobs into native PHP files":
# https://github.com/dmitry-ai/harness/issues/1371
import base64
import io
import json
import re
import tarfile
import tempfile
import unittest
# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
class T38(unittest.TestCase):
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, ref_root, cfg = self._seed(root)
			pol = SnapshotPolicySpecification()
			self.assertTrue(pol.is_path_allowed('.htaccess')[0] and pol.is_path_allowed('Gruntfile.js.sample')[0] and pol.is_path_allowed('Gruntfile.js')[0])
			inv = {'core_version': '2.4.8-p5', 'estimated_allowlist_bytes': 128, 'estimated_allowlist_files': 3, 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}
			tr_ok = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda a, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout=json.dumps(inv), stderr=''), stream_runner_fn=lambda a, input_bytes, on_chunk, timeout=60.0: (on_chunk(self._tar_gz({'./.htaccess': b'RewriteEngine on\n', './Gruntfile.js.sample': b'module.exports={};\n'})), (0, '', False))[1])
			# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
			# 2026-12-29
			# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
			# https://github.com/dmitry-ai/harness/issues/1201
			req = SnapshotPullRequest(apply_win_adaptations=False, reconcile_gitignore=False)
			res_ok = MagentoSnapshotReconciler(root, store_root=root / 'ok_snap', config=cfg, transport=tr_ok, local_versions_root=ref_root).pull_snapshot('production', req)
			self.assertTrue(res_ok['valid'] and (root / 'ok_snap/.htaccess').is_file() and (root / 'ok_snap/Gruntfile.js.sample').is_file())
			tr_bad = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda a, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout=json.dumps(inv), stderr=''), stream_runner_fn=lambda a, input_bytes, on_chunk, timeout=60.0: (on_chunk(self._tar_gz({'../app/code/Evil.php': b'<?php\n'})), (0, '', False))[1])
			res_bad = MagentoSnapshotReconciler(root, store_root=root / 'bad_snap', config=cfg, transport=tr_bad, local_versions_root=ref_root).pull_snapshot('production', req)
			self.assertTrue((not res_bad['valid']) and (not (root / 'bad_snap/app/code/Evil.php').exists()))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, ref_root, cfg = self._seed(root)
			(ref_root / '2.4.8-p5/vendor/magento/module-email/A.php').write_text('<?php\n', encoding='utf-8')
			seen: list[str] = []
			inv = {'core_version': '2.4.8-p5', 'estimated_allowlist_bytes': 64, 'estimated_allowlist_files': 1, 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}
			tr = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda a, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout=json.dumps(inv), stderr=''), stream_runner_fn=lambda a, input_bytes, on_chunk, timeout=60.0: (seen.append(input_bytes.decode('utf-8')), on_chunk(self._tar_gz({'./composer.lock': b'{}'})), (0, '', False))[2])
			# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
			# 2026-12-29
			# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
			# https://github.com/dmitry-ai/harness/issues/1201
			res = MagentoSnapshotReconciler(root, store_root=root / 's1', config=cfg, transport=tr, local_versions_root=ref_root).pull_snapshot('production', SnapshotPullRequest(apply_win_adaptations=False, mode='delta', reconcile_gitignore=False))
			script = seen[0] if seen else ''
			self.assertTrue(res['valid'] and ('__DF_BASE_EOF__' in script) and ('"$_DF_BASE"' in script) and ('_TAR_PRE=' in script) and ('|| nice -n 19 tar' not in script) and ('-iname' in script) and ('*.pem' in script) and ('id_rsa*' in script))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, ref_root, cfg = self._seed(root)
			prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=ref_root)
			self.assertIsNone(prov.resolve_dist_dir_for_version('../store'))
			self.assertIsNotNone(prov.resolve_dist_dir_for_version('2.4.8-p5'))
			(store / 'vendor/amasty/x/A.php').write_text('<?php\n', encoding='utf-8')
			(store / 'vendor/magento/module-email/M.php').write_text('<?php\n', encoding='utf-8')
			cc = root / 'ccache'
			(cc / 'amasty/x').mkdir(parents=True)
			prov_tp = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=root / 'no_m2v', composer_cache_dir=cc, archive_lookup_fn=lambda p, v, s: b'<?php\n' if 'amasty/x' == p else None)
			aud = CoreModificationAuditor(store, cfg, reference_provider=prov_tp).audit()
			self.assertTrue((not aud['valid']) and ('CLEAN_REFERENCE_MISSING:2.4.8-p5' in aud['errors']))
			self.assertFalse(CleanCoreReferenceProvider(store, config=cfg, local_versions_root=root / 'no_m2v', composer_cache_dir=cc).has_reference_source())
			self.assertFalse(GitignoreRegistrySynchronizer(store, cfg, reference_provider=prov_tp).sync(check=False)['valid'])
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, ref_root, cfg = self._seed(root)
			pol_u = SnapshotPolicySpecification(extra_includes=('custom_dir',), max_file_bytes=0)
			inv = {'core_version': '2.4.8-p5', 'junk_hits': [], 'large_files': [{'bytes': 50000000, 'path': 'app/big.bin'}], 'secret_hits': [], 'top_level': [{'bytes': 0, 'name': 'custom_dir', 'type': 'dir'}]}
			self.assertEqual((), pol_u.classify_anomalies(inv)['blocking'])
			tr = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda a, input_text=None, timeout=60.0: SimpleNamespace(returncode=0, stdout=json.dumps(inv), stderr=''))
			rec = MagentoSnapshotReconciler(root, store_root=store, config=cfg, transport=tr, local_versions_root=ref_root)
			args = SimpleNamespace(action='inspect-remote', env='production', include_path=['custom_dir'], m2_versions_root=ref_root, max_file_bytes=0, max_files=0, max_total_bytes=0, project=root, store_root=store)
			self.assertTrue(MagentoCliAdapter.exec_sync(args, reconciler_factory=lambda *a, **k: rec)['valid'])
	# 2026-12-29
	# "Encapsulate Magento snapshot pull options in frozen SnapshotPullRequest":
	# https://github.com/dmitry-ai/harness/issues/1201
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		req = SnapshotPullRequest()
		self.assertEqual(('delta', True, True, False, False, (), False), (req.mode, req.apply_win_adaptations, req.reconcile_gitignore, req.allow_anomalies, req.force, req.include_paths, req.dry_run))
		with self.assertRaises(AttributeError):
			setattr(req, 'mode', 'full')
		with self.assertRaises(ValueError):
			SnapshotPullRequest(mode='bogus')
		for bad_kw in ({'snapshot_name': 's'}, {'target_dir': 'd'}):
			with self.assertRaises(TypeError):
				SnapshotPullRequest(**bad_kw)
		ns = SimpleNamespace(allow_anomalies=True, dry_run=True, force=True, include_path=['custom_a', 'custom_b'], max_file_bytes=1024, max_files=50, max_total_bytes=4096, mode='full', no_reconcile_gitignore=True, no_win_adaptations=True)
		cli_req = SnapshotPullRequest.from_cli_args(ns)
		self.assertEqual(('full', False, False, True, True, ('custom_a', 'custom_b'), True), (cli_req.mode, cli_req.apply_win_adaptations, cli_req.reconcile_gitignore, cli_req.allow_anomalies, cli_req.force, cli_req.include_paths, cli_req.dry_run))
		pol = cli_req.to_policy()
		self.assertEqual((1024, 4096, True), (pol.max_file_bytes, pol.max_total_bytes, pol.is_path_allowed('custom_a/x.php')[0]))
		self.assertEqual(('only_one',), SnapshotPullRequest(include_paths='only_one').include_paths)
	# 2026-12-30
	# "Extract MagentoSnapshotReconciler remote PHP blobs into native PHP files":
	# https://github.com/dmitry-ai/harness/issues/1371
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			store, ref_root, cfg = self._seed(root)
			(ref_root / '2.4.8-p5/vendor/magento/module-email/A.php').write_text('<?php\n', encoding='utf-8')
			seen: list[str] = []
			inv = {'core_version': '2.4.8-p5', 'hashes': {}, 'junk_hits': [], 'large_files': [], 'secret_hits': [], 'top_level': []}
			tr = SshPosixTransport(ssh_exe='ssh', runner_fn=lambda a, input_text=None, timeout=60.0: (seen.append(str(input_text or '')), SimpleNamespace(returncode=0, stdout=json.dumps(inv), stderr=''))[1], stream_runner_fn=lambda a, input_bytes, on_chunk, timeout=60.0: (seen.append(input_bytes.decode('utf-8')), on_chunk(self._tar_gz({'./composer.lock': b'{}'})), (0, '', False))[2])
			rec = MagentoSnapshotReconciler(root, store_root=root / 's6', config=cfg, transport=tr, local_versions_root=ref_root)
			rec.audit_drift('production')
			rec.pull_snapshot('production', SnapshotPullRequest(apply_win_adaptations=False, mode='delta', reconcile_gitignore=False))
			php_dir = (Path(__file__).resolve().parents[2] / 'scripts/Df/Apps/Magento/Php').resolve()
			# 2027-01-01
			# "Refactor snapshot sync PHP scripts into OOP command classes":
			# https://github.com/dmitry-ai/harness/issues/1659
			self.assertTrue(all(((php_dir / f).is_file() for f in ('DeltaFilter.php', 'DriftHashesProbe.php', 'RemoteStoreInspector.php'))) and all((not (php_dir / f).exists() for f in ('delta_filter.php', 'drift_hashes.php', 'inspect_remote.php'))))
			self.assertTrue(3 == len(seen) and all(('-r' not in re.findall(r'php\s+(-\w)', s) and '( _df_php=$(mktemp); trap \'rm -f "$_df_php"\' EXIT;' in s for s in seen)))
			self.assertIn(' | ( _df_php=$(mktemp);', seen[2])
			decs = [base64.b64decode(m.group(1)).decode('utf-8') for s in seen if (m := re.search(r"printf '%s' '([A-Za-z0-9+/=]+)' \| base64 -d > \"\$_df_php\"; php -f \"\$_df_php\" --", s))]
			self.assertTrue(3 == len(decs) and all((d.startswith('<?php') for d in decs)) and 'final class DriftHashesProbe' in decs[0] and 'hashes' in decs[0] and 'final class RemoteStoreInspector' in decs[1] and 'estimated_allowlist_files' in decs[1] and 'final class DeltaFilter' in decs[2] and 'stream_get_contents(STDIN)' in decs[2])
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`T38.t1()`
	# @used-by :meth:`T38.t2()`
	# @used-by :meth:`T38.t6()`
	@staticmethod
	def _tar_gz(files: dict[str, bytes]) -> bytes:
		buf = io.BytesIO()
		with tarfile.open(fileobj=buf, mode='w:gz') as tf:
			for name, data in files.items():
				info = tarfile.TarInfo(name=name)
				info.size = len(data)
				tf.addfile(info, io.BytesIO(data))
		return buf.getvalue()
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# @used-by :meth:`T38.t1()`
	# @used-by :meth:`T38.t2()`
	# @used-by :meth:`T38.t3()`
	# @used-by :meth:`T38.t4()`
	# @used-by :meth:`T38.t6()`
	@staticmethod
	def _seed(root: Path, ver: str='2.4.8-p5') -> tuple[Path, Path, MagentoProjectConfig]:
		store, ref_root = (root / 'store', root / 'm2v')
		for d in (root / 'ꘖ/apps/magento', store / 'vendor/magento/module-email', store / 'vendor/amasty/x', ref_root / ver / 'vendor/magento/module-email'):
			d.mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}), encoding='utf-8')
		(root / 'ꘖ/environments.json').write_text(json.dumps({'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'http://localhost.com:2266'}, 'production': {'confinement_prefix': '/home/u/site/html', 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/home/u/site/html', 'ssh_target': 'u@host', 'verify_urls': ['https://example.com/']}}, 'schema_version': 1}), encoding='utf-8')
		lock = json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': ver}, {'name': 'amasty/x', 'version': '1.0.0'}]})
		(store / 'composer.lock').write_text(lock, encoding='utf-8')
		(ref_root / ver / 'composer.lock').write_text(lock, encoding='utf-8')
		return (store, ref_root, MagentoProjectConfig.load(root))