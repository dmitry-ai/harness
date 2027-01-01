# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Enforce land timeout escalation and isolated attempt telemetry": https://github.com/dmitry-ai/harness/issues/866
from __future__ import annotations
from collections.abc import Sequence
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
# 2026-12-28
# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1139
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
from Df.Harness.Issue.SessionDetector import SessionDetector
from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from agent_tools.path_registry import project_paths
from agent_tools.storage import locked, replace_bytes
import json
import os
import re
class LandAttemptLedger:
	MAX_ENTRIES = 128
	TIMEOUT_SIGNATURE_RE = re.compile(r'\b(?:Timed\s+out|TimeoutExpired|TimeoutError)\b', re.IGNORECASE)
	# 2026-12-29
	# "Replace optimistic worktree-land loops with CooperativeBatchCoordinator flat combining":
	# https://github.com/dmitry-ai/harness/issues/1272
	__TEST_STAGES = frozenset({'', 'diff_coverage', 'duration_ratchet', 'post_land_health', 'tests'})
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandAttemptLedger.record()`
	@classmethod
	def __build_entry(cls, main_repo: Path | str, *, worktree: Path | str, extra_worktrees: Sequence[Path | str]=(), candidate_tree_sha: str, main_head_sha: str, workers: int | None, res: dict[str, Any], turn_key: str | None) -> dict[str, Any]:
		tr = res.get('test_result') if isinstance(res.get('test_result'), dict) else {}
		stage = str(res.get('stage') or '').strip()
		is_test = stage in cls.__TEST_STAGES
		timed_out = is_test and bool(tr.get('timed_out'))
		fail_txt = f"{tr.get('failure_output') or ''}\n{res.get('error') or ''}" if is_test else ''
		raw_w = workers if isinstance(workers, int) and (not isinstance(workers, bool)) else tr.get('workers')
		eff_w = int(raw_w) if isinstance(raw_w, int) and (not isinstance(raw_w, bool)) else None
		sel_mode = str(tr.get('selection_mode') or res.get('selection_mode') or '').strip() or None
		exec_files = [str(p) for p in (res.get('executable_files') or ()) if str(p).strip()]
		wts = cls.__normalize_worktrees(worktree, extra_worktrees, res)
		# 2027-01-01
		# "Require module overlap for untouched duration_ratchet landing escalation":
		# https://github.com/dmitry-ai/harness/issues/1636
		f_mods = cls.__extract_failed_modules(tr)
		return {'candidate_tree_sha': str(candidate_tree_sha or ''), 'executable_files': exec_files, 'failed_module': str(tr.get('failed_module') or '').strip() or None, 'failed_modules': f_mods, 'has_touched_breaches': bool(tr.get('touched_breaches')), 'landed': bool(res.get('landed')), 'landed_head_sha': str(res.get('head') or '').strip() or None, 'main_head_sha': str(main_head_sha or ''), 'selection_mode': sel_mode, 'stage': stage or None, 'timed_out': timed_out, 'timeout_signature': timed_out or (is_test and cls.has_timeout_signature(fail_txt)), 'ts': datetime.now(timezone.utc).isoformat(), 'turn_key': cls.resolve_turn_key(main_repo, turn_key), 'valid': bool(res.get('valid')), 'workers': eff_w, 'worktree': Path(worktree).resolve().as_posix(), 'worktrees': wts}
	# 2027-01-01
	# "Require module overlap for untouched duration_ratchet landing escalation":
	# https://github.com/dmitry-ai/harness/issues/1636
	# @used-by :meth:`LandAttemptLedger.__build_entry()`
	@staticmethod
	def __extract_failed_modules(tr: dict[str, Any]) -> list[str]:
		raw_mods = tr.get('failed_modules')
		if isinstance(raw_mods, (list, tuple)) and raw_mods:
			src: tuple[str, ...] = tuple((str(m).strip() for m in raw_mods))
		elif isinstance(tr.get('confirmed_breaches'), dict) and tr['confirmed_breaches']:
			src = tuple((str(nid).split('::', 1)[0] for nid in tr['confirmed_breaches']))
		elif isinstance(tr.get('untouched_breaches'), dict) and tr['untouched_breaches']:
			src = tuple((str(nid).split('::', 1)[0] for nid in tr['untouched_breaches']))
		else:
			src = (str(tr.get('failed_module') or '').strip(),)
		return sorted({Path(item).stem for item in src if item and Path(item).stem})
	# @used-by :meth:`LandAttemptLedger.read_recent()`
	# @used-by :meth:`LandAttemptLedger.record()`
	@staticmethod
	def __load_lines(path: Path) -> list[dict[str, Any]]:
		# 2026-12-28
		# "Migrate hook and ledger JSONL readers to JsonlLineCodec":
		# https://github.com/dmitry-ai/harness/issues/1139
		return JsonlLineCodec.read_file_dicts(path)
	# @used-by :meth:`LandAttemptLedger.read_recent()`
	@staticmethod
	def __matches_filter(row: dict[str, Any], turn_key: str | None, start_ts: float | None, end_ts: float | None) -> bool:
		r = True
		if turn_key:
			row_tk = str(row.get('turn_key') or '').strip()
			if row_tk:
				r = turn_key == row_tk
			elif None is start_ts:
				r = False
			else:
				r = LandAttemptLedger.__ts_in_window(row.get('ts'), start_ts, end_ts)
		elif None is not start_ts:
			r = LandAttemptLedger.__ts_in_window(row.get('ts'), start_ts, end_ts)
		return r
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandAttemptLedger.__build_entry()`
	@staticmethod
	def __normalize_worktrees(worktree: Path | str, extra_worktrees: Sequence[Path | str], res: dict[str, Any]) -> list[str]:
		raw = (worktree, *(extra_worktrees or ()), *(res.get('worktrees') or ()))
		return list(dict.fromkeys((Path(str(w)).resolve().as_posix() for w in raw if isinstance(w, (str, Path)) and str(w).strip())))
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandAttemptLedger.__resolve_turns_dir_key()`
	@classmethod
	def __open_pointer_turn_key(cls, turns_dir: Path, ptr: dict[str, Any] | None) -> str:
		r = ''
		tk = str(ptr.get('turn_key') or '').strip() if isinstance(ptr, dict) and 'primary' == ptr.get('role') else ''
		if tk:
			st = cls.__read_json_dict(turns_dir / f'{tk}.json')
			if None is st or 'open' == st.get('status'):
				r = tk
		return r
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandAttemptLedger.__open_pointer_turn_key()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				obj = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(obj, dict):
					r = obj
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandAttemptLedger.__resolve_turns_dir_key()`
	@staticmethod
	def __resolve_session_primary_cid() -> str:
		plat, active_cid = SessionDetector().detect()
		primary = TurnScopeResolver.resolve_primary_cid(plat, active_cid) if active_cid else ''
		return primary or active_cid
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandAttemptLedger.__resolve_turns_dir_key()`
	@staticmethod
	def __resolve_turns_dir(main_repo: Path | str) -> Path | None:
		resolved = Path(main_repo).resolve()
		r = ExecutionReceiptRepository.resolve_turns_dir(resolved)
		if None is r:
			try:
				cand = project_paths(resolved).turns_dir
				r = cand if cand.is_dir() else None
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`LandAttemptLedger.resolve_turn_key()`
	@classmethod
	def __resolve_turns_dir_key(cls, main_repo: Path | str) -> str:
		r = ''
		turns_dir = cls.__resolve_turns_dir(main_repo)
		if None is not turns_dir:
			cid = cls.__resolve_session_primary_cid()
			ptr = ActiveTurnPointer.read(turns_dir, cid) if cid else None
			if None is not ptr:
				r = cls.__open_pointer_turn_key(turns_dir, ptr)
			else:
				suf = ActiveTurnPointer.SUFFIX
				keys = {tk for fp in turns_dir.glob(f'*{suf}') if (tk := cls.__open_pointer_turn_key(turns_dir, ActiveTurnPointer.read(turns_dir, fp.name[:-len(suf)])))}
				r = next(iter(keys)) if 1 == len(keys) else ''
		return r
	# @used-by :meth:`LandAttemptLedger.__matches_filter()`
	@staticmethod
	def __ts_in_window(raw_ts: Any, start_ts: float, end_ts: float | None) -> bool:
		r = False
		if isinstance(raw_ts, str) and raw_ts.strip():
			try:
				val = datetime.fromisoformat(raw_ts.strip().replace('Z', '+00:00')).timestamp()
				r = val >= start_ts and (None is end_ts or val <= end_ts)
			except ValueError:
				r = False
		return r
	# 2026-12-24 "Prevent LandAttemptLedger from writing /ꘖ/data/ into .git/info/exclude": https://github.com/dmitry-ai/harness/issues/896
	# @used-by :meth:`LandAttemptLedger.read_recent()`
	# @used-by :meth:`LandAttemptLedger.record()`
	@staticmethod
	def default_path(main_repo: Path | str) -> Path:
		return project_paths(Path(main_repo).resolve()).data_dir / 'land-attempts' / 'land-attempts.jsonl'
	# @used-by :meth:`LandAttemptLedger.__build_entry()`
	@staticmethod
	def has_timeout_signature(text: str | None) -> bool:
		return bool(LandAttemptLedger.TIMEOUT_SIGNATURE_RE.search(str(text or '')))
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__classify_disjoint_result()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.check_preflight()`
	# @used-by :meth:`Df.Harness.Perf.LandTimeoutIncidentDetector.LandTimeoutIncidentDetector.detect()`
	# @used-by tests/121–140/135.py::T135::t10
	# @used-by tests/121–140/139.py::T139::t10
	# @used-by tests/121–140/139.py::T139::t11
	# @used-by tests/121–140/139.py::T139::t6
	# @used-by tests/181–200/182.py::T182::t15
	# @used-by tests/181–200/182.py::T182::t5
	# @used-by tests/81–100/99.py::T99::t10
	@classmethod
	def read_recent(cls, main_repo: Path | str, *, ledger_path: Path | None=None, turn_key: str | None=None, start_ts: float | None=None, end_ts: float | None=None, limit: int=64) -> list[dict[str, Any]]:
		path = Path(ledger_path) if None is not ledger_path else cls.default_path(main_repo)
		rows = [row for row in cls.__load_lines(path) if cls.__matches_filter(row, turn_key, start_ts, end_ts)]
		return rows[-max(1, int(limit)):]
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__record_success_ledger()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.run_guarded()`
	# @used-by tests/121–140/135.py::T135::t11
	# @used-by tests/181–200/182.py::T182::t17
	# @used-by tests/181–200/182.py::T182::t18
	# @used-by tests/241–260/251.py::T251::t2
	@classmethod
	def record(cls, main_repo: Path | str, *, worktree: Path | str, candidate_tree_sha: str, main_head_sha: str, workers: int | None, res: dict[str, Any], ledger_path: Path | None=None, turn_key: str | None=None, max_entries: int=MAX_ENTRIES, extra_worktrees: Sequence[Path | str]=()) -> dict[str, Any]:
		path = Path(ledger_path) if None is not ledger_path else cls.default_path(main_repo)
		entry = cls.__build_entry(main_repo, worktree=worktree, extra_worktrees=extra_worktrees, candidate_tree_sha=candidate_tree_sha, main_head_sha=main_head_sha, workers=workers, res=res, turn_key=turn_key)
		try:
			WorktreeExcludeManager(path.parent).ensure()
		except (OSError, RuntimeError):
			pass
		path.parent.mkdir(parents=True, exist_ok=True)
		with locked(path.with_suffix('.lock')):
			rows = cls.__load_lines(path)
			rows.append(entry)
			body = ''.join((json.dumps(item, ensure_ascii=False, sort_keys=True) + '\n' for item in rows[-max(1, int(max_entries)):]))
			replace_bytes(path, body.encode('utf-8'))
		return entry
	# 2026-12-24 "Harden LandTimeoutEscalationSpecification against cross-branch resets and blind retries": https://github.com/dmitry-ai/harness/issues/898
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__capture_identity()`
	# @used-by :meth:`LandAttemptLedger.__build_entry()`
	@classmethod
	def resolve_turn_key(cls, main_repo: Path | str, turn_key: str | None) -> str:
		explicit = str(turn_key or '').strip()
		if explicit:
			r = explicit
		else:
			env_tk = str(os.environ.get('HARNESS_TURN_KEY') or '').strip()
			r = env_tk if env_tk else cls.__resolve_turns_dir_key(main_repo)
		return r
