# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Config.ProjectionPublisher import ProjectionPublisher
# 2026-12-27
# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
# https://github.com/dmitry-ai/harness/issues/1152
from Df.Harness.Config.WorkspaceManifestSyncer import WorkspaceManifestSyncer
from Df.Harness.lib.config_blocks import dfh_digest, dfh_extract_managed_block, dfh_is_linked_path
from Df.Harness.lib.config_codex import dfh_loader, dfh_native_config, dfh_primary_settings, dfh_project_rule_paths
from Df.Harness.lib.path_resolve import dfh_project_paths, dfh_var_value
import os
import tomllib
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class NativeBuilder:
	# @used-by :func:`agent_tools.configuration.build_native()`
	# @used-by tests/1–20/8.py::T8::t10
	# @used-by tests/1–20/8.py::T8::t11
	# @used-by tests/41–60/58.py::T58::_run_builder
	# @used-by tests/41–60/58.py::T58::t7
	# @used-by tests/41–60/58.py::T58::t8
	def __init__(self, root: str | Path | None=None, primary: str | Path | None=None, *, check: bool=False, settings_fn: Any=None) -> None:
		self.__root_arg = root
		self.__primary = primary
		self.__check = check
		self.__settings_fn = settings_fn
	# @used-by :meth:`NativeBuilder.run()`
	def __build_codex_disabled(self, root: Path, primary: Path, source_hash: str, *, opencode: bool=False) -> dict:
		from Df.Harness.lib.native_ag_plan import dfh_legacy_project_projection_paths, dfh_shared_native_outputs
		from Df.Harness.lib.native_codex_plan import dfh_build_shared_native
		try:
			# 2026-12-28
			# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
			# https://github.com/dmitry-ai/harness/issues/1157
			instructions, outputs = self.__prepare_opencode_outputs(root, primary) if opencode else ('', {})
			publication = {'disown': list(dfh_shared_native_outputs(primary, settings_fn=self.__settings_fn)), 'retire': [root / 'CODEX.md', *dfh_legacy_project_projection_paths(root, primary, settings_fn=self.__settings_fn)]}
			preflight = ProjectionPublisher(root, outputs, preflight=True, **publication).run() if outputs and (not self.__check) else None
			if None is not preflight and (not preflight['valid']):
				r: dict[str, Any] = preflight
			else:
				shared = dfh_build_shared_native(primary, check=self.__check, settings_fn=self.__settings_fn)
				r = {'issues': [], 'valid': False, 'written': []} if not shared['valid'] and (not self.__check) else ProjectionPublisher(root, outputs, check=self.__check, **{**publication, 'disown': [*publication['disown'], *shared['removed']]}).run()
				r.update(issues=[*shared['issues'], *r['issues']], removed=[*shared['removed'], *r.get('removed', [])], shared=shared, valid=r['valid'] and shared['valid'], written=[*shared['written'], *r['written']])
			r.update(canonical_runtime=str(primary / 'runtime.json'), policy_bytes=len(instructions.encode('utf-8')), source_sha256=source_hash)
		except ValueError as exc:
			r = {'issues': [{'file': str(root), 'message': str(exc)}], 'valid': False, 'written': []}
		return r
	# @used-by :meth:`NativeBuilder.run()`
	def __build_codex_enabled(self, root: Path, primary: Path, source_hash: str) -> dict:
		from Df.Harness.lib.native_ag_plan import dfh_legacy_project_projection_paths, dfh_shared_native_outputs
		from Df.Harness.lib.native_codex_plan import dfh_build_shared_native
		try:
			# 2026-12-27
			# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
			# https://github.com/dmitry-ai/harness/issues/1152
			instructions, outputs = self.__prepare_codex_outputs(root, primary)
			path, text, merge = dfh_native_config(root, instructions)
			outputs[path] = text
			publication = {'disown': list(dfh_shared_native_outputs(primary, settings_fn=self.__settings_fn)), 'merge': merge, 'retire': [root / 'CODEX.md', *dfh_legacy_project_projection_paths(root, primary, settings_fn=self.__settings_fn)]}
			preflight = ProjectionPublisher(root, outputs, preflight=True, **publication).run() if not self.__check else None
			if None is not preflight and (not preflight['valid']):
				r = preflight
			else:
				shared = dfh_build_shared_native(primary, check=self.__check, settings_fn=self.__settings_fn)
				r = {'issues': [], 'valid': False, 'written': []} if not shared['valid'] and (not self.__check) else ProjectionPublisher(root, outputs, check=self.__check, **{**publication, 'disown': [*publication['disown'], *shared['removed']]}).run()
				r.update(issues=[*shared['issues'], *r['issues']], removed=[*shared['removed'], *r.get('removed', [])], shared=shared, valid=r['valid'] and shared['valid'], written=[*shared['written'], *r['written']])
			r.update(canonical_runtime=str(primary / 'runtime.json'), policy_bytes=len(instructions.encode('utf-8')), source_sha256=source_hash)
		except ValueError as exc:
			r = {'issues': [{'file': str(root / '.codex/config.toml'), 'message': str(exc)}], 'valid': False, 'written': []}
		return r
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :meth:`NativeBuilder.run()`
	@staticmethod
	def __merge_manifest_result(res: dict[str, Any], manifests: dict[str, Any]) -> dict[str, Any]:
		res.update(issues=[*manifests['issues'], *res['issues']], manifests=manifests, valid=bool(res['valid']) and bool(manifests['valid']), written=[*manifests['written'], *res['written']])
		return res
	# 2026-12-28
	# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1157
	# @used-by :meth:`NativeBuilder.run()`
	@staticmethod
	def __platform_enabled(plats: dict[str, Any], name: str) -> bool:
		cfg = plats.get(name)
		return isinstance(cfg, dict) and bool(cfg.get('enabled', True))
	# @used-by :meth:`NativeBuilder.__build_codex_enabled()`
	@staticmethod
	def __prepare_codex_outputs(root: Path, primary: Path) -> tuple[str, dict]:
		pp = dfh_project_paths(root, exact_root=True)
		native = pp.codex_config_toml
		current = tomllib.loads(native.read_bytes().decode('utf-8')).get('developer_instructions', '') if native.exists() else ''
		old_block = dfh_extract_managed_block(current)
		restore_global = 'policy-instructions' in old_block if old_block else not bool(current.strip())
		agents_dir = pp.agents_config_dir if pp.agents_config_dir.resolve() != primary else root / '.agents'
		# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
		local_rules = dfh_project_rule_paths(root, primary) if (agents_dir / 'rules').is_dir() or bool(AppRegistry.active_app_ids(root)) else ()
		instructions = dfh_loader(primary, local_rules, restore_global=restore_global)
		guidance = f'# Codex: Upwork\n\n<!-- Generated from {primary.as_posix()}; run harness.py build-native to update. -->\n\n' + instructions + '\n'
		return (instructions, {root / 'AGENTS.md': guidance})
	# 2026-12-28
	# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1157
	# @used-by :meth:`NativeBuilder.__build_codex_disabled()`
	@staticmethod
	def __prepare_opencode_outputs(root: Path, primary: Path) -> tuple[str, dict]:
		from Df.Harness.Gate.RulesManifest import RulesManifest
		pp = dfh_project_paths(root, exact_root=True)
		agents_dir = pp.agents_config_dir if pp.agents_config_dir.resolve() != primary else root / '.agents'
		local_rules = dfh_project_rule_paths(root, primary) if (agents_dir / 'rules').is_dir() or (agents_dir / 'rules.json').is_file() or bool(AppRegistry.active_app_ids(root)) else ()
		instructions = RulesManifest.render_opencode_loader(primary, local_rules)
		guidance = f'# Harness: OpenCode\n\n<!-- Generated from {primary.as_posix()}; run harness.py build-native to update. -->\n\n' + instructions + '\n'
		return (instructions, {root / 'AGENTS.md': guidance})
	# 2026-12-27
	# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
	# https://github.com/dmitry-ai/harness/issues/1152
	# @used-by :meth:`NativeBuilder.run()`
	def __sync_workspace_manifests(self, root: Path, primary: Path) -> dict[str, Any]:
		resolved_root = root.resolve()
		pp = dfh_project_paths(resolved_root, exact_root=True)
		agents = root / '.agents' if (not dfh_is_linked_path(pp.agents_config_dir)) and pp.agents_config_dir.resolve() == primary else Path(os.path.abspath(pp.agents_config_dir))
		if (not agents.is_dir()) and (not dfh_is_linked_path(agents)) and (not dfh_is_linked_path(root)) and (not AppRegistry.active_app_ids(resolved_root)):
			r: dict[str, Any] = {'issues': [], 'valid': True, 'written': []}
		else:
			r = WorkspaceManifestSyncer(root, primary, agents_dir=agents, check=self.__check).sync()
		return r
	# @used-by :func:`agent_tools.configuration.build_native()`
	# @used-by tests/1–20/8.py::T8::t10
	# @used-by tests/1–20/8.py::T8::t11
	# @used-by tests/41–60/58.py::T58::_run_builder
	# @used-by tests/41–60/58.py::T58::t7
	# @used-by tests/41–60/58.py::T58::t8
	def run(self) -> dict:
		primary = Path(dfh_var_value('HARNESS_CODE') if None is self.__primary else self.__primary).resolve()
		config = dfh_primary_settings(primary, settings_fn=self.__settings_fn)
		plats = config.get('platforms') or {}
		raw_root = Path(os.path.abspath(self.__root_arg or config['workspace_root']))
		root = raw_root.resolve()
		platform_docs = [p for plat in plats for p in (primary / f'platforms/{plat}.md',) if p.is_file()]
		# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
		source_paths = [primary / 'runtime.json', *sorted((primary / 'rules').glob('*.md')), *platform_docs, *(p for p in (primary / 'agents/worker.md',) if p.is_file()), *sorted((primary / 'skills').glob('*/SKILL.md')), *AppRegistry.rule_files_for_root(root, primary)]
		source_hash = dfh_digest(b''.join((p.read_bytes() for p in source_paths)))
		# 2026-12-27
		# "Extract WorkspaceManifestSyncer to unify workspace manifest sync across ProjectConfigurator and NativeBuilder":
		# https://github.com/dmitry-ai/harness/issues/1152
		manifests = self.__sync_workspace_manifests(raw_root, primary)
		if (not manifests['valid']) and (not self.__check):
			r = {'canonical_runtime': str(primary / 'runtime.json'), 'issues': list(manifests['issues']), 'manifests': manifests, 'policy_bytes': 0, 'removed': [], 'source_sha256': source_hash, 'valid': False, 'written': list(manifests['written'])}
		else:
			# 2026-12-28
			# "Project Codex-free OpenCode workspace AGENTS.md adapter in NativeBuilder":
			# https://github.com/dmitry-ai/harness/issues/1157
			res = self.__build_codex_enabled(root, primary, source_hash) if self.__platform_enabled(plats, 'codex') else self.__build_codex_disabled(root, primary, source_hash, opencode=self.__platform_enabled(plats, 'opencode'))
			r = self.__merge_manifest_result(res, manifests)
		return r
