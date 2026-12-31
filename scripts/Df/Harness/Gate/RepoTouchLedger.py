# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Core.lib.git import df_git_root
from Df.Core.lib.state import df_is_windows
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import re
_SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
class RepoTouchLedger:
	LOCK_TIMEOUT_SECONDS = 1.5
	SUFFIX = '-repo-touches.json'
	WRITE_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	__INTERMEDIARY_PREFIXES = tuple((tuple((s.casefold() for s in p)) for p in (('\u2c0f', '\u227b', '\u2659'), ('Artifacts', '\u227b', 'Intermediary'))))
	__META_PARTS = frozenset({'.git', '__pycache__', 'node_modules', '\ua616', '\ua66e', '\U0001f56e'})
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.__resolve_target()`
	@classmethod
	def __is_governed_rel(cls, rel: str, repo_root: Path) -> bool:
		parts = [p.casefold() for p in rel.split('/') if p and '.' != p]
		is_meta = (not parts) or any((p in cls.__META_PARTS for p in parts))
		if is_meta:
			r = False
		elif 4 <= len(parts) and tuple(parts[:3]) in cls.__INTERMEDIARY_PREFIXES:
			from agent_tools.runtime_snapshot import is_harness_code_repo
			r = bool(is_harness_code_repo(repo_root))
		else:
			r = True
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.__resolve_target()`
	# @used-by :meth:`RepoTouchLedger.read_turn_repos()`
	@staticmethod
	def __norm_path(raw: Path | str) -> str:
		try:
			txt = Path(raw).resolve().as_posix()
		except OSError:
			txt = str(raw).replace('\\', '/')
		return txt.rstrip('/').casefold() if df_is_windows() else txt.rstrip('/')
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.__resolve_binding()`
	@staticmethod
	def __normalize_payload(payload: dict) -> dict:
		out = dict(payload)
		if (not out.get('conversationId')) and out.get('conversation_id'):
			out['conversationId'] = out['conversation_id']
		if (not out.get('sessionId')) and out.get('session_id'):
			out['sessionId'] = out['session_id']
		return out
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.__resolve_target()`
	# @used-by :meth:`RepoTouchLedger.__update_locked()`
	# @used-by :meth:`RepoTouchLedger.read_turn_repos()`
	@staticmethod
	def __norm_rel(raw: str) -> str:
		norm = str(raw or '').replace('\\', '/')
		while norm.startswith('./'):
			norm = norm.removeprefix('./')
		return norm.casefold()
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.__update_locked()`
	# @used-by :meth:`RepoTouchLedger.read_turn_repos()`
	@staticmethod
	def __read_raw(path: Path) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if path.is_file():
			try:
				doc = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(doc, dict):
					r = doc
			except (OSError, ValueError):
				r = {}
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.__resolve_binding()`
	@classmethod
	def __parent_binding(cls, norm: dict) -> dict[str, Any] | None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		raw_cid, _, t_path, found = HookWorkspaceLocator.resolve_payload_workspace(norm)
		r: dict[str, Any] | None = None
		if raw_cid and None is not found:
			be = HookWorkspaceLocator.active_backend(t_path, None)
			prim = cls.__parent_cid(norm, raw_cid, t_path, be)
			if prim and prim.lower() != raw_cid.lower():
				key = 'sessionId' if norm.get('sessionId') and (not norm.get('conversationId')) and None is t_path else 'conversationId'
				parent_pay = {**{k: v for k, v in norm.items() if k not in ('conversationId', 'conversation_id', 'sessionId', 'session_id', 'transcriptPath')}, key: prim}
				r = ActiveTurnPointer.resolve_turn_context(parent_pay, backend_override=be)
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.__parent_binding()`
	@staticmethod
	def __parent_cid(norm: dict, raw_cid: str, t_path: Path | None, be: Path | None) -> str | None:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		prim = HookWorkspaceLocator.summary_parent_cid(be, raw_cid.lower()) if None is not be else None
		if None is prim:
			plat = 'opencode' if raw_cid.startswith('ses_') and None is t_path else ('antigravity' if norm.get('conversationId') or None is not t_path else 'codex')
			prim = TurnScopeResolver.resolve_primary_cid(plat, raw_cid)
		return prim
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.record_allowed_write()`
	@classmethod
	def __resolve_binding(cls, payload: dict) -> dict[str, Any] | None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		norm = cls.__normalize_payload(payload)
		r = ActiveTurnPointer.resolve_turn_context(norm)
		return r if None is not r else cls.__parent_binding(norm)
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.record_allowed_write()`
	@classmethod
	def __resolve_target(cls, args: dict, payload: dict) -> tuple[str, str] | None:
		raw = str(args.get('Path') or args.get('path') or args.get('TargetFile') or args.get('AbsolutePath') or '').strip()
		r: tuple[str, str] | None = None
		if raw:
			if df_is_windows() and 3 <= len(raw) and '/' == raw[0] and raw[1].isalpha() and '/' == raw[2]:
				raw = f'{raw[1]}:{raw[2:]}'
			cwd_raw = str(payload.get('cwd') or '').strip()
			cand = Path(raw)
			full = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
			repo_root = df_git_root(full)
			if None is not repo_root:
				try:
					rel = cls.__norm_rel(full.relative_to(repo_root).as_posix())
				except ValueError:
					rel = ''
				if rel and cls.__is_governed_rel(rel, repo_root):
					r = (cls.__norm_path(repo_root), rel)
		return r
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.ledger_path()`
	# @used-by :meth:`RepoTouchLedger.record_allowed_write()`
	@staticmethod
	def __safe_key(turn_key: str) -> str:
		return _SAFE_KEY_RE.sub('_', str(turn_key or '').strip()).strip('_') or 'turn'
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.record_allowed_write()`
	@classmethod
	def __update_locked(cls, path: Path, binding: dict[str, Any], repo_key: str, rel_key: str) -> None:
		data = cls.__read_raw(path)
		repos = data.get('repos') if isinstance(data.get('repos'), dict) else {}
		cur = repos.get(repo_key)
		files = {cls.__norm_rel(x) for x in cur if isinstance(x, str) and x.strip()} if isinstance(cur, list) else set()
		files.add(rel_key)
		repos[repo_key] = sorted(files)
		out = {'conversation_id': str(binding.get('session_id') or '').strip().lower(), 'repos': {str(k): v for k, v in sorted(repos.items())}, 'turn_key': str(binding.get('turn_key') or '').strip(), 'updated_at': datetime.now(timezone.utc).isoformat()}
		dfh_replace_bytes(path, (json.dumps(out, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`RepoTouchLedger.read_turn_repos()`
	# @used-by :meth:`RepoTouchLedger.record_allowed_write()`
	@classmethod
	def ledger_path(cls, turns_dir: Path, turn_key: str) -> Path:
		return Path(turns_dir) / f'{cls.__safe_key(turn_key)}{cls.SUFFIX}'
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`Df.Harness.Gate.WorktreeIsolationGate.WorktreeIsolationGate.__collect_turns_in_dir()`
	# @used-by tests/41–60/53.py::T53::t10
	# @used-by tests/41–60/53.py::T53::t7
	# @used-by tests/41–60/53.py::T53::t9
	@classmethod
	def read_turn_repos(cls, turns_dir: Path, turn_key: str) -> dict[str, tuple[str, ...]]:
		raw = cls.__read_raw(cls.ledger_path(turns_dir, turn_key)).get('repos')
		out: dict[str, tuple[str, ...]] = {}
		if isinstance(raw, dict):
			for k, vs in raw.items():
				if isinstance(k, str) and k.strip() and isinstance(vs, list):
					out[cls.__norm_path(k)] = tuple(sorted({cls.__norm_rel(x) for x in vs if isinstance(x, str) and x.strip()}))
		return out
	# 2026-12-27 "Scope WorktreeIsolationGate concurrency per repository and allow disjoint dirty files in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/1010
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.__record_repo_touch()`
	# @used-by tests/41–60/53.py::T53::t10
	# @used-by tests/41–60/53.py::T53::t2
	# @used-by tests/41–60/53.py::T53::t3
	# @used-by tests/41–60/53.py::T53::t9
	@classmethod
	def record_allowed_write(cls, name: str, args: dict, payload: dict | None, decision: dict) -> None:
		if 'allow' == decision.get('decision') and name in cls.WRITE_TOOLS and isinstance(payload, dict) and payload:
			target = cls.__resolve_target(args or {}, payload)
			if None is not target:
				binding = cls.__resolve_binding(payload)
				if None is not binding and binding.get('turn_key'):
					tdir, tk = (Path(binding['turns_dir']), str(binding['turn_key']))
					lock_p = tdir / f'{cls.__safe_key(tk)}-repo-touches.lock'
					try:
						with dfh_locked(lock_p, timeout=cls.LOCK_TIMEOUT_SECONDS):
							cls.__update_locked(cls.ledger_path(tdir, tk), binding, target[0], target[1])
					except (OSError, TimeoutError):
						pass