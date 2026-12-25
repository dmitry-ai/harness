# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-11-26 "Cache template Git repositories and in-process CLI helpers in slow test fixtures": https://github.com/dmitry-ai/harness/issues/355
from __future__ import annotations
from collections.abc import Iterator, Mapping
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from pathlib import Path
from subprocess import CompletedProcess
import hashlib
import io
import os
import shutil
import struct
import sys
import zlib
SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
from Df.Harness.Upwork.CliRunner import CliRunner as _WarmCliRunner
from Df.Harness.lib import cli_operation_defs as _warm_op_defs, completion_cli_defs as _warm_comp_defs
from agent_tools import cli_common as _warm_cli_common, cli_registry as _warm_cli_reg, operations as _warm_ops, path_cache, path_registry, upwork_project
from agent_tools.issues import repo_locator as _warm_locator
_BARE_CONFIG = '[core]\n\trepositoryformatversion = 0\n\tfilemode = false\n\tbare = true\n\tsymlinks = false\n\tignorecase = true\n'
_EMPTY_INDEX_BODY = b'DIRC' + struct.pack('>II', 2, 0)
_EMPTY_INDEX = _EMPTY_INDEX_BODY + hashlib.sha1(_EMPTY_INDEX_BODY).digest()
_PAIR_TEMPLATES: dict[tuple[str, str], tuple[dict[str, bytes], dict[str, bytes], dict[str, str], str]] = {}
_WARM_MODULES = (_WarmCliRunner, _warm_cli_common, _warm_cli_reg, _warm_comp_defs, _warm_locator, _warm_op_defs, _warm_ops)
_WORK_CONFIG = '[core]\n\trepositoryformatversion = 0\n\tfilemode = false\n\tbare = false\n\tlogallrefupdates = true\n\tsymlinks = false\n\tignorecase = true\n\tautocrlf = false\n\ttrustctime = false\n[user]\n\temail = test@example.com\n\tname = Test User\n'
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
class FakeClock:
	# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_fake_clock_and_run_hook_inprocess_isolate_state()`
	def __init__(self, start: float=1_700_000_000.0) -> None:
		self.__now = float(start)
		self.sleeps: list[float] = []
	# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_fake_clock_and_run_hook_inprocess_isolate_state()`
	def advance(self, seconds: float) -> float:
		self.__now += float(seconds)
		return self.__now
	# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_fake_clock_and_run_hook_inprocess_isolate_state()`
	def monotonic(self) -> float:
		return self.__now
	# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_fake_clock_and_run_hook_inprocess_isolate_state()`
	def sleep(self, seconds: float) -> None:
		val = max(0.0, float(seconds))
		self.sleeps.append(val)
		self.__now += val
	# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_fake_clock_and_run_hook_inprocess_isolate_state()`
	def time(self) -> float:
		return self.__now
# @used-by :func:`clone_template_committed_pair()`
# @used-by :func:`clone_template_git_repo()`
def _append_origin_remote(cfg: Path, remote_url: str, push_url: str | None, *, instead_of: str | None=None) -> None:
	lines = ['[remote "origin"]', f'\turl = {remote_url}', *([f'\tpushurl = {push_url}'] if None is not push_url else []), '\tfetch = +refs/heads/*:refs/remotes/origin/*', *([f'[url "{push_url}"]', f'\tinsteadOf = {instead_of}'] if None is not instead_of and None is not push_url else [])]
	cfg.write_text(cfg.read_text(encoding='utf-8') + '\n'.join(lines) + '\n', encoding='utf-8', newline='\n')
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`fast_git_commit()`
def _apply_worktree_files(work_dir: Path, files: Mapping[str, str | bytes | None]) -> None:
	for rel, body in sorted(files.items()):
		fp = work_dir / rel
		if None is body:
			fp.unlink(missing_ok=True)
		else:
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_bytes(body if isinstance(body, bytes) else body.encode('utf-8'))
# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`clone_template_committed_pair()`
def _build_committed_pair_template(key: str, files: Mapping[str, str | bytes], commit_message: str, initial_branch: str) -> tuple[dict[str, bytes], dict[str, bytes], dict[str, str], str]:
	work_bytes, obj_store, blob_oids = ({}, {}, {})
	for rel, body in sorted(files.items()):
		norm = rel.replace('\\', '/').strip('/')
		raw = body if isinstance(body, bytes) else body.encode('utf-8')
		work_bytes[norm] = raw
		blob_oids[norm] = _pack_object_mem(obj_store, 'blob', raw)
	tree_oid = _build_tree_mem(obj_store, blob_oids)
	commit_oid = _pack_commit_mem(obj_store, tree_oid, commit_message, None, 1_700_000_000)
	entry = (work_bytes, obj_store, blob_oids, commit_oid)
	_PAIR_TEMPLATES[(key, initial_branch)] = entry
	return entry
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`_build_committed_pair_template()`
# @used-by :func:`fast_git_commit()`
def _build_tree_mem(obj_store: dict[str, bytes], blobs: Mapping[str, str]) -> str:
	root: dict[str, object] = {}
	for rel, oid in sorted(blobs.items()):
		parts = [seg for seg in rel.split('/') if seg]
		cur = root
		for seg in parts[:-1]:
			nxt = cur.setdefault(seg, {})
			if isinstance(nxt, dict):
				cur = nxt
		if parts:
			cur[parts[-1]] = oid
	return _build_tree_mem_level(obj_store, root)
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`_build_tree_mem()`
def _build_tree_mem_level(obj_store: dict[str, bytes], node: dict[str, object]) -> str:
	rows: list[tuple[bytes, str, str, str]] = []
	for name, val in node.items():
		if isinstance(val, str):
			rows.append((name.encode('utf-8'), name, '100644', val))
		else:
			sub_oid = _build_tree_mem_level(obj_store, val) if isinstance(val, dict) else ''
			rows.append((f'{name}/'.encode('utf-8'), name, '40000', sub_oid))
	rows.sort(key=lambda item: item[0])
	return _pack_object_mem(obj_store, 'tree', b''.join((f'{m} {n}\x00'.encode('utf-8') + bytes.fromhex(o) for _, n, m, o in rows)))
# @used-by :func:`_isolated_runtime()`
def _clear_harness_caches() -> None:
	if _WARM_MODULES:
		path_registry.clear_registry_cache()
		path_cache.clear_path_cache()
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`fast_git_commit()`
# @used-by :func:`fast_git_worktree()`
def _collect_work_blobs(work_dir: Path, obj_store: dict[str, bytes]) -> tuple[dict[str, str], list[tuple[str, str, os.stat_result]]]:
	blobs: dict[str, str] = {}
	rows: list[tuple[str, str, os.stat_result]] = []
	for dirpath, dirnames, filenames in os.walk(work_dir):
		dirnames[:] = [d for d in dirnames if '.git' != d]
		dp = Path(dirpath)
		for fn in filenames:
			if '.git' != fn:
				fp = dp / fn
				rel = fp.relative_to(work_dir).as_posix()
				oid = _pack_object_mem(obj_store, 'blob', fp.read_bytes())
				blobs[rel] = oid
				rows.append((rel, oid, fp.stat()))
	rows.sort(key=lambda item: item[0].encode('utf-8'))
	return (blobs, rows)
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`fast_git_commit()`
def _copy_missing_objects(src_common: Path, dst_bare: Path) -> None:
	src_objs, dst_objs = (src_common / 'objects', dst_bare / 'objects')
	for fan in src_objs.iterdir():
		if fan.is_dir() and 2 == len(fan.name):
			for obj in fan.iterdir():
				target = dst_objs / fan.name / obj.name
				if not target.is_file():
					target.parent.mkdir(parents=True, exist_ok=True)
					shutil.copy2(obj, target)
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`run_hook_inprocess()`
def _dispatch_hook(hook_name: str, payload: dict, backend_override: Path | None) -> dict:
	key = hook_name.strip().lower().removesuffix('.py')
	if key in ('check_markdown_slop', 'markdown_slop'):
		import check_markdown_slop
		r = check_markdown_slop._evaluate_payload(payload)
	elif key in ('check_pre_invocation', 'pre_invocation'):
		import check_pre_invocation
		r = check_pre_invocation.evaluate_pre_invocation_payload(payload, backend_override=backend_override)
	elif key in ('check_rules_and_server_gate', 'pre_tool_use'):
		import check_rules_and_server_gate
		r = check_rules_and_server_gate._evaluate_payload(payload)
	elif key in ('check_stop_gate', 'stop'):
		import check_stop_gate
		r = check_stop_gate.evaluate_stop_payload(payload, backend_override=backend_override)
	else:
		raise ValueError(f'Unknown hook: {hook_name}')
	return r
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`_write_git_index()`
def _encode_index_entry(rel: str, oid: str, st: os.stat_result) -> bytes:
	name_b = rel.encode('utf-8')
	c_s, c_ns = divmod(int(st.st_ctime_ns), 1_000_000_000)
	m_s, m_ns = divmod(int(st.st_mtime_ns), 1_000_000_000)
	hdr = struct.pack('>10I20sH', c_s & 0xFFFFFFFF, c_ns & 0xFFFFFFFF, m_s & 0xFFFFFFFF, m_ns & 0xFFFFFFFF, 0, 0, 0o100644, 0, 0, int(st.st_size) & 0xFFFFFFFF, bytes.fromhex(oid), min(len(name_b), 0x0FFF))
	return hdr + name_b + (b'\x00' * (8 - ((62 + len(name_b)) % 8)))
# @used-by :func:`run_harness_inprocess()`
def _exit_code_from_system_exit(exc: SystemExit, err_buf: io.StringIO) -> int:
	if None is not exc.code and not isinstance(exc.code, int):
		err_buf.write(f'{exc.code}\n')
	return 0 if None is exc.code else (int(exc.code) if isinstance(exc.code, int) else 1)
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`clone_template_bare_repo()`
# @used-by :func:`clone_template_committed_pair()`
# @used-by :func:`clone_template_git_repo()`
def _init_git_layout(git_dir: Path, initial_branch: str, config_text: str, *, is_bare: bool) -> None:
	(git_dir / 'objects').mkdir(parents=True, exist_ok=True)
	(git_dir / 'refs/heads').mkdir(parents=True, exist_ok=True)
	(git_dir / 'HEAD').write_bytes(f'ref: refs/heads/{initial_branch}\n'.encode('utf-8'))
	(git_dir / 'config').write_bytes(config_text.encode('utf-8'))
	if not is_bare:
		(git_dir / 'index').write_bytes(_EMPTY_INDEX)
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`run_harness_inprocess()`
# @used-by :func:`run_hook_inprocess()`
@contextmanager
def _isolated_runtime(cwd: Path | None, env: Mapping[str, str] | None) -> Iterator[None]:
	old_env, old_cwd = (dict(os.environ), os.getcwd())
	try:
		if None is not env:
			os.environ.clear()
			os.environ.update({str(k): str(v) for k, v in env.items()})
		if None is not cwd:
			os.chdir(cwd)
		_clear_harness_caches()
		yield
	finally:
		os.chdir(old_cwd)
		os.environ.clear()
		os.environ.update(old_env)
		_clear_harness_caches()
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`_build_committed_pair_template()`
# @used-by :func:`fast_git_commit()`
def _pack_commit_mem(obj_store: dict[str, bytes], tree_oid: str, message: str, parent_oid: str | None, timestamp: int) -> str:
	ident, msg = (f'Test User <test@example.com> {timestamp} +0000', message.rstrip('\n'))
	lines = [f'tree {tree_oid}', *([f'parent {parent_oid}'] if None is not parent_oid else []), f'author {ident}', f'committer {ident}', '', f'{msg}\n']
	return _pack_object_mem(obj_store, 'commit', '\n'.join(lines).encode('utf-8'))
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`_build_committed_pair_template()`
# @used-by :func:`_build_tree_mem_level()`
# @used-by :func:`_collect_work_blobs()`
# @used-by :func:`_pack_commit_mem()`
def _pack_object_mem(obj_store: dict[str, bytes], kind: str, body: bytes) -> str:
	raw = f'{kind} {len(body)}\x00'.encode('ascii') + body
	oid = hashlib.sha1(raw).hexdigest()
	if oid not in obj_store:
		obj_store[oid] = zlib.compress(raw, level=1)
	return oid
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`fast_git_commit()`
# @used-by :func:`fast_git_worktree()`
def _read_head_state(git_dir: Path, common_dir: Path, branch: str | None) -> tuple[str, str, str | None]:
	head_fp = git_dir / 'HEAD'
	if None is not branch:
		ref_rel = f'refs/heads/{branch}'
		head_fp.write_text(f'ref: {ref_rel}\n', encoding='utf-8', newline='\n')
	else:
		raw = head_fp.read_text(encoding='utf-8').strip() if head_fp.is_file() else 'ref: refs/heads/main'
		ref_rel = raw[5:].strip() if raw.startswith('ref:') else 'refs/heads/main'
	ref_fp = common_dir / ref_rel
	parent_oid = ref_fp.read_text(encoding='utf-8').strip() if ref_fp.is_file() else None
	return (ref_rel, ref_rel.removeprefix('refs/heads/'), parent_oid or None)
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`fast_git_commit()`
# @used-by :func:`fast_git_worktree()`
def _resolve_git_dirs(repo: Path) -> tuple[Path, Path]:
	dot_git = Path(repo) / '.git'
	if dot_git.is_dir():
		r = (dot_git, dot_git)
	else:
		git_dir = Path(dot_git.read_text(encoding='utf-8').strip().removeprefix('gitdir:').strip()).resolve()
		c_file = git_dir / 'commondir'
		common_dir = (git_dir / c_file.read_text(encoding='utf-8').strip()).resolve() if c_file.is_file() else git_dir
		r = (git_dir, common_dir)
	return r
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`clone_template_committed_pair()`
# @used-by :func:`fast_git_commit()`
# @used-by :func:`fast_git_worktree()`
def _write_git_index(index_path: Path, rows: list[tuple[str, str, os.stat_result]]) -> None:
	body = b'DIRC' + struct.pack('>II', 2, len(rows)) + b''.join((_encode_index_entry(rel, oid, st) for rel, oid, st in rows))
	index_path.write_bytes(body + hashlib.sha1(body).digest())
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`clone_template_committed_pair()`
# @used-by :func:`fast_git_commit()`
# @used-by :func:`fast_git_worktree()`
def _write_object_map(git_dir: Path, obj_store: Mapping[str, bytes]) -> None:
	objs = git_dir / 'objects'
	for oid, zdata in obj_store.items():
		fp = objs / oid[:2] / oid[2:]
		if not fp.is_file():
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_bytes(zdata)
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`clone_template_committed_pair()`
# @used-by :func:`fast_git_commit()`
# @used-by :func:`fast_git_worktree()`
def _write_ref(base_dir: Path, ref_rel: str, oid: str) -> None:
	fp = base_dir / ref_rel
	fp.parent.mkdir(parents=True, exist_ok=True)
	fp.write_bytes(f'{oid}\n'.encode('ascii'))
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_clone_template_bare_repo_caches_init_and_supports_push()`
# @used-by :meth:`test_turn_completion.AntigravityCompletionTests.test_code_and_issue_lifecycle_gate_blocks_uncommitted_unpushed_and_open_issue_in_prepare()`
# @used-by :meth:`test_turn_completion.AntigravityCompletionTests.test_git_blob_size_gates_cygwin_paths_and_stale_credential_locks()`
# @used-by :meth:`test_turn_completion.IssueLifecycleTests.test_mixed_multi_commit_closed_issues_and_open_backlog_issue()`
# @used-by :meth:`test_turn_completion.IssueLifecycleTests.test_multi_subtask_parent_and_child_commits_enforced_in_lifecycle()`
# @used-by :meth:`test_turn_completion.IssueLifecycleTests.test_post_audit_turn_isolation_diagnostic_parent_and_unclosed_parent_checks()`
def clone_template_bare_repo(dest: Path, *, initial_branch: str='main') -> Path:
	target = Path(dest)
	_init_git_layout(target, initial_branch, _BARE_CONFIG, is_bare=True)
	assert (target / 'HEAD').is_file(), f'Template bare HEAD missing in {target}'
	return target
# 2026-12-21 "Extend git_fixture_cache and migrate WT-5.1 slow test fixtures": https://github.com/dmitry-ai/harness/issues/804
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`test_batch_worktree_lander._init_batch_repo()`
# @used-by :func:`test_canary_structural_budget._seed_canary_repo()`
# @used-by :func:`test_issue_first_completion._init_github_project()`
# @used-by :func:`test_mixed_commit_audit._init_bulk_repo()`
# @used-by :func:`test_runtime_snapshot._seed_harness_git_repo()`
# @used-by :func:`test_snapshot_latency_and_delegation_policy._seed_canary_repo()`
# @used-by :func:`test_tdd_completion._build_template_project()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_clone_template_committed_pair_caches_commit_and_push_and_isolates()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_fast_git_commit_and_worktree_build_valid_objects_and_index()`
# @used-by :meth:`test_turn_completion.AntigravityAddonsIntegrationTests.test_similar_projects_parity_gate_stop_hook_pre_invocation_and_exemption()`
def clone_template_committed_pair(work_dest: Path, bare_dest: Path, *, key: str, files: Mapping[str, str | bytes], commit_message: str='init', initial_branch: str='main', remote_url: str | None=None, use_instead_of: bool=False) -> tuple[Path, Path]:
	cached = _PAIR_TEMPLATES.get((key, initial_branch)) or _build_committed_pair_template(key, files, commit_message, initial_branch)
	work_bytes, obj_store, blob_oids, commit_oid = cached
	work_t, bare_t = (Path(work_dest), Path(bare_dest))
	_init_git_layout(bare_t, initial_branch, _BARE_CONFIG, is_bare=True)
	_init_git_layout(work_t / '.git', initial_branch, _WORK_CONFIG, is_bare=False)
	_write_object_map(bare_t, obj_store)
	_write_object_map(work_t / '.git', obj_store)
	_write_ref(bare_t, f'refs/heads/{initial_branch}', commit_oid)
	_write_ref(work_t / '.git', f'refs/heads/{initial_branch}', commit_oid)
	_write_ref(work_t / '.git', f'refs/remotes/origin/{initial_branch}', commit_oid)
	rows: list[tuple[str, str, os.stat_result]] = []
	for rel, raw in work_bytes.items():
		fp = work_t / rel
		fp.parent.mkdir(parents=True, exist_ok=True)
		fp.write_bytes(raw)
		rows.append((rel, blob_oids[rel], fp.stat()))
	_write_git_index(work_t / '.git/index', rows)
	bare_pos = bare_t.as_posix()
	_append_origin_remote(work_t / '.git/config', bare_pos if None is remote_url else remote_url, None if None is remote_url else bare_pos, instead_of=remote_url if use_instead_of and None is not remote_url else None)
	return (work_t, bare_t)
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :func:`test_commit_message_policy_spec._init_repo()`
# @used-by :func:`test_tdd_git_gate._init_repo()`
# @used-by :func:`test_wt1_2_runner_priority_and_preflight_cov._seed_multi_test_repo()`
# @used-by :meth:`problem_report_fixtures.ProblemReportFixtureBuilder.__seed_git_repo()`
# @used-by :meth:`test_agents_loader.AgentsLoaderTests.test_issue_tracked_code_repo_requires_github_issue_url_in_code_and_commit_message()`
# @used-by :meth:`test_agents_loader.AgentsLoaderTests.test_read_git_and_git_shim_and_unflagged_detector()`
# @used-by :meth:`test_agents_loader.AgentsLoaderTests.test_shell_audit_inspector_and_single_pass_repo_gate_commit()`
# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_05_bucket_root_collapse_guard_unittest_fallback_and_unquoted_git_paths()`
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
	target = Path(dest)
	_init_git_layout(target / '.git', initial_branch, _WORK_CONFIG, is_bare=False)
	assert (target / '.git/config').is_file(), f'Template git config missing in {target}'
	if None is not remote_url:
		_append_origin_remote(target / '.git/config', remote_url, push_url, instead_of=instead_of)
	return target
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :meth:`test_code_classifier_python_spec.CodeClassifierPythonSpecTests.test_05_bucket_root_collapse_guard_unittest_fallback_and_unquoted_git_paths()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_clone_template_bare_repo_caches_init_and_supports_push()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_clone_template_committed_pair_caches_commit_and_push_and_isolates()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_clone_template_git_repo_caches_init_and_isolates_clones()`
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_fast_git_commit_and_worktree_build_valid_objects_and_index()`
def fast_git_commit(repo: Path, files: Mapping[str, str | bytes | None], *, message: str='commit', branch: str | None=None, timestamp: int=1_700_000_000, push_bare: Path | None=None) -> str:
	work_dir, obj_store = (Path(repo), {})
	git_dir, common_dir = _resolve_git_dirs(work_dir)
	_apply_worktree_files(work_dir, files)
	blobs, rows = _collect_work_blobs(work_dir, obj_store)
	tree_oid = _build_tree_mem(obj_store, blobs)
	ref_rel, branch_name, parent_oid = _read_head_state(git_dir, common_dir, branch)
	commit_oid = _pack_commit_mem(obj_store, tree_oid, message, parent_oid, timestamp)
	_write_object_map(common_dir, obj_store)
	_write_ref(common_dir, ref_rel, commit_oid)
	_write_git_index(git_dir / 'index', rows)
	if None is not push_bare:
		_copy_missing_objects(common_dir, Path(push_bare))
		_write_ref(Path(push_bare), f'refs/heads/{branch_name}', commit_oid)
		_write_ref(common_dir, f'refs/remotes/origin/{branch_name}', commit_oid)
	return commit_oid
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_fast_git_commit_and_worktree_build_valid_objects_and_index()`
def fast_git_worktree(main_repo: Path, wt_dest: Path, *, branch: str, name: str | None=None) -> Path:
	src_repo, target, obj_store = (Path(main_repo), Path(wt_dest), {})
	_, common_dir = _resolve_git_dirs(src_repo)
	_, _, head_oid = _read_head_state(common_dir, common_dir, None)
	admin_dir = common_dir / 'worktrees' / (name or target.name)
	admin_dir.mkdir(parents=True, exist_ok=True)
	target.mkdir(parents=True, exist_ok=True)
	shutil.copytree(src_repo, target, dirs_exist_ok=True, ignore=shutil.ignore_patterns('.git'))
	dot_git_fp = target / '.git'
	dot_git_fp.write_text(f'gitdir: {admin_dir.resolve().as_posix()}\n', encoding='utf-8', newline='\n')
	for rel, txt in (('commondir', '../..\n'), ('gitdir', f'{dot_git_fp.resolve().as_posix()}\n'), ('HEAD', f'ref: refs/heads/{branch}\n')):
		(admin_dir / rel).write_text(txt, encoding='utf-8', newline='\n')
	if None is not head_oid:
		_write_ref(common_dir, f'refs/heads/{branch}', head_oid)
	_, rows = _collect_work_blobs(target, obj_store)
	_write_object_map(common_dir, obj_store)
	_write_git_index(admin_dir / 'index', rows)
	assert dot_git_fp.is_file(), f'Worktree .git pointer missing in {target}'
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
def run_harness_inprocess(args: list[str] | tuple[str, ...], *, cwd: Path | None=None, env: dict[str, str] | None=None) -> CompletedProcess:
	arg_list, out_buf, err_buf, rc = ([str(a) for a in args], io.StringIO(), io.StringIO(), 0)
	with _isolated_runtime(cwd, env), redirect_stdout(out_buf), redirect_stderr(err_buf):
		try:
			raw_rc = upwork_project.main(arg_list)
			rc = 0 if None is raw_rc else int(raw_rc)
		except SystemExit as exc:
			rc = _exit_code_from_system_exit(exc, err_buf)
	return CompletedProcess(['harness.py', *arg_list], rc, out_buf.getvalue(), err_buf.getvalue())
# 2026-12-25 "Replace subprocess Git templates with pure-Python Git fixtures and in-process runners": https://github.com/dmitry-ai/harness/issues/933
# @used-by :meth:`test_git_fixture_cache.GitFixtureCacheTests.test_fake_clock_and_run_hook_inprocess_isolate_state()`
def run_hook_inprocess(hook_name: str, payload: Mapping[str, object], *, backend_override: Path | None=None, cwd: Path | None=None, env: Mapping[str, str] | None=None) -> dict:
	with _isolated_runtime(cwd, env):
		r = _dispatch_hook(hook_name, dict(payload), backend_override)
	return r
