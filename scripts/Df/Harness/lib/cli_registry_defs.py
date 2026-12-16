# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Callable
from Df.Harness.lib.cli_input import dfh_add_arg_specs
import argparse
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
ARCH_COMMANDS = frozenset({'arch-abort-dispatch', 'arch-check', 'arch-prepare', 'arch-record-adr-precedent', 'arch-record-review', 'arch-review-input', 'arch-verify-factual-claim'})
LITE_COMMANDS = frozenset({'lite-disable', 'lite-enable', 'lite-status'})
REGISTRY: dict[str, dict] = {}
_LOADED_GROUPS: set[str] = set()
# @used-by :func:`_register_analysis_builtins()`
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def _exec_cli_docs(_args) -> dict:
	return {'valid': True, 'commands': list(dfh_registered_commands()), 'markdown': dfh_render_cli_index()}
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`_register_analysis_builtins()`
# @used-by :func:`_register_runtime_builtins()`
def _handler(name: str) -> Callable:
	# @used-by :func:`_handler()`
	def _invoke(*args, **kwargs):
		from Df.Harness.lib import cli_registry_handlers
		return getattr(cli_registry_handlers, name)(*args, **kwargs)
	return _invoke
# @used-by :func:`_register_builtins()`
def _register_analysis_builtins() -> None:
	dfh_register_command('analysis-check', 'Validate multi-hypothesis /df-analysis structure and Markdown table ban', (('project', {'type': Path}), ('--response-file', {'type': Path, 'required': True, 'help': 'UTF-8 candidate Markdown file, or - for stdin'}), ('--mode', {'choices': ('auto', 'general', 'problem'), 'default': 'auto', 'help': 'Validation mode (default: auto)'})), _handler('dfh_exec_analysis_check'), exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	# 2026-12-14 "Add sanctioned Chrome unpacked extension installer command": https://github.com/dmitry-ai/harness/issues/746
	dfh_register_command('chrome-install-ext', 'Install unpacked Chrome MV3 extensions across user profiles via CDP Extensions.loadUnpacked', (('--check', {'action': 'store_true', 'help': 'Preview discovered profiles, lock state, and installation plan without launching Chrome'}), ('--user-data-dir', {'type': Path, 'help': 'Override Chrome --user-data-dir (default: runtime.json primary profile path)'}), ('--chrome', {'type': Path, 'help': 'Override chrome.exe path (default: paths.json CHROME_EXE)'}), ('--profile', {'action': 'append', 'default': [], 'help': 'Target Chrome profile directory (repeatable; default: all discovered profiles)'}), ('--extension', {'action': 'append', 'default': [], 'help': 'Unpacked extension directory to install (repeatable; default: Df in all profiles, Harness in Default)'})), _handler('dfh_exec_chrome_install_ext'), exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	dfh_register_command('cli-docs', 'Render Markdown command index directly from registered CLI commands', (), _exec_cli_docs)
	dfh_register_command('land-acquire', 'Acquire FIFO landing lease for a Git repository', (('repo', {'type': Path}), ('--owner', {'help': 'Lease owner identifier'}), ('--wait', {'action': 'store_true', 'help': 'Wait reactively in FIFO queue until acquired'}), ('--timeout', {'type': float, 'default': 600.0}), ('--ttl', {'type': float, 'default': 600.0}), ('--poll-interval', {'type': float, 'default': 2.0})), _handler('dfh_exec_land_acquire'))
	dfh_register_command('land-release', 'Release FIFO landing lease for a Git repository', (('repo', {'type': Path}), ('--owner', {'help': 'Lease owner identifier'}), ('--force', {'action': 'store_true'})), _handler('dfh_exec_land_release'))
	dfh_register_command('land-status', 'Inspect FIFO landing lease and queue for a Git repository', (('repo', {'type': Path}),), _handler('dfh_exec_land_status'))
	# 2026-12-16 "Implement MagentoModuleReleaseSpecification and Harness release validation gates": https://github.com/dmitry-ai/harness/issues/766
	dfh_register_command('magento-module-release-check', 'Verify semantic version bump, pushed semver tag, and GitHub Release across Composer magento2-module repositories', (('target', {'nargs': '?', 'type': Path, 'default': Path('.'), 'help': 'Magento root, Harness project root, or Magento module repository'}), ('--module', {'action': 'append', 'default': [], 'help': 'Optional Composer package name, directory name, or path filter; repeatable'}), ('--offline', {'action': 'store_true', 'help': 'Skip GitHub API Release lookup'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_magento_module_release_check'), exit_code_fn=lambda res: 0 if res.get('valid') else 2, text_fn=_handler('dfh_format_magento_module_release_check'))
	dfh_register_command('perf-profile-tests', 'Profile unittest modules in parallel with Popen, sleep, and optional cProfile telemetry', (('target', {'nargs': '?', 'type': Path, 'help': 'Optional tests directory or repo root'}), ('--workers', {'type': int, 'help': 'Worker process count (default: half logical CPUs, 2..6)'}), ('--module-timeout', {'type': float, 'default': 300.0, 'help': 'Per-module timeout in seconds (default: 300)'}), (('-p', '--pattern'), {'default': 'test_*.py', 'help': 'Test filename glob pattern (default: test_*.py)'}), ('--module', {'action': 'append', 'default': [], 'help': 'Optional specific test module filter; repeatable'}), ('--cprofile', {'action': 'store_true', 'help': 'Collect and aggregate cProfile hotspot functions across workers'}), ('--top', {'type': int, 'default': 15, 'help': 'Number of slowest files and tests to rank (default: 15)'}), ('--cprofile-top', {'type': int, 'default': 25, 'help': 'Number of cProfile hotspots to retain (default: 25)'}), ('--output', {'type': Path, 'help': 'Optional output path to persist tab-indented JSON profile'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_perf_profile_tests'), exit_code_fn=lambda res: 0 if res.get('valid') else 1, text_fn=_handler('dfh_format_perf_profile_tests'))
	# 2026-12-07 "Implement hook timing log repository and SQLite millisecond timeline adapter": https://github.com/dmitry-ai/harness/issues/562
	dfh_register_command('perf-timesheet', 'Build deterministic turn chronometry, cache, compaction, and wait telemetry from a trace', (('--trace', {'type': Path, 'help': 'Direct path to Antigravity transcript_full.jsonl or Codex rollout .jsonl'}), ('--conversation', {'help': 'Native conversation UUID (auto-resolved via runtime.json)'}), ('--project', {'type': Path, 'help': 'Project root for --journal-step lookup'}), ('--journal-step', {'type': int, 'help': 'Journal response step number whose Trace metadata identifies the trace'}), ('--summary-db', {'type': Path, 'help': 'Optional path to Antigravity conversation_summaries.db'}), ('--conversation-db', {'type': Path, 'help': 'Optional path to Antigravity conversations/<uuid>.db'}), ('--timing-store', {'type': Path, 'help': 'Optional runtime-snapshots directory containing hook-timings.jsonl'}), ('--turn-start-step', {'type': int, 'help': 'Optional inclusive starting step index'}), ('--turn-end-step', {'type': int, 'help': 'Optional inclusive ending step index'}), ('--top-gaps', {'type': int, 'default': 10, 'help': 'Number of largest inter-step wall gaps to report (default: 10)'}), ('--output', {'type': Path, 'help': 'Optional output path to persist tab-indented JSON telemetry'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_perf_timesheet'), text_fn=_handler('dfh_format_perf_timesheet'))
	# 2026-12-08 "Implement ReadOnlyTurnSpecification and design_draft turn telemetry": https://github.com/dmitry-ai/harness/issues/610
	# 2026-12-10 "Enforce cross-repository DOC-5 issue ownership and problem-metadata conversation binding": https://github.com/dmitry-ai/harness/issues/658
	# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
	dfh_register_command('problem-metadata', 'Build structured # 0 problem metadata with mandatory GitHub Issue key', (('project', {'type': Path}), ('--issue', {'action': 'append', 'default': [], 'help': 'Verified GitHub issue URL (repeatable; mandatory unless --no-issue)'}), ('--no-issue', {'action': 'store_true', 'help': 'Allow null Issue key for non-GitHub workspaces or --verified-clean companion tracks'}), ('--verified-clean', {'action': 'store_true', 'help': 'Permit --no-issue for a verified-clean companion audit track in a GitHub-tracked workspace'}), ('--source-project', {'type': Path, 'help': 'Optional distinct owning project root'}), ('--conversation', {'help': 'Optional native conversation UUID for turn binding'}), ('--mode', {'choices': ('triage_only', 'design_draft'), 'help': 'Optional deferred-design mode for problem metadata'}), ('--format', {'choices': ('json', 'markdown'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_problem_metadata'), text_fn=_handler('dfh_format_problem_metadata'))
	dfh_register_command('rename-project', 'Transactionally rename an Upwork project directory and synchronize indexes, registrations, and journal state', (('project', {'type': Path}), ('--domain', {'help': 'Verified target domain hostname without scheme or www.'}), ('--topic', {'help': 'Human-readable provisional topic title'}), ('--daily-root', {'type': Path, 'help': 'Optional explicit daily proposals root'}), ('--no-register', {'action': 'store_true', 'help': 'Skip native Antigravity/Codex registration sync (testing only)'}), ('--launcher-root', {'type': Path, 'help': 'Optional launcher workspace root whose handed-off turns should be rewritten'})), _handler('dfh_exec_rename_project'), exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	dfh_register_command('repo-tag', 'Allocate or reuse a daily-counter Git tag on a commit and optionally build a verified GitHub blob URL', (('repo', {'type': Path}), ('--commit', {'default': 'HEAD', 'help': 'Commit-ish to tag (default: HEAD)'}), ('--date', {'help': 'Optional YYYY-MM-DD override'}), ('--push', {'action': 'store_true', 'help': 'Push created/existing tag to origin'}), ('--file', {'help': 'Optional repository-relative file path to build a verified GitHub URL'}), ('--lines', {'help': 'Optional line range anchor such as L19-L23'}), ('--anchor', {'help': 'Optional heading anchor for Markdown files'})), _handler('dfh_exec_repo_tag'))
	dfh_register_command('repo-tag-retro', 'Preview or apply chronological daily-counter Git tags across historical issue-closing commits', (('repo', {'type': Path}), ('--apply', {'action': 'store_true', 'help': 'Create planned lightweight tags locally'}), ('--push', {'action': 'store_true', 'help': 'Push tags to origin after applying'}), ('--include-task-groups', {'action': 'store_true', 'help': 'Also tag final commits of reconstructed non-issue task groups'}), ('--extra-commit', {'action': 'append', 'default': [], 'help': 'Additional commit SHA to tag; repeatable'})), _handler('dfh_exec_repo_tag_retro'))
	dfh_register_command('rules-audit', 'Run deterministic offline rules configuration smell audit and optional neutral A.A semantic brief', (('--primary', {'type': Path, 'help': 'Optional Harness code repository path (default: PRIMARY)'}), ('--workspace', {'type': Path, 'help': 'Optional workspace root to inspect auto-loaded AGENTS.md/GEMINI.md'}), ('--semantic-brief', {'action': 'store_true', 'help': 'Generate a neutral read-only A.A semantic audit brief'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_rules_audit'), exit_code_fn=lambda res: 0 if res.get('valid') else 2, text_fn=_handler('dfh_format_rules_audit'))
	dfh_register_command('run-tests', 'Run unittest modules in parallel with fail-fast and per-module watchdog timeout', (('target', {'nargs': '?', 'type': Path, 'help': 'Optional tests directory or repo root'}), ('--workers', {'type': int, 'help': 'Worker process count (default: half logical CPUs, 2..8)'}), ('--module-timeout', {'type': float, 'default': 300.0, 'help': 'Per-module timeout in seconds (default: 300)'}), ('--no-failfast', {'action': 'store_true', 'help': 'Run all modules instead of stopping on first failure'}), (('-p', '--pattern'), {'default': 'test_*.py', 'help': 'Test filename glob pattern (default: test_*.py)'}), ('--module', {'action': 'append', 'default': [], 'help': 'Optional specific test module filter; repeatable'}), ('--runner', {'choices': ('auto', 'unittest', 'pytest'), 'default': 'auto', 'help': 'Test runner backend (default: auto)'}), ('--format', {'choices': ('text', 'json'), 'default': 'text', 'help': 'Output format (default: text)'})), _handler('dfh_exec_run_tests'), exit_code_fn=lambda res: int(res['exit_code']), text_fn=_handler('dfh_format_run_tests'))
	dfh_register_command('runtime-promote', 'Export, validate, and atomically activate an immutable HEAD runtime snapshot with LKG fallback', (('--primary', {'type': Path, 'help': 'Optional Harness code repository path (default: PRIMARY)'}), ('--store-dir', {'type': Path, 'help': 'Optional runtime snapshot store directory'}), ('--keep', {'type': int, 'default': 5, 'help': 'Number of recent releases to retain (default: 5)'})), _handler('dfh_exec_runtime_promote'))
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`dfh_ensure_builtin_plugins()`
def _register_builtins(group: str | None=None) -> None:
	groups = ('core', 'arch', 'lite') if None is group else (group,)
	for g in groups:
		if g in _LOADED_GROUPS:
			continue
		_LOADED_GROUPS.add(g)
		if 'core' == g:
			_register_analysis_builtins()
			_register_runtime_builtins()
		elif 'arch' == g:
			from agent_tools.arch.review_cli import register_arch_commands
			register_arch_commands(dfh_register_command)
		elif 'lite' == g:
			# 2026-12-02 "Implement one-shot lite lease store and user-authorized CLI commands": https://github.com/dmitry-ai/harness/issues/524
			from Df.Harness.Gate.LiteOverrideCli import LiteOverrideCli
			LiteOverrideCli.register_commands(dfh_register_command)
# @used-by :func:`_register_builtins()`
def _register_runtime_builtins() -> None:
	dfh_register_command('runtime-status', 'Inspect active and LKG immutable runtime snapshots', (('--primary', {'type': Path, 'help': 'Optional Harness code repository path (default: PRIMARY)'}), ('--store-dir', {'type': Path, 'help': 'Optional runtime snapshot store directory'})), _handler('dfh_exec_runtime_status'))
	# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
	dfh_register_command('schema-help', 'Print compact JSON or text contract, enums, and minimal example for analysis, blocked-report, experiment, experiment-run, question, question-finish, review, or stage schemas', (('topic', {'choices': ('analysis', 'blocked-report', 'experiment', 'experiment-run', 'question', 'question-finish', 'review', 'stage'), 'help': 'Schema topic'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_schema_help'), exit_code_fn=lambda res: 0 if res.get('valid') else 1, text_fn=_handler('dfh_format_schema_help'))
	dfh_register_command('shadow-replay', 'Replay remaining downstream /upwork-init CLI and hook stages or candidate mutating commands on a workspace-local shadow copy without mutating live files', (('project', {'type': Path, 'help': 'Source project directory to clone and replay'}), ('--conversation', {'help': 'Native conversation UUID to replay (optional with --exec-rename-domain or --command)'}), ('--launcher', {'type': Path, 'help': 'Optional launcher project directory to clone for PreInvocation and Stop Gate handoff checks'}), ('--workspace', {'type': Path, 'help': 'Optional workspace root hosting \ua616/data/scratch/shadow-replay (defaults to project)'}), ('--backend', {'type': Path, 'help': 'Optional explicit native backend directory override'}), ('--response-file', {'type': Path, 'help': 'Optional candidate response file overriding prepared journal reply'}), ('--exec-rename-domain', {'help': 'Execute rename-project --domain <host> inside the shadow copy with isolated native profiles and post-invariant verification'}), ('--command', {'dest': 'command_spec', 'help': 'Execute a candidate Harness CLI command inside the shadow copy with post-invariant verification'}), ('--keep', {'action': 'store_true', 'help': 'Retain workspace-local shadow copy after replay instead of cleaning it up'})), _handler('dfh_exec_shadow_replay'), exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	dfh_register_command('tdd-exempt-mechanical', 'Record an audited turn-scoped mechanical replacement recipe bound to an open GitHub Issue', (('project', {'type': Path}), ('--repo', {'help': 'Optional target repository path or GitHub owner/repo slug (defaults to --issue repo)'}), ('--issue', {'required': True, 'help': 'Open GitHub Issue URL governing this mechanical replacement'}), ('--pattern', {'required': True, 'help': 'Exact literal pattern (or regex with --regex) being replaced'}), ('--replacement', {'required': True, 'help': 'Exact replacement string'}), ('--reason', {'required': True, 'help': 'Audited justification (>= 30 chars) explaining the mechanical replacement scope'}), ('--regex', {'action': 'store_true', 'help': 'Interpret --pattern as a regular expression'}), ('--ignore-case', {'action': 'store_true', 'help': 'Match --pattern case-insensitively'}), ('--conversation', {'help': 'Actual current native conversation UUID; Codex can use CODEX_THREAD_ID'}), ('--turn-key', {'help': 'Optional explicit turn key override'})), _handler('dfh_exec_tdd_exempt_mechanical'))
	dfh_register_command('test-watchdog', 'Run a test command with stdin detached and a hard process-tree watchdog timeout', ((('--timeout', '--module-timeout'), {'dest': 'timeout', 'type': float, 'default': 300.0, 'help': 'Watchdog timeout in seconds (default: 300)'}), ('--cwd', {'type': Path, 'help': 'Optional working directory'}), ('--format', {'choices': ('passthrough', 'json'), 'default': 'passthrough', 'help': 'Output format (default: passthrough)'}), ('cmd', {'nargs': argparse.REMAINDER, 'help': 'Command and arguments to execute under watchdog'})), _handler('dfh_exec_test_watchdog'), exit_code_fn=lambda res: int(res['exit_code']), text_fn=_handler('dfh_format_test_watchdog'))
	dfh_register_command('wait-repo', 'Wait reactively in foreground until a Git repository lease is free and/or working tree is clean', (('repo', {'type': Path}), ('--clean', {'action': 'store_true', 'help': 'Wait until git status --porcelain is empty'}), ('--lease-free', {'action': 'store_true', 'help': 'Wait until FIFO landing lease is free (with PID liveness checks)'}), ('--timeout', {'type': float, 'default': 180.0, 'help': 'Maximum wait seconds before timing out (default: 180)'}), ('--poll', {'type': float, 'default': 1.0, 'help': 'Polling interval in seconds (default: 1.0)'})), _handler('dfh_exec_wait_repo'))
	dfh_register_command('worktree-begin', 'Create an isolated linked git worktree and task branch', (('repo', {'type': Path}), ('--task', {'required': True}), ('--base', {'default': 'main'}), ('--worktrees-dir', {'type': Path})), _handler('dfh_exec_worktree_begin'))
	dfh_register_command('worktree-cleanup', 'Remove a linked git worktree and its merged task branch', (('repo', {'type': Path}), ('target', {'type': Path}), ('--force', {'action': 'store_true'})), _handler('dfh_exec_worktree_cleanup'))
	dfh_register_command('worktree-land', 'Rebase, test once, fast-forward merge, and remove (unless --keep) a task worktree under FIFO lease', (('worktree', {'type': Path}), ('--target', {'default': 'main'}), ('--no-tests', {'action': 'store_true'}), ('--no-tests-reason', {'help': 'Audited justification (>= 30 chars) required when passing --no-tests on an executable diff'}), ('--push', {'action': 'store_true'}), ('--tag', {'action': 'store_true', 'help': 'Assign a daily-counter Git tag on the landed commit and push it when --push is set'}), ('--keep', {'action': 'store_true', 'help': 'Keep the linked worktree and task branch after landing'}), ('--remove', {'action': 'store_true', 'help': 'Remove the linked worktree after landing (default)'}), ('--owner', {}), ('--timeout', {'type': float, 'default': 600.0}), ('--workers', {'type': int})), _handler('dfh_exec_worktree_land'))
	dfh_register_command('worktree-status', 'List linked git worktrees and dirty status for a repository', (('repo', {'type': Path}),), _handler('dfh_exec_worktree_status'))
	dfh_register_command('xref-check', 'Validate navigable cross-reference annotations (@used-by, @uses, @see, @override)', (('repo', {'type': Path}), ('--lang', {'choices': ('all', 'python', 'js', 'java'), 'default': 'all'}), ('--file', {'action': 'append', 'default': []}), ('--format', {'choices': ('json', 'text'), 'default': 'json'})), _handler('dfh_exec_xref_check'), exit_code_fn=lambda res: 0 if res.get('valid') else 2, text_fn=_handler('dfh_format_xref'))
	dfh_register_command('xref-sync', 'Synchronize navigable @used-by and @override/@see cross-reference annotations', (('repo', {'type': Path}), ('--lang', {'choices': ('all', 'python', 'js', 'java'), 'default': 'all'}), ('--dry-run', {'action': 'store_true'}), ('--file', {'action': 'append', 'default': []}), ('--format', {'choices': ('json', 'text'), 'default': 'json'})), _handler('dfh_exec_xref_sync'), text_fn=_handler('dfh_format_xref'))
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`test_arch_review_cli._run_arch_cli()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__add_all_subparsers()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__add_targeted_subparser()`
# @used-by :meth:`test_tdd_mechanical_exemption.MechanicalExemptionTests.test_cli_parser_dispatches_tdd_exempt_mechanical_with_turn_key()`
def dfh_add_registered_parsers(sub, *, target_cmd: str | None=None) -> bool:
	dfh_ensure_builtin_plugins(target_cmd=target_cmd)
	if None is not target_cmd:
		entry = REGISTRY.get(target_cmd)
		r = None is not entry
		if r:
			dfh_add_arg_specs(sub.add_parser(target_cmd, help=entry['help']), entry['specs'])
	else:
		for name, entry in sorted(REGISTRY.items()):
			dfh_add_arg_specs(sub.add_parser(name, help=entry['help']), entry['specs'])
		r = True
	return r
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`dfh_add_registered_parsers()`
# @used-by :func:`dfh_registered_commands()`
# @used-by :func:`dfh_render_cli_index()`
# @used-by :meth:`Df.Harness.Cli.RegistryExecutor.RegistryExecutor.run()`
# @used-by :meth:`test_schema_help_facade.SchemaHelpFacadeTests.test_01_topics_cli_choices_and_lazy_startup_isolation()`
# @used-by :meth:`test_worker_semaphore_and_xdist.WorkerSemaphoreAndXdistTests.test_pytest_worksteal_runner_and_cli_runner_option()`
def dfh_ensure_builtin_plugins(target_cmd: str | None=None) -> None:
	if not REGISTRY:
		_LOADED_GROUPS.clear()
	if None is target_cmd:
		_register_builtins()
	elif target_cmd not in REGISTRY:
		grp = 'arch' if target_cmd in ARCH_COMMANDS else ('lite' if target_cmd in LITE_COMMANDS else 'core')
		_register_builtins(grp)
# @used-by :func:`_register_analysis_builtins()`
# @used-by :func:`_register_builtins()`
# @used-by :func:`_register_runtime_builtins()`
# @used-by :meth:`test_cli_registry.CliRegistryTests.test_dynamic_command_registration_roundtrip()`
def dfh_register_command(name: str, help_text: str, specs: tuple | list, handler: Callable, *, exit_code_fn: Callable | None=None, text_fn: Callable | None=None) -> None:
	REGISTRY[name] = {'help': help_text, 'specs': specs, 'handler': handler, 'exit_code_fn': exit_code_fn, 'text_fn': text_fn}
# @used-by :func:`_exec_cli_docs()`
# @used-by :meth:`test_arch_review_cli.ArchReviewCliTests.test_cli_registry_and_send_message_gate_expose_arch_commands_and_block_verdict_duplication()`
# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_05_cli_commands_registration_and_protocol_parity()`
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
# @used-by :meth:`test_lite_override_store_and_cli.LiteOverrideStoreAndCliTests.test_cli_lite_enable_rejects_unauthorized_and_short_reason()`
# @used-by :meth:`test_repo_tags.RepoTagsTests.test_cli_repo_tag_and_repo_tag_retro_registered()`
# @used-by :meth:`test_repo_wait_and_retry.RepoWaitAndRetryTests.test_wait_repo_cli_and_registry_expose_wait_repo()`
# @used-by :meth:`test_schema_help_and_analysis_merge_m10.SchemaHelpAndAnalysisMergeM10Tests.test_schema_help_command_returns_contract_for_all_topics()`
# @used-by :meth:`test_shadow_replay_m3.ShadowReplayM3Tests.test_exec2_rules_and_readme_document_shadow_replay_gate()`
# @used-by :meth:`test_tdd_mechanical_exemption.MechanicalExemptionTests.test_cli_registration_and_validation_errors()`
def dfh_registered_commands() -> tuple[str, ...]:
	dfh_ensure_builtin_plugins()
	return tuple(sorted(REGISTRY))
# @used-by :func:`_exec_cli_docs()`
# @used-by :meth:`test_cli_registry.CliRegistryTests.test_cli_docs_renders_registered_commands_and_runs_via_cli()`
# @used-by :meth:`test_df_harness_s11_wave2d_cli_cov.DfHarnessS11Wave2dCliCovTests.test_cli_registry_handlers_formatters_and_docs()`
def dfh_render_cli_index() -> str:
	dfh_ensure_builtin_plugins()
	lines = ['# Registered CLI Commands', '']
	for name, entry in sorted(REGISTRY.items()):
		lines.append(f"- `{name}` \u2014 {entry['help']}.  ")
	return '\n'.join(lines) + '\n'