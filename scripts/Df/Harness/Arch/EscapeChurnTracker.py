# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Detect fenced JSON verdicts and unblock deadlocked dispatched packages": https://github.com/dmitry-ai/harness/issues/542
from __future__ import annotations
from datetime import datetime, timezone
from typing import Any
import difflib
import re
class EscapeChurnTracker:
	MAX_CONSECUTIVE_ESCAPE_EDITS = 3
	OPEN = 'OPEN'
	TRIPPED_LOCKED = 'TRIPPED_LOCKED'
	__CODEC_PREFIXES = (
		'scripts/df/core/codec/',
		'scripts/df/harness/codec/',
		'\u2c0f/\u227b/\u2655/\u26ef/scripts/df/core/codec/',
		'\u2c0f/\u227b/\u2655/\u26ef/scripts/df/harness/codec/',
	)
	__CODEC_REF_RE = re.compile(r'\bCodec\b|Df\.(?:Core|Harness)\.Codec\b')
	__ESCAPE_LINE_RE = re.compile(r'(?:\\\\|\\[\'"]|\bre\.(?:compile|findall|match|search|sub)\b|\bshlex\b)')
	# @used-by :meth:`EscapeChurnTracker.is_escape_churn_edit()`
	# @used-by :meth:`EscapeChurnTracker.is_escape_extraction_edit()`
	@staticmethod
	def __added_lines(old_text: str | None, new_text: str | None) -> list[str]:
		old_lines, new_lines = ((old_text or '').splitlines(), (new_text or '').splitlines())
		return [ln[1:] for ln in difflib.unified_diff(old_lines, new_lines, lineterm='', n=0) if ln.startswith('+') and (not ln.startswith('+++'))]
	# @used-by :meth:`EscapeChurnTracker.evaluate_escape_churn()`
	@staticmethod
	def __escape_trip_msg(rel_path: str, cnt: int) -> str:
		return f'ARCH-THRASH-GATE: Escape-patch churn circuit tripped ({cnt} consecutive escape/regex edits to "{rel_path}" outside Codec modules); extract escaping or parsing into scripts/Df/Core/Codec/ or scripts/Df/Harness/Codec/ instead of stacking backslash/regex patches.'
	# @used-by :meth:`EscapeChurnTracker.escape_key()`
	@staticmethod
	def __norm(value: Any) -> str:
		return str(value or '').strip().lower()
	# @used-by :meth:`EscapeChurnTracker.escape_key()`
	# @used-by :meth:`EscapeChurnTracker.is_codec_path()`
	# @used-by :meth:`EscapeChurnTracker.record_file_edit()`
	@staticmethod
	def __norm_path(value: Any) -> str:
		return str(value or '').strip().replace('\\', '/').lstrip('./')
	# @used-by :meth:`EscapeChurnTracker.is_escape_extraction_edit()`
	@staticmethod
	def __removed_lines(old_text: str | None, new_text: str | None) -> list[str]:
		old_lines, new_lines = ((old_text or '').splitlines(), (new_text or '').splitlines())
		return [ln[1:] for ln in difflib.unified_diff(old_lines, new_lines, lineterm='', n=0) if ln.startswith('-') and (not ln.startswith('---'))]
	# @used-by :meth:`EscapeChurnTracker.record_file_edit()`
	@staticmethod
	def __utc_now() -> str:
		return datetime.now(timezone.utc).isoformat()
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.escape_key()`
	# @used-by :meth:`EscapeChurnTracker.evaluate_escape_churn()`
	# @used-by :meth:`EscapeChurnTracker.record_file_edit()`
	@staticmethod
	def escape_key(parent_id: str | None, rel_path: str, *, repo_scope: str | None=None) -> str:
		pid, rel, scope = (EscapeChurnTracker.__norm(parent_id), EscapeChurnTracker.__norm_path(rel_path).lower(), EscapeChurnTracker.__norm(repo_scope))
		return f'{pid}::{scope}::{rel}' if scope else f'{pid}::{rel}'
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.evaluate_write_thrash()`
	@staticmethod
	def evaluate_escape_churn(index: dict[str, Any], parent_id: str | None, rel_path: str, old_text: str | None, new_text: str | None, *, repo_scope: str | None=None) -> tuple[str | None, bool]:
		is_esc = EscapeChurnTracker.is_escape_churn_edit(old_text, new_text)
		prev = (index.get('escape_churn') or {}).get(EscapeChurnTracker.escape_key(parent_id, rel_path, repo_scope=repo_scope))
		prev_tripped = isinstance(prev, dict) and EscapeChurnTracker.TRIPPED_LOCKED == prev.get('state')
		has_prev = isinstance(prev, dict) and (0 < int(prev.get('consecutive_escape_edits') or 0) or prev_tripped)
		if (not is_esc) and (not has_prev):
			r: tuple[str | None, bool] = (None, False)
		elif prev_tripped and (not is_esc) and (not EscapeChurnTracker.is_escape_extraction_edit(old_text, new_text)):
			r = (EscapeChurnTracker.__escape_trip_msg(rel_path, int(prev.get('consecutive_escape_edits') or EscapeChurnTracker.MAX_CONSECUTIVE_ESCAPE_EDITS)), False)
		else:
			entry = EscapeChurnTracker.record_file_edit(index, parent_id, rel_path, is_esc, reset_tripped=prev_tripped, repo_scope=repo_scope)
			msg = EscapeChurnTracker.__escape_trip_msg(rel_path, entry['consecutive_escape_edits']) if EscapeChurnTracker.TRIPPED_LOCKED == entry['state'] else None
			r = (msg, True)
		return r
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.evaluate_write_thrash()`
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.is_codec_path()`
	@staticmethod
	def is_codec_path(rel_path: str) -> bool:
		return EscapeChurnTracker.__norm_path(rel_path).lower().startswith(EscapeChurnTracker.__CODEC_PREFIXES)
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.is_escape_churn_edit()`
	# @used-by :meth:`EscapeChurnTracker.evaluate_escape_churn()`
	# @used-by :meth:`EscapeChurnTracker.is_escape_extraction_edit()`
	@staticmethod
	def is_escape_churn_edit(old_text: str | None, new_text: str | None) -> bool:
		return any((EscapeChurnTracker.__ESCAPE_LINE_RE.search(ln) for ln in EscapeChurnTracker.__added_lines(old_text, new_text)))
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.is_escape_extraction_edit()`
	# @used-by :meth:`EscapeChurnTracker.evaluate_escape_churn()`
	@staticmethod
	def is_escape_extraction_edit(old_text: str | None, new_text: str | None) -> bool:
		return (not EscapeChurnTracker.is_escape_churn_edit(old_text, new_text)) and (any((EscapeChurnTracker.__ESCAPE_LINE_RE.search(ln) for ln in EscapeChurnTracker.__removed_lines(old_text, new_text))) or any((EscapeChurnTracker.__CODEC_REF_RE.search(ln) for ln in EscapeChurnTracker.__added_lines(old_text, new_text))))
	# @used-by :meth:`Df.Harness.Arch.ThrashCircuitState.ThrashCircuitState.record_file_edit()`
	# @used-by :meth:`EscapeChurnTracker.evaluate_escape_churn()`
	@staticmethod
	def record_file_edit(index: dict[str, Any], parent_id: str | None, rel_path: str, is_escape_edit: bool, *, reset_tripped: bool=False, updated_at: str | None=None, repo_scope: str | None=None) -> dict[str, Any]:
		churn = index.setdefault('escape_churn', {})
		key = EscapeChurnTracker.escape_key(parent_id, rel_path, repo_scope=repo_scope)
		norm_rel, stamp = (EscapeChurnTracker.__norm_path(rel_path), updated_at or EscapeChurnTracker.__utc_now())
		prev = churn.get(key) if isinstance(churn.get(key), dict) else {}
		scope_extra = {'repo_scope': repo_scope} if repo_scope else {}
		if not is_escape_edit:
			if EscapeChurnTracker.TRIPPED_LOCKED == prev.get('state') and (not reset_tripped):
				entry: dict[str, Any] = dict(prev)
			else:
				entry = {'parent_id': parent_id, 'rel_path': norm_rel, 'state': EscapeChurnTracker.OPEN, 'consecutive_escape_edits': 0, 'updated_at': stamp, **scope_extra}
		else:
			cnt = int(prev.get('consecutive_escape_edits') or 0) + 1
			state = EscapeChurnTracker.TRIPPED_LOCKED if EscapeChurnTracker.MAX_CONSECUTIVE_ESCAPE_EDITS <= cnt else EscapeChurnTracker.OPEN
			entry = {'parent_id': parent_id, 'rel_path': norm_rel, 'state': state, 'consecutive_escape_edits': cnt, 'updated_at': stamp, **scope_extra, **({'tripped_reason': 'escape_patch_churn'} if EscapeChurnTracker.TRIPPED_LOCKED == state else {})}
		churn[key] = entry
		return entry