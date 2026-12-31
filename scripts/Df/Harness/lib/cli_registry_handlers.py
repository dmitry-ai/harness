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
# @used-by unused
def dfh_exec_analysis_check(args: Any) -> dict:
	from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
	from Df.Harness.lib.grounding_md import dfh_markdown_table_issues
	text = dfh_load_operation_input(args, args.response_file).decode('utf-8')
	val_issues, quality = DfAnalysisValidator(text, mode=args.mode, turn_context={'root': getattr(args, 'project', None)}).validate_with_telemetry()
	issues = [*dfh_markdown_table_issues(text), *val_issues]
	return {'valid': not issues, 'mode': args.mode, 'issue_count': len(issues), 'issues': issues, 'analysis_quality': quality}
# 2026-12-21 "Implement backfill-telemetry CLI and clean ephemeral artifacts in H.Meta": https://github.com/dmitry-ai/harness/issues/813
# @used-by unused
def dfh_exec_backfill_telemetry(args: Any) -> dict:
	from Df.Harness.Perf.TelemetryBackfillCli import TelemetryBackfillCli
	return TelemetryBackfillCli(args.project, dry_run=bool(getattr(args, 'dry_run', False)), limit=int(getattr(args, 'limit', 0) or 0), timing_store=getattr(args, 'timing_store', None)).run()
# 2026-12-14 "Add sanctioned Chrome unpacked extension installer command": https://github.com/dmitry-ai/harness/issues/746
# @used-by unused
def dfh_exec_chrome_install_ext(args: Any) -> dict:
	from Df.Harness.Text.Browser.ChromeExtensionInstaller import ChromeExtensionInstaller
	return ChromeExtensionInstaller(user_data_dir=getattr(args, 'user_data_dir', None), chrome_exe=getattr(args, 'chrome', None), profiles=getattr(args, 'profile', None), extensions=getattr(args, 'extension', None)).install(check=bool(getattr(args, 'check', False)))
# 2026-12-25 "Add workspace-preserving chrome-restart CLI command to Harness": https://github.com/dmitry-ai/harness/issues/917
# @used-by unused
def dfh_exec_chrome_restart(args: Any) -> dict:
	from Df.Harness.Text.Browser.ChromeWorkspaceRestarter import ChromeWorkspaceRestarter
	return ChromeWorkspaceRestarter(user_data_dir=getattr(args, 'user_data_dir', None), chrome_exe=getattr(args, 'chrome', None), profiles=getattr(args, 'profile', None), shortcut_dir=getattr(args, 'shortcut_dir', None)).restart(check=bool(getattr(args, 'check', False)), install_ext=bool(getattr(args, 'install_ext', False)), verify_anchor=bool(getattr(args, 'verify_anchor', True)), timeout=float(getattr(args, 'timeout', ChromeWorkspaceRestarter.DEFAULT_TIMEOUT)))
# 2026-12-24 "Add sanctioned Chrome profile settings sync command": https://github.com/dmitry-ai/harness/issues/882
# @used-by unused
def dfh_exec_chrome_sync_settings(args: Any) -> dict:
	from Df.Harness.Text.Browser.ChromeSettingsSyncer import ChromeSettingsSyncer
	return ChromeSettingsSyncer(user_data_dir=getattr(args, 'user_data_dir', None), chrome_exe=getattr(args, 'chrome', None)).sync(source=str(getattr(args, 'source', 'Default') or 'Default'), target=str(getattr(args, 'target', '') or ''), check=bool(getattr(args, 'check', False)), exclude_prefixes=tuple(getattr(args, 'exclude_prefix', None) or ()), uninstall_exts=tuple(getattr(args, 'uninstall_ext', None) or ()), include_extensions=bool(getattr(args, 'include_extensions', True)))
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
# @used-by tests/181–200/186.py::T186::t2
def dfh_exec_code_outline(args: Any) -> dict:
	from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
	# 2026-12-30 "Fix single-target limitation in code-outline CLI":
	# https://github.com/dmitry-ai/harness/issues/1413
	raw = args.target
	targets = list(raw) if isinstance(raw, (list, tuple)) else [raw]
	return CodeOutlineCli.code_outline_batch(targets, repo_root=getattr(args, 'repo', None))
# 2026-12-29
# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
# https://github.com/dmitry-ai/harness/issues/1291
# @used-by tests/141–160/149.py::T149::t4
# @used-by tests/141–160/149.py::T149::t5
def dfh_exec_control_plane_status(args: Any) -> dict:
	from Df.Harness.Model.ControlPlaneHealthAuditor import ControlPlaneHealthAuditor
	return ControlPlaneHealthAuditor.audit(project=getattr(args, 'project', None), run_canary=bool(getattr(args, 'run_canary', False)), opts={'platform': getattr(args, 'platform', None)})
# 2026-12-30
# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
# https://github.com/dmitry-ai/harness/issues/1332
# @used-by tests/161–180/168.py::T168::t8
def dfh_exec_discourse_article(args: Any) -> dict:
	from Df.Harness.Text.Browser.DiscourseArticleClient import DiscourseArticleClient
	return DiscourseArticleClient.execute_cli(args)
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
# @used-by unused
def dfh_exec_evidence_excerpt(args: Any) -> dict:
	from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
	return CodeOutlineCli.evidence_excerpt(args.target, project_root=getattr(args, 'project', None), query=str(getattr(args, 'query', '') or ''), max_chars=int(getattr(args, 'max_chars', CodeOutlineCli.DEFAULT_MAX_CHARS)))
# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
# @used-by unused
def dfh_exec_github_release(args: Any) -> dict:
	from Df.Harness.Git.GitHubReleaseService import GitHubReleaseService
	return GitHubReleaseService.execute_cli(args)
# 2026-12-20 "Implement transactional ArtifactBackfillReconciler and journal-backfill-artifacts CLI": https://github.com/dmitry-ai/harness/issues/792
# @used-by unused
def dfh_exec_journal_backfill_artifacts(args: Any) -> dict:
	from Df.Harness.Journal.ArtifactBackfillReconciler import ArtifactBackfillReconciler
	return ArtifactBackfillReconciler(args.project, all_steps=bool(getattr(args, 'all', False)), backend=getattr(args, 'backend', None), conversation=getattr(args, 'conversation', None), dry_run=bool(getattr(args, 'dry_run', False)), journal_directory=getattr(args, 'journal', None), platform=getattr(args, 'platform', None), step=getattr(args, 'step', None)).run()
# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
# @used-by tests/61–80/64.py::T64::t6
def dfh_exec_journal_restore_conflict(args: Any) -> dict:
	from Df.Harness.Journal.ConflictStepRestorer import ConflictStepRestorer
	from Df.Harness.lib.cli_input import dfh_consume_scratch_input
	raw = dfh_load_operation_input(args, args.response_file)
	dry_run = bool(getattr(args, 'dry_run', False))
	opts = {'dry_run': dry_run, 'issues_closed': tuple(getattr(args, 'issue_closed', None) or ()), 'issues_created': tuple(getattr(args, 'issue_created', None) or ()), 'journal_directory': getattr(args, 'journal', None), 'sync_title': bool(getattr(args, 'sync_title', False))}
	res = ConflictStepRestorer(args.project, str(args.turn_key), raw.decode('utf-8'), opts).run()
	return res if dry_run else dfh_consume_scratch_input(args, args.response_file, raw, res)
# @used-by unused
def dfh_exec_land_acquire(args: Any) -> dict:
	from agent_tools.landing_lease import acquire_lease
	return acquire_lease(args.repo, owner=args.owner, wait=bool(args.wait), timeout=args.timeout, ttl=args.ttl, poll_interval=args.poll_interval)
# @used-by unused
def dfh_exec_land_release(args: Any) -> dict:
	from agent_tools.landing_lease import release_lease
	return release_lease(args.repo, owner=args.owner, force=bool(args.force))
# @used-by unused
def dfh_exec_land_status(args: Any) -> dict:
	from agent_tools.landing_lease import lease_status
	return lease_status(args.repo)
# 2026-12-30
# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
# https://github.com/dmitry-ai/harness/issues/1437
# @used-by unused
# @uses :meth:`Df.Apps.Magento.Common.CoreHelperCatalog.CoreHelperCatalog.exec_cli()`
def dfh_exec_magento_core_search(args: Any) -> dict:
	from Df.Harness.App.AppRegistry import AppRegistry
	return AppRegistry.load_symbol('magento', 'core_helper_catalog').exec_cli(args)
# 2026-12-17 "Add serialized Magento build and deploy CLI orchestrator": https://github.com/dmitry-ai/harness/issues/781
# @used-by tests/1–20/17.py::T17::t3
def dfh_exec_magento_deploy(args: Any) -> dict:
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	from Df.Harness.App.AppRegistry import AppRegistry
	return AppRegistry.load_symbol('magento', 'cli_adapter').exec_deploy(args)
# 2026-12-17 "Add serialized Magento build and deploy CLI orchestrator": https://github.com/dmitry-ai/harness/issues/781
# @used-by tests/1–20/17.py::T17::t4
def dfh_exec_magento_deploy_lease(args: Any) -> dict:
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	from Df.Harness.App.AppRegistry import AppRegistry
	return AppRegistry.load_symbol('magento', 'cli_adapter').exec_deploy_lease(args)
# 2026-12-27
# "Implement IdeaPhpInspectionRunner CLI verifier":
# https://github.com/dmitry-ai/harness/issues/1094
# @used-by tests/81–100/94.py::T94::t1
# @uses :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.exec_cli()`
def dfh_exec_magento_idea_inspect(args: Any) -> dict:
	from Df.Harness.App.AppRegistry import AppRegistry
	return AppRegistry.load_symbol('magento', 'idea_php_inspection_runner').exec_cli(args)
# 2026-12-16 "Implement MagentoModuleReleaseSpecification and Harness release validation gates": https://github.com/dmitry-ai/harness/issues/766
# @used-by tests/1–20/17.py::T17::t6
def dfh_exec_magento_module_release_check(args: Any) -> dict:
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	from Df.Harness.App.AppRegistry import AppRegistry
	return AppRegistry.load_symbol('magento', 'cli_adapter').exec_module_release_check(args)
# 2026-12-29
# "Implement fast cached magento-phpstan-check CLI adapter":
# https://github.com/dmitry-ai/harness/issues/1262
# @used-by tests/121–140/134.py::T134::t1
# @uses :meth:`Df.Apps.Magento.Verify.PhpStanRunner.PhpStanRunner.exec_cli()`
def dfh_exec_magento_phpstan_check(args: Any) -> dict:
	from Df.Harness.App.AppRegistry import AppRegistry
	return AppRegistry.load_symbol('magento', 'phpstan_runner').exec_cli(args)
# 2026-12-27
# "Implement PhpUnitDurationGate CLI verifier":
# https://github.com/dmitry-ai/harness/issues/1090
# @used-by tests/81–100/92.py::T92::t1
# @uses :meth:`Df.Apps.Magento.Verify.PhpUnitDurationGate.PhpUnitDurationGate.exec_cli()`
def dfh_exec_magento_phpunit_check(args: Any) -> dict:
	from Df.Harness.App.AppRegistry import AppRegistry
	return AppRegistry.load_symbol('magento', 'phpunit_duration_gate').exec_cli(args)
# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
# @used-by tests/1–20/17.py::T17::t5
def dfh_exec_magento_sync(args: Any) -> dict:
	from Df.Harness.App.AppRegistry import AppRegistry
	return AppRegistry.load_symbol('magento', 'cli_adapter').exec_sync(args)
# 2026-12-27
# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
# https://github.com/dmitry-ai/harness/issues/1101
# @used-by tests/101–120/101.py::T101::t1
# @uses :meth:`Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer.Mage2ProWorkspaceSynchronizer.exec_cli()`
def dfh_exec_magento_sync_mage2pro(args: Any) -> dict:
	from Df.Harness.App.AppRegistry import AppRegistry
	return AppRegistry.load_symbol('magento', 'mage2pro_workspace_synchronizer').exec_cli(args)
# 2026-12-17 "Add serialized Magento build and deploy CLI orchestrator": https://github.com/dmitry-ai/harness/issues/781
# @used-by tests/1–20/17.py::T17::t13
def dfh_exec_magento_verify_local(args: Any) -> dict:
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	from Df.Harness.App.AppRegistry import AppRegistry
	return AppRegistry.load_symbol('magento', 'cli_adapter').exec_verify_local(args)
# @used-by unused
def dfh_exec_perf_profile_tests(args: Any) -> dict:
	from agent_tools.perf.suite_profiler import run_perf_profile_cli
	return run_perf_profile_cli(args)
# @used-by unused
def dfh_exec_perf_timesheet(args: Any) -> dict:
	from agent_tools.perf.timesheet import run_perf_timesheet_cli
	return run_perf_timesheet_cli(args)
# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
# @used-by unused
def dfh_exec_problem_metadata(args: Any) -> dict:
	from agent_tools.metadata import build_problem_metadata, render_metadata_header
	meta = build_problem_metadata(issue_url=args.issue, project_root=args.project, source_project_root=args.source_project, allow_no_issue=bool(args.no_issue), mode=getattr(args, 'mode', None), conversation_id=getattr(args, 'conversation', None), verified_clean=bool(getattr(args, 'verified_clean', False)))
	return {'valid': True, 'metadata': meta, 'markdown': render_metadata_header(meta).rstrip('\n') + '\n'}
# @used-by unused
def dfh_exec_rename_project(args: Any) -> dict:
	from agent_tools.project_rename import rename_project
	return rename_project(args.project, domain=args.domain, topic=args.topic, daily_root=args.daily_root, register_native=False if args.no_register else None, launcher_root=args.launcher_root)
# @used-by unused
def dfh_exec_repo_tag(args: Any) -> dict:
	from agent_tools.repo_tags import run_repo_tag_cli
	return run_repo_tag_cli(args)
# @used-by unused
def dfh_exec_repo_tag_retro(args: Any) -> dict:
	from agent_tools.repo_tags import retro_tag_repo
	return retro_tag_repo(args.repo, apply=bool(args.apply), push=bool(args.push), include_task_groups=bool(args.include_task_groups), extra_commits=list(args.extra_commit or ()))
# @used-by unused
def dfh_exec_rules_audit(args: Any) -> dict:
	from agent_tools.rules_audit import audit_rules, build_semantic_audit_brief
	from agent_tools.rules_manifest import resolve_rules_primary
	prim = resolve_rules_primary(args.primary, Path(dfh_var_value('HARNESS_CODE')).resolve())
	rep = audit_rules(prim, workspace=args.workspace)
	if args.semantic_brief:
		rep['semantic_brief'] = build_semantic_audit_brief(prim, workspace=args.workspace)
	return rep
# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
# @used-by unused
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
# @used-by unused
def dfh_exec_runtime_promote(args: Any) -> dict:
	promoter = globals().get('SnapshotPromoter') or __getattr__('SnapshotPromoter')
	primary = args.primary or Path(dfh_var_value('HARNESS_CODE')).resolve()
	return promoter(primary, store_dir=args.store_dir, keep=args.keep).run()
# @used-by unused
def dfh_exec_runtime_status(args: Any) -> dict:
	check_fn = globals().get('dfh_check_runtime_snapshot') or __getattr__('dfh_check_runtime_snapshot')
	primary = args.primary or Path(dfh_var_value('HARNESS_CODE')).resolve()
	return check_fn(primary, store_dir=args.store_dir)
# @used-by unused
def dfh_exec_schema_help(args: Any) -> dict:
	from agent_tools.schema_help import schema_help_payload
	return schema_help_payload(args.topic)
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by unused
def dfh_exec_shadow_replay(args: Any) -> dict:
	runner = globals().get('ReplayRunner') or __getattr__('ReplayRunner')
	return runner(args.project, args.conversation, launcher=args.launcher, workspace=args.workspace, platform=args.platform or 'antigravity', backend=args.backend, response_file=args.response_file, keep=bool(args.keep), exec_rename_domain=args.exec_rename_domain, command=args.command_spec).run()
# @used-by unused
def dfh_exec_tdd_exempt_mechanical(args: Any) -> dict:
	from agent_tools.tdd.mechanical import record_mechanical_exemption
	return record_mechanical_exemption(args.project, repo=args.repo, issue_url=args.issue, pattern=args.pattern, replacement=args.replacement, reason=args.reason, is_regex=bool(args.regex), ignore_case=bool(args.ignore_case), conversation=args.conversation, turn_key=args.turn_key)
# @used-by unused
def dfh_exec_test_watchdog(args: Any) -> dict:
	from agent_tools.watchdog_runner import run_watchdog_cli
	return run_watchdog_cli(args)
# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
# @used-by unused
def dfh_exec_turn_sanitize(args: Any) -> dict:
	from Df.Harness.Journal.TurnSanitizer import TurnSanitizer
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	return TurnSanitizer(args.project, min_age_hours=float(args.min_age_hours), apply=bool(args.apply), exclude_cids=tuple(args.exclude_conversation or ()), journal_directory=getattr(args, 'journal', None)).run(prune_idle=bool(getattr(args, 'prune_idle', False)))
# @used-by unused
def dfh_exec_wait_repo(args: Any) -> dict:
	from agent_tools.repo_wait import wait_for_repo
	return wait_for_repo(args.repo, clean=bool(args.clean), lease_free=bool(args.lease_free), timeout=args.timeout, poll_interval=args.poll)
# @used-by unused
def dfh_exec_worktree_begin(args: Any) -> dict:
	from agent_tools.worktree_flow import worktree_begin
	res = worktree_begin(args.repo, args.task, base_ref=args.base, worktrees_dir=args.worktrees_dir)
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	if bool(getattr(args, 'include_code_rules', False)):
		from Df.Harness.Git.WorktreeCreator import WorktreeCreator
		res = WorktreeCreator.attach_code_rules(res, include_code_rules=True)
	return res
# @used-by unused
def dfh_exec_worktree_cleanup(args: Any) -> dict:
	from agent_tools.worktree_flow import worktree_cleanup
	return worktree_cleanup(args.repo, args.target, force=bool(args.force))
# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
# @used-by tests/121–140/139.py::T139::t12
def dfh_exec_worktree_land(args: Any) -> dict:
	# 2026-12-29
	# "Expose resumable cooperative worktree-land CLI ticket options":
	# https://github.com/dmitry-ai/harness/issues/1273
	from agent_tools.worktree_flow import dispatch_worktree_land
	return dispatch_worktree_land(args)
# @used-by unused
def dfh_exec_worktree_status(args: Any) -> dict:
	from agent_tools.worktree_flow import worktree_status
	return worktree_status(args.repo)
# @used-by unused
def dfh_exec_xref_check(args: Any) -> dict:
	from agent_tools.xref import run_xref_check
	return run_xref_check(args.repo, lang=args.lang, files=args.file or None)
# @used-by unused
def dfh_exec_xref_sync(args: Any) -> dict:
	from agent_tools.xref import run_xref_sync
	return run_xref_sync(args.repo, lang=args.lang, apply=not bool(args.dry_run), files=args.file or None)
# 2026-12-17 "Add serialized Magento build and deploy CLI orchestrator": https://github.com/dmitry-ai/harness/issues/781
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
# @used-by tests/181–200/186.py::T186::t2
def dfh_format_code_outline(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r: str | None = None
	else:
		from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
		r = CodeOutlineCli.format_outline(res)
	return r
# 2026-12-29
# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
# https://github.com/dmitry-ai/harness/issues/1291
# @used-by tests/141–160/149.py::T149::t4
def dfh_format_control_plane_status(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r: str | None = None
	else:
		from Df.Harness.Model.ControlPlaneHealthAuditor import ControlPlaneHealthAuditor
		r = ControlPlaneHealthAuditor.format_text(res)
	return r
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
# @used-by unused
def dfh_format_evidence_excerpt(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r: str | None = None
	else:
		from Df.Harness.Analysis.CodeOutlineCli import CodeOutlineCli
		r = CodeOutlineCli.format_excerpt(res)
	return r
# 2026-12-30
# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
# https://github.com/dmitry-ai/harness/issues/1437
# @used-by unused
# @uses :meth:`Df.Apps.Magento.Common.CoreHelperCatalog.CoreHelperCatalog.format_text()`
def dfh_format_magento_core_search(res: dict, args: Any) -> str | None:
	from Df.Harness.App.AppRegistry import AppRegistry
	return None if 'json' == args.format else AppRegistry.load_symbol('magento', 'core_helper_catalog').format_text(res, args)
# @used-by tests/1–20/17.py::T17::t11
def dfh_format_magento_deploy(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
		from Df.Harness.App.AppRegistry import AppRegistry
		r = AppRegistry.load_symbol('magento', 'cli_adapter').format_deploy_text(res, args)
	return r
# 2026-12-27
# "Implement IdeaPhpInspectionRunner CLI verifier":
# https://github.com/dmitry-ai/harness/issues/1094
# @used-by tests/81–100/94.py::T94::t1
# @uses :meth:`Df.Apps.Magento.Verify.IdeaPhpInspectionRunner.IdeaPhpInspectionRunner.format_text()`
def dfh_format_magento_idea_inspect(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from Df.Harness.App.AppRegistry import AppRegistry
		r = AppRegistry.load_symbol('magento', 'idea_php_inspection_runner').format_text(res, args)
	return r
# 2026-12-16 "Implement MagentoModuleReleaseSpecification and Harness release validation gates": https://github.com/dmitry-ai/harness/issues/766
# @used-by tests/1–20/17.py::T17::t6
def dfh_format_magento_module_release_check(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
		from Df.Harness.App.AppRegistry import AppRegistry
		r = AppRegistry.load_symbol('magento', 'cli_adapter').format_module_release_text(res, args)
	return r
# 2026-12-29
# "Implement fast cached magento-phpstan-check CLI adapter":
# https://github.com/dmitry-ai/harness/issues/1262
# @used-by tests/121–140/134.py::T134::t1
# @uses :meth:`Df.Apps.Magento.Verify.PhpStanRunner.PhpStanRunner.format_text()`
def dfh_format_magento_phpstan_check(res: dict, args: Any) -> str | None:
	from Df.Harness.App.AppRegistry import AppRegistry
	return None if 'json' == args.format else AppRegistry.load_symbol('magento', 'phpstan_runner').format_text(res, args)
# 2026-12-27
# "Implement PhpUnitDurationGate CLI verifier":
# https://github.com/dmitry-ai/harness/issues/1090
# @used-by tests/81–100/92.py::T92::t1
# @uses :meth:`Df.Apps.Magento.Verify.PhpUnitDurationGate.PhpUnitDurationGate.format_text()`
def dfh_format_magento_phpunit_check(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from Df.Harness.App.AppRegistry import AppRegistry
		r = AppRegistry.load_symbol('magento', 'phpunit_duration_gate').format_text(res, args)
	return r
# 2026-12-27
# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
# https://github.com/dmitry-ai/harness/issues/1101
# @used-by tests/101–120/101.py::T101::t1
# @uses :meth:`Df.Apps.Magento.Sync.Mage2ProWorkspaceSynchronizer.Mage2ProWorkspaceSynchronizer.format_text()`
def dfh_format_magento_sync_mage2pro(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from Df.Harness.App.AppRegistry import AppRegistry
		r = AppRegistry.load_symbol('magento', 'mage2pro_workspace_synchronizer').format_text(res, args)
	return r
# @used-by unused
def dfh_format_perf_profile_tests(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from agent_tools.perf.suite_profiler import format_profile_text
		r = format_profile_text(res)
	return r
# @used-by unused
def dfh_format_perf_timesheet(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from agent_tools.perf.timesheet import format_timesheet_text
		r = format_timesheet_text(res)
	return r
# @used-by unused
def dfh_format_problem_metadata(res: dict, args: Any) -> str | None:
	return res['markdown'] if 'markdown' == args.format else None
# @used-by unused
def dfh_format_rules_audit(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from agent_tools.rules_audit import format_rules_audit_text
		r = format_rules_audit_text(res)
	return r
# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
# @used-by unused
def dfh_format_run_tests(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	elif res.get('error'):
		r = f"ERROR: {res['error']}\n"
	else:
		from agent_tools.suite_runner import format_text_report
		r = format_text_report(res)
	return r
# @used-by unused
def dfh_format_schema_help(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from agent_tools.schema_help import format_schema_help_text
		r = format_schema_help_text(res)
	return r
# @used-by unused
def dfh_format_test_watchdog(_res: dict, args: Any) -> str | None:
	return None if 'json' == args.format else ''
# @used-by unused
def dfh_format_xref(res: dict, args: Any) -> str | None:
	if 'json' == args.format:
		r = None
	else:
		from agent_tools.xref import format_xref_text
		r = format_xref_text(res)
	return r