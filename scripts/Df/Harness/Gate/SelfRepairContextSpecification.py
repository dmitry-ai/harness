# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from contextlib import suppress
from pathlib import Path
from typing import Any
import tempfile
# 2026-12-27
# "Expand Harness self-repair pacing bypass to active gate blockers":
# https://github.com/dmitry-ai/harness/issues/1108
class SelfRepairContextSpecification:
	__CLOSED_STATUSES = frozenset({'abandoned', 'delivered'})
	__TIMEOUT_DECISIONS = frozenset({'timeout_deny', 'timeout_self_repair_allow'})
	__TURNS_REL = 'ꘖ/data/turns'
	# 2027-01-02
	# "Resolve V3 Harness turns directory in SelfRepairContextSpecification (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1674
	__V3_TURNS_REL = 'ꘖ/Ⰿ/♕/turns'
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`SelfRepairContextSpecification.__candidate_turns_dirs()`
	@classmethod
	def __append_harness_turns(cls, dirs: list[Path], seen: set[Path], turns_dir: Path) -> None:
		with suppress(OSError, ValueError):
			h_dir, tmp, t_res = (cls.harness_turns_dir(), Path(tempfile.gettempdir()).resolve(), turns_dir.resolve())
			if None is not h_dir and h_dir.is_dir():
				h_res = h_dir.resolve()
				if h_res not in seen and ((not t_res.is_relative_to(tmp)) or h_res.is_relative_to(tmp)):
					dirs.append(h_dir)
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`SelfRepairContextSpecification.has_self_repair_context()`
	@classmethod
	def __candidate_turns_dirs(cls, turns_dir: Path, eff_turns: Path) -> tuple[Path, ...]:
		dirs, seen = ([], set())
		for cand in (turns_dir, eff_turns):
			with suppress(OSError, ValueError):
				res = cand.resolve()
				if res not in seen and cand.is_dir():
					seen.add(res)
					dirs.append(cand)
		cls.__append_harness_turns(dirs, seen, turns_dir)
		return tuple(dirs)
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`SelfRepairContextSpecification.harness_turns_dir()`
	@classmethod
	def __chain_unlinked(cls, root: Path, leaf: Path) -> bool:
		# 2027-01-02
		# "Resolve V3 Harness turns directory in SelfRepairContextSpecification (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1674
		v3 = '♕' == leaf.parent.name
		chain = (root, root / 'ꘖ', root / 'ꘖ/Ⰿ', root / 'ꘖ/Ⰿ/♕', root / 'ꘖ/Ⰿ/♕/.v3-layout.json', leaf) if v3 else (root, root / 'ꘖ', root / 'ꘖ/data', leaf)
		return not any((cls.__is_link(p) for p in chain))
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`SelfRepairContextSpecification.has_self_repair_context()`
	@classmethod
	def __has_active_blocker(cls, cid: str, eff_turns: Path, turn_key: str | None, start_ts: float | None) -> bool:
		r = False
		if turn_key:
			from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
			r = bool(UnresolvedActionLedger.read_unresolved(eff_turns, turn_key, conversation_id=cid))
		if (not r) and None is not start_ts:
			from Df.Harness.Perf.HookTimingLogRepository import HookTimingLogRepository
			r = any((rec.get('decision') in cls.__TIMEOUT_DECISIONS for rec in HookTimingLogRepository().query(conversation_id=cid, start_ts=start_ts)))
		return r
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`SelfRepairContextSpecification.has_self_repair_context()`
	@staticmethod
	def __has_open_harness_issue(cid: str, dirs: tuple[Path, ...], target: str) -> bool:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		recs = [rec for td in dirs for rec in ExecutionReceiptRepository.query(turns_dir=td, kind='issue_action', conversation_id=cid) if target == str(rec.get('repo') or '').strip().lower() and int is type(rec.get('number'))]
		opened: set[int] = set()
		for rec in sorted(recs, key=lambda x: str(x.get('ts') or '')):
			num = rec['number']
			act, st = (str(rec.get('action') or '').strip().lower(), str(rec.get('state') or '').strip().lower())
			if 'close' == act or 'closed' == st:
				opened.discard(num)
			elif act in ('create', 'fetch'):
				opened.add(num)
		return bool(opened)
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`SelfRepairContextSpecification.__chain_unlinked()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`SelfRepairContextSpecification.has_self_repair_context()`
	@classmethod
	def __resolve_pointer_turn(cls, turns_dir: Path, cid: str) -> tuple[Path, str | None, float | None] | None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		from Df.Harness.Gate.QuotaCachePolicy import QuotaCachePolicy
		ptr, r = (ActiveTurnPointer.read(turns_dir, cid), None)
		if isinstance(ptr, Mapping):
			eff_dir, eff_ptr = (turns_dir, ptr)
			h_raw = str(ptr.get('handoff_target_root') or '').strip()
			if h_raw and None is not (found := HookWorkspaceLocator.fast_turns_dir(Path(h_raw).resolve())):
				eff_dir = found[1]
				if eff_dir.resolve() != turns_dir.resolve() and isinstance((h_ptr := ActiveTurnPointer.read(eff_dir, cid)), Mapping):
					eff_ptr = h_ptr
			tk = str(eff_ptr.get('turn_key') or ptr.get('turn_key') or '').strip() or None
			obj = QuotaCachePolicy.read_json_dict(eff_dir / f'{tk}.json') if tk else {}
			if str(obj.get('status') or '').strip().lower() not in cls.__CLOSED_STATUSES:
				r = (eff_dir, tk, QuotaCachePolicy.parse_iso_ts(obj.get('started_at') or obj.get('created_at')))
		return r
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`SelfRepairContextSpecification.__scan_open_turn()`
	@staticmethod
	def __safe_mtime(path: Path) -> int:
		r = 0
		with suppress(OSError):
			r = path.stat().st_mtime_ns
		return r
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`SelfRepairContextSpecification.has_self_repair_context()`
	@classmethod
	def __scan_open_turn(cls, turns_dir: Path, cid: str) -> tuple[Path, str | None, float | None]:
		from Df.Harness.Gate.QuotaCachePolicy import QuotaCachePolicy
		from Df.Harness.lib.hook_runtime_ops import AUX_TURN_SUFFIXES
		cid_low, r = (cid.lower(), (turns_dir, None, None))
		cands = [p for p in turns_dir.glob('*.json') if not p.name.endswith(AUX_TURN_SUFFIXES)]
		for tf in sorted(cands, key=cls.__safe_mtime, reverse=True):
			obj = QuotaCachePolicy.read_json_dict(tf)
			if 'open' == obj.get('status') and str(obj.get('conversation_id') or '').strip().lower() == cid_low:
				tk = str(obj.get('key') or tf.stem).strip() or None
				r = (turns_dir, tk, QuotaCachePolicy.parse_iso_ts(obj.get('started_at') or obj.get('created_at')))
				break
		return r
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`SelfRepairContextSpecification.__append_harness_turns()`
	# @used-by tests/1–20/11.py::T11::t15
	# @used-by tests/241–260/256.py::T256::t6
	@classmethod
	def harness_turns_dir(cls) -> Path | None:
		# 2027-01-02
		# "Resolve V3 Harness turns directory in SelfRepairContextSpecification (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1674
		pick = lambda p: (v3.resolve() if (p / 'ꘖ/Ⰿ/♕/.v3-layout.json').is_file() and (v3 := p / cls.__V3_TURNS_REL).is_dir() and cls.__chain_unlinked(p, v3) else (leg.resolve() if (leg := p / cls.__TURNS_REL).is_dir() and cls.__chain_unlinked(p, leg) else None))
		r = next((hit for p in Path(__file__).resolve().parents if None is not (hit := pick(p))), None)
		if None is r:
			with suppress(ImportError, KeyError, OSError, ValueError):
				from Df.Harness.lib.path_resolve import dfh_var_value
				r = pick(Path(dfh_var_value('HARNESS_META')))
		return r
	# 2026-12-27
	# "Expand Harness self-repair pacing bypass to active gate blockers":
	# https://github.com/dmitry-ai/harness/issues/1108
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__evaluate_quota_payload()`
	# @used-by tests/1–20/11.py::T11::t13
	# @used-by tests/1–20/11.py::T11::t14
	# @used-by tests/1–20/11.py::T11::t15
	@classmethod
	def has_self_repair_context(cls, cid: str, turns_dir: Path | None, policy: Mapping[str, Any]) -> bool:
		r = False
		if cid and None is not turns_dir:
			target = str(policy.get('self_repair_repo') or 'dmitry-ai/harness').strip().lower()
			resolved = cls.__resolve_pointer_turn(turns_dir, cid)
			eff_turns, turn_key, start_ts = resolved if None is not resolved else cls.__scan_open_turn(turns_dir, cid)
			if cls.__has_open_harness_issue(cid, cls.__candidate_turns_dirs(turns_dir, eff_turns), target):
				r = cls.__has_active_blocker(cid, eff_turns, turn_key, start_ts)
		return r