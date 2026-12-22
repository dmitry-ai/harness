# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-11-26 "Cache template Git repositories and in-process CLI helpers in slow test fixtures": https://github.com/dmitry-ai/harness/issues/355
from __future__ import annotations
from collections.abc import Mapping
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
import atexit
import io
import os
import shutil
import subprocess
import sys
import tempfile
SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_BARE_TEMPLATES: dict[str, Path] = {}
_CACHE_DIRS: list[tempfile.TemporaryDirectory] = []
_PAIR_TEMPLATES: dict[tuple[str, str], tuple[Path, Path, str]] = {}
_WORK_TEMPLATES: dict[str, Path] = {}
# @used-by :func:`clone_template_git_repo()`
def _append_origin_remote(cfg: Path, remote_url: str, push_url: str | None, *, instead_of: str | None=None) -> None:
	lines = ['[remote "origin"]', f'\turl = {remote_url}']
	if None is not push_url:
		lines.append(f'\tpushurl = {push_url}')
	lines.append('\tfetch = +refs/heads/*:refs/remotes/origin/*')
	if None is not instead_of and None is not push_url:
		lines.extend([f'[url "{push_url}"]', f'\tinsteadOf = {instead_of}'])
	cfg.write_text(cfg.read_text(encoding='utf-8') + '\n'.join(lines) + '\n', encoding='utf-8')
# @used-by :func:`_template_root()`
def _cleanup_templates() -> None:
	_BARE_TEMPLATES.clear()
	_PAIR_TEMPLATES.clear()
	_WORK_TEMPLATES.clear()
	while _CACHE_DIRS:
		td = _CACHE_DIRS.pop()
		try:
			td.cleanup()
		except OSError:
			shutil.rmtree(td.name, ignore_errors=True)
# @used-by :func:`run_harness_inprocess()`
def _clear_harness_caches() -> None:
	from agent_tools import path_cache, path_registry
	path_registry.clear_registry_cache()
	path_cache.clear_path_cache()
# @used-by :func:`run_harness_inprocess()`
def _exit_code_from_system_exit(exc: SystemExit, err_buf: io.StringIO) -> int:
	code = exc.code
	if None is code:
		r = 0
	elif isinstance(code, int):
		r = int(code)
	else:
		err_buf.write(f'{code}\n')
		r = 1
	return r
# @used-by :func:`_build_committed_pair_template()`
# @used-by :func:`clone_template_bare_repo()`
# @used-by :func:`clone_template_git_repo()`
def _template_root() -> Path:
	if not _CACHE_DIRS:
		_CACHE_DIRS.append(tempfile.TemporaryDirectory(prefix='harness-git-tmpl-'))
		atexit.register(_cleanup_templates)
	return Path(_CACHE_DIRS[0].name).resolve()
# @used-by :func:`_build_committed_pair_template()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_clone_template_bare_repo_caches_init_and_supports_push()`
# @used-by :meth:`test_turn_completion.AntigravityCompletionTests.test_code_and_issue_lifecycle_gate_blocks_uncommitted_unpushed_and_open_issue_in_prepare()`
# @used-by :meth:`test_turn_completion.AntigravityCompletionTests.test_git_blob_size_gates_cygwin_paths_and_stale_credential_locks()`
# @used-by :meth:`test_turn_completion.IssueLifecycleTests.test_mixed_multi_commit_closed_issues_and_open_backlog_issue()`
# @used-by :meth:`test_turn_completion.IssueLifecycleTests.test_multi_subtask_parent_and_child_commits_enforced_in_lifecycle()`
# @used-by :meth:`test_turn_completion.IssueLifecycleTests.test_post_audit_turn_isolation_diagnostic_parent_and_unclosed_parent_checks()`
def clone_template_bare_repo(dest: Path, *, initial_branch: str='main') -> Path:
	tmpl = _BARE_TEMPLATES.get(initial_branch)
	if None is tmpl or (not tmpl.is_dir()):
		tmpl = _template_root() / f'bare-{len(_BARE_TEMPLATES)}.git'
		subprocess.run(['git', 'init', '--bare', '-b', initial_branch, str(tmpl)], check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
		_BARE_TEMPLATES[initial_branch] = tmpl
	target = Path(dest)
	shutil.copytree(tmpl, target, dirs_exist_ok=True)
	assert (target / 'HEAD').is_file(), f'Template bare HEAD missing in {target}'
	return target
# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
# @used-by :func:`clone_template_committed_pair()`
def _build_committed_pair_template(key: str, files: Mapping[str, str | bytes], commit_message: str, initial_branch: str) -> tuple[Path, Path, str]:
	idx = len(_PAIR_TEMPLATES)
	tmpl_bare = _template_root() / f'pair-bare-{idx}.git'
	tmpl_work = _template_root() / f'pair-work-{idx}'
	clone_template_bare_repo(tmpl_bare, initial_branch=initial_branch)
	bare_pos = tmpl_bare.as_posix()
	clone_template_git_repo(tmpl_work, initial_branch=initial_branch, remote_url=bare_pos)
	for rel, body in sorted(files.items()):
		fp = tmpl_work / rel
		fp.parent.mkdir(parents=True, exist_ok=True)
		if isinstance(body, bytes):
			fp.write_bytes(body)
		else:
			fp.write_text(body, encoding='utf-8', newline='\n')
	for args in (('add', '-A'), ('commit', '--no-verify', '-m', commit_message), ('push', '-u', 'origin', initial_branch)):
		subprocess.run(['git', '--no-optional-locks', '-C', str(tmpl_work), *args], check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
	entry = (tmpl_work, tmpl_bare, bare_pos)
	_PAIR_TEMPLATES[(key, initial_branch)] = entry
	return entry
# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
# @used-by :func:`test_batch_worktree_lander._init_batch_repo()`
# @used-by :func:`test_canary_structural_budget._seed_canary_repo()`
# @used-by :func:`test_issue_first_completion._init_github_project()`
# @used-by :func:`test_mixed_commit_audit._init_bulk_repo()`
# @used-by :func:`test_runtime_snapshot._seed_harness_git_repo()`
# @used-by :func:`test_snapshot_latency_and_delegation_policy._seed_canary_repo()`
# @used-by :func:`test_tdd_completion._build_template_project()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_clone_template_committed_pair_caches_commit_and_push_and_isolates()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_similar_projects_parity_gate_stop_hook_pre_invocation_and_exemption()`
def clone_template_committed_pair(work_dest: Path, bare_dest: Path, *, key: str, files: Mapping[str, str | bytes], commit_message: str='init', initial_branch: str='main', remote_url: str | None=None, use_instead_of: bool=False) -> tuple[Path, Path]:
	cached = _PAIR_TEMPLATES.get((key, initial_branch))
	if None is cached or (not cached[0].is_dir()) or (not cached[1].is_dir()):
		cached = _build_committed_pair_template(key, files, commit_message, initial_branch)
	tmpl_work, tmpl_bare, bare_pos = cached
	work_t, bare_t = (Path(work_dest), Path(bare_dest))
	shutil.copytree(tmpl_bare, bare_t, dirs_exist_ok=True)
	shutil.copytree(tmpl_work, work_t, dirs_exist_ok=True)
	cfg = work_t / '.git/config'
	new_bare = bare_t.as_posix()
	if None is remote_url:
		cfg.write_text(cfg.read_text(encoding='utf-8').replace(bare_pos, new_bare), encoding='utf-8')
	else:
		txt = cfg.read_text(encoding='utf-8').replace(f'\turl = {bare_pos}', f'\turl = {remote_url}\n\tpushurl = {new_bare}')
		if use_instead_of:
			txt += f'[url "{new_bare}"]\n\tinsteadOf = {remote_url}\n'
		cfg.write_text(txt, encoding='utf-8')
	return (work_t, bare_t)
# @used-by :func:`_build_committed_pair_template()`
# @used-by :func:`test_commit_message_policy_spec._init_repo()`
# @used-by :func:`test_tdd_git_gate._init_repo()`
# @used-by :func:`test_wt1_2_runner_priority_and_preflight_cov._seed_multi_test_repo()`
# @used-by :meth:`problem_report_fixtures.ProblemReportFixtureBuilder.__seed_git_repo()`
# @used-by :meth:`test_agents_loader.AgentsLoaderTests.test_issue_tracked_code_repo_requires_github_issue_url_in_code_and_commit_message()`
# @used-by :meth:`test_agents_loader.AgentsLoaderTests.test_read_git_and_git_shim_and_unflagged_detector()`
# @used-by :meth:`test_agents_loader.AgentsLoaderTests.test_shell_audit_inspector_and_single_pass_repo_gate_commit()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_clone_template_bare_repo_caches_init_and_supports_push()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_clone_template_git_repo_caches_init_and_isolates_clones()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_answer_check_detects_link5_doc4_verify1_and_exec5_without_disk_side_effects()`
# @used-by :meth:`test_turn_completion.AntigravityCompletionTests.test_code_and_issue_lifecycle_gate_blocks_uncommitted_unpushed_and_open_issue_in_prepare()`
# @used-by :meth:`test_turn_completion.AntigravityCompletionTests.test_git_blob_size_gates_cygwin_paths_and_stale_credential_locks()`
# @used-by :meth:`test_turn_completion.IssueLifecycleTests.test_mixed_multi_commit_closed_issues_and_open_backlog_issue()`
# @used-by :meth:`test_turn_completion.IssueLifecycleTests.test_multi_subtask_parent_and_child_commits_enforced_in_lifecycle()`
# @used-by :meth:`test_turn_completion.IssueLifecycleTests.test_post_audit_turn_isolation_diagnostic_parent_and_unclosed_parent_checks()`
# @used-by :meth:`test_worktree_flow.WorktreeFlowTests._init_repo()`
# @used-by :meth:`test_worktree_flow.WorktreeFlowTests.test_isolated_temp_project_ignores_unrelated_host_worktree_cwd()`
# @used-by :meth:`test_worktree_flow.WorktreeFlowTests.test_resolve_code_scope_keeps_active_worktree_for_new_files_and_falls_back_after_cleanup()`
# @used-by :meth:`test_wt1_1_atomic_snapshot_and_watchdog.AtomicSnapshotAndWatchdogTests.test_04_batch_worktree_lander_preserves_main_head_on_canary_failure()`
def clone_template_git_repo(dest: Path, *, initial_branch: str='main', remote_url: str | None=None, push_url: str | None=None, instead_of: str | None=None) -> Path:
	tmpl = _WORK_TEMPLATES.get(initial_branch)
	if None is tmpl or (not tmpl.is_dir()):
		tmpl = _template_root() / f'work-{len(_WORK_TEMPLATES)}'
		tmpl.mkdir(parents=True, exist_ok=True)
		subprocess.run(['git', 'init', '-b', initial_branch, str(tmpl)], check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
		cfg = tmpl / '.git/config'
		cfg.write_text(cfg.read_text(encoding='utf-8') + '[user]\n\temail = test@example.com\n\tname = Test User\n', encoding='utf-8')
		_WORK_TEMPLATES[initial_branch] = tmpl
	target = Path(dest)
	shutil.copytree(tmpl, target, dirs_exist_ok=True)
	assert (target / '.git/config').is_file(), f'Template git config missing in {target}'
	if None is not remote_url:
		_append_origin_remote(target / '.git/config', remote_url, push_url, instead_of=instead_of)
	return target
# @used-by :func:`test_finalized_project_contract._run_harness()`
# @used-by :func:`test_project_rename._run_harness()`
# @used-by :func:`test_upwork_init_e2e._run_cli()`
# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_04_problem_metadata_cli_conversation_flag_and_launcher_title_filter()`
# @used-by :meth:`test_cross_repo_null_issue_and_problem_metadata_cli.CrossRepoNullIssueAndProblemMetadataCliTests.test_05_f1_to_f4_verified_clean_relative_path_platform_and_non_file_uri_hardening()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_run_harness_inprocess_executes_cli_isolates_env_cwd_and_clears_caches()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_run_harness_inprocess_restores_env_and_cwd_on_system_exit_and_exception()`
# @used-by :meth:`test_issue_first_completion.IssueFirstTurnCompletionAndGitTests.test_cli_issue_first_check_read_only_and_legacy_delivered_immutability()`
# @used-by :meth:`test_problem_report_governance.ProblemReportGovernanceTests.test_standalone_four_track_accepts_nested_and_rejects_flat_h1_and_allows_user_requested_open_issue()`
# @used-by :meth:`test_tdd_completion.TddTurnCompletionAndCliTests.test_cli_ratchet_ok_and_tdd_check_commands()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_answer_check_detects_link5_doc4_verify1_and_exec5_without_disk_side_effects()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_antigravity_journal_conversation_auto_titling_and_comma_append()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_pre_invocation_hook_idempotent_turn_begin_child_skip_terminate_and_dry_run()`
def run_harness_inprocess(args: list[str] | tuple[str, ...], *, cwd: Path | None=None, env: dict[str, str] | None=None) -> subprocess.CompletedProcess:
	from agent_tools import upwork_project
	arg_list = [str(a) for a in args]
	old_env = dict(os.environ)
	old_cwd = os.getcwd()
	out_buf = io.StringIO()
	err_buf = io.StringIO()
	rc = 0
	try:
		if None is not env:
			os.environ.clear()
			os.environ.update({str(k): str(v) for k, v in env.items()})
		if None is not cwd:
			os.chdir(cwd)
		_clear_harness_caches()
		with redirect_stdout(out_buf), redirect_stderr(err_buf):
			try:
				raw_rc = upwork_project.main(arg_list)
				rc = 0 if None is raw_rc else int(raw_rc)
			except SystemExit as exc:
				rc = _exit_code_from_system_exit(exc, err_buf)
	finally:
		os.chdir(old_cwd)
		os.environ.clear()
		os.environ.update(old_env)
		_clear_harness_caches()
	return subprocess.CompletedProcess(['harness.py', *arg_list], rc, out_buf.getvalue(), err_buf.getvalue())
