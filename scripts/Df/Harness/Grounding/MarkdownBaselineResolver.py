# 2026-11-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Core.lib.git import df_git_read_text, df_git_root
from Df.Core.lib.sha256 import df_sha256_file, df_sha256_text
from Df.Harness.lib.storage import dfh_data_dir_for
import json
# 2026-11-29 "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor": https://github.com/dmitry-ai/harness/issues/470
# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__audit_touched_text()`
# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_response_auditor_uses_draft_snapshot_on_non_git_workspace()`
class MarkdownBaselineResolver:
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.__audit_touched_text()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__audit_touched_text()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_response_auditor_ratchets_against_pre_turn_commit_not_in_turn_commit()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_response_auditor_uses_draft_snapshot_on_non_git_workspace()`
	def __init__(self, target: Path, *, turn: dict[str, Any] | None=None, turn_state: dict[str, Any] | None=None) -> None:
		self.__target = Path(target).resolve()
		self.__turn = turn if isinstance(turn, dict) else None
		self.__turn_state = turn_state if isinstance(turn_state, dict) else None
	# @used-by :meth:`MarkdownBaselineResolver.resolve()`
	def __cutoff_ts(self) -> float | None:
		ts_vals = [v for raw in (None if None is self.__turn else self.__turn.get('request_timestamp'), None if None is self.__turn_state else self.__turn_state.get('created_at')) if None is not (v := self.__parse_ts(raw))]
		return min(ts_vals) if ts_vals else None
	# @used-by :meth:`MarkdownBaselineResolver.resolve()`
	def __git_baseline(self, cutoff: float | None) -> str | None:
		repo = df_git_root(self.__target)
		r: str | None = None
		if None is not repo and self.__target.is_relative_to(repo.resolve()):
			rel = self.__target.relative_to(repo.resolve()).as_posix()
			if None is not cutoff:
				rev = (df_git_read_text(repo, 'rev-list', '-n', '1', f'--before=@{int(cutoff) - 1}', 'HEAD') or '').strip()
				r = df_git_read_text(repo, 'show', f'{rev}:{rel}') if rev else None
			elif self.__is_standalone():
				r = df_git_read_text(repo, 'show', f'HEAD:{rel}')
		return r
	# @used-by :meth:`MarkdownBaselineResolver.__git_baseline()`
	def __is_standalone(self) -> bool:
		turn_ok = None is self.__turn or 'standalone' == self.__turn.get('turn_id')
		state_ok = None is self.__turn_state or not self.__turn_state.get('turn_id')
		return turn_ok and state_ok
	# @used-by :meth:`MarkdownBaselineResolver.__cutoff_ts()`
	@staticmethod
	def __parse_ts(raw: Any) -> float | None:
		r: float | None = None
		if isinstance(raw, str) and raw.strip():
			try:
				dt = datetime.fromisoformat(raw.strip().replace('Z', '+00:00'))
				dt = dt.replace(tzinfo=timezone.utc) if None is dt.tzinfo else dt
				r = dt.timestamp()
			except ValueError:
				r = None
		return r
	# @used-by :meth:`MarkdownBaselineResolver.__snapshot_baseline()`
	@staticmethod
	def __pick_snapshot(cands: list[tuple[str, float, str]], tkey: str, cutoff: float | None) -> str | None:
		exact = [txt for tlbl, _, txt in cands if tkey and tlbl == tkey]
		if exact:
			r: str | None = exact[0]
		elif None is not cutoff:
			in_turn = sorted(((mt, txt) for _, mt, txt in cands if mt >= cutoff), key=lambda pair: pair[0])
			r = in_turn[0][1] if in_turn else None
		else:
			r = None
		return r
	# @used-by :meth:`MarkdownBaselineResolver.__snapshot_baseline()`
	@staticmethod
	def __read_snapshot(target_key: str, archive: Path) -> tuple[str, float, str] | None:
		saved, rec_file = (archive / 'draft.md', archive / 'snapshot.json')
		r: tuple[str, float, str] | None = None
		if saved.is_file() and rec_file.is_file():
			try:
				receipt = json.loads(rec_file.read_text(encoding='utf-8'))
				src = Path(str(receipt.get('source') or '')).resolve().as_posix().casefold()
				if src == target_key and df_sha256_file(saved) == receipt.get('sha256'):
					r = (str(receipt.get('turn') or ''), saved.stat().st_mtime, saved.read_text(encoding='utf-8', errors='replace'))
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`MarkdownBaselineResolver.resolve()`
	def __snapshot_baseline(self, cutoff: float | None) -> str | None:
		snaps = dfh_data_dir_for(self.__target) / '.draft-snapshots'
		r: str | None = None
		if 'draft.md' == self.__target.name.lower() and snaps.is_dir():
			src_id = df_sha256_text(str(self.__target).casefold())[:24]
			target_key = self.__target.as_posix().casefold()
			tkey = str((self.__turn_state or {}).get('key') or (self.__turn_state or {}).get('turn_key') or '')
			cands = [item for arch in snaps.glob(f'*/{src_id}') if None is not (item := self.__read_snapshot(target_key, arch))]
			r = self.__pick_snapshot(cands, tkey, cutoff)
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.LinkLocalTargetCheck.LinkLocalTargetCheck.__audit_touched_text()`
	# @used-by :meth:`Df.Harness.Grounding.ResponseAuditor.ResponseAuditor.__audit_touched_text()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_response_auditor_ratchets_against_pre_turn_commit_not_in_turn_commit()`
	# @used-by :meth:`test_markdown_ratchet.MarkdownRatchetTests.test_response_auditor_uses_draft_snapshot_on_non_git_workspace()`
	def resolve(self) -> str | None:
		cutoff = self.__cutoff_ts()
		snap = self.__snapshot_baseline(cutoff)
		return snap if None is not snap else self.__git_baseline(cutoff)
