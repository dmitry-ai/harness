# 2026-12-05 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.lib import journal as dfh_journal
from Df.Harness.lib.hook_runtime_ops import dfh_iter_turn_state_files
import json
import re
_LEASE_SCHEMA = 1
_LEASE_STATUSES = frozenset({'active', 'consumed', 'prepared_for_delivery', 'revoked'})
_SAFE_KEY_RE = re.compile(r'^[A-Za-z0-9._-]+$')
_V2_CODE_TAILS = (('\u2c0f', '\u227b', '\u2655', '\u26ef'), ('Artifacts', '\u227b', 'Deliverables', '\u26ef'))
# @used-by :func:`dfh_load_lite_lease()`
# @used-by :func:`dfh_resolve_turn_lite_lease()`
def _is_safe_turn_key(tk: str) -> bool:
	return bool(tk) and '..' not in tk and '/' not in tk and '\\' not in tk and None is not _SAFE_KEY_RE.fullmatch(tk)
# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
# @used-by :func:`_resolve_disk_turn_state()`
def _load_disk_turn_state(turns_dir: Path, tk: str) -> tuple[bool, dict[str, Any] | None]:
	t_path = Path(turns_dir) / f'{tk}.json'
	if t_path.is_symlink():
		r: tuple[bool, dict[str, Any] | None] = (True, None)
	elif not t_path.is_file():
		r = (False, None)
	else:
		try:
			data = json.loads(t_path.read_text(encoding='utf-8'))
			r = (True, data if isinstance(data, dict) else None)
		except (OSError, ValueError):
			r = (True, None)
	return r
# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
# @used-by :func:`dfh_resolve_turn_lite_lease()`
def _policy_preset_lite_lease(st: dict[str, Any] | None, cid_low: str, tk: str, *, allow_prepared: bool, response_sha256: str | None) -> dict[str, Any] | None:
	r: dict[str, Any] | None = None
	ap = st.get('aspect_policy') if isinstance(st, dict) and isinstance(st.get('aspect_policy'), dict) else None
	owner_ok = isinstance(st, dict) and str(st.get('conversation_id') or '').strip().lower() == cid_low and (not st.get('key') or str(st.get('key')).strip() == tk)
	raw_presets = ap.get('presets') if None is not ap else None
	has_lite = owner_ok and isinstance(raw_presets, list) and any((isinstance(p, str) and 'lite' == p.strip().lower() for p in raw_presets))
	if has_lite and isinstance(st, dict) and None is not ap:
		status = str(st.get('status') or '').strip()
		prep = st.get('prepared') if isinstance(st.get('prepared'), dict) else {}
		body_sha = str(prep.get('body_sha256') or '').strip()
		prep_ok = 'prepared' != status or (allow_prepared and (None is response_sha256 or (bool(body_sha) and body_sha == response_sha256)))
		if prep_ok:
			r = {'conversation_id': cid_low, 'mode': 'lite', 'policy_sha256': str(ap.get('policy_sha256') or '').strip(), 'schema_version': _LEASE_SCHEMA, 'source': 'aspect_policy_preset', 'status': 'prepared_for_delivery' if 'prepared' == status else 'active', 'turn_key': tk}
	return r
# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
# @used-by :func:`dfh_resolve_turn_lite_lease()`
def _resolve_disk_turn_state(turns_dir: Path, cid_low: str, tk: str, *, allow_prepared: bool, require_on_disk_turn: bool) -> tuple[bool, dict[str, Any] | None]:
	exists, st = _load_disk_turn_state(turns_dir, tk)
	if not exists:
		r: tuple[bool, dict[str, Any] | None] = (not require_on_disk_turn, None)
	elif None is st:
		r = (False, None)
	else:
		st_cid = str(st.get('conversation_id') or '').strip().lower()
		allowed = ('open', 'prepared') if allow_prepared else ('open',)
		ok = ((not st_cid) or cid_low == st_cid) and str(st.get('status') or '').strip() in allowed
		r = (ok, st if ok else None)
	return r
# @used-by :func:`dfh_latest_conversation_turn()`
def _turn_rank(st: dict[str, Any], *, by_step: bool) -> tuple:
	step = st.get('native_start_step')
	step_val = step if int is type(step) else -1
	upd, cr, key = (str(st.get('updated_at') or ''), str(st.get('created_at') or ''), str(st.get('key') or ''))
	return (step_val, upd, cr, key) if by_step else (upd, cr, step_val, key)
# @used-by :func:`dfh_follow_handoff_turns_dir()`
# @used-by :func:`dfh_resolve_effective_turns_dir()`
# @used-by :func:`dfh_same_turns_root()`
def dfh_canonical_workspace_root(project_root: Path | str) -> Path:
	res = Path(project_root).resolve()
	if 3 < len(res.parents) and 'worktrees' == res.parent.name and 'data' == res.parents[1].name:
		r = res.parents[4] if 4 < len(res.parents) and '_' == res.parents[3].name else res.parents[3]
	elif 4 <= len(res.parts) and res.parts[-4:] in _V2_CODE_TAILS:
		r = res.parents[3]
	elif '\ua616' == res.name and 1 <= len(res.parents):
		r = res.parents[1] if 2 <= len(res.parents) and '_' == res.parent.name else res.parent
	else:
		r = res
	return r
# @used-by :func:`dfh_resolve_effective_turns_dir()`
def dfh_follow_handoff_turns_dir(turns_dir: Path, conversation_id: str | None) -> tuple[Path, dict[str, Any] | None]:
	cur = Path(turns_dir).resolve()
	visited = {cur}
	latest: dict[str, Any] | None = None
	while True:
		latest = dfh_latest_conversation_turn(cur, conversation_id)
		info = latest.get('handed_off_to') if isinstance(latest, dict) and 'handed_off' == latest.get('status') and isinstance(latest.get('handed_off_to'), dict) else None
		raw_target = str(info.get('project_root') or '').strip() if None is not info else ''
		if not raw_target:
			break
		target_p = Path(raw_target).resolve()
		if not target_p.is_dir():
			break
		nxt = dfh_journal.dfh_turns_dir(dfh_canonical_workspace_root(target_p)).resolve()
		if nxt in visited:
			break
		visited.add(nxt)
		cur = nxt
	return (cur, latest)
# @used-by :func:`dfh_follow_handoff_turns_dir()`
# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_05_r2_post_allow_digest_isolation_subdir_scanner_exclusion_multi_cp_and_v1_root()`
def dfh_latest_conversation_turn(turns_dir: Path, conversation_id: str | None) -> dict[str, Any] | None:
	cid_low = str(conversation_id or '').strip().lower()
	r: dict[str, Any] | None = None
	if cid_low and Path(turns_dir).is_dir():
		matches = [st for _, st in dfh_iter_turn_state_files(Path(turns_dir)) if isinstance(st, dict) and str(st.get('conversation_id') or '').strip().lower() == cid_low]
		if matches:
			all_int = all((int is type(st.get('native_start_step')) for st in matches))
			r = max(matches, key=lambda st: _turn_rank(st, by_step=all_int))
	return r
# @used-by :func:`dfh_resolve_turn_lite_lease()`
def dfh_load_lite_lease(turns_dir: Path, turn_key: str) -> dict[str, Any] | None:
	tk = str(turn_key or '').strip()
	r: dict[str, Any] | None = None
	if _is_safe_turn_key(tk):
		path = Path(turns_dir) / f'{tk}-lite-override.json'
		if path.is_file():
			try:
				data = json.loads(path.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict) and _LEASE_SCHEMA == data.get('schema_version') and data.get('status') in _LEASE_STATUSES:
				r = data
	return r
# @used-by :func:`dfh_same_turns_root()`
# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_03_lite_lease_single_newest_turn_and_handoff()`
def dfh_resolve_effective_turns_dir(project_root: Path | str, conversation_id: str | None) -> tuple[Path, dict[str, Any] | None]:
	canon = dfh_canonical_workspace_root(project_root)
	start_dir = dfh_journal.dfh_turns_dir(canon)
	return dfh_follow_handoff_turns_dir(start_dir, conversation_id)
# 2026-12-24 "Support lite preset in TurnAspectPolicy and project Aspect Policy metadata": https://github.com/dmitry-ai/harness/issues/873
# @used-by :meth:`Df.Harness.Gate.LiteOverrideStore.LiteOverrideStore.load_effective_lease()`
# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_03_lite_lease_single_newest_turn_and_handoff()`
def dfh_resolve_turn_lite_lease(turns_dir: Path, conversation_id: str | None, turn_key: str | None, *, allow_prepared: bool=False, response_sha256: str | None=None, require_on_disk_turn: bool=False) -> dict[str, Any] | None:
	cid_low = str(conversation_id or '').strip().lower()
	tk = str(turn_key or '').strip()
	r: dict[str, Any] | None = None
	if cid_low and _is_safe_turn_key(tk):
		ok, st = _resolve_disk_turn_state(Path(turns_dir), cid_low, tk, allow_prepared=allow_prepared, require_on_disk_turn=require_on_disk_turn)
		if ok:
			sidecar_p = Path(turns_dir) / f'{tk}-lite-override.json'
			if sidecar_p.exists() or sidecar_p.is_symlink():
				lease = dfh_load_lite_lease(Path(turns_dir), tk)
				if isinstance(lease, dict) and str(lease.get('conversation_id') or '').strip().lower() == cid_low and str(lease.get('turn_key') or '').strip() == tk:
					l_st = lease.get('status')
					if 'active' == l_st or (allow_prepared and 'prepared_for_delivery' == l_st and (None is response_sha256 or lease.get('prepared_response_sha256') == response_sha256)):
						r = lease
			else:
				r = _policy_preset_lite_lease(st, cid_low, tk, allow_prepared=allow_prepared, response_sha256=response_sha256)
	return r
# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_03_lite_lease_single_newest_turn_and_handoff()`
def dfh_same_turns_root(turns_dir: Path | str, project_root: Path | str, *, conversation_id: str | None=None) -> bool:
	td = Path(turns_dir).resolve()
	cands = {dfh_journal.dfh_turns_dir(Path(project_root).resolve()).resolve(), dfh_journal.dfh_turns_dir(dfh_canonical_workspace_root(project_root)).resolve()}
	if conversation_id:
		eff_dir, _ = dfh_resolve_effective_turns_dir(project_root, conversation_id)
		cands.add(eff_dir.resolve())
	return td in cands
