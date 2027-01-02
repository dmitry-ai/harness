# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Callable
from Df.Harness.lib.cli_input import dfh_add_arg_specs
import argparse
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
# 2026-12-22 "Implement bounded warm delta continuation for arch-auditor": https://github.com/dmitry-ai/harness/issues/819
# 2026-12-22 "Implement sterile strategic pivot packaging and atomic worktree rollback": https://github.com/dmitry-ai/harness/issues/826
ARCH_COMMANDS = frozenset({'arch-abort-dispatch', 'arch-check', 'arch-dispatch', 'arch-pivot-builder-prompt', 'arch-pivot-input', 'arch-prepare', 'arch-prepare-pivot', 'arch-record-adr-precedent', 'arch-record-pivot', 'arch-record-review', 'arch-review-input', 'arch-verify-factual-claim'})
# 2026-12-31
# "Add lazy atomicity-audit CLI via AtomicityAuditCli": https://github.com/dmitry-ai/harness/issues/1482
ATOMICITY_COMMANDS = frozenset({'atomicity-audit'})
# 2026-12-30
# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
# https://github.com/dmitry-ai/harness/issues/1325
BROWSER_INTERACT_COMMANDS = frozenset({'browser-interact'})
# 2026-12-28
# "Implement Emergency Mode CLI commands and lazy registry wiring":
# https://github.com/dmitry-ai/harness/issues/1154
EMERGENCY_COMMANDS = frozenset({'emergency-disable', 'emergency-enable', 'emergency-status'})
# 2026-12-29
# "Implement FreestyleOverrideStore policy preset and CLI":
# https://github.com/dmitry-ai/harness/issues/1283
FREESTYLE_COMMANDS = frozenset({'freestyle-disable', 'freestyle-enable', 'freestyle-status'})
# 2027-01-02
# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
# https://github.com/dmitry-ai/harness/issues/1683
GC_COMMANDS = frozenset({'gc'})
# 2027-01-01
# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
# https://github.com/dmitry-ai/harness/issues/1623
GIT_BLAME_COMMANDS = frozenset({'git-blame-scope'})
# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
IDEA_COMMANDS = frozenset({'idea-apply', 'idea-audit', 'idea-detect'})
# 2026-12-30
# "Add lazy journal-resolve and journal-read CLI commands":
# https://github.com/dmitry-ai/harness/issues/1416
# 2027-01-01
# "Implement transactional journal-reunite-turn command for split turns":
# https://github.com/dmitry-ai/harness/issues/1613
JOURNAL_COMMANDS = frozenset({'journal-read', 'journal-resolve', 'journal-reunite-turn'})
LITE_COMMANDS = frozenset({'lite-disable', 'lite-enable', 'lite-status'})
# 2026-12-31
# "Add unicode-literal-fix CLI via LiteralUnicodeFixer": https://github.com/dmitry-ai/harness/issues/1506
LITERAL_UNICODE_COMMANDS = frozenset({'unicode-literal-fix'})
# 2026-12-29
# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
# https://github.com/dmitry-ai/harness/issues/1247
MEMBER_ORDER_COMMANDS = frozenset({'member-order-fix'})
# 2027-01-02
# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
# https://github.com/dmitry-ai/harness/issues/1691
MIGRATE_COMMANDS = frozenset({'audit-v3', 'migrate-v3'})
REGISTRY: dict[str, dict] = {}
# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
WAF_COMMANDS = frozenset({'sucuri-waf'})
# 2026-12-28
# "Implement Emergency Mode CLI commands and lazy registry wiring":
# https://github.com/dmitry-ai/harness/issues/1154
# 2026-12-29
# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
# https://github.com/dmitry-ai/harness/issues/1247
# 2026-12-29
# "Implement FreestyleOverrideStore policy preset and CLI":
# https://github.com/dmitry-ai/harness/issues/1283
# 2026-12-30
# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
# https://github.com/dmitry-ai/harness/issues/1325
# 2026-12-30
# "Add lazy journal-resolve and journal-read CLI commands":
# https://github.com/dmitry-ai/harness/issues/1416
# 2026-12-31
# "Add lazy atomicity-audit CLI via AtomicityAuditCli": https://github.com/dmitry-ai/harness/issues/1482
# "Add unicode-literal-fix CLI via LiteralUnicodeFixer": https://github.com/dmitry-ai/harness/issues/1506
# 2027-01-01
# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
# https://github.com/dmitry-ai/harness/issues/1623
# 2027-01-02
# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
# https://github.com/dmitry-ai/harness/issues/1683
# 2027-01-02
# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
# https://github.com/dmitry-ai/harness/issues/1691
_GROUP_COMMANDS = (('arch', ARCH_COMMANDS), ('atomicity', ATOMICITY_COMMANDS), ('browser_interact', BROWSER_INTERACT_COMMANDS), ('emergency', EMERGENCY_COMMANDS), ('freestyle', FREESTYLE_COMMANDS), ('gc', GC_COMMANDS), ('git_blame', GIT_BLAME_COMMANDS), ('idea', IDEA_COMMANDS), ('journal', JOURNAL_COMMANDS), ('lite', LITE_COMMANDS), ('literal_unicode', LITERAL_UNICODE_COMMANDS), ('member_order', MEMBER_ORDER_COMMANDS), ('migrate', MIGRATE_COMMANDS), ('waf', WAF_COMMANDS))
_LOADED_GROUPS: set[str] = set()
# @used-by :func:`_register_analysis_builtins()`
def _exec_cli_docs(_args) -> dict:
	return {'valid': True, 'commands': list(dfh_registered_commands()), 'markdown': dfh_render_cli_index()}
# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
# @used-by :func:`_register_analysis_builtins()`
# @used-by :func:`_register_browser_builtins()`
# @used-by :func:`_register_magento_builtins()`
# @used-by :func:`_register_runtime_builtins()`
def _exit_if_valid(res: dict) -> int:
	return 0 if res.get('valid') else 2
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`_register_analysis_builtins()`
# @used-by :func:`_register_browser_builtins()`
# @used-by :func:`_register_magento_builtins()`
# @used-by :func:`_register_runtime_builtins()`
def _handler(name: str) -> Callable:
	# @used-by :func:`_handler()`
	def _invoke(*args, **kwargs):
		from Df.Harness.lib import cli_registry_handlers
		return getattr(cli_registry_handlers, name)(*args, **kwargs)
	return _invoke
# 2026-12-31
# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
# https://github.com/dmitry-ai/harness/issues/1456
# @used-by :func:`_register_magento_builtins()`
def _magento_ep(ep: str, meth: str, *, text_only: bool=False) -> Callable:
	# @used-by :func:`_magento_ep()`
	def _call(*call_args):
		if text_only and 2 <= len(call_args) and 'json' == getattr(call_args[1], 'format', 'json'):
			r = None
		else:
			from Df.Harness.App.AppRegistry import AppRegistry
			r = getattr(AppRegistry.load_symbol('magento', ep), meth)(*call_args)
		return r
	return _call
# @used-by :func:`_register_lazy_group()`
def _register_analysis_builtins() -> None:
	dfh_register_command('analysis-check', 'Validate multi-hypothesis /df-analysis structure and Markdown table ban', (('project', {'type': Path}), ('--response-file', {'type': Path, 'required': True, 'help': 'UTF-8 candidate Markdown file, or - for stdin'}), ('--mode', {'choices': ('auto', 'general', 'problem'), 'default': 'auto', 'help': 'Validation mode (default: auto)'})), _handler('dfh_exec_analysis_check'), exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	dfh_register_command('cli-docs', 'Render Markdown command index directly from registered CLI commands', (), _exec_cli_docs)
	# 2026-12-21 "Implement standalone code-outline and evidence-excerpt inspection CLI": https://github.com/dmitry-ai/harness/issues/811
	# 2026-12-30 "Fix single-target limitation in code-outline CLI":
	# https://github.com/dmitry-ai/harness/issues/1413
	dfh_register_command('code-outline', 'Print AST public signatures, dict keys, and CODE-4 budgets for one or more Python modules or classes', (('target', {'nargs': '+', 'help': 'One or more Python file paths or dotted modules (optional :ClassName suffix)'}), ('--repo', {'type': Path, 'help': 'Optional repository root for dotted module resolution'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_code_outline'), exit_code_fn=_exit_if_valid, text_fn=_handler('dfh_format_code_outline'))
	dfh_register_command('evidence-excerpt', 'Extract title, verified #anchors, and a bounded text slice from a saved KB/Evidence capture', (('target', {'help': 'Path to extracted-document.json/file or saved evidence URL'}), ('--project', {'type': Path, 'help': 'Optional project root for URL lookup in KB/Evidence'}), ('--query', {'default': '', 'help': 'Optional substring query to center the excerpt'}), ('--max-chars', {'type': int, 'default': 1200, 'help': 'Maximum excerpt characters (default: 1200)'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_evidence_excerpt'), exit_code_fn=_exit_if_valid, text_fn=_handler('dfh_format_evidence_excerpt'))
	# 2026-12-17 "Encapsulate GitHub release publishing and block unsafe PowerShell 5.1 release calls": https://github.com/dmitry-ai/harness/issues/777
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# 2026-12-31
	# "Add transactional verify-before-tag release publishing and Packagist parity":
	# https://github.com/dmitry-ai/harness/issues/1547
	# 2027-01-01
	# "Enforce PHPStan release verification across Strict, Freestyle, and Emergency modes":
	# https://github.com/dmitry-ai/harness/issues/1656
	dfh_register_command('github-release', 'Create or update a GitHub Release via UTF-8 JSON stdin with mandatory API read-back and evidence persistence', (('action', {'choices': ('create', 'edit'), 'help': 'Release operation'}), ('--repo', {'help': 'GitHub owner/repo slug (auto-resolved from --repo-root when omitted)'}), ('--repo-root', {'type': Path, 'help': 'Local Git repository root for slug, version, and tag SHA verification'}), ('--tag', {'help': 'Release tag name (defaults to composer.json version when omitted)'}), ('--title', {'default': None, 'help': 'Release title (default: empty string; mutually exclusive with --title-file)'}), ('--title-file', {'type': Path, 'help': 'Optional UTF-8 file providing release title (mutually exclusive with --title)'}), ('--notes', {'default': None, 'help': 'Release body notes (default: empty string; mutually exclusive with --notes-file)'}), ('--notes-file', {'type': Path, 'help': 'Optional UTF-8 file providing release notes (mutually exclusive with --notes)'}), ('--draft', {'action': 'store_true', 'help': 'Mark release as draft'}), ('--prerelease', {'action': 'store_true', 'help': 'Mark release as prerelease'}), ('--create-tag', {'dest': 'create_tag', 'action': 'store_true', 'default': True, 'help': 'Push branch and create/push the release tag after validation succeeds (default)'}), ('--no-create-tag', {'dest': 'create_tag', 'action': 'store_false', 'help': 'Require the release tag to already exist locally and on origin'}), ('--target-commitish', {'default': None, 'help': 'Optional commit SHA or branch to bind as release target_commitish on create or edit'}), ('--offline', {'action': 'store_true', 'help': 'Skip live Packagist p2 metadata parity lookup'}), ('--skip-verify-emergency', {'action': 'store_true', 'help': 'Emergency-only one-shot bypass of Magento PHPStan release verification (requires active Emergency Mode and --reason)'}), ('--reason', {'default': '', 'help': 'Mandatory audit rationale for --skip-verify-emergency'}), ('--issue', {'type': int, 'default': None, 'help': 'Optional GitHub issue number to bind into release-<tag>.json evidence'}), ('--close-issue', {'action': 'store_true', 'help': 'Close the --issue bound GitHub issue via verified IssueCloseVerifier after verified release read-back'}), ('--project-root', {'type': Path, 'help': 'Optional project root for saving release-<tag>.json evidence'}), ('--consume-input', {'action': 'store_true', 'help': 'Delete verified scratch --title-file/--notes-file after verified success'})), _handler('dfh_exec_github_release'), exit_code_fn=lambda res: 0 if res.get('verified') else 2)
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
	# 2026-12-20 "Support Python data-model Xref edges and linked-worktree full-suite guard": https://github.com/dmitry-ai/harness/issues/796
	# 2026-12-24 "Forward --suite-timeout through run-tests CLI and SuiteRunner": https://github.com/dmitry-ai/harness/issues/907
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	dfh_register_command('run-tests', 'Run unittest modules in parallel with fail-fast and per-module watchdog timeout', (('target', {'nargs': '?', 'type': Path, 'help': 'Optional tests directory or repo root'}), ('--workers', {'type': int, 'help': 'Worker process count (default: half logical CPUs, 2..8)'}), ('--module-timeout', {'type': float, 'default': 300.0, 'help': 'Per-module timeout in seconds (default: 300)'}), ('--no-failfast', {'action': 'store_true', 'help': 'Run all modules instead of stopping on first failure'}), ('--no-module-cache', {'action': 'store_true', 'help': 'Bypass per-module subgraph verification cache and execute all discovered modules'}), (('-p', '--pattern'), {'default': 'test_*.py', 'help': 'Test filename glob pattern (default: test_*.py)'}), ('--module', {'action': 'append', 'default': [], 'help': 'Optional specific test module filter; repeatable'}), ('--runner', {'choices': ('auto', 'unittest', 'pytest'), 'default': 'auto', 'help': 'Test runner backend (default: auto)'}), ('--force-full-suite', {'action': 'store_true', 'help': 'Explicitly allow manual full test suite execution inside a linked worktree'}), ('--suite-timeout', {'type': float, 'help': 'Optional pytest-xdist suite execution timeout in seconds'}), ('--format', {'choices': ('text', 'json'), 'default': 'text', 'help': 'Output format (default: text)'})), _handler('dfh_exec_run_tests'), exit_code_fn=lambda res: int(res['exit_code']), text_fn=_handler('dfh_format_run_tests'))
	# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
	dfh_register_command('runtime-promote', 'Export, validate, and atomically activate an immutable HEAD runtime snapshot with LKG fallback', (('--primary', {'type': Path, 'help': 'Optional Harness code repository path (default: PRIMARY)'}), ('--store-dir', {'type': Path, 'help': 'Optional runtime snapshot store directory'}), ('--keep', {'type': int, 'default': 2, 'help': 'Number of recent releases to retain (default: 2)'})), _handler('dfh_exec_runtime_promote'))
# 2026-12-24 "Add sanctioned Chrome profile settings sync command": https://github.com/dmitry-ai/harness/issues/882
# @used-by :func:`_register_lazy_group()`
def _register_browser_builtins() -> None:
	# 2026-12-14 "Add sanctioned Chrome unpacked extension installer command": https://github.com/dmitry-ai/harness/issues/746
	dfh_register_command('chrome-install-ext', 'Install unpacked Chrome MV3 extensions across user profiles via CDP Extensions.loadUnpacked', (('--check', {'action': 'store_true', 'help': 'Preview discovered profiles, lock state, and installation plan without launching Chrome'}), ('--user-data-dir', {'type': Path, 'help': 'Override Chrome --user-data-dir (default: runtime.json primary profile path)'}), ('--chrome', {'type': Path, 'help': 'Override chrome.exe path (default: paths.json CHROME_EXE)'}), ('--profile', {'action': 'append', 'default': [], 'help': 'Target Chrome profile directory (repeatable; default: all discovered profiles)'}), ('--extension', {'action': 'append', 'default': [], 'help': 'Unpacked extension directory to install (repeatable; default: Df in all profiles, Harness in Default)'})), _handler('dfh_exec_chrome_install_ext'), exit_code_fn=_exit_if_valid)
	# 2026-12-25 "Add workspace-preserving chrome-restart CLI command to Harness": https://github.com/dmitry-ai/harness/issues/917
	dfh_register_command('chrome-restart', 'Gracefully restart Chrome preserving multi-monitor window placement, active profiles, and --remote-debugging-port=9222', (('--check', {'action': 'store_true', 'help': 'Preview captured workspace snapshot, active profiles, and detached launch plan without closing Chrome'}), ('--install-ext', {'action': 'store_true', 'help': 'Run chrome-install-ext across target profiles while Chrome is cleanly stopped'}), ('--user-data-dir', {'type': Path, 'help': 'Override Chrome --user-data-dir (default: runtime.json primary profile path)'}), ('--chrome', {'type': Path, 'help': 'Override chrome.exe path (default: paths.json CHROME_EXE)'}), ('--profile', {'action': 'append', 'default': [], 'help': 'Target Chrome profile directory to relaunch (repeatable; default: captured active profiles)'}), ('--shortcut-dir', {'type': Path, 'help': 'Optional Desktop shortcut directory for resolving per-profile .lnk launch flags'}), ('--no-verify-anchor', {'dest': 'verify_anchor', 'action': 'store_false', 'default': True, 'help': 'Skip post-relaunch M-2A browser-anchor verification'}), ('--timeout', {'type': float, 'default': 30.0, 'help': 'Timeout in seconds for exit, lockfile drain, window restore, and anchor checks (default: 30)'})), _handler('dfh_exec_chrome_restart'), exit_code_fn=_exit_if_valid)
	dfh_register_command('chrome-sync-settings', 'Inspect, diff, and sync transferable chrome://settings preferences between Chrome profiles via chrome.settingsPrivate', (('--source', {'default': 'Default', 'help': 'Source reference Chrome profile directory (default: Default)'}), ('--target', {'required': True, 'help': 'Target Chrome profile directory (e.g. Profile 9)'}), ('--check', {'action': 'store_true', 'help': 'Inspect and diff transferable preferences without mutating target profile'}), ('--user-data-dir', {'type': Path, 'help': 'Override Chrome --user-data-dir (default: runtime.json primary profile path)'}), ('--chrome', {'type': Path, 'help': 'Override chrome.exe path (default: paths.json CHROME_EXE)'}), ('--exclude-prefix', {'action': 'append', 'default': [], 'help': 'Additional preference key prefix to exclude (repeatable)'}), ('--uninstall-ext', {'action': 'append', 'default': [], 'help': 'Extension ID to uninstall from target profile during apply (repeatable)'}), ('--no-extensions', {'dest': 'include_extensions', 'action': 'store_false', 'default': True, 'help': 'Skip inspecting installed extensions in both profiles'})), _handler('dfh_exec_chrome_sync_settings'), exit_code_fn=_exit_if_valid)
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	dfh_register_command('discourse-article', 'Lint and publish mage2.pro Discourse articles via GuardedCdp with mandatory pre-publish checks', (('action', {'choices': ('accept-answer', 'create-topic', 'edit-post', 'lint', 'reply'), 'help': 'Discourse article operation'}), ('project', {'nargs': '?', 'type': Path, 'default': Path('.'), 'help': 'Project root for GuardedCdp session and scratch input'}), ('--body-file', {'type': Path, 'help': 'UTF-8 Markdown body file'}), ('--title', {'default': '', 'help': 'Topic title for lint or create-topic'}), ('--category-id', {'type': int, 'default': 7, 'help': 'Discourse category ID (default: 7 for mage2.pro/c/issues)'}), ('--tag', {'action': 'append', 'default': [], 'help': 'Topic tag (repeatable)'}), ('--topic-id', {'type': int, 'default': 0, 'help': 'Target topic ID for reply'}), ('--post-id', {'type': int, 'default': 0, 'help': 'Target post ID for edit-post or accept-answer'}), ('--post-number', {'type': int, 'default': None, 'help': 'Post number in topic (default: 1 for lint/edit-post, 2 for reply)'}), ('--genre', {'choices': ('issues', 'analytical'), 'default': 'issues', 'help': 'Article genre (default: issues)'}), ('--base-url', {'default': 'https://mage2.pro', 'help': 'Discourse base URL (default: https://mage2.pro)'}), ('--session-id', {'default': 'chrome-default', 'help': 'GuardedCdp session ID (default: chrome-default)'}), ('--consume-input', {'action': 'store_true', 'help': 'Delete verified scratch --body-file after success'})), _handler('dfh_exec_discourse_article'), exit_code_fn=_exit_if_valid)
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :func:`dfh_ensure_builtin_plugins()`
def _register_builtins(group: str | None=None) -> None:
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	# 2026-12-29
	# "Add MemberOrderRefactorSpecification and member-order-fix CLI for verified class reordering":
	# https://github.com/dmitry-ai/harness/issues/1247
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# 2026-12-30
	# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
	# https://github.com/dmitry-ai/harness/issues/1325
	# 2026-12-30
	# "Add lazy journal-resolve and journal-read CLI commands":
	# https://github.com/dmitry-ai/harness/issues/1416
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# 2027-01-02
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	groups = ('core', 'arch', 'atomicity', 'browser_interact', 'emergency', 'freestyle', 'gc', 'git_blame', 'idea', 'journal', 'lite', 'literal_unicode', 'member_order', 'migrate', 'waf') if None is group else (group,)
	for g in groups:
		if g not in _LOADED_GROUPS:
			_LOADED_GROUPS.add(g)
			_register_lazy_group(g)
# 2026-12-28
# "Implement Emergency Mode CLI commands and lazy registry wiring":
# https://github.com/dmitry-ai/harness/issues/1154
# @used-by :func:`_register_lazy_group()`
def _register_cli_group(g: str) -> None:
	if 'arch' == g:
		from agent_tools.arch.review_cli import register_arch_commands
		register_arch_commands(dfh_register_command)
	elif g in ('emergency', 'freestyle', 'lite'):
		# 2026-12-29
		# "Implement FreestyleOverrideStore policy preset and CLI":
		# https://github.com/dmitry-ai/harness/issues/1283
		_register_override_group(g)
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
	# https://github.com/dmitry-ai/harness/issues/1691
	elif g in ('gc', 'migrate'):
		_register_v3_group(g)
	elif 'idea' == g:
		from Df.Harness.Idea.IdeaCli import IdeaCli
		IdeaCli().register(dfh_register_command)
	elif 'journal' == g:
		# 2026-12-30
		# "Add lazy journal-resolve and journal-read CLI commands":
		# https://github.com/dmitry-ai/harness/issues/1416
		from Df.Harness.Journal.JournalCli import JournalCli
		JournalCli.register_commands(dfh_register_command)
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	elif g in ('atomicity', 'browser_interact', 'git_blame', 'literal_unicode', 'member_order', 'waf'):
		# 2026-12-30
		# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
		# https://github.com/dmitry-ai/harness/issues/1325
		_register_tool_group(g)
# 2026-12-29
# "Implement FreestyleOverrideStore policy preset and CLI":
# https://github.com/dmitry-ai/harness/issues/1283
# @used-by :func:`_register_cli_group()`
def _register_override_group(g: str) -> None:
	if 'emergency' == g:
		from Df.Harness.Gate.EmergencyOverrideCli import EmergencyOverrideCli
		EmergencyOverrideCli.register_commands(dfh_register_command)
	elif 'freestyle' == g:
		from Df.Harness.Gate.FreestyleOverrideCli import FreestyleOverrideCli
		FreestyleOverrideCli.register_commands(dfh_register_command)
	else:
		from Df.Harness.Gate.LiteOverrideCli import LiteOverrideCli
		LiteOverrideCli.register_commands(dfh_register_command)
# 2026-12-30
# "Add GuardedCdp browser-interact CLI for declarative authenticated actions":
# https://github.com/dmitry-ai/harness/issues/1325
# @used-by :func:`_register_cli_group()`
def _register_tool_group(g: str) -> None:
	# 2026-12-31
	# "Add lazy atomicity-audit CLI via AtomicityAuditCli":
	# https://github.com/dmitry-ai/harness/issues/1482
	if 'atomicity' == g:
		from Df.Harness.Cli.AtomicityAuditCli import AtomicityAuditCli
		AtomicityAuditCli.register_commands(dfh_register_command)
	elif 'browser_interact' == g:
		from Df.Harness.Text.Browser.BrowserInteractor import BrowserInteractor
		BrowserInteractor.register_commands(dfh_register_command)
	# 2027-01-01
	# "Add line-level git-blame-scope attribution CLI via GitLineAttribution":
	# https://github.com/dmitry-ai/harness/issues/1623
	elif 'git_blame' == g:
		from Df.Core.Git.GitLineAttribution import GitLineAttribution
		GitLineAttribution.register_commands(dfh_register_command)
	# 2026-12-31
	# "Add unicode-literal-fix CLI via LiteralUnicodeFixer":
	# https://github.com/dmitry-ai/harness/issues/1506
	elif 'literal_unicode' == g:
		from Df.Harness.Gate.LiteralUnicodeFixer import LiteralUnicodeFixer
		LiteralUnicodeFixer.register_commands(dfh_register_command)
	elif 'member_order' == g:
		from Df.Harness.Gate.PythonMemberOrderFixer import PythonMemberOrderFixer
		PythonMemberOrderFixer.register_commands(dfh_register_command)
	else:
		from Df.Harness.Deploy.SucuriWafClient import SucuriWafClient
		SucuriWafClient.register_commands(dfh_register_command)
# 2027-01-02
# "Implement V3ProjectMigrator and V3ProjectAuditor CLIs (Slice S7)":
# https://github.com/dmitry-ai/harness/issues/1691
# @used-by :func:`_register_cli_group()`
def _register_v3_group(g: str) -> None:
	if 'gc' == g:
		from Df.Harness.Gc.RecyclableGcService import RecyclableGcService
		RecyclableGcService.register_commands(dfh_register_command)
	else:
		from Df.Harness.Migrate.V3ProjectMigrator import V3ProjectMigrator
		V3ProjectMigrator.register_commands(dfh_register_command)
# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
# @used-by :func:`_register_builtins()`
def _register_lazy_group(g: str) -> None:
	# 2026-12-28
	# "Implement Emergency Mode CLI commands and lazy registry wiring":
	# https://github.com/dmitry-ai/harness/issues/1154
	if 'core' != g:
		_register_cli_group(g)
	else:
		_register_analysis_builtins()
		_register_browser_builtins()
		_register_magento_builtins()
		_register_runtime_builtins()
# 2026-12-17 "Add serialized Magento build and deploy CLI orchestrator": https://github.com/dmitry-ai/harness/issues/781
# @used-by :func:`_register_lazy_group()`
# @uses :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.exec_cli()`
# @uses :meth:`Df.Apps.Magento.Common.AuthorExemplarCatalog.AuthorExemplarCatalog.format_text()`
def _register_magento_builtins() -> None:
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	dfh_register_command('magento-context-prime', 'Inspect immutable mage2pro/core author_gold_tag exemplars and CoreHelperCatalog helpers for a Magento archetype and record a turn priming receipt', (('target', {'type': Path, 'help': 'Target Magento file path to classify and prime'}), ('--core-root', {'type': Path, 'help': 'Optional explicit mage2pro/core root directory override'}), ('--m-latest', {'type': Path, 'help': 'Optional m/latest workspace root override'}), ('--project-root', {'type': Path, 'help': 'Optional explicit workspace root for priming receipt storage'}), ('--turn-key', {'help': 'Optional explicit active turn key override'}), ('--conversation', {'help': 'Optional native conversation UUID for turn key lookup'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _magento_ep('author_exemplar_catalog', 'exec_cli'), exit_code_fn=_exit_if_valid, text_fn=_magento_ep('author_exemplar_catalog', 'format_text', text_only=True))
	# 2026-12-30
	# "Replace hardcoded MagentoCoreReuseCheck with self-indexing CoreHelperCatalog":
	# https://github.com/dmitry-ai/harness/issues/1437
	dfh_register_command('magento-core-search', 'Search self-indexed mage2pro/core df_*/dfa_*/dfp_* helper functions by name, domain, PHP stdlib primitive, or Magento service', (('query', {'nargs': '?', 'default': '', 'help': 'Keyword, stdlib primitive, or Magento class name to search'}), ('--core-root', {'type': Path, 'help': 'Optional explicit mage2pro/core root directory override'}), ('--m-latest', {'type': Path, 'help': 'Optional m/latest workspace root override'}), ('--target', {'type': Path, 'help': 'Optional target module path used to resolve enclosing mage2pro/core'}), ('--limit', {'type': int, 'default': 20, 'help': 'Maximum number of matches to return (default: 20)'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_magento_core_search'), exit_code_fn=lambda res: int(res.get('exit_code', 0 if res.get('valid') else 2)), text_fn=_handler('dfh_format_magento_core_search'))
	# 2026-12-26 "Dispatch Magento CLI and release verifiers via AppRegistry": https://github.com/dmitry-ai/harness/issues/965
	# 2026-12-26 "Implement local Hyva Tailwind build and opt-in Magento deploy bypass flags": https://github.com/dmitry-ai/harness/issues/988
	# 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018
	# 2026-12-27
	# "Encapsulate deploy options in Value Objects with per-path env config gating":
	# https://github.com/dmitry-ai/harness/issues/1092
	# 2026-12-27
	# "Harden Magento remote Composer plan diffing and removal guard":
	# https://github.com/dmitry-ai/harness/issues/1115
	# 2026-12-28
	# "Add bounded-flock idempotent magento-deploy recover command":
	# https://github.com/dmitry-ai/harness/issues/1186
	dfh_register_command('magento-deploy', 'Stage payloads, verify local storefronts, recover stuck maintenance, and run zero-downtime or guarded-maintenance Magento deployments via AppRegistry', (('action', {'choices': ('stage', 'run', 'verify-local', 'recover'), 'help': 'Deploy subcommand (stage, run, verify-local, or recover)'}), ('project', {'type': Path}), ('--env', {'help': 'Target environment name from environments.json'}), ('--payload-dir', {'type': Path, 'help': 'Staged {F+, F-} payload directory'}), ('--file', {'action': 'append', 'default': [], 'help': 'Store-relative file path to include in F+ uploads (repeatable)'}), ('--delete', {'action': 'append', 'default': [], 'help': 'Store-relative file path to include in F- deletes (repeatable)'}), ('--run-id', {'help': 'Optional explicit run identifier'}), ('--store-root', {'type': Path, 'help': 'Optional explicit local Magento store directory override'}), ('--owner', {'help': 'Optional lease owner identifier'}), ('--conversation', {'help': 'Active native conversation UUID'}), ('--wait', {'action': 'store_true', 'help': 'Wait in FIFO lease queue instead of failing fast'}), ('--timeout', {'type': float, 'default': 600.0, 'help': 'Lease wait timeout in seconds (default: 600)'}), ('--ttl', {'type': float, 'default': 1800.0, 'help': 'Lease TTL in seconds (default: 1800)'}), ('--dry-run', {'action': 'store_true', 'help': 'Validate DAG/provenance and render execution plan without remote writes'}), ('--force', {'action': 'store_true', 'help': 'Force recovery past active lease, quarantine, or ambiguous maintenance IP stash'}), ('--reason', {'default': '', 'help': 'Verification reason required for quarantined magento-deploy recover'}), ('--allow-core-mismatch', {'action': 'store_true', 'help': 'Allow deploy despite local/remote Magento core version mismatch (SCOPE-1)'}), ('--allow-env-path', {'action': 'append', 'default': [], 'help': 'Allow deploying a specific environment-sensitive config path after target diff review (repeatable; SCOPE-1)'}), ('--allow-package-removal', {'action': 'store_true', 'help': 'Allow remote Composer update to remove packages after dry-run review (SCOPE-1)'}), ('--composer-package', {'action': 'append', 'default': [], 'help': 'Explicit Composer vendor/package name to include in remote composer update (repeatable)'}), ('--skip-edge-cache', {'action': 'store_true', 'help': 'Skip edge cache config validation and WAF/CDN purge during deploy (SCOPE-1)'}), ('--skip-provenance', {'action': 'store_true', 'help': 'Skip payload Git provenance validation before deploy (SCOPE-1)'}), ('--skip-upstream-receipts', {'action': 'store_true', 'help': 'Skip upstream environment verification receipt DAG check (SCOPE-1)'}), ('--skip-verify', {'action': 'store_true', 'help': 'Skip post-deploy storefront HTTP verification without minting a verified receipt (SCOPE-1)'}), ('--url', {'action': 'append', 'default': [], 'help': 'Optional verification URL override for verify-local (repeatable)'}), ('--asset-url', {'action': 'append', 'default': [], 'help': 'Optional critical static asset URL override for verify-local (repeatable)'}), ('--http-timeout', {'type': float, 'default': 30.0, 'help': 'Per-URL HTTP verification timeout in seconds (default: 30)'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_magento_deploy'), exit_code_fn=lambda res: int(res.get('exit_code', 0 if res.get('valid') else 2)), text_fn=_handler('dfh_format_magento_deploy'))
	dfh_register_command('magento-deploy-lease', 'Inspect, release, or clear quarantine on per-environment Magento deploy leases', (('action', {'choices': ('status', 'release', 'clear-quarantine'), 'help': 'Lease action (status, release, or clear-quarantine)'}), ('project', {'type': Path}), ('--env', {'default': 'all', 'help': 'Target environment name (default: all for status; specific env for release/clear-quarantine)'}), ('--owner', {'help': 'Optional lease owner identifier'}), ('--force', {'action': 'store_true', 'help': 'Force release or confirm remote worker exit for clear-quarantine'}), ('--reason', {'default': '', 'help': 'Verification reason required for clear-quarantine'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_magento_deploy_lease'), exit_code_fn=_exit_if_valid, text_fn=_handler('dfh_format_magento_deploy'))
	# 2026-12-27
	# "Implement IdeaPhpInspectionRunner CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1094
	dfh_register_command('magento-idea-inspect', 'Run isolated headless IntelliJ IDEA PHP inspections using the locked dfediuk profile', (('target', {'type': Path, 'help': 'Target PHP file, package, or module directory to inspect'}), ('--file', {'action': 'append', 'default': [], 'help': 'Optional specific PHP file filter (repeatable)'}), ('--project-root', {'type': Path, 'help': 'Optional explicit IDEA workspace root override'}), ('--m-latest', {'type': Path, 'help': 'Optional m/latest workspace root override'}), ('--inspect-bat', {'type': Path, 'help': 'Optional explicit path to IntelliJ IDEA inspect.bat'}), ('--profile-xml', {'type': Path, 'help': 'Optional explicit path to dfediuk.xml inspection profile'}), ('--plugins-dir', {'type': Path, 'help': 'Optional explicit IntelliJ IDEA plugins directory'}), ('--df-idea-jar', {'type': Path, 'help': 'Optional explicit path to df-idea.jar'}), ('--min-severity', {'choices': ('ERROR', 'WARNING', 'WEAK WARNING', 'INFO', 'TYPO', 'INFORMATION'), 'default': 'WARNING', 'help': 'Minimum failing severity (default: WARNING)'}), ('--timeout', {'type': float, 'default': 600.0, 'help': 'Inspection timeout in seconds (default: 600)'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_magento_idea_inspect'), exit_code_fn=lambda res: int(res.get('exit_code', 0 if res.get('valid') else 2)), text_fn=_handler('dfh_format_magento_idea_inspect'))
	# 2026-12-29
	# "Implement fast cached magento-phpstan-check CLI adapter":
	# https://github.com/dmitry-ai/harness/issues/1262
	# 2026-12-31
	# "Adapt PhpStanRunner for isolated mage2pro worktree analysis":
	# https://github.com/dmitry-ai/harness/issues/1451
	dfh_register_command('magento-phpstan-check', 'Run cached Magento PHPStan static analysis via MagentoWorkspaceRouter with fail-closed JSON validation', (('target', {'nargs': '+', 'type': Path, 'help': 'Target PHP file(s) or module directory(ies) to analyze'}), ('--project-root', {'type': Path, 'help': 'Optional explicit Magento/IDEA workspace root override'}), ('--m-latest', {'type': Path, 'help': 'Optional m/latest workspace root override'}), ('--magento-root', {'type': Path, 'help': 'Optional explicit Magento root hosting vendor/phpstan'}), ('--phpstan', {'type': Path, 'help': 'Optional explicit path to vendor/phpstan/phpstan/phpstan'}), ('--php', {'help': 'Optional explicit PHP CLI binary'}), ('--level', {'default': '5', 'help': 'PHPStan rule level (default: 5)'}), ('--memory-limit', {'default': '2G', 'help': 'PHPStan memory limit (default: 2G)'}), ('--timeout', {'type': float, 'default': 120.0, 'help': 'Analysis timeout in seconds (default: 120)'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_magento_phpstan_check'), exit_code_fn=lambda res: int(res.get('exit_code', 0 if res.get('valid') else 2)), text_fn=_handler('dfh_format_magento_phpstan_check'))
	# 2026-12-27
	# "Implement PhpUnitDurationGate CLI verifier":
	# https://github.com/dmitry-ai/harness/issues/1090
	dfh_register_command('magento-phpunit-check', 'Run or validate PHPUnit JUnit XML results against the hard 0.100s per-test ceiling', (('target', {'nargs': '?', 'type': Path, 'help': 'PHPUnit test file or directory to execute'}), ('--junit-xml', {'type': Path, 'help': 'Validate an existing JUnit XML report instead of launching PHPUnit'}), ('--magento-root', {'type': Path, 'help': 'Optional Magento root directory hosting vendor/bin/phpunit'}), ('--phpunit', {'type': Path, 'help': 'Optional explicit path to vendor/bin/phpunit'}), ('--php', {'help': 'Optional explicit PHP CLI binary'}), ('--bootstrap', {'type': Path, 'help': 'Optional explicit PHPUnit --bootstrap script'}), ('--config', {'type': Path, 'help': 'Optional explicit PHPUnit -c XML config'}), ('--max-seconds', {'type': float, 'default': 0.1, 'help': 'Per-test ceiling in seconds (<= 0.100, zero waivers)'}), ('--timeout', {'type': float, 'default': 120.0, 'help': 'Process timeout in seconds (default: 120)'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_magento_phpunit_check'), exit_code_fn=_exit_if_valid, text_fn=_handler('dfh_format_magento_phpunit_check'))
	# 2026-12-26 "Redesign magento-sync snapshot pipeline with preflight allowlisting and fail-closed clean references": https://github.com/dmitry-ai/harness/issues/986
	# 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000
	# 2026-12-27
	# "Add confined remote log pruning to magento-sync":
	# https://github.com/dmitry-ai/harness/issues/1116
	# 2026-12-28
	# "Enforce read-only magento-sync diagnostics with explicit stage-core-baseline staging":
	# https://github.com/dmitry-ai/harness/issues/1140
	dfh_register_command('magento-sync', 'Audit Magento .gitignore parity and hygiene against clean core references, stage clean core baselines into the Git index, audit remote drift, inspect remote layout, prune confined remote logs, or pull confined remote snapshots in place', (('action', {'choices': ('reconcile-gitignore', 'stage-core-baseline', 'audit-drift', 'inspect-remote', 'prune-logs', 'pull-snapshot'), 'help': 'Sync action (reconcile-gitignore, stage-core-baseline, audit-drift, inspect-remote, prune-logs, or pull-snapshot)'}), ('project', {'type': Path}), ('--env', {'help': 'Target remote environment name from environments.json (required for audit-drift, inspect-remote, prune-logs, and pull-snapshot)'}), ('--check', {'action': 'store_true', 'help': 'Read-only parity and hygiene audit flag for reconcile-gitignore (reconcile-gitignore is always read-only)'}), ('--file', {'action': 'append', 'default': [], 'help': 'Store-relative core/vendor file path to stage as clean baseline for stage-core-baseline (repeatable)'}), ('--sort-gitignore', {'action': 'store_true', 'help': 'Canonically sort root .gitignore blocks in place during stage-core-baseline before staging'}), ('--store-root', {'type': Path, 'help': 'Optional explicit local Magento store directory override'}), ('--m2-versions-root', {'type': Path, 'help': 'Optional local clean Magento versions root override'}), ('--path', {'action': 'append', 'default': [], 'help': 'Store-relative path for audit-drift or prune-logs (repeatable)'}), ('--mode', {'choices': ('delta', 'full'), 'default': 'delta', 'help': 'Snapshot transfer mode (default: delta over local clean core reference)'}), ('--allow-anomalies', {'action': 'store_true', 'help': 'Proceed with pull-snapshot even when inspect-remote detects server anomalies (SCOPE-1)'}), ('--force', {'action': 'store_true', 'help': 'Force pull-snapshot past preflight anomaly warnings (SCOPE-1)'}), ('--include-path', {'action': 'append', 'default': [], 'help': 'Additional store-relative path or directory to allowlist in pull-snapshot or inspect-remote (repeatable)'}), ('--max-file-bytes', {'type': int, 'default': 10485760, 'help': 'Per-file decompressed size limit in bytes (0 = unlimited; default: 10485760)'}), ('--max-total-bytes', {'type': int, 'default': 536870912, 'help': 'Total decompressed archive budget in bytes (0 = unlimited; default: 536870912)'}), ('--max-files', {'type': int, 'default': 150000, 'help': 'Maximum file count budget in archive (0 = unlimited; default: 150000)'}), ('--no-win-adaptations', {'action': 'store_true', 'help': 'Skip canonical Windows core adaptations during pull-snapshot'}), ('--no-reconcile-gitignore', {'action': 'store_true', 'help': 'Skip .gitignore diagnostic audit during pull-snapshot'}), ('--dry-run', {'action': 'store_true', 'help': 'Preview remote manifest or prune-logs targets without mutating disk'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_magento_sync'), exit_code_fn=_exit_if_valid, text_fn=_handler('dfh_format_magento_deploy'))
	# 2026-12-27
	# "Implement Mage2ProWorkspaceSynchronizer CLI facade":
	# https://github.com/dmitry-ai/harness/issues/1101
	dfh_register_command('magento-sync-mage2pro', 'Synchronize verified mage2pro/* semver release tags strictly between m/latest and the active client workspace', (('project', {'type': Path, 'help': 'Active client project, m/latest workspace, or standalone mage2pro/* repo'}), ('--m-latest', {'type': Path, 'help': 'Optional m/latest workspace root override'}), ('--package', {'action': 'append', 'default': [], 'help': 'Optional specific mage2pro/* package filter (repeatable)'}), ('--store-php', {'help': 'Optional explicit target store PHP baseline override (e.g. 8.3)'}), ('--no-fetch', {'action': 'store_true', 'help': 'Skip git fetch --tags and resolve only locally present tags'}), ('--dry-run', {'action': 'store_true', 'help': 'Validate preconditions and preview target tags without mutating Git repos'}), ('--timeout', {'type': float, 'default': 120.0, 'help': 'Per-Git-command timeout in seconds (default: 120)'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_magento_sync_mage2pro'), exit_code_fn=lambda res: int(res.get('exit_code', 0 if res.get('valid') else 2)), text_fn=_handler('dfh_format_magento_sync_mage2pro'))
	dfh_register_command('magento-verify-local', 'Verify local Magento storefront and persist commit-bound verification receipt required before remote deploy', (('project', {'type': Path}), ('--env', {'default': 'local', 'help': 'Local environment key in environments.json (default: local)'}), ('--payload-dir', {'type': Path, 'help': 'Optional staged payload directory whose payload_sha256 binds the receipt'}), ('--store-root', {'type': Path, 'help': 'Optional explicit local Magento store directory override'}), ('--url', {'action': 'append', 'default': [], 'help': 'Localhost URL override to probe (repeatable)'}), ('--asset-url', {'action': 'append', 'default': [], 'help': 'Critical static asset URL override to probe (repeatable)'}), ('--http-timeout', {'type': float, 'default': 30.0, 'help': 'Per-URL HTTP timeout in seconds (default: 30)'}), ('--owner', {'help': 'Optional lease owner identifier'}), ('--conversation', {'help': 'Active native conversation UUID'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_magento_verify_local'), exit_code_fn=lambda res: int(res.get('exit_code', 0 if res.get('valid') else 2)), text_fn=_handler('dfh_format_magento_deploy'))
# @used-by :func:`_register_lazy_group()`
def _register_runtime_builtins() -> None:
	# 2026-12-21 "Implement backfill-telemetry CLI and clean ephemeral artifacts in H.Meta": https://github.com/dmitry-ai/harness/issues/813
	dfh_register_command('backfill-telemetry', 'Idempotently backfill historical transcripts and hook timings into telemetry digests and timelines', (('project', {'type': Path}), ('--dry-run', {'action': 'store_true', 'help': 'Preview backfill counts without writing telemetry files'}), ('--limit', {'type': int, 'default': 0, 'help': 'Optional maximum number of historical turns to process (0 = all)'}), ('--timing-store', {'type': Path, 'help': 'Optional runtime-snapshots directory containing hook-timings.jsonl'})), _handler('dfh_exec_backfill_telemetry'), exit_code_fn=_exit_if_valid)
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# 2026-12-29
	# "Remove duplicate --platform option from control-plane-status CLI registration":
	# https://github.com/dmitry-ai/harness/issues/1302
	dfh_register_command('control-plane-status', 'Audit model-agnostic Control Plane profiles, quarantine state, unpriced telemetry model drift, and optional bilingual SCOPE-1 canary accuracy', (('--project', {'type': Path, 'help': 'Optional project root for scanning recent TelemetryDigestWriter unpriced model drift'}), ('--run-canary', {'action': 'store_true', 'help': 'Execute deterministic bilingual RU/EN SCOPE-1 policy compiler canary suite'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_control_plane_status'), exit_code_fn=_exit_if_valid, text_fn=_handler('dfh_format_control_plane_status'))
	# 2026-12-20 "Implement transactional ArtifactBackfillReconciler and journal-backfill-artifacts CLI": https://github.com/dmitry-ai/harness/issues/792
	dfh_register_command('journal-backfill-artifacts', 'Transactionally backfill out-of-band user-facing plan artifacts into historical journal steps with admission and state parity', (('project', {'type': Path}), ('--step', {'type': int, 'help': 'Specific journal step number to backfill'}), ('--conversation', {'help': 'Filter steps by native conversation UUID'}), ('--all', {'action': 'store_true', 'help': 'Scan all journal steps with unrewritten ephemeral artifact links or /plan requests'}), ('--dry-run', {'action': 'store_true', 'help': 'Preview heading shifts, rewritten URIs, and ARCH-1 telemetry without writing to disk'}), ('--journal', {'type': Path, 'help': 'Optional explicit journal directory'}), ('--backend', {'type': Path, 'help': 'Optional explicit native backend directory override'})), _handler('dfh_exec_journal_backfill_artifacts'), exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	# 2026-12-27 "Implement transactional ConflictStepRestorer and journal-restore-conflict CLI": https://github.com/dmitry-ai/harness/issues/1026
	dfh_register_command('journal-restore-conflict', 'Transactionally restore a released_conflict journal step, prune its reservation, and synchronize sibling conversation headers', (('project', {'type': Path}), ('--turn-key', {'required': True, 'help': '40-hex conflict turn key to restore'}), ('--response-file', {'type': Path, 'required': True, 'help': 'UTF-8 file containing the curated Markdown response body'}), ('--journal', {'type': Path, 'help': 'Optional explicit journal directory'}), ('--issue-created', {'action': 'append', 'default': [], 'help': 'Optional GitHub issue URL to include under Issues.Created (repeatable)'}), ('--issue-closed', {'action': 'append', 'default': [], 'help': 'Optional GitHub issue URL to include under Issues.Closed (repeatable)'}), ('--sync-title', {'action': 'store_true', 'help': 'Synchronize native conversation title after verified commit'}), ('--dry-run', {'action': 'store_true', 'help': 'Validate preconditions and preview restored steps and sibling updates without writing to disk'}), ('--consume-input', {'action': 'store_true', 'help': 'Delete verified scratch --response-file after non-dry-run commit'})), _handler('dfh_exec_journal_restore_conflict'), exit_code_fn=_exit_if_valid)
	dfh_register_command('runtime-status', 'Inspect active and LKG immutable runtime snapshots', (('--primary', {'type': Path, 'help': 'Optional Harness code repository path (default: PRIMARY)'}), ('--store-dir', {'type': Path, 'help': 'Optional runtime snapshot store directory'})), _handler('dfh_exec_runtime_status'))
	# 2026-12-08 "Expand SchemaHelp facade to eight workflow topics and align review template": https://github.com/dmitry-ai/harness/issues/638
	dfh_register_command('schema-help', 'Print compact JSON or text contract, enums, and minimal example for analysis, blocked-report, experiment, experiment-run, question, question-finish, review, or stage schemas', (('topic', {'choices': ('analysis', 'blocked-report', 'experiment', 'experiment-run', 'question', 'question-finish', 'review', 'stage'), 'help': 'Schema topic'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), _handler('dfh_exec_schema_help'), exit_code_fn=lambda res: 0 if res.get('valid') else 1, text_fn=_handler('dfh_format_schema_help'))
	dfh_register_command('shadow-replay', 'Replay remaining downstream /upwork-init CLI and hook stages or candidate mutating commands on a workspace-local shadow copy without mutating live files', (('project', {'type': Path, 'help': 'Source project directory to clone and replay'}), ('--conversation', {'help': 'Native conversation UUID to replay (optional with --exec-rename-domain or --command)'}), ('--launcher', {'type': Path, 'help': 'Optional launcher project directory to clone for PreInvocation and Stop Gate handoff checks'}), ('--workspace', {'type': Path, 'help': 'Optional workspace root hosting ꘖ/data/scratch/shadow-replay (defaults to project)'}), ('--backend', {'type': Path, 'help': 'Optional explicit native backend directory override'}), ('--response-file', {'type': Path, 'help': 'Optional candidate response file overriding prepared journal reply'}), ('--exec-rename-domain', {'help': 'Execute rename-project --domain <host> inside the shadow copy with isolated native profiles and post-invariant verification'}), ('--command', {'dest': 'command_spec', 'help': 'Execute a candidate Harness CLI command inside the shadow copy with post-invariant verification'}), ('--keep', {'action': 'store_true', 'help': 'Retain workspace-local shadow copy after replay instead of cleaning it up'})), _handler('dfh_exec_shadow_replay'), exit_code_fn=lambda res: 0 if res.get('valid') else 2)
	dfh_register_command('tdd-exempt-mechanical', 'Record an audited turn-scoped mechanical replacement recipe bound to an open GitHub Issue', (('project', {'type': Path}), ('--repo', {'help': 'Optional target repository path or GitHub owner/repo slug (defaults to --issue repo)'}), ('--issue', {'required': True, 'help': 'Open GitHub Issue URL governing this mechanical replacement'}), ('--pattern', {'required': True, 'help': 'Exact literal pattern (or regex with --regex) being replaced'}), ('--replacement', {'required': True, 'help': 'Exact replacement string'}), ('--reason', {'required': True, 'help': 'Audited justification (>= 30 chars) explaining the mechanical replacement scope'}), ('--regex', {'action': 'store_true', 'help': 'Interpret --pattern as a regular expression'}), ('--ignore-case', {'action': 'store_true', 'help': 'Match --pattern case-insensitively'}), ('--conversation', {'help': 'Actual current native conversation UUID; Codex can use CODEX_THREAD_ID'}), ('--turn-key', {'help': 'Optional explicit turn key override'})), _handler('dfh_exec_tdd_exempt_mechanical'))
	dfh_register_command('test-watchdog', 'Run a test command with stdin detached and a hard process-tree watchdog timeout', ((('--timeout', '--module-timeout'), {'dest': 'timeout', 'type': float, 'default': 300.0, 'help': 'Watchdog timeout in seconds (default: 300)'}), ('--cwd', {'type': Path, 'help': 'Optional working directory'}), ('--format', {'choices': ('passthrough', 'json'), 'default': 'passthrough', 'help': 'Output format (default: passthrough)'}), ('cmd', {'nargs': argparse.REMAINDER, 'help': 'Command and arguments to execute under watchdog'})), _handler('dfh_exec_test_watchdog'), exit_code_fn=lambda res: int(res['exit_code']), text_fn=_handler('dfh_format_test_watchdog'))
	# 2026-12-26 "Add sanctioned turn-sanitize CLI for stale turns and sidecars": https://github.com/dmitry-ai/harness/issues/952
	# 2027-01-01 "Preserve idle conversation reservations until terminal session deletion":
	# https://github.com/dmitry-ai/harness/issues/1602
	dfh_register_command('turn-sanitize', 'Safely retire stale dead open/conflict turns, orphaned step reservations, and expired active-context sidecars', (('project', {'type': Path}), ('--min-age-hours', {'type': float, 'default': 24.0, 'help': 'Minimum age in hours before retiring dead open/conflict turns (default: 24)'}), ('--apply', {'action': 'store_true', 'help': 'Apply state transitions and deletions (default: dry-run preview)'}), ('--prune-idle', {'action': 'store_true', 'help': 'Explicitly retire idle non-deleted open turns older than --min-age-hours'}), ('--exclude-conversation', {'action': 'append', 'default': [], 'help': 'Conversation UUID to exclude unconditionally; repeatable'}), ('--journal', {'type': Path, 'help': 'Optional explicit journal directory'})), _handler('dfh_exec_turn_sanitize'), exit_code_fn=_exit_if_valid)
	dfh_register_command('wait-repo', 'Wait reactively in foreground until a Git repository lease is free and/or working tree is clean', (('repo', {'type': Path}), ('--clean', {'action': 'store_true', 'help': 'Wait until git status --porcelain is empty'}), ('--lease-free', {'action': 'store_true', 'help': 'Wait until FIFO landing lease is free (with PID liveness checks)'}), ('--timeout', {'type': float, 'default': 180.0, 'help': 'Maximum wait seconds before timing out (default: 180)'}), ('--poll', {'type': float, 'default': 1.0, 'help': 'Polling interval in seconds (default: 1.0)'})), _handler('dfh_exec_wait_repo'))
	# 2026-12-27 "Implement OnDemandRuleReadGate and worktree-begin code rule pre-credit": https://github.com/dmitry-ai/harness/issues/1015
	dfh_register_command('worktree-begin', 'Create an isolated linked git worktree and task branch', (('repo', {'type': Path}), ('--task', {'required': True}), ('--base', {'default': 'main'}), ('--worktrees-dir', {'type': Path}), ('--include-code-rules', {'action': 'store_true', 'help': 'Attach rules/11-code-formatting.md digest and pre-credit OnDemandRuleReadGate for the active turn'})), _handler('dfh_exec_worktree_begin'))
	dfh_register_command('worktree-cleanup', 'Remove a linked git worktree and its merged task branch', (('repo', {'type': Path}), ('target', {'type': Path}), ('--force', {'action': 'store_true'})), _handler('dfh_exec_worktree_cleanup'))
	# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
	# 2026-12-24 "Fix full-anchor 900s timeout ceiling and cold-subprocess bottleneck in worktree-land": https://github.com/dmitry-ai/harness/issues/897
	# 2026-12-25 "Implement per-module subgraph verification cache and test duration ratchet": https://github.com/dmitry-ai/harness/issues/910
	# 2026-12-29
	# "Expose resumable cooperative worktree-land CLI ticket options":
	# https://github.com/dmitry-ai/harness/issues/1273
	# 2026-12-31
	# "Expose explicit --batch flag on worktree-land CLI":
	# https://github.com/dmitry-ai/harness/issues/1558
	dfh_register_command('worktree-land', 'Rebase, test once, fast-forward merge, and remove (unless --keep) one or more task worktrees under cooperative FIFO lease', (('worktree', {'type': Path, 'nargs': '*'}), ('--batch', {'action': 'store_true', 'help': 'Require batch landing via BatchWorktreeLander for two or more linked worktrees'}), ('--keep', {'action': 'store_true', 'help': 'Keep the linked worktree and task branch after landing'}), ('--no-tests', {'action': 'store_true'}), ('--no-tests-reason', {'help': 'Audited justification (>= 30 chars) required when passing --no-tests on an executable diff'}), ('--owner', {}), ('--push', {'action': 'store_true'}), ('--record-impact', {'action': 'store_true', 'help': 'Enable PEP 669 dynamic test impact recording during full-anchor landing'}), ('--remove', {'action': 'store_true', 'help': 'Remove the linked worktree after landing (default)'}), ('--repo', {'type': Path, 'help': 'Main repository root for --wait-ticket when worktree path is omitted or already removed'}), ('--shell-wait-budget', {'type': float, 'help': 'Optional foreground wait budget in seconds before returning queued_pending with a resumable ticket_id'}), ('--suite-timeout', {'type': float, 'help': 'Optional pytest-xdist suite execution timeout in seconds'}), ('--tag', {'action': 'store_true', 'help': 'Assign a daily-counter Git tag on each landed commit tip and push it when --push is set'}), ('--target', {'default': 'main'}), ('--timeout', {'type': float, 'default': 600.0}), ('--wait-ticket', {'help': 'Resume waiting for an existing LandingQueue ticket_id'}), ('--workers', {'type': int})), _handler('dfh_exec_worktree_land'))
	dfh_register_command('worktree-status', 'List linked git worktrees and dirty status for a repository', (('repo', {'type': Path}),), _handler('dfh_exec_worktree_status'))
	# 2026-12-27 "Ratcheted PHP Xref verification": https://github.com/dmitry-ai/harness/issues/1066
	dfh_register_command('xref-check', 'Validate navigable cross-reference annotations (@used-by, @uses, @see, @override)', (('repo', {'type': Path}), ('--lang', {'choices': ('all', 'python', 'js', 'java', 'php'), 'default': 'all'}), ('--file', {'action': 'append', 'default': []}), ('--format', {'choices': ('json', 'text'), 'default': 'json'})), _handler('dfh_exec_xref_check'), exit_code_fn=lambda res: 0 if res.get('valid') else 2, text_fn=_handler('dfh_format_xref'))
	dfh_register_command('xref-sync', 'Synchronize navigable @used-by and @override/@see cross-reference annotations', (('repo', {'type': Path}), ('--lang', {'choices': ('all', 'python', 'js', 'java', 'php'), 'default': 'all'}), ('--dry-run', {'action': 'store_true'}), ('--file', {'action': 'append', 'default': []}), ('--format', {'choices': ('json', 'text'), 'default': 'json'})), _handler('dfh_exec_xref_sync'), text_fn=_handler('dfh_format_xref'))
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__add_all_subparsers()`
# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__add_targeted_subparser()`
# @used-by tests/101–120/101.py::T101::t1
# @used-by tests/101–120/104.py::T104::t11
# @used-by tests/101–120/112.py::T112::t1
# @used-by tests/121–140/134.py::T134::t1
# @used-by tests/121–140/139.py::T139::t12
# @used-by tests/141–160/145.py::T145::t6
# @used-by tests/141–160/149.py::T149::t4
# @used-by tests/161–180/168.py::T168::t8
# @used-by tests/181–200/186.py::T186::t2
# @used-by tests/181–200/188.py::T188::t4
# @used-by tests/181–200/199.py::T199::t5
# @used-by tests/1–20/16.py::T16::t14
# @used-by tests/1–20/17.py::T17::_build_parser
# @used-by tests/201–220/207.py::T207::t1
# @used-by tests/201–220/208.py::T208::t10
# @used-by tests/21–40/40.py::T40::t12
# @used-by tests/21–40/40.py::T40::t16
# @used-by tests/21–40/40.py::T40::t5
# @used-by tests/241–260/243.py
# @used-by tests/241–260/243.py::T243::t5
# @used-by tests/241–260/249.py::T249::t4
# @used-by tests/41–60/46.py::T46::t5
# @used-by tests/41–60/46.py::T46::t9
# @used-by tests/41–60/55.py::T55::t5
# @used-by tests/61–80/64.py
# @used-by tests/61–80/64.py::T64::t6
# @used-by tests/61–80/65.py::T65::t8
# @used-by tests/81–100/92.py::T92::t1
# @used-by tests/81–100/94.py::T94::t1
# @used-by tests/81–100/95.py::T95::t1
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
# @used-by tests/101–120/118.py::T118::t10
# @used-by tests/121–140/131.py::T131::t5
# @used-by tests/181–200/188.py::T188::t1
# @used-by tests/1–20/10.py::T10::t3
# @used-by tests/1–20/10.py::T10::t6
# @used-by tests/1–20/17.py
# @used-by tests/201–220/203.py::T203::t5
# @used-by tests/201–220/207.py::T207::t1
# @used-by tests/201–220/207.py::T207::t3
# @used-by tests/201–220/215.py::T215::t1
# @used-by tests/221–240/227.py::T227::t13
# @used-by tests/221–240/227.py::T227::t7
# @used-by tests/241–260/243.py
# @used-by tests/241–260/243.py::T243::t5
# @used-by tests/241–260/258.py::T258::t7
# @used-by tests/241–260/260.py::T260::t6
# @used-by tests/41–60/59.py::T59::t6
# @used-by tests/61–80/61.py::T61::t5
# @used-by tests/61–80/73.py::T73::t8
# @used-by tests/81–100/85.py::T85::t5
# @used-by tests/81–100/88.py::T88::t15
def dfh_ensure_builtin_plugins(target_cmd: str | None=None) -> None:
	if not REGISTRY:
		_LOADED_GROUPS.clear()
	if None is target_cmd:
		_register_builtins()
	elif target_cmd not in REGISTRY:
		# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
		# 2026-12-27 "Add Sucuri WAF API client and sucuri-waf CLI command": https://github.com/dmitry-ai/harness/issues/1032
		# 2026-12-28
		# "Implement Emergency Mode CLI commands and lazy registry wiring":
		# https://github.com/dmitry-ai/harness/issues/1154
		grp = next((name for name, cmds in _GROUP_COMMANDS if target_cmd in cmds), 'core')
		_register_builtins(grp)
# @used-by :func:`_register_analysis_builtins()`
# @used-by :func:`_register_browser_builtins()`
# @used-by :func:`_register_cli_group()`
# @used-by :func:`_register_magento_builtins()`
# @used-by :func:`_register_override_group()`
# @used-by :func:`_register_runtime_builtins()`
# @used-by :func:`_register_tool_group()`
# @used-by :func:`_register_v3_group()`
def dfh_register_command(name: str, help_text: str, specs: tuple | list, handler: Callable, *, exit_code_fn: Callable | None=None, text_fn: Callable | None=None) -> None:
	REGISTRY[name] = {'help': help_text, 'specs': specs, 'handler': handler, 'exit_code_fn': exit_code_fn, 'text_fn': text_fn}
# @used-by :func:`_exec_cli_docs()`
def dfh_registered_commands() -> tuple[str, ...]:
	dfh_ensure_builtin_plugins()
	return tuple(sorted(REGISTRY))
# @used-by :func:`_exec_cli_docs()`
def dfh_render_cli_index() -> str:
	dfh_ensure_builtin_plugins()
	lines = ['# Registered CLI Commands', '']
	for name, entry in sorted(REGISTRY.items()):
		lines.append(f"- `{name}` — {entry['help']}.  ")
	return '\n'.join(lines) + '\n'