# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Apps.Magento.Verify.LocalSequenceSuffixVerifier import LocalSequenceSuffixVerifier
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
from agent_tools.path_registry import project_paths
import atexit
import json
import tempfile
import unittest
# 2026-12-30
# "Verify local Magento sales_sequence_profile suffix against port":
# https://github.com/dmitry-ai/harness/issues/1321
class T163(unittest.TestCase):
	_WARM = project_paths
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		s = self._SEEDS['t1']
		rows = ({'is_active': 1, 'meta_id': 1, 'profile_id': 1, 'suffix': '-DF2272'}, {'is_active': 1, 'meta_id': 5, 'profile_id': 5, 'suffix': '-DF2272'})
		ec = {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://249.ngp.lo:2272/'}
		res = LocalSequenceSuffixVerifier.evaluate(ec, store_root=s['store'], row_reader=lambda _p: rows)
		self.assertEqual((True, False, '-DF2272', 2, []), (res['valid'], res['skipped'], res['expected_suffix'], res['checked_profiles'], res['errors']))
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		s = self._SEEDS['t2']
		rows = ({'is_active': 1, 'meta_id': 1, 'profile_id': 1, 'suffix': '-DF2266'}, {'is_active': 0, 'meta_id': 2, 'profile_id': 2, 'suffix': '-OLD'}, {'is_active': 1, 'meta_id': 5, 'profile_id': 5, 'suffix': '-DF2272'})
		ec = {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://249.ngp.lo:2272/'}
		res = LocalSequenceSuffixVerifier.evaluate(ec, store_root=s['store'], row_reader=lambda _p: rows)
		self.assertFalse(res['valid'] or res['skipped'])
		self.assertEqual(2, res['checked_profiles'])
		self.assertEqual([{'actual_suffix': '-DF2266', 'expected_suffix': '-DF2272', 'meta_id': 1, 'profile_id': 1}], res['mismatches'])
		self.assertTrue(any(('SEQUENCE_SUFFIX_MISMATCH' in e for e in res['errors'])))
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		s = self._SEEDS['t3']
		non_loc = LocalSequenceSuffixVerifier.evaluate({'kind': 'remote', 'url': 'https://example.test:2272/'})
		no_port = LocalSequenceSuffixVerifier.evaluate({'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://shop.local/'})
		no_env = LocalSequenceSuffixVerifier.evaluate({'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://249.ngp.lo:2272/'}, store_root=s['store'])
		ambig = LocalSequenceSuffixVerifier.evaluate({'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://localhost.com:2266/', 'verify_urls': ['https://249.ngp.lo:2272/']}, store_root=s['store'])
		empty = LocalSequenceSuffixVerifier.evaluate({'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://249.ngp.lo:2272/'}, store_root=s['store'], row_reader=lambda _p: ())
		self.assertTrue(non_loc['valid'] and non_loc['skipped'] and no_port['valid'] and no_port['skipped'] and no_env['valid'] and no_env['skipped'])
		self.assertTrue((not ambig['valid']) and any(('SEQUENCE_SUFFIX_PORT_AMBIGUOUS' in e for e in ambig['errors'])))
		self.assertTrue((not empty['valid']) and any(('SEQUENCE_SUFFIX_EMPTY' in e for e in empty['errors'])))
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		env_php = self._SEEDS['t4']['store'] / 'app/etc/env.php'
		ok_out = json.dumps({'db_error': '', 'rows': [{'is_active': 1, 'meta_id': 1, 'profile_id': 1, 'suffix': '-DF2272'}]})
		rows, err = LocalSequenceSuffixVerifier.query_active_profiles(env_php, probe_runner=lambda _c, _t: SimpleNamespace(returncode=0, stderr='', stdout=ok_out))
		self.assertEqual((1, None), (len(rows), err))
		_, err_db = LocalSequenceSuffixVerifier.query_active_profiles(env_php, probe_runner=lambda _c, _t: SimpleNamespace(returncode=0, stderr='', stdout=json.dumps({'db_error': 'Access denied', 'rows': []})))
		_, err_json = LocalSequenceSuffixVerifier.query_active_profiles(env_php, probe_runner=lambda _c, _t: SimpleNamespace(returncode=0, stderr='', stdout='not-json'))
		_, err_rc = LocalSequenceSuffixVerifier.query_active_profiles(env_php, probe_runner=lambda _c, _t: SimpleNamespace(returncode=1, stderr='php fatal', stdout=''))
		self.assertIn('SEQUENCE_SUFFIX_DB_ERROR', str(err_db or ''))
		self.assertIn('SEQUENCE_SUFFIX_PROBE_INVALID', str(err_json or ''))
		self.assertIn('SEQUENCE_SUFFIX_PROBE_FAILED', str(err_rc or ''))
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		s = self._SEEDS['t5']
		calls: list[str] = []
		ok_ver = StorefrontVerifier(probe_fn=lambda u, _t: (calls.append(u), {'bytes': 64, 'errors': [], 'ok': True, 'status': 200, 'url': u})[1])
		orch = MagentoDeployOrchestrator(s['project'], store_root=s['store'], verifier=ok_ver)
		v_args = SimpleNamespace(action='verify-local', asset_url=[], conversation='', env='local', http_timeout=30.0, owner='bot', payload_dir=None, project=s['project'], store_root=s['store'], url=['https://249.ngp.lo:2272/'])
		bad_seq = {'checked_profiles': 1, 'checks': [{'ok': False, 'profile_id': 1, 'suffix': '-DF2266'}], 'errors': ["SEQUENCE_SUFFIX_MISMATCH: expected '-DF2272' for port 2272, found profile_id=1:'-DF2266'"], 'expected_suffix': '-DF2272', 'mismatches': [{'actual_suffix': '-DF2266', 'expected_suffix': '-DF2272', 'meta_id': 1, 'profile_id': 1}], 'skipped': False, 'valid': False}
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError), patch.object(LocalSequenceSuffixVerifier, 'evaluate', return_value=bad_seq):
			res = MagentoCliAdapter.exec_verify_local(v_args, orchestrator_factory=lambda _p: orch, verifier_factory=lambda: ok_ver, head_reader=lambda _p: 'c' * 40)
		self.assertEqual((False, 2, False, 0), (res['valid'], res['exit_code'], res['sequence_suffix_check']['valid'], len(calls)))
		self.assertTrue(any(('SEQUENCE_SUFFIX_MISMATCH' in e for e in res['errors'])))
		self.assertFalse(res['receipt']['valid'])
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		s = self._SEEDS['t6']
		ok_ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 64, 'errors': [], 'ok': True, 'status': 200, 'url': u})
		orch = MagentoDeployOrchestrator(s['project'], store_root=s['store'], verifier=ok_ver)
		v_args = SimpleNamespace(action='verify-local', asset_url=[], conversation='', env='local', http_timeout=30.0, owner='bot', payload_dir=None, project=s['project'], store_root=s['store'], url=['https://249.ngp.lo:2272/'])
		ok_seq = {'checked_profiles': 8, 'checks': [{'ok': True, 'profile_id': 1, 'suffix': '-DF2272'}], 'errors': [], 'expected_suffix': '-DF2272', 'mismatches': [], 'skipped': False, 'valid': True}
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError), patch.object(LocalSequenceSuffixVerifier, 'evaluate', return_value=ok_seq) as mock_eval:
			res = MagentoCliAdapter.exec_verify_local(v_args, orchestrator_factory=lambda _p: orch, verifier_factory=lambda: ok_ver, head_reader=lambda _p: 'd' * 40)
		self.assertEqual((True, 0, True, '-DF2272'), (res['valid'], res['exit_code'], res['sequence_suffix_check']['valid'], res['sequence_suffix_check']['expected_suffix']))
		self.assertTrue(res['receipt']['valid'])
		self.assertEqual(('https://249.ngp.lo:2272/',), tuple(mock_eval.call_args.kwargs['urls']))
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		s = self._SEEDS['t7']
		ec = {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://localhost.com:2266/'}
		rows = ({'is_active': 1, 'meta_id': 1, 'profile_id': 1, 'suffix': '-DF2272'},)
		ov = LocalSequenceSuffixVerifier.evaluate(ec, store_root=s['store'], urls=('https://249.ngp.lo:2272/',), row_reader=lambda _p: rows)
		_, err_to = LocalSequenceSuffixVerifier.query_active_profiles(s['store'] / 'app/etc/env.php', probe_runner=self._raise_timeout)
		self.assertEqual((True, '-DF2272'), (ov['valid'], ov['expected_suffix']))
		self.assertIn('SEQUENCE_SUFFIX_DB_ERROR', str(err_to or ''))
		ok_out = json.dumps({'db_error': '', 'rows': [{'is_active': 1, 'meta_id': 1, 'profile_id': 1, 'suffix': '-DF2272'}]})
		with patch('Df.Apps.Magento.Verify.LocalSequenceSuffixVerifier.subprocess.run', return_value=SimpleNamespace(returncode=0, stderr='', stdout=ok_out)) as mock_run:
			def_rows, def_err = LocalSequenceSuffixVerifier.query_active_profiles(s['store'] / 'app/etc/env.php')
		self.assertEqual((1, None, 10.0), (len(def_rows), def_err, mock_run.call_args.kwargs['timeout']))
	# 2026-12-30
	# "Extract LocalSequenceSuffixVerifier PHP probe blob into sequence_suffix_probe.php":
	# https://github.com/dmitry-ai/harness/issues/1366
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		seen: list[tuple[str, ...]] = []
		out = json.dumps({'db_error': '', 'rows': [{'is_active': 1, 'meta_id': 1, 'profile_id': 1, 'suffix': '-DF2190'}]})
		# @used-by :meth:`T163.t8()`
		def _cap(cmd: tuple[str, ...], _to: float) -> SimpleNamespace:
			seen.append(tuple(cmd))
			return SimpleNamespace(returncode=0, stderr='', stdout=out)
		env_php = (self._SEEDS['t4']['store'] / 'app/etc/env.php').resolve()
		rows, err = LocalSequenceSuffixVerifier.query_active_profiles(env_php, probe_runner=_cap)
		# 2027-01-01
		# "Refactor sequence_suffix_probe.php into SequenceSuffixProbe class":
		# https://github.com/dmitry-ai/harness/issues/1651
		expected = (Path(__file__).resolve().parents[2] / 'scripts/Df/Apps/Magento/Php/SequenceSuffixProbe.php').resolve()
		self.assertEqual((1, None), (len(rows), err))
		self.assertTrue(expected.is_file() and ('php', str(expected), env_php.as_posix()) == seen[0])
		self.assertNotIn('-r', seen[0])
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by :meth:`T163.t7()`
	@staticmethod
	def _raise_timeout(_cmd: object, _timeout: float) -> object:
		raise TimeoutError('php probe timed out')
	# 2026-12-30
	# "Verify local Magento sales_sequence_profile suffix against port":
	# https://github.com/dmitry-ai/harness/issues/1321
	# @used-by tests/161–180/163.py
	@classmethod
	def _seed_env(cls, name: str, *, with_env_php: bool) -> dict[str, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		store, proj = (root / 'store', root / 'proj')
		for d in (store / 'app/etc', proj / 'ꘖ/apps/magento'):
			d.mkdir(parents=True, exist_ok=True)
		if 't5' == name:
			(store / '.git').mkdir(exist_ok=True)
		if with_env_php:
			(store / 'app/etc/env.php').write_text("<?php return ['db' => ['connection' => ['default' => ['dbname' => 'ngp']]]];", encoding='utf-8')
		(proj / 'ꘖ/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
		(proj / 'ꘖ/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {}, 'schema_version': 1}), encoding='utf-8')
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'https://localhost.com:2266/', 'verify_urls': ['https://localhost.com:2266/']}}, 'schema_version': 1}
		(proj / 'ꘖ/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		return {'project': proj, 'store': store}
# 2026-12-30
# "Verify local Magento sales_sequence_profile suffix against port":
# https://github.com/dmitry-ai/harness/issues/1321
T163._SEEDS = {n: T163._seed_env(n, with_env_php=('t3' != n)) for n in ('t1', 't2', 't3', 't4', 't5', 't6', 't7')}