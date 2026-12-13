# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-13 "Resolve bound workspace arch-reviews index for cross-project commits": https://github.com/dmitry-ai/harness/issues/706
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
import json
import os
import re
import sqlite3
_SAFE_CID_RE = re.compile(r'[^A-Za-z0-9_.-]+')
class BoundWorkspaceResolver:
	# @used-by :meth:`BoundWorkspaceResolver.resolve_roots()`
	@staticmethod
	def __antigravity_roots(cid: str, env: Mapping[str, str]) -> list[Path]:
		from Df.Harness.lib.ag_inputs import dfh_antigravity_paths, dfh_project_roots, dfh_workspace_context
		be_raw = str(env.get('ANTIGRAVITY_APP_DATA_DIR') or '').strip()
		inst_raw = str(env.get('ANTIGRAVITY_ACCOUNT') or env.get('UPWORK_INSTANCE') or '').strip() or None
		paths = dfh_antigravity_paths(backend=Path(be_raw) if be_raw else None, instance=inst_raw, conversation_id=cid)
		backend = Path(paths['backend_dir'])
		ctxs = dfh_workspace_context(backend, cid, paths=paths)
		out = [Path(p).resolve() for _, p, _ in ctxs if isinstance(p, str) and p.strip()]
		if not out and (proj_id := str(env.get('ANTIGRAVITY_PROJECT_ID') or '').strip()):
			out = [p.resolve() for p in dfh_project_roots(backend, proj_id, paths=paths)]
		return out
	# @used-by :meth:`BoundWorkspaceResolver.__codex_roots()`
	@staticmethod
	def __codex_rollout_cwd(raw_path: Any) -> Path | None:
		from Df.Harness.lib.trace_common import dfh_local_uri_to_path
		r: Path | None = None
		if isinstance(raw_path, str) and raw_path.strip():
			rp = dfh_local_uri_to_path(raw_path.strip())
			if rp.is_file():
				with rp.open('r', encoding='utf-8', errors='replace') as fh:
					first = fh.readline().strip()
				if first:
					obj = json.loads(first)
					cwd_val = (obj.get('payload') or {}).get('cwd') if isinstance(obj, dict) else None
					if isinstance(cwd_val, str) and cwd_val.strip():
						r = dfh_local_uri_to_path(cwd_val.strip()).resolve()
		return r
	# 2026-12-13 "Resolve bound workspace arch-reviews index for cross-project commits": https://github.com/dmitry-ai/harness/issues/706
	# @used-by :meth:`BoundWorkspaceResolver.resolve_roots()`
	@classmethod
	def __codex_roots(cls, cid: str, env: Mapping[str, str]) -> list[Path]:
		from Df.Harness.lib.codex_trace import dfh_codex_paths, dfh_state_db_files
		from Df.Harness.lib.trace_common import dfh_local_uri_to_path, dfh_open_readonly_sqlite
		home_raw = str(env.get('CODEX_HOME') or '').strip()
		paths = dfh_codex_paths(backend=Path(home_raw) if home_raw else None, conversation_id=cid)
		out: list[Path] = []
		for db_p in dfh_state_db_files(paths):
			try:
				with dfh_open_readonly_sqlite(db_p, row_factory=sqlite3.Row) as conn:
					row = conn.execute('SELECT * FROM threads WHERE id=?', (cid,)).fetchone()
			except (OSError, sqlite3.Error):
				continue
			if None is not row:
				data = dict(row)
				raw_cwd = str(data.get('cwd') or '').strip()
				cand = dfh_local_uri_to_path(raw_cwd).resolve() if raw_cwd else cls.__codex_rollout_cwd(data.get('rollout_path'))
				if None is not cand:
					out.append(cand)
					break
		return out
	# @used-by :meth:`BoundWorkspaceResolver.resolve_roots()`
	@staticmethod
	def __detect_platform_and_cid(conversation_id: str | None, env: Mapping[str, str]) -> tuple[str, str]:
		from Df.Harness.Issue.SessionDetector import SessionDetector
		plat, cid = SessionDetector(conversation_id=conversation_id, env=dict(env)).detect()
		raw_explicit = str(conversation_id or '').strip()
		if 'opencode' == plat or raw_explicit.startswith('ses_') or cid.startswith('ses_'):
			plat = 'opencode'
			cid = raw_explicit if raw_explicit.startswith('ses_') else str(env.get('OPENCODE_SESSION_ID') or cid).strip()
		elif not plat and cid:
			if env.get('CODEX_HOME') or env.get('CODEX_THREAD_ID'):
				plat = 'codex'
			elif env.get('ANTIGRAVITY_APP_DATA_DIR') or env.get('ANTIGRAVITY_CONVERSATION_ID'):
				plat = 'antigravity'
		return (plat, cid)
	# 2026-12-13 "Resolve bound workspace arch-reviews index for cross-project commits": https://github.com/dmitry-ai/harness/issues/706
	# @used-by :meth:`BoundWorkspaceResolver.resolve_roots()`
	@classmethod
	def __expand_handoffs(cls, raw_roots: list[Path], cid: str) -> list[Path]:
		out: list[Path] = []
		seen: set[str] = set()
		for raw_rt in raw_roots:
			unwrapped = cls.__unwrap_root(raw_rt)
			handoff = cls.__read_handoff_target(unwrapped, cid)
			cands = [handoff] if None is not handoff else []
			cands.extend((unwrapped, raw_rt))
			for cand in cands:
				key = str(cand).lower()
				if key not in seen:
					seen.add(key)
					out.append(cand)
		return out
	# @used-by :meth:`BoundWorkspaceResolver.__read_handoff_target()`
	@staticmethod
	def __load_pointer_handoff(ptr_p: Path, norm_cid: str) -> Path | None:
		r: Path | None = None
		if ptr_p.is_file() and (not ptr_p.is_symlink()) and (not (hasattr(ptr_p, 'is_junction') and ptr_p.is_junction())):
			try:
				data = json.loads(ptr_p.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict) and norm_cid == str(data.get('conversation_id') or '').strip().lower():
				h_raw = str(data.get('handoff_target_root') or '').strip()
				r = Path(h_raw).resolve() if h_raw else None
		return r
	# @used-by :meth:`BoundWorkspaceResolver.__expand_handoffs()`
	@classmethod
	def __read_handoff_target(cls, unwrapped: Path, cid: str) -> Path | None:
		norm_cid = str(cid or '').strip().lower()
		safe = _SAFE_CID_RE.sub('_', norm_cid).strip('_')
		r: Path | None = None
		if safe and safe not in ('.', '..'):
			for turns_dir in (unwrapped / '\ua616/data/turns', unwrapped / '_/\ua616/data/turns'):
				cand = cls.__load_pointer_handoff(turns_dir / f'{safe}-active-context.json', norm_cid)
				if None is not cand:
					r = cand
					break
		return r
	# @used-by :meth:`BoundWorkspaceResolver.__expand_handoffs()`
	@staticmethod
	def __unwrap_root(raw_rt: Path) -> Path:
		r = raw_rt.resolve()
		if r.name in ('code', '_') and ((r.parent / '_/\ua616').is_dir() or (r.parent / '_/\ua66e').is_dir()):
			r = r.parent.resolve()
		elif 4 <= len(r.parts) and ('\u2c0f', '\u227b', '\u2655', '\u26ef') == r.parts[-4:]:
			r = r.parents[3].resolve()
		return r
	# @used-by :meth:`BoundWorkspaceResolver.resolve_roots()`
	@staticmethod
	def __opencode_roots(cid: str, env: Mapping[str, str]) -> list[Path]:
		from Df.Harness.lib.oc_db import dfh_oc_resolve_session_db
		from Df.Harness.lib.trace_common import dfh_open_readonly_sqlite
		db_p, _, canon = dfh_oc_resolve_session_db(cid, env=env)
		out: list[Path] = []
		if None is not db_p and db_p.is_file():
			with dfh_open_readonly_sqlite(db_p) as conn:
				row = conn.execute('SELECT directory FROM session_v2 WHERE id=?', (canon or cid,)).fetchone()
			if None is not row and row[0]:
				out.append(Path(str(row[0]).strip()).resolve())
		return out
	# @used-by :meth:`Df.Harness.Arch.RepoReceiptSpecification.RepoReceiptSpecification.load_scoped_index()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_06_freshness_precedence_and_corrupt_codex_db_isolation()`
	# @used-by :meth:`test_cross_project_worktree_arch_index.CrossProjectWorktreeArchIndexTests.test_09_codex_rollout_session_meta_cwd_fallback()`
	@classmethod
	def resolve_roots(cls, conversation_id: str | None=None, *, env: Mapping[str, str] | None=None) -> list[Path]:
		eff_env = os.environ if None is env else env
		r: list[Path] = []
		try:
			plat, cid = cls.__detect_platform_and_cid(conversation_id, eff_env)
			if cid:
				if 'antigravity' == plat:
					raw = cls.__antigravity_roots(cid, eff_env)
				elif 'codex' == plat:
					raw = cls.__codex_roots(cid, eff_env)
				elif 'opencode' == plat:
					raw = cls.__opencode_roots(cid, eff_env)
				else:
					raw = []
				r = cls.__expand_handoffs(raw, cid) if raw else []
		except (OSError, ValueError, sqlite3.Error):
			r = []
		return r