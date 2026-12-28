# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Aspect.ForeignVendorPatchCheck import ForeignVendorPatchCheck
from Df.Apps.Magento.Aspect.MagentoDeployLockdownCheck import MagentoDeployLockdownCheck
# 2026-12-28
# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
# https://github.com/dmitry-ai/harness/issues/1158
from Df.Apps.Magento.Aspect.MagentoEnvConfigTransferCheck import MagentoEnvConfigTransferCheck
from Df.Apps.Magento.Aspect.VendorPatchHygieneCheck import VendorPatchHygieneCheck
from Df.Apps.Magento.Common.MagentoCommandClassifier import MagentoCommandClassifier
from Df.Apps.Magento.Common.PhpAstAbiExtractor import PhpAstAbiExtractor
from Df.Apps.Magento.Common.ThemeTopologyResolver import ThemeTopologyResolver
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Apps.Magento.Common.XmlDomClassifier import XmlDomClassifier
# 2026-12-28
# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
# https://github.com/dmitry-ai/harness/issues/1158
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from agent_tools.path_registry import project_paths
import atexit
import json
import tempfile
import unittest
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class T14(unittest.TestCase):
	# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
	_WARM = (project_paths(Path(__file__).resolve().parents[2]),)
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`T14.t10()`
	# @used-by :meth:`T14.t6()`
	# @used-by :meth:`T14.t7()`
	# @used-by tests/1–20/14.py
	@staticmethod
	def _seed_store(root: Path) -> tuple[Path, str]:
		store = root / 'store'
		m2v = root / 'm2v'
		for d in (root / '\ua616/apps/magento', store / 'app/etc', store / 'pub', store / 'vendor/ngp/core', store / 'vendor/mage2pro/core', store / 'vendor/third/pkg', m2v / '2.4.7-p4/pub'):
			d.mkdir(parents=True, exist_ok=True)
		cfg = {'default_branch': 'main', 'owned_modules': {'mage2pro/core': {'scope': 'shared'}, 'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'M2_VERSIONS_ROOT'}, 'schema_version': 1}
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps(cfg), encoding='utf-8')
		(root / '\ua616/paths.json').write_text(json.dumps({'paths': {'client_code_dir': store.as_posix()}, 'variables': {'M2_VERSIONS_ROOT': m2v.as_posix()}, 'version': 1}), encoding='utf-8')
		(store / 'composer.lock').write_text(json.dumps({'packages': [{'name': 'magento/product-community-edition', 'version': '2.4.7-p4'}]}), encoding='utf-8')
		clean_get = "<?php\n$fileAbsolutePath = __DIR__ . '/' . $relativePath;\n"
		(m2v / '2.4.7-p4/pub/get.php').write_text(clean_get, encoding='utf-8', newline='\n')
		# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
		(store / '.gitignore').write_text('*\n!*/\n# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# https://mage2.pro/t/6415\n!/pub/get.php\n', encoding='utf-8', newline='\n')
		return (store, clean_get)
	# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
	# @used-by :meth:`T14.t10()`
	# @used-by :meth:`T14.t6()`
	# @used-by :meth:`T14.t7()`
	# @used-by tests/1–20/14.py
	@classmethod
	def _tmp_root(cls, name: str) -> Path:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		root.mkdir(parents=True, exist_ok=True)
		return root
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		base = '<?php\nnamespace Ngp\\Core\\Model;\nuse Magento\\Catalog\\Api\\ProductRepositoryInterface as PR;\nclass Foo {\n\tpublic const A = 1;\n\tpublic function __construct(private readonly PR $repo, int $limit = 5) {}\n\tpublic function run(PR $p): void { $x = 1; }\n\tprivate function helper(): int { return 1; }\n}\n'
		body_only = base.replace('$x = 1;', '$x = 2;').replace('return 1;', 'return 2;').replace('private function helper(): int', 'private function helper2(): int')
		self.assertFalse(PhpAstAbiExtractor.diff_abi(base, body_only)['abi_changed'])
		self.assertTrue(PhpAstAbiExtractor.diff_abi(base, base.replace('$limit = 5', '$max = 5'))['abi_changed'])
		self.assertTrue(PhpAstAbiExtractor.diff_abi(base, base.replace('public const A = 1;', 'public const A = 2;'))['abi_changed'])
		aliased = '<?php\nnamespace Ngp\\Core\\Model;\nuse Magento\\Catalog\\Api\\ProductRepositoryInterface;\nclass Foo {\n\tpublic const A = 1;\n\tpublic function __construct(private readonly ProductRepositoryInterface $repo, int $limit = 5) {}\n\tpublic function run(ProductRepositoryInterface $p): void { $x = 9; }\n}\n'
		self.assertFalse(PhpAstAbiExtractor.diff_abi(base, aliased)['abi_changed'])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
		root = self._tmp_root('t10')
		store, _ = self._seed_store(root)
		hyg = VendorPatchHygieneCheck()
		st_p = StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(surface='code_file', path='patches/fix.patch', repo_root=store.as_posix()), raw_text='--- a')
		st_c = StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(surface='code_file', path='composer.json', repo_root=store.as_posix()), raw_text='{"extra":{"patches":{"a/b":{"k":"p.patch"}}}}')
		self.assertEqual((1, 1), (len(hyg.evaluate(st_p)), len(hyg.evaluate(st_c))))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "echo $(rm -rf /html/pub/static/*)"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('python harness.py magento-deploy run C:/p --env prod && ssh u@h "rm -rf /html/var"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "php -v -r \'unlink(1);\'"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "git -c core.sshCommand=evil status"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('echo "ls" | ssh u@h "tr -d \'\\r\' | bash -s; rm -rf /html"')['blocked'])
		self.assertFalse(MagentoCommandClassifier.classify('echo "ls /html" | ssh u@h "tr -d \'\\r\' | bash -s"')['blocked'])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		self.assertTrue(MagentoCommandClassifier.classify('echo "ls" && cat deploy.sh | ssh u@h "bash -s"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('echo "ls" ; ssh u@h "bash -s" < deploy.sh')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('echo "ls" | sed "s/.*/rm -rf \\/html/" | ssh u@h "bash -s"')['blocked'])
		self.assertFalse(MagentoCommandClassifier.classify('ssh u@h "bash -s" << \'EOF\'\nls /html\nEOF')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "bash -s" << \'EOF\'\nrm -rf /html\nEOF')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "git -C /html branch -D main"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "git branch evil-branch"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "git tag -d v1.0"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "git tag v9.9.9"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "git diff --output=/html/evil.php"')['blocked'])
		self.assertFalse(MagentoCommandClassifier.classify('ssh u@h "git branch --show-current && git tag --list"')['blocked'])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "composer run-script post-install -- --version"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "composer exec -- rm -rf /html -V"')['blocked'])
		self.assertFalse(MagentoCommandClassifier.classify('ssh u@h "composer -d /html show"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "php -l --run=system(1)"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "php -m --process-code=system(1)"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "sort -o /html/pub/index.php /etc/passwd"')['blocked'])
		self.assertFalse(MagentoCommandClassifier.classify('ssh u@h "sort /html/app/etc/config.php"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('python evil_harness.py magento-deploy run C:/p && ssh u@h "rm -rf /html"')['blocked'])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
		# 2026-12-28 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
		root, ext, wt = self._T14_FIX
		chk, hyg = (ForeignVendorPatchCheck(), VendorPatchHygieneCheck())
		self.assertEqual(1, len(chk.evaluate(StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='code_file', path=(wt / 'vendor/third/pkg/B.php').as_posix(), tool_name='write_file', repo_root=wt.as_posix()), raw_text='<?php'))))
		self.assertEqual((), chk.evaluate(StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='code_file', path=(wt / 'vendor/ngp/core/A.php').as_posix(), tool_name='write_file', repo_root=wt.as_posix()), raw_text='<?php')))
		self.assertEqual(1, len(hyg.evaluate(StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(surface='code_file', path='pub/get.php', repo_root=ext.as_posix()), raw_text='<?php'))))
		self.assertEqual(1, len(hyg.evaluate(StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(surface='code_file', path='vendor/third/pkg/B.php', repo_root=ext.as_posix()), raw_text='<?php'))))
		(root / '\ua616/apps/magento/config.json').write_text(json.dumps({'default_branch': 'main', 'owned_modules': {'ngp/core': {'scope': 'dedicated'}}, 'reference_policy': {'local_versions_root_var': 'CUSTOM_M2_ROOT'}, 'schema_version': 1}), encoding='utf-8')
		self.assertEqual(1, len(chk.evaluate(StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='code_file', path=(ext / 'vendor/third/pkg/B.php').as_posix(), tool_name='write_file', repo_root=ext.as_posix()), raw_text='<?php'))))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		s1 = '<?php\nnamespace A;\nnamespace\\Helper::init();\n/** @api */\n#[Attr(use: 1)]\n#[Attr(Foo::class)]\ninterface Svc {\n\t#[M]\n\t/** @return int */\n\tpublic function f(\\Countable&\\Iterator $x, #[P] string &$y): void;\n}\n'
		abi = PhpAstAbiExtractor.extract_abi(s1, rel_path='Api/SvcInterface.php')
		self.assertFalse(abi['parse_incomplete'])
		self.assertEqual(('A\\Svc', False, 'Countable&Iterator', True), (abi['types'][0]['fqcn'], abi['types'][0]['methods'][0]['params'][0]['by_ref'], abi['types'][0]['methods'][0]['params'][0]['type'], abi['types'][0]['methods'][0]['params'][1]['by_ref']))
		self.assertTrue(PhpAstAbiExtractor.diff_abi(s1, s1.replace('@return int', '@return float'), rel_path='Api/SvcInterface.php')['abi_changed'])
		rows = [{'area': 'frontend', 'code': 'M/b', 'parent_id': '', 'theme_id': 1}, {'area': 'frontend', 'code': 'C/w', 'parent_id': '1', 'theme_id': 2}]
		cfgs = [{'path': 'design/theme/theme_id', 'scope': 'default', 'scope_id': 0, 'value': '1'}, {'path': 'general/locale/code', 'scope': 'default', 'scope_id': 0, 'value': 'en_US'}, {'path': 'design/theme/theme_id', 'scope': 'websites', 'scope_id': 1, 'value': '2'}, {'path': 'general/locale/code', 'scope': 'stores', 'scope_id': 2, 'value': 'de_DE'}]
		t_cfg = {t['code']: t['locales'] for t in ThemeTopologyResolver.resolve(theme_rows=rows, store_configs=cfgs)['areas']['frontend']}
		self.assertEqual({'C/w': ('en_US',), 'M/b': ('de_DE', 'en_US')}, t_cfg)
		t_st = {t['code']: t['locales'] for t in ThemeTopologyResolver.resolve(theme_rows=rows, store_configs=cfgs, stores=[{'is_active': 1, 'store_id': 1, 'website_id': 0}, {'is_active': 1, 'store_id': 2, 'website_id': 1}])['areas']['frontend']}
		self.assertEqual({'C/w': ('de_DE',), 'M/b': ('en_US',)}, t_st)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		self.assertTrue(MagentoCommandClassifier.classify('printf \'cd /html \\nphp bin/magento setup:upgrade\\n\' | ssh u@h "bash -s"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('X=1\nssh u@h "bash -s" << EOF\nls #$X\nEOF')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('X=1; echo "ls #$X" | ssh u@h "bash -s"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('@"\nls #$x\n"@ | ssh u@h "bash -s"')['blocked'])
		self.assertFalse(MagentoCommandClassifier.classify("@'\nls /html\n'@ | ssh u@h \"tr -d '\\r' | bash -s\"")['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('echo "id -rf /html" | ssh u@h "tr \'id\' \'rm\' | bash -s"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('echo "dirname -rf /html" | ssh u@h "tr -d \'dinae\' | bash -s"')['blocked'])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "env -S\'rm -rf /html\' ls"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "GIT_EXTERNAL_DIFF=\'rm -rf /html\' git diff"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.fsmonitor GIT_CONFIG_VALUE_0=evil git status"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "npx -p evil ls"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "uv run --with evil ls"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "php -nr\'system(1)\' bin/magento cache:status"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "php -nf/html/evil.php bin/magento cache:status"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "php -l -nr \'system(1);\'"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "php -d auto_prepend_file=/tmp/evil.php bin/magento cache:status"')['blocked'])
		self.assertFalse(MagentoCommandClassifier.classify('ssh u@h "php -d memory_limit=-1 bin/magento cache:status"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "sort -uo /html/evil.php /etc/passwd"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "rg --pre sh pattern /html/app/etc/env.php"')['blocked'])
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		self.assertFalse(MagentoCommandClassifier.classify('ssh u@h "cd /html && php bin/magento setup:db:status"')['blocked'])
		self.assertFalse(MagentoCommandClassifier.classify('ssh u@h "bin/magento setup:db:status"')['blocked'])
		for cmd in ('python harness.py magento-deploy run C:/p --env prod --allow-package-removal', 'python harness.py magento-deploy run C:/p --env prod --allow-pack'):
			self.assertTrue(MagentoCommandClassifier.classify(cmd)['blocked'], cmd)
		eng = GateEngine(AppRegistry.sub_registry_for_apps(('magento',), primary=Path(__file__).resolve().parents[2]))
		tgt = TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root='.')
		mk = lambda c: StageContext(stage=Stage.PRE_TOOL, target=tgt, tool_args={'CommandLine': c})
		for cmd in ('python harness.py magento-deploy run C:/p --env prod --allow-env-path pub/.htaccess', 'python harness.py magento-deploy run C:/p --env prod --allow-env-path=pub/.htaccess', 'python harness.py magento-deploy run C:/p --env prod --allow-env-config', 'python harness.py magento-deploy run C:/p --env prod --allow-e pub/.htaccess'):
			res = eng.evaluate(Stage.PRE_TOOL, tgt, mk(cmd))
			self.assertEqual(('deny', ('magento.env_config_transfer',)), (res['decision'], tuple((v.aspect_id for v in res['violations']))), cmd)
			self.assertEqual('allow', eng.evaluate(Stage.PRE_TOOL, tgt, mk(cmd), policy=TurnAspectPolicy(grants={'magento.env_config_transfer': frozenset({'any'})}))['decision'], cmd)
		pkg_cmd = 'python harness.py magento-deploy run C:/p --env prod --allow-package-removal'
		self.assertEqual('deny', eng.evaluate(Stage.PRE_TOOL, tgt, mk(pkg_cmd))['decision'])
		self.assertEqual('allow', eng.evaluate(Stage.PRE_TOOL, tgt, mk(pkg_cmd), policy=TurnAspectPolicy(grants={'magento.deploy_lockdown': frozenset({'any'})}))['decision'])
		for ok_cmd in ('python harness.py magento-deploy run C:/p --env prod --allow-core-mismatch', 'python harness.py magento-deploy run C:/p --env prod --owner=--allow-env-path'):
			self.assertEqual('allow', eng.evaluate(Stage.PRE_TOOL, tgt, mk(ok_cmd))['decision'], ok_cmd)
		self.assertEqual(1, len(MagentoEnvConfigTransferCheck().evaluate(mk('python harness.py magento-deploy run C:/p --env prod --allow-env-path pub/.htaccess'))))
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :mod:`unittest`
	def t19(self) -> None:
		wt = Path(__file__).resolve().parents[2]
		specs = {s.id: s for s in AppRegistry.aspect_specs_for_apps(('magento',), primary=wt)}
		self.assertIn('--allow-package-removal', specs['magento.deploy_lockdown'].description)
		eng = GateEngine(AppRegistry.sub_registry_for_apps(('magento',), primary=wt))
		tgt = TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root='.')
		mk = lambda c: StageContext(stage=Stage.PRE_TOOL, target=tgt, tool_args={'CommandLine': c})
		env_cmds = ('python scripts/upwork_project.py magento-deploy run C:/p --env prod --allow-env-path pub/.htaccess', 'python scripts/agent_tools/harness_cli.py magento-deploy run C:/p --env prod --allow-env-path pub/.htaccess', 'python -m agent_tools.harness_cli magento-deploy run C:/p --env prod --allow-env-path pub/.htaccess', 'bash -c "python harness.py magento-deploy run C:/p --env prod --allow-env-path pub/.htaccess"', 'cmd /c "python harness.py magento-deploy run C:/p --env prod --allow-env-path pub/.htaccess"')
		for cmd in env_cmds:
			res = eng.evaluate(Stage.PRE_TOOL, tgt, mk(cmd))
			self.assertEqual(('deny', ('magento.env_config_transfer',)), (res['decision'], tuple((v.aspect_id for v in res['violations']))), cmd)
		pkg_cmds = ('python scripts/upwork_project.py magento-deploy run C:/p --env prod --allow-package-removal', 'python -m agent_tools.upwork_project magento-deploy run C:/p --env prod --allow-package-removal', 'pwsh -Command "python harness.py magento-deploy run C:/p --env prod --allow-package-removal"')
		for cmd in pkg_cmds:
			res = eng.evaluate(Stage.PRE_TOOL, tgt, mk(cmd))
			self.assertEqual(('deny', ('magento.deploy_lockdown',)), (res['decision'], tuple((v.aspect_id for v in res['violations']))), cmd)
		for dyn_cmd in ('python harness.py magento-deploy run C:/p --env prod $(echo --allow-env-path) pub/.htaccess', 'python harness.py magento-deploy run C:/p --env prod $FLAG pub/.htaccess'):
			res = eng.evaluate(Stage.PRE_TOOL, tgt, mk(dyn_cmd))
			self.assertEqual(('deny', ('magento.deploy_lockdown', 'magento.env_config_transfer')), (res['decision'], tuple((v.aspect_id for v in res['violations']))), dyn_cmd)
		self.assertEqual(('--env', '--allow-env-path'), MagentoCommandClassifier.extract_magento_deploy_flags(env_cmds[3]))
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :mod:`unittest`
	def t20(self) -> None:
		eng = GateEngine(AppRegistry.sub_registry_for_apps(('magento',), primary=Path(__file__).resolve().parents[2]))
		tgt = TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root='.')
		mk = lambda c: StageContext(stage=Stage.PRE_TOOL, target=tgt, tool_args={'CommandLine': c})
		both = ('bash -c \'python harness.py magento-deploy run C:/p --env prod `printf %s--allow-env-path ""` pub/.htaccess\'', 'python harness.py magento-deploy run C:/p --env prod "`echo --allow-env-path`" pub/.htaccess', 'python harness.py magento-deploy run C:/p --env prod --allow-\\env-path pub/.htaccess', 'python harness.py magento-deploy run C:/p --env prod <(echo --allow-env-path)', 'python harness.py $(echo magento-deploy) run C:/p --env prod --allow-env-path pub/.htaccess', 'python harness.py $SUB run C:/p --env prod --allow-package-removal', 'python -c "import subprocess; subprocess.run(dyn)"', 'cmd /c cmd /c cmd /c cmd /c cmd /c echo')
		for cmd in both:
			self.assertEqual('deny', eng.evaluate(Stage.PRE_TOOL, tgt, mk(cmd))['decision'], cmd)
		env_only = ('python -m harness magento-deploy run C:/p --env prod --allow-env-path pub/.htaccess', 'python -m upwork_project magento-deploy run C:/p --env prod --allow-env-path pub/.htaccess', 'python -c "import subprocess; subprocess.run([\'python\', \'harness.py\', \'magento-deploy\', \'run\', \'C:/p\', \'--env\', \'prod\', \'--allow-env-path\', \'pub/.htaccess\'])"', 'python -c "import subprocess; subprocess.run([\'powershell\', \'-Command\', \'python harness.py magento-deploy run C:/p --env prod --allow-env-path pub/.htaccess\'])"')
		for cmd in env_only:
			res = eng.evaluate(Stage.PRE_TOOL, tgt, mk(cmd))
			self.assertEqual(('deny', ('magento.env_config_transfer',)), (res['decision'], tuple((v.aspect_id for v in res['violations']))), cmd)
		for cmd in ('python -c "import subprocess; subprocess.run([\'python\', \'harness.py\', \'magento-deploy\', \'run\', \'C:/p\', \'--env\', \'prod\', \'--allow-package-removal\'])"', 'python -c "import subprocess; subprocess.run([\'ssh\', \'u@h\', \'php bin/magento setup:upgrade\'])"'):
			self.assertEqual('deny', eng.evaluate(Stage.PRE_TOOL, tgt, mk(cmd))['decision'], cmd)
		self.assertEqual('allow', eng.evaluate(Stage.PRE_TOOL, tgt, mk('python harness.py magento-deploy run C:/p --env prod --payload-dir=C:\\work\\p'))['decision'])
	# 2026-12-28
	# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
	# https://github.com/dmitry-ai/harness/issues/1158
	# @used-by :mod:`unittest`
	def t21(self) -> None:
		eng = GateEngine(AppRegistry.sub_registry_for_apps(('magento',), primary=Path(__file__).resolve().parents[2]))
		tgt = TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root='.')
		mk = lambda c: StageContext(stage=Stage.PRE_TOOL, target=tgt, tool_args={'CommandLine': c})
		for ok_py in ('python -c "import platform; print(platform.system())"', 'python -c "import asyncio; asyncio.run(f())"', 'python -c "import unittest; unittest.TextTestRunner().run(s)"', 'python -c "from Df.Harness.Upwork.CliRunner import CliRunner; CliRunner(a).run()"'):
			self.assertEqual('allow', eng.evaluate(Stage.PRE_TOOL, tgt, mk(ok_py))['decision'], ok_py)
		for bad_env in ('python -c "import os; os.execl(\'/usr/bin/python\', \'python\', \'harness.py\', \'magento-deploy\', \'run\', \'C:/p\', \'--env\', \'prod\', \'--allow-env-path\', \'pub/.htaccess\')"', 'python -c "import os; os.execle(\'/usr/bin/python\', \'python\', \'harness.py\', \'magento-deploy\', \'run\', \'C:/p\', \'--env\', \'prod\', \'--allow-env-path\', \'pub/.htaccess\', {})"'):
			res = eng.evaluate(Stage.PRE_TOOL, tgt, mk(bad_env))
			self.assertEqual(('deny', ('magento.env_config_transfer',)), (res['decision'], tuple((v.aspect_id for v in res['violations']))), bad_env)
		for bad_any in ('python -c "import os; os.execlp(\'python\', \'python\', \'harness.py\', \'magento-deploy\', \'run\', \'C:/p\', \'--env\', \'prod\', \'--allow-package-removal\')"', 'python harness.py magento-deploy run C:/p --env prod -\\-allow-env-path pub/.htaccess', 'python harness.py magento-deploy run C:/p --env prod -^-allow-env-path pub/.htaccess'):
			self.assertEqual('deny', eng.evaluate(Stage.PRE_TOOL, tgt, mk(bad_any))['decision'], bad_any)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		i1 = '<?php\nnamespace Ngp\\Core\\Api;\ninterface SvcInterface {\n\t/** @param string $sku\n\t * @return int */\n\tpublic function count(string $sku);\n}\n'
		i2 = i1.replace('@return int', '@return float')
		self.assertTrue(PhpAstAbiExtractor.diff_abi(i1, i2, rel_path='Api/SvcInterface.php')['abi_changed'])
		broken = '<?php\nnamespace Ngp\\Core;\nclass Broken {\n\tpublic function f( { '
		self.assertTrue(PhpAstAbiExtractor.diff_abi(i1, broken)['abi_changed'])
		self.assertTrue(PhpAstAbiExtractor.extract_abi(broken)['parse_incomplete'])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		di1 = '<config><type name="A"><!-- c --><plugin name="p" type="B"/></type></config>'
		di2 = '<config>\n  <type name="A"><plugin type="B" name="p"/></type>\n</config>'
		di3 = '<config><type name="A"><plugin name="p" type="C"/></type></config>'
		self.assertFalse(XmlDomClassifier.analyze_change('etc/di.xml', di1, di2)['requires_di'])
		self.assertTrue(XmlDomClassifier.analyze_change('etc/frontend/di.xml', di1, di3)['requires_di'])
		m1 = '<config><module name="Ngp_Core" setup_version="1.0.0"><sequence><module name="Magento_Catalog"/></sequence></module></config>'
		m2 = '<config><module name="Ngp_Core" setup_version="1.0.0"><sequence><module name="Magento_Sales"/></sequence></module></config>'
		res_m = XmlDomClassifier.analyze_change('etc/module.xml', m1, m2)
		self.assertTrue(res_m['requires_di'] and res_m['requires_upgrade'])
		res_ev = XmlDomClassifier.analyze_change('etc/events.xml', '<config/>', '<config><event name="x"/></config>')
		self.assertEqual((False, False, True), (res_ev['requires_di'], res_ev['requires_upgrade'], res_ev['requires_cache_clean']))
		self.assertTrue(XmlDomClassifier.analyze_change('etc/db_schema.xml', '<schema/>', '<schema><table name="t"/></schema>')['requires_upgrade'])
		self.assertTrue(XmlDomClassifier.analyze_change('etc/di.xml', di1, '<broken')['parse_error'])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		rows = [{'area': 'frontend', 'code': 'Magento/blank', 'parent_id': None, 'theme_id': 1}, {'area': 'frontend', 'code': 'Smartwave/porto', 'parent_id': 1, 'theme_id': 2}, {'area': 'frontend', 'code': 'Hyva/default', 'parent_id': None, 'theme_id': 3}, {'area': 'frontend', 'code': 'Client/hyva_child', 'parent_id': 3, 'theme_id': 4}, {'area': 'adminhtml', 'code': 'Magento/backend', 'parent_id': None, 'theme_id': 5}]
		cfgs = [{'path': 'design/theme/theme_id', 'scope': 'stores', 'scope_id': 1, 'value': '2'}, {'path': 'general/locale/code', 'scope': 'stores', 'scope_id': 1, 'value': 'en_GB'}, {'path': 'design/theme/theme_id', 'scope': 'stores', 'scope_id': 2, 'value': '4'}, {'path': 'general/locale/code', 'scope': 'stores', 'scope_id': 2, 'value': 'en_US'}, {'path': 'dev/js/minify_files', 'scope': 'default', 'scope_id': 0, 'value': '1'}, {'path': 'dev/static/sign', 'scope': 'default', 'scope_id': 0, 'value': '1'}]
		topo = ThemeTopologyResolver.resolve(theme_rows=rows, store_configs=cfgs, admin_locales=('en_US', 'en_GB'))
		self.assertTrue(topo['js_minified'] and topo['static_version_signed'] and (not topo['css_minified']))
		fe = {t['code']: t for t in topo['areas']['frontend']}
		self.assertEqual((('Smartwave/porto', 'Magento/blank'), 'luma', ('en_GB',)), (fe['Smartwave/porto']['chain'], fe['Smartwave/porto']['engine'], fe['Smartwave/porto']['locales']))
		self.assertEqual((('Client/hyva_child', 'Hyva/default'), 'hyva', ('en_US',)), (fe['Client/hyva_child']['chain'], fe['Client/hyva_child']['engine'], fe['Client/hyva_child']['locales']))
		self.assertEqual(('en_GB', 'en_US'), topo['areas']['adminhtml'][0]['locales'])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertFalse(MagentoCommandClassifier.classify('python harness.py magento-deploy run C:/p --env production')['blocked'])
		self.assertFalse(MagentoCommandClassifier.classify('"C:/tools/cygwin/bin/ssh.exe" user@host "cd /html && php bin/magento cache:status"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('"C:/tools/cygwin/bin/ssh.exe" user@host "cd /html && php bin/magento setup:di:compile"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('scp local.php user@host:/html/pub/get.php')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('echo "rm -rf /html/pub/static/*" | "C:/tools/cygwin/bin/ssh.exe" user@host "tr -d \'\\r\' | bash -s"')['blocked'])
		self.assertFalse(MagentoCommandClassifier.classify('git --no-optional-locks status')['blocked'])
		ctx = StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name='run_command', repo_root='.'), tool_args={'CommandLine': 'ssh u@h "composer require ngp/core:1.0.0"'})
		self.assertEqual(1, len(MagentoDeployLockdownCheck().evaluate(ctx)))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
		root = self._tmp_root('t6')
		store, clean_get = self._seed_store(root)
		chk = ForeignVendorPatchCheck()
		good_get = WinAdaptationCatalog.apply_to_text('pub/get.php', clean_get)
		mk = lambda rel, txt: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='code_file', path=(store / rel).as_posix(), tool_name='write_file', repo_root=root.as_posix()), raw_text=txt)
		self.assertEqual((), chk.evaluate(mk('vendor/ngp/core/Plugin/A.php', '<?php')))
		self.assertEqual((), chk.evaluate(mk('vendor/mage2pro/core/lib/A.php', '<?php')))
		self.assertEqual((), chk.evaluate(mk('pub/get.php', good_get)))
		self.assertEqual(1, len(chk.evaluate(mk('pub/get.php', good_get + '$evil = 1;\n'))))
		self.assertEqual(1, len(chk.evaluate(mk('vendor/third/pkg/Block.php', '<?php'))))
		self.assertEqual(1, len(chk.evaluate(mk('patches/csp.patch', '--- a'))))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		# 2026-12-27 "Eliminate sub-100ms test duration spikes in T14/T58/T59": https://github.com/dmitry-ai/harness/issues/1030
		root = self._tmp_root('t7')
		# 2026-12-27 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
		store, clean_get = self._seed_store(root)
		hyg = VendorPatchHygieneCheck()
		mk_st = lambda rel: StageContext(stage=Stage.GIT_STAGED, target=TargetDescriptor(surface='code_file', path=rel, repo_root=store.as_posix()), raw_text=clean_get)
		self.assertEqual((), hyg.evaluate(mk_st('pub/get.php')))
		self.assertEqual(1, len(hyg.evaluate(mk_st('vendor/third/pkg/Block.php'))))
		self.assertEqual((), hyg.evaluate(mk_st('vendor/ngp/core/Plugin/A.php')))
		self.assertEqual((), hyg.evaluate(mk_st('vendor/mage2pro/core/lib/A.php')))
		spec = AspectSpec(id=ForeignVendorPatchCheck.ASPECT_ID, rule_ref='MAGENTO-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), module_path='Df.Apps.Magento.Aspect.ForeignVendorPatchCheck', class_name='ForeignVendorPatchCheck')
		reg = AspectRegistry()
		reg.register(spec)
		tgt = TargetDescriptor(surface='code_file', path=(store / 'vendor/third/pkg/Block.php').as_posix(), tool_name='write_file', repo_root=root.as_posix())
		ctx = StageContext(stage=Stage.PRE_TOOL, target=tgt, raw_text='<?php')
		self.assertEqual(1, len(GateEngine(reg).evaluate(Stage.PRE_TOOL, tgt, ctx)['violations']))
		pol = TurnAspectPolicy(grants={ForeignVendorPatchCheck.ASPECT_ID: frozenset({'any'})})
		self.assertEqual((), GateEngine(reg).evaluate(Stage.PRE_TOOL, tgt, ctx, policy=pol)['violations'])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		src1 = '<?php\nnamespace App\\Svc;\nuse Foo\\{Base, Iface as IF};\nuse function strlen;\n#[AllowDynamicProperties]\nclass Bar extends Base implements IF {\n\tuse HelperTrait;\n\tprivate string $s = "hi";\n\tpublic function q(int|string $a, #[Attr] ?IF $b = null): int|false {\n\t\t// note\n\t\t$sql = <<<SQL\nSELECT 1\nSQL;\n\t\treturn 1;\n\t}\n}\n<?= 1 ?>\n'
		src2 = src1.replace('SELECT 1', 'SELECT 2')
		self.assertFalse(PhpAstAbiExtractor.diff_abi(src1, src2)['abi_changed'])
		self.assertTrue(PhpAstAbiExtractor.diff_abi(src1, src1.replace('use HelperTrait;', 'use OtherTrait;'))['abi_changed'])
		self.assertTrue(PhpAstAbiExtractor.diff_abi(src1, src1.replace('int|false', 'int|null'))['abi_changed'])
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		rows = [{'area': 'frontend', 'code': 'Custom/child', 'parent_id': None, 'theme_id': 1}, {'area': 'frontend', 'code': 'Magento/luma', 'parent_id': None, 'theme_id': 2}]
		cfgs = [{'path': 'design/theme/theme_id', 'scope': 'default', 'scope_id': 0, 'value': '1'}]
		topo = ThemeTopologyResolver.resolve(theme_rows=rows, store_configs=cfgs, theme_xml_map={'frontend:Custom/child': '<theme><parent>Magento/luma</parent></theme>'})
		self.assertEqual(('Custom/child', 'Magento/luma'), topo['areas']['frontend'][0]['chain'])
		self.assertFalse(MagentoCommandClassifier.classify('ssh u@h "git -C /html status && composer show && php -l index.php && find /html/pub -name x"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('ssh u@h "find /html/pub -delete"')['blocked'])
		self.assertTrue(MagentoCommandClassifier.classify('rsync -az a/ u@h:/html/')['blocked'])
# 2026-12-28 "Enforce Magento core patch hygiene": https://github.com/dmitry-ai/harness/issues/1111
_t14_b = T14._tmp_root('t14')
_t14_r, _t14_e = (_t14_b / 'proj', _t14_b / 'ext_store')
T14._seed_store(_t14_r)
_t14_w = _t14_r / '\ua616/data/worktrees/wt1'
for _d in (_t14_w / 'app/etc', _t14_w / 'vendor/third/pkg', _t14_w / 'vendor/ngp/core', _t14_e / 'app/etc', _t14_e / 'vendor/third/pkg'):
	_d.mkdir(parents=True, exist_ok=True)
(_t14_r / '\ua616/paths.json').write_text(json.dumps({'code_repos': [_t14_e.as_posix()], 'paths': {'client_code_dir': _t14_e.as_posix()}, 'version': 1}), encoding='utf-8')
(_t14_e / '.gitignore').write_text('*\n!*/\n!pub/get.php\n! /pub/other.php\n', encoding='utf-8', newline='\n')
project_paths(_t14_r)
T14._T14_FIX = (_t14_r, _t14_e, _t14_w)