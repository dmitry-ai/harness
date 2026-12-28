# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
# 2026-12-28
# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
# https://github.com/dmitry-ai/harness/issues/1135
class LandedRepoResolutionSpecification:
	__HEX_CHARS = frozenset('0123456789abcdefABCDEF')
	__LAND_KINDS = (ExecutionReceiptRepository.WORKTREE_LAND_KIND, ExecutionReceiptRepository.WORKTREE_MERGE_KIND)
	__QUERY_KINDS = ('worktree_cleanup', ExecutionReceiptRepository.WORKTREE_LAND_KIND, ExecutionReceiptRepository.WORKTREE_MERGE_KIND)
	# 2026-12-28
	# "Resolve superseded worktree_cleanup denials in LandedRepoResolutionSpecification after same-repo landing":
	# https://github.com/dmitry-ai/harness/issues/1176
	# @used-by :meth:`LandedRepoResolutionSpecification.resolve_landed_times()`
	@staticmethod
	def __apply_superseded_cleanups(times: dict[str, float], cleanups: Sequence[tuple[str, str, float]]) -> None:
		for m_key, w_key, c_ts in cleanups:
			land_ts = times.get(m_key)
			if None is not land_ts and land_ts >= c_ts:
				times[w_key] = max(times.get(w_key, -1.0), c_ts)
	# 2026-12-28
	# "Resolve superseded worktree_cleanup denials in LandedRepoResolutionSpecification after same-repo landing":
	# https://github.com/dmitry-ai/harness/issues/1176
	# @used-by :meth:`LandedRepoResolutionSpecification.resolve_landed_times()`
	@staticmethod
	def __collect_cleanup(rec: Mapping[str, Any], cleanups: list[tuple[str, str, float]], norm_path_fn: Callable[[Path | str], str]) -> None:
		if True is rec.get('ok') and 'worktree_cleanup' == rec.get('kind'):
			m_raw, w_raw, c_ts = (str(rec.get('main_repo') or '').strip(), str(rec.get('worktree_path') or '').strip(), ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')))
			if m_raw and w_raw and None is not c_ts:
				cleanups.append((norm_path_fn(m_raw), norm_path_fn(w_raw), c_ts))
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__reflog_ff_merge_ts()`
	@staticmethod
	def __git_dir(repo: Path) -> Path | None:
		dot = repo / '.git'
		r: Path | None = None
		if dot.is_dir():
			r = dot
		elif dot.is_file():
			try:
				raw = dot.read_text(encoding='utf-8', errors='replace').strip()
			except OSError:
				raw = ''
			if raw.lower().startswith('gitdir:'):
				cand = Path(raw.split(':', 1)[1].strip())
				r = cand if cand.is_absolute() else (repo / cand).resolve()
		return r
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__parse_ff_merge_ts()`
	@classmethod
	def __is_hex_sha(cls, tok: str) -> bool:
		return len(tok) in (40, 64) and all((ch in cls.__HEX_CHARS for ch in tok))
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__parse_ff_merge_ts()`
	@staticmethod
	def __is_valid_tz(tok: str) -> bool:
		return 5 == len(tok) and tok[0] in ('+', '-') and tok[1:].isdigit()
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__reflog_ff_merge_ts()`
	@classmethod
	def __parse_ff_merge_ts(cls, line: str, expected_msg: str) -> float | None:
		r: float | None = None
		if '\t' in line:
			meta, msg = line.split('\t', 1)
			if expected_msg == msg.strip():
				toks = meta.split()
				if 5 <= len(toks) and cls.__is_hex_sha(toks[0]) and cls.__is_hex_sha(toks[1]) and toks[0] != toks[1] and toks[-2].isdigit() and cls.__is_valid_tz(toks[-1]):
					r = float(int(toks[-2]))
		return r
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.resolve_landed_times()`
	@classmethod
	def __record_ts(cls, rec: Mapping[str, Any]) -> float | None:
		if True is not rec.get('ok'):
			r: float | None = None
		elif rec.get('kind') in cls.__LAND_KINDS:
			r = ExecutionReceiptRepository.parse_iso_ts(rec.get('ts'))
		else:
			r = cls.__reflog_ff_merge_ts(str(rec.get('main_repo') or '').strip(), str(rec.get('branch') or '').strip(), ExecutionReceiptRepository.parse_iso_ts(rec.get('ts')))
		return r
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`LandedRepoResolutionSpecification.__record_ts()`
	@classmethod
	def __reflog_ff_merge_ts(cls, main_repo: str, branch: str, cleanup_ts: float | None) -> float | None:
		r: float | None = None
		if main_repo and branch:
			gd = cls.__git_dir(Path(main_repo))
			head_log = gd / 'logs/HEAD' if None is not gd else None
			if None is not head_log and head_log.is_file():
				try:
					lines = head_log.read_text(encoding='utf-8', errors='replace').splitlines()
				except OSError:
					lines = []
				exp = f'merge {branch}: Fast-forward'
				hits = [ts for ln in lines if None is not (ts := cls.__parse_ff_merge_ts(ln, exp)) and (None is cleanup_ts or ts <= cleanup_ts + 2.0)]
				r = max(hits) if hits else None
		return r
	# 2026-12-28
	# "Resolve clean non-tested worktree landings in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1135
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__landed_repo_times()`
	@classmethod
	def resolve_landed_times(cls, turns_dirs: Sequence[Path], cid: str, norm_path_fn: Callable[[Path | str], str]) -> dict[str, float]:
		times: dict[str, float] = {}
		# 2026-12-28
		# "Resolve superseded worktree_cleanup denials in LandedRepoResolutionSpecification after same-repo landing":
		# https://github.com/dmitry-ai/harness/issues/1176
		cleanups: list[tuple[str, str, float]] = []
		for td in turns_dirs:
			for rec in ExecutionReceiptRepository.query(turns_dir=td, kinds=cls.__QUERY_KINDS, conversation_id=cid or None):
				cls.__collect_cleanup(rec, cleanups, norm_path_fn)
				ts = cls.__record_ts(rec)
				if None is not ts:
					for raw in (str(rec.get(k) or '').strip() for k in ('main_repo', 'worktree_path') if str(rec.get(k) or '').strip()):
						nk = norm_path_fn(raw)
						times[nk] = max(times.get(nk, -1.0), ts)
		cls.__apply_superseded_cleanups(times, cleanups)
		return times