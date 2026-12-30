# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement ReviewerIsolationPreToolGate and Tier-0 anti-strawman enforcement": https://github.com/dmitry-ai/harness/issues/816
from __future__ import annotations
# 2026-12-30
# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
# https://github.com/dmitry-ai/harness/issues/1304
from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
from pathlib import Path
import json
NAME = 'REVIEWER-ISOLATION-GATE'
PRIORITY = 15
# 2026-12-30
# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
# https://github.com/dmitry-ai/harness/issues/1304
TOOLS = FreestyleReadOnlyGuard.REVIEWER_ISOLATION_TOOLS
# 2026-12-23 "Retire policy-verifier role manifests and pre-tool filters": https://github.com/dmitry-ai/harness/issues/857
_CANDIDATE_ROLES = frozenset({'arch', 'arch-auditor', 'arch-strategist', 'child', 'strategist', 'upwork-aa'})
# @used-by :func:`_is_candidate_child_context()`
def _ctx_is_candidate(data: object) -> bool:
	r = False
	if isinstance(data, dict):
		role, agent = (str(data.get('role') or '').strip().lower(), str(data.get('agent') or '').strip().lower())
		r = 'primary' != role and (role in _CANDIDATE_ROLES or agent in _CANDIDATE_ROLES)
	return r
# @used-by :func:`_is_candidate_child_context()`
def _find_ctx_file(cwd: str, cid: str) -> Path | None:
	start = Path(cwd)
	names = (f'{cid.lower()}-active-context.json', f'{cid}-active-context.json')
	cands = (anc / rel_dir / nm for anc in (start, *start.parents[:4]) for rel_dir in ('\ua616/data/turns', '_/\ua616/data/turns') for nm in names)
	return next((fp for fp in cands if fp.is_file()), None)
# @used-by :func:`check()`
def _is_candidate_child_context(payload: dict) -> bool:
	cid = str(payload.get('conversationId') or payload.get('conversation_id') or payload.get('sessionId') or payload.get('session_id') or '').strip()
	cwd = str(payload.get('cwd') or '').strip()
	fp = _find_ctx_file(cwd, cid) if cid and cwd else None
	if None is not fp:
		try:
			r = _ctx_is_candidate(json.loads(fp.read_text(encoding='utf-8')))
		except (OSError, ValueError):
			r = False
	else:
		r = bool(cid and any((str(payload.get(k) or '').strip() for k in ('dbPath', 'db_path', 'transcriptPath', 'transcript_path'))))
	return r
# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__load_builtin_entry()`
# @used-by tests/141–160/154.py::T154::t14
def check(name: str, args: dict, payload: dict | None=None) -> str | None:
	if not isinstance(payload, dict) or (not _is_candidate_child_context(payload)):
		r: str | None = None
	# 2026-12-30
	# "Add FreestyleReadOnlyGuard and O(1) freestyle tool-hook bypass":
	# https://github.com/dmitry-ai/harness/issues/1304
	elif None is not (err := FreestyleReadOnlyGuard.check_releasing_reviewer_strict(name, args, payload)):
		r = err
	else:
		from Df.Harness.Gate.ReviewerIsolationPreToolGate import ReviewerIsolationPreToolGate
		r = ReviewerIsolationPreToolGate().check(name, args, payload)
	return r
