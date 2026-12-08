# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement TurnCompactionAdapter and DispatchAborter trace-defect duality": https://github.com/dmitry-ai/harness/issues/609
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import json
import re
from Df.Harness.lib.hook_runtime_ops import dfh_iter_turn_state_files
from Df.Harness.lib.journal import dfh_turns_dir
from Df.Harness.lib.lite_lease import dfh_canonical_workspace_root, dfh_resolve_effective_turns_dir
class TurnCompactionAdapter:
	__CODEX_COMPACTION_TYPES = frozenset({'checkpoint', 'compacted', 'context_compacted'})
	__SAFE_KEY_RE = re.compile(r'^[A-Za-z0-9._-]+$')
	# @used-by :meth:`TurnCompactionAdapter.__count_recovery_sidecar()`
	# @used-by :meth:`TurnCompactionAdapter.__count_turn_state()`
	@staticmethod
	def __count_check_dict(chk: Any, *, allow_covered_step: bool=False) -> int:
		r = 0
		if isinstance(chk, Mapping):
			steps = chk.get('checkpoint_steps')
			if isinstance(steps, list) and steps:
				r = max(r, len(steps))
			if True is chk.get('occurred') or (allow_covered_step and None is not chk.get('covered_checkpoint_step')):
				r = max(r, 1)
		return r
	# @used-by :meth:`TurnCompactionAdapter.resolve_compaction_count()`
	@staticmethod
	def __count_open_state(turns_dir: Path, latest: Mapping[str, Any] | None, turn_key: str | None) -> int:
		eff_tk = str((latest.get('key') if isinstance(latest, Mapping) else '') or turn_key or '').strip()
		return max(TurnCompactionAdapter.__count_turn_state(latest), TurnCompactionAdapter.__count_recovery_sidecar(turns_dir, eff_tk))
	# @used-by :meth:`TurnCompactionAdapter.__count_open_state()`
	@staticmethod
	def __count_recovery_sidecar(turns_dir: Path, turn_key: str) -> int:
		r = 0
		if turn_key and None is not TurnCompactionAdapter.__SAFE_KEY_RE.fullmatch(turn_key):
			rec = TurnCompactionAdapter.__read_json_dict(turns_dir / f'{turn_key}-checkpoint-recovery.json')
			if None is not rec:
				r = max(TurnCompactionAdapter.__count_check_dict(rec, allow_covered_step=True), TurnCompactionAdapter.__count_check_dict(rec.get('compaction_check')))
		return r
	# @used-by :meth:`TurnCompactionAdapter.__count_open_state()`
	@staticmethod
	def __count_turn_state(state: Mapping[str, Any] | None) -> int:
		r = 0
		if isinstance(state, Mapping):
			r = TurnCompactionAdapter.__count_check_dict(state.get('compaction_check'))
			bud = state.get('budget_check')
			if isinstance(bud, Mapping):
				raw_cnt = bud.get('checkpoint_count')
				if int is type(raw_cnt) and 0 < raw_cnt:
					r = max(r, raw_cnt)
		return r
	# @used-by :meth:`TurnCompactionAdapter.__scan_rows()`
	@staticmethod
	def __is_boundary_row(row: Mapping[str, Any]) -> bool:
		rtype = row.get('type')
		pay = row.get('payload')
		return 'USER_INPUT' == rtype or ('event_msg' == rtype and isinstance(pay, Mapping) and 'task_started' == pay.get('type'))
	# @used-by :meth:`TurnCompactionAdapter.__scan_rows()`
	@staticmethod
	def __is_compaction_row(row: Mapping[str, Any]) -> bool:
		rtype = row.get('type')
		pay = row.get('payload')
		nested = rtype in ('event_msg', 'response_item') and isinstance(pay, Mapping) and pay.get('type') in TurnCompactionAdapter.__CODEX_COMPACTION_TYPES
		return 'CHECKPOINT' == rtype or rtype in TurnCompactionAdapter.__CODEX_COMPACTION_TYPES or nested
	# @used-by :meth:`TurnCompactionAdapter.__read_jsonl_rows()`
	@staticmethod
	def __parse_json_line(line: str) -> dict[str, Any] | None:
		st = line.strip()
		r: dict[str, Any] | None = None
		if st:
			try:
				obj = json.loads(st)
				r = obj if isinstance(obj, dict) else None
			except ValueError:
				r = None
		return r
	# @used-by :meth:`TurnCompactionAdapter.__resolve_live_transcript()`
	@staticmethod
	def __prefer_full_transcript(path: Path) -> Path:
		full_p = path.with_name('transcript_full.jsonl')
		return full_p if 'transcript.jsonl' == path.name and full_p.is_file() else path
	# @used-by :meth:`TurnCompactionAdapter.__count_recovery_sidecar()`
	# @used-by :meth:`TurnCompactionAdapter.__resolve_turns_and_latest()`
	# @used-by :meth:`TurnCompactionAdapter.__scan_trace_index()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file():
			try:
				data = json.loads(path.read_text(encoding='utf-8'))
				r = data if isinstance(data, dict) else None
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`TurnCompactionAdapter.__scan_live_transcript()`
	@staticmethod
	def __read_jsonl_rows(path: Path) -> list[dict[str, Any]] | None:
		r: list[dict[str, Any]] | None = None
		if path.is_file():
			try:
				raw = path.read_text(encoding='utf-8', errors='replace')
			except OSError:
				r = None
			else:
				r = [obj for line in raw.splitlines() for obj in (TurnCompactionAdapter.__parse_json_line(line),) if None is not obj]
		return r
	# @used-by :meth:`TurnCompactionAdapter.__resolve_native_transcript()`
	@staticmethod
	def __resolve_ag_transcript(backend: Path, cid: str) -> Path | None:
		logs = backend / 'brain' / cid / '.system_generated/logs'
		full_p, compact_p = (logs / 'transcript_full.jsonl', logs / 'transcript.jsonl')
		return full_p if full_p.is_file() else (compact_p if compact_p.is_file() else None)
	# @used-by :meth:`TurnCompactionAdapter.__resolve_native_transcript()`
	@staticmethod
	def __resolve_codex_rollout(backend: Path, cid: str) -> Path | None:
		from Df.Harness.lib.trace_common import dfh_local_uri_to_path
		import sqlite3
		r: Path | None = None
		cid_low = cid.lower()
		for db_p in sorted(backend.glob('state_*.sqlite'), reverse=True) if backend.is_dir() else ():
			try:
				conn = sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True)
				try:
					row = conn.execute('SELECT rollout_path FROM threads WHERE lower(id)=?', (cid_low,)).fetchone()
				finally:
					conn.close()
			except (OSError, sqlite3.Error, ValueError):
				row = None
			if row and isinstance(row[0], str) and row[0].strip():
				cand = dfh_local_uri_to_path(row[0].strip())
				if cand.is_file():
					r = cand
					break
		return r
	# @used-by :meth:`TurnCompactionAdapter.resolve_compaction_count()`
	@staticmethod
	def __resolve_live_transcript(transcript_path: Path | str | None, latest: Mapping[str, Any] | None, cid: str, *, allow_native_lookup: bool) -> Path | None:
		if None is not transcript_path and str(transcript_path).strip():
			r: Path | None = TurnCompactionAdapter.__prefer_full_transcript(Path(transcript_path))
		elif allow_native_lookup and cid and isinstance(latest, Mapping):
			r = TurnCompactionAdapter.__resolve_native_transcript(latest, cid)
		else:
			r = None
		return r
	# @used-by :meth:`TurnCompactionAdapter.__resolve_live_transcript()`
	@staticmethod
	def __resolve_native_transcript(latest: Mapping[str, Any], cid: str) -> Path | None:
		plat = str(latest.get('platform') or '').strip().lower()
		raw_be = str(latest.get('native_backend') or '').strip()
		if not raw_be:
			r: Path | None = None
		elif 'codex' == plat:
			r = TurnCompactionAdapter.__resolve_codex_rollout(Path(raw_be), cid)
		else:
			r = TurnCompactionAdapter.__resolve_ag_transcript(Path(raw_be), cid)
		return r
	# @used-by :meth:`TurnCompactionAdapter.resolve_compaction_count()`
	@staticmethod
	def __resolve_turns_and_latest(root: Path | str, cid: str, turn_key: str | None) -> tuple[Path, dict[str, Any] | None]:
		if cid:
			r = dfh_resolve_effective_turns_dir(root, cid)
		else:
			tdir = dfh_turns_dir(dfh_canonical_workspace_root(root))
			latest: dict[str, Any] | None = None
			tk = str(turn_key or '').strip()
			if tk and None is not TurnCompactionAdapter.__SAFE_KEY_RE.fullmatch(tk):
				latest = TurnCompactionAdapter.__read_json_dict(tdir / f'{tk}.json')
			elif tdir.is_dir():
				opens = [st for _, st in dfh_iter_turn_state_files(tdir) if isinstance(st, dict) and 'open' == st.get('status')]
				if opens:
					latest = max(opens, key=lambda st: (str(st.get('updated_at') or ''), str(st.get('created_at') or ''), str(st.get('key') or '')))
			r = (tdir, latest)
		return r
	# @used-by :meth:`TurnCompactionAdapter.resolve_compaction_count()`
	@staticmethod
	def __scan_live_transcript(tx_p: Path | None) -> tuple[bool, int | None, int]:
		rows = TurnCompactionAdapter.__read_jsonl_rows(tx_p) if None is not tx_p else None
		if None is rows:
			r: tuple[bool, int | None, int] = (False, None, 0)
		else:
			boundary, count = TurnCompactionAdapter.__scan_rows(rows)
			r = (True, boundary, count)
		return r
	# @used-by :meth:`TurnCompactionAdapter.__scan_live_transcript()`
	# @used-by :meth:`TurnCompactionAdapter.__scan_trace_index()`
	@staticmethod
	def __scan_rows(rows: Sequence[Any]) -> tuple[int | None, int]:
		last_boundary: int | None = None
		count = 0
		for idx, row in enumerate(rows):
			if not isinstance(row, Mapping):
				continue
			raw_step = row.get('step_index')
			step = raw_step if int is type(raw_step) else idx
			if TurnCompactionAdapter.__is_boundary_row(row):
				last_boundary = step
				count = 0
			elif TurnCompactionAdapter.__is_compaction_row(row):
				count += 1
		return (last_boundary, count)
	# @used-by :meth:`TurnCompactionAdapter.resolve_compaction_count()`
	@staticmethod
	def __scan_trace_index(turns_dir: Path, cid: str, latest: Mapping[str, Any] | None) -> int:
		plat = str(latest.get('platform') or '').strip().lower() if isinstance(latest, Mapping) else ''
		r = 0
		if cid and 'codex' != plat:
			idx_data = TurnCompactionAdapter.__read_json_dict(turns_dir / f'{cid}-trace-index.json')
			rows = idx_data.get('rows') if isinstance(idx_data, Mapping) else None
			if isinstance(rows, list):
				boundary, count = TurnCompactionAdapter.__scan_rows(rows)
				latest_start = latest.get('native_start_step') if isinstance(latest, Mapping) else None
				if int is not type(latest_start) or (None is not boundary and latest_start <= boundary):
					r = count
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewCli.ReviewCli.__exec_arch_prepare()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__compaction_count()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_01_turn_compaction_adapter_live_authoritative_handoff_closed_and_trace_index()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_02_turn_compaction_adapter_cli_native_antigravity_and_codex_lookup()`
	@staticmethod
	def resolve_compaction_count(root: Path | str, *, conversation_id: str | None=None, turn_key: str | None=None, transcript_path: Path | str | None=None, allow_native_lookup: bool=False) -> int:
		cid = str(conversation_id or '').strip()
		turns_dir, latest = TurnCompactionAdapter.__resolve_turns_and_latest(root, cid, turn_key)
		tx_p = TurnCompactionAdapter.__resolve_live_transcript(transcript_path, latest, cid, allow_native_lookup=allow_native_lookup)
		has_live, live_boundary, live_count = TurnCompactionAdapter.__scan_live_transcript(tx_p)
		if isinstance(latest, Mapping) and 'open' != str(latest.get('status') or '').strip():
			latest_start = latest.get('native_start_step')
			r = live_count if has_live and int is type(latest_start) and None is not live_boundary and latest_start < live_boundary else 0
		else:
			state_count = TurnCompactionAdapter.__count_open_state(turns_dir, latest, turn_key)
			r = max(state_count, live_count) if has_live else max(state_count, TurnCompactionAdapter.__scan_trace_index(turns_dir, cid, latest))
		return r
