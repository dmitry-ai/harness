# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
# https://github.com/dmitry-ai/harness/issues/1414
INHERITED_REQUESTED_KEYS = frozenset({'effort', 'executor_model', 'generation_model', 'model'})
OPTIONAL_INHERITED_KEYS = frozenset({'dual_model', 'orchestrator_family', 'orchestrator_families'})
# 2026-11-26 "Move turn lifecycle subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/383
VOLATILE_META_KEYS = frozenset({'metadata_sources', 'observation_history', 'observed', 'requested', 'verification'})
# @used-by :func:`_history_equivalent()`
# @used-by :func:`dfh_executor_metadata_equivalent()`
def _dict_prefix_match(saved: object, live: object, *, same_values: bool) -> bool:
	r = False
	if isinstance(saved, list) and isinstance(live, list) and len(live) >= len(saved) and live[:len(saved)] == saved:
		if not same_values:
			r = True
		else:
			saved_vals = {item.get('value') for item in saved if isinstance(item, dict)}
			live_vals = {item.get('value') for item in live if isinstance(item, dict)}
			r = saved_vals == live_vals
	return r
# @used-by :func:`dfh_executor_metadata_equivalent()`
def _history_equivalent(saved_h: object, live_h: object) -> bool:
	if saved_h == live_h:
		r = True
	elif isinstance(saved_h, dict) and isinstance(live_h, dict) and set(saved_h) == set(live_h):
		r = all((_dict_prefix_match(saved_h[k], live_h[k], same_values=True) for k in saved_h))
	else:
		r = False
	return r
# @used-by :func:`_requested_equivalent()`
# @used-by :func:`dfh_executor_metadata_equivalent()`
def _project_section(saved_sec: object, live_sec: object, *, project_keys: bool) -> bool:
	if not project_keys:
		r = saved_sec == live_sec
	elif isinstance(saved_sec, dict) and isinstance(live_sec, dict):
		r = saved_sec == {k: v for k, v in live_sec.items() if k in saved_sec}
	else:
		r = saved_sec == live_sec
	return r
# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
# https://github.com/dmitry-ai/harness/issues/1414
# @used-by :func:`_requested_equivalent()`
def _classify_inherited_diff(saved_req: dict, live_view: dict) -> tuple[bool, frozenset[str], str]:
	buckets: dict[str, set[str]] = {'bad': set(), 'live': set(), 'same': set(), 'saved': set()}
	for k in set(saved_req) | set(live_view):
		buckets[_classify_key_delta(k, saved_req, live_view)].add(k)
	deg_live, deg_saved = (buckets['live'], buckets['saved'])
	ok = (not buckets['bad']) and (not (deg_live and deg_saved))
	side = 'live' if deg_live else ('saved' if deg_saved else '')
	return (ok, frozenset(deg_live or deg_saved) if ok else frozenset(), side if ok else '')
# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
# https://github.com/dmitry-ai/harness/issues/1414
# @used-by :func:`_classify_inherited_diff()`
def _classify_key_delta(k: str, saved_req: dict, live_view: dict) -> str:
	in_s, in_l = (k in saved_req, k in live_view)
	sv, lv = (saved_req.get(k), live_view.get(k))
	if in_s and in_l and sv == lv:
		r = 'same'
	elif k in OPTIONAL_INHERITED_KEYS:
		r = 'live' if (not in_l or None is lv) and None is not sv else ('saved' if (not in_s or None is sv) and None is not lv else 'bad')
	elif k in INHERITED_REQUESTED_KEYS and in_s and in_l:
		r = 'live' if None is lv and None is not sv else ('saved' if None is sv and None is not lv else 'bad')
	else:
		r = 'bad'
	return r
# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
# https://github.com/dmitry-ai/harness/issues/1414
# @used-by :func:`dfh_executor_metadata_equivalent()`
def _requested_equivalent(saved_req: object, live_req: object, *, project_keys: bool) -> tuple[bool, frozenset[str], str]:
	if _project_section(saved_req, live_req, project_keys=project_keys):
		r: tuple[bool, frozenset[str], str] = (True, frozenset(), '')
	elif isinstance(saved_req, dict) and isinstance(live_req, dict) and 'inherit' == saved_req.get('selection') == live_req.get('selection') and saved_req.get('source') == live_req.get('source'):
		live_view = {k: v for k, v in live_req.items() if k in saved_req or k in OPTIONAL_INHERITED_KEYS} if project_keys else live_req
		r = _classify_inherited_diff(saved_req, live_view)
	else:
		r = (False, frozenset(), '')
	return r
# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
# https://github.com/dmitry-ai/harness/issues/1414
# @used-by :func:`dfh_executor_metadata_equivalent()`
def _verification_equivalent(saved_v: object, live_v: object, degraded: frozenset[str], side: str) -> bool:
	if saved_v == live_v:
		r = True
	elif degraded and side and isinstance(saved_v, dict) and isinstance(live_v, dict) and set(saved_v) == set(live_v):
		allowed = frozenset({'unverified', 'verified'})
		deg_v = live_v if 'live' == side else saved_v
		ok_extra = all((saved_v[k] == live_v[k] for k in set(saved_v) - {'effort', 'model', 'status'}))
		ok_vals = all((d.get(k) in allowed for d in (saved_v, live_v) for k in ('effort', 'model', 'status')))
		ok_keys = all((saved_v.get(k) == live_v.get(k) or (k in degraded and 'unverified' == deg_v.get(k)) for k in ('effort', 'model')))
		ok_st = all((d.get('status') == ('verified' if 'verified' == d.get('effort') == d.get('model') else 'unverified') for d in (saved_v, live_v)))
		r = ok_extra and ok_vals and ok_keys and ok_st
	else:
		r = False
	return r
# @used-by :func:`Df.Harness.lib.trace_review.dfh_verify_review_proof_core()`
# @used-by :func:`dfh_proof_semantically_equivalent()`
# @used-by tests/181–200/191.py::T191::t1
# @used-by tests/181–200/191.py::T191::t2
# @used-by tests/181–200/191.py::T191::t4
def dfh_executor_metadata_equivalent(saved: object, live: object, *, allow_legacy_generation_model: bool=False) -> bool:
	if saved == live:
		r = True
	elif not isinstance(saved, dict) or (not isinstance(live, dict)):
		r = False
	else:
		legacy = allow_legacy_generation_model and ('generation_model' not in (saved.get('observed') or {}))
		stable_keys = (set(saved) | set(live)) - VOLATILE_META_KEYS
		stable_ok = all((saved.get(k) == live.get(k) for k in stable_keys))
		obs_ok = _project_section(saved.get('observed'), live.get('observed'), project_keys=legacy)
		# 2026-12-30 "Tolerate post-compaction inherited requested degradation in proof_metadata":
		# https://github.com/dmitry-ai/harness/issues/1414
		req_ok, degraded, deg_side = _requested_equivalent(saved.get('requested'), live.get('requested'), project_keys=legacy)
		ver_ok = _verification_equivalent(saved.get('verification'), live.get('verification'), degraded, deg_side)
		src_ok = saved.get('metadata_sources') == live.get('metadata_sources') or _dict_prefix_match(saved.get('metadata_sources'), live.get('metadata_sources'), same_values=False)
		hist_ok = _history_equivalent(saved.get('observation_history'), live.get('observation_history'))
		r = stable_ok and obs_ok and req_ok and ver_ok and src_ok and hist_ok
	return r
# 2026-12-30
# "Accept derived model_verification status transition in dfh_proof_semantically_equivalent":
# https://github.com/dmitry-ai/harness/issues/1433
# @used-by :func:`dfh_proof_semantically_equivalent()`
def _model_verification_equivalent(saved: dict, live: dict) -> bool:
	in_s, in_l = ('model_verification' in saved, 'model_verification' in live)
	smv, lmv = (saved.get('model_verification'), live.get('model_verification'))
	if in_s != in_l:
		r = False
	elif smv == lmv:
		r = True
	else:
		r = _model_verification_transition_ok(smv, lmv, _verification_status(saved), _verification_status(live))
	return r
# 2026-12-30
# "Accept derived model_verification status transition in dfh_proof_semantically_equivalent":
# https://github.com/dmitry-ai/harness/issues/1433
# @used-by :func:`_model_verification_equivalent()`
def _model_verification_transition_ok(smv: object, lmv: object, s_st: str | None, l_st: str | None) -> bool:
	allowed = ('unverified', 'verified')
	if isinstance(smv, str) and isinstance(lmv, str) and ':' in smv and ':' in lmv:
		sp, ss = smv.split(':', 1)
		lp, ls = lmv.split(':', 1)
		r = (sp, lp, ss) == (s_st, l_st, ls) and s_st in allowed and l_st in allowed
	else:
		r = False
	return r
# 2026-12-30
# "Accept derived model_verification status transition in dfh_proof_semantically_equivalent":
# https://github.com/dmitry-ai/harness/issues/1433
# @used-by :func:`_model_verification_equivalent()`
def _verification_status(proof: dict) -> str | None:
	meta = proof.get('executor_metadata')
	ver = meta.get('verification') if isinstance(meta, dict) else None
	st = ver.get('status') if isinstance(ver, dict) else None
	return st if isinstance(st, str) else None
# @used-by :func:`dfh_reuse_equivalent_proof()`
# @used-by tests/181–200/191.py::T191::t3
# @used-by tests/181–200/191.py::T191::t5
def dfh_proof_semantically_equivalent(saved: object, live: object) -> bool:
	r = False
	if isinstance(saved, dict) and isinstance(live, dict):
		# 2026-12-30
		# "Accept derived model_verification status transition in dfh_proof_semantically_equivalent":
		# https://github.com/dmitry-ai/harness/issues/1433
		skip = frozenset({'executor_metadata', 'model_verification'})
		saved_rest = {k: v for k, v in saved.items() if k not in skip}
		live_rest = {k: v for k, v in live.items() if k not in skip}
		r = saved_rest == live_rest and _model_verification_equivalent(saved, live) and dfh_executor_metadata_equivalent(saved.get('executor_metadata'), live.get('executor_metadata'), allow_legacy_generation_model=True)
	return r
# @used-by :func:`Df.Harness.lib.trace_review.dfh_persist_review_proof()`
# @used-by tests/181–200/191.py::T191::t3
def dfh_reuse_equivalent_proof(target: Path, proof: dict) -> dict | None:
	r = None
	if target.is_file():
		try:
			existing = json.loads(target.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			existing = None
		if dfh_proof_semantically_equivalent(existing, proof):
			r = existing
	return r
