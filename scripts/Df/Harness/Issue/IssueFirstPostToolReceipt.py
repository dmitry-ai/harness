# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import hashlib
import json
import os
import subprocess
# 2026-12-28
# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
# https://github.com/dmitry-ai/harness/issues/1156
class IssueFirstPostToolReceipt:
	MAX_HASH_BYTES = 1_048_576
	MAX_REPOS = 8
	MAX_SNAPSHOT_ENTRIES = 512
	RECEIPT_KIND = 'issue_first_posttool'
	SNAPSHOT_DIR = 'posttool-snapshots'
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.record_post_tool_delta()`
	@staticmethod
	def __diff_repo_entries(repo_root: Path, slug: str, before: Mapping[str, Any], after: Mapping[str, Any]) -> list[dict[str, Any]]:
		from Df.Harness.Git.RepoGate import RepoGate
		from Df.Harness.Tdd.CodeClassifier import CodeClassifier
		tracked, out = (RepoGate(repo_root).is_issue_tracked(), [])
		for rel, a_ent in sorted(after.items()):
			b_ent = before.get(rel)
			changed = None is b_ent or (a_ent.get('exists'), a_ent.get('sha')) != (b_ent.get('exists'), b_ent.get('sha'))
			if changed and (cls_name := CodeClassifier(full := repo_root / rel).classify()) and ('non_code' != cls_name or tracked):
				out.append({'classification': cls_name, 'path': str(full), 'rel_path': rel, 'repo_root': str(repo_root), 'repo_slug': slug})
		return out
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.capture_pre_call_snapshot()`
	@staticmethod
	def __discover_repos(payload: Mapping[str, Any], ctx: Mapping[str, Any]) -> tuple[list[tuple[Path, str]], bool]:
		from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
		from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
		cands: list[Path] = []
		for seed in IssueFirstPostToolReceipt.__norm_seed_paths(payload, ctx):
			cands.extend((p for p in (IssueFirstPostToolReceipt.__find_git_root(seed), seed / 'Ⰿ/≻/♕/⛯', seed / 'store', seed / 'code', ShellWriteTargetInspector.resolve_project_store(seed) if (seed / 'ꘖ').is_dir() else None) if None is not p and (p / '.git').exists()))
		seen, out, trunc = (set(), [], False)
		for rr in (c.resolve() for c in cands):
			if (key := rr.as_posix().lower()) not in seen and (slug := RepoOwnershipSpecification.governed_origin_slug(rr)):
				if IssueFirstPostToolReceipt.MAX_REPOS <= len(out):
					trunc = True
					break
				seen.add(key)
				out.append((rr, slug))
		return (out, trunc)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# 2026-12-29
	# "Exclude Magento app/etc/env.php live runtime mutations in Issue-First checks":
	# https://github.com/dmitry-ai/harness/issues/1268
	# @used-by :meth:`IssueFirstPostToolReceipt.__snapshot_repo()`
	@staticmethod
	def __expand_status_pairs(repo_root: Path, raw: bytes | str, slug: str='') -> list[tuple[str, str]]:
		from Df.Harness.Git.RepoGate import RepoGate
		from Df.Harness.Tdd.CodeClassifier import CodeClassifier
		from Df.Harness.lib.hook_addon_ops import dfh_live_runtime_data_files
		from Df.Harness.lib.issue import dfh_is_excluded_meta_rel
		tracked, out, rt_files = (None, [], dfh_live_runtime_data_files(repo_root, slug=slug))
		for xy, rel, old_rel in IssueFirstPostToolReceipt.__parse_porcelain_z(raw):
			new_excl = IssueFirstPostToolReceipt.__is_excluded_rel(rel, rt_files, dfh_is_excluded_meta_rel)
			if not new_excl:
				out.append((xy, rel))
			if old_rel and (not IssueFirstPostToolReceipt.__is_excluded_rel(old_rel, rt_files, dfh_is_excluded_meta_rel)):
				if None is tracked:
					tracked = RepoGate(repo_root).is_issue_tracked()
				if new_excl or ((not tracked) and 'non_code' == CodeClassifier(repo_root / rel).classify()):
					out.append((' D', old_rel))
		return out
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.__discover_repos()`
	@staticmethod
	def __find_git_root(path: Path) -> Path | None:
		start = path if path.is_dir() else path.parent
		return next((anc.resolve() for anc in (start, *start.parents) if (anc / '.git').exists()), None)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.__snapshot_repo()`
	@staticmethod
	def __fingerprint_file(full: Path, xy: str) -> dict[str, Any]:
		try:
			if full.is_symlink():
				r: dict[str, Any] = {'exists': True, 'sha': f'link:{os.readlink(full)}', 'st': xy}
			elif not full.exists():
				r = {'exists': False, 'sha': None, 'st': xy}
			elif full.is_dir():
				r = {'exists': True, 'sha': 'dir', 'st': xy}
			else:
				st = full.stat()
				sha = hashlib.sha256(full.read_bytes()).hexdigest() if IssueFirstPostToolReceipt.MAX_HASH_BYTES >= st.st_size else f'stat:{st.st_size}:{st.st_mtime_ns}'
				r = {'exists': True, 'sha': sha, 'st': xy}
		except OSError:
			r = {'exists': False, 'sha': None, 'st': xy}
		return r
	# 2026-12-29
	# "Exclude Magento app/etc/env.php live runtime mutations in Issue-First checks":
	# https://github.com/dmitry-ai/harness/issues/1268
	# @used-by :meth:`IssueFirstPostToolReceipt.__expand_status_pairs()`
	@staticmethod
	def __is_excluded_rel(rel: str, rt_files: frozenset[str], meta_fn: Any) -> bool:
		norm = rel.replace('\\', '/')
		return (not norm) or meta_fn(norm) or (bool(rt_files) and norm.casefold().lstrip('./') in rt_files)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.record_post_tool_delta()`
	@staticmethod
	def __load_and_consume(snap_path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if snap_path.is_file():
			try:
				raw = json.loads(snap_path.read_text(encoding='utf-8'))
				r = raw if isinstance(raw, dict) and isinstance(raw.get('repos'), Mapping) else None
			except (OSError, ValueError):
				r = None
			try:
				snap_path.unlink(missing_ok=True)
			except OSError:
				pass
		return r
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.__discover_repos()`
	@staticmethod
	def __norm_seed_paths(payload: Mapping[str, Any], ctx: Mapping[str, Any]) -> list[Path]:
		from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
		ws = payload.get('workspacePaths')
		ws_list = [ws] if isinstance(ws, str) else (list(ws) if isinstance(ws, Sequence) else [])
		raws: list[Any] = [ctx.get('exec_cwd'), payload.get('cwd'), *ws_list, *(ctx.get('extra_roots') or ())]
		seen, out = (set(), [])
		for raw in (s for x in raws if x and (s := str(x).strip())):
			try:
				p = HostPathNormalizer(raw).normalize().resolve()
			except OSError:
				continue
			ex = next((anc for anc in (p, *p.parents) if anc.exists()), None)
			if None is not ex and (k := ex.as_posix().lower()) not in seen:
				seen.add(k)
				out.append(ex)
		return out
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.__expand_status_pairs()`
	@staticmethod
	def __parse_porcelain_z(raw: bytes | str) -> list[tuple[str, str, str]]:
		text = raw.decode('utf-8', errors='replace') if isinstance(raw, bytes) else str(raw or '')
		toks, idx, out = (text.split('\x00'), 0, [])
		while idx < len(toks):
			tok = toks[idx]
			if 4 <= len(tok) and ' ' == tok[2]:
				xy = tok[:2]
				old_p = toks[idx + 1] if 'R' in xy and idx + 1 < len(toks) else ''
				out.append((xy, tok[3:], old_p))
				idx += 2 if ('R' in xy or 'C' in xy) else 1
			else:
				idx += 1
		return out
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.__snapshot_repo()`
	# @used-by tests/101–120/109.py::T109::t15
	@staticmethod
	def __run_git_status(repo_root: Path) -> tuple[bool, bytes]:
		from Df.Core.Git.SystemGitResolver import SystemGitResolver
		try:
			git_bin = SystemGitResolver.resolve() or 'git'
			env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
			cp = subprocess.run([git_bin, '--no-optional-locks', '-C', str(repo_root), 'status', '--porcelain', '-z', '-uall'], stdin=subprocess.DEVNULL, capture_output=True, env=env, timeout=5.0, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
			r = (0 == cp.returncode, cp.stdout or b'')
		except (OSError, subprocess.SubprocessError):
			r = (False, b'')
		return r
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.capture_pre_call_snapshot()`
	# @used-by :meth:`IssueFirstPostToolReceipt.record_post_tool_delta()`
	@staticmethod
	def __snapshot_key(args: Mapping[str, Any], payload: Mapping[str, Any], ctx: Mapping[str, Any]) -> tuple[str, int | None, str, str]:
		tcid, step_idx = IssueFirstPostToolReceipt.extract_call_meta(payload)
		cmd = str(args.get('CommandLine') or args.get('command') or args.get('cmd') or '')
		sha = str(ctx.get('cmd_sha') or '').strip() or (hashlib.sha256(cmd.encode('utf-8')).hexdigest() if cmd.strip() else '')
		plat, actor = (str(ctx.get('platform') or '').strip().lower(), str(ctx.get('actor_cid') or '').strip().lower())
		key = f'{plat}|{actor}|id:{tcid}' if tcid else (f'{plat}|{actor}|step:{step_idx}|{sha}' if None is not step_idx else '')
		return (tcid, step_idx, sha, key)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# 2027-01-02
	# "Remove STALE_SECONDS TTL from IssueFirstPostToolReceipt and route V3 snapshots (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1686
	# @used-by :meth:`IssueFirstPostToolReceipt.capture_pre_call_snapshot()`
	# @used-by :meth:`IssueFirstPostToolReceipt.record_post_tool_delta()`
	@staticmethod
	def __snapshot_path(turns_dir: Path, key_str: str, turn_key: str='') -> Path:
		fname = f"{hashlib.sha256(key_str.encode('utf-8')).hexdigest()[:24]}.json"
		is_v3 = 4 <= len(turns_dir.parts) and ('ꘖ', 'Ⰿ'.casefold(), '♕', 'turns') == tuple((p.casefold() for p in turns_dir.parts[-4:])) and (turns_dir.parent / '.v3-layout.json').is_file()
		base = turns_dir.parents[2] / '♺/turns' / (str(turn_key or '').strip() or '_unscoped') if is_v3 else turns_dir
		return base / IssueFirstPostToolReceipt.SNAPSHOT_DIR / fname
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.capture_pre_call_snapshot()`
	# @used-by :meth:`IssueFirstPostToolReceipt.record_post_tool_delta()`
	@staticmethod
	def __snapshot_repo(repo_root: Path, slug: str, status_fn: Any=None) -> dict[str, Any]:
		ok, raw = status_fn(repo_root) if None is not status_fn else IssueFirstPostToolReceipt.__run_git_status(repo_root)
		if not ok:
			r: dict[str, Any] = {'entries': {}, 'ok': False, 'slug': slug, 'truncated': False}
		else:
			# 2026-12-29
			# "Exclude Magento app/etc/env.php live runtime mutations in Issue-First checks":
			# https://github.com/dmitry-ai/harness/issues/1268
			pairs = IssueFirstPostToolReceipt.__expand_status_pairs(repo_root, raw, slug)
			if IssueFirstPostToolReceipt.MAX_SNAPSHOT_ENTRIES < len(pairs):
				r = {'entries': {}, 'ok': True, 'slug': slug, 'truncated': True}
			else:
				r = {'entries': {rel: IssueFirstPostToolReceipt.__fingerprint_file(repo_root / rel, xy) for xy, rel in pairs}, 'ok': True, 'slug': slug, 'truncated': False}
		return r
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.capture_pre_call_snapshot()`
	@staticmethod
	def __visited_cmd_cwds(args: Mapping[str, Any], exec_cwd: Path | None) -> tuple[list[Path], bool]:
		cmd = str(args.get('CommandLine') or args.get('command') or args.get('cmd') or '')
		r, tainted = ([], False)
		if cmd.strip():
			from Df.Harness.Command.CommandParser import CommandParser
			from Df.Harness.Command.ShellCwdTracker import ShellCwdTracker
			invs = CommandParser.parse_all(cmd)
			for _, trk in ShellCwdTracker.iter_command_invocations(cmd, invs, exec_cwd):
				if trk.is_tainted or None is (cur := trk.resolve_target('.')):
					tainted = True
				elif cur not in r:
					r.append(cur)
		return (r, tainted)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__persist_allowed()`
	# @used-by tests/101–120/109.py::T109::t1
	# @used-by tests/101–120/109.py::T109::t11
	# @used-by tests/101–120/109.py::T109::t12
	# @used-by tests/101–120/109.py::T109::t15
	# @used-by tests/101–120/109.py::T109::t2
	# @used-by tests/101–120/109.py::T109::t3
	# @used-by tests/101–120/109.py::T109::t4
	# @used-by tests/101–120/109.py::T109::t9
	# @used-by tests/121–140/138.py::T138::t2
	# @used-by tests/241–260/259.py::T259::t3
	@staticmethod
	def capture_pre_call_snapshot(args: Mapping[str, Any], payload: Mapping[str, Any], ctx: Mapping[str, Any], status_fn: Any=None) -> Path | None:
		from Df.Harness.lib.storage import dfh_replace_bytes
		tcid, step_idx, sha, key = IssueFirstPostToolReceipt.__snapshot_key(args, payload, ctx)
		tdir, r = (ctx.get('turns_dir'), None)
		if key and isinstance(tdir, Path) and tdir.is_dir():
			snap_p = IssueFirstPostToolReceipt.__snapshot_path(tdir, key, str(ctx.get('turn_key') or '').strip())
			snap_p.parent.mkdir(parents=True, exist_ok=True)
			cwds, cwd_tainted = IssueFirstPostToolReceipt.__visited_cmd_cwds(args, ctx.get('exec_cwd'))
			eff_ctx = {**ctx, 'extra_roots': [*(ctx.get('extra_roots') or ()), *cwds]}
			found_repos, repos_trunc = IssueFirstPostToolReceipt.__discover_repos(payload, eff_ctx)
			repos = {str(rr): IssueFirstPostToolReceipt.__snapshot_repo(rr, slug, status_fn) for rr, slug in found_repos}
			doc = {'command_sha256': sha, 'key': key, 'repos': repos, 'repos_truncated': repos_trunc or cwd_tainted, 'schema_version': 1, 'step_idx': step_idx, 'tool_call_id': tcid}
			try:
				dfh_replace_bytes(snap_p, (json.dumps(doc, ensure_ascii=False, separators=(',', ':'), sort_keys=True) + '\n').encode('utf-8'))
				r = snap_p
			except OSError:
				r = None
		return r
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`IssueFirstPostToolReceipt.__snapshot_key()`
	@staticmethod
	def extract_call_meta(payload: Mapping[str, Any]) -> tuple[str, int | None]:
		tc = payload.get('toolCall') if isinstance(payload.get('toolCall'), Mapping) else {}
		tcid = next((s for raw in (tc.get('id'), payload.get('tool_call_id'), payload.get('toolCallId')) if (s := str(raw or '').strip())), '')
		raw_st = next((v for k in ('stepIdx', 'step_idx', 'stepIndex') if int is type(v := payload.get(k))), None)
		return (tcid, raw_st)
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`Df.Harness.Issue.IssueFirstReceiptReconciler.IssueFirstReceiptReconciler.__merge_paired_targets()`
	# @used-by :meth:`IssueFirstPostToolReceipt.record_post_tool_delta()`
	# @used-by tests/101–120/109.py
	# @used-by tests/101–120/111.py
	# @used-by tests/121–140/138.py
	@staticmethod
	def merge_targets(first: Sequence[Mapping[str, Any]] | None, second: Sequence[Mapping[str, Any]] | None) -> list[dict[str, Any]]:
		seen, out = (set(), [])
		for tgt in (*(first or ()), *(second or ())):
			if isinstance(tgt, Mapping):
				key = (str(tgt.get('repo_root') or '').replace('\\', '/').lower(), str(tgt.get('rel_path') or '').replace('\\', '/').lower())
				if key not in seen:
					seen.add(key)
					out.append(dict(tgt))
		return out
	# 2026-12-28
	# "Implement PostToolUse Git-delta Issue-First receipt reconciliation":
	# https://github.com/dmitry-ai/harness/issues/1156
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.record_post_tool_call()`
	# @used-by tests/101–120/109.py::T109::t1
	# @used-by tests/101–120/109.py::T109::t11
	# @used-by tests/101–120/109.py::T109::t12
	# @used-by tests/101–120/109.py::T109::t15
	# @used-by tests/101–120/109.py::T109::t2
	# @used-by tests/101–120/109.py::T109::t3
	# @used-by tests/101–120/109.py::T109::t4
	# @used-by tests/121–140/138.py::T138::t2
	# @used-by tests/241–260/259.py::T259::t3
	@staticmethod
	def record_post_tool_delta(args: Mapping[str, Any], payload: Mapping[str, Any], ctx: Mapping[str, Any], status_fn: Any=None) -> dict[str, Any] | None:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		tcid, step_idx, sha, key = IssueFirstPostToolReceipt.__snapshot_key(args, payload, ctx)
		tdir, r = (ctx.get('turns_dir'), None)
		if key and isinstance(tdir, Path) and tdir.is_dir():
			base = IssueFirstPostToolReceipt.__load_and_consume(IssueFirstPostToolReceipt.__snapshot_path(tdir, key, str(ctx.get('turn_key') or '').strip()))
			ok, targets, cap_repos = (None is not base and (not base.get('repos_truncated')), [], [])
			for rr_s, b_info in (base['repos'].items() if None is not base else ()):
				if not (isinstance(b_info, Mapping) and b_info.get('ok') and (not b_info.get('truncated'))):
					ok = False
				else:
					after = IssueFirstPostToolReceipt.__snapshot_repo(Path(rr_s), str(b_info.get('slug') or ''), status_fn)
					if (not after['ok']) or after['truncated']:
						ok = False
					else:
						cap_repos.append(Path(rr_s).as_posix().lower())
						targets = IssueFirstPostToolReceipt.merge_targets(targets, IssueFirstPostToolReceipt.__diff_repo_entries(Path(rr_s), str(b_info.get('slug') or ''), b_info.get('entries') or {}, after['entries']))
			data = {'captured_repos': sorted(cap_repos), 'command_sha256': sha, 'cwd': str(ctx.get('exec_cwd') or ''), 'delta_captured': ok, 'resolved_targets': targets, 'step_idx': step_idx, 'tool': str(ctx.get('tool') or 'run_command'), 'tool_call_id': tcid}
			r = ExecutionReceiptRepository.record(IssueFirstPostToolReceipt.RECEIPT_KIND, data, target_path=ctx.get('exec_cwd') or tdir, turns_dir=tdir, conversation_id=ctx.get('primary_cid') or None, actor_conversation_id=ctx.get('actor_cid') or None, platform=ctx.get('platform') or None, turn_key=ctx.get('turn_key') or None, from_runner=True, skip_session_lookup=True)
		return r