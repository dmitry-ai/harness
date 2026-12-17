# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Add serialized Magento build and deploy CLI orchestrator":
# https://github.com/dmitry-ai/harness/issues/781
from __future__ import annotations
from collections.abc import Sequence
from typing import Any
from Df.Harness.Magento.DeployConfig import DeployConfig
import re
_GEN_CLEAN_PATHS = ('var/di', 'var/generation', 'generated/*')
_POSIX_SAFE_RE = re.compile(r'^[A-Za-z0-9_@%+=:,./-]+$')
_STATIC_CLEAN_PATHS = ('pub/static/*', 'var/cache', 'var/page_cache', 'var/view_preprocessed')
class DeployPlanBuilder:
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.deploy()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_05_plan_builder_generates_upgrade_md_remote_script_and_cygwin_ssh_argv()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_09_remediation_f1_f6_f7_quoting_setup_upgrade_and_nested_git_root()`
	def __init__(self, config: DeployConfig) -> None:
		self.__cfg = config
	# @used-by :meth:`DeployPlanBuilder.build_local()`
	def __composer_local_steps(self, composer_mode: str, modules: Sequence[tuple[str, str]]) -> list[dict[str, Any]]:
		base = [str(self.__cfg.php_exe), str(self.__cfg.composer_phar)]
		extra = list(self.__cfg.composer_extra_args)
		steps: list[dict[str, Any]] = []
		if 'reinstall' == composer_mode:
			for pkg, ver in modules:
				steps.append({'name': f'composer_remove:{pkg}', 'kind': 'command', 'argv': [*base, 'remove', pkg, '--no-interaction', *extra]})
				steps.append({'name': f'composer_require:{pkg}', 'kind': 'command', 'argv': [*base, 'require', f'{pkg}:{ver}', '--no-interaction', *extra]})
		elif 'update' == composer_mode and modules:
			steps.append({'name': 'composer_update', 'kind': 'command', 'argv': [*base, 'update', *(p for p, _ in modules), '--no-interaction', *extra]})
		elif 'install' == composer_mode:
			steps.append({'name': 'composer_install', 'kind': 'command', 'argv': [*base, 'install', '--no-interaction', *extra]})
		return steps
	# @used-by :meth:`DeployPlanBuilder.build_remote()`
	def __composer_remote_lines(self, composer_mode: str, modules: Sequence[tuple[str, str]]) -> list[str]:
		extra = [self.__posix_quote(a) for a in self.__cfg.composer_extra_args]
		tail = (' ' + ' '.join(extra)) if extra else ''
		lines: list[str] = []
		if 'reinstall' == composer_mode:
			for pkg, ver in modules:
				lines.append(f'composer remove {self.__posix_quote(pkg)} --no-interaction{tail}')
				lines.append(f'composer require {self.__posix_quote(f"{pkg}:{ver}")} --no-interaction{tail}')
		elif 'update' == composer_mode and modules:
			pkgs = ' '.join((self.__posix_quote(p) for p, _ in modules))
			lines.append(f'composer update {pkgs} --no-interaction{tail}')
		elif 'install' == composer_mode:
			lines.append(f'composer install --no-interaction{tail}')
		return lines
	# @used-by :meth:`DeployPlanBuilder.__local_static_steps()`
	# @used-by :meth:`DeployPlanBuilder.__remote_static_lines()`
	def __filter_themes(self, areas: Sequence[str]) -> list[tuple[str, str]]:
		wanted = {DeployConfig.parse_area(a) for a in areas if str(a).strip()}
		return [pair for pair in self.__cfg.themes if (not wanted) or pair[0] in wanted]
	# @used-by :meth:`DeployPlanBuilder.build_local()`
	def __local_static_steps(self, areas: Sequence[str], skip_static: bool, cache_flush: bool) -> list[dict[str, Any]]:
		php_m = [str(self.__cfg.php_exe), 'bin/magento']
		steps: list[dict[str, Any]] = []
		if not skip_static:
			steps.append({'name': 'clean_static', 'kind': 'clean', 'paths': list(_STATIC_CLEAN_PATHS)})
			for area, theme in self.__filter_themes(areas):
				steps.append({'name': f'static_deploy:{area}:{theme}', 'kind': 'command', 'argv': [*php_m, 'setup:static-content:deploy', '--area', area, '--force', '--theme', theme, *self.__cfg.locales]})
			steps.append({'name': 'cache_finalize', 'kind': 'command', 'argv': [*php_m, 'cache:flush' if cache_flush else 'cache:clean']})
		return steps
	# @used-by :meth:`DeployPlanBuilder.build_local()`
	def __local_upgrade_steps(self, mode: str, setup_upgrade: bool, keep_generated: bool, di_compile: bool) -> list[dict[str, Any]]:
		php_m = [str(self.__cfg.php_exe), 'bin/magento']
		steps: list[dict[str, Any]] = []
		if mode in ('full', 'upgrade') or setup_upgrade or di_compile:
			steps.append({'name': 'clean_generated', 'kind': 'clean', 'paths': list(_GEN_CLEAN_PATHS)})
			if 'upgrade' == mode or setup_upgrade:
				up_argv = [*php_m, 'setup:upgrade', '--keep-generated'] if keep_generated else [*php_m, 'setup:upgrade']
				steps.append({'name': 'setup_upgrade', 'kind': 'command', 'argv': up_argv})
				steps.append({'name': 'cache_enable', 'kind': 'command', 'argv': [*php_m, 'cache:enable']})
			if di_compile:
				steps.append({'name': 'di_compile', 'kind': 'command', 'argv': [*php_m, 'setup:di:compile']})
			steps.append({'name': 'cache_clean_pre_static', 'kind': 'command', 'argv': [*php_m, 'cache:clean']})
		return steps
	# @used-by :meth:`DeployPlanBuilder.__composer_remote_lines()`
	# @used-by :meth:`DeployPlanBuilder.__quote_remote_dir()`
	# @used-by :meth:`DeployPlanBuilder.__remote_pre_open_lines()`
	# @used-by :meth:`DeployPlanBuilder.__remote_script_argv()`
	# @used-by :meth:`DeployPlanBuilder.__remote_static_lines()`
	@staticmethod
	def __posix_quote(raw: str) -> str:
		text = str(raw)
		if not text:
			r = "''"
		elif None is not _POSIX_SAFE_RE.fullmatch(text):
			r = text
		else:
			r = "'" + text.replace("'", "'\"'\"'") + "'"
		return r
	# @used-by :meth:`DeployPlanBuilder.__remote_script_argv()`
	# @used-by :meth:`DeployPlanBuilder.build_remote()`
	@classmethod
	def __quote_remote_dir(cls, raw_dir: str) -> str:
		text = str(raw_dir or '').strip()
		if '~' == text:
			r = '"$HOME"'
		elif text.startswith('~/'):
			r = f'"$HOME"/{cls.__posix_quote(text[2:])}'
		else:
			r = cls.__posix_quote(text)
		return r
	# @used-by :meth:`DeployPlanBuilder.build_remote()`
	def __remote_pre_open_lines(self) -> list[str]:
		ver_php = self.__posix_quote('$v = file_get_contents("pub/static/deployed_version.txt"); if (false === $v || !preg_match("/^[0-9]+$/D", $v)) { fwrite(STDERR, "Invalid deployed_version.txt format\\n"); exit(1); }')
		lines = [f'if [ -f pub/static/deployed_version.txt ]; then php -r {ver_php}; fi', "php -r 'require \"vendor/autoload.php\";'"]
		for rel in self.__cfg.required_static_files:
			q_rel = self.__posix_quote(rel)
			q_err = self.__posix_quote(f'ERROR: Missing required static artifact: {rel}')
			lines.append(f'[ -s {q_rel} ] || {{ echo {q_err} >&2; exit 1; }}')
		return lines
	# @used-by :meth:`DeployPlanBuilder.build_remote()`
	def __remote_script_argv(self, mode: str, composer_mode: str, modules: Sequence[tuple[str, str]], areas: Sequence[str]) -> list[str]:
		q_script = self.__quote_remote_dir(self.__cfg.remote_script)
		argv = [str(self.__cfg.ssh_exe), *self.__cfg.ssh_options, self.__cfg.remote_target, q_script, '--mode', self.__posix_quote(mode), '--composer-mode', self.__posix_quote(composer_mode)]
		for pkg, ver in modules:
			argv.extend(('--module', self.__posix_quote(f'{pkg}:{ver}')))
		for area in areas:
			argv.extend(('--area', self.__posix_quote(DeployConfig.parse_area(area))))
		return argv
	# @used-by :meth:`DeployPlanBuilder.build_remote()`
	def __remote_static_lines(self, areas: Sequence[str], cache_flush: bool) -> list[str]:
		loc_str = ' '.join((self.__posix_quote(loc) for loc in self.__cfg.locales))
		lines = ['rm -rf pub/static/* var/cache var/page_cache var/view_preprocessed']
		for area, theme in self.__filter_themes(areas):
			lines.append(f'php bin/magento setup:static-content:deploy --area {self.__posix_quote(area)} --force --theme {self.__posix_quote(theme)} {loc_str}')
		lines.append('php bin/magento cache:flush' if cache_flush else 'php bin/magento cache:clean')
		return lines
	# @used-by :meth:`DeployPlanBuilder.build_remote()`
	@staticmethod
	def __remote_upgrade_lines(mode: str, setup_upgrade: bool, keep_generated: bool) -> list[str]:
		lines: list[str] = []
		if mode in ('full', 'upgrade') or setup_upgrade:
			lines.append('rm -rf var/di var/generation generated/*')
			if 'upgrade' == mode or setup_upgrade:
				up_flag = ' --keep-generated' if keep_generated else ''
				lines.append(f'php bin/magento setup:upgrade{up_flag}')
				lines.append('php bin/magento cache:enable')
			lines.extend(('php bin/magento setup:di:compile', 'php bin/magento cache:clean'))
		return lines
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.deploy()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
	def build_local(self, *, mode: str='auto', modules: Sequence[tuple[str, str]]=(), composer_mode: str='auto', areas: Sequence[str]=(), setup_upgrade: bool=False, keep_generated: bool=False, di_compile: bool=False, skip_static: bool=False, cache_flush: bool=False) -> dict[str, Any]:
		eff_mode, eff_comp = self.resolve_effective_modes('local', mode, composer_mode, modules, setup_upgrade=setup_upgrade)
		steps = [*self.__composer_local_steps(eff_comp, modules), *self.__local_upgrade_steps(eff_mode, setup_upgrade, keep_generated, di_compile), *self.__local_static_steps(areas, skip_static, cache_flush)]
		return {'composer_mode': eff_comp, 'cwd': self.__cfg.magento_root.as_posix(), 'env': 'local', 'mode': eff_mode, 'modules': [f'{p}:{v}' for p, v in modules], 'steps': steps}
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.deploy()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_05_plan_builder_generates_upgrade_md_remote_script_and_cygwin_ssh_argv()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
	# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_09_remediation_f1_f6_f7_quoting_setup_upgrade_and_nested_git_root()`
	def build_remote(self, *, mode: str='auto', modules: Sequence[tuple[str, str]]=(), composer_mode: str='auto', areas: Sequence[str]=(), setup_upgrade: bool=False, keep_generated: bool=False, skip_static: bool=False, cache_flush: bool=False) -> dict[str, Any]:
		eff_mode, eff_comp = self.resolve_effective_modes('remote', mode, composer_mode, modules, setup_upgrade=setup_upgrade)
		if self.__cfg.remote_script:
			ssh_argv, script = (self.__remote_script_argv(eff_mode, eff_comp, modules, areas), '')
		else:
			ssh_argv = [str(self.__cfg.ssh_exe), *self.__cfg.ssh_options, self.__cfg.remote_target, 'bash', '-s']
			head = ['if [ -r "$HOME/.profile" ]; then . "$HOME/.profile"; fi', 'set -euo pipefail', f'cd {self.__quote_remote_dir(self.__cfg.remote_dir)}', 'mkdir -p var/locks', f'if command -v flock >/dev/null 2>&1; then exec 9>var/locks/magento-deploy.lock; flock -w {self.__cfg.lock_wait_seconds} 9 || {{ echo "ERROR: Remote deploy lock busy" >&2; exit 75; }}; fi', 'php bin/magento maintenance:enable']
			body = [*self.__composer_remote_lines(eff_comp, modules), *self.__remote_upgrade_lines(eff_mode, setup_upgrade, keep_generated), *(self.__remote_static_lines(areas, cache_flush) if not skip_static else ()), *self.__remote_pre_open_lines(), 'php bin/magento maintenance:disable']
			script = '\n'.join((*head, *body)) + '\n'
		return {'composer_mode': eff_comp, 'env': 'remote', 'mode': eff_mode, 'modules': [f'{p}:{v}' for p, v in modules], 'remote_dir': self.__cfg.remote_dir, 'remote_script': script, 'remote_target': self.__cfg.remote_target, 'ssh_argv': ssh_argv}
	# @used-by :meth:`DeployPlanBuilder.build_local()`
	# @used-by :meth:`DeployPlanBuilder.build_remote()`
	# @used-by :meth:`Df.Harness.Magento.DeployOrchestrator.DeployOrchestrator.deploy()`
	@staticmethod
	def resolve_effective_modes(env_name: str, mode: str, composer_mode: str, modules: Sequence[tuple[str, str]], *, setup_upgrade: bool=False) -> tuple[str, str]:
		eff_comp = ('reinstall' if modules else 'none') if 'auto' == composer_mode else composer_mode
		if 'auto' != mode:
			eff_mode = mode
		elif modules or 'none' != eff_comp or setup_upgrade:
			eff_mode = 'upgrade'
		else:
			eff_mode = 'full' if 'remote' == env_name else 'static'
		return (eff_mode, eff_comp)
