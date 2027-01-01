# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
from __future__ import annotations
from collections.abc import Mapping
from contextlib import closing
from pathlib import Path
from typing import Any
import json
import sqlite3
class ReviewerIsolationPreToolGate:
	# 2026-12-30
	# "Enforce upwork-aa cross-platform read-only isolation in ReviewerIsolationPreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1340
	MUTATING_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	PATH_KEYS = ('AbsolutePath', 'Cwd', 'DirectoryPath', 'Path', 'SearchPath', 'TargetFile', 'filePath', 'file_path', 'path', 'workdir')
	READ_TOOLS = frozenset({'find_by_name', 'glob', 'grep', 'grep_search', 'list_dir', 'read', 'read_file', 'view_file'})
	# 2026-12-23 "Retire policy-verifier role manifests and pre-tool filters": https://github.com/dmitry-ai/harness/issues/857
	REVIEWER_ROLES = frozenset({'aa', 'arch', 'arch-auditor', 'arch-strategist', 'strategist', 'upwork-aa'})
	SHELL_TOOLS = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell', 'shell_command'})
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	STRATEGIST_ROLES = frozenset({'arch-strategist', 'strategist'})
	# @used-by :func:`agent_tools.gates.reviewer_isolation.check()`
	# @used-by tests/161–180/164.py::T164::t5
	# @used-by tests/181–200/190.py::T190::t2
	# @used-by tests/181–200/190.py::T190::t4
	# @used-by tests/241–260/256.py::T256::t8
	def check(self, name: str, args: dict, payload: dict | None=None) -> str | None:
		r: str | None = None
		if isinstance(payload, Mapping):
			is_rev, ctx = self.__resolve_reviewer_session(payload)
			if is_rev:
				if name in self.MUTATING_TOOLS:
					r = 'REVIEWER-ISOLATION-GATE: arch-auditor is strictly read-only; perform verification purely in memory without modifying files'
				elif name in self.SHELL_TOOLS:
					cmd = str((args or {}).get('CommandLine') or (args or {}).get('cmd') or (args or {}).get('command') or '')
					from Df.Harness.Arch.ReviewerCallFilter import ReviewerCallFilter
					if cmd and ReviewerCallFilter.is_unsafe_reviewer_command(cmd):
						r = 'REVIEWER-ISOLATION-GATE: Disk-writing or tempfile command blocked inside read-only arch-auditor; run read-only inspection purely in memory (e.g. ast.parse / io.StringIO)'
				elif name in self.READ_TOOLS:
					r = self.__check_sibling_reads(args or {}, payload, ctx)
		return r
	# @used-by :meth:`ReviewerIsolationPreToolGate.__resolve_allowed_roots()`
	@staticmethod
	def __active_package_target_roots(project_root: Path, daily_root: Path | None) -> list[Path]:
		from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
		from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
		from Df.Harness.lib.trace_review import _validated_target_roots
		out: list[Path] = []
		for cand_root in (project_root, project_root / '_'):
			if ReviewIndexRepository.index_path(cand_root).is_file():
				idx = ReviewIndexRepository.load(cand_root)
				for entry in (idx.get('packages') or {}).values():
					if isinstance(entry, Mapping) and entry.get('state') in (ReviewPackageState.DISPATCHED, ReviewPackageState.FROZEN):
						raw_repo = str(entry.get('target_repo') or '').strip()
						if raw_repo:
							out.extend(_validated_target_roots(raw_repo, project_root, daily_root))
		return list(dict.fromkeys(out))
	# @used-by :meth:`ReviewerIsolationPreToolGate.__resolve_child_agent()`
	@staticmethod
	def __backend_from_transcript(payload: Mapping[str, Any]) -> Path | None:
		raw = str(payload.get('transcriptPath') or payload.get('transcript_path') or '').strip()
		r: Path | None = None
		if raw:
			p = Path(raw).resolve()
			r = next((anc for anc in p.parents[:6] if (anc / 'conversation_summaries.db').is_file()), None)
		return r
	# @used-by :meth:`ReviewerIsolationPreToolGate.check()`
	@staticmethod
	def __check_sibling_reads(args: Mapping[str, Any], payload: Mapping[str, Any], ctx: Mapping[str, Any] | None) -> str | None:
		r: str | None = None
		root_raw = str((ctx or {}).get('canon_root') or payload.get('cwd') or '').strip()
		if root_raw:
			project_root = ReviewerIsolationPreToolGate.__unwrap_project_root(Path(root_raw).resolve())
			# 2026-12-30
			# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
			# https://github.com/dmitry-ai/harness/issues/1405
			from agent_tools.project_rename_state import daily_root_for, find_sibling_project_path_scoped
			daily_root = daily_root_for(project_root)
			if None is not daily_root:
				extra = ReviewerIsolationPreToolGate.__resolve_allowed_roots(project_root, daily_root)
				allow_j = ReviewerIsolationPreToolGate.__is_strategist_session(payload, ctx)
				for key in ReviewerIsolationPreToolGate.PATH_KEYS:
					val = args.get(key)
					if isinstance(val, str) and val.strip():
						sib = find_sibling_project_path_scoped(val, (project_root, daily_root), extra_allowed_roots=extra, allow_journal_reads=allow_j)
						if None is not sib:
							r = f'REVIEWER-ISOLATION-GATE: Cross-project read outside review scope blocked ({sib})'
							break
		return r
	# @used-by :meth:`ReviewerIsolationPreToolGate.__load_active_context()`
	@staticmethod
	def __find_context_file(cwd_raw: str, cid: str) -> Path | None:
		start = Path(cwd_raw).resolve()
		# 2027-01-02
		# "Discover V3 active-turns pointers in ReviewerIsolationPreToolGate (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1676
		cids = tuple(dict.fromkeys((cid.lower(), cid)))
		names = tuple((f'{c}-active-context.json' for c in cids))
		v3_rels = tuple((f'ꘖ/♺/active-turns/{c}.json' for c in cids)) + tuple((f'ꘖ/Ⰿ/♕/turns/{nm}' for nm in names))
		leg_rels = tuple((f'{d}/{nm}' for d in ('ꘖ/data/turns', '_/ꘖ/data/turns') for nm in names))
		cands = (anc / rel for anc in (start, *start.parents[:6]) for rel in (v3_rels if (anc / 'ꘖ/Ⰿ/♕/.v3-layout.json').is_file() else leg_rels))
		return next((fp for fp in cands if fp.is_file() and (not fp.is_symlink())), None)
	# 2026-12-30
	# "Scope sibling isolation to daily projects and admit read-only cross-project journals":
	# https://github.com/dmitry-ai/harness/issues/1405
	# @used-by :meth:`ReviewerIsolationPreToolGate.__check_sibling_reads()`
	@staticmethod
	def __is_strategist_session(payload: Mapping[str, Any], ctx: Mapping[str, Any] | None) -> bool:
		cid = str((ctx or {}).get('conversation_id') or payload.get('conversationId') or payload.get('conversation_id') or payload.get('sessionId') or payload.get('session_id') or '').strip()
		tags = {str((ctx or {}).get(k) or '').strip().lower() for k in ('agent', 'role')}
		return bool(tags & ReviewerIsolationPreToolGate.STRATEGIST_ROLES) or (bool(cid) and ReviewerIsolationPreToolGate.__resolve_child_agent(payload, ctx, cid) in ReviewerIsolationPreToolGate.STRATEGIST_ROLES)
	# @used-by :meth:`ReviewerIsolationPreToolGate.__resolve_reviewer_session()`
	@staticmethod
	def __load_active_context(payload: Mapping[str, Any]) -> dict[str, Any] | None:
		cid = str(payload.get('conversationId') or payload.get('conversation_id') or payload.get('sessionId') or payload.get('session_id') or '').strip()
		cwd_raw = str(payload.get('cwd') or '').strip()
		r: dict[str, Any] | None = None
		ctx_p = ReviewerIsolationPreToolGate.__find_context_file(cwd_raw, cid) if cid and cwd_raw else None
		if None is not ctx_p:
			try:
				parsed = json.loads(ctx_p.read_text(encoding='utf-8'))
				if isinstance(parsed, dict):
					r = parsed
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`ReviewerIsolationPreToolGate.__resolve_child_agent()`
	@staticmethod
	def __query_child_agent_row(db_path: Path, sql: str, cid: str) -> str:
		r = ''
		if db_path.is_file():
			try:
				with closing(sqlite3.connect(db_path.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.5)) as conn:
					row = conn.execute(sql, (cid,)).fetchone()
					if None is not row and str(row[0] or '').strip() and row[1]:
						r = str(row[1]).strip().lower()
			except (OSError, sqlite3.Error):
				r = ''
		return r
	# @used-by :meth:`ReviewerIsolationPreToolGate.__check_sibling_reads()`
	@staticmethod
	def __resolve_allowed_roots(project_root: Path, daily_root: Path | None) -> tuple[Path, ...]:
		return tuple(ReviewerIsolationPreToolGate.__active_package_target_roots(project_root, daily_root))
	# @used-by :meth:`ReviewerIsolationPreToolGate.__is_strategist_session()`
	# @used-by :meth:`ReviewerIsolationPreToolGate.__resolve_reviewer_session()`
	@staticmethod
	def __resolve_child_agent(payload: Mapping[str, Any], ctx: Mapping[str, Any] | None, cid: str) -> str:
		db_raw = str((ctx or {}).get('db_path') or payload.get('dbPath') or payload.get('db_path') or '').strip()
		be_raw = str((ctx or {}).get('backend') or '').strip()
		be_dir = Path(be_raw) if be_raw else ReviewerIsolationPreToolGate.__backend_from_transcript(payload)
		if db_raw:
			r = ReviewerIsolationPreToolGate.__query_child_agent_row(Path(db_raw), 'SELECT parent_id, agent FROM session_v2 WHERE LOWER(id)=LOWER(?)', cid)
		elif None is not be_dir:
			r = ReviewerIsolationPreToolGate.__query_child_agent_row(be_dir / 'conversation_summaries.db', 'SELECT parent_conversation_id, agent_name FROM conversation_summaries WHERE lower(conversation_id)=?', cid.lower())
		else:
			r = ''
		return r
	# @used-by :meth:`ReviewerIsolationPreToolGate.check()`
	@staticmethod
	def __resolve_reviewer_session(payload: Mapping[str, Any]) -> tuple[bool, dict[str, Any] | None]:
		ctx = ReviewerIsolationPreToolGate.__load_active_context(payload)
		cid = str((ctx or {}).get('conversation_id') or payload.get('conversationId') or payload.get('conversation_id') or payload.get('sessionId') or payload.get('session_id') or '').strip()
		if isinstance(ctx, Mapping):
			role = str(ctx.get('role') or '').strip().lower()
			if 'primary' == role:
				r = (False, dict(ctx))
			elif role in ReviewerIsolationPreToolGate.REVIEWER_ROLES or str(ctx.get('agent') or '').strip().lower() in ReviewerIsolationPreToolGate.REVIEWER_ROLES:
				r = (True, dict(ctx))
			elif 'child' == role and cid:
				r = (ReviewerIsolationPreToolGate.__resolve_child_agent(payload, ctx, cid) in ReviewerIsolationPreToolGate.REVIEWER_ROLES, dict(ctx))
			else:
				r = (False, dict(ctx))
		else:
			r = (bool(cid) and ReviewerIsolationPreToolGate.__resolve_child_agent(payload, None, cid) in ReviewerIsolationPreToolGate.REVIEWER_ROLES, None)
		return r
	# @used-by :meth:`ReviewerIsolationPreToolGate.__check_sibling_reads()`
	@staticmethod
	def __unwrap_project_root(project_root: Path) -> Path:
		return project_root.parent if 'code' == project_root.name and (project_root.parent / '_').is_dir() else project_root
