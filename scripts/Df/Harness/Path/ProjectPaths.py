# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from copy import deepcopy
from pathlib import Path
from typing import Any
from Df.Harness.Path.SlotResolver import SlotResolver
from Df.Harness.lib.path_discovery import dfh_refresh_known_overlay_links
from Df.Harness.lib.path_schema import dfh_canonicalize_root_dir, dfh_discover_overlay_file, dfh_infer_default_profile, dfh_inspect_journal_dir_on_disk, dfh_v3_contour_paths, dfh_v3_sentinel_sig, dfh_validate_overlay
from Df.Harness.lib.path_state import DISCOVERY_STATE, OVERLAY_REVERSE_MAP, SIMILAR_REVERSE_MAP
from Df.Harness.lib.path_template import URI_SCHEME_RE, dfh_escape_template_literal, dfh_expand_structure, dfh_expand_template, dfh_normalize_path_str, dfh_path_key
import glob
import json
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
class ProjectPaths:
	# @used-by :func:`Df.Harness.lib.path_discovery._scan_overlay_links()`
	# @used-by :func:`Df.Harness.lib.path_resolve._build_or_fetch_project_paths()`
	# @used-by :meth:`Df.Harness.Idea.ProjectContext.ProjectContext.__load_project_paths()`
	# @used-by :meth:`Df.Harness.Path.PathReporter.PathReporter.__discover_overlays()`
	# @used-by tests/61–80/67.py::T67::t11
	def __init__(self, root: str | Path, *, registry: Any=None, env: dict[str, str] | None=None, _register_links: bool=True) -> None:
		from Df.Harness.lib.path_resolve import dfh_load_registry
		self.registry = registry or dfh_load_registry(env=env)
		self.root = dfh_canonicalize_root_dir(root, self.registry)
		prof_spec = self.__init_overlay_and_profile()
		raw_paths, merged_vars = self.__init_raw_paths_and_vars(prof_spec)
		self.__variables = merged_vars
		self.paths_str = SlotResolver(self.root, raw_paths, merged_vars, self.registry.env).run()
		self.__init_tools_and_repos(prof_spec, merged_vars, _register_links)
		# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
		self.__journal_prof_spec = prof_spec
		self.__journal_version: int | None = None
		self.__journal_initialized = False
		self.deliverable_segments = tuple((self.overlay['deliverable_segments'] if self.overlay and self.overlay['deliverable_segments'] else ('/letters/', '/result/', '/defects/', '/articles/', '/ⰿ/≻/♕/', '/artifacts/≻/deliverables/')))
		self.source_dirs = tuple((Path(self.__resolve_rel_to_root(item)) for item in (self.overlay['source_dirs'] if self.overlay else ())))
		if _register_links and (self.has_overlay or self.direct_similar_projects):
			self.register_reverse_links()
	# @used-by :meth:`ProjectPaths.__init_raw_paths_and_vars()`
	def __apply_v2_legacy_dir_names(self, merged_vars: dict[str, str]) -> None:
		ov_vars = self.overlay['variables'] if self.overlay else {}
		if 2 == self.fs_version and 'ARTIFACTS_DIR_NAME' not in ov_vars and 'ARTIFACTS_DIR' not in ov_vars:
			cur_art = self.registry.resolved_variables.get('ARTIFACTS_DIR_NAME', 'Ⰿ')
			if not (self.root / cur_art).exists() and (self.root / 'Artifacts').is_dir():
				merged_vars['ARTIFACTS_DIR_NAME'] = 'Artifacts'
				art_out = self.registry.resolved_variables.get('ARTIFACTS_OUT_DIR_NAME', '≻')
				if 'DELIVERABLES_DIR_NAME' not in ov_vars and (self.root / 'Artifacts' / art_out / 'Deliverables').is_dir():
					merged_vars['DELIVERABLES_DIR_NAME'] = 'Deliverables'
				if 'INTERMEDIARY_DIR_NAME' not in ov_vars and (self.root / 'Artifacts' / art_out / 'Intermediary').is_dir():
					merged_vars['INTERMEDIARY_DIR_NAME'] = 'Intermediary'
	# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
	# @used-by :meth:`ProjectPaths.journal_dir()`
	# @used-by :meth:`ProjectPaths.journal_version()`
	# @used-by :meth:`ProjectPaths.path()`
	# @used-by :meth:`ProjectPaths.to_dict()`
	def __ensure_journal_initialized(self) -> None:
		if not self.__journal_initialized:
			self.__init_journal(self.__journal_prof_spec)
			self.__journal_initialized = True
	# @used-by :func:`Df.Harness.lib.issue_turn.dfh_workspace_repo_slugs()`
	# @used-by :func:`Df.Harness.lib.journal_core.dfh_canonicalize_journal_dir_identity()`
	# @used-by :func:`Df.Harness.lib.journal_core.dfh_journal_pair_names()`
	# @used-by :func:`Df.Harness.lib.path_discovery._scan_overlay_links()`
	# @used-by :func:`Df.Harness.lib.path_resolve.dfh_tool_value()`
	# @used-by :func:`Df.Harness.lib.storage.dfh_local_dir_for()`
	# @used-by :func:`Df.Harness.lib.storage.dfh_temp_dir_for()`
	# @used-by :func:`agent_tools.repo_wait._workspace_code_repos()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__collect_candidate_repos()`
	# @used-by :meth:`Df.Apps.Magento.Common.ComposerModuleLocator.ComposerModuleLocator.__collect_project_repos()`
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.__overlay_m2v()`
	# @used-by :meth:`Df.Harness.Arch.RegressionGenealogySpecification.RegressionGenealogySpecification.__resolve_repo_file()`
	# @used-by :meth:`Df.Harness.Arch.RepoReceiptSpecification.RepoReceiptSpecification.__sole_workspace_repo()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__workspace_related_owners()`
	# @used-by :meth:`Df.Harness.Gate.V3ContourStagedSpecification.V3ContourStagedSpecification.__declares_code_repo()`
	# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.__init__()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__init__()`
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.is_issue_tracked()`
	# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__workspace_code_repos()`
	# @used-by :meth:`Df.Harness.Git.WorktreePathResolver.WorktreePathResolver.__resolve_deleted()`
	# @used-by :meth:`Df.Harness.Idea.ProjectContext.ProjectContext.__overlay_website_candidates()`
	# @used-by :meth:`Df.Harness.Idea.ProjectContext.ProjectContext.scan()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.meta_dir_for_project_root()`
	# @used-by :meth:`Df.Harness.Issue.ParityAuditor.ParityAuditor.peer_code_repo_candidates()`
	# @used-by :meth:`Df.Harness.Issue.PendingRepoResolver.PendingRepoResolver.__is_declared_code_repo()`
	# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.__append_peer_repos()`
	# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.__append_project_paths()`
	# @used-by :meth:`Df.Harness.Issue.RepoLocator.RepoLocator.__index_discovery_roots()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__collect_repos_and_issues()`
	# @used-by :meth:`Df.Harness.Path.PathReporter.PathReporter.__build_project_report()`
	# @used-by :meth:`Df.Harness.Path.PathReporter.PathReporter.__discover_overlays()`
	# @used-by :meth:`Df.Harness.Path.SimilarProjectAuditor.SimilarProjectAuditor.__match_roots()`
	# @used-by :meth:`Df.Harness.Path.TrackedWorkspaceSpecification.TrackedWorkspaceSpecification.__evaluate_explicit()`
	# @used-by :meth:`Df.Harness.Project.Context.ContextAssembler.ContextAssembler.assemble()`
	# @used-by :meth:`Df.Harness.Tdd.CodeClassifier.CodeClassifier.__deleted_worktree_repos()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.default_slots_dir()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__sync_context_config()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.default_context_config()`
	# @used-by :meth:`ProjectPaths.__apply_v2_legacy_dir_names()`
	# @used-by :meth:`ProjectPaths.__init__()`
	# @used-by :meth:`ProjectPaths.__init_journal()`
	# @used-by :meth:`ProjectPaths.__init_overlay_and_profile()`
	# @used-by :meth:`ProjectPaths.__init_raw_paths_and_vars()`
	# @used-by :meth:`ProjectPaths.__init_similar_projects()`
	# @used-by :meth:`ProjectPaths.__init_tools_and_repos()`
	# @used-by :meth:`ProjectPaths.__resolve_effective_journal_dir()`
	# @used-by :meth:`ProjectPaths.has_explicit_path()`
	# @used-by :meth:`ProjectPaths.register_reverse_links()`
	# @used-by :meth:`ProjectPaths.similar_projects()`
	# @used-by :meth:`ProjectPaths.to_dict()`
	# @used-by tests/241–260/254.py::T254::t1
	# @used-by tests/241–260/254.py::T254::t5
	# @used-by tests/241–260/254.py::T254::t7
	def __getattr__(self, name: str) -> Any:
		if '_direct_similar_projects' == name:
			return self.direct_similar_projects
		raise AttributeError(f'{type(self).__name__!r} object has no attribute {name!r}')
	# @used-by :meth:`ProjectPaths.__ensure_journal_initialized()`
	def __init_journal(self, prof_spec: dict[str, Any]) -> None:
		ov_j_ver = self.overlay.get('journal_version') if self.overlay else None
		cfg_j_ver = ov_j_ver if None is not ov_j_ver else prof_spec['journal_version']
		j_eff = self.__resolve_effective_journal_dir()
		disk_j_ver, disk_j_pair = dfh_inspect_journal_dir_on_disk(j_eff, self.registry)
		self.__journal_version = disk_j_ver if None is not disk_j_ver else cfg_j_ver
		eff_j_pair = disk_j_pair if None is not disk_j_pair else ((self.registry.resolved_variables.get('JOURNAL_OUT_DIR_NAME', '≻'), self.registry.resolved_variables.get('JOURNAL_IN_DIR_NAME', '≺')) if 2 <= self.__journal_version else ('req', 'res'))
		if 'journal_req_dir' not in self.__explicit_overlay_paths:
			self.paths_str['journal_req_dir'] = dfh_normalize_path_str(f'{j_eff.as_posix()}/{eff_j_pair[0]}')
		if 'journal_res_dir' not in self.__explicit_overlay_paths:
			self.paths_str['journal_res_dir'] = dfh_normalize_path_str(f'{j_eff.as_posix()}/{eff_j_pair[1]}')
	# @used-by :meth:`ProjectPaths.__init__()`
	def __init_overlay_and_profile(self) -> dict[str, Any]:
		self.overlay_file = dfh_discover_overlay_file(self.root, self.registry)
		self.overlay = dfh_validate_overlay(json.loads(self.overlay_file.read_text(encoding='utf-8-sig')), self.overlay_file, self.registry) if None is not self.overlay_file else None
		self.has_overlay = None is not self.overlay
		self.tracked: bool | None = self.overlay.get('tracked') if self.overlay else None
		ov_fs_ver = self.overlay.get('fs_version') if self.overlay else None
		self.profile = (self.overlay.get('profile') if self.overlay else None) or dfh_infer_default_profile(self.root, self.overlay_file, self.registry, explicit_fs_version=ov_fs_ver)
		if self.profile not in self.registry.resolved_profiles:
			raise ValueError(f'Unknown project path profile: {self.profile!r}')
		prof_spec = self.registry.resolved_profiles[self.profile]
		# 2027-01-02
		# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
		# https://github.com/dmitry-ai/harness/issues/1703
		self.v3_sentinel_sig = dfh_v3_sentinel_sig(self.root, self.registry)
		eff_fs = ov_fs_ver if None is not ov_fs_ver else prof_spec['fs_version']
		self.is_v3 = bool(self.v3_sentinel_sig[0]) or 3 == eff_fs
		self.fs_version = 3 if self.is_v3 else eff_fs
		return prof_spec
	# @used-by :meth:`ProjectPaths.__init__()`
	def __init_raw_paths_and_vars(self, prof_spec: dict[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
		ws_ovr = self.registry.workspace_overrides.get(dfh_path_key(self.root))
		raw_paths = dict(prof_spec['paths'])
		# 2027-01-02
		# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
		# https://github.com/dmitry-ai/harness/issues/1664
		if self.is_v3:
			raw_paths.update(dfh_v3_contour_paths(self.registry))
		if ws_ovr:
			for k in ('data_dir', 'cleanup_log_dir', 'browser_locks_dir'):
				if k in ws_ovr and isinstance(ws_ovr[k], str):
					raw_paths[k] = ws_ovr[k]
		self.__explicit_overlay_paths: set[str] = set()
		if self.overlay:
			raw_paths.update(self.overlay['paths'])
			self.__explicit_overlay_paths = set(self.overlay['paths'])
		merged_vars = {**self.registry.raw_variables, **prof_spec['variables'], **(self.overlay['variables'] if self.overlay else {})}
		self.__apply_v2_legacy_dir_names(merged_vars)
		merged_vars['PROJECT_ROOT'] = dfh_escape_template_literal(self.root.as_posix())
		return (raw_paths, merged_vars)
	# @used-by :meth:`ProjectPaths.__init_tools_and_repos()`
	def __init_similar_projects(self, prof_spec: dict[str, Any], register_links: bool) -> None:
		raw_sim = self.overlay['similar_projects'] if self.overlay and self.overlay['similar_projects'] else prof_spec['similar_projects']
		direct_sim: list[Path] = []
		seen_sim: set[str] = {dfh_path_key(self.root)}
		for item in raw_sim:
			cand = dfh_canonicalize_root_dir(self.__resolve_rel_to_root(item), self.registry)
			if dfh_path_key(cand) not in seen_sim:
				seen_sim.add(dfh_path_key(cand))
				direct_sim.append(cand)
		self_key = dfh_path_key(self.root)
		for grp in self.registry.similar_project_groups:
			mem_roots = [dfh_canonicalize_root_dir(mem['project'], self.registry) for mem in grp['members']]
			if any((dfh_path_key(mr) == self_key for mr in mem_roots)):
				for mr in mem_roots:
					if dfh_path_key(mr) not in seen_sim:
						seen_sim.add(dfh_path_key(mr))
						direct_sim.append(mr)
		self.direct_similar_projects = tuple(direct_sim)
		self.__include_reverse_similar = register_links
	# @used-by :meth:`ProjectPaths.__init__()`
	def __init_tools_and_repos(self, prof_spec: dict[str, Any], merged_vars: dict[str, str], register_links: bool) -> None:
		merged_tools = deepcopy(self.registry.tools)
		merged_tools.update(dfh_expand_structure(prof_spec['tools'], merged_vars, env=self.registry.env))
		if self.overlay and self.overlay['tools']:
			merged_tools.update(dfh_expand_structure(self.overlay['tools'], merged_vars, env=self.registry.env))
		self.tools = merged_tools
		raw_code = self.overlay['code_repos'] if self.overlay and self.overlay['code_repos'] else prof_spec['code_repos']
		self.code_repos = tuple((Path(self.__resolve_rel_to_root(item)).resolve() for item in raw_code))
		raw_aux = {**prof_spec['auxiliary_repos'], **(self.overlay['auxiliary_repos'] if self.overlay else {})}
		self.auxiliary_repos = {k: Path(self.__resolve_rel_to_root(v)).resolve() for k, v in raw_aux.items()}
		raw_links = self.overlay['linked_roots'] if self.overlay and self.overlay['linked_roots'] else prof_spec['linked_roots']
		self.linked_roots = tuple((Path(self.__resolve_rel_to_root(item)).resolve() for item in raw_links))
		self.__init_similar_projects(prof_spec, register_links)
		self.journal_legacy_fallbacks = tuple((Path(self.__resolve_rel_to_root(item)) for item in prof_spec['journal_legacy_fallbacks']))
	# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
	# @used-by :meth:`ProjectPaths.__resolve_effective_journal_dir()`
	# @used-by :meth:`ProjectPaths.journal_dir()`
	def __raw_journal_dir(self) -> Path:
		matches = sorted((Path(m).resolve() for m in glob.glob(self.journal_glob, recursive=True) if Path(m).is_dir())) if (not self.has_explicit_path('journal_dir')) and self.journal_glob else []
		return matches[-1] if matches else Path(self.paths_str['journal_dir'])
	# @used-by :meth:`ProjectPaths.__init_journal()`
	def __resolve_effective_journal_dir(self) -> Path:
		j_root, j_cur = (Path(self.paths_str['journal_root_dir']), self.__raw_journal_dir())
		if self.has_explicit_path('journal_dir') or self.journal_glob:
			if not j_cur.is_dir() and j_cur.parent == j_root and j_cur.name in ('1 - Analysis', '1 - Анализ') and (None is not dfh_inspect_journal_dir_on_disk(j_root, self.registry)[0]):
				self.paths_str['journal_dir'] = j_root.as_posix()
				r = j_root
			else:
				r = j_cur
		elif None is not dfh_inspect_journal_dir_on_disk(j_root, self.registry)[0]:
			r = j_root
		else:
			fb_hit = next((fb for fb in self.journal_legacy_fallbacks if fb != j_root and fb.is_dir()), None)
			if None is not fb_hit:
				self.paths_str['journal_dir'] = dfh_normalize_path_str(fb_hit.as_posix())
				r = fb_hit
			else:
				r = j_cur
		return r
	# @used-by :meth:`ProjectPaths.__init__()`
	# @used-by :meth:`ProjectPaths.__init_similar_projects()`
	# @used-by :meth:`ProjectPaths.__init_tools_and_repos()`
	# @used-by :meth:`ProjectPaths.expand()`
	def __resolve_rel_to_root(self, tpl: str) -> str:
		val = dfh_expand_template(tpl, self.__variables, env=self.registry.env, normalize=True)
		if not Path(val).is_absolute() and (not URI_SCHEME_RE.match(val)):
			val = dfh_normalize_path_str(f'{self.root.as_posix()}/{val}')
		return val
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_is_client_deliverable_path()`
	# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.__persist_if_dirty()`
	# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.sync_ledger()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.meta_dir_for_project_root()`
	# @used-by :meth:`Df.Harness.Review.MerkleCacheUpdater.MerkleCacheUpdater.update()`
	# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__validate_target_and_protected()`
	# @used-by :meth:`Df.Harness.Workflow.QuestionAdder.QuestionAdder.__validate_outputs()`
	@property
	def agent_dir(self) -> Path:
		return Path(self.paths_str['agent_dir'])
	# @used-by :func:`Df.Harness.lib.config_codex.dfh_configure_codex_project()`
	# @used-by :func:`Df.Harness.lib.config_codex.dfh_project_rule_paths()`
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__prepare_codex_outputs()`
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__prepare_opencode_outputs()`
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__sync_workspace_manifests()`
	# @used-by :meth:`Df.Harness.Config.WorkspaceManifestSyncer.WorkspaceManifestSyncer.__resolve_agents_dir()`
	# @used-by :meth:`Df.Harness.Text.DiagnosticsScanner.DiagnosticsScanner.__scan_ancestry_scope()`
	# @used-by :meth:`Df.Harness.Upwork.ConfigurationChecker.ConfigurationChecker.check()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__prepare_agents_dirs()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__sync_context_config()`
	# @used-by :meth:`Df.Harness.Workflow.HealthAuditor.HealthAuditor.__check_one_off_scripts()`
	@property
	def agents_config_dir(self) -> Path:
		return Path(self.paths_str['agents_config_dir'])
	# @used-by :func:`Df.Harness.lib.config_codex.dfh_configure_codex_project()`
	# @used-by :func:`Df.Harness.lib.config_codex.dfh_native_config()`
	# @used-by :meth:`Df.Harness.Config.NativeBuilder.NativeBuilder.__prepare_codex_outputs()`
	# @used-by :meth:`Df.Harness.Config.ProjectionPublisher.ProjectionPublisher.__finalize_codex_receipt()`
	# @used-by :meth:`Df.Harness.Text.DiagnosticsScanner.DiagnosticsScanner.__scan_ancestry_scope()`
	@property
	def codex_config_toml(self) -> Path:
		return Path(self.paths_str['codex_config_toml'])
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__sync_context_config()`
	@property
	def context_config(self) -> Path:
		return Path(self.paths_str['context_config'])
	# @used-by :meth:`Df.Harness.Project.Context.ContextGenerator.ContextGenerator.generate()`
	# @used-by :meth:`Df.Harness.Project.Context.LetterDiscoverer.LetterDiscoverer.default_config()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.default_context_config()`
	# @used-by :meth:`Df.Harness.Workflow.ReceiptVerifier.ReceiptVerifier.__resolve_artifact()`
	@property
	def context_output(self) -> Path:
		return Path(self.paths_str['context_output'])
	# @used-by :meth:`Df.Harness.Completion.BlockedReportInputSpecification.BlockedReportInputSpecification.is_continuation_path()`
	# @used-by :meth:`Df.Harness.Completion.BudgetEvaluator.BudgetEvaluator.run()`
	# @used-by :meth:`Df.Harness.Grounding.ContinuationBlockerSpecification.ContinuationBlockerSpecification.active_blocker_prose()`
	# @used-by :meth:`Df.Harness.Workflow.ProgressPublisher.ProgressPublisher.publish()`
	# @used-by :meth:`Df.Harness.Workflow.StatusSnapshotBuilder.StatusSnapshotBuilder.build()`
	@property
	def continuation_md(self) -> Path:
		return Path(self.paths_str['continuation_md'])
	# @used-by :func:`Df.Harness.lib.browser.dfh_endpoint_lock()`
	# @used-by :func:`Df.Harness.lib.completion_core.dfh_turns_folder()`
	# @used-by :func:`Df.Harness.lib.journal.dfh_turns_dir()`
	# @used-by :func:`Df.Harness.lib.journal_upgrade._init_empty_journal_dirs()`
	# @used-by :func:`Df.Harness.lib.journal_upgrade.dfh_upgrade_journal()`
	# @used-by :func:`Df.Harness.lib.path_resolve.dfh_resolve_journal_data_dir()`
	# @used-by :func:`Df.Harness.lib.research.dfh_observed_use()`
	# @used-by :func:`Df.Harness.lib.shadow_command.dfh_persist_shadow_replay_receipt()`
	# @used-by :func:`Df.Harness.lib.storage.dfh_data_dir_for()`
	# @used-by :func:`Df.Harness.lib.text_workflow.dfh_text_folder()`
	# @used-by :func:`Df.Harness.lib.trace_review._arch_target_repo_roots()`
	# @used-by :func:`agent_tools.worktree_flow._dispatch_single_with_budget()`
	# @used-by :func:`agent_tools.worktree_flow._resolve_wait_ticket_repo()`
	# @used-by :func:`agent_tools.worktree_flow.worktree_land()`
	# @used-by :func:`agent_tools.worktree_flow.worktree_land_batch()`
	# @used-by :meth:`Df.Harness.Analysis.Merger.Merger.__load_base()`
	# @used-by :meth:`Df.Harness.Analysis.Merger.Merger.__save_partial()`
	# @used-by :meth:`Df.Harness.Analysis.Merger.Merger.save()`
	# @used-by :meth:`Df.Harness.Analysis.OwnedPublisher.OwnedPublisher.publish()`
	# @used-by :meth:`Df.Harness.Analysis.RedFlagSyncer.RedFlagSyncer.sync()`
	# @used-by :meth:`Df.Harness.Analysis.Saver.Saver.__commit_locked()`
	# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.__find_context_pointer()`
	# @used-by :meth:`Df.Harness.Arch.ReviewIndexRepository.ReviewIndexRepository.arch_dir()`
	# @used-by :meth:`Df.Harness.Arch.ReviewIndexRepository.ReviewIndexRepository.temp_arch_dir()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.__load_primary_request()`
	# @used-by :meth:`Df.Harness.Completion.BudgetEvaluator.BudgetEvaluator.run()`
	# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.default_path()`
	# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.__init__()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__init__()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.__lease_auth_path()`
	# @used-by :meth:`Df.Harness.Git.PolyglotTestRunner.PolyglotTestRunner.__sandbox_root()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__load_turn_metas()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.telemetry_dir()`
	# @used-by :meth:`Df.Harness.Project.CardSyncer.CardSyncer.sync()`
	# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.build()`
	# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.load_media_descriptions()`
	# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__run_commit()`
	# @used-by :meth:`Df.Harness.Project.RegistrationAttemptStarter.RegistrationAttemptStarter.begin()`
	# @used-by :meth:`Df.Harness.Project.RegistrationStore.RegistrationStore.save()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.migrate_journal_state()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.refresh_workflow_file_hash()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite()`
	# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.__sync_bare_urls()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.__persist_fresh()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.collect()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.default_slots_dir()`
	# @used-by :meth:`Df.Harness.Text.ClaimRegistryStore.ClaimRegistryStore.save()`
	# @used-by :meth:`Df.Harness.Text.IntegrityVerifier.IntegrityVerifier.__find_snapshot()`
	# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__check_gate_response()`
	# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__init__()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.__sync_context_config()`
	# @used-by :meth:`Df.Harness.Workflow.HealthAuditor.HealthAuditor.__check_one_off_scripts()`
	# @used-by :meth:`Df.Harness.Workflow.QuestionRefresher.QuestionRefresher.__is_formatting_only_history()`
	# @used-by :meth:`Df.Harness.Workflow.StateUpdater.StateUpdater.update()`
	# @used-by tests/241–260/254.py::T254::t1
	@property
	def data_dir(self) -> Path:
		return Path(self.paths_str['data_dir'])
	# @used-by :func:`Df.Harness.lib.browser.dfh_save_cdp_identity()`
	# @used-by :func:`Df.Harness.lib.cli_domain_ops.dfh_execute_collect()`
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_factual_kb_note_issues()`
	# @used-by :func:`Df.Harness.lib.completion_compaction.dfh_compaction_status()`
	# @used-by :func:`Df.Harness.lib.issue_turn._evidence_roots()`
	# @used-by :func:`Df.Harness.lib.trace_review.dfh_persist_review_proof()`
	# @used-by :meth:`Df.Harness.Analysis.Claim.ManifestPrimaryVerifier.ManifestPrimaryVerifier.__load_state()`
	# @used-by :meth:`Df.Harness.Analysis.Claim.ManifestPrimaryVerifier.ManifestPrimaryVerifier.verify()`
	# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__root_evidence_dirs()`
	# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.__evidence_candidates()`
	# @used-by :meth:`Df.Harness.Completion.AnswerCheckReceipt.AnswerCheckReceipt.__evidence_sig()`
	# @used-by :meth:`Df.Harness.Experiment.PlanLoader.PlanLoader.load_plan()`
	# @used-by :meth:`Df.Harness.Experiment.PlanPreparer.PlanPreparer.prepare_plan()`
	# @used-by :meth:`Df.Harness.Experiment.RunLoader.RunLoader.__load_raw()`
	# @used-by :meth:`Df.Harness.Experiment.RunRecorder.RunRecorder.__write_run()`
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__evidence_dirs_for_root()`
	# @used-by :meth:`Df.Harness.Grounding.ActiveCorpusBuilder.ActiveCorpusBuilder.__evidence_dirs()`
	# @used-by :meth:`Df.Harness.Grounding.EvidenceBundleIngestor.EvidenceBundleIngestor.__evidence_dirs()`
	# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.__prune_names()`
	# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.candidate_files()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__target_for_project_root()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.evidence_issue_files()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path()`
	# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__save_executor_metadata()`
	# @used-by :meth:`Df.Harness.Project.AttachmentInventory.AttachmentInventory.__init__()`
	# @used-by :meth:`Df.Harness.Project.Context.LetterDiscoverer.LetterDiscoverer.default_config()`
	# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__run_locked()`
	# @used-by :meth:`Df.Harness.Project.Intake.IntakeIndexer.IntakeIndexer.rebuild()`
	# @used-by :meth:`Df.Harness.Project.Intake.ReceiptBuilder.ReceiptBuilder.build()`
	# @used-by :meth:`Df.Harness.Project.Intake.ReceiptValidator.ReceiptValidator.validate()`
	# @used-by :meth:`Df.Harness.Project.Intake.ReceiptValidator.ReceiptValidator.verify_snapshot()`
	# @used-by :meth:`Df.Harness.Project.KbPopulator.KbPopulator.populate()`
	# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.sync_initial()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.__persist_fresh()`
	# @used-by :meth:`Df.Harness.Research.EvidenceQuerier.EvidenceQuerier.__collect_obs_files()`
	# @used-by :meth:`Df.Harness.Research.Extractor.Extractor.extract_file()`
	# @used-by :meth:`Df.Harness.Review.DispositionRecorder.DispositionRecorder.record()`
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__persist_package()`
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__write_candidate()`
	# @used-by :meth:`Df.Harness.Review.VerdictPreparer.VerdictPreparer.__write_artifacts()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.default_context_config()`
	# @used-by :meth:`Df.Harness.Workflow.HashCollector.HashCollector.evidence_paths()`
	# @used-by :meth:`Df.Harness.Workflow.HashCollector.HashCollector.kb_paths()`
	@property
	def evidence_dir(self) -> Path:
		return Path(self.paths_str['evidence_dir'])
	# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.__save_executor_metadata()`
	# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.project_metrics()`
	@property
	def executors_json(self) -> Path:
		return Path(self.paths_str['executors_json'])
	# @used-by :func:`Df.Harness.lib.journal_core.dfh_resolve_journal_dir()`
	# @used-by :func:`Df.Harness.lib.journal_upgrade.dfh_ensure_project_journal_upgraded()`
	# @used-by :meth:`Df.Harness.Path.PathReporter.PathReporter.__build_project_report()`
	def expand(self, template: str) -> str:
		return self.__resolve_rel_to_root(template)
	# @used-by :func:`Df.Harness.lib.grounding.dfh_load_fact_ledger()`
	# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.sync_ledger()`
	@property
	def facts_json(self) -> Path:
		return Path(self.paths_str['facts_json'])
	# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.__init__()`
	@property
	def grounding_cache_json(self) -> Path:
		return Path(self.paths_str['grounding_cache_json'])
	# @used-by :func:`Df.Harness.lib.completion_core.dfh_turns_folder()`
	# @used-by :func:`Df.Harness.lib.journal.dfh_turns_dir()`
	# @used-by :meth:`Df.Harness.Completion.BudgetEvaluator.BudgetEvaluator.run()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__load_turn_metas()`
	# @used-by :meth:`ProjectPaths.__raw_journal_dir()`
	# @used-by :meth:`ProjectPaths.__resolve_effective_journal_dir()`
	def has_explicit_path(self, name: str) -> bool:
		return name in self.__explicit_overlay_paths
	# @used-by :meth:`Df.Harness.Analysis.ObservationResolver.ObservationResolver.__lookup_index()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.__persist_fresh()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.collect()`
	@property
	def http_index_json(self) -> Path:
		return Path(self.paths_str['http_index_json'])
	# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
	# @used-by :func:`Df.Harness.lib.journal_core.dfh_canonicalize_journal_dir_identity()`
	# @used-by :func:`Df.Harness.lib.journal_core.dfh_journal_pair_names()`
	# @used-by :func:`Df.Harness.lib.journal_core.dfh_resolve_journal_dir()`
	# @used-by :func:`Df.Harness.lib.journal_upgrade.dfh_ensure_project_journal_upgraded()`
	# @used-by :meth:`Df.Harness.Path.TrackedWorkspaceSpecification.TrackedWorkspaceSpecification.__evaluate_explicit()`
	# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__cmd_journal_upgrade()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.default_context_config()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__init_locked_state()`
	# @used-by :meth:`ProjectPaths.to_dict()`
	@property
	def journal_dir(self) -> Path:
		self.__ensure_journal_initialized()
		return self.__raw_journal_dir()
	# @used-by :func:`Df.Harness.lib.journal_upgrade.dfh_ensure_project_journal_upgraded()`
	# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__cmd_journal_upgrade()`
	# @used-by :meth:`ProjectPaths.__raw_journal_dir()`
	# @used-by :meth:`ProjectPaths.__resolve_effective_journal_dir()`
	@property
	def journal_glob(self) -> str | None:
		return self.paths_str.get('journal_glob')
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_is_client_deliverable_path()`
	# @used-by :func:`Df.Harness.lib.journal_upgrade._sync_overlay_journal_slot()`
	# @used-by :func:`Df.Harness.lib.journal_upgrade.dfh_ensure_project_journal_upgraded()`
	# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__cmd_journal_upgrade()`
	@property
	def journal_root_dir(self) -> Path:
		return Path(self.paths_str['journal_root_dir'])
	# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
	# @used-by :func:`Df.Harness.lib.journal_core.dfh_journal_pair_names()`
	# @used-by :meth:`Df.Harness.Path.PathReporter.PathReporter.__discover_overlays()`
	# @used-by :meth:`ProjectPaths.to_dict()`
	@property
	def journal_version(self) -> int:
		self.__ensure_journal_initialized()
		return int(self.__journal_version)
	# @used-by :func:`Df.Harness.lib.browser.dfh_save_cdp_identity()`
	# @used-by :func:`Df.Harness.lib.cli_domain_ops._op_intake_rebuild()`
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_factual_kb_note_issues()`
	# @used-by :func:`Df.Harness.lib.text_claims.dfh_registry_path()`
	# @used-by :func:`agent_tools.evidence.source_reference()`
	# @used-by :meth:`Df.Harness.Analysis.LocalSourceResolver.LocalSourceResolver.resolve()`
	# @used-by :meth:`Df.Harness.Analysis.Merger.Merger.__load_base()`
	# @used-by :meth:`Df.Harness.Analysis.Publisher.Publisher.__resolve_project_root()`
	# @used-by :meth:`Df.Harness.Analysis.RedFlagSyncer.RedFlagSyncer.sync()`
	# @used-by :meth:`Df.Harness.Analysis.Saver.Saver.__commit_locked()`
	# @used-by :meth:`Df.Harness.Completion.BudgetEvaluator.BudgetEvaluator.run()`
	# @used-by :meth:`Df.Harness.Experiment.ArtifactVerifier.ArtifactVerifier.verify()`
	# @used-by :meth:`Df.Harness.Experiment.PlanLoader.PlanLoader.load_plan()`
	# @used-by :meth:`Df.Harness.Experiment.PlanPreparer.PlanPreparer.prepare_plan()`
	# @used-by :meth:`Df.Harness.Experiment.PreregistrationAuditor.PreregistrationAuditor.__load_plan()`
	# @used-by :meth:`Df.Harness.Experiment.ResultValidator.ResultValidator.__check_run()`
	# @used-by :meth:`Df.Harness.Experiment.RunLoader.RunLoader.__load_raw()`
	# @used-by :meth:`Df.Harness.Experiment.RunRecorder.RunRecorder.__write_run()`
	# @used-by :meth:`Df.Harness.Grounding.EvidenceBundleIngestor.EvidenceBundleIngestor.__ingest_verified_probe_errors()`
	# @used-by :meth:`Df.Harness.Project.AttachmentInventory.AttachmentInventory.__init__()`
	# @used-by :meth:`Df.Harness.Project.AttachmentKbSyncer.AttachmentKbSyncer.sync()`
	# @used-by :meth:`Df.Harness.Project.Context.ContextAssembler.ContextAssembler.assemble()`
	# @used-by :meth:`Df.Harness.Project.Context.LetterDiscoverer.LetterDiscoverer.default_config()`
	# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.__process_asset()`
	# @used-by :meth:`Df.Harness.Project.FinalizeDriftGuard.FinalizeDriftGuard.require()`
	# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__run_locked()`
	# @used-by :meth:`Df.Harness.Project.Intake.IntakeIndexer.IntakeIndexer.rebuild()`
	# @used-by :meth:`Df.Harness.Project.Intake.ReceiptValidator.ReceiptValidator.verify_snapshot()`
	# @used-by :meth:`Df.Harness.Project.KbPopulator.KbPopulator.__write_kb_pages()`
	# @used-by :meth:`Df.Harness.Project.KbPopulator.KbPopulator.populate()`
	# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.__sync_selected()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.__persist_fresh()`
	# @used-by :meth:`Df.Harness.Research.Collector.Collector.load_observation()`
	# @used-by :meth:`Df.Harness.Research.EvidenceQuerier.EvidenceQuerier.query()`
	# @used-by :meth:`Df.Harness.Research.Extractor.Extractor.extract_file()`
	# @used-by :meth:`Df.Harness.Research.Extractor.Extractor.extract_observation()`
	# @used-by :meth:`Df.Harness.Research.SiteSummarizer.SiteSummarizer.summarize()`
	# @used-by :meth:`Df.Harness.Review.MerkleCacheUpdater.MerkleCacheUpdater.__default_analysis()`
	# @used-by :meth:`Df.Harness.Review.PackageEnvelopeReader.PackageEnvelopeReader.load_analysis()`
	# @used-by :meth:`Df.Harness.Text.IntakeSourceEvaluator.IntakeSourceEvaluator.__resolve_local_source()`
	# @used-by :meth:`Df.Harness.Text.SourceEvaluator.SourceEvaluator.__verify_dom_identity()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.default_context_config()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__init_locked_state()`
	# @used-by :meth:`Df.Harness.Workflow.AnswerRecorder.AnswerRecorder.__check_red_flags()`
	# @used-by :meth:`Df.Harness.Workflow.AttachmentAuditor.AttachmentAuditor.__kb_targets()`
	# @used-by :meth:`Df.Harness.Workflow.HashCollector.HashCollector.kb_paths()`
	# @used-by :meth:`Df.Harness.Workflow.HealthAuditor.HealthAuditor.check_project()`
	# @used-by :meth:`Df.Harness.Workflow.ProgressPublisher.ProgressPublisher.__question_lines()`
	# @used-by :meth:`Df.Harness.Workflow.ProgressPublisher.ProgressPublisher.publish()`
	# @used-by :meth:`Df.Harness.Workflow.QuestionAdder.QuestionAdder.__check_primary_inputs()`
	# @used-by :meth:`Df.Harness.Workflow.QuestionRefresher.QuestionRefresher.__verify_non_semantic_input()`
	# @used-by :meth:`Df.Harness.Workflow.StageCompleter.StageCompleter.__check_prereqs()`
	# @used-by :meth:`Df.Harness.Workflow.StageCompleter.StageCompleter.complete()`
	# @used-by :meth:`Df.Harness.Workflow.StatusSnapshotBuilder.StatusSnapshotBuilder.build()`
	# @used-by tests/241–260/254.py::T254::t1
	@property
	def kb_dir(self) -> Path:
		return Path(self.paths_str['kb_dir'])
	# 2027-01-02
	# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
	# https://github.com/dmitry-ai/harness/issues/1664
	# @used-by :func:`Df.Harness.lib.storage.dfh_local_dir_for()`
	# @used-by tests/241–260/254.py::T254::t1
	@property
	def local_dir(self) -> Path:
		return Path(self.paths_str['local_dir'])
	# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.candidate_files()`
	# @used-by :meth:`Df.Harness.Project.AttachmentKbSyncer.AttachmentKbSyncer.sync()`
	# @used-by :meth:`Df.Harness.Project.KbPopulator.KbPopulator.__write_kb_pages()`
	# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.sync_initial()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.default_context_config()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__init_locked_state()`
	# @used-by :meth:`Df.Harness.Workflow.AttachmentAuditor.AttachmentAuditor.__kb_targets()`
	# @used-by :meth:`Df.Harness.Workflow.HashCollector.HashCollector.evidence_paths()`
	# @used-by :meth:`Df.Harness.Workflow.ReceiptVerifier.ReceiptVerifier.__resolve_artifact()`
	@property
	def manual_kb_dir(self) -> Path:
		return Path(self.paths_str['manual_kb_dir'])
	# @used-by :func:`Df.Harness.lib.research.dfh_observed_use()`
	# @used-by :meth:`Df.Harness.Meta.MetricsSummarizer.MetricsSummarizer.project_metrics()`
	@property
	def metrics_json(self) -> Path:
		return Path(self.paths_str['metrics_json'])
	# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_is_client_deliverable_path()`
	# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.__prune_names()`
	# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.candidate_files()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.default_context_config()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__init_locked_state()`
	# @used-by :meth:`Df.Harness.Workflow.HealthAuditor.HealthAuditor.__check_deliverable_links()`
	# @used-by :meth:`Df.Harness.Workflow.StatusSnapshotBuilder.StatusSnapshotBuilder.__proposals()`
	# @used-by tests/181–200/184.py::T184::t5
	def path(self, name: str, default: str | Path | None=None) -> Path | None:
		if name in ('journal_dir', 'journal_req_dir', 'journal_res_dir'):
			self.__ensure_journal_initialized()
		return Path(self.paths_str[name]) if name in self.paths_str else (Path(default) if None is not default else None)
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_delegation_status()`
	# @used-by :func:`Df.Harness.lib.completion_commands._try_launcher_handoff()`
	# @used-by :func:`Df.Harness.lib.request_binding.dfh_completion_project_id()`
	# @used-by :func:`Df.Harness.lib.request_binding.dfh_native_project_fields()`
	# @used-by :func:`Df.Harness.lib.request_binding.dfh_native_project_id()`
	# @used-by :meth:`Df.Harness.Analysis.Claim.ManifestPrimaryVerifier.ManifestPrimaryVerifier.__load_state()`
	# @used-by :meth:`Df.Harness.Completion.BudgetEvaluator.BudgetEvaluator.run()`
	# @used-by :meth:`Df.Harness.Meta.ProjectIdentity.ProjectIdentity.__lookup_name_from_project_json()`
	# @used-by :meth:`Df.Harness.Path.TrackedWorkspaceSpecification.TrackedWorkspaceSpecification.__evaluate_explicit()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.ProjectRegistrar.ProjectRegistrar.__resolve_day()`
	# @used-by :meth:`Df.Harness.Project.AttachmentKbSyncer.AttachmentKbSyncer.sync()`
	# @used-by :meth:`Df.Harness.Project.DriftAuditor.DriftAuditor.audit()`
	# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__run_locked()`
	# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.resolve_project()`
	# @used-by :meth:`Df.Harness.Project.RegistrationExpectation.RegistrationExpectation.build()`
	# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__validate_inputs()`
	# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.maybe_promote_domain()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.__update_project_json()`
	# @used-by :meth:`Df.Harness.Text.IntakeSourceEvaluator.IntakeSourceEvaluator.__load_verified_project_state()`
	# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__ensure_workspace_identity()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectInitializer.ProjectInitializer.__init_locked_state()`
	# @used-by :meth:`Df.Harness.Workflow.AttachmentAuditor.AttachmentAuditor.__load_snapshot()`
	# @used-by :meth:`Df.Harness.Workflow.StateLoader.StateLoader.load()`
	# @used-by :meth:`Df.Harness.Workflow.WorkflowResumer.WorkflowResumer.__apply()`
	@property
	def project_json(self) -> Path:
		return Path(self.paths_str['project_json'])
	# @used-by :meth:`ProjectPaths.__init__()`
	def register_reverse_links(self) -> None:
		rk = dfh_path_key(self.root)
		if self.has_overlay:
			for ext in (*self.linked_roots, *self.code_repos, *self.auxiliary_repos.values()):
				ek = dfh_path_key(ext)
				if ek != rk:
					OVERLAY_REVERSE_MAP[ek] = self.root
		reg_key = dfh_path_key(self.registry.source_path)
		for sp in self.direct_similar_projects:
			peers = SIMILAR_REVERSE_MAP.setdefault((reg_key, dfh_path_key(sp)), [])
			if all((dfh_path_key(p) != rk for p in peers)):
				peers.append(self.root)
	# @used-by :func:`Df.Harness.lib.shadow_command._stage_ag_from_receipt()`
	# @used-by :meth:`Df.Harness.Project.DriftAuditor.DriftAuditor.__title_mismatches()`
	# @used-by :meth:`Df.Harness.Project.RegistrationAttemptStarter.RegistrationAttemptStarter.begin()`
	# @used-by :meth:`Df.Harness.Project.RegistrationStore.RegistrationStore.save()`
	# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__extract_prior_ag_id()`
	# @used-by :meth:`Df.Harness.Project.Rename.ProjectRenamer.ProjectRenamer.__sync_registrations()`
	# @used-by :meth:`Df.Harness.Workflow.RegistrationStatusChecker.RegistrationStatusChecker.status()`
	@property
	def registrations_json(self) -> Path:
		return Path(self.paths_str['registrations_json'])
	# @used-by :meth:`Df.Harness.Analysis.RedFlagSyncer.RedFlagSyncer.sync()`
	# @used-by :meth:`Df.Harness.Project.DriftAuditor.DriftAuditor.audit()`
	# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.__process_asset()`
	# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__run_commit()`
	# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.__run_locked()`
	# @used-by :meth:`Df.Harness.Project.Intake.CaptureCommitter.CaptureCommitter.resolve_project()`
	# @used-by :meth:`Df.Harness.Project.Intake.IntakeIndexer.IntakeIndexer.rebuild()`
	# @used-by :meth:`Df.Harness.Project.Intake.ReceiptBuilder.ReceiptBuilder.build()`
	# @used-by :meth:`Df.Harness.Project.Intake.ReceiptValidator.ReceiptValidator.validate()`
	# @used-by :meth:`Df.Harness.Project.Intake.ReceiptValidator.ReceiptValidator.verify_snapshot()`
	# @used-by :meth:`Df.Harness.Upwork.ProjectConfigurator.ProjectConfigurator.default_context_config()`
	# @used-by :meth:`Df.Harness.Workflow.AnalysisCardAuditor.AnalysisCardAuditor.issues()`
	# @used-by :meth:`Df.Harness.Workflow.AttachmentAuditor.AttachmentAuditor.__kb_targets()`
	# @used-by :meth:`Df.Harness.Workflow.HealthAuditor.HealthAuditor.__check_deliverable_links()`
	# @used-by :meth:`Df.Harness.Workflow.HealthAuditor.HealthAuditor.__check_one_off_scripts()`
	# @used-by :meth:`Df.Harness.Workflow.QuestionAdder.QuestionAdder.__check_primary_inputs()`
	# @used-by :meth:`Df.Harness.Workflow.QuestionAdder.QuestionAdder.__validate_outputs()`
	# @used-by :meth:`Df.Harness.Workflow.StageCompleter.StageCompleter.__check_prereqs()`
	# @used-by :meth:`Df.Harness.Workflow.StageCompleter.StageCompleter.complete()`
	# @used-by :meth:`Df.Harness.Workflow.StatusSnapshotBuilder.StatusSnapshotBuilder.build()`
	def rel_to_root(self, target: str | Path) -> str:
		p = Path(target).resolve()
		return p.relative_to(self.root).as_posix() if p.is_relative_to(self.root) else p.as_posix()
	# @used-by :func:`Df.Harness.lib.cli_domain_ops.dfh_execute_collect()`
	# @used-by :meth:`Df.Harness.Analysis.OwnedPublisher.OwnedPublisher.publish()`
	# @used-by :meth:`Df.Harness.Project.CardSyncer.CardSyncer.sync()`
	# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.__sync_bare_urls()`
	# @used-by :meth:`Df.Harness.Project.WebsiteCardSyncer.WebsiteCardSyncer.sync()`
	# @used-by :meth:`Df.Harness.Workflow.QuestionAdder.QuestionAdder.__check_primary_inputs()`
	# @used-by :meth:`Df.Harness.Workflow.StageCompleter.StageCompleter.complete()`
	@property
	def rendered_json(self) -> Path:
		return Path(self.paths_str['rendered_json'])
	# @used-by :func:`Df.Harness.lib.cli_input.dfh_verify_scratch_input_path()`
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops.dfh_scratch_answer_path()`
	# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.shadow_replay_base()`
	# @used-by :meth:`Df.Harness.Project.FinalizeDriftGuard.FinalizeDriftGuard.require()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite()`
	@property
	def scratch_dir(self) -> Path:
		return Path(self.paths_str['scratch_dir'])
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_similar_projects_metadata()`
	# @used-by :func:`Df.Harness.lib.completion_recovery._allowed_similar_peers()`
	# @used-by :meth:`Df.Harness.Issue.PendingPeerFinder.PendingPeerFinder.find()`
	# @used-by :meth:`Df.Harness.Path.PathReporter.PathReporter.__build_project_report()`
	# @used-by :meth:`Df.Harness.Path.PathReporter.PathReporter.__discover_overlays()`
	# @used-by :meth:`Df.Harness.Path.SimilarProjectAuditor.SimilarProjectAuditor.__eval_overlay_peers()`
	# @used-by :meth:`ProjectPaths.to_dict()`
	@property
	def similar_projects(self) -> tuple[Path, ...]:
		out: list[Path] = list(self.direct_similar_projects)
		seen: set[str] = {dfh_path_key(self.root), *(dfh_path_key(p) for p in out)}
		if self.__include_reverse_similar:
			dfh_refresh_known_overlay_links(self.registry)
			rk, reg_key = (dfh_path_key(self.root), dfh_path_key(self.registry.source_path))
			for peer in [*DISCOVERY_STATE['similar_links'].get(rk, ()), *SIMILAR_REVERSE_MAP.get((reg_key, rk), ())]:
				pk = dfh_path_key(peer)
				if pk not in seen:
					seen.add(pk)
					out.append(peer)
		return tuple(out)
	# @used-by :meth:`Df.Harness.Analysis.LocalSourceResolver.LocalSourceResolver.resolve()`
	# @used-by :meth:`Df.Harness.Grounding.Tier0Index.Tier0Index.candidate_files()`
	# @used-by :meth:`Df.Harness.Project.AttachmentInventory.AttachmentInventory.__init__()`
	# @used-by :meth:`Df.Harness.Project.ExtraSourceBuilder.ExtraSourceBuilder.__process_asset()`
	# @used-by :meth:`Df.Harness.Workflow.HashCollector.HashCollector.evidence_paths()`
	@property
	def source_dir(self) -> Path:
		return Path(self.paths_str['source_dir'])
	# 2027-01-02
	# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
	# https://github.com/dmitry-ai/harness/issues/1664
	# @used-by :func:`Df.Harness.lib.browser.dfh_endpoint_lock()`
	# @used-by :func:`Df.Harness.lib.storage.dfh_temp_dir_for()`
	# @used-by :meth:`Df.Harness.Arch.ReviewIndexRepository.ReviewIndexRepository.temp_arch_dir()`
	# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__sweep()`
	# @used-by :meth:`Df.Harness.Git.LandingLease.LandingLease.__init__()`
	# @used-by :meth:`Df.Harness.Git.LandingQueue.LandingQueue.__init__()`
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__process_active_contexts()`
	# @used-by :meth:`Df.Harness.TestRunner.WorkerSemaphore.WorkerSemaphore.default_slots_dir()`
	# @used-by tests/241–260/254.py::T254::t1
	@property
	def temp_dir(self) -> Path:
		return Path(self.paths_str['temp_dir'])
	# @used-by :func:`Df.Harness.lib.request_binding._validate_text_project_marker()`
	# @used-by :func:`Df.Harness.lib.request_binding.dfh_completion_project_id()`
	# @used-by :func:`Df.Harness.lib.request_binding.dfh_native_project_fields()`
	# @used-by :meth:`Df.Harness.Text.Workspace.Workspace.__ensure_workspace_identity()`
	@property
	def text_project_json(self) -> Path:
		return Path(self.paths_str['text_project_json'])
	# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
	# @used-by :meth:`Df.Harness.Path.PathReporter.PathReporter.__build_project_report()`
	def to_dict(self, *, check_exists: bool=True) -> dict[str, Any]:
		self.__ensure_journal_initialized()
		paths_view = {**self.paths_str, 'journal_dir': self.journal_dir.as_posix()}
		sim = self.similar_projects
		out: dict[str, Any] = {'auxiliary_repos': {k: p.as_posix() for k, p in self.auxiliary_repos.items()}, 'code_repos': [p.as_posix() for p in self.code_repos], 'fs_version': self.fs_version, 'has_overlay': self.has_overlay, 'journal_version': self.journal_version, 'linked_roots': [p.as_posix() for p in self.linked_roots], 'overlay_file': self.overlay_file.as_posix() if self.overlay_file else None, 'paths': paths_view, 'profile': self.profile, 'project_root': self.root.as_posix(), 'similar_projects': [p.as_posix() for p in sim], 'tools': deepcopy(self.tools)}
		if check_exists:
			out.update({'code_repos_exist': {p.as_posix(): p.is_dir() for p in self.code_repos}, 'linked_roots_exist': {p.as_posix(): p.exists() for p in self.linked_roots}, 'paths_exist': {k: self.__path_exists(v) for k, v in paths_view.items()}, 'similar_projects_exist': {p.as_posix(): p.is_dir() for p in sim}})
		return out
	# 2027-01-02
	# "Implement V3 three-contour path resolution, atomic-tmp/locks routing, and ignore rules (Slice S1)":
	# https://github.com/dmitry-ai/harness/issues/1664
	# @used-by :func:`Df.Harness.lib.storage.dfh_tracked_dir_for()`
	# @used-by :meth:`Df.Harness.Arch.ReviewIndexRepository.ReviewIndexRepository.arch_dir()`
	# @used-by tests/241–260/254.py::T254::t1
	@property
	def tracked_dir(self) -> Path:
		return Path(self.paths_str['tracked_dir'])
	# @used-by :func:`Df.Harness.lib.completion_core.dfh_turns_folder()`
	# @used-by :func:`Df.Harness.lib.hook_crash_ops._load_turn_state_optional()`
	# @used-by :func:`Df.Harness.lib.hook_crash_ops.dfh_load_violation_receipt()`
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_status_facts_part()`
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._read_turn_state_json()`
	# @used-by :func:`Df.Harness.lib.journal.dfh_turns_dir()`
	# @used-by :meth:`Df.Harness.Arch.ReadOnlyTurnSpecification.ReadOnlyTurnSpecification.__turns_dir_for_root()`
	# @used-by :meth:`Df.Harness.Arch.TriageIssuePolicy.TriageIssuePolicy.__turns_dir_for_root()`
	# @used-by :meth:`Df.Harness.Completion.BudgetEvaluator.BudgetEvaluator.run()`
	# @used-by :meth:`Df.Harness.Gc.RecyclableGcService.RecyclableGcService.__sweep()`
	# @used-by :meth:`Df.Harness.Git.LandAttemptLedger.LandAttemptLedger.__resolve_turns_dir()`
	# @used-by :meth:`Df.Harness.Git.TransientWaitRunner.TransientWaitRunner.__active_turn_paths()`
	# @used-by :meth:`Df.Harness.Grounding.DeliveredIssueTracker.DeliveredIssueTracker.__append_registry_turns_dir()`
	# @used-by :meth:`Df.Harness.Grounding.Doc5ReplayAuditor.Doc5ReplayAuditor.audit_saved_turns()`
	# @used-by :meth:`Df.Harness.Issue.CompetingTurnChecker.CompetingTurnChecker.__candidate_turns_dirs()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.__target_for_project_root()`
	# @used-by :meth:`Df.Harness.Issue.EvidenceWorkspace.EvidenceWorkspace.issue_target_for_path()`
	# @used-by :meth:`Df.Harness.Issue.ParityAuditor.ParityAuditor.__load_exemptions()`
	# @used-by :meth:`Df.Harness.Issue.PendingPeerFinder.PendingPeerFinder.find()`
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__handoff_target_live()`
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.run()`
	# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.__turn_state_platform()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.__find_issue_state_pair()`
	# @used-by :meth:`Df.Harness.Meta.Builders.Builders.build_journal()`
	# @used-by :meth:`Df.Harness.Path.TrackedWorkspaceSpecification.TrackedWorkspaceSpecification.__evaluate_explicit()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryBackfillCli.TelemetryBackfillCli.__load_turn_metas()`
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__record_phase()`
	# @used-by :meth:`Df.Harness.Project.Rename.PostRenameVerifier.PostRenameVerifier.__launcher_stale_files()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite()`
	# @used-by :meth:`Df.Harness.Project.Rename.StateRewriter.StateRewriter.rewrite_launcher_handoffs()`
	# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__find_reply_path()`
	# @used-by :meth:`Df.Harness.Shadow.ReplayPipeline.ReplayPipeline.__run_pre_invocation()`
	# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.__candidate_recipe_dirs()`
	# @used-by :meth:`Df.Harness.Tdd.MechanicalExemption.MechanicalExemption.record_exemption()`
	# @used-by :meth:`Df.Harness.Tdd.RatchetGuard.RatchetGuard.turn_receipt_dirs()`
	# @used-by :meth:`Df.Harness.Tdd.WorktreeLandParityChecker.WorktreeLandParityChecker.__find_active_turn()`
	@property
	def turns_dir(self) -> Path:
		return Path(self.paths_str['turns_dir'])
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__read_registry_paths()`
	# @used-by :meth:`Df.Apps.Magento.Cli.MagentoCliAdapter.MagentoCliAdapter.__fallback_paths_store()`
	# @used-by :meth:`Df.Apps.Magento.Common.CleanCoreReferenceProvider.CleanCoreReferenceProvider.__resolve_project_m2v()`
	# @used-by :meth:`Df.Apps.Magento.Common.WinAdaptationCatalog.WinAdaptationCatalog.__overlay_m2v()`
	# @used-by :meth:`Df.Apps.Magento.Deploy.MagentoDeployOrchestrator.MagentoDeployOrchestrator.__resolve_store_root()`
	# @used-by :meth:`Df.Apps.Magento.Sync.GitignoreRegistrySynchronizer.GitignoreRegistrySynchronizer.resolve_project_store()`
	# @used-by :meth:`Df.Apps.Magento.Sync.MagentoSnapshotReconciler.MagentoSnapshotReconciler.__resolve_roots()`
	# @used-by :meth:`Df.Harness.Command.ShellWriteTargetInspector.ShellWriteTargetInspector.__store_from_paths_json()`
	def var(self, name: str, default: str | None=None) -> str | None:
		return dfh_expand_template(f'${{{name}}}', self.__variables, env=self.registry.env, normalize=True) if name in self.__variables else default
	# @used-by :meth:`Df.Harness.Review.MerkleCacheUpdater.MerkleCacheUpdater.update()`
	# @used-by :meth:`Df.Harness.Review.MerkleDeltaCalculator.MerkleDeltaCalculator.load_cache()`
	@property
	def verified_claims_json(self) -> Path:
		return Path(self.paths_str['verified_claims_json'])
	# @used-by :func:`Df.Harness.lib.completion_checks.dfh_workflow_gate_resolved()`
	# @used-by :meth:`Df.Harness.Completion.AnswerPreparer.AnswerPreparer.__init__()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportAuditor.BlockedReportAuditor.__init__()`
	# @used-by :meth:`Df.Harness.Project.Rename.PostRenameVerifier.PostRenameVerifier.__probe_workflow()`
	# @used-by :meth:`Df.Harness.Workflow.ProgressPublisher.ProgressPublisher.publish()`
	# @used-by :meth:`Df.Harness.Workflow.QuestionAdder.QuestionAdder.__check_primary_inputs()`
	# @used-by :meth:`Df.Harness.Workflow.QuestionAdder.QuestionAdder.__validate_outputs()`
	# @used-by :meth:`Df.Harness.Workflow.StageCompleter.StageCompleter.complete()`
	# @used-by :meth:`Df.Harness.Workflow.StageEngine.StageEngine.state_path()`
	# @used-by :meth:`Df.Harness.Workflow.StateLoader.StateLoader.load()`
	# @used-by :meth:`Df.Harness.Workflow.StateLoader.StateLoader.state_path()`
	# @used-by :meth:`Df.Harness.Workflow.StateUpdater.StateUpdater.update()`
	@property
	def workflow_json(self) -> Path:
		return Path(self.paths_str['workflow_json'])
	# @used-by :func:`Df.Harness.lib.worktree.dfh_prepare_worktrees_base_dir()`
	# @used-by tests/241–260/254.py::T254::t1
	@property
	def worktrees_dir(self) -> Path:
		return Path(self.paths_str['worktrees_dir'])
	# @used-by :meth:`ProjectPaths.to_dict()`
	@staticmethod
	def __path_exists(p_str: str) -> bool:
		return any((Path(m).exists() for m in glob.glob(p_str, recursive=True))) if '*' in p_str or '?' in p_str else Path(p_str).exists()
