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
	MUTATING_TOOLS = frozenset({'edit_file', 'write_file'})
	PATH_KEYS = ('AbsolutePath', 'Cwd', 'DirectoryPath', 'Path', 'SearchPath', 'TargetFile', 'path', 'workdir')
	READ_TOOLS = frozenset({'read_file'})
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	REVIEWER_ROLES = frozenset({'arch', 'arch-auditor', 'arch-strategist', 'policy', 'policy-verifier', 'strategist'})
	SHELL_TOOLS = frozenset({'run_command'})
	# @used-by :meth:`ReviewerIsolationPreToolGate.__resolve_allowed_roots()`
	@staticmethod
	def __active_package_target_roots(project_root: Path, daily_root: Path) -> list[Path]:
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
			daily_root = next((p for p in project_root.parents if 'daily' == p.name), project_root.parent)
			extra = ReviewerIsolationPreToolGate.__resolve_allowed_roots(project_root, daily_root)
			from agent_tools.project_rename_state import find_sibling_project_path
			for key in ReviewerIsolationPreToolGate.PATH_KEYS:
				val = args.get(key)
				if isinstance(val, str) and val.strip():
					sib = find_sibling_project_path(val, project_root, daily_root, extra_allowed_roots=extra)
					if None is not sib:
						r = f'REVIEWER-ISOLATION-GATE: Cross-project read outside review scope blocked ({sib})'
						break
		return r
	# @used-by :meth:`ReviewerIsolationPreToolGate.__load_active_context()`
	@staticmethod
	def __find_context_file(cwd_raw: str, cid: str) -> Path | None:
		start = Path(cwd_raw).resolve()
		names = tuple(dict.fromkeys((f'{cid.lower()}-active-context.json', f'{cid}-active-context.json')))
		cands = (anc / rel_dir / nm for anc in (start, *start.parents[:4]) for rel_dir in ('\ua616/data/turns', '_/\ua616/data/turns') for nm in names)
		return next((fp for fp in cands if fp.is_file()), None)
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
	def __resolve_allowed_roots(project_root: Path, daily_root: Path) -> tuple[Path, ...]:
		return tuple(ReviewerIsolationPreToolGate.__active_package_target_roots(project_root, daily_root))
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
	# @used-by :func:`agent_tools.gates.reviewer_isolation.check()`
	# @used-by :meth:`test_arch_m92_wt2_isolation_gate.ArchM92Wt2IsolationGateTests.test_01_reviewer_isolation_pretool_gate_sqlite_identity_and_cross_repo_roots()`
	# @used-by :meth:`test_arch_strategist_provenance.ArchStrategistProvenanceTests.test_06_antigravity_system_message_unwrap_and_live_pretool_isolation_parity()`
	# @used-by :meth:`test_policy_verifier_role_and_envelope.PolicyVerifierRoleAndEnvelopeTests.test_04_review_prompt_and_isolation_gates_enforce_policy_verifier_across_surfaces_and_budget()`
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
