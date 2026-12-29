# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
from __future__ import annotations
from collections.abc import Collection, Mapping, Sequence
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import json
import os
import re
import sqlite3
import subprocess
from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Arch.WorktreePivotResetter import WorktreePivotResetter
# 2026-12-28
# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
# https://github.com/dmitry-ai/harness/issues/1143
from Df.Harness.Codec.JsonlLineCodec import JsonlLineCodec
# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
from Df.Harness.Gate.QuotaCachePolicy import QuotaCachePolicy
from Df.Harness.Receipt.WorkerRoleClassifier import WorkerRoleClassifier
from Df.Harness.lib.path_template import dfh_is_linked
from agent_tools.path_registry import project_paths
from agent_tools.research import inside
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
class PivotDivergenceSpecification:
	MAX_AUTO_PIVOTS_PER_ARTIFACT = 1
	PIVOT_BUILDER_REQUIRED = 'PIVOT_BUILDER_REQUIRED'
	PIVOT_ESCALATION_READY = 'PIVOT_ESCALATION_READY'
	POST_PIVOT_DRIFT_CEILING = 4
	PRE_PIVOT_DRIFT_CEILING = 5
	R2_SLOC_DELTA_MIN = 60
	R2_SLOC_RATIO_MIN = 0.35
	R3_BLOCKER_STALL_SLOC_RATIO = 0.20
	R3_SLOC_DELTA_MIN = 90
	R3_SLOC_RATIO_MIN = 0.45
	STRATEGIC_PIVOT_REQUIRED = 'STRATEGIC_PIVOT_REQUIRED'
	__BLOCKING_SEVERITIES = frozenset({'critical', 'significant'})
	__SAFE_ID_RE = re.compile(r'^[A-Za-z0-9._-]+$')
	__SELECTED_ALT_RE = re.compile(r'(?i)^\s*(?:(?:[-*+]|\d+[.)])\s+)?(?:\*\*|__)?(?:(?:selected|\u0432\u044b\u0431\u0440\u0430\u043d\w*)(?:\*\*|__)?\s*[:\u2014\u2013(-]|[^:\n]{1,80}\((?!not\s+)(?:selected|\u0432\u044b\u0431\u0440\u0430\u043d\w*)\))')
	# @used-by :meth:`PivotDivergenceSpecification.evaluate()`
	@staticmethod
	def __check_r2(rounds_since_pivot: int, repeat_streak: int, active_sigs: Collection[str], prev_sigs: Collection[str], thrash_reasons: Sequence[str], sloc_delta: int, sloc_ratio: float, sel_cls: str | None, banned_cls: Collection[str]) -> list[str]:
		reasons: list[str] = []
		if 'low_novelty_resubmission' in thrash_reasons:
			reasons.append('r2_low_novelty_resubmission')
		banned_low = {str(c).strip().casefold() for c in banned_cls if str(c or '').strip()}
		if sel_cls and sel_cls.strip().casefold() in banned_low:
			reasons.append('banned_boundary_class_reused')
		if 2 == rounds_since_pivot and 1 <= repeat_streak and bool(active_sigs) and set(active_sigs) == set(prev_sigs) and PivotDivergenceSpecification.R2_SLOC_DELTA_MIN <= sloc_delta and PivotDivergenceSpecification.R2_SLOC_RATIO_MIN <= sloc_ratio:
			reasons.append('r2_full_repeat_sloc_spike')
		return reasons
	# @used-by :meth:`PivotDivergenceSpecification.evaluate()`
	@staticmethod
	def __check_r3(pivot_count: int, repeat_streak: int, regression_set: Collection[str], blocking_counts: Sequence[int], total_sloc: int, sloc_delta: int, sloc_ratio: float, pivot_target_sloc_cap: int | None) -> list[str]:
		reasons: list[str] = []
		# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
		# 2026-12-29
		# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
		# https://github.com/dmitry-ai/harness/issues/1214
		strict_conv = (not regression_set) and 3 <= len(blocking_counts) and blocking_counts[-3] > blocking_counts[-2] > blocking_counts[-1]
		if 2 <= repeat_streak and (not strict_conv):
			reasons.append('r3_repeat_streak')
		if bool(regression_set) and 2 <= len(blocking_counts) and blocking_counts[-1] >= blocking_counts[-2]:
			reasons.append('r3_regression_non_decreasing')
		post_cap = 1 <= pivot_count and None is not pivot_target_sloc_cap and total_sloc > pivot_target_sloc_cap
		pre_inf = 0 == pivot_count and (not strict_conv) and PivotDivergenceSpecification.R3_SLOC_DELTA_MIN <= sloc_delta and PivotDivergenceSpecification.R3_SLOC_RATIO_MIN <= sloc_ratio
		if post_cap or pre_inf:
			reasons.append('r3_cegis_sloc_inflation')
		if 3 <= len(blocking_counts) and blocking_counts[-1] >= blocking_counts[-2] >= blocking_counts[-3] > 0 and (1 <= repeat_streak or PivotDivergenceSpecification.R3_BLOCKER_STALL_SLOC_RATIO < sloc_ratio):
			reasons.append('r3_non_decreasing_blockers_with_stall')
		return reasons
	# @used-by :meth:`PivotDivergenceSpecification.__resolve_builder_record()`
	@staticmethod
	def __find_context_pointer(roots: Sequence[Path], builder_id: str) -> tuple[dict[str, Any] | None, Path | None]:
		r: tuple[dict[str, Any] | None, Path | None] = (None, None)
		if PivotDivergenceSpecification.__SAFE_ID_RE.match(builder_id):
			names = tuple(dict.fromkeys((f'{builder_id.lower()}-active-context.json', f'{builder_id}-active-context.json')))
			cands = [(project_paths(rt, exact_root=True).data_dir / 'turns', nm) for rt in dict.fromkeys(roots) for nm in names]
			for tdir, nm in cands:
				try:
					fp = inside(tdir, nm)
					if (not dfh_is_linked(fp)) and fp.is_file() and isinstance(parsed := json.loads(fp.read_text(encoding='utf-8')), dict):
						r = (parsed, fp)
						break
				except (OSError, ValueError):
					continue
		return r
	# @used-by :meth:`PivotDivergenceSpecification.__query_ag_builder()`
	# @used-by :meth:`PivotDivergenceSpecification.__query_oc_builder()`
	# @used-by :meth:`PivotDivergenceSpecification.__read_codex_meta_line()`
	# @used-by :meth:`PivotDivergenceSpecification.__resolve_builder_record()`
	# @used-by :meth:`PivotDivergenceSpecification.verify_pivot_builder()`
	@staticmethod
	def __parse_timestamp(raw: Any) -> datetime | None:
		r: datetime | None = None
		if isinstance(raw, (int, float)) and (not isinstance(raw, bool)) and 0 < raw:
			secs = float(raw) / 1000.0 if 1e11 < raw else float(raw)
			r = datetime.fromtimestamp(secs, tz=timezone.utc)
		elif isinstance(raw, str) and raw.strip():
			try:
				dt = datetime.fromisoformat(raw.strip().replace('Z', '+00:00'))
				r = dt if None is not dt.tzinfo else dt.replace(tzinfo=timezone.utc)
			except ValueError:
				r = None
		return r
	# @used-by :meth:`PivotDivergenceSpecification.__resolve_builder_record()`
	@staticmethod
	def __query_ag_builder(be_dir: Path | None, builder_id: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		db_p = (be_dir / 'conversation_summaries.db') if None is not be_dir else None
		if None is not db_p and (not dfh_is_linked(db_p)) and db_p.is_file():
			try:
				with closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.5)) as conn:
					conn.row_factory = sqlite3.Row
					row = conn.execute('SELECT * FROM conversation_summaries WHERE LOWER(conversation_id)=LOWER(?) LIMIT 1', (builder_id,)).fetchone()
				if None is not row:
					d = dict(row)
					ts = PivotDivergenceSpecification.__parse_timestamp(d.get('updated_at') or d.get('created_at') or d.get('last_modified_time')) or datetime.fromtimestamp(db_p.stat().st_mtime, tz=timezone.utc)
					r = {'agent': str(d.get('agent_name') or '').strip(), 'parent_id': str(d.get('parent_conversation_id') or '').strip(), 'platform': 'antigravity', 'timestamp': ts}
			except (OSError, sqlite3.Error):
				r = None
		return r
	# @used-by :meth:`PivotDivergenceSpecification.__resolve_builder_record()`
	@staticmethod
	def __query_codex_builder(codex_home: Path | None, builder_id: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		sess_dir = (codex_home / 'sessions') if None is not codex_home else None
		if None is not sess_dir and sess_dir.is_dir() and PivotDivergenceSpecification.__SAFE_ID_RE.match(builder_id):
			for fp in sorted(sess_dir.rglob(f'*{builder_id}.jsonl'), reverse=True):
				if dfh_is_linked(fp) or (not fp.is_file()):
					continue
				rec = PivotDivergenceSpecification.__read_codex_meta_line(fp, builder_id)
				if None is not rec:
					r = rec
					break
		return r
	# @used-by :meth:`PivotDivergenceSpecification.__query_codex_builder()`
	# @used-by tests/101–120/102.py::T102::t8
	@staticmethod
	def __read_codex_meta_line(fp: Path, builder_id: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		try:
			# 2026-12-28
			# "Migrate telemetry and archive JSONL readers to JsonlLineCodec":
			# https://github.com/dmitry-ai/harness/issues/1143
			first = JsonlLineCodec.read_first_line(fp)
			row = json.loads(first) if first.strip() else None
		except (OSError, ValueError):
			row = None
		meta = row.get('payload') if isinstance(row, Mapping) and 'session_meta' == row.get('type') and isinstance(row.get('payload'), Mapping) else None
		if isinstance(meta, Mapping) and str(meta.get('id') or '').strip().lower() == builder_id.lower():
			sp = ((meta.get('source') or {}).get('subagent') or {}).get('thread_spawn') or {}
			ag = str(sp.get('agent_role') or sp.get('agent_nickname') or sp.get('agent_path') or '').strip()
			ts = PivotDivergenceSpecification.__parse_timestamp(meta.get('timestamp')) or datetime.fromtimestamp(fp.stat().st_mtime, tz=timezone.utc)
			r = {'agent': ag, 'parent_id': str(sp.get('parent_thread_id') or '').strip(), 'platform': 'codex', 'timestamp': ts}
		return r
	# @used-by :meth:`PivotDivergenceSpecification.__resolve_builder_record()`
	@staticmethod
	def __query_oc_builder(db_p: Path | None, builder_id: str) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if None is not db_p and (not dfh_is_linked(db_p)) and db_p.is_file():
			try:
				with closing(sqlite3.connect(db_p.resolve().as_uri() + '?mode=ro', uri=True, timeout=0.5)) as conn:
					conn.row_factory = sqlite3.Row
					row = conn.execute('SELECT * FROM session_v2 WHERE LOWER(id)=LOWER(?) LIMIT 1', (builder_id,)).fetchone()
				if None is not row:
					d = dict(row)
					ts = PivotDivergenceSpecification.__parse_timestamp(d.get('time_updated') or d.get('time_created')) or datetime.fromtimestamp(db_p.stat().st_mtime, tz=timezone.utc)
					r = {'agent': str(d.get('agent') or '').strip(), 'parent_id': str(d.get('parent_id') or '').strip(), 'platform': 'opencode', 'timestamp': ts}
			except (OSError, sqlite3.Error):
				r = None
		return r
	# @used-by :meth:`PivotDivergenceSpecification.__resolve_builder_record()`
	@staticmethod
	def __resolve_backend_dirs(ctx: Mapping[str, Any] | None, nc: Mapping[str, Any]) -> tuple[Path | None, Path | None, Path | None]:
		db_raw = str((ctx or {}).get('db_path') or nc.get('db_path') or '').strip()
		be_raw = str((ctx or {}).get('backend') or nc.get('backend') or '').strip()
		tx_raw = str(nc.get('transcript_path') or '').strip()
		ag_be = Path(be_raw) if be_raw and (Path(be_raw) / 'conversation_summaries.db').is_file() else (next((anc for anc in Path(tx_raw).resolve().parents[:6] if (anc / 'conversation_summaries.db').is_file()), None) if tx_raw else None)
		cx_home = Path(be_raw) if be_raw and (Path(be_raw) / 'sessions').is_dir() else (Path(os.environ['CODEX_HOME']) if os.environ.get('CODEX_HOME') and (Path(os.environ['CODEX_HOME']) / 'sessions').is_dir() else None)
		return (Path(db_raw) if db_raw else None, ag_be, cx_home)
	# @used-by :meth:`PivotDivergenceSpecification.verify_pivot_builder()`
	@staticmethod
	def __resolve_builder_record(roots: Sequence[Path], builder_id: str, native_ctx: Mapping[str, Any] | None) -> dict[str, Any] | None:
		ctx, fp = PivotDivergenceSpecification.__find_context_pointer(roots, builder_id)
		nc = native_ctx if isinstance(native_ctx, Mapping) else {}
		oc_db, ag_be, cx_home = PivotDivergenceSpecification.__resolve_backend_dirs(ctx, nc)
		rec = PivotDivergenceSpecification.__query_oc_builder(oc_db, builder_id) or PivotDivergenceSpecification.__query_ag_builder(ag_be, builder_id) or PivotDivergenceSpecification.__query_codex_builder(cx_home, builder_id)
		if None is rec and isinstance(ctx, Mapping) and None is not fp and str(ctx.get('agent_name') or ctx.get('agent') or '').strip():
			ts = PivotDivergenceSpecification.__parse_timestamp(ctx.get('recorded_at') or ctx.get('updated_at')) or datetime.fromtimestamp(fp.stat().st_mtime, tz=timezone.utc)
			rec = {'agent': str(ctx.get('agent_name') or ctx.get('agent') or '').strip(), 'parent_id': str(ctx.get('parent_id') or '').strip(), 'platform': str(ctx.get('platform') or nc.get('platform') or '').strip().lower(), 'timestamp': ts}
		return rec
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`PivotDivergenceSpecification.apply_needs_changes_divergence()`
	@staticmethod
	def __sloc_metric(entry: Mapping[str, Any], ast_man: Mapping[str, Any] | None, tot_sloc: int, rsp: int) -> tuple[int, str, int]:
		has_diff = isinstance(ast_man, Mapping) and any((isinstance(v, Mapping) and 'diff_sloc' in v for v in ast_man.values()))
		metric_sloc, metric_kind = (PivotDivergenceSpecification.diff_executable_sloc(ast_man), 'diff') if has_diff else (tot_sloc, 'total')
		raw_base = entry.get('pivot_base_sloc')
		missing = (None is raw_base) if 'diff' == metric_kind else (not raw_base)
		reset = 1 == rsp or missing or str(entry.get('pivot_base_sloc_kind') or 'total') != metric_kind
		return (metric_sloc, metric_kind, metric_sloc if reset else int(raw_base or 0))
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__commit_needs_changes_state()`
	# @used-by tests/21–40/31.py::T31::t4
	# @used-by tests/21–40/31.py::T31::t8
	@staticmethod
	def apply_needs_changes_divergence(entry: dict[str, Any], pkg: Mapping[str, Any], m: Mapping[str, Any], eff_findings: Sequence[Mapping[str, Any]], prev_sigs: Collection[str]) -> dict[str, Any] | None:
		rsp = int(entry.get('rounds_since_pivot') or 0) + 1
		piv_cnt = int(entry.get('pivot_count') or 0)
		# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
		ast_man = pkg.get('ast_manifest')
		tot_sloc = PivotDivergenceSpecification.total_executable_sloc(ast_man)
		metric_sloc, metric_kind, base_sloc = PivotDivergenceSpecification.__sloc_metric(entry, ast_man, tot_sloc, rsp)
		open_blk = sum((1 for f in eff_findings if isinstance(f, Mapping) and 'open' == f.get('status') and f.get('severity') in PivotDivergenceSpecification.__BLOCKING_SEVERITIES))
		hist = [open_blk] if 1 == rsp else [*(int(x) for x in (entry.get('blocking_counts_history') or ())), open_blk][-12:]
		sel_cls = PivotDivergenceSpecification.selected_boundary_class(str(pkg.get('spec_text') or ''))
		div = PivotDivergenceSpecification.evaluate(rounds_since_pivot=rsp, pivot_count=piv_cnt, repeat_streak=int(m.get('repeat_streak') or 0), active_sigs=m.get('all_sigs') or (), prev_sigs=prev_sigs, regression_set=m.get('regression_set') or (), thrash_reasons=m.get('thrash_reasons') or (), blocking_counts=hist, total_sloc=tot_sloc, metric_sloc=metric_sloc, pivot_base_sloc=base_sloc, pivot_target_sloc_cap=entry.get('pivot_target_sloc_cap'), selected_boundary_class=sel_cls, banned_boundary_classes=entry.get('banned_boundary_classes') or ())
		entry.update({'rounds_since_pivot': rsp, 'pivot_base_sloc': base_sloc, 'pivot_base_sloc_kind': metric_kind, 'blocking_counts_history': hist, 'divergence': div})
		if sel_cls and (not entry.get('failed_boundary_class')):
			entry['failed_boundary_class'] = sel_cls
		repo_p = Path(pkg['target_repo']) if pkg.get('target_repo') else None
		can_pivot = WorktreeAuditPolicy.is_linked_worktree(repo_p) or 1 <= piv_cnt
		return div if div['diverged'] and can_pivot else None
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.consume_rotation_on_prepare()`
	@staticmethod
	def capture_prepare_base_sha(index: dict[str, Any], *, key: str, issue_url: str | None, kind: str, target_repo: str | None) -> None:
		if target_repo and WorktreeAuditPolicy.is_linked_worktree(Path(target_repo)):
			ledgers = index.setdefault('convergence_ledgers', {})
			entry = ledgers.setdefault(key, {'artifact_key': key, 'issue_url': issue_url, 'subject_kind': kind, 'target_repo': target_repo, 'state': 'OPEN', 'total_rounds': 0, 'effective_rounds': 0, 'max_rounds': 2, 'repeat_streak': 0, 'rotation_epoch': 0, 'rotation_pending': False, 'last_signatures': [], 'resolved_signatures': [], 'seen_artifact_hashes': [], 'clean_module_hashes': {}, 'base_approved_sha256': None, 'remediation': None, 'thrash_reasons': []})
			if isinstance(entry, dict) and (not entry.get('initial_base_commit_sha')):
				PivotDivergenceSpecification.resolve_repo_shas(entry, target_repo)
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__check_pivot_constraints()`
	@staticmethod
	def check_pivot_constraints(spec_text: str | None, ast_manifest: Mapping[str, Any] | None, *, pivot_target_sloc_cap: int | None=None, banned_boundary_classes: Sequence[str]=()) -> list[str]:
		errs: list[str] = []
		if isinstance(pivot_target_sloc_cap, int) and (not isinstance(pivot_target_sloc_cap, bool)):
			tot = PivotDivergenceSpecification.total_executable_sloc(ast_manifest)
			if tot > pivot_target_sloc_cap:
				errs.append(f'PIVOT_SLOC_CAP_EXCEEDED: total executable SLOC ({tot}) exceeds post-pivot target_sloc_cap ({pivot_target_sloc_cap})')
		if banned_boundary_classes:
			sel_cls = PivotDivergenceSpecification.selected_boundary_class(spec_text)
			banned = {str(c).strip().casefold() for c in banned_boundary_classes if str(c or '').strip()}
			if sel_cls and sel_cls.strip().casefold() in banned:
				errs.append(f'BANNED_BOUNDARY_CLASS_REUSED: selected boundary_class {sel_cls!r} is banned after strategic pivot')
		return errs
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`PivotDivergenceSpecification.__sloc_metric()`
	# @used-by tests/21–40/31.py::T31::t3
	@staticmethod
	def diff_executable_sloc(ast_manifest: Mapping[str, Any] | None) -> int:
		if not isinstance(ast_manifest, Mapping):
			r = 0
		else:
			entries = [v for v in ast_manifest.values() if isinstance(v, Mapping)]
			has_diff = any(('diff_sloc' in v for v in entries))
			r = sum((int(v['diff_sloc']) if 'diff_sloc' in v else int(v.get('file_sloc') or 0) for v in entries)) if has_diff else PivotDivergenceSpecification.total_executable_sloc(ast_manifest)
		return r
	# 2026-12-26 "Normalize Lyapunov SLOC divergence metric by diff and guard strict convergence": https://github.com/dmitry-ai/harness/issues/975
	# @used-by :meth:`PivotDivergenceSpecification.apply_needs_changes_divergence()`
	# @used-by tests/21–40/31.py::T31::t12
	# @used-by tests/21–40/31.py::T31::t4
	# @used-by tests/21–40/31.py::T31::t5
	@staticmethod
	def evaluate(*, rounds_since_pivot: int, pivot_count: int, repeat_streak: int, active_sigs: Collection[str], prev_sigs: Collection[str], regression_set: Collection[str], thrash_reasons: Sequence[str], blocking_counts: Sequence[int], total_sloc: int, pivot_base_sloc: int, metric_sloc: int | None=None, pivot_target_sloc_cap: int | None=None, selected_boundary_class: str | None=None, banned_boundary_classes: Collection[str]=()) -> dict[str, Any]:
		eff_metric = int(total_sloc if None is metric_sloc else metric_sloc)
		sloc_delta = max(0, eff_metric - int(pivot_base_sloc))
		sloc_ratio = (sloc_delta / int(pivot_base_sloc)) if 0 < int(pivot_base_sloc) else (float(sloc_delta) if None is not metric_sloc and 0 < sloc_delta else 0.0)
		reasons: list[str] = []
		if 2 <= rounds_since_pivot:
			reasons.extend(PivotDivergenceSpecification.__check_r2(rounds_since_pivot, repeat_streak, active_sigs, prev_sigs, thrash_reasons, sloc_delta, sloc_ratio, selected_boundary_class, banned_boundary_classes))
		if 3 <= rounds_since_pivot:
			reasons.extend(PivotDivergenceSpecification.__check_r3(pivot_count, repeat_streak, regression_set, blocking_counts, total_sloc, sloc_delta, sloc_ratio, pivot_target_sloc_cap))
		ceil = PivotDivergenceSpecification.POST_PIVOT_DRIFT_CEILING if 1 <= pivot_count else PivotDivergenceSpecification.PRE_PIVOT_DRIFT_CEILING
		if ceil <= rounds_since_pivot:
			reasons.append('slow_drift_ceiling')
		return {'diverged': bool(reasons), 'reasons': list(dict.fromkeys(reasons)), 'sloc_delta': sloc_delta, 'sloc_ratio': round(sloc_ratio, 4)}
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__evaluate_entry_prepare()`
	@staticmethod
	def evaluate_prepare_state(entry: Mapping[str, Any], *, store_root: Path | None, sess_root: Path | None, pivot_builder_id: str | None, parent_id: str | None, native_ctx: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		st, pivs = (str(entry.get('state') or ''), native_ctx.get('pivots') if isinstance(native_ctx, Mapping) else None)
		# 2026-12-29
		# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
		# https://github.com/dmitry-ai/harness/issues/1214
		if PivotDivergenceSpecification.is_strict_conv_repeat_only(entry, pivots=pivs):
			r: dict[str, Any] | None = {'allowed': True, 'reason': None, 'state': 'CONVERGING', 'unblock': 'strict_conv_repeat_cleared'}
		elif PivotDivergenceSpecification.STRATEGIC_PIVOT_REQUIRED == st:
			r = {'allowed': False, 'reason': 'STRATEGIC_PIVOT_REQUIRED: run harness.py arch-prepare-pivot, invoke sterile arch-strategist, and commit via harness.py arch-record-pivot before re-running arch-prepare.', 'state': st, 'unblock': None}
		elif PivotDivergenceSpecification.PIVOT_ESCALATION_READY == st:
			r = {'allowed': False, 'reason': 'PIVOT_ESCALATION_READY: automatic pivot budget exhausted or TRUE_NORM_CONFLICT recorded; finish sibling tasks and escalate to the user.', 'state': st, 'unblock': None}
		elif PivotDivergenceSpecification.PIVOT_BUILDER_REQUIRED == st:
			err = PivotDivergenceSpecification.verify_pivot_builder(store_root, entry, builder_id=pivot_builder_id, parent_id=parent_id, sess_root=sess_root, native_ctx=native_ctx)
			r = {'allowed': None is err, 'reason': err, 'state': st, 'unblock': 'pivot_builder_verified' if None is err else None}
		else:
			r = None
		return r
	# 2026-12-29
	# "Guard r3_repeat_streak against strict blocker convergence in PivotDivergenceSpecification":
	# https://github.com/dmitry-ai/harness/issues/1214
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__escalation_trigger()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__scan_pivot_index()`
	# @used-by :meth:`PivotDivergenceSpecification.evaluate_prepare_state()`
	@staticmethod
	def is_strict_conv_repeat_only(entry: Mapping[str, Any], *, pivots: Mapping[str, Any] | None=None) -> bool:
		st, rem, div, aid = (str(entry.get('state') or ''), entry.get('remediation'), entry.get('divergence'), str(entry.get('active_pivot_id') or '').strip())
		led, piv = (rem.get('anti_repeat_ledger') if isinstance(rem, Mapping) else None, pivots.get(aid) if aid and isinstance(pivots, Mapping) else None)
		piv_ok = (not aid) or (isinstance(piv, Mapping) and 'TRUE_NORM_CONFLICT' != piv.get('pivot_kind'))
		hist, rsp, ceil = ([int(x) for x in (entry.get('blocking_counts_history') or ())], int(entry.get('rounds_since_pivot') or 0), PivotDivergenceSpecification.POST_PIVOT_DRIFT_CEILING if 1 <= int(entry.get('pivot_count') or 0) else PivotDivergenceSpecification.PRE_PIVOT_DRIFT_CEILING)
		return st in (PivotDivergenceSpecification.STRATEGIC_PIVOT_REQUIRED, PivotDivergenceSpecification.PIVOT_ESCALATION_READY) and piv_ok and isinstance(div, Mapping) and ['r3_repeat_streak'] == list(div.get('reasons') or ()) and isinstance(led, Mapping) and (not led.get('regression_signatures')) and 3 <= len(hist) and hist[-3] > hist[-2] > hist[-1] and 3 <= rsp < ceil
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.record_verdict()`
	# @used-by :meth:`PivotDivergenceSpecification.capture_prepare_base_sha()`
	@staticmethod
	def resolve_repo_shas(entry: dict[str, Any], target_repo: str | None) -> None:
		if target_repo and (Path(target_repo) / '.git').exists():
			try:
				proc = subprocess.run(['git', '--no-optional-locks', '-C', target_repo, 'rev-parse', 'HEAD'], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10, check=False, creationflags=_NO_WINDOW)
				if 0 == proc.returncode and proc.stdout.strip():
					entry['base_commit_sha'] = proc.stdout.strip()
			except (OSError, subprocess.SubprocessError):
				pass
			if (not entry.get('initial_base_commit_sha')) and WorktreeAuditPolicy.is_linked_worktree(Path(target_repo)):
				mb = WorktreePivotResetter.merge_base_sha(Path(target_repo))
				if mb:
					entry['initial_base_commit_sha'] = mb
	# @used-by :meth:`PivotDivergenceSpecification.apply_needs_changes_divergence()`
	# @used-by :meth:`PivotDivergenceSpecification.check_pivot_constraints()`
	@staticmethod
	def selected_boundary_class(spec_text: str | None) -> str | None:
		r: str | None = None
		for alt in ParadigmInvariantSpecification.extract_declared_alternatives(spec_text):
			if alt.get('boundary_class') and PivotDivergenceSpecification.__SELECTED_ALT_RE.search(str(alt.get('text') or alt.get('title') or '')):
				r = str(alt['boundary_class']).strip()
				break
		return r
	# @used-by :meth:`PivotDivergenceSpecification.apply_needs_changes_divergence()`
	# @used-by :meth:`PivotDivergenceSpecification.check_pivot_constraints()`
	# @used-by :meth:`PivotDivergenceSpecification.diff_executable_sloc()`
	@staticmethod
	def total_executable_sloc(ast_manifest: Mapping[str, Any] | None) -> int:
		return sum((int(v.get('file_sloc') or 0) for v in (ast_manifest or {}).values() if isinstance(v, Mapping))) if isinstance(ast_manifest, Mapping) else 0
	# @used-by :meth:`PivotDivergenceSpecification.evaluate_prepare_state()`
	# @used-by tests/1–20/11.py::T11::t10
	# @used-by tests/1–20/11.py::T11::t4
	# @used-by tests/1–20/11.py::T11::t5
	# @used-by tests/1–20/11.py::T11::t8
	# @used-by tests/1–20/11.py::T11::t9
	@staticmethod
	def verify_pivot_builder(store_root: Path | None, entry: Mapping[str, Any], *, builder_id: str | None, parent_id: str | None=None, sess_root: Path | None=None, native_ctx: Mapping[str, Any] | None=None) -> str | None:
		bid, pid = (str(builder_id or '').strip(), str(parent_id or '').strip())
		roots = tuple((rt for rt in (sess_root, store_root) if None is not rt))
		if not bid:
			r: str | None = 'PIVOT_BUILDER_REQUIRED: provide --pivot-builder <child_uuid> from a clean-head BUILDER subagent (self or code-worker) after pivot rollback.'
		elif pid and bid.lower() == pid.lower():
			# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
			r = QuotaCachePolicy.verify_pivot_parent_fallback(roots, pid, native_ctx, pivot_recorded_at=entry.get('pivot_recorded_at'))
		elif None is (rec := PivotDivergenceSpecification.__resolve_builder_record(roots, bid, native_ctx)):
			r = f'PIVOT_BUILDER_REQUIRED: missing native BUILDER session receipt for {bid}.'
		elif pid and ((not rec.get('parent_id')) or str(rec['parent_id']).strip().lower() != pid.lower()):
			r = f"PIVOT_BUILDER_REQUIRED: BUILDER {bid} parent ({rec.get('parent_id') or 'none'}) does not match {pid}."
		elif not WorkerRoleClassifier.is_builder_agent(rec.get('agent'), platform=str(rec.get('platform') or '')):
			r = f"PIVOT_BUILDER_REQUIRED: agent {rec.get('agent')!r} is not a writable BUILDER role (requires self or code-worker)."
		else:
			piv_dt, rec_dt = (PivotDivergenceSpecification.__parse_timestamp(entry.get('pivot_recorded_at')), rec.get('timestamp'))
			r = f'PIVOT_BUILDER_REQUIRED: BUILDER {bid} receipt predates pivot_recorded_at.' if None is not piv_dt and (None is rec_dt or rec_dt < piv_dt) else None
		return r