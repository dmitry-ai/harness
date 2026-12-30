# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
import hashlib
import json
# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
# https://github.com/dmitry-ai/harness/issues/1301
class PresetPolicyReconciler:
	STORE_PRESETS = frozenset({TurnAspectPolicy.EMERGENCY_PRESET, TurnAspectPolicy.FREESTYLE_PRESET})
	# 2026-12-30
	# "Add turn-scoped analytical preset to Control Plane policy compiler":
	# https://github.com/dmitry-ai/harness/issues/1338
	TURN_ONLY_PRESETS = frozenset({TurnAspectPolicy.ANALYTICAL_PRESET})
	NON_CARRIED_PRESETS = STORE_PRESETS | TURN_ONLY_PRESETS
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.__try_freestyle()`
	@classmethod
	def __apply_freestyle_enter(cls, tdir: Path, cid: str, en_hit: tuple[int, str], base_ctx: Mapping[str, Any]) -> dict[str, Any]:
		existing = FreestyleOverrideStore.load(tdir, cid)
		if not (isinstance(existing, dict) and 'active' == existing.get('status') and en_hit[0] == existing.get('activated_step')):
			FreestyleOverrideStore.enable(tdir, cid, reason=en_hit[1], options={'activated_step': en_hit[0], 'trigger_source': 'slash_command'})
		return cls.__build_deterministic_doc(base_ctx, cls.__effective_presets(tdir, cid, base_ctx, freestyle=True), 'deterministic:/df--freestyle')
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.__try_freestyle()`
	@classmethod
	def __apply_freestyle_exit(cls, tdir: Path, cid: str, ex_hit: tuple[int, str], ctx: tuple[Sequence[Mapping[str, Any]], Mapping[str, Any]]) -> dict[str, Any] | None:
		reqs, base_ctx = ctx
		was_active = None is not FreestyleOverrideStore.load_active(tdir, cid)
		if was_active:
			FreestyleOverrideStore.revoke(tdir, cid, reason=ex_hit[1], revoked_step=ex_hit[0])
		has_post = 0 < int(base_ctx.get('clar_count') or 0) or any((None is not (s := cls.__item_step(req, idx)) and ex_hit[0] < s for idx, req in enumerate(reqs or ())))
		return None if (not was_active) or has_post else cls.__build_deterministic_doc(base_ctx, cls.__effective_presets(tdir, cid, base_ctx, freestyle=False), 'deterministic:/df--strict')
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.__apply_freestyle_enter()`
	# @used-by :meth:`PresetPolicyReconciler.__apply_freestyle_exit()`
	# @used-by :meth:`PresetPolicyReconciler.__try_freestyle()`
	@classmethod
	def __build_deterministic_doc(cls, base_ctx: Mapping[str, Any], presets: list[str], model: str) -> dict[str, Any]:
		eff = dict(base_ctx['prior_eff'])
		pol_sha = hashlib.sha256(json.dumps({'effective': eff, 'presets': presets}, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
		# 2026-12-30
		# "Add turn-scoped analytical preset to Control Plane policy compiler":
		# https://github.com/dmitry-ai/harness/issues/1338
		conv_p = [p for p in presets if p not in cls.NON_CARRIED_PRESETS]
		return {'circuit_key': base_ctx['circuit_key'], 'compiled_clarifications_count': int(base_ctx.get('clar_count') or 0), 'compiled_user_step': base_ctx.get('user_step'), 'conversation_deltas': list(base_ctx.get('prior_deltas') or ()), 'conversation_presets': conv_p, 'deltas': [], 'effective': eff, 'latency_ms': 0, 'model': model, 'package_sha256': '', 'pending_retry': False, 'platform': str(base_ctx.get('platform') or ''), 'policy_sha256': pol_sha, 'policy_verification_required': False, 'presets': presets, 'registry_version': str(base_ctx.get('reg_ver') or ''), 'retry_attempts': 0, 'schema_version': 1}
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.__apply_freestyle_enter()`
	# @used-by :meth:`PresetPolicyReconciler.__apply_freestyle_exit()`
	# @used-by :meth:`PresetPolicyReconciler.__try_freestyle()`
	@staticmethod
	def __effective_presets(tdir: Path, cid: str, base_ctx: Mapping[str, Any], *, freestyle: bool) -> list[str]:
		out = {str(p).strip().lower() for p in (base_ctx.get('prior_presets') or ()) if str(p).strip()} - PresetPolicyReconciler.STORE_PRESETS
		if None is not EmergencyOverrideStore.load_active(tdir, cid):
			out.add(TurnAspectPolicy.EMERGENCY_PRESET)
		if freestyle:
			out.add(TurnAspectPolicy.FREESTYLE_PRESET)
		return sorted(out)
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.__try_freestyle()`
	@staticmethod
	def __exit_consumed(existing: Mapping[str, Any] | None, ex_hit: tuple[int, str] | None) -> bool:
		rs = existing.get('revoked_step') if isinstance(existing, Mapping) else None
		return None is not ex_hit and int is type(rs) and ex_hit[0] <= rs
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.filter_revoked_requests()`
	# @used-by :meth:`PresetPolicyReconciler.reconcile_before_compile()`
	# @used-by :meth:`PresetPolicyReconciler.sync_nl_presets()`
	@staticmethod
	def __extract_tdir_cid(ops: Mapping[str, Any] | None) -> tuple[Path | None, str]:
		tdir_raw = (ops or {}).get('turns_dir') if isinstance(ops, Mapping) else None
		cid = str((ops or {}).get('conversation_id') or '').strip().lower() if isinstance(ops, Mapping) else ''
		return (Path(tdir_raw) if None is not tdir_raw else None, cid)
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.__apply_freestyle_exit()`
	# @used-by :meth:`PresetPolicyReconciler.filter_revoked_requests()`
	@staticmethod
	def __item_step(item: Any, default: int | None=None) -> int | None:
		raw = item.get('answer_step') if isinstance(item, Mapping) and 'answer_step' in item else (item.get('native_step', item.get('step')) if isinstance(item, Mapping) else None)
		return raw if int is type(raw) and 0 <= raw else default
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.__sync_freestyle_nl()`
	# @used-by :meth:`PresetPolicyReconciler.__try_freestyle()`
	@staticmethod
	def __revoked_blocks(rec: Mapping[str, Any] | None, step: int | None) -> bool:
		rs = rec.get('revoked_step') if isinstance(rec, Mapping) and 'revoked' == rec.get('status') else None
		return int is type(rs) and (None is step or step <= rs)
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.filter_revoked_requests()`
	@staticmethod
	def __revoked_step(store_cls: Any, tdir: Path | None, cid: str) -> int | None:
		rec = store_cls.load(tdir, cid) if None is not tdir and cid else None
		rs = rec.get('revoked_step') if isinstance(rec, dict) and 'revoked' == rec.get('status') else None
		return rs if int is type(rs) and 0 <= rs else None
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.sync_nl_presets()`
	@classmethod
	def __sync_freestyle_nl(cls, tdir: Path | None, cid: str, cur_presets: Sequence[str], fs_step: int | None) -> bool:
		r = False
		if None is not tdir and cid:
			existing = FreestyleOverrideStore.load(tdir, cid)
			wants = any((TurnAspectPolicy.FREESTYLE_PRESET == str(p).strip().lower() for p in cur_presets))
			if wants and (not cls.__revoked_blocks(existing, fs_step)):
				if not (isinstance(existing, dict) and 'active' == existing.get('status')):
					FreestyleOverrideStore.enable(tdir, cid, reason='User natural-language freestyle directive', options={'activated_step': fs_step, 'trigger_source': 'user_nl_directive'})
				r = True
			else:
				r = isinstance(existing, dict) and 'active' == existing.get('status')
		return r
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`PresetPolicyReconciler.reconcile_before_compile()`
	@classmethod
	def __try_freestyle(cls, tdir: Path, cid: str, requests: Sequence[Mapping[str, Any]], base_ctx: Mapping[str, Any]) -> dict[str, Any] | None:
		ex_raw, en_hit, existing = (FreestyleOverrideStore.has_slash_exit(requests), FreestyleOverrideStore.has_slash_enter(requests), FreestyleOverrideStore.load(tdir, cid))
		ex_hit = None if cls.__exit_consumed(existing, ex_raw) else ex_raw
		if None is not ex_hit and (None is en_hit or ex_hit[0] >= en_hit[0]):
			r: dict[str, Any] | None = cls.__apply_freestyle_exit(tdir, cid, ex_hit, (requests, base_ctx))
		elif None is not en_hit and (not cls.__revoked_blocks(existing, en_hit[0])):
			r = cls.__apply_freestyle_enter(tdir, cid, en_hit, base_ctx)
		elif isinstance(existing, dict) and 'active' == existing.get('status'):
			r = cls.__build_deterministic_doc(base_ctx, cls.__effective_presets(tdir, cid, base_ctx, freestyle=True), 'deterministic:freestyle-sticky')
		else:
			r = None
		return r
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__compile_unlocked()`
	@classmethod
	def filter_revoked_requests(cls, ops: Mapping[str, Any] | None, requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
		tdir, cid = cls.__extract_tdir_cid(ops)
		em_rev, fs_rev = (cls.__revoked_step(EmergencyOverrideStore, tdir, cid), cls.__revoked_step(FreestyleOverrideStore, tdir, cid))
		steps = [s for it in (*(requests or ()), *(clarifications or ())) if None is not (s := cls.__item_step(it))]
		filt = [req for idx, req in enumerate(requests or ()) if not ((None is not em_rev and None is not EmergencyOverrideStore.has_slash_emergency((req,)) and cls.__item_step(req, idx) <= em_rev) or (None is not fs_rev and None is not FreestyleOverrideStore.has_slash_enter((req,)) and cls.__item_step(req, idx) <= fs_rev))]
		em_step = max((s for s in steps if None is em_rev or em_rev < s), default=None)
		fs_step = max((s for s in steps if None is fs_rev or fs_rev < s), default=None)
		rev_steps = {k: v for k, v in (('emergency_revoked_step', em_rev), ('freestyle_revoked_step', fs_rev)) if None is not v}
		return {'em_rev': em_rev, 'em_step': em_step, 'fs_rev': fs_rev, 'fs_step': fs_step, 'requests': filt, 'revoked_steps': rev_steps}
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__compile_unlocked()`
	@classmethod
	def reconcile_before_compile(cls, ops: Mapping[str, Any] | None, requests: Sequence[Mapping[str, Any]], base_ctx: Mapping[str, Any]) -> dict[str, Any] | None:
		em_doc = EmergencyOverrideStore.try_slash_emergency(ops, requests, base_ctx)
		if None is not em_doc:
			r: dict[str, Any] | None = em_doc
		else:
			tdir, cid = cls.__extract_tdir_cid(ops)
			r = cls.__try_freestyle(tdir, cid, requests, base_ctx) if None is not tdir and cid else None
		return r
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.sync_begin_projection()`
	# @used-by tests/141–160/153.py::T153::t5
	# @used-by tests/141–160/153.py::T153::t8
	@classmethod
	def reconcile_doc(cls, doc: Mapping[str, Any], turns_dir: Path | None, conversation_id: str | None) -> dict[str, Any]:
		out, cid = (dict(doc), str(conversation_id or '').strip())
		if None is not turns_dir and cid:
			em_on = None is not EmergencyOverrideStore.load_active(turns_dir, cid)
			fs_on = None is not FreestyleOverrideStore.load_active(turns_dir, cid)
			cur_p = [q for p in (out.get('presets') or ()) if isinstance(p, str) and (q := p.strip().lower())]
			base_p = set(cur_p) - cls.STORE_PRESETS
			want_p = sorted(base_p | ({TurnAspectPolicy.EMERGENCY_PRESET} if em_on else set()) | ({TurnAspectPolicy.FREESTYLE_PRESET} if fs_on else set()))
			# 2026-12-30
			# "Add turn-scoped analytical preset to Control Plane policy compiler":
			# https://github.com/dmitry-ai/harness/issues/1338
			want_cp = [p for p in (out.get('conversation_presets') or ()) if str(p).strip().lower() not in cls.NON_CARRIED_PRESETS]
			if want_p != cur_p or want_cp != list(out.get('conversation_presets') or ()):
				eff = out.get('effective') if isinstance(out.get('effective'), Mapping) else {}
				out.update({'conversation_presets': want_cp, 'policy_sha256': hashlib.sha256(json.dumps({'effective': eff, 'presets': want_p}, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest(), 'presets': want_p})
		return out
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__compile_via_extractor()`
	@classmethod
	def sync_nl_presets(cls, ops: Mapping[str, Any] | None, prior_presets: Sequence[str], cur_presets: Sequence[str], nl_steps: tuple[int | None, int | None]) -> list[str]:
		tdir, cid = cls.__extract_tdir_cid(ops)
		merged = set(EmergencyOverrideStore.sync_nl_presets(ops, prior_presets, cur_presets, nl_steps[0])) - {TurnAspectPolicy.FREESTYLE_PRESET}
		if cls.__sync_freestyle_nl(tdir, cid, cur_presets, nl_steps[1]):
			merged.add(TurnAspectPolicy.FREESTYLE_PRESET)
		return sorted(merged)