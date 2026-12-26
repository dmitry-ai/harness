# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Any
import hashlib
import json
import re
import tempfile
import time
# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
class QuotaCachePolicy:
	DEFAULT_EMERGENCY_5H = 0.10
	DEFAULT_EMERGENCY_WEEKLY = 0.05
	DEFAULT_TTL_SECONDS = 60.0
	SUBDIR = 'subagent-concurrency'
	__FAMILY_3P_RE = re.compile(r'(?i)(?:^|[^a-z0-9])(3p|anthropic|claude|codex|gpt|haiku|o1|o3|o4|openai|opus|sonnet)(?:$|[^a-z0-9])')
	__FAMILY_GEMINI_RE = re.compile(r'(?i)(?:^|[^a-z0-9])(carbon|flash|gemini|helium|hydrogen|neon|orchestrator|pro)(?:$|[^a-z0-9])')
	__INST_PATH_RE = re.compile(r'(?:^|[\\/])(Antigravity|OpenCode)-([A-Za-z0-9._-]+)(?:[\\/]|$)', re.I)
	__PROFILE_NUM_RE = re.compile(r'^[aA](\d+)$')
	__SAFE_ID_RE = re.compile(r'^[A-Za-z0-9._-]+$')
	__SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.__key_from_paths()`
	@staticmethod
	def __backend_from_transcript(transcript_path: str | Path | None) -> Path | None:
		p = Path(str(transcript_path)).resolve() if transcript_path else None
		return p.parents[4] if None is not p and 5 <= len(p.parents) and 'brain' == p.parents[3].name.lower() else None
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.extract_buckets()`
	# @used-by :meth:`QuotaCachePolicy.present_bucket_families()`
	@classmethod
	def __bucket_family(cls, bucket: Mapping[str, Any], group_label: str) -> str | None:
		probe = f"{bucket.get('bucketId') or ''} {group_label}".strip()
		return '3p' if cls.__FAMILY_3P_RE.search(probe) else ('gemini' if cls.__FAMILY_GEMINI_RE.search(probe) else None)
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.cache_path()`
	# @used-by :meth:`QuotaCachePolicy.pivot_breach_path()`
	# @used-by :meth:`QuotaCachePolicy.record_pivot_breach()`
	# @used-by :meth:`QuotaCachePolicy.resolve_instance_key()`
	@classmethod
	def __canon_instance_slug(cls, raw: str) -> str:
		cleaned = cls.__SAFE_KEY_RE.sub('-', str(raw or '').strip()).strip('-.')[:48]
		m = cls.__PROFILE_NUM_RE.match(cleaned)
		return f'A{m.group(1)}' if None is not m else cleaned
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`QuotaCachePolicy.__resolve_pivot_breach()`
	@classmethod
	def __find_pivot_breach(cls, turns_dirs: Sequence[Path], parent_id: str, inst_key: str, pivot_recorded_at: str | None) -> tuple[Path | None, dict[str, Any] | None, str | None, float | None]:
		r: tuple[Path | None, dict[str, Any] | None, str | None, float | None] = (None, None, None, None)
		piv_ref, pid_low = (str(pivot_recorded_at or '').strip(), str(parent_id or '').strip().lower())
		for tdir in turns_dirs if piv_ref and pid_low else ():
			fp = cls.pivot_breach_path(tdir, pid_low)
			obj = cls.read_json_dict(fp)
			rec_ts = obj.get('recorded_at')
			if (pid_low, inst_key, piv_ref) == (str(obj.get('parent_id') or '').strip().lower(), str(obj.get('instance_key') or '').strip(), str(obj.get('pivot_recorded_at') or '').strip()) and isinstance(obj.get('data'), Mapping) and isinstance(rec_ts, (int, float)) and (not isinstance(rec_ts, bool)):
				r = (fp, dict(obj['data']), str(obj.get('model_family') or '').strip() or None, float(rec_ts))
				break
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.verify_pivot_parent_fallback()`
	@classmethod
	def __find_valid_cache(cls, turns_dirs: Sequence[Path], inst_key: str, ttl_s: float, now: float) -> tuple[dict[str, Any] | None, str]:
		# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
		data, ts, saw = cls.__latest_cache_snapshot(turns_dirs, inst_key, now)
		ok = None is not data and None is not ts and ttl_s >= now - ts >= 0.0
		return (data, '') if ok else (None, f'stale or malformed quota-cache-{inst_key}.json (ttl <= {ttl_s:.0f}s or pivot breach proof required)' if saw else f'missing per-instance quota cache quota-cache-{inst_key}.json')
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.__key_from_paths()`
	@staticmethod
	def __is_default_a0_backend(norm_p: Path) -> bool:
		parts = [p.lower() for p in norm_p.parts]
		return (not norm_p.is_relative_to(Path(tempfile.gettempdir()).resolve())) and 3 <= len(parts) and ('.gemini', 'antigravity') == tuple(parts[-2:]) and 'home' != parts[-3]
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.__latest_cache_snapshot()`
	# @used-by :meth:`QuotaCachePolicy.__read_tail_model()`
	# @used-by :meth:`QuotaCachePolicy.__resolve_pivot_breach()`
	# @used-by :meth:`QuotaCachePolicy.read_json_dict()`
	# @used-by :meth:`QuotaCachePolicy.record_pivot_breach()`
	@staticmethod
	def __is_link(path: Path) -> bool:
		return path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction())
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`QuotaCachePolicy.__resolve_pivot_breach()`
	@classmethod
	def __is_recovered_by_cache(cls, turns_dirs: Sequence[Path], inst_key: str, pb_ts: float, eff_fam: str | None, pol: Mapping[str, float], now: float) -> bool:
		c_data, c_ts, _ = cls.__latest_cache_snapshot(turns_dirs, inst_key, now)
		r = False
		if None is not c_data and None is not c_ts and c_ts > pb_ts:
			rem_5h, wk_pairs = cls.extract_buckets(c_data, model_family=eff_fam)
			r = ((None is not rem_5h) or bool(wk_pairs)) and None is cls.check_emergency_floors(rem_5h, wk_pairs, pol, label='PIVOT_BUILDER')
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.extract_buckets()`
	# @used-by :meth:`QuotaCachePolicy.present_bucket_families()`
	@staticmethod
	def __iter_quota_buckets(q: Mapping[str, Any]) -> list[tuple[Mapping[str, Any], str]]:
		summary = q.get('quota_summary') if isinstance(q.get('quota_summary'), Mapping) else q
		resp = next((summary[k] for k in ('response', 'quotaSummary') if isinstance(summary.get(k), Mapping)), summary)
		out: list[tuple[Mapping[str, Any], str]] = [(b, '') for b in (resp.get('buckets') or ()) if isinstance(b, Mapping)]
		groups = resp.get('groups') if isinstance(resp.get('groups'), list) else ()
		out.extend(((b, str(g.get('displayName') or g.get('label') or '').strip()) for g in groups if isinstance(g, Mapping) for b in (g.get('buckets') or ()) if isinstance(b, Mapping)))
		return out
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.resolve_instance_key()`
	@classmethod
	def __key_from_paths(cls, backend: str | Path | None, transcript_path: str | Path | None, db_path: str | Path | None) -> str:
		eff_be = Path(str(backend)).resolve() if backend else cls.__backend_from_transcript(transcript_path)
		norm_p = eff_be if None is not eff_be else (Path(str(db_path)).resolve() if db_path else None)
		return 'default' if None is norm_p else ('A0' if None is not eff_be and cls.__is_default_a0_backend(eff_be) else f"be-{hashlib.sha256(str(norm_p).lower().encode('utf-8')).hexdigest()[:12]}")
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`QuotaCachePolicy.__find_valid_cache()`
	# @used-by :meth:`QuotaCachePolicy.__is_recovered_by_cache()`
	@classmethod
	def __latest_cache_snapshot(cls, turns_dirs: Sequence[Path], inst_key: str, now: float) -> tuple[dict[str, Any] | None, float | None, bool]:
		files = [fp for td in turns_dirs if (fp := cls.cache_path(td, inst_key)).is_file() and (not cls.__is_link(fp))]
		valid = [pair for fp in files if None is not (pair := cls.__read_cache_entry(fp, now))[1]]
		best = max(valid, key=lambda x: x[1]) if valid else None
		return (best[0], best[1], True) if None is not best else (None, None, bool(files))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.verify_pivot_parent_fallback()`
	@classmethod
	def __load_policy_defaults(cls) -> dict[str, float]:
		pol = {'quota_cache_ttl_seconds': cls.DEFAULT_TTL_SECONDS, 'self_repair_min_5h_fraction': cls.DEFAULT_EMERGENCY_5H, 'self_repair_min_weekly_fraction': cls.DEFAULT_EMERGENCY_WEEKLY}
		dp = cls.read_json_dict(Path(__file__).resolve().parents[4] / 'runtime.json').get('delegation_policy')
		if isinstance(dp, Mapping):
			pol.update({k: float(dp[k]) for k in pol if isinstance(dp.get(k), (int, float)) and (not isinstance(dp.get(k), bool))})
		return pol
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.__read_tail_model()`
	@staticmethod
	def __parse_planner_model(line: str) -> str | None:
		r: str | None = None
		if '"PLANNER_RESPONSE"' in line and '"model"' in line:
			try:
				obj = json.loads(line)
			except ValueError:
				obj = None
			if isinstance(obj, dict) and 'PLANNER_RESPONSE' == obj.get('type') and isinstance(obj.get('model'), str) and obj['model'].strip():
				r = obj['model'].strip()
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.active_pivot_recorded_at()`
	@staticmethod
	def __pivot_owner_matches(idx: Mapping[str, Any], entry: Mapping[str, Any], cid: str) -> bool:
		r, piv_id = (True, str(entry.get('active_pivot_id') or '').strip())
		pivots, pkgs = (idx.get('pivots') if isinstance(idx.get('pivots'), Mapping) else {}, idx.get('packages') if isinstance(idx.get('packages'), Mapping) else {})
		if cid and piv_id and isinstance(pivots.get(piv_id), Mapping):
			pkg = pkgs.get(str(pivots[piv_id].get('package_sha256') or ''))
			owner = str(pkg.get('parent_id') or '').strip().lower() if isinstance(pkg, Mapping) else ''
			r = (not owner) or cid.lower() == owner
		return r
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`QuotaCachePolicy.__latest_cache_snapshot()`
	@classmethod
	def __read_cache_entry(cls, fp: Path, now: float) -> tuple[dict[str, Any] | None, float | None]:
		obj = cls.read_json_dict(fp)
		ts = obj.get('fetched_at')
		return (dict(obj['data']), float(ts)) if isinstance(ts, (int, float)) and (not isinstance(ts, bool)) and now >= float(ts) and isinstance(obj.get('data'), Mapping) else (None, None)
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.__resolve_fallback_context()`
	# @used-by :meth:`QuotaCachePolicy.resolve_parent_model_family()`
	@classmethod
	def __read_tail_model(cls, t_path: Path | None, *, chunk_bytes: int=262144, max_chunks: int=8) -> str | None:
		r: str | None = None
		if None is not t_path and t_path.is_file() and (not cls.__is_link(t_path)):
			try:
				with t_path.open('rb') as fh:
					pos, carry = (t_path.stat().st_size, b'')
					for _ in range(max_chunks):
						if 0 >= pos:
							break
						take = min(chunk_bytes, pos)
						pos -= take
						fh.seek(pos)
						parts = (fh.read(take) + carry).split(b'\n')
						carry = parts.pop(0) if 0 < pos else b''
						r = next((m for raw in reversed(parts) if None is not (m := cls.__parse_planner_model(raw.decode('utf-8', errors='replace')))), None)
						if None is not r:
							break
			except OSError:
				r = None
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.verify_pivot_parent_fallback()`
	@classmethod
	def __resolve_fallback_context(cls, turns_dirs: Sequence[Path], parent_id: str, native_ctx: Mapping[str, Any] | None) -> tuple[str, str | None]:
		nc = native_ctx if isinstance(native_ctx, Mapping) else {}
		ptr = next((c for td in turns_dirs if cls.__SAFE_ID_RE.match(parent_id) and (c := cls.read_json_dict(td / f'{parent_id.lower()}-active-context.json'))), {})
		tx_raw = nc.get('transcript_path') or ptr.get('t_path')
		tx_p = Path(str(tx_raw)) if tx_raw else None
		inst_key = cls.resolve_instance_key(backend=nc.get('backend') or ptr.get('backend'), instance=nc.get('instance') or ptr.get('instance'), transcript_path=tx_p, db_path=nc.get('db_path') or ptr.get('db_path'))
		fam = cls.classify_model_family(nc.get('model') or ptr.get('model')) or cls.classify_model_family(cls.__read_tail_model(tx_p))
		return (inst_key, fam)
	# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
	# @used-by :meth:`QuotaCachePolicy.verify_pivot_parent_fallback()`
	@classmethod
	def __resolve_pivot_breach(cls, turns_dirs: Sequence[Path], parent_id: str, inst_key: str, pivot_recorded_at: str | None, fam: str | None, pol: Mapping[str, float], now: float) -> tuple[dict[str, Any] | None, str | None]:
		fp, pb_data, pb_fam, pb_ts = cls.__find_pivot_breach(turns_dirs, parent_id, inst_key, pivot_recorded_at)
		eff_fam = fam if None is not fam else pb_fam
		r: tuple[dict[str, Any] | None, str | None] = (None, None)
		if None is not pb_data and None is not pb_ts and pb_fam in (None, eff_fam):
			if cls.__is_recovered_by_cache(turns_dirs, inst_key, pb_ts, eff_fam, pol, now):
				with suppress(OSError):
					if None is not fp and (not cls.__is_link(fp)):
						fp.unlink(missing_ok=True)
			elif pol['quota_cache_ttl_seconds'] >= now - pb_ts >= 0.0:
				r = (pb_data, eff_fam)
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.verify_pivot_parent_fallback()`
	@staticmethod
	def __turns_dirs(roots: Sequence[Path]) -> list[Path]:
		return list(dict.fromkeys((Path(rt) / rel for rt in dict.fromkeys(roots) for rel in ('\ua616/data/turns', '_/\ua616/data/turns') if (Path(rt) / rel).is_dir())))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.verify_pivot_parent_fallback()`
	@classmethod
	def __verify_cached_breach(cls, cached: dict[str, Any] | None, eff_fam: str | None, inst_key: str, err: str, pol: Mapping[str, float]) -> str | None:
		if None is cached:
			r: str | None = f'PIVOT_BUILDER_REQUIRED: parent conversation cannot act as its own clean-head BUILDER ({err}).'
		elif None is eff_fam and 1 < len(cls.present_bucket_families(cached)):
			r = f'PIVOT_BUILDER_REQUIRED: parent conversation cannot act as its own clean-head BUILDER because active model family could not be verified across multi-family quota-cache-{inst_key}.json.'
		else:
			rem_5h, wk_pairs = cls.extract_buckets(cached, model_family=eff_fam)
			r = None if None is not cls.check_emergency_floors(rem_5h, wk_pairs, pol, label='PIVOT_BUILDER') else f'PIVOT_BUILDER_REQUIRED: parent conversation cannot act as its own clean-head BUILDER because quota-cache-{inst_key}.json does not prove an emergency floor breach.'
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__evaluate_quota_payload()`
	@classmethod
	def active_pivot_recorded_at(cls, turns_dir: Path | None, cid: str, workers: Sequence[Mapping[str, Any]], *, tool_name: str='invoke_subagent') -> str | None:
		r: str | None = None
		if None is not turns_dir and workers:
			from Df.Harness.Receipt.WorkerRoleClassifier import WorkerRoleClassifier
			plat = 'opencode' if 'subagent' == tool_name else 'antigravity'
			if all((WorkerRoleClassifier.is_builder_agent(str(w.get('TypeName') or w.get('subagent_type') or w.get('agent') or '').strip(), platform=plat) for w in workers)):
				idx = cls.read_json_dict(turns_dir.parent / 'arch-reviews/index.json')
				leds = idx.get('convergence_ledgers') if isinstance(idx.get('convergence_ledgers'), Mapping) else {}
				r = next((str(e['pivot_recorded_at']).strip() for e in leds.values() if isinstance(e, Mapping) and 'PIVOT_BUILDER_REQUIRED' == e.get('state') and str(e.get('pivot_recorded_at') or '').strip() and cls.__pivot_owner_matches(idx, e, cid)), None)
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__load_quota()`
	# @used-by :meth:`QuotaCachePolicy.__latest_cache_snapshot()`
	@classmethod
	def cache_path(cls, turns_dir: Path, instance_key: str) -> Path:
		return turns_dir / cls.SUBDIR / f"quota-cache-{cls.__canon_instance_slug(instance_key) or 'default'}.json"
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__evaluate_quota_payload()`
	# @used-by :meth:`QuotaCachePolicy.__is_recovered_by_cache()`
	# @used-by :meth:`QuotaCachePolicy.__verify_cached_breach()`
	@classmethod
	def check_emergency_floors(cls, rem_5h: float | None, wk_pairs: Sequence[tuple[float, float]], policy: Mapping[str, Any], *, label: str='HARNESS_SELF_REPAIR') -> str | None:
		floor_5h, floor_wk = (float(policy.get('self_repair_min_5h_fraction', cls.DEFAULT_EMERGENCY_5H)), float(policy.get('self_repair_min_weekly_fraction', cls.DEFAULT_EMERGENCY_WEEKLY)))
		rem_wk = min((p[0] for p in wk_pairs)) if wk_pairs else None
		if None is not rem_5h and floor_5h > rem_5h:
			r: str | None = f'Subagent {label} blocked: 5h quota remaining is {rem_5h * 100:.1f}% (< {floor_5h * 100:.0f}% floor).'
		elif None is not rem_wk and floor_wk > rem_wk:
			r = f'Subagent {label} blocked: weekly quota remaining is {rem_wk * 100:.1f}% (< {floor_wk * 100:.0f}% floor).'
		else:
			r = None
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.__resolve_fallback_context()`
	# @used-by :meth:`QuotaCachePolicy.is_parent_family_worker()`
	# @used-by :meth:`QuotaCachePolicy.resolve_model_family()`
	# @used-by :meth:`QuotaCachePolicy.resolve_parent_model_family()`
	# @used-by tests/1–20/11.py::T11::t7
	@classmethod
	def classify_model_family(cls, raw_model: Any) -> str | None:
		text = str(raw_model or '').strip()
		return None if (not text) or text.lower() in ('auto', 'default', 'inherit') else ('3p' if cls.__FAMILY_3P_RE.search(text) else ('gemini' if cls.__FAMILY_GEMINI_RE.search(text) else None))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__evaluate_quota_payload()`
	# @used-by :meth:`QuotaCachePolicy.__is_recovered_by_cache()`
	# @used-by :meth:`QuotaCachePolicy.__verify_cached_breach()`
	# @used-by tests/1–20/11.py::T11::t7
	@classmethod
	def extract_buckets(cls, q: Mapping[str, Any], *, model_family: str | None=None) -> tuple[float | None, list[tuple[float, float]]]:
		rem_5h, wk_pairs = (None, [])
		for b, grp_lbl in cls.__iter_quota_buckets(q):
			bfam = cls.__bucket_family(b, grp_lbl)
			if None is not model_family and None is not bfam and model_family != bfam:
				continue
			win, bid, raw_f = (str(b.get('window') or '').lower(), str(b.get('bucketId') or '').lower(), b.get('remainingFraction'))
			fval = float(raw_f) if isinstance(raw_f, (int, float)) and (not isinstance(raw_f, bool)) else None
			if ('5h' == win or '5h' in bid) and None is not fval:
				rem_5h = fval if None is rem_5h else min(rem_5h, fval)
			elif ('weekly' == win or 'weekly' in bid) and None is not fval and None is not (rts := cls.parse_iso_ts(b.get('resetTime'))):
				wk_pairs.append((fval, rts))
		return (rem_5h, wk_pairs)
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__check_quota()`
	@staticmethod
	def is_antigravity_session(p_map: Mapping[str, Any], backend: Path | None, t_path: Path | None, tool_name: str) -> bool:
		return 'subagent' != tool_name and 'opencode' != str(p_map.get('platform') or '').strip().lower() and (not (bool(p_map.get('dbPath')) and None is backend and None is t_path))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.record_pivot_breach()`
	@classmethod
	def is_parent_family_worker(cls, workers: Sequence[Mapping[str, Any]], parent_family: str | None) -> bool:
		explicit = {fam for w in workers if None is not (fam := cls.classify_model_family(w.get('Model') or w.get('model')))}
		return (not explicit) or (None is not parent_family and {parent_family} == explicit)
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__active_turn_start_ts()`
	# @used-by :meth:`QuotaCachePolicy.extract_buckets()`
	@staticmethod
	def parse_iso_ts(raw: Any) -> float | None:
		s, r = (str(raw or '').strip(), None)
		if s:
			try:
				r = datetime.fromisoformat(s.replace('Z', '+00:00')).timestamp()
			except ValueError:
				r = None
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.__find_pivot_breach()`
	# @used-by :meth:`QuotaCachePolicy.record_pivot_breach()`
	# @used-by tests/1–20/11.py::T11::t10
	# @used-by tests/1–20/11.py::T11::t9
	@classmethod
	def pivot_breach_path(cls, turns_dir: Path, parent_id: str) -> Path:
		return turns_dir / cls.SUBDIR / f"pivot-breach-{cls.__canon_instance_slug(parent_id).lower() or 'unknown'}.json"
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`QuotaCachePolicy.__verify_cached_breach()`
	@classmethod
	def present_bucket_families(cls, q: Mapping[str, Any]) -> set[str]:
		return {fam for b, lbl in cls.__iter_quota_buckets(q) if None is not (fam := cls.__bucket_family(b, lbl))}
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__active_turn_start_ts()`
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__load_policy()`
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__load_quota()`
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__update_ramp_file()`
	# @used-by :meth:`QuotaCachePolicy.__find_pivot_breach()`
	# @used-by :meth:`QuotaCachePolicy.__load_policy_defaults()`
	# @used-by :meth:`QuotaCachePolicy.__read_cache_entry()`
	# @used-by :meth:`QuotaCachePolicy.__resolve_fallback_context()`
	# @used-by :meth:`QuotaCachePolicy.active_pivot_recorded_at()`
	@classmethod
	def read_json_dict(cls, fp: Path) -> dict[str, Any]:
		r: dict[str, Any] = {}
		if fp.is_file() and (not cls.__is_link(fp)):
			try:
				raw = json.loads(fp.read_text(encoding='utf-8'))
				r = raw if isinstance(raw, dict) else {}
			except (OSError, ValueError):
				r = {}
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__evaluate_quota_payload()`
	# @used-by tests/1–20/11.py::T11::t10
	@classmethod
	def record_pivot_breach(cls, turns_dir: Path | None, parent_id: str, instance_key: str, *, pivot_recorded_at: str, parent_family: str | None, workers: Sequence[Mapping[str, Any]], data: Mapping[str, Any], now_ts: float) -> None:
		pid = str(parent_id or '').strip().lower()
		if None is not turns_dir and pid and pivot_recorded_at and cls.is_parent_family_worker(workers, parent_family):
			fp = cls.pivot_breach_path(turns_dir, pid)
			if not cls.__is_link(fp):
				doc = {'data': dict(data), 'instance_key': cls.__canon_instance_slug(instance_key) or 'default', 'model_family': parent_family, 'parent_id': pid, 'pivot_recorded_at': str(pivot_recorded_at).strip(), 'recorded_at': float(now_ts)}
				try:
					from Df.Harness.lib.storage import dfh_replace_bytes
					fp.parent.mkdir(parents=True, exist_ok=True)
					dfh_replace_bytes(fp, (json.dumps(doc, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
				except OSError:
					pass
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__check_quota()`
	# @used-by :meth:`QuotaCachePolicy.__resolve_fallback_context()`
	# @used-by tests/1–20/11.py::T11::t7
	# @used-by tests/1–20/11.py::T11::t9
	@classmethod
	def resolve_instance_key(cls, *, backend: str | Path | None=None, instance: str | None=None, transcript_path: str | Path | None=None, db_path: str | Path | None=None) -> str:
		raw_inst = cls.__canon_instance_slug(str(instance or ''))
		hit = None if raw_inst else next((m for p in (backend, transcript_path, db_path) if p and None is not (m := cls.__INST_PATH_RE.search(str(p)))), None)
		if raw_inst:
			r = raw_inst
		elif None is not hit:
			slug = cls.__canon_instance_slug(hit.group(2))
			r = f'opencode-{slug}' if 'opencode' == hit.group(1).lower() else slug
		else:
			r = cls.__key_from_paths(backend, transcript_path, db_path)
		return r
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__evaluate_quota_payload()`
	# @used-by tests/1–20/11.py::T11::t8
	@classmethod
	def resolve_model_family(cls, workers: Sequence[Mapping[str, Any]], payload: Mapping[str, Any] | None=None, *, t_path: Path | None=None) -> str | None:
		explicit = {fam for w in workers if None is not (fam := cls.classify_model_family(w.get('Model') or w.get('model')))}
		return next(iter(explicit)) if 1 == len(explicit) else (None if 1 < len(explicit) else cls.resolve_parent_model_family(payload, t_path=t_path))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Gate.SubagentConcurrencyPreToolGate.SubagentConcurrencyPreToolGate.__evaluate_quota_payload()`
	# @used-by :meth:`QuotaCachePolicy.resolve_model_family()`
	@classmethod
	def resolve_parent_model_family(cls, payload: Mapping[str, Any] | None=None, *, t_path: Path | None=None) -> str | None:
		p_map = payload if isinstance(payload, Mapping) else {}
		return cls.classify_model_family(p_map.get('model') or p_map.get('activeModel')) or cls.classify_model_family(cls.__read_tail_model(t_path))
	# 2026-12-26 "Isolate per-instance quota cache and prevent pivot-builder pacing deadlock": https://github.com/dmitry-ai/harness/issues/938
	# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.verify_pivot_builder()`
	@classmethod
	def verify_pivot_parent_fallback(cls, roots: Sequence[Path], parent_id: str, native_ctx: Mapping[str, Any] | None, *, now_ts: float | None=None, pivot_recorded_at: str | None=None) -> str | None:
		turns_dirs = cls.__turns_dirs(roots)
		inst_key, fam = cls.__resolve_fallback_context(turns_dirs, parent_id, native_ctx)
		if 'default' == inst_key:
			r: str | None = 'PIVOT_BUILDER_REQUIRED: parent conversation cannot act as its own clean-head BUILDER without verifiable instance identity for emergency quota fallback.'
		else:
			pol, now = (cls.__load_policy_defaults(), time.time() if None is now_ts else float(now_ts))
			# 2026-12-26 "Implement TurnSanitizer retirement and QuotaCachePolicy pivot-breach TTL": https://github.com/dmitry-ai/harness/issues/974
			cached, eff_fam = cls.__resolve_pivot_breach(turns_dirs, parent_id, inst_key, pivot_recorded_at, fam, pol, now)
			err = ''
			if None is cached:
				cached, err = cls.__find_valid_cache(turns_dirs, inst_key, pol['quota_cache_ttl_seconds'], now)
				eff_fam = fam
			r = cls.__verify_cached_breach(cached, eff_fam, inst_key, err, pol)
		return r
