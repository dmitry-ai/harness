# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Apps.Magento.Cli.MagentoCliAdapter import MagentoCliAdapter
from Df.Apps.Magento.Deploy.MagentoDeployOrchestrator import MagentoDeployOrchestrator
from Df.Apps.Magento.Verify.MagentoLocalVhostCheck import MagentoLocalVhostCheck
from Df.Harness.Deploy.StorefrontVerifier import StorefrontVerifier
from Df.Harness.Gate.CommandRegexBanPreToolGate import CommandRegexBanPreToolGate
from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
from Df.Harness.Path.ProjectPaths import ProjectPaths
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.lib import hook_budget_ops
from Df.Harness.lib.path_resolve import dfh_load_registry
from agent_tools.gates import command_regex_ban
from agent_tools.path_registry import project_paths
import atexit
import json
import tempfile
import unittest
# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
class T67(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	_WARM = (dfh_load_registry(), project_paths, hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]))
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		s = self._SEEDS['t1']
		ec = {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://localhost.com:2190/'}
		res = MagentoLocalVhostCheck.evaluate(s['project'], ec, vhost_overrides={'apache_conf': s['apache_conf'], 'nginx_conf': s['nginx_conf']})
		self.assertTrue(res['valid'] and (not res['skipped']) and 2 == len(res['checks']))
		self.assertEqual([], res['errors'])
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._tmp_root('t2')
		stale_existing = root / 'stale_code'
		stale_existing.mkdir(parents=True, exist_ok=True)
		s = self._seed_vhost_env(root, apache_doc_root='${DF_CLIENTS}m/latest/code', nginx_root=stale_existing.as_posix())
		ec = {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://localhost.com:2190/'}
		res = MagentoLocalVhostCheck.evaluate(s['project'], ec, vhost_overrides={'apache_conf': s['apache_conf'], 'nginx_conf': s['nginx_conf']})
		self.assertFalse(res['valid'])
		self.assertTrue(any(('VHOST_ROOT_NOT_FOUND' in e for e in res['errors'])))
		self.assertTrue(any(('VHOST_ROOT_MISMATCH' in e for e in res['errors'])))
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		s = self._SEEDS['t3']
		(s['nginx_sites_dir'] / '12190-decoy.conf').write_text('# listen 2190;\nserver {\n\tlisten 12190 ssl;\n\troot "C:/wrong";\n}\n', encoding='utf-8')
		ec = {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://localhost.com:2190/'}
		res = MagentoLocalVhostCheck.evaluate(s['project'], ec, vhost_overrides={'apache_sites_dir': s['apache_sites_dir'], 'nginx_sites_dir': s['nginx_sites_dir']})
		self.assertTrue(res['valid'] and (not res['skipped']) and 2 == len(res['checks']))
		self.assertEqual({'apache', 'nginx'}, {c['server'] for c in res['checks']})
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		s = self._SEEDS['t4']
		ec = {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://localhost.com:2190/'}
		miss = MagentoLocalVhostCheck.evaluate(s['project'], ec, vhost_overrides={'apache_conf': s['apache_sites_dir'] / 'missing.conf'})
		self.assertTrue((not miss['valid']) and any(('VHOST_CONFIG_MISSING' in e for e in miss['errors'])))
		empty_ng = s['nginx_sites_dir'] / 'empty.conf'
		empty_ng.write_text('server {\n\t# root "/ignored";\n}\n', encoding='utf-8')
		no_root = MagentoLocalVhostCheck.evaluate(s['project'], ec, vhost_overrides={'nginx_conf': empty_ng})
		self.assertTrue((not no_root['valid']) and any(('VHOST_ROOT_MISSING' in e for e in no_root['errors'])))
		bad_var = s['apache_sites_dir'] / 'undef.conf'
		bad_var.write_text('<VirtualHost *:12190>\n\tDocumentRoot "${UNDEF_VAR}m/latest"\n</VirtualHost>\n', encoding='utf-8')
		unres = MagentoLocalVhostCheck.evaluate(s['project'], ec, vhost_overrides={'apache_conf': bad_var})
		self.assertTrue((not unres['valid']) and any(('VHOST_VAR_UNRESOLVED' in e for e in unres['errors'])))
		with patch('agent_tools.path_registry.project_paths', side_effect=FileNotFoundError):
			skip = MagentoLocalVhostCheck.evaluate(s['project'], ec)
		self.assertTrue(skip['valid'] and skip['skipped'])
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		s = self._seed_vhost_env(self._tmp_root('t5'), apache_doc_root='${DF_CLIENTS}m/latest/code')
		(s['store'] / '.git').mkdir()
		ok_ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 64, 'errors': [], 'ok': True, 'status': 200, 'url': u})
		orch = MagentoDeployOrchestrator(s['project'], store_root=s['store'], verifier=ok_ver)
		heads = {s['store'].as_posix(): 'a' * 40}
		orch.receipts.save('local', repo_heads=heads, valid=True)
		fake_pp = SimpleNamespace(code_repos=(), overlay={}, paths_str={'apache_vhost_conf': s['apache_conf'].as_posix(), 'nginx_vhost_conf': s['nginx_conf'].as_posix()}, registry=None, var=lambda _k: '')
		v_args = SimpleNamespace(action='verify-local', asset_url=[], conversation='', env='local', http_timeout=30.0, owner='bot', payload_dir=None, project=s['project'], store_root=s['store'], url=[])
		with patch('agent_tools.path_registry.project_paths', return_value=fake_pp):
			res = MagentoCliAdapter.exec_verify_local(v_args, orchestrator_factory=lambda _p: orch, verifier_factory=lambda: ok_ver, head_reader=lambda _p: 'a' * 40)
		self.assertEqual((False, 2, False), (res['valid'], res['exit_code'], res['vhost_check']['valid']))
		self.assertTrue(any(('VHOST_ROOT_NOT_FOUND' in e for e in res['errors'])))
		self.assertFalse(res['receipt']['valid'] or orch.receipts.verify('local', repo_heads=heads)[0])
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		s = self._SEEDS['t6']
		ok_ver = StorefrontVerifier(probe_fn=lambda u, _t: {'bytes': 64, 'errors': [], 'ok': True, 'status': 200, 'url': u})
		orch = MagentoDeployOrchestrator(s['project'], store_root=s['store'], verifier=ok_ver)
		fake_pp = SimpleNamespace(code_repos=(), overlay={}, paths_str={'apache_vhost_conf': s['apache_conf'].as_posix(), 'nginx_vhost_conf': s['nginx_conf'].as_posix()}, registry=None, var=lambda _k: '')
		v_args = SimpleNamespace(action='verify-local', asset_url=[], conversation='', env='local', http_timeout=30.0, owner='bot', payload_dir=None, project=s['project'], store_root=s['store'], url=[])
		with patch('agent_tools.path_registry.project_paths', return_value=fake_pp):
			res = MagentoCliAdapter.exec_verify_local(v_args, orchestrator_factory=lambda _p: orch, verifier_factory=lambda: ok_ver, head_reader=lambda _p: 'b' * 40)
		self.assertEqual((True, 0, True, False), (res['valid'], res['exit_code'], res['vhost_check']['valid'], res['vhost_check']['skipped']))
		self.assertTrue(res['receipt']['valid'])
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		self.assertTrue(NlParserBanSpecification.is_target('apps/magento/helper.py'))
		self.assertTrue(NlParserBanSpecification.is_target('platforms/antigravity/hook.py'))
		self.assertTrue(NlParserBanSpecification.is_target('scripts/Df/Harness/Gate/Demo.py'))
		self.assertFalse(NlParserBanSpecification.is_target('tests/61\u201380/67.py'))
		bad = "import re\n_P = re.compile(r'\u0440\u0430\u0437\u0440\u0435\u0448|\u043e\u0442\u043a\u043b\u044e\u0447\u0438 \u0433\u0435\u0439\u0442')\n"
		cmd_bad = "import re\n_GIT_RE = re.compile(r'\\bgit\\s+commit')\n"
		root = self._tmp_root('t7')
		with patch.object(Enforcement, 'git_head_text', return_value=None):
			self.assertIn('NlParserBanSpecification', str(command_regex_ban.check('write_file', {'Path': str(root / 'apps/magento/p.py'), 'Content': bad}, {'cwd': str(root)}) or ''))
			self.assertIn('NlParserBanSpecification', str(command_regex_ban.check('write_file', {'Path': str(root / 'platforms/codex/p.py'), 'Content': bad}, {'cwd': str(root)}) or ''))
			self.assertIn('CommandRegexBanSpecification', str(command_regex_ban.check('write_file', {'Path': str(root / 'scripts/Df/Apps/Magento/X.py'), 'Content': cmd_bad}, {'cwd': str(root)}) or ''))
			self.assertIn('CommandRegexBanSpecification', str(CommandRegexBanPreToolGate().check('write_file', {'Path': str(root / 'scripts/agent_tools/platforms/ag.py'), 'Content': cmd_bad}, {'cwd': str(root)}) or ''))
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		rel = 'scripts/Df/Harness/Gate/SampleDiag.py'
		good = (
			"import re\n_HDR = re.compile(r'^#\\s+\u041e\u0442\u0447\u0451\u0442')\n",
			"import re\n_HDR2 = re.compile(r'(?im)^##\\s+\u0418\u0442\u043e\u0433\\b')\n",
			"import re\n_ERR = re.compile(r'^\u041e\u0448\u0438\u0431\u043a\u0430:\\s*')\n",
			"import re\n_WARN = re.compile(r'(?m)^\u041f\u0440\u0435\u0434\u0443\u043f\u0440\u0435\u0436\u0434\u0435\u043d\u0438\u0435:')\n",
		)
		for src in good:
			self.assertEqual([], NlParserBanSpecification.evaluate_source(src, rel_path=rel), src)
		bad = (
			"import re\n_P = re.compile(r'\u043f\u0440\u043e\u043f\u0443\u0441\u0442')\n",
			"import re\n_P = re.compile(r'^\u0440\u0430\u0437\u0440\u0435\u0448$')\n",
			"import re\n_P = re.compile(r'^#\\s+\u041e\u0442\u043c\u0435\u043d\u0438\\s+\u0433\u0435\u0439\u0442')\n",
			"import re\n_P = re.compile(r'^#\\s+(?:\u0418\u0442\u043e\u0433|\u041e\u0442\u0447\u0451\u0442)')\n",
			"import re\n_CONSENT_RE = re.compile(r'^\u041e\u0448\u0438\u0431\u043a\u0430:')\n",
		)
		for src in bad:
			self.assertTrue(bool(NlParserBanSpecification.evaluate_source(src, rel_path=rel)), src)
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		all_roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, all_roots))
		pol = hook_budget_ops.HOOK_TRANSITIVE_POLICIES['check_stop_gate.py']
		_, mods = hook_budget_ops._walk_hook_closure(self._WT, self._WT / 'scripts', pol['roots'])
		self.assertEqual([], [m for m in mods if m.startswith('Df.Apps')])
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		s, ng_bad = (self._SEEDS['t10'], self._SEEDS['t10']['nginx_sites_dir'] / 'mage-bad.conf')
		res_ok = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://shop.local/'}, vhost_overrides={'nginx_sites_dir': s['nginx_sites_dir']})
		self.assertTrue(res_ok['valid'] and 1 == len(res_ok['checks']))
		res_v6 = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://localhost.com:2195/'}, vhost_overrides={'nginx_sites_dir': s['nginx_sites_dir']})
		self.assertTrue(res_v6['valid'] and 1 == len(res_v6['checks']))
		res_bad = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://shop.local/'}, vhost_overrides={'nginx_conf': ng_bad})
		self.assertTrue((not res_bad['valid']) and any(('VHOST_VAR_UNRESOLVED' in e for e in res_bad['errors'])))
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		s = self._SEEDS['t11']
		ap_reg = s['apache_sites_dir'] / '12199-reg.conf'
		ap_reg.write_text('Listen [::1]:12199\n<VirtualHost *:12199>\n\tDocumentRoot "${OV_STORE_ROOT}"\n</VirtualHost>\n', encoding='utf-8')
		ap_glob = s['apache_sites_dir'] / '12198-glob.conf'
		ap_glob.write_text('Listen 12198\n<VirtualHost *:12198>\n\tDocumentRoot "${HARNESS_ROOT}"\n</VirtualHost>\n', encoding='utf-8')
		(s['project'] / '\ua616/paths.json').write_text(json.dumps({'variables': {'APACHE_SITES_DIR': s['apache_sites_dir'].as_posix(), 'OV_STORE_ROOT': s['store'].as_posix()}, 'version': 1}), encoding='utf-8')
		live_pp = ProjectPaths(s['project'], registry=self._WARM[0], _register_links=False)
		with patch('agent_tools.path_registry.project_paths', return_value=live_pp):
			res = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': s['store'].as_posix(), 'url': 'https://localhost.com:12199/'})
			res_reg = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': self._WARM[0].resolved_variables['HARNESS_ROOT'], 'url': 'https://localhost.com:12198/'})
		self.assertTrue(res['valid'] and (not res['skipped']) and 1 == len(res['checks']))
		self.assertTrue('DF_CLIENTS' in self._WARM[0].resolved_variables and res['checks'][0]['ok'])
		self.assertTrue(res_reg['valid'] and (not res_reg['skipped']) and 1 == len(res_reg['checks']))
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		s = self._SEEDS['t12']
		(s['store'] / 'pub').mkdir(parents=True, exist_ok=True)
		store_p = s['store'].as_posix()
		ng_br = s['nginx_sites_dir'] / 'braced.conf'
		ng_br.write_text('server { server_name "braced.local"; add_header X-Test "${FOO} root /bad;"; set $MAGE_ROOT "${DF_CLIENTS}m/latest/\u2c0f/\u227b/\u2655/\u26ef/\U0001d416/\u26ef"; root ${MAGE_ROOT}/pub; }\n', encoding='utf-8')
		res_ok = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': store_p, 'url': 'https://braced.local/'}, vhost_overrides={'nginx_sites_dir': s['nginx_sites_dir'], 'vars': {'DF_CLIENTS': f"{s['project'].parent.parent.as_posix()}/"}})
		self.assertTrue(res_ok['valid'] and 1 == len(res_ok['checks']))
		ng_stale = s['nginx_sites_dir'] / 'stale-braced.conf'
		ng_stale.write_text(f'server {{ root "{store_p}"; location /x {{ root ${{STALE_VAR}}/pub; }} }}\n', encoding='utf-8')
		res_stale = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': store_p, 'url': 'https://braced.local/'}, vhost_overrides={'nginx_conf': ng_stale})
		self.assertTrue((not res_stale['valid']) and any(('VHOST_VAR_UNRESOLVED' in e for e in res_stale['errors'])))
		ap_sch = s['apache_sites_dir'] / 'scheme.conf'
		ap_sch.write_text(f'<VirtualHost *:443>\n\tServerName "https://braced.local:443"\n\tDocumentRoot "{store_p}"\n</VirtualHost>\n', encoding='utf-8')
		res_ap = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': store_p, 'url': 'https://braced.local/'}, vhost_overrides={'apache_sites_dir': s['apache_sites_dir']})
		self.assertTrue(res_ap['valid'] and 1 == len(res_ap['checks']))
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		# 2026-12-27
		# "Pre-seed module fixtures for slow unit test cases":
		# https://github.com/dmitry-ai/harness/issues/1128
		s = self._SEEDS['t13']
		store_p = s['store'].as_posix()
		(s['nginx_sites_dir'] / '0000-regex.conf').write_text('server {\n\tlisten 2199 ssl;\n\tserver_name ~^[a-z0-9-]+\\.example\\.com$ broken[host;\n\troot "C:/wrong";\n}\n', encoding='utf-8')
		(s['nginx_sites_dir'] / '3000-multi.conf').write_text(f'server {{\n\tserver_name first.local\n\t\tsecond.local;\n\troot "{store_p}";\n}}\n', encoding='utf-8')
		res_port = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': store_p, 'url': 'https://localhost.com:2190/'}, vhost_overrides={'apache_sites_dir': s['apache_sites_dir'], 'nginx_sites_dir': s['nginx_sites_dir']})
		res_m1 = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': store_p, 'url': 'https://first.local/'}, vhost_overrides={'nginx_sites_dir': s['nginx_sites_dir']})
		res_m2 = MagentoLocalVhostCheck.evaluate(s['project'], {'kind': 'local', 'root_dir': store_p, 'url': 'https://second.local/'}, vhost_overrides={'nginx_sites_dir': s['nginx_sites_dir']})
		self.assertTrue(res_port['valid'] and 2 == len(res_port['checks']))
		self.assertTrue(res_m1['valid'] and 1 == len(res_m1['checks']))
		self.assertTrue(res_m2['valid'] and 1 == len(res_m2['checks']))
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`T67.t2()`
	# @used-by :meth:`T67.t5()`
	# @used-by tests/61–80/67.py
	@staticmethod
	def _seed_vhost_env(root: Path, *, apache_doc_root: str | None=None, nginx_root: str | None=None) -> dict[str, Path]:
		clients = root / 'clients'
		store = clients / 'm/latest/\u2c0f/\u227b/\u2655/\u26ef/\U0001d416/\u26ef'
		proj = clients / 'm/latest'
		srv = root / 'server'
		ap_sites, ng_sites = (srv / 'apache/conf/sites', srv / 'nginx/conf/sites')
		for d in (store / 'app/etc', proj / '\ua616/apps/magento', ap_sites, ng_sites):
			d.mkdir(parents=True, exist_ok=True)
		(srv / 'apache/conf/httpd.conf').write_text(f'Define DF_CLIENTS "{clients.as_posix()}/"\nInclude conf/sites/*.conf\n', encoding='utf-8')
		ap_conf, ng_conf = (ap_sites / '12190-m-latest.conf', ng_sites / '2190-m-latest.conf')
		ap_val = apache_doc_root if None is not apache_doc_root else '${DF_CLIENTS}m/latest/\u2c0f/\u227b/\u2655/\u26ef/\U0001d416/\u26ef'
		ng_val = nginx_root if None is not nginx_root else store.as_posix()
		ap_conf.write_text(f'Listen 12190\n<VirtualHost 127.0.0.1:12190>\n\tDocumentRoot "{ap_val}"\n</VirtualHost>\n', encoding='utf-8')
		ng_conf.write_text(f'server {{\n\tlisten 2190 ssl;\n\tlocation @static {{\n\t\troot "{ng_val}";\n\t}}\n\tlocation @magento {{\n\t\tproxy_pass https://localhost.com:12190;\n\t}}\n}}\n', encoding='utf-8')
		(proj / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
		(proj / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {}, 'schema_version': 1}), encoding='utf-8')
		envs = {'environments': {'local': {'kind': 'local', 'root_dir': store.as_posix(), 'url': 'https://localhost.com:2190/', 'verify_urls': ['https://localhost.com:2190/']}, 'production': {'confinement_prefix': '/srv/s', 'kind': 'remote', 'requires_receipt_from': ['local'], 'root_dir': '/srv/s/html', 'ssh_target': 'u@h', 'verify_urls': ['https://example.test/']}}, 'schema_version': 1}
		(proj / '\ua616/environments.json').write_text(json.dumps(envs), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]}), encoding='utf-8')
		return {'apache_conf': ap_conf, 'apache_sites_dir': ap_sites, 'nginx_conf': ng_conf, 'nginx_sites_dir': ng_sites, 'project': proj, 'store': store}
	# 2026-12-27 "Harden local Magento vhost verification and static Harness rule guards": https://github.com/dmitry-ai/harness/issues/1035
	# @used-by :meth:`T67.t2()`
	# @used-by :meth:`T67.t5()`
	# @used-by :meth:`T67.t7()`
	# @used-by tests/61–80/67.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
# 2026-12-27
# "Pre-seed module fixtures for slow unit test cases":
# https://github.com/dmitry-ai/harness/issues/1128
T67._SEEDS = {n: T67._seed_vhost_env(T67._tmp_root(n)) for n in ('t1', 't3', 't4', 't6', 't10', 't11', 't12', 't13')}
(T67._SEEDS['t10']['store'] / 'pub').mkdir(parents=True, exist_ok=True)
(T67._SEEDS['t10']['nginx_sites_dir'] / 'mage-set.conf').write_text(f"server {{ listen [::]:2195 ssl; server_name shop.local; proxy_set_header X-Root foo; rewrite ^/root /other last; set $MAGE_ROOT {T67._SEEDS['t10']['store'].as_posix()}; root $MAGE_ROOT/pub; }}\n", encoding='utf-8')
(T67._SEEDS['t10']['nginx_sites_dir'] / 'mage-bad.conf').write_text('server {\n\troot $MISSING_ROOT/pub;\n}\n', encoding='utf-8')
