# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from pathlib import Path
from typing import Any
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
import json
# 2026-12-23 "Enforce turns state perimeter and locked ActiveTurnPointer policy projection": https://github.com/dmitry-ai/harness/issues/847
class ActivePolicyProjection:
	DIGEST_KEY = 'aspect_policy_digest'
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	INTRINSIC_FREESTYLE_AGENTS = frozenset({'arch-strategist', 'freestyle-oracle'})
	INTRINSIC_FREESTYLE_ROLES = INTRINSIC_FREESTYLE_AGENTS | frozenset({'strategist'})
	NON_PRIMARY_ROLES = INTRINSIC_FREESTYLE_ROLES | frozenset({'arch', 'arch-auditor', 'child', 'upwork-aa'})
	RELEASING_REVIEWER_ROLES = frozenset({'arch', 'arch-auditor', 'upwork-aa'})
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`ActivePolicyProjection.resolve_analytical_owner()`
	@classmethod
	def __has_fresh_analytical_digest(cls, eff_tdir: Path, ptr: Mapping[str, Any] | None) -> bool:
		r = False
		if isinstance(ptr, Mapping) and (tk := str(ptr.get('turn_key') or '').strip()) and isinstance((dig := ptr.get(cls.DIGEST_KEY)), Mapping):
			sig = cls.__state_sig(eff_tdir / f'{tk}.json')
			if None is not sig and sig == ptr.get('state_sig') and sig == dig.get('policy_state_sig'):
				presets = {str(p).strip().lower() for p in (dig.get('presets') or ()) if str(p).strip()}
				r = 'analytical' in presets and 'emergency' not in presets and 'freestyle' not in presets
		return r
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`ActivePolicyProjection.__is_builder_child()`
	# @used-by :meth:`ActivePolicyProjection.__is_disallowed_hop()`
	@classmethod
	def __is_blocked_hop(cls, ptr: Mapping[str, Any] | None) -> bool:
		return cls.__is_releasing_reviewer_ptr(ptr) or cls.__is_intrinsic_ptr(ptr)
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`ActivePolicyProjection.__is_disallowed_hop()`
	@classmethod
	def __is_builder_child(cls, ptr: Mapping[str, Any] | None) -> bool:
		from Df.Harness.Receipt.WorkerRoleClassifier import WorkerRoleClassifier
		return cls.__is_child_ptr(ptr) and (not cls.__is_blocked_hop(ptr)) and WorkerRoleClassifier.is_builder_agent(ptr.get('agent'), platform=str(ptr.get('platform') or ''))
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`ActivePolicyProjection.__is_builder_child()`
	# @used-by :meth:`ActivePolicyProjection.__is_disallowed_hop()`
	# @used-by :meth:`ActivePolicyProjection.__is_legacy_anon_child()`
	# @used-by :meth:`ActivePolicyProjection.__walk_lineage()`
	@staticmethod
	def __is_child_ptr(ptr: Any) -> bool:
		return isinstance(ptr, Mapping) and 'child' == str(ptr.get('role') or '').strip().lower()
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`ActivePolicyProjection.__walk_lineage()`
	@classmethod
	def __is_disallowed_hop(cls, ptr: Mapping[str, Any] | None, require_builder: bool) -> bool:
		return cls.__is_blocked_hop(ptr) or (require_builder and cls.__is_child_ptr(ptr) and (not cls.__is_builder_child(ptr)))
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`ActivePolicyProjection.__is_blocked_hop()`
	# @used-by :meth:`ActivePolicyProjection.resolve_freestyle_owner()`
	@classmethod
	def __is_intrinsic_ptr(cls, ptr: Mapping[str, Any] | None) -> bool:
		return isinstance(ptr, Mapping) and (str(ptr.get('role') or '').strip().lower() in cls.INTRINSIC_FREESTYLE_ROLES or str(ptr.get('agent') or '').strip().lower() in cls.INTRINSIC_FREESTYLE_ROLES)
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`ActivePolicyProjection.resolve_issue_parent_cid()`
	@classmethod
	def __is_legacy_anon_child(cls, ptr: Mapping[str, Any] | None) -> bool:
		return cls.__is_child_ptr(ptr) and (not str(ptr.get('parent_cid') or '').strip()) and (not str(ptr.get('agent') or '').strip())
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`ActivePolicyProjection.__walk_lineage()`
	@classmethod
	def __is_non_primary_terminal(cls, ptr: Mapping[str, Any] | None, blocked: bool) -> bool:
		return (not blocked) and None is not ptr and (not cls.__is_primary_ptr(ptr))
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`ActivePolicyProjection.__is_non_primary_terminal()`
	# @used-by :meth:`ActivePolicyProjection.__sync_preset_single()`
	# @used-by :meth:`ActivePolicyProjection.resolve_issue_parent_cid()`
	# @used-by :meth:`ActivePolicyProjection.resolve_turn_pointer()`
	@classmethod
	def __is_primary_ptr(cls, ptr: Any) -> bool:
		return isinstance(ptr, dict) and str(ptr.get('role') or '').strip().lower() not in cls.NON_PRIMARY_ROLES and str(ptr.get('agent') or '').strip().lower() not in cls.NON_PRIMARY_ROLES
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`ActivePolicyProjection.__is_blocked_hop()`
	# @used-by :meth:`ActivePolicyProjection.resolve_freestyle_owner()`
	@classmethod
	def __is_releasing_reviewer_ptr(cls, ptr: Mapping[str, Any] | None) -> bool:
		return isinstance(ptr, Mapping) and (str(ptr.get('role') or '').strip().lower() in cls.RELEASING_REVIEWER_ROLES or str(ptr.get('agent') or '').strip().lower() in cls.RELEASING_REVIEWER_ROLES)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`ActivePolicyProjection.__sync_preset_single()`
	@classmethod
	def __merge_preset_digest(cls, ptr: dict[str, Any], preset_spec: tuple[str, bool], st_path: Path | None, sig: list[int] | None) -> tuple[dict[str, Any], bool]:
		preset_name, active = preset_spec
		raw = ptr.get(cls.DIGEST_KEY)
		fresh = isinstance(raw, dict) and None is not sig and sig == ptr.get('state_sig') and sig == raw.get('policy_state_sig')
		if fresh:
			dig, stamp = (dict(raw), True)
		else:
			ap = cls.__read_turn_aspect_policy(st_path)
			dig, stamp = (cls.project_digest(ap), None is not sig and None is not ap)
		presets = {str(p).strip().lower() for p in (dig.get('presets') or ()) if str(p).strip()}
		presets.add(preset_name) if active else presets.discard(preset_name)
		dig['presets'] = sorted(presets)
		if stamp:
			dig['policy_state_sig'] = sig
		return (dig, stamp)
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`ActivePolicyProjection.__merge_preset_digest()`
	@staticmethod
	def __read_turn_aspect_policy(st_path: Path | None) -> Mapping[str, Any] | None:
		r: Mapping[str, Any] | None = None
		if None is not st_path and st_path.is_file() and (not st_path.is_symlink()):
			try:
				doc = json.loads(st_path.read_text(encoding='utf-8'))
				ap = doc.get('aspect_policy') if isinstance(doc, dict) else None
				r = ap if isinstance(ap, Mapping) else {}
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`ActivePolicyProjection.project_digest()`
	@staticmethod
	def __norm_map(raw: Any) -> dict[str, list[str]]:
		out: dict[str, list[str]] = {}
		if isinstance(raw, Mapping):
			for key in sorted(raw):
				aid = str(key or '').strip()
				vals = raw[key]
				if aid and isinstance(vals, (list, tuple, set, frozenset)):
					clean = sorted({str(v).strip() for v in vals if str(v).strip()})
					if clean:
						out[aid] = clean
		return out
	# @used-by :meth:`ActivePolicyProjection.__has_fresh_analytical_digest()`
	# @used-by :meth:`ActivePolicyProjection.__sync_preset_single()`
	# @used-by :meth:`ActivePolicyProjection.read_digest()`
	# @used-by :meth:`ActivePolicyProjection.sync()`
	@staticmethod
	def __state_sig(path: Path) -> list[int] | None:
		try:
			st = path.stat()
			r: list[int] | None = [st.st_mtime_ns, st.st_size]
		except OSError:
			r = None
		return r
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`ActivePolicyProjection.sync_emergency()`
	# @used-by :meth:`ActivePolicyProjection.sync_freestyle()`
	@classmethod
	def __sync_preset(cls, turns_dir: Path | str, conversation_id: str, preset_name: str, active: bool) -> Path | None:
		tdir, cid = (Path(turns_dir).resolve(), str(conversation_id or '').strip().lower())
		r: Path | None = None
		if cid and tdir.is_dir():
			r, launcher = cls.__sync_preset_single(tdir, cid, preset_name, active)
			if None is not launcher and launcher.is_dir() and launcher != tdir:
				cls.__sync_preset_single(launcher, cid, preset_name, active)
		return r
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`ActivePolicyProjection.__sync_preset()`
	@classmethod
	def __sync_preset_single(cls, target_dir: Path, cid: str, preset_name: str, active: bool) -> tuple[Path | None, Path | None]:
		ptr = ActiveTurnPointer.read(target_dir, cid)
		written, launcher = (None, None)
		if cls.__is_primary_ptr(ptr):
			tk = str(ptr.get('turn_key') or '').strip()
			st_p = Path(str(ptr.get('turns_dir') or target_dir)).resolve() / f'{tk}.json' if tk else None
			sig = cls.__state_sig(st_p) if None is not st_p else None
			dig, stamp = cls.__merge_preset_digest(ptr, (preset_name, active), st_p, sig)
			updated = {**ptr, cls.DIGEST_KEY: dig}
			if stamp and None is not sig:
				updated['state_sig'] = sig
			written = ActiveTurnPointer.write(target_dir, cid, updated)
			l_raw = str(ptr.get('launcher_turns_dir') or '').strip()
			launcher = Path(l_raw).resolve() if l_raw else None
		return (written, launcher)
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`ActivePolicyProjection.sync()`
	@staticmethod
	def __sync_single(target_dir: Path, source_turns: Path, cid: str, turn_key: str, digest: dict[str, Any], state_sig: list[int] | None) -> tuple[Path | None, Path | None]:
		ptr = ActiveTurnPointer.read(target_dir, cid)
		written: Path | None = None
		launcher: Path | None = None
		ptr_turns_raw = str(ptr.get('turns_dir') or '').strip() if isinstance(ptr, dict) else ''
		owns_source = (not ptr_turns_raw) or Path(ptr_turns_raw).resolve() == source_turns
		if isinstance(ptr, dict) and turn_key == str(ptr.get('turn_key') or '').strip() and owns_source:
			stamped = {**digest, 'policy_state_sig': state_sig}
			updated = {**ptr, ActivePolicyProjection.DIGEST_KEY: stamped}
			if None is not state_sig:
				updated['state_sig'] = state_sig
			written = ActiveTurnPointer.write(target_dir, cid, updated)
			l_raw = str(ptr.get('launcher_turns_dir') or '').strip()
			launcher = Path(l_raw).resolve() if l_raw else None
		return (written, launcher)
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`ActivePolicyProjection.resolve_analytical_owner()`
	# @used-by :meth:`ActivePolicyProjection.resolve_emergency_owner()`
	# @used-by :meth:`ActivePolicyProjection.resolve_freestyle_owner()`
	# @used-by :meth:`ActivePolicyProjection.resolve_issue_parent_cid()`
	# @used-by :meth:`ActivePolicyProjection.resolve_turn_pointer()`
	@classmethod
	def __walk_lineage(cls, turns_dir: Path | str, cid: str, *, first_ptr: Mapping[str, Any] | None=None, require_builder: bool=False) -> tuple[str, Mapping[str, Any] | None, bool]:
		cur, cur_ptr, seen, blocked = (cid, first_ptr if None is not first_ptr else ActiveTurnPointer.read(turns_dir, cid), {cid}, False)
		for hop in range(4):
			if cls.__is_disallowed_hop(cur_ptr, require_builder or 0 < hop):
				cur, cur_ptr, blocked = ('', None, True)
				break
			if not cls.__is_child_ptr(cur_ptr):
				break
			nxt = str(cur_ptr.get('parent_cid') or '').strip().lower()
			if (not nxt) or nxt in seen:
				cur, cur_ptr = ('', None)
				break
			seen.add(nxt)
			cur, cur_ptr = (nxt, ActiveTurnPointer.read(turns_dir, nxt))
		if cls.__is_non_primary_terminal(cur_ptr, blocked):
			cur, cur_ptr, blocked = ('', None, True)
		return (cur, cur_ptr, blocked)
	# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
	# @used-by :meth:`ActivePolicyProjection.__merge_preset_digest()`
	# @used-by :meth:`ActivePolicyProjection.sync()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_in_begin()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.sync_begin_projection()`
	# @used-by tests/141–160/151.py::T151::_seed_parent
	# @used-by tests/161–180/175.py::T175::_seed
	@staticmethod
	def project_digest(policy_doc: Mapping[str, Any] | None) -> dict[str, Any]:
		doc = policy_doc if isinstance(policy_doc, Mapping) else {}
		eff = doc.get('effective') if isinstance(doc.get('effective'), Mapping) else {}
		raw_step = doc.get('compiled_user_step')
		step = raw_step if isinstance(raw_step, int) and (not isinstance(raw_step, bool)) else None
		raw_presets = doc.get('presets')
		presets = sorted({str(p).strip().lower() for p in raw_presets if isinstance(p, str) and p.strip()}) if isinstance(raw_presets, (list, tuple, set, frozenset)) else []
		return {
			'active_grants': ActivePolicyProjection.__norm_map(eff.get('grants')),
			'active_restrictions': ActivePolicyProjection.__norm_map(eff.get('restrictions')),
			'compiled_clarifications_count': int(doc.get('compiled_clarifications_count') or 0),
			'compiled_user_step': step,
			'pending_retry': bool(doc.get('pending_retry')),
			'policy_sha256': str(doc.get('policy_sha256') or '').strip(),
			'policy_verification_required': bool(doc.get('policy_verification_required')),
			'presets': presets,
		}
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy()`
	# @used-by :meth:`Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.__has_lite_candidate()`
	# @used-by tests/101–120/103.py::T103::t10
	# @used-by tests/101–120/103.py::T103::t11
	# @used-by tests/101–120/106.py::T106::t7
	# @used-by tests/141–160/151.py::T151::t1
	# @used-by tests/81–100/82.py
	@staticmethod
	def read_digest(turns_dir: Path | str, conversation_id: str, turn_key: str) -> dict[str, Any] | None:
		# 2026-12-29
		# "Inherit parent policy and overrides from child active-context pointers":
		# https://github.com/dmitry-ai/harness/issues/1288
		_, ptr = ActivePolicyProjection.resolve_turn_pointer(turns_dir, conversation_id)
		tk = str(turn_key or '').strip()
		r: dict[str, Any] | None = None
		if isinstance(ptr, dict) and tk and tk == str(ptr.get('turn_key') or '').strip() and isinstance(ptr.get(ActivePolicyProjection.DIGEST_KEY), dict):
			eff_turns = Path(str(ptr.get('turns_dir') or turns_dir)).resolve()
			cur_sig = ActivePolicyProjection.__state_sig(eff_turns / f'{tk}.json')
			dig = ptr[ActivePolicyProjection.DIGEST_KEY]
			if None is not cur_sig and cur_sig == ptr.get('state_sig') and cur_sig == dig.get('policy_state_sig'):
				r = dict(dig)
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__classify_store_mode()`
	# @used-by tests/141–160/151.py::T151::t10
	@classmethod
	def resolve_analytical_owner(cls, turns_dir: Path | str, conversation_id: str, *, first_ptr: Mapping[str, Any] | None=None) -> str:
		cid, r = (str(conversation_id or '').strip().lower(), '')
		owner, ptr, blocked = cls.__walk_lineage(turns_dir, cid, first_ptr=first_ptr, require_builder=False) if cid else ('', None, True)
		if (not blocked) and owner and isinstance(ptr, Mapping):
			base_tdir = Path(str(ptr.get('turns_dir') or turns_dir)).resolve()
			eff_tdir = cls.resolve_handoff_turns_dir(base_tdir, owner) if str(ptr.get('handoff_target_root') or '').strip() else base_tdir
			eff_ptr = ActiveTurnPointer.read(eff_tdir, owner) if eff_tdir != base_tdir else ptr
			if cls.__has_fresh_analytical_digest(eff_tdir, eff_ptr):
				r = owner
		return r
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`Df.Harness.Gate.EmergencyBypassRecorder.EmergencyBypassRecorder.__active_targets()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.overlay_policy()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.record_bypassed_for_payload()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__load_active_emergency()`
	# @used-by tests/141–160/151.py::T151::t8
	@classmethod
	def resolve_emergency_owner(cls, turns_dir: Path | str, conversation_id: str) -> tuple[str, bool]:
		cid = str(conversation_id or '').strip().lower()
		if not cid:
			r: tuple[str, bool] = ('', True)
		else:
			root_cid, _, blocked = cls.__walk_lineage(turns_dir, cid, require_builder=True)
			r = (root_cid, False) if (not blocked) and root_cid else ('', True)
		return r
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.__overlay_state()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__classify_store_mode()`
	@classmethod
	def resolve_freestyle_owner(cls, turns_dir: Path | str, conversation_id: str, *, first_ptr: Mapping[str, Any] | None=None) -> tuple[str, bool, bool]:
		cid = str(conversation_id or '').strip().lower()
		ptr = first_ptr if None is not first_ptr else (ActiveTurnPointer.read(turns_dir, cid) if cid else None)
		if (not cid) or cls.__is_releasing_reviewer_ptr(ptr):
			r: tuple[str, bool, bool] = ('', False, True)
		elif cls.__is_intrinsic_ptr(ptr):
			r = ('', True, False)
		else:
			root_cid, _, blocked = cls.__walk_lineage(turns_dir, cid, first_ptr=ptr, require_builder=False)
			r = (root_cid, False, False) if (not blocked) and root_cid else ('', False, True)
		return r
	# 2026-12-30
	# "Route analytical turns through O(1) diagnostic fast-path with strict mutation fallthrough":
	# https://github.com/dmitry-ai/harness/issues/1351
	# @used-by :meth:`ActivePolicyProjection.resolve_analytical_owner()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyBypassRecorder.EmergencyBypassRecorder.__active_targets()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__classify_store_mode()`
	# @used-by :meth:`Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.__load_active_emergency()`
	# @used-by :meth:`Df.Harness.Receipt.HermeticFirewallPolicyGate.HermeticFirewallPolicyGate.__collect_turns_watch()`
	# @used-by tests/161–180/175.py::T175::t7
	@staticmethod
	def resolve_handoff_turns_dir(turns_dir: Path | str, owner_cid: str) -> Path:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		from Df.Harness.lib import journal as dfh_journal
		cur, seen = (Path(turns_dir).resolve(), set())
		for _ in range(4):
			key = cur.as_posix().lower()
			if key in seen:
				break
			seen.add(key)
			ptr = ActiveTurnPointer.read(cur, owner_cid)
			h_raw = str(ptr.get('handoff_target_root') or '').strip() if isinstance(ptr, Mapping) else ''
			if not h_raw:
				break
			h_p = Path(h_raw).resolve()
			found = HookWorkspaceLocator.fast_turns_dir(h_p)
			h_td = found[1] if None is not found else dfh_journal.dfh_turns_dir(h_p, explicit_only=True)
			if None is h_td or (not h_td.is_dir()) or h_td.resolve() == cur:
				break
			cur = h_td.resolve()
		return cur
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`Df.Harness.Issue.IssueScopeContextResolver.IssueScopeContextResolver.__resolve_child_target()`
	# @used-by tests/141–160/151.py::T151::t8
	@classmethod
	def resolve_issue_parent_cid(cls, turns_dir: Path | str, conversation_id: str) -> tuple[str, bool]:
		cid = str(conversation_id or '').strip().lower()
		ptr = ActiveTurnPointer.read(turns_dir, cid) if cid else None
		if (not cid) or cls.__is_legacy_anon_child(ptr):
			r: tuple[str, bool] = ('', False)
		else:
			root_cid, root_ptr, blocked = cls.__walk_lineage(turns_dir, cid, require_builder=True)
			ok = (not blocked) and bool(root_cid) and (None is root_ptr or cls.__is_primary_ptr(root_ptr))
			r = (root_cid if root_cid != cid else '', False) if ok else ('', True)
		return r
	# 2026-12-29
	# "Inherit parent policy and overrides from child active-context pointers":
	# https://github.com/dmitry-ai/harness/issues/1288
	# @used-by :meth:`ActivePolicyProjection.read_digest()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.__resolve_pointer_turn()`
	# @used-by :meth:`Df.Harness.Receipt.HermeticFirewallPolicyGate.HermeticFirewallPolicyGate.__collect_turns_watch()`
	# @used-by tests/141–160/151.py
	@classmethod
	def resolve_turn_pointer(cls, turns_dir: Path | str, conversation_id: str) -> tuple[str, Mapping[str, Any] | None]:
		cid = str(conversation_id or '').strip().lower()
		root_cid, root_ptr, blocked = cls.__walk_lineage(turns_dir, cid, require_builder=True) if cid else ('', None, True)
		return (root_cid, root_ptr) if (not blocked) and root_cid and cls.__is_primary_ptr(root_ptr) else (cid, None)
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__commit_atomic()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.sync_begin_projection()`
	# @used-by :meth:`Df.Harness.Policy.TurnPolicyRepository.TurnPolicyRepository.write_policy()`
	# @used-by tests/141–160/151.py::T151::t10
	# @used-by tests/141–160/151.py::T151::t7
	@staticmethod
	def sync(turns_dir: Path | str, conversation_id: str, turn_key: str, policy_doc: Mapping[str, Any] | None) -> Path | None:
		tdir, cid, tk = (Path(turns_dir).resolve(), str(conversation_id or '').strip(), str(turn_key or '').strip())
		r: Path | None = None
		if cid and tk and tdir.is_dir():
			digest = ActivePolicyProjection.project_digest(policy_doc)
			sig = ActivePolicyProjection.__state_sig(tdir / f'{tk}.json')
			r, launcher = ActivePolicyProjection.__sync_single(tdir, tdir, cid, tk, digest, sig)
			if None is not launcher and launcher.is_dir() and launcher != tdir:
				ActivePolicyProjection.__sync_single(launcher, tdir, cid, tk, digest, sig)
		return r
	# 2026-12-27
	# "Implement core Emergency Mode store and PreToolUse filter bypass":
	# https://github.com/dmitry-ai/harness/issues/1134
	# @used-by :meth:`Df.Harness.Gate.EmergencyOverrideStore.EmergencyOverrideStore.__sync_projection()`
	# @used-by tests/101–120/103.py::T103::t2
	# @used-by tests/101–120/103.py::T103::t9
	@staticmethod
	def sync_emergency(turns_dir: Path | str, conversation_id: str, active: bool) -> Path | None:
		# 2026-12-29
		# "Implement FreestyleOverrideStore policy preset and CLI":
		# https://github.com/dmitry-ai/harness/issues/1283
		return ActivePolicyProjection.__sync_preset(turns_dir, conversation_id, 'emergency', active)
	# 2026-12-29
	# "Implement FreestyleOverrideStore policy preset and CLI":
	# https://github.com/dmitry-ai/harness/issues/1283
	# @used-by :meth:`Df.Harness.Gate.FreestyleOverrideStore.FreestyleOverrideStore.__sync_projection()`
	# @used-by tests/141–160/145.py::T145::t5
	# @used-by tests/141–160/145.py::T145::t9
	@staticmethod
	def sync_freestyle(turns_dir: Path | str, conversation_id: str, active: bool) -> Path | None:
		return ActivePolicyProjection.__sync_preset(turns_dir, conversation_id, 'freestyle', active)