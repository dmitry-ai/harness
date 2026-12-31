# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
import json
import os
import re
# 2026-12-31
# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
# https://github.com/dmitry-ai/harness/issues/1534
class LiveTurnTelemetryBuilder:
	LAND_TAIL_BYTES = 65536
	MAX_LINE_CHARS = 220
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	__ACTIVE_ARCH_STATES = frozenset({'CONVERGING', 'DELTA_VERIFY', 'PIVOT_BUILDER_REQUIRED', 'PIVOT_ESCALATION_READY', 'STRATEGIC_PIVOT_REQUIRED'})
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	__SKIP_DENY_GATES = frozenset({'FILE-3-JOURNAL-GATE', 'REVIEWER-ISOLATION-GATE', 'STALL-CIRCUIT-GATE'})
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	__TASK_ID_RE = re.compile(r'\btask-\d+\b', re.I)
	__UUID_RE = re.compile(r'\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b', re.I)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`LiveTurnTelemetryBuilder.__has_queued_ticket()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_arch_metrics()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_land_metrics()`
	@classmethod
	def __add_worktree_name(cls, wt_dir: Path, raw_path: Any, out: set[str]) -> None:
		txt = str(raw_path or '').strip()
		if txt and wt_dir.is_dir() and (not cls.__is_link(wt_dir)):
			try:
				cand = Path(txt).resolve()
				if cand.is_dir():
					rel = cand.relative_to(wt_dir.resolve())
					if rel.parts and (not rel.parts[0].startswith('.')):
						out.add(rel.parts[0])
			except (OSError, ValueError):
				pass
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :meth:`LiveTurnTelemetryBuilder.__pick_wait_target()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__runtime_parts()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __clean_labels(cls, items: Any) -> tuple[str, ...]:
		return tuple(dict.fromkeys((s for raw in (items or ()) if (s := str(raw or '').strip()) and (not cls.__is_internal_id(s)))))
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
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_queue_waiting()`
	@classmethod
	def __has_queued_ticket(cls, t_dir: Path, budget: int, scope: tuple[str, str], wts: set[str]) -> tuple[bool, int]:
		found, seen, wt_root = (False, 0, t_dir.parent.parent / 'worktrees')
		for fp in sorted(t_dir.glob('*.json'), reverse=True):
			if fp.name.startswith('.'):
				continue
			seen += 1
			doc = cls.__read_json(fp)
			if cls.__ticket_matches_owner(doc, scope[0], scope[1]):
				st = str(doc.get('status') or '').strip().lower()
				if st in ('queued', 'running'):
					cls.__add_worktree_name(wt_root, doc.get('worktree_path'), wts)
				if 'queued' == st:
					found = True
					break
			if budget <= seen:
				break
		return (found, seen)
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_arch_metrics()`
	@classmethod
	def __is_active_arch_ledger(cls, entry: Mapping[str, Any], cid_low: str) -> bool:
		t_repo = str(entry.get('target_repo') or '').strip()
		sigs = entry.get('last_signatures')
		return str(entry.get('state') or 'OPEN') in cls.__ACTIVE_ARCH_STATES and str(entry.get('last_parent_id') or '').strip().lower() == cid_low and isinstance(sigs, list) and bool(sigs) and ((not t_repo) or Path(t_repo).is_dir())
	# 2026-12-31
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :meth:`LiveTurnTelemetryBuilder.__clean_labels()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__pick_wait_target()`
	@classmethod
	def __is_internal_id(cls, text: str) -> bool:
		return bool(cls.__UUID_RE.search(text) or cls.__TASK_ID_RE.search(text))
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.__add_worktree_name()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__load_arch_index_if_match()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_json()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_jsonl_tail()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_queue_waiting()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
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
	# "Remove wait-line filler prefixes and internal task or UUID identifiers":
	# https://github.com/dmitry-ai/harness/issues/1583
	# @used-by :meth:`LiveTurnTelemetryBuilder.render_canonical_wait_line()`
	@classmethod
	def __pick_wait_target(cls, snapshot: Mapping[str, Any], target: str) -> str:
		cand = str(target or '').strip()
		if cand and (not cls.__is_internal_id(cand)):
			r = cand
		else:
			seqs = (cls.__clean_labels(snapshot.get('active_subagents')), cls.__clean_labels(snapshot.get('active_bg_labels')), cls.__clean_labels(snapshot.get('active_worktrees')))
			fallback = 'worktree-land' if snapshot.get('queue_waiting') or snapshot.get('land_try') else 'bg'
			r = next((x for seq in seqs for x in seq if x), fallback)
		return r
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __read_arch_metrics(cls, data_dir: Path, cid_low: str, wts: set[str]) -> tuple[int, int]:
		doc = cls.__load_arch_index_if_match(data_dir / 'arch-reviews/index.json', cid_low)
		ledgers = doc.get('convergence_ledgers') if isinstance(doc.get('convergence_ledgers'), dict) else {}
		best_round, best_blockers, wt_dir = (0, 0, data_dir / 'worktrees')
		for entry in ledgers.values():
			if not (isinstance(entry, dict) and cls.__is_active_arch_ledger(entry, cid_low)):
				continue
			cls.__add_worktree_name(wt_dir, entry.get('target_repo'), wts)
			raw_rnd = entry.get('total_rounds')
			rnd = int(raw_rnd) if isinstance(raw_rnd, int) and (not isinstance(raw_rnd, bool)) and 0 < raw_rnd else 0
			if rnd > best_round:
				best_round, best_blockers = (rnd, len(entry['last_signatures']))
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
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __read_land_metrics(cls, data_dir: Path, turn_key: str, wts: set[str]) -> tuple[int, str | None]:
		failed, last_stage, wt_dir = (0, None, data_dir / 'worktrees')
		if turn_key:
			for row in cls.__read_jsonl_tail(data_dir / 'land-attempts/land-attempts.jsonl'):
				if str(row.get('turn_key') or '').strip() != turn_key:
					continue
				for cand in (row.get('worktree'), *(row.get('worktrees') or ())):
					cls.__add_worktree_name(wt_dir, cand, wts)
				if bool(row.get('valid')):
					failed, last_stage = (0, None)
				else:
					failed += 1
					last_stage = str(row.get('stage') or '').strip() or last_stage or 'tests'
		return (failed + 1 if 0 < failed else 0, last_stage)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __read_queue_waiting(cls, data_dir: Path, scope: tuple[str, str], wts: set[str]) -> bool:
		leases_dir = data_dir / 'repo-leases'
		r, budget = (False, 64)
		if (scope[0] or scope[1]) and leases_dir.is_dir() and (not cls.__is_link(leases_dir)):
			try:
				for t_dir in sorted(leases_dir.glob('*-tickets')):
					if t_dir.is_dir() and (not cls.__is_link(t_dir)):
						found, used = cls.__has_queued_ticket(t_dir, budget, scope, wts)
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
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __read_turn_metrics(cls, turns_dir: Path, turn_key: str) -> tuple[int, str | None]:
		doc = cls.__read_json(turns_dir / f'{turn_key}.json') if turn_key else {}
		raw_prep = doc.get('prepare_attempts')
		prep_try = int(raw_prep) if isinstance(raw_prep, int) and (not isinstance(raw_prep, bool)) and 0 < raw_prep else 0
		last_gate = str(doc.get('last_failed_prepare_gate') or '').strip() or None
		if None is last_gate and isinstance((rc := doc.get('readiness_check')), dict) and False is rc.get('verified'):
			last_gate = str(rc.get('gate_id') or '').strip() or None
		return (prep_try, last_gate)
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.format_status_facts()`
	@classmethod
	def __runtime_parts(cls, snapshot: Mapping[str, Any]) -> list[str]:
		parts: list[str] = []
		if 0 < int(snapshot.get('recent_denials') or 0):
			parts.append(f"denials={int(snapshot['recent_denials'])}")
		if 2 <= int(snapshot.get('stall_streak') or 0):
			parts.append(f"stall={int(snapshot['stall_streak'])}")
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		bg_labels = cls.__clean_labels(snapshot.get('active_bg_labels'))
		if bg_labels:
			parts.append(f"bg={','.join(bg_labels[:3])}")
		elif snapshot.get('active_bg_tasks'):
			parts.append(f"bg={len(snapshot['active_bg_tasks'])}")
		subs = cls.__clean_labels(snapshot.get('active_subagents'))
		if subs:
			parts.append(f"sub={','.join(subs[:3])}")
		return parts
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :meth:`LiveTurnTelemetryBuilder.__read_emergency_active()`
	# @used-by :meth:`LiveTurnTelemetryBuilder.build()`
	@classmethod
	def __safe_key(cls, raw: str) -> str:
		return cls.__SAFE_KEY_RE.sub('_', str(raw or '').strip()).strip('_') or 'turn'
	# 2026-12-31
	# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
	# https://github.com/dmitry-ai/harness/issues/1550
	# @used-by :meth:`LiveTurnTelemetryBuilder.__has_queued_ticket()`
	@staticmethod
	def __ticket_matches_owner(doc: Mapping[str, Any], tk: str, cid_low: str) -> bool:
		t_tk = str(doc.get('turn_key') or '').strip()
		t_cid = str(doc.get('conversation_id') or '').strip().lower()
		t_acid = str(doc.get('actor_conversation_id') or '').strip().lower()
		return (bool(tk) and t_tk == tk) or (bool(cid_low) and (t_cid == cid_low or t_acid == cid_low))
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
	# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.evaluate_stop_context()`
	# @used-by tests/221–240/222.py::T222::t1
	# @used-by tests/221–240/222.py::T222::t2
	# @used-by tests/221–240/222.py::T222::t3
	# @used-by tests/221–240/222.py::T222::t6
	# @used-by tests/221–240/225.py::T225::t6
	# @used-by tests/221–240/230.py
	@classmethod
	def build(cls, turns_dir: Path, turn_key: str='', conversation_id: str='', *, runtime: Mapping[str, Any] | None=None) -> dict[str, Any]:
		tdir, rt = (Path(turns_dir), runtime if isinstance(runtime, Mapping) else {})
		data_dir = tdir.parent
		tk, cid_low = (str(turn_key or '').strip(), str(conversation_id or '').strip().lower())
		safe_tk = cls.__safe_key(tk) if tk else ''
		# 2026-12-31
		# "Add WaitYieldStatusSpecification and external-event ActiveWaitStopGuard in StopGate":
		# https://github.com/dmitry-ai/harness/issues/1550
		wts = {str(x).strip() for x in (rt.get('active_worktrees') or ()) if str(x).strip()}
		arch_round, prev_blockers = cls.__read_arch_metrics(data_dir, cid_low, wts)
		land_try, last_land_stage = cls.__read_land_metrics(data_dir, tk, wts)
		queue_waiting = cls.__read_queue_waiting(data_dir, (tk, cid_low), wts)
		prep_try, last_failed_gate = cls.__read_turn_metrics(tdir, tk)
		recent_denials, stall_streak = cls.__read_denials_and_stall(tdir, safe_tk)
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		bg_labels = cls.__clean_labels(rt.get('active_bg_labels'))
		bg = tuple((str(x).strip() for x in (rt.get('active_bg_tasks') or ()) if str(x).strip()))
		subs = cls.__clean_labels(rt.get('active_subagents'))
		return {'active_bg_labels': bg_labels, 'active_bg_tasks': bg, 'active_subagents': subs, 'active_worktrees': tuple(sorted(wts)[:16]), 'arch_round': arch_round, 'emergency_active': cls.__read_emergency_active(tdir, cid_low), 'land_try': land_try, 'last_failed_gate': last_failed_gate, 'last_land_stage': last_land_stage, 'prep_try': prep_try, 'prev_blockers': prev_blockers, 'queue_waiting': queue_waiting, 'recent_denials': recent_denials, 'stall_streak': stall_streak}
	# 2026-12-31
	# "Add pure-stdlib LiveTurnTelemetryBuilder and PreInvocation Status Facts injection":
	# https://github.com/dmitry-ai/harness/issues/1534
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_status_facts_part()`
	# @used-by tests/221–240/222.py::T222::t1
	# @used-by tests/221–240/222.py::T222::t2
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
	# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.__reject_reason()`
	# @used-by :meth:`Df.Harness.Hook.ActiveWaitStopGuard.ActiveWaitStopGuard.evaluate()`
	# @used-by tests/221–240/222.py::T222::t3
	# @used-by tests/221–240/230.py::T230::t1
	@classmethod
	def render_canonical_wait_line(cls, snapshot: Mapping[str, Any], *, target: str='') -> str:
		# 2026-12-31
		# "Remove wait-line filler prefixes and internal task or UUID identifiers":
		# https://github.com/dmitry-ai/harness/issues/1583
		eff_target = cls.__pick_wait_target(snapshot, target)
		tags = cls.__wait_tags(snapshot)
		head = f"{eff_target} [{'; '.join(tags)}]" if tags else eff_target
		line = f"{head} · отказов: {int(snapshot['recent_denials'])}" if 0 < int(snapshot.get('recent_denials') or 0) else head
		return line[:cls.MAX_LINE_CHARS]