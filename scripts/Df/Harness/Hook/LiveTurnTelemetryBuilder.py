# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import hashlib
import json
import os
import re
# 2026-12-31
# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
# https://github.com/dmitry-ai/harness/issues/1534
class LiveTurnTelemetryBuilder:
	LAND_TAIL_BYTES = 65536
	MAX_LINE_CHARS = 220
	SIDECAR_SUFFIX = '-status-facts.json'
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__SKIP_DENY_GATES = frozenset({'FILE-3-JOURNAL-GATE', 'REVIEWER-ISOLATION-GATE', 'STALL-CIRCUIT-GATE'})
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.format_status_facts()`
	@staticmethod
	def __friction_parts(snapshot: Mapping[str, Any]) -> list[str]:
		parts: list[str] = []
		if snapshot.get('emergency_active'):
			parts.append('emergency=ACTIVE(𝗘)')
		if 2 <= int(snapshot.get('arch_round') or 0):
			parts.append(f"arch_round=R{int(snapshot['arch_round'])}(blockers={int(snapshot.get('prev_blockers') or 0)})")
		if 2 <= int(snapshot.get('land_try') or 0) or snapshot.get('last_land_stage'):
			parts.append(f"land_try={int(snapshot.get('land_try') or 0)}(stage={snapshot.get('last_land_stage') or 'unknown'})")
		if snapshot.get('queue_waiting'):
			parts.append('queue=waiting')
		if 2 <= int(snapshot.get('prep_try') or 0):
			parts.append(f"prep_try={int(snapshot['prep_try'])}({snapshot.get('last_failed_gate') or 'gate'})")
		return parts
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_queue_waiting()`
	@classmethod
	def __has_queued_ticket(cls, t_dir: Path, budget: int) -> tuple[bool, int]:
		found, seen = (False, 0)
		for fp in sorted(t_dir.glob('*.json'), reverse=True):
			if fp.name.startswith('.'):
				continue
			seen += 1
			if 'queued' == str(cls.__read_json(fp).get('status') or '').strip().lower():
				found = True
				break
			if budget <= seen:
				break
		return (found, seen)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.__list_worktrees()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__load_arch_index_if_match()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_json()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_jsonl_tail()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_queue_waiting()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.write_status_facts_sidecar()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __list_worktrees(cls, data_dir: Path) -> tuple[str, ...]:
		wt_dir = data_dir / 'worktrees'
		r: tuple[str, ...] = ()
		if wt_dir.is_dir() and (not cls.__is_link(wt_dir)):
			try:
				r = tuple(sorted((p.name for p in wt_dir.iterdir() if p.is_dir() and (not p.name.startswith('.'))))[:16])
			except OSError:
				r = ()
		return r
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_arch_metrics()`
	@classmethod
	def __load_arch_index_if_match(cls, path: Path, cid_low: str) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if cid_low and path.is_file() and (not cls.__is_link(path)):
			try:
				raw = path.read_bytes()
				if cid_low.encode('utf-8') in raw.lower():
					parsed = json.loads(raw.decode('utf-8'))
					if isinstance(parsed, dict):
						r = parsed
			except (OSError, UnicodeDecodeError, ValueError):
				r = {}
		return r
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_turn_metrics()`
	@staticmethod
	def __parse_elapsed_hm(raw_ts: Any, now_ts: float) -> str:
		r = ''
		if isinstance(raw_ts, str) and raw_ts.strip():
			try:
				started = datetime.fromisoformat(raw_ts.strip().replace('Z', '+00:00')).timestamp()
				mins = max(0, int((now_ts - started) // 60))
				r = f'{mins // 60:02d}ч{mins % 60:02d}м'
			except ValueError:
				r = ''
		return r
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __read_arch_metrics(cls, data_dir: Path, cid_low: str) -> tuple[int, int]:
		doc = cls.__load_arch_index_if_match(data_dir / 'arch-reviews/index.json', cid_low)
		ledgers = doc.get('convergence_ledgers') if isinstance(doc.get('convergence_ledgers'), dict) else {}
		best_round, best_blockers = (0, 0)
		for entry in ledgers.values():
			if not isinstance(entry, dict) or 'OPEN' == str(entry.get('state') or 'OPEN'):
				continue
			if str(entry.get('last_parent_id') or '').strip().lower() != cid_low:
				continue
			raw_rnd = entry.get('total_rounds')
			rnd = int(raw_rnd) if isinstance(raw_rnd, int) and (not isinstance(raw_rnd, bool)) and 0 < raw_rnd else 0
			if rnd > best_round:
				sigs = entry.get('last_signatures')
				best_round, best_blockers = (rnd, len(sigs) if isinstance(sigs, list) else 0)
		return (best_round, best_blockers)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __read_denials_and_stall(cls, turns_dir: Path, safe_tk: str) -> tuple[int, int]:
		stall = cls.__read_json(turns_dir / f'{safe_tk}-stall.json') if safe_tk else {}
		stall_streak = int(stall.get('consecutive_denials') or 0) if isinstance(stall.get('consecutive_denials'), int) else 0
		unres = cls.__read_json(turns_dir / f'{safe_tk}-unresolved-actions.json') if safe_tk else {}
		entries = unres.get('entries') if isinstance(unres.get('entries'), dict) else {}
		denials = sum((1 for it in entries.values() if isinstance(it, dict) and (not it.get('resolved')) and str(it.get('gate_name') or '') not in cls.__SKIP_DENY_GATES))
		return (denials, max(0, stall_streak))
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __read_emergency_active(cls, turns_dir: Path, cid_low: str) -> bool:
		safe_cid = cls.__safe_key(cid_low) if cid_low else ''
		doc = cls.__read_json(turns_dir / f'{safe_cid}-emergency.json') if safe_cid else {}
		return 'active' == str(doc.get('status') or '').strip().lower()
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.__has_queued_ticket()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_denials_and_stall()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_emergency_active()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_turn_metrics()`
	@classmethod
	def __read_json(cls, path: Path) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if path.is_file() and (not cls.__is_link(path)):
			try:
				parsed = json.loads(path.read_bytes().decode('utf-8'))
				if isinstance(parsed, dict):
					r = parsed
			except (OSError, UnicodeDecodeError, ValueError):
				r = {}
		return r
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_land_metrics()`
	@classmethod
	def __read_jsonl_tail(cls, path: Path) -> list[dict[str, Any]]:
		rows: list[dict[str, Any]] = []
		if path.is_file() and (not cls.__is_link(path)):
			try:
				with path.open('rb') as fh:
					fh.seek(0, os.SEEK_END)
					start = max(0, fh.tell() - cls.LAND_TAIL_BYTES)
					fh.seek(start)
					chunks = fh.read().split(b'\n')
				for raw in chunks[1:] if 0 < start and chunks else chunks:
					if raw.strip():
						try:
							obj = json.loads(raw.decode('utf-8'))
							if isinstance(obj, dict):
								rows.append(obj)
						except (UnicodeDecodeError, ValueError):
							continue
			except OSError:
				rows = []
		return rows
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __read_land_metrics(cls, data_dir: Path, turn_key: str) -> tuple[int, str | None]:
		failed, last_stage = (0, None)
		if turn_key:
			for row in cls.__read_jsonl_tail(data_dir / 'land-attempts/land-attempts.jsonl'):
				if str(row.get('turn_key') or '').strip() != turn_key:
					continue
				if bool(row.get('valid')):
					failed, last_stage = (0, None)
				else:
					failed += 1
					st = str(row.get('stage') or '').strip()
					last_stage = st or last_stage or 'tests'
		return (failed + 1 if 0 < failed else 0, last_stage)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __read_queue_waiting(cls, data_dir: Path) -> bool:
		leases_dir = data_dir / 'repo-leases'
		r, budget = (False, 64)
		if leases_dir.is_dir() and (not cls.__is_link(leases_dir)):
			try:
				for t_dir in sorted(leases_dir.glob('*-tickets')):
					if t_dir.is_dir() and (not cls.__is_link(t_dir)):
						found, used = cls.__has_queued_ticket(t_dir, budget)
						budget -= used
						if found or 0 >= budget:
							r = found
							break
			except OSError:
				r = False
		return r
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __read_turn_metrics(cls, turns_dir: Path, turn_key: str, now_ts: float) -> tuple[int, str | None, str]:
		doc = cls.__read_json(turns_dir / f'{turn_key}.json') if turn_key else {}
		raw_prep = doc.get('prepare_attempts')
		prep_try = int(raw_prep) if isinstance(raw_prep, int) and (not isinstance(raw_prep, bool)) and 0 < raw_prep else 0
		last_gate = str(doc.get('last_failed_prepare_gate') or '').strip() or None
		if None is last_gate and isinstance((rc := doc.get('readiness_check')), dict) and False is rc.get('verified'):
			last_gate = str(rc.get('gate_id') or '').strip() or None
		elapsed = cls.__parse_elapsed_hm(doc.get('created_at') or doc.get('started_at'), now_ts)
		return (prep_try, last_gate, elapsed)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.format_status_facts()`
	@staticmethod
	def __runtime_parts(snapshot: Mapping[str, Any]) -> list[str]:
		parts: list[str] = []
		if 0 < int(snapshot.get('recent_denials') or 0):
			parts.append(f"denials={int(snapshot['recent_denials'])}")
		if 2 <= int(snapshot.get('stall_streak') or 0):
			parts.append(f"stall={int(snapshot['stall_streak'])}")
		if snapshot.get('active_bg_tasks'):
			parts.append(f"bg={','.join(snapshot['active_bg_tasks'][:3])}")
		if snapshot.get('active_subagents'):
			parts.append(f"sub={','.join(snapshot['active_subagents'][:3])}")
		if snapshot.get('elapsed_hm'):
			parts.append(f"elapsed={snapshot['elapsed_hm']}")
		return parts
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_emergency_active()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.sidecar_path()`
	@classmethod
	def __safe_key(cls, raw: str) -> str:
		return cls.__SAFE_KEY_RE.sub('_', str(raw or '').strip()).strip('_') or 'turn'
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.render_canonical_wait_line()`
	@staticmethod
	def __wait_tags(snapshot: Mapping[str, Any]) -> list[str]:
		tags: list[str] = []
		if snapshot.get('emergency_active'):
			tags.append('𝗘 ACTIVE')
		if 2 <= int(snapshot.get('arch_round') or 0):
			tags.append(f"R{int(snapshot['arch_round'])}")
		if 2 <= int(snapshot.get('land_try') or 0) or snapshot.get('last_land_stage'):
			tags.append(f"попытка {max(2, int(snapshot.get('land_try') or 2))}, сбой: {snapshot.get('last_land_stage') or 'tests'}")
		if 2 <= int(snapshot.get('prep_try') or 0):
			tags.append(f"prepare попытка {int(snapshot['prep_try'])}")
		if snapshot.get('queue_waiting'):
			tags.append('очередь worktree-land')
		return tags
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_status_facts_part()`
	# @used-by tests/221–240/222.py::T222::t1
	# @used-by tests/221–240/222.py::T222::t2
	# @used-by tests/221–240/222.py::T222::t3
	# @used-by tests/221–240/222.py::T222::t4
	# @used-by tests/221–240/222.py::T222::t6
	# @used-by tests/221–240/225.py::T225::t6
	@classmethod
	def build(cls, turns_dir: Path, turn_key: str='', conversation_id: str='', *, runtime: Mapping[str, Any] | None=None) -> dict[str, Any]:
		tdir, rt = (Path(turns_dir), runtime if isinstance(runtime, Mapping) else {})
		data_dir = tdir.parent
		tk, cid_low = (str(turn_key or '').strip(), str(conversation_id or '').strip().lower())
		safe_tk = cls.__safe_key(tk) if tk else ''
		now_raw = rt.get('now_ts')
		now_ts = float(now_raw) if isinstance(now_raw, (int, float)) else datetime.now(timezone.utc).timestamp()
		arch_round, prev_blockers = cls.__read_arch_metrics(data_dir, cid_low)
		land_try, last_land_stage = cls.__read_land_metrics(data_dir, tk)
		prep_try, last_failed_gate, elapsed_hm = cls.__read_turn_metrics(tdir, tk, now_ts)
		recent_denials, stall_streak = cls.__read_denials_and_stall(tdir, safe_tk)
		bg = tuple((str(x).strip() for x in (rt.get('active_bg_tasks') or ()) if str(x).strip()))
		subs = tuple((str(x).strip() for x in (rt.get('active_subagents') or ()) if str(x).strip()))
		return {'active_bg_tasks': bg, 'active_subagents': subs, 'active_worktrees': cls.__list_worktrees(data_dir), 'arch_round': arch_round, 'elapsed_hm': elapsed_hm, 'emergency_active': cls.__read_emergency_active(tdir, cid_low), 'land_try': land_try, 'last_failed_gate': last_failed_gate, 'last_land_stage': last_land_stage, 'prep_try': prep_try, 'prev_blockers': prev_blockers, 'queue_waiting': cls.__read_queue_waiting(data_dir), 'recent_denials': recent_denials, 'stall_streak': stall_streak}
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_status_facts_part()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.write_status_facts_sidecar()`
	# @used-by tests/221–240/222.py::T222::t1
	@classmethod
	def format_status_facts(cls, snapshot: Mapping[str, Any]) -> str:
		parts = [*cls.__friction_parts(snapshot), *cls.__runtime_parts(snapshot)] if cls.has_friction(snapshot) else []
		return f"Status Facts: {', '.join(parts)}" if parts else ''
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.format_status_facts()`
	# @used-by tests/221–240/222.py::T222::t1
	# @used-by tests/221–240/222.py::T222::t2
	@staticmethod
	def has_friction(snapshot: Mapping[str, Any]) -> bool:
		return bool(snapshot.get('emergency_active')) or bool(snapshot.get('queue_waiting')) or bool(snapshot.get('last_land_stage')) or bool(snapshot.get('active_bg_tasks')) or bool(snapshot.get('active_subagents')) or 2 <= int(snapshot.get('arch_round') or 0) or 2 <= int(snapshot.get('land_try') or 0) or 2 <= int(snapshot.get('prep_try') or 0) or 2 <= int(snapshot.get('stall_streak') or 0) or 0 < int(snapshot.get('recent_denials') or 0)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by tests/221–240/222.py::T222::t3
	@classmethod
	def render_canonical_wait_line(cls, snapshot: Mapping[str, Any], *, target: str='') -> str:
		eff_target = str(target or '').strip() or next((str(x) for seq in (snapshot.get('active_subagents') or (), snapshot.get('active_bg_tasks') or (), snapshot.get('active_worktrees') or ()) for x in seq if str(x).strip()), 'background task')
		tags = cls.__wait_tags(snapshot)
		head = f"Ожидаю {eff_target} [{'; '.join(tags)}]" if tags else f'Ожидаю {eff_target}'
		extras: list[str] = []
		if 0 < int(snapshot.get('recent_denials') or 0):
			extras.append(f"отказов хуков: {int(snapshot['recent_denials'])}")
		if snapshot.get('elapsed_hm'):
			extras.append(f"ход {snapshot['elapsed_hm']}")
		line = ' · '.join((head, *extras)) if extras else head
		return line[:cls.MAX_LINE_CHARS]
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.write_status_facts_sidecar()`
	@classmethod
	def sidecar_path(cls, turns_dir: Path, turn_key: str) -> Path:
		return Path(turns_dir) / f'{cls.__safe_key(turn_key)}{cls.SIDECAR_SUFFIX}'
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by tests/221–240/222.py::T222::t4
	@classmethod
	def write_status_facts_sidecar(cls, turns_dir: Path, turn_key: str, snapshot: Mapping[str, Any]) -> Path | None:
		r: Path | None = None
		tdir = Path(turns_dir)
		if turn_key and tdir.is_dir():
			target = cls.sidecar_path(tdir, turn_key)
			if not cls.__is_link(target):
				line = cls.format_status_facts(snapshot)
				if not line:
					target.unlink(missing_ok=True)
				else:
					import pre_invocation_oc_fast
					sha = hashlib.sha256(line.encode('utf-8')).hexdigest()
					pre_invocation_oc_fast.atomic_write_json_fast(target, {'line': line, 'schema_version': 1, 'sha256': sha})
					r = target
		return r