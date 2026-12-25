# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib.cli_input import dfh_load_operation_input
from Df.Harness.lib.path_resolve import dfh_var_value
# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
import os
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`dfh_exec_runtime_promote()`
# @used-by :func:`dfh_exec_runtime_status()`
# @used-by :func:`dfh_exec_shadow_replay()`
# @used-by :mod:`Df.Harness.lib.cli_registry_handlers`
def __getattr__(name: str):
	if 'SnapshotPromoter' == name:
		from Df.Harness.Runtime.SnapshotPromoter import SnapshotPromoter as val
	elif 'ReplayRunner' == name:
		from Df.Harness.Shadow.ReplayRunner import ReplayRunner as val
	elif 'dfh_check_runtime_snapshot' == name:
		from Df.Harness.lib.runtime_snapshot_ops import dfh_check_runtime_snapshot as val
	else:
		raise AttributeError(f'module {__name__!r} has no attribute {name!r}')
	globals()[name] = val
	return val
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-11-28 "Implement hierarchical mixed-turn DOC-5 parser and problem-issue specification": https://github.com/dmitry-ai/harness/issues/428
# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_analysis_check(args: Any) -> dict:
	from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
	from Df.Harness.lib.grounding_md import dfh_markdown_table_issues
	text = dfh_load_operation_input(args, args.response_file).decode('utf-8')
	val_issues, quality = DfAnalysisValidator(text, mode=args.mode, turn_context={'root': getattr(args, 'project', None)}).validate_with_telemetry()
	issues = [*dfh_markdown_table_issues(text), *val_issues]
	return {'valid': not issues, 'mode': args.mode, 'issue_count': len(issues), 'issues': issues, 'analysis_quality': quality}
# 2026-12-21 "Implement backfill-telemetry CLI and clean ephemeral artifacts in H.Meta": https://github.com/dmitry-ai/harness/issues/813
# @used-by :meth:`test_telemetry_backfill_cli.TelemetryBackfillCliTests.test_03_cli_registry_wiring_and_lazy_handler()`
def dfh_exec_backfill_telemetry(args: Any) -> dict:
	from Df.Harness.Perf.TelemetryBackfillCli import TelemetryBackfillCli
	return TelemetryBackfillCli(args.project, dry_run=bool(getattr(args, 'dry_run', False)), limit=int(getattr(args, 'limit', 0) or 0), timing_store=getattr(args, 'timing_store', None)).run()
# 2026-12-14 "Add sanctioned Chrome unpacked extension installer command": https://github.com/dmitry-ai/harness/issues/746
# @used-by :meth:`test_chrome_extension_installer.ChromeExtensionInstallerTests.test_01_paths_declares_chrome_exe_and_cli_registers_chrome_install_ext()`
def dfh_exec_chrome_install_ext(args: Any) -> dict:
	from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
	return ChromeExtensionInstaller(user_data_dir=getattr(args, 'user_data_dir', None), chrome_exe=getattr(args, 'chrome', None), profiles=getattr(args, 'profile', None), extensions=getattr(args, 'extension', None)).install(check=bool(getattr(args, 'check', False)))
# 2026-12-25 "Add workspace-preserving chrome-restart CLI command to Harness": https://github.com/dmitry-ai/harness/issues/917
# @used-by :meth:`test_chrome_workspace_restarter.ChromeWorkspaceRestarterTests.test_01_cli_registers_chrome_restart_and_check_mode_is_read_only()`
def dfh_exec_chrome_restart(args: Any) -> dict:
	from Df.Harness.Text.Browser.ChromeWorkspaceRestarter import ChromeWorkspaceRestarter
	return ChromeWorkspaceRestarter(user_data_dir=getattr(args, 'user_data_dir', None), chrome_exe=getattr(args, 'chrome', None), profiles=getattr(args, 'profile', None), shortcut_dir=getattr(args, 'shortcut_dir', None)).restart(check=bool(getattr(args, 'check', False)), install_ext=bool(getattr(args, 'install_ext', False)), verify_anchor=bool(getattr(args, 'verify_anchor', True)), timeout=float(getattr(args, 'timeout', ChromeWorkspaceRestarter.DEFAULT_TIMEOUT)))
# 2026-12-24 "Add sanctioned Chrome profile settings sync command": https://github.com/dmitry-ai/harness/issues/882
# @used-by :meth:`test_chrome_settings_syncer.ChromeSettingsSyncerTests.test_01_cli_registers_chrome_sync_settings_and_refuses_running_chrome()`
def dfh_exec_chrome_sync_settings(args: Any) -> dict:
	from Df.Harness.Text.Browser.ChromeSettingsSyncer import ChromeSettingsSyncer
	return ChromeSettingsSyncer(user_data_dir=getattr(args, 'user_data_dir', None), chrome_exe=getattr(args, 'chrome', None)).sync(source=str(getattr(args, 'source', 'Default') or 'Default'), target=str(getattr(args, 'target', '') or ''), check=bool(getattr(args, 'check', False)), exclude_prefixes=tuple(getattr(args, 'exclude_prefix', None) or ()), uninstall_exts=tuple(getattr(args, 'uninstall_ext', None) or ()), include_extensions=bool(getattr(args, 'include_extensions', True)))
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
# @used-by :meth:`test_code_outline_and_evidence_excerpt.CodeOutlineAndEvidenceExcerptTests.test_04_cli_registry_registration_live_subprocess_and_independent_of_schema_help()`
def dfh_exec_code_outline(args: Any) -> dict:
	from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
	return CodeOutlineCli.code_outline(args.target, repo_root=getattr(args, 'repo', None))
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
# @used-by :meth:`test_code_outline_and_evidence_excerpt.CodeOutlineAndEvidenceExcerptTests.test_04_cli_registry_registration_live_subprocess_and_independent_of_schema_help()`
def dfh_exec_evidence_excerpt(args: Any) -> dict:
	from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
	return CodeOutlineCli.evidence_excerpt(args.target, project_root=getattr(args, 'project', None), query=str(getattr(args, 'query', '') or ''), max_chars=int(getattr(args, 'max_chars', CodeOutlineCli.DEFAULT_MAX_CHARS)))
# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
# @used-by :meth:`test_github_release_service.GitHubReleaseServiceTests.test_03_edit_and_readback_mismatch_failure()`
def dfh_exec_github_release(args: Any) -> dict:
	from Df.Harness.Git.GitHubReleaseService import GitHubReleaseService
	return GitHubReleaseService.execute_cli(args)
# 2026-12-20 "Implement transactional ArtifactBackfillReconciler and journal-backfill-artifacts CLI": https://github.com/dmitry-ai/harness/issues/792
# @used-by :meth:`test_artifact_backfill_reconciler.ArtifactBackfillReconcilerTests.test_04_idempotence_rollback_on_failure_and_cli_handler()`
def dfh_exec_journal_backfill_artifacts(args: Any) -> dict:
	from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
	return ArtifactBackfillReconciler(args.project, all_steps=bool(getattr(args, 'all', False)), backend=getattr(args, 'backend', None), conversation=getattr(args, 'conversation', None), dry_run=bool(getattr(args, 'dry_run', False)), journal_directory=getattr(args, 'journal', None), platform=getattr(args, 'platform', None), step=getattr(args, 'step', None)).run()
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_land_acquire(args: Any) -> dict:
	from agent_tools.landing_lease import acquire_lease
	return acquire_lease(args.repo, owner=args.owner, wait=bool(args.wait), timeout=args.timeout, ttl=args.ttl, poll_interval=args.poll_interval)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_land_release(args: Any) -> dict:
	from agent_tools.landing_lease import release_lease
	return release_lease(args.repo, owner=args.owner, force=bool(args.force))
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_land_status(args: Any) -> dict:
	from agent_tools.landing_lease import lease_status
	return lease_status(args.repo)
# 2026-12-17 "Add serialized Magento build and deploy CLI orchestrator": https://github.com/dmitry-ai/harness/issues/781
# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
def dfh_exec_magento_deploy(args: Any) -> dict:
	from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
	orch = DeployOrchestrator(args.project, ssh_target=args.ssh_target, remote_dir=args.remote_dir, remote_script=args.remote_script, local_url=args.local_url, locales=args.locale or (), themes=args.theme or (), composer_args=args.composer_arg or (), lock_wait_seconds=args.lock_wait_seconds)
	return orch.deploy(env_name=args.env, mode=args.mode, modules=args.module or (), composer_mode=args.composer_mode, areas=args.area or (), setup_upgrade=bool(args.setup_upgrade), keep_generated=bool(args.keep_generated), di_compile=bool(args.di_compile), skip_static=bool(args.skip_static), cache_flush=bool(args.cache_flush), verify=bool(args.verify), hold_lease=bool(args.hold_lease), urls=args.url or (), asset_urls=args.asset_url or (), allow_replace_git_vendor=bool(args.allow_replace_git_vendor), owner=args.owner, wait=not bool(args.no_wait), timeout=args.timeout, ttl=args.ttl, poll_interval=args.poll_interval, conversation_id=args.conversation, dry_run=bool(args.dry_run), local_url=args.local_url)
# 2026-12-17 "Add serialized Magento build and deploy CLI orchestrator": https://github.com/dmitry-ai/harness/issues/781
# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
def dfh_exec_magento_deploy_lease(args: Any) -> dict:
	from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
	orch = DeployOrchestrator(args.project, ssh_target=args.ssh_target, remote_dir=args.remote_dir)
	return orch.lease_action(args.action, env_name=args.env, owner=args.owner, wait=bool(args.wait), timeout=args.timeout, ttl=args.ttl, poll_interval=args.poll_interval, pid=args.pid, force=bool(args.force), conversation_id=args.conversation)
# 2026-12-16 "Implement MagentoModuleReleaseSpecification and Harness release validation gates": https://github.com/dmitry-ai/harness/issues/766
# @used-by :meth:`test_magento_module_release_gate.MagentoModuleReleaseGateTests.test_06_cli_handler_and_formatter_contract()`
def dfh_exec_magento_module_release_check(args: Any) -> dict:
	from Df.Harness.Git.MagentoModuleReleaseSpecification import MagentoModuleReleaseSpecification
	return MagentoModuleReleaseSpecification().evaluate_target(args.target, module_filters=args.module or (), offline=bool(args.offline))
# 2026-12-17 "Add serialized Magento build and deploy CLI orchestrator": https://github.com/dmitry-ai/harness/issues/781
# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
def dfh_exec_magento_verify_local(args: Any) -> dict:
	from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
	return DeployOrchestrator(args.project).verify_local(urls=args.url or (), asset_urls=args.asset_url or (), evidence_paths=args.evidence or (), http_timeout=args.http_timeout, owner=args.owner, release_lease=bool(args.release_lease), conversation_id=args.conversation)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_perf_profile_tests(args: Any) -> dict:
	from agent_tools.perf.suite_profiler import run_perf_profile_cli
	return run_perf_profile_cli(args)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_perf_timesheet(args: Any) -> dict:
	from agent_tools.perf.timesheet import run_perf_timesheet_cli
	return run_perf_timesheet_cli(args)
# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_problem_metadata(args: Any) -> dict:
	from agent_tools.metadata import build_problem_metadata, render_metadata_header
	meta = build_problem_metadata(issue_url=args.issue, project_root=args.project, source_project_root=args.source_project, allow_no_issue=bool(args.no_issue), mode=getattr(args, 'mode', None), conversation_id=getattr(args, 'conversation', None), verified_clean=bool(getattr(args, 'verified_clean', False)))
	return {'valid': True, 'metadata': meta, 'markdown': render_metadata_header(meta).rstrip('\n') + '\n'}
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_rename_project(args: Any) -> dict:
	from agent_tools.project_rename import rename_project
	return rename_project(args.project, domain=args.domain, topic=args.topic, daily_root=args.daily_root, register_native=False if args.no_register else None, launcher_root=args.launcher_root)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_repo_tag(args: Any) -> dict:
	from agent_tools.repo_tags import run_repo_tag_cli
	return run_repo_tag_cli(args)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_repo_tag_retro(args: Any) -> dict:
	from agent_tools.repo_tags import retro_tag_repo
	return retro_tag_repo(args.repo, apply=bool(args.apply), push=bool(args.push), include_task_groups=bool(args.include_task_groups), extra_commits=list(args.extra_commit or ()))
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_rules_audit(args: Any) -> dict:
	from agent_tools.rules_audit import audit_rules, build_semantic_audit_brief
	from agent_tools.rules_manifest import resolve_rules_primary
	prim = resolve_rules_primary(args.primary, Path(dfh_var_value('HARNESS_CODE')).resolve())
	rep = audit_rules(prim, workspace=args.workspace)
	if args.semantic_brief:
		rep['semantic_brief'] = build_semantic_audit_brief(prim, workspace=args.workspace)
	return rep
# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
# @used-by :meth:`test_run_tests_suite_timeout_forwarding.RunTestsSuiteTimeoutForwardingTests.test_01_run_tests_cli_and_suite_runner_forward_suite_timeout()`
# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_03a_cli_run_tests_worktree_guard_and_verifier_env()`
def dfh_exec_run_tests(args: Any) -> dict:
	from Df.Harness.Gate.FailfastGate import FailfastGate
	eff_target = Path(args.target).resolve() if None is not args.target else (Path(__file__).resolve().parents[4] / 'tests').resolve()
	is_full = (not args.module) and ('*' in str(args.pattern or '') or '?' in str(args.pattern or ''))
	if is_full and '1' != os.environ.get('HARNESS_LAND_VERIFIER') and (not bool(getattr(args, 'force_full_suite', False))) and FailfastGate.is_linked_worktree_path(eff_target):
		msg = 'Manual full test suite run blocked inside linked worktree; run targeted module tests (--module / -k / single file) and delegate the full suite to worktree-land (or pass --force-full-suite).'
		r: dict = {'cancelled_modules': 0, 'elapsed': 0.0, 'error': msg, 'exit_code': 2, 'failed_modules': 0, 'failfast': not args.no_failfast, 'module_durations': {}, 'module_timeout': float(args.module_timeout), 'ok': False, 'passed_modules': 0, 'results': [], 'runner': str(args.runner or 'auto'), 'scheduled_order': [], 'skipped_tests': 0, 'tests_dir': eff_target.as_posix(), 'timed_out_modules': 0, 'total_modules': 0, 'total_tests': 0, 'valid': False, 'workers': int(args.workers or 1)}
	else:
		from agent_tools.suite_runner import run_test_suite
		# 2026-12-24 "Forward --suite-timeout through run-tests CLI and SuiteRunner": https://github.com/dmitry-ai/harness/issues/907
		# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
		r = run_test_suite(args.target, workers=args.workers, module_timeout=args.module_timeout, failfast=not args.no_failfast, pattern=args.pattern, modules=args.module, runner=args.runner, suite_timeout=getattr(args, 'suite_timeout', None), no_module_cache=bool(getattr(args, 'no_module_cache', False)))
	return r
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_runtime_promote(args: Any) -> dict:
	promoter = globals().get('SnapshotPromoter') or __getattr__('SnapshotPromoter')
	primary = args.primary or Path(dfh_var_value('HARNESS_CODE')).resolve()
	return promoter(primary, store_dir=args.store_dir, keep=args.keep).run()
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_runtime_status(args: Any) -> dict:
	check_fn = globals().get('dfh_check_runtime_snapshot') or __getattr__('dfh_check_runtime_snapshot')
	primary = args.primary or Path(dfh_var_value('HARNESS_CODE')).resolve()
	return check_fn(primary, store_dir=args.store_dir)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_schema_help(args: Any) -> dict:
	from agent_tools.schema_help import schema_help_payload
	return schema_help_payload(args.topic)
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_shadow_replay(args: Any) -> dict:
	runner = globals().get('ReplayRunner') or __getattr__('ReplayRunner')
	return runner(args.project, args.conversation, launcher=args.launcher, workspace=args.workspace, platform=args.platform or 'antigravity', backend=args.backend, response_file=args.response_file, keep=bool(args.keep), exec_rename_domain=args.exec_rename_domain, command=args.command_spec).run()
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_tdd_exempt_mechanical(args: Any) -> dict:
	from agent_tools.tdd.mechanical import record_mechanical_exemption
	return record_mechanical_exemption(args.project, repo=args.repo, issue_url=args.issue, pattern=args.pattern, replacement=args.replacement, reason=args.reason, is_regex=bool(args.regex), ignore_case=bool(args.ignore_case), conversation=args.conversation, turn_key=args.turn_key)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_test_watchdog(args: Any) -> dict:
	from agent_tools.watchdog_runner import run_watchdog_cli
	return run_watchdog_cli(args)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_wait_repo(args: Any) -> dict:
	from agent_tools.repo_wait import wait_for_repo
	return wait_for_repo(args.repo, clean=bool(args.clean), lease_free=bool(args.lease_free), timeout=args.timeout, poll_interval=args.poll)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_worktree_begin(args: Any) -> dict:
	from agent_tools.worktree_flow import worktree_begin
	return worktree_begin(args.repo, args.task, base_ref=args.base, worktrees_dir=args.worktrees_dir)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_worktree_cleanup(args: Any) -> dict:
	from agent_tools.worktree_flow import worktree_cleanup
	return worktree_cleanup(args.repo, args.target, force=bool(args.force))
# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
# @used-by :meth:`test_batch_worktree_lander.BatchWorktreeLanderTests.test_03_cli_multi_worktree_dispatch_legacy_namespace_and_dirty_main_multi_branch()`
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
# @used-by :meth:`test_suite_timeout_and_impact_guard.SuiteTimeoutAndImpactGuardTests.test_03_worktree_land_cli_defaults_record_impact_false_and_routes_suite_timeout()`
def dfh_exec_worktree_land(args: Any) -> dict:
	from agent_tools.worktree_flow import worktree_land, worktree_land_batch
	if args.keep and args.remove:
		raise ValueError('Cannot combine --keep and --remove in worktree-land')
	raw = args.worktree
	wts = list(raw) if isinstance(raw, (list, tuple)) else [raw]
	# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	kw = {'no_tests_reason': args.no_tests_reason, 'owner': args.owner, 'push': bool(args.push), 'record_impact': bool(getattr(args, 'record_impact', False)), 'remove': not bool(args.keep), 'run_tests': not args.no_tests, 'suite_timeout': getattr(args, 'suite_timeout', None), 'tag': bool(args.tag), 'target_branch': args.target, 'wait_timeout': args.timeout, 'workers': args.workers}
	bypass_mc = bool(getattr(args, 'no_module_cache', False))
	prev_mc = os.environ.get('HARNESS_NO_MODULE_CACHE')
	if bypass_mc:
		os.environ['HARNESS_NO_MODULE_CACHE'] = '1'
	try:
		r = worktree_land(wts[0], **kw) if 1 == len(wts) else worktree_land_batch(wts, **kw)
	finally:
		if bypass_mc:
			if None is prev_mc:
				os.environ.pop('HARNESS_NO_MODULE_CACHE', None)
			else:
				os.environ['HARNESS_NO_MODULE_CACHE'] = prev_mc
	return r
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_worktree_status(args: Any) -> dict:
	from agent_tools.worktree_flow import worktree_status
	return worktree_status(args.repo)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_xref_check(args: Any) -> dict:
	from agent_tools.xref import run_xref_check
	return run_xref_check(args.repo, lang=args.lang, files=args.file or None)
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_exec_xref_sync(args: Any) -> dict:
	from agent_tools.xref import run_xref_sync
	return run_xref_sync(args.repo, lang=args.lang, apply=not bool(args.dry_run), files=args.file or None)
# 2026-12-17 "Add serialized Magento build and deploy CLI orchestrator": https://github.com/dmitry-ai/harness/issues/781
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
# @used-by :meth:`test_code_outline_and_evidence_excerpt.CodeOutlineAndEvidenceExcerptTests.test_04_cli_registry_registration_live_subprocess_and_independent_of_schema_help()`
def dfh_format_code_outline(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r: str | None = None
	else:
		from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
		r = CodeOutlineCli.format_outline(res)
	return r
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
# @used-by :meth:`test_code_outline_and_evidence_excerpt.CodeOutlineAndEvidenceExcerptTests.test_04_cli_registry_registration_live_subprocess_and_independent_of_schema_help()`
def dfh_format_evidence_excerpt(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r: str | None = None
	else:
		from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
		r = CodeOutlineCli.format_excerpt(res)
	return r
# @used-by :meth:`test_magento_deploy_orchestrator.MagentoDeployOrchestratorTests.test_08_timeout_hold_lease_composer_modes_and_handler_coverage()`
def dfh_format_magento_deploy(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from Df.Harness.Magento.DeployOrchestrator import DeployOrchestrator
		r = DeployOrchestrator.format_text(res)
	return r
# 2026-12-16 "Implement MagentoModuleReleaseSpecification and Harness release validation gates": https://github.com/dmitry-ai/harness/issues/766
# @used-by :meth:`test_magento_module_release_gate.MagentoModuleReleaseGateTests.test_06_cli_handler_and_formatter_contract()`
def dfh_format_magento_module_release_check(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from Df.Harness.Git.MagentoModuleReleaseSpecification import MagentoModuleReleaseSpecification
		r = MagentoModuleReleaseSpecification.format_text(res)
	return r
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_format_perf_profile_tests(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from agent_tools.perf.suite_profiler import format_profile_text
		r = format_profile_text(res)
	return r
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_format_perf_timesheet(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from agent_tools.perf.timesheet import format_timesheet_text
		r = format_timesheet_text(res)
	return r
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_format_problem_metadata(res: dict, args: Any) -> str | None:
	return res['markdown'] if 'markdown' == args.format else None
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_format_rules_audit(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from agent_tools.rules_audit import format_rules_audit_text
		r = format_rules_audit_text(res)
	return r
# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
# @used-by :meth:`test_wave3_xref_and_worktree_guard.Wave3XrefAndWorktreeGuardTests.test_03a_cli_run_tests_worktree_guard_and_verifier_env()`
def dfh_format_run_tests(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	elif res.get('error'):
		r = f"ERROR: {res['error']}\n"
	else:
		from agent_tools.suite_runner import format_text_report
		r = format_text_report(res)
	return r
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_format_schema_help(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from agent_tools.schema_help import format_schema_help_text
		r = format_schema_help_text(res)
	return r
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_format_test_watchdog(_res: dict, args: Any) -> str | None:
	return None if 'json' == args.format else ''
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_format_xref(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from agent_tools.xref import format_xref_text
		r = format_xref_text(res)
	return r