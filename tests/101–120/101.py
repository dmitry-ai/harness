# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer import Mage2ProWorkspaceSynchronizer
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.lib import cli_registry_defs, cli_registry_handlers
import argparse
import atexit
import json
import tempfile
import unittest
# 2026-12-27
# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
# https://github.com/dmitry-ai/harness/issues/1101
class T101(unittest.TestCase):
	_CACHE: dict[str, dict[str, Path]] = {}
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`T101.t1()`
	# @used-by :meth:`T101.t10()`
	# @used-by :meth:`T101.t2()`
	# @used-by :meth:`T101.t3()`
	# @used-by :meth:`T101.t4()`
	# @used-by :meth:`T101.t5()`
	# @used-by :meth:`T101.t6()`
	# @used-by :meth:`T101.t7()`
	# @used-by :meth:`T101.t8()`
	# @used-by :meth:`T101.t9()`
	@classmethod
	def _fake_git(cls, state: dict[str, dict[str, object]], log: list[list[str]]):
		# @used-by :meth:`T101._fake_git()`
		def _run(cmd, **_kw):
			args = [str(c) for c in cmd]
			log.append(args)
			idx = args.index('-C')
			repo = Path(args[idx + 1]).resolve().as_posix().lower()
			rc, out = cls._git_reply(args[idx + 2:], state.get(repo, {}))
			return SimpleNamespace(returncode=rc, stdout=out, stderr='')
		return _run
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`T101._fake_git()`
	@staticmethod
	def _git_reply(sub: list[str], st: dict[str, object]) -> tuple[int, str]:
		op = sub[0] if sub else ''
		if 'rev-parse' == op:
			val = str(st.get('head', 'aaa111')) if 'HEAD' == sub[1] else str((st.get('tag_shas') or {}).get(sub[1].removesuffix('^{commit}'), ''))
			r = (0, val) if val else (128, '')
		elif op in ('checkout', 'merge'):
			st['head'] = sub[-1]
			r = (0, '')
		else:
			br = str(st.get('branch', 'refs/heads/main'))
			tbl = {'merge-base': (0 if st.get('is_ancestor', True) else 1, ''), 'show': (0, str(st.get('tag_composer', '{"name":"mage2pro/core","require":{"php":">=7.1.0"}}'))), 'status': (0, str(st.get('porcelain', ''))), 'symbolic-ref': (0, br) if br else (1, ''), 'tag': (0, '\n'.join((str(t) for t in st.get('tags', ()))))}
			r = tbl.get(op, (0, ''))
		return r
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`T101._shared_env()`
	@staticmethod
	def _seed_workspaces(root: Path) -> dict[str, Path]:
		ml, cl, cl_php, idle = (root / 'clients/m/latest', root / 'clients/innomuebles', root / 'clients/php_branch', root / 'clients/inactive')
		for ws, slug in ((ml, 'm-latest'), (cl, 'inno'), (cl_php, 'phpb'), (idle, 'idle')):
			(ws / f'.idea/{slug}--1/.idea').mkdir(parents=True)
			(ws / '.idea/.properties').write_text('df.m=../m\n', encoding='utf-8')
			(ws / 'm').mkdir(parents=True)
		(ml / 'm/composer.json').write_text('{"require":{"php":"~8.3.0"}}', encoding='utf-8')
		(cl / 'm/composer.json').write_text('{"require":{"magento/product-community-edition":"2.4.8"}}', encoding='utf-8')
		(cl_php / 'm/composer.json').write_text('{"require":{"php":"~8.1.0||~8.2.0||~8.3.0"}}', encoding='utf-8')
		(cl / '.idea/inno--1/.idea/php.xml').write_text('<project><component name="PhpProjectSharedConfiguration" php_language_level="8.3"/></project>', encoding='utf-8')
		pkgs = [(ml / 'm/vendor/mage2pro/core', 'mage2pro/core'), (ml / 'm/vendor/mage2pro/stripe', 'mage2pro/stripe'), (cl / 'm/vendor/mage2pro/core', 'mage2pro/core'), (cl / 'm/vendor/mage2pro/alignet', 'mage2pro/alignet'), (cl_php / 'm/vendor/mage2pro/core', 'mage2pro/core'), (idle / 'm/vendor/mage2pro/core', 'mage2pro/core')]
		for pkg_p, name in pkgs:
			(pkg_p / '.git').mkdir(parents=True)
			(pkg_p / 'composer.json').write_text(f'{{"name":"{name}","type":"magento2-module"}}', encoding='utf-8')
		sa, bad_ws = (root / 'standalone/core', root / 'bad_macro')
		(sa / '.git').mkdir(parents=True)
		(sa / 'composer.json').write_text('{"name":"mage2pro/core","type":"magento2-module"}', encoding='utf-8')
		(bad_ws / '.idea/bad--1/.idea').mkdir(parents=True)
		(bad_ws / '.idea/.properties').write_text('df.m=${missing}\n', encoding='utf-8')
		return {'bad_ws': bad_ws, 'cl': cl, 'cl_core': cl / 'm/vendor/mage2pro/core', 'cl_php': cl_php, 'cl_php_core': cl_php / 'm/vendor/mage2pro/core', 'idle_core': idle / 'm/vendor/mage2pro/core', 'ml': ml, 'ml_core': ml / 'm/vendor/mage2pro/core', 'ml_m': ml / 'm', 'ml_stripe': ml / 'm/vendor/mage2pro/stripe', 'sa': sa}
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :meth:`T101.t1()`
	# @used-by :meth:`T101.t10()`
	# @used-by :meth:`T101.t2()`
	# @used-by :meth:`T101.t3()`
	# @used-by :meth:`T101.t4()`
	# @used-by :meth:`T101.t5()`
	# @used-by :meth:`T101.t6()`
	# @used-by :meth:`T101.t7()`
	# @used-by :meth:`T101.t8()`
	# @used-by :meth:`T101.t9()`
	@classmethod
	def _shared_env(cls, *, php_branch: bool=False) -> dict[str, Path]:
		if 'base' not in cls._CACHE:
			td = tempfile.TemporaryDirectory()
			atexit.register(td.cleanup)
			base = cls._seed_workspaces(Path(td.name).resolve())
			cls._CACHE['base'] = base
			cls._CACHE['php'] = {**base, 'cl': base['cl_php'], 'cl_core': base['cl_php_core']}
		return cls._CACHE['php' if php_branch else 'base']
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertIs(Mage2ProWorkspaceSynchronizer, AppRegistry.load_symbol('magento', 'mage2pro_workspace_synchronizer', primary=self._WT))
		p = argparse.ArgumentParser(prog='harness')
		sub = p.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='magento-sync-mage2pro'))
		self.assertEqual(124, cli_registry_defs.REGISTRY['magento-sync-mage2pro']['exit_code_fn']({'exit_code': 124, 'valid': False}))
		env, log = (self._shared_env(), [])
		st = {env['ml_core'].as_posix().lower(): {'head': 'bbb222', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}, env['cl_core'].as_posix().lower(): {'head': 'aaa111', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.3', '11.6.8']}}
		ns = p.parse_args(['magento-sync-mage2pro', str(env['cl']), '--m-latest', str(env['ml']), '--format', 'text'])
		with patch.object(Mage2ProWorkspaceSynchronizer, 'DEFAULT_RUNNER', staticmethod(self._fake_git(st, log))):
			res = cli_registry_handlers.dfh_exec_magento_sync_mage2pro(ns)
		txt = cli_registry_handlers.dfh_format_magento_sync_mage2pro(res, ns)
		self.assertTrue(res['valid'] and None is not txt and 'PASS' in txt)
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		env, envs_seen = (self._shared_env(), [])
		base_git = self._fake_git({env['ml_core'].as_posix().lower(): {'head': 'bbb222', 'tag_composer': '{"name":"mage2pro/core","require":{"php":">=8.4.0"}}', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}, env['cl_core'].as_posix().lower(): {'head': 'aaa111', 'tag_shas': {}, 'tags': ['11.6.3']}}, [])
		# @used-by :meth:`T101.t10()`
		def _spy(cmd, **kw):
			envs_seen.append(dict(kw.get('env') or {}))
			return base_git(cmd, **kw)
		r_nf = Mage2ProWorkspaceSynchronizer(opts={'fetch': False, 'm_latest_root': env['ml_m']}, runner_fn=_spy).sync(env['cl'], dry_run=True)
		self.assertTrue((not r_nf['valid']) and '0' == envs_seen[0].get('GIT_TERMINAL_PROMPT') and 'never' == envs_seen[0].get('GCM_INTERACTIVE'))
		r_dp = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=_spy).sync(env['cl'], dry_run=True)
		self.assertTrue((not r_dp['valid']) and 0 == r_dp['updated_count'] and any(('php' in e.lower() for e in r_dp['errors'])))
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		env, log = (self._shared_env(), [])
		st = {env['ml_core'].as_posix().lower(): {'head': 'bbb222', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}, env['cl_core'].as_posix().lower(): {'head': 'aaa111', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.3', '11.6.8']}}
		res = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml']}, runner_fn=self._fake_git(st, log)).sync(env['cl'])
		touched = {Path(c[c.index('-C') + 1]).resolve().as_posix().lower() for c in log if '-C' in c}
		self.assertTrue(res['valid'] and 'client_intersection' == res['mode'])
		self.assertEqual(['mage2pro/core'], [p['package'] for p in res['packages']])
		self.assertNotIn(env['idle_core'].as_posix().lower(), touched)
		self.assertNotIn(env['ml_stripe'].as_posix().lower(), touched)
		self.assertIn('mage2pro/alignet', [s['package'] for s in res['skipped']])
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		env, log = (self._shared_env(), [])
		sa = env['sa']
		st = {sa.as_posix().lower(): {'head': 'bbb222', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}, env['ml_core'].as_posix().lower(): {'head': 'aaa111', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}, env['ml_stripe'].as_posix().lower(): {'head': 'ccc333', 'tag_shas': {'2.0.0': 'ccc333'}, 'tags': ['2.0.0']}}
		r_sa = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml']}, runner_fn=self._fake_git(st, log)).sync(sa)
		self.assertTrue(r_sa['valid'] and 'standalone' == r_sa['mode'] and 'bbb222' == st[env['ml_core'].as_posix().lower()]['head'])
		r_ml = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml']}, runner_fn=self._fake_git(st, log)).sync(env['ml'])
		self.assertTrue(r_ml['valid'] and 'm_latest' == r_ml['mode'] and 2 == len(r_ml['packages']))
		r_bad = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml']}, runner_fn=self._fake_git(st, log)).sync(env['cl'], packages=('alignet',))
		self.assertTrue((not r_bad['valid']) and any(('alignet' in e for e in r_bad['errors'])))
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		env, log = (self._shared_env(), [])
		bad_ws = env['bad_ws']
		st = {env['ml_core'].as_posix().lower(): {'head': 'bbb222', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}, env['cl_core'].as_posix().lower(): {'head': 'aaa111', 'porcelain': ' M Method.php\n', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}}
		_spy = self._fake_git(st, log)
		res = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=_spy).sync(env['cl'])
		self.assertTrue((not res['valid']) and any(('dirty' in e.lower() for e in res['errors'])))
		self.assertFalse(any((c[c.index('-C') + 2] in ('checkout', 'merge') for c in log if '-C' in c)))
		self.assertFalse(Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml']}, runner_fn=_spy).sync(bad_ws)['valid'])
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		env, log = (self._shared_env(), [])
		st = {env['ml_core'].as_posix().lower(): {'head': 'bbb222', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}, env['cl_core'].as_posix().lower(): {'head': 'ddd444', 'is_ancestor': False, 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}}
		res = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=self._fake_git(st, log)).sync(env['cl'])
		self.assertTrue((not res['valid']) and any(('non-fast-forward' in e.lower() or 'diverged' in e.lower() for e in res['errors'])))
		self.assertFalse(any((c[c.index('-C') + 2] in ('checkout', 'merge') for c in log if '-C' in c)))
		st_div = {env['ml_core'].as_posix().lower(): {'head': 'aaa111', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}, env['cl_core'].as_posix().lower(): {'head': 'aaa111', 'tag_shas': {'11.6.8': 'ccc333'}, 'tags': ['11.6.8']}}
		r_div = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=self._fake_git(st_div, [])).sync(env['cl'])
		self.assertTrue((not r_div['valid']) and 0 == r_div['updated_count'] and any(('divergent' in e.lower() for e in r_div['errors'])))
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		env, log = (self._shared_env(), [])
		st = {env['ml_core'].as_posix().lower(): {'head': 'bbb222', 'tag_composer': '{"name":"mage2pro/core","require":{"php":">=8.4.0"}}', 'tag_shas': {'12.0.0': 'bbb222'}, 'tags': ['12.0.0']}, env['cl_core'].as_posix().lower(): {'head': 'aaa111', 'tag_composer': '{"name":"mage2pro/core","require":{"php":">=8.4.0"}}', 'tag_shas': {'12.0.0': 'bbb222'}, 'tags': ['11.6.3', '12.0.0']}}
		r_fail = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=self._fake_git(st, log)).sync(env['cl'])
		self.assertTrue((not r_fail['valid']) and any(('php' in e.lower() for e in r_fail['errors'])))
		r_ok = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m'], 'store_php': '8.4'}, runner_fn=self._fake_git(st, log)).sync(env['cl'])
		self.assertTrue(r_ok['valid'] and 'bbb222' == st[env['cl_core'].as_posix().lower()]['head'])
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		env, log_dry = (self._shared_env(), [])
		st = {env['ml_core'].as_posix().lower(): {'branch': '', 'head': 'aaa111', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}, env['cl_core'].as_posix().lower(): {'branch': 'refs/heads/main', 'head': 'aaa111', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.8']}}
		r_dry = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=self._fake_git(st, log_dry)).sync(env['cl'], dry_run=True)
		self.assertTrue(r_dry['valid'] and 'aaa111' == st[env['cl_core'].as_posix().lower()]['head'])
		self.assertFalse(any((c[c.index('-C') + 2] in ('checkout', 'fetch', 'merge') for c in log_dry if '-C' in c)))
		log_go: list[list[str]] = []
		r_go = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=self._fake_git(st, log_go)).sync(env['cl'], dry_run=False)
		self.assertTrue(r_go['valid'] and 'bbb222' == st[env['ml_core'].as_posix().lower()]['head'] and 'bbb222' == st[env['cl_core'].as_posix().lower()]['head'])
		self.assertTrue(any(('checkout' == c[c.index('-C') + 2] for c in log_go if '-C' in c)) and any(('merge' == c[c.index('-C') + 2] for c in log_go if '-C' in c)))
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		env, log = (self._shared_env(), [])
		# @used-by :meth:`T101.t8()`
		def _to(_cmd, **_kw):
			raise TimeoutError('git fetch timed out')
		r_to = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=_to).sync(env['cl'], timeout=5.0)
		txt = Mage2ProWorkspaceSynchronizer.format_text(r_to)
		self.assertTrue((not r_to['valid']) and 124 == r_to['exit_code'] and 'FAIL' in txt)
		st = {env['ml_core'].as_posix().lower(): {'head': 'aaa111', 'tags': []}, env['cl_core'].as_posix().lower(): {'head': 'aaa111', 'tags': []}}
		r_nt = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=self._fake_git(st, log)).sync(env['cl'])
		self.assertTrue((not r_nt['valid']) and any(('semver' in e.lower() for e in r_nt['errors'])))
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		env, log = (self._shared_env(php_branch=True), [])
		st = {env['ml_core'].as_posix().lower(): {'head': 'bbb222', 'tag_composer': '{"name":"mage2pro/core","require":{"php":">=8.3.0"}}', 'tag_shas': {'11.6.8': 'bbb222', '12.0.0-rc1': 'eee555'}, 'tags': ['11.6.8', '12.0.0-rc1']}, env['cl_core'].as_posix().lower(): {'head': 'aaa111', 'tag_composer': '{"name":"mage2pro/core","require":{"php":">=8.3.0"}}', 'tag_shas': {'11.6.8': 'bbb222'}, 'tags': ['11.6.3', '11.6.8']}}
		r_vc = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=self._fake_git(st, log)).sync(env['cl_core'])
		self.assertTrue(r_vc['valid'] and 'client_intersection' == r_vc['mode'] and '11.6.8' == r_vc['packages'][0]['target_tag'] and 1 == r_vc['updated_count'])
		r_vm = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=self._fake_git(st, log)).sync(env['ml_core'])
		self.assertTrue(r_vm['valid'] and 'm_latest' == r_vm['mode'] and ['mage2pro/core'] == [p['package'] for p in r_vm['packages']])
		r_sub = Mage2ProWorkspaceSynchronizer(opts={'m_latest_root': env['ml_m']}, runner_fn=self._fake_git(st, log)).sync(env['cl'] / 'm')
		self.assertTrue(r_sub['valid'] and 0 == r_sub['updated_count'])
	# 2026-12-28
	# "Update paths.json and Mage2ProWorkspaceSynchronizer default root":
	# https://github.com/dmitry-ai/harness/issues/1190
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		paths_doc = json.loads((self._WT / 'paths.json').read_text(encoding='utf-8'))
		self.assertEqual(Path('C:/work/m'), Mage2ProWorkspaceSynchronizer.DEFAULT_M_LATEST)
		self.assertEqual('${WORK_ROOT}/v/m/2', paths_doc['variables']['M2_VERSIONS_ROOT'])
		self.assertIn('${WORK_ROOT}/m', paths_doc['project_overlays']['discovery_globs'])