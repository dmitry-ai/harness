# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
from Df.Core.Codec.FileUriCodec import FileUriCodec
# 2026-12-27
# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
# https://github.com/dmitry-ai/harness/issues/1104
from Df.Harness.App.AppManifestCatalog import AppManifestCatalog
import importlib
import json
import os
import sys
import tempfile
import time
class AppRegistry:
	__BOUNDARY_CACHE: dict[str, Path] = {}
	__PATH_ARG_KEYS = ('Path', 'TargetFile', 'AbsolutePath', 'path', 'Cwd', 'DirectoryPath', 'workdir')
	__PROJECT_APPS_CACHE: dict[str, tuple[int, tuple[int, int], tuple[str, ...]]] = {}
	__STAT_TTL_NS = 25_000_000
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.rule_dirs_for_root()`
	# @used-by :meth:`AppRegistry.skill_dirs_for_root()`
	@classmethod
	def __app_subdirs(cls, root: Path | str | None, key: str, default: str, primary: Path | str | None) -> tuple[Path, ...]:
		app_ids = cls.active_app_ids(root)
		out: list[Path] = []
		if app_ids:
			aroot = cls.apps_root(primary)
			for aid in app_ids:
				# 2026-12-27
				# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
				# https://github.com/dmitry-ai/harness/issues/1104
				cdir = AppManifestCatalog.confined_app_subdir(aroot, aid, str(AppManifestCatalog.load_manifest(aroot, aid).get(key) or default).strip())
				if None is not cdir:
					out.append(cdir)
		return tuple(out)
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.__needs_repo_owner_scan()`
	# @used-by :meth:`AppRegistry.__walk_workspace_boundary()`
	@staticmethod
	def __bounded_ancestors(cur: Path) -> list[Path]:
		tmp_root = Path(tempfile.gettempdir()).resolve()
		try:
			res_cur = cur.resolve()
			in_tmp = res_cur.is_relative_to(tmp_root)
		except (OSError, ValueError):
			res_cur, in_tmp = (cur, False)
		out: list[Path] = []
		for anc in (res_cur, *res_cur.parents):
			if in_tmp and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			out.append(anc)
		return out
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.__extract_payload_paths()`
	@staticmethod
	def __decode_raw(raw: str, base_cwd: Path | None=None) -> Path:
		s = raw.strip()
		tp = Path(FileUriCodec.decode_file_uri(s) if s.lower().startswith('file://') else s)
		return (base_cwd / tp) if None is not base_cwd and (not tp.is_absolute()) else tp
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.active_app_ids_for_payload()`
	@classmethod
	def __extract_payload_paths(cls, payload: Mapping[str, Any] | None) -> tuple[Path, ...]:
		if not isinstance(payload, Mapping):
			r: tuple[Path, ...] = ()
		else:
			cwd_raw = str(payload.get('cwd') or '').strip()
			cwd_p = cls.__decode_raw(cwd_raw) if cwd_raw else None
			ws = payload.get('workspacePaths')
			tc = payload.get('toolCall')
			args = tc.get('args') if isinstance(tc, Mapping) and isinstance(tc.get('args'), Mapping) else {}
			cands = [cwd_p] if None is not cwd_p else []
			if isinstance(ws, list):
				cands.extend((cls.__decode_raw(w) for w in ws if isinstance(w, str) and w.strip()))
			cands.extend((cls.__decode_raw(v, cwd_p) for k in cls.__PATH_ARG_KEYS if (v := str(args.get(k) or '').strip())))
			r = tuple(cands)
		return r
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.__resolve_direct_apps()`
	@classmethod
	def __find_workspace_boundary(cls, abs_key: str, visited_miss: set[str] | None=None) -> Path | None:
		cached = cls.__BOUNDARY_CACHE.get(abs_key)
		if None is not cached:
			r: Path | None = cached
		else:
			p = Path(abs_key)
			r = cls.__walk_workspace_boundary(p if p.is_dir() else p.parent, visited_miss)
			if None is not r:
				cls.__BOUNDARY_CACHE[abs_key] = r
		return r
	# @used-by :meth:`AppRegistry.__walk_workspace_boundary()`
	@staticmethod
	def __is_inside_agent_worktree(anc: Path) -> bool:
		parts = anc.parts
		return any((('\ua616', 'data', 'worktrees') == (parts[i], parts[i + 1].lower(), parts[i + 2].lower()) for i in range(len(parts) - 3)))
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.__resolve_repo_apps_and_root()`
	@classmethod
	def __needs_repo_owner_scan(cls, repo: Path | str) -> bool:
		if getattr(sys.modules.get('Df.Harness.lib.path_state'), 'OVERLAY_REVERSE_MAP', None):
			r = True
		else:
			p, r = (Path(repo), False)
			for anc in cls.__bounded_ancestors(p if p.is_dir() else p.parent):
				git_p = anc / '.git'
				if git_p.is_file():
					r = True
					break
				if git_p.is_dir():
					break
		return r
	# @used-by :meth:`AppRegistry.__resolve_direct_apps()`
	@classmethod
	def __parse_apps_from_boundary(cls, abs_key: str, boundary: Path) -> tuple[tuple[str, ...], Path | None, bool]:
		b_str = str(boundary)
		apps, ok = cls.__stat_apps_file(os.path.join(b_str, '\ua616', 'project.json'))
		if ok:
			r: tuple[tuple[str, ...], Path | None, bool] = (apps, boundary, True)
		else:
			apps2, ok2 = cls.__stat_apps_file(os.path.join(b_str, '_', '\ua616', 'project.json'))
			if ok2 or os.path.isdir(b_str):
				r = (apps2, boundary, True)
			else:
				cls.__BOUNDARY_CACHE.pop(abs_key, None)
				r = ((), None, False)
		return r
	# @used-by :meth:`AppRegistry.__stat_apps_file()`
	@classmethod
	def __read_apps_tuple(cls, p_str: str, sig: tuple[int, int], now_ns: int) -> tuple[str, ...]:
		try:
			doc = json.loads(Path(p_str).read_text(encoding='utf-8'))
			raw = doc.get('apps') if isinstance(doc, Mapping) else None
			# 2026-12-27
			# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
			# https://github.com/dmitry-ai/harness/issues/1104
			r = tuple(dict.fromkeys((s.strip() for s in raw if AppManifestCatalog.is_valid_app_id(s)))) if isinstance(raw, list) else ()
			cls.__PROJECT_APPS_CACHE[p_str] = (now_ns, sig, r)
		except (OSError, ValueError):
			r = ()
		return r
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.__resolve_repo_apps_and_root()`
	# @used-by :meth:`AppRegistry.active_app_ids()`
	@classmethod
	def __resolve_direct_apps(cls, root: Path | str | None, visited_miss: set[str] | None=None) -> tuple[tuple[str, ...], Path | None, bool]:
		r: tuple[tuple[str, ...], Path | None, bool] = ((), None, False)
		if None is not root and str(root).strip():
			abs_key = str(root) if isinstance(root, Path) and root.is_absolute() else os.path.abspath(str(root))
			boundary = cls.__find_workspace_boundary(abs_key, visited_miss)
			if None is not boundary:
				r = cls.__parse_apps_from_boundary(abs_key, boundary)
		return r
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.active_app_ids_for_repo()`
	# @used-by :meth:`AppRegistry.resolve_apps_and_root_for_paths()`
	@classmethod
	def __resolve_repo_apps_and_root(cls, repo: Path | str | None, visited_miss: set[str] | None=None) -> tuple[tuple[str, ...], Path | None, bool]:
		direct, boundary, hit_boundary = cls.__resolve_direct_apps(repo, visited_miss)
		if direct or hit_boundary or None is repo or (not str(repo).strip()) or (not cls.__needs_repo_owner_scan(repo)):
			r: tuple[tuple[str, ...], Path | None, bool] = (direct, boundary, hit_boundary)
		else:
			from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
			owner = RepoOwnerResolver.resolve_repo_owner(repo, allow_registry_scan=False, standalone_fallback=False)
			apps = cls.active_app_ids(owner) if None is not owner else ()
			r = (apps, owner, None is not owner)
		return r
	# @used-by :meth:`AppRegistry.__parse_apps_from_boundary()`
	@classmethod
	def __stat_apps_file(cls, p_str: str) -> tuple[tuple[str, ...], bool]:
		now_ns = time.monotonic_ns()
		cached = cls.__PROJECT_APPS_CACHE.get(p_str)
		if None is not cached and cls.__STAT_TTL_NS > (now_ns - cached[0]):
			r: tuple[tuple[str, ...], bool] = (cached[2], True)
		else:
			try:
				st = os.stat(p_str)
			except OSError:
				cls.__PROJECT_APPS_CACHE.pop(p_str, None)
				r = ((), False)
			else:
				sig = (st.st_mtime_ns, st.st_size)
				if None is not cached and sig == cached[1]:
					cls.__PROJECT_APPS_CACHE[p_str] = (now_ns, sig, cached[2])
					r = (cached[2], True)
				else:
					r = (cls.__read_apps_tuple(p_str, sig, now_ns), True)
		return r
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.__find_workspace_boundary()`
	@classmethod
	def __walk_workspace_boundary(cls, cur: Path, visited_miss: set[str] | None=None) -> Path | None:
		r, walked = (None, [])
		for anc in cls.__bounded_ancestors(cur):
			akey = os.path.normcase(str(anc))
			if None is not visited_miss and akey in visited_miss:
				break
			walked.append(akey)
			if '\ua616' == anc.name or cls.__is_inside_agent_worktree(anc):
				continue
			if (anc / '\ua616/project.json').is_file() or (anc / '_/\ua616/project.json').is_file() or (anc / '\ua616').is_dir() or (anc / '_/\ua616').is_dir() or (anc / '.agents').is_dir():
				r = anc
				break
		if None is r and None is not visited_miss:
			visited_miss.update(walked)
		return r
	# @used-by :meth:`AppRegistry.__app_subdirs()`
	# @used-by :meth:`AppRegistry.__resolve_repo_apps_and_root()`
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__prepare_codex_outputs()`
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__prepare_opencode_outputs()`
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__sync_workspace_manifests()`
	@classmethod
	def active_app_ids(cls, root: Path | str | None) -> tuple[str, ...]:
		return cls.__resolve_direct_apps(root)[0]
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by unused
	@classmethod
	def active_app_ids_for_payload(cls, payload: Mapping[str, Any] | None) -> tuple[str, ...]:
		return cls.resolve_apps_and_root_for_paths(cls.__extract_payload_paths(payload))[0]
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.deploy_rule_files_for_root()`
	# @used-by :meth:`AppRegistry.find_aspect_spec()`
	# @used-by :meth:`AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__staged_registry()`
	@classmethod
	def active_app_ids_for_repo(cls, repo: Path | str | None) -> tuple[str, ...]:
		return cls.__resolve_repo_apps_and_root(repo)[0]
	# @used-by :meth:`AppRegistry.__app_subdirs()`
	# @used-by :meth:`AppRegistry.aspect_specs_for_apps()`
	# @used-by :meth:`AppRegistry.deploy_rule_files_for_root()`
	# @used-by :meth:`AppRegistry.deploy_rules_for_subcommand()`
	# @used-by :meth:`AppRegistry.deploy_subcommands()`
	# @used-by :meth:`AppRegistry.find_aspect_spec()`
	# @used-by :meth:`AppRegistry.load_symbol()`
	# @used-by :meth:`Df.Harness.Config.WorkspaceManifestSyncer.WorkspaceManifestSyncer.sync()`
	# @used-by tests/201–220/203.py::T203::t1
	@classmethod
	def apps_root(cls, primary: Path | str | None=None) -> Path:
		if None is not primary:
			r = Path(primary).resolve() / 'apps'
		else:
			local_apps = Path(__file__).resolve().parents[4] / 'apps'
			if local_apps.is_dir():
				r = local_apps
			else:
				from Df.Harness.lib.path_resolve import dfh_var_value
				r = Path(dfh_var_value('HARNESS_CODE')).resolve() / 'apps'
		return r
	# @used-by :meth:`AppRegistry.find_aspect_spec()`
	# @used-by :meth:`AppRegistry.merged_registry_for_root()`
	# @used-by :meth:`AppRegistry.sub_registry_for_apps()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__staged_registry()`
	# @used-by tests/161–180/169.py::T169::_seed
	# @used-by tests/161–180/169.py::T169::t5
	# @used-by tests/161–180/170.py::T170::_seed
	# @used-by tests/161–180/170.py::T170::t4
	# @used-by tests/181–200/185.py::T185::_seed
	# @used-by tests/181–200/185.py::T185::t4
	# @used-by tests/1–20/14.py::T14::t19
	# @used-by tests/1–20/16.py::T16::t5
	# @used-by tests/21–40/36.py::T36::t5
	# @used-by tests/41–60/41.py::T41::t1
	# @used-by tests/41–60/57.py::T57::t1
	# @used-by tests/81–100/91.py::T91::t1
	@classmethod
	def aspect_specs_for_apps(cls, app_ids: Sequence[str], *, primary: Path | str | None=None) -> tuple[Any, ...]:
		aroot = cls.apps_root(primary)
		# 2026-12-27
		# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
		# https://github.com/dmitry-ai/harness/issues/1104
		return tuple((AppManifestCatalog.build_aspect_spec(item) for aid in dict.fromkeys(app_ids) for item in (AppManifestCatalog.load_manifest(aroot, aid).get('aspects') or ()) if isinstance(item, Mapping)))
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__required_for_writes()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__app_code_rule_entries()`
	# @used-by tests/41–60/41.py::T41::t11
	@classmethod
	def deploy_rule_files_for_root(cls, root: Path | str | None, primary: Path | str | None=None) -> tuple[Path, ...]:
		app_ids = cls.active_app_ids_for_repo(root)
		return AppManifestCatalog.deploy_rule_files(cls.apps_root(primary), app_ids) if app_ids else ()
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__deploy_rules_for_cmd()`
	# @used-by tests/41–60/41.py::T41::t11
	@classmethod
	def deploy_rules_for_subcommand(cls, subcommand: str, *, primary: Path | str | None=None, app_ids: Sequence[str] | None=None) -> tuple[Path, ...]:
		return AppManifestCatalog.deploy_rules_for_subcommand(cls.apps_root(primary), subcommand, app_ids=app_ids)
	# 2026-12-27
	# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
	# https://github.com/dmitry-ai/harness/issues/1104
	# @used-by tests/41–60/41.py::T41::t11
	@classmethod
	def deploy_subcommands(cls, *, primary: Path | str | None=None, app_ids: Sequence[str] | None=None) -> frozenset[str]:
		return AppManifestCatalog.deploy_subcommands(cls.apps_root(primary), app_ids=app_ids)
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.allows_aspect_for_turn()`
	# @used-by tests/161–180/166.py
	# @used-by tests/1–20/17.py
	# @used-by tests/21–40/36.py::T36::t5
	# @used-by tests/21–40/36.py::T36::t8
	@classmethod
	def find_aspect_spec(cls, aspect_id: str, *, root: Path | str | None=None, primary: Path | str | None=None) -> Any:
		# 2026-12-27
		# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
		# https://github.com/dmitry-ai/harness/issues/1104
		app_ids = cls.active_app_ids_for_repo(root) if None is not root else AppManifestCatalog.installed_app_ids(cls.apps_root(primary))
		return next((s for s in cls.aspect_specs_for_apps(app_ids, primary=primary) if aspect_id == s.id), None)
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._magento_ep()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_core_search()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_deploy()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_deploy_lease()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_idea_inspect()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_module_release_check()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_phpstan_check()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_phpunit_check()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_sync()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_sync_mage2pro()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_exec_magento_verify_local()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_core_search()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_deploy()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_idea_inspect()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_module_release_check()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_phpstan_check()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_phpunit_check()`
	# @used-by :func:`Df.Harness.lib.cli_registry_handlers.dfh_format_magento_sync_mage2pro()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.__load_exemplar_catalog()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.__is_canonical_win_file()`
	# @used-by :meth:`Df.Harness.Gate.NonPyCodeStyleSpecification.NonPyCodeStyleSpecification.is_upstream_magento_core_path()`
	# @used-by :meth:`Df.Harness.Git.GitHubReleaseService.GitHubReleaseService.__magento_spec()`
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__run_magento_release_checks()`
	# @used-by :meth:`Df.Harness.Git.VerificationSpecResolver.VerificationSpecResolver.__auto_magento_spec()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__audit_magento_module_release()`
	# @used-by :meth:`Df.Harness.Tdd.MagentoDiffClassifier.MagentoDiffClassifier.__load()`
	# @used-by tests/101–120/101.py::T101::t1
	# @used-by tests/121–140/128.py
	# @used-by tests/121–140/134.py::T134::t1
	# @used-by tests/161–180/166.py
	# @used-by tests/1–20/16.py::T16::t5
	# @used-by tests/1–20/17.py
	# @used-by tests/1–20/17.py::T17::t1
	# @used-by tests/1–20/17.py::T17::t5
	# @used-by tests/1–20/17.py::T17::t8
	# @used-by tests/201–220/201.py::T201::t1
	# @used-by tests/61–80/71.py
	# @used-by tests/81–100/92.py::T92::t1
	# @used-by tests/81–100/94.py::T94::t1
	@classmethod
	def load_symbol(cls, app_id: str, entrypoint_key: str, *, primary: Path | str | None=None) -> Any:
		# 2026-12-27
		# "Extract AppManifestCatalog to expose declared app deploy rules in AppRegistry":
		# https://github.com/dmitry-ai/harness/issues/1104
		eps = AppManifestCatalog.load_manifest(cls.apps_root(primary), app_id).get('entrypoints')
		target = str(eps.get(entrypoint_key) or '').strip() if isinstance(eps, Mapping) else ''
		if ':' not in target:
			raise KeyError(f'Missing entrypoint {entrypoint_key!r} in app {app_id!r}')
		mod_name, attr_name = target.split(':', 1)
		return getattr(importlib.import_module(mod_name.strip()), attr_name.strip())
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__merged_registry()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__default_registry_for_turn()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_in_begin()`
	# @used-by tests/21–40/36.py::T36::t6
	@classmethod
	def merged_registry_for_root(cls, root: Path | str | None, base_registry: Any=None, *, primary: Path | str | None=None) -> Any:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		base = base_registry if None is not base_registry else AspectCatalog.default_registry()
		app_ids = cls.active_app_ids_for_repo(root)
		extra = cls.aspect_specs_for_apps(app_ids, primary=primary) if app_ids else ()
		if not extra:
			r = base
		else:
			merged = AspectRegistry()
			for spec in (*base.all_specs(), *extra):
				merged.register(spec)
			r = merged
		return r
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`AppRegistry.active_app_ids_for_payload()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__fallback_native_db_apps()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__probe_turns_pointer()`
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.resolve_payload_apps()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__required_for_writes()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__app_code_rule_entries()`
	@classmethod
	def resolve_apps_and_root_for_paths(cls, paths: Sequence[Path | str]) -> tuple[tuple[str, ...], Path | None, tuple[Path, ...]]:
		found: dict[str, None] = {}
		boundaries: dict[str, Path] = {}
		app_root, visited_miss = (None, set())
		for cand in paths:
			apps, root, hit = cls.__resolve_repo_apps_and_root(cand, visited_miss)
			if hit and None is not root:
				boundaries.setdefault(os.path.normcase(str(root)), root)
			if apps:
				app_root = app_root or root
				found.update(dict.fromkeys(apps))
		b_tuple = tuple(boundaries.values())
		return (tuple(found), app_root or (b_tuple[0] if b_tuple else None), b_tuple)
	# @used-by :meth:`AppRegistry.rule_files_for_root()`
	# @used-by :meth:`Df.Harness.Config.WorkspaceManifestSyncer.WorkspaceManifestSyncer.__expected_entries()`
	@classmethod
	def rule_dirs_for_root(cls, root: Path | str | None, primary: Path | str | None=None) -> tuple[Path, ...]:
		return cls.__app_subdirs(root, 'rules_dir', 'rules', primary)
	# @used-by :func:`Df.Harness.lib.config_codex._run_codex_project_publish()`
	# @used-by :func:`Df.Harness.lib.config_codex.dfh_project_rule_paths()`
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.run()`
	# @used-by :meth:`Df.Harness.Gate.OnDemandRuleReadGate.OnDemandRuleReadGate.__required_for_writes()`
	# @used-by :meth:`Df.Harness.Gate.RulesAuditor.RulesAuditor.__iter_workspace_rule_specs()`
	# @used-by :meth:`Df.Harness.Git.WorktreeCreator.WorktreeCreator.__app_code_rule_entries()`
	@classmethod
	def rule_files_for_root(cls, root: Path | str | None, primary: Path | str | None=None) -> tuple[Path, ...]:
		return tuple((f for rdir in cls.rule_dirs_for_root(root, primary) for f in sorted(rdir.glob('*.md'))))
	# @used-by :meth:`Df.Harness.Config.WorkspaceManifestSyncer.WorkspaceManifestSyncer.__expected_entries()`
	@classmethod
	def skill_dirs_for_root(cls, root: Path | str | None, primary: Path | str | None=None) -> tuple[Path, ...]:
		return cls.__app_subdirs(root, 'skills_dir', 'skills', primary)
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__evaluate()`
	# @used-by tests/1–20/14.py::T14::t18
	# @used-by tests/1–20/14.py::T14::t19
	# @used-by tests/1–20/14.py::T14::t20
	# @used-by tests/1–20/14.py::T14::t21
	# @used-by tests/201–220/203.py::T203::t4
	# @used-by tests/41–60/41.py
	# @used-by tests/41–60/41.py::T41::t4
	# @used-by tests/41–60/56.py
	# @used-by tests/41–60/56.py::T56::t15
	# @used-by tests/41–60/57.py::T57::t7
	# @used-by tests/41–60/57.py::T57::t8
	@classmethod
	def sub_registry_for_apps(cls, app_ids: Sequence[str], *, primary: Path | str | None=None) -> Any:
		from Df.Harness.Aspect.AspectRegistry import AspectRegistry
		reg = AspectRegistry()
		for spec in cls.aspect_specs_for_apps(app_ids, primary=primary):
			reg.register(spec)
		return reg