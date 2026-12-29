# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Integrate PolicyCompilerService into turn-begin and O(1) GateEngine projection": https://github.com/dmitry-ai/harness/issues/853
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any
# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.AspectRegistry import AspectRegistry
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
from Df.Harness.Policy.JournalReferenceAttachmentReader import JournalReferenceAttachmentReader
from Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker
from Df.Harness.Policy.PolicyExtractorPort import PolicyExtractorPort
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
from Df.Harness.Policy.PolicyReportValidator import PolicyReportValidator
# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
from Df.Harness.Policy.PriorAssistantContextReader import PriorAssistantContextReader
from Df.Harness.Policy.PriorTurnContext import PriorTurnContext
from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
import hashlib
import json
import time
class PolicyCompilerService:
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	DEFAULT_TIMEOUT_S = 12.0
	MAX_PRETOOL_RETRIES = 1
	RETRY_LOCK_TIMEOUT_S = 3.0
	# @used-by :meth:`PolicyCompilerService.__fold_deltas()`
	@classmethod
	def __apply_delta(cls, grants: dict[str, set[str]], restrictions: dict[str, set[str]], delta: Mapping[str, Any]) -> None:
		aid, act, surfs = (str(delta.get('aspect_id') or '').strip(), str(delta.get('action') or '').strip().upper(), {str(s).strip() for s in (delta.get('surfaces') or ()) if str(s).strip()})
		if aid and surfs:
			if 'GRANT' == act:
				grants.setdefault(aid, set()).update(surfs)
			elif 'RESTRICT' == act:
				restrictions.setdefault(aid, set()).update(surfs)
			elif 'REVOKE' == act:
				cls.__revoke_aspect(grants, aid, surfs)
				cls.__revoke_aspect(restrictions, aid, surfs)
	# @used-by :meth:`PolicyCompilerService.__compile_unlocked()`
	# @used-by :meth:`PolicyCompilerService.__compile_via_extractor()`
	@classmethod
	def __build_policy_doc(cls, *, effective: dict[str, dict[str, list[str]]], presets: list[str], deltas: list[dict[str, Any]], conversation_deltas: list[dict[str, Any]], conversation_presets: list[str], circuit_key: str | None, compiled_user_step: int | None, compiled_clarifications_count: int, registry_version: str, pending_retry: bool, retry_attempts: int, package_sha256: str='', model: str='', platform: str='', latency_ms: int=0, last_error: str | None=None, failed_circuit_key: str | None=None) -> dict[str, Any]:
		pol_sha = hashlib.sha256(json.dumps({'effective': effective, 'presets': presets}, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
		opt = {k: v for k, v in (('failed_circuit_key', failed_circuit_key), ('last_error', last_error)) if None is not v}
		return {'circuit_key': circuit_key, 'compiled_clarifications_count': compiled_clarifications_count, 'compiled_user_step': compiled_user_step, 'conversation_deltas': conversation_deltas, 'conversation_presets': conversation_presets, 'deltas': deltas, 'effective': effective, 'latency_ms': latency_ms, 'model': model, 'package_sha256': package_sha256, 'pending_retry': pending_retry, 'platform': platform, 'policy_sha256': pol_sha, 'policy_verification_required': False, 'presets': presets, 'registry_version': registry_version, 'retry_attempts': retry_attempts, 'schema_version': 1, **opt}
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@staticmethod
	def __clarifications_hash(items: Sequence[Mapping[str, Any]]) -> tuple[str, int]:
		norm: list[dict[str, Any]] = []
		for item in items or ():
			if isinstance(item, Mapping) and int is type(step := item.get('answer_step')) and 0 <= step:
				answers = [{'id': str(a.get('id') or '').strip(), 'text': str(a.get('text') or '').strip()} for a in (item.get('answers') or ()) if isinstance(a, Mapping) and str(a.get('text') or '').strip()]
				raw = str(item.get('raw_output') or '').strip()
				if answers or raw:
					norm.append({'answers': answers, 'native_step': step, 'raw_output': '' if answers else raw})
		return (hashlib.sha256(json.dumps(norm, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest(), len(norm))
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@classmethod
	def __compile_unlocked(cls, *, registry: AspectRegistry, platform: str, requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]], prior_policy: Mapping[str, Any] | PriorTurnContext | None, extra_attachments: Sequence[Mapping[str, Any]], extractor: Any, timeout: float, backend: Any, instance: Any, ops: Mapping[str, Any], circuit_key: str, clar_count: int, prior_retries: int, is_retry: bool) -> dict[str, Any]:
		# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
		pctx = PriorTurnContext.from_value(prior_policy)
		prior_deltas, prior_presets = cls.__conversation_carry(pctx.policy)
		user_step, reg_ver = (max((s for req in (requests or ()) if None is not (s := cls.__item_step(req))), default=None), registry.registry_version())
		prior_eff = cls.__fold_deltas(prior_deltas, ())
		# 2026-12-28
		# "Implement Emergency Mode policy compiler and recent gate denials":
		# https://github.com/dmitry-ai/harness/issues/1146
		from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
		slash_doc = EmergencyOverrideStore.try_slash_emergency(ops, requests, {'circuit_key': circuit_key, 'clar_count': clar_count, 'platform': platform, 'prior_deltas': prior_deltas, 'prior_eff': prior_eff, 'prior_presets': prior_presets, 'reg_ver': reg_ver, 'user_step': user_step})
		if None is not slash_doc:
			r = slash_doc
		elif not registry.waivable_specs() and None is extractor and None is ops.get('policy_extractor'):
			r = cls.__build_policy_doc(effective=prior_eff, presets=list(prior_presets), deltas=[], conversation_deltas=prior_deltas, conversation_presets=prior_presets, circuit_key=circuit_key, compiled_user_step=user_step, compiled_clarifications_count=clar_count, registry_version=reg_ver, pending_retry=False, retry_attempts=0, platform=platform)
		else:
			# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
			em_rev = cls.__emergency_revoked_step(ops)
			p_reqs, em_step = cls.__filter_revoked_emergency(requests, clarifications, em_rev)
			carried = {'effective': prior_eff, **({'emergency_revoked_step': em_rev} if None is not em_rev else {}), 'presets': list(prior_presets), 'revoked_aspects': cls.__extract_revoked_aspects(prior_deltas)} if (prior_deltas or prior_presets or None is not em_rev) else None
			# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
			# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
			built = PolicyPromptBuilder.build(registry, p_reqs, clarifications=clarifications, prior_policy=pctx.with_policy(carried), extra_attachments=extra_attachments)
			r = cls.__compile_via_extractor(registry=registry, platform=platform, built=built, prior_deltas=prior_deltas, prior_presets=prior_presets, prior_eff=prior_eff, extractor=extractor, timeout=timeout, backend=backend, instance=instance, ops={**ops, '_emergency_nl_step': em_step}, circuit_key=circuit_key, user_step=user_step, clar_count=clar_count, reg_ver=reg_ver, prior_retries=prior_retries, is_retry=is_retry)
		return r
	# @used-by :meth:`PolicyCompilerService.__compile_unlocked()`
	@classmethod
	def __compile_via_extractor(cls, *, registry: AspectRegistry, platform: str, built: Mapping[str, str], prior_deltas: list[dict[str, Any]], prior_presets: list[str], prior_eff: dict[str, dict[str, list[str]]], extractor: Any, timeout: float, backend: Any, instance: Any, ops: Mapping[str, Any], circuit_key: str, user_step: int | None, clar_count: int, reg_ver: str, prior_retries: int, is_retry: bool) -> dict[str, Any]:
		next_retries = prior_retries + (1 if is_retry else 0)
		try:
			raw_res = cls.__invoke_extractor(platform, extractor, built['prompt'], timeout=timeout, backend=backend, instance=instance, ops=ops)
			validated = PolicyReportValidator.validate_raw(raw_res.get('raw_text'), expected_package_sha256=built['package_sha256'], registry=registry)
			cur_deltas, cur_presets = (list(validated['deltas']), list(validated['presets']))
			conv_deltas = [*prior_deltas, *[d for d in cur_deltas if 'conversation' == d.get('lifetime')]]
			# 2026-12-28
			# "Implement Emergency Mode policy compiler and recent gate denials":
			# https://github.com/dmitry-ai/harness/issues/1146
			from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
			em_step = ops['_emergency_nl_step'] if '_emergency_nl_step' in ops else user_step
			presets = EmergencyOverrideStore.sync_nl_presets(ops, prior_presets, cur_presets, em_step)
			conv_presets = [p for p in presets if 'emergency' != p]
			eff = cls.__fold_deltas(prior_deltas, cur_deltas)
			r = cls.__build_policy_doc(effective=eff, presets=presets, deltas=cur_deltas, conversation_deltas=conv_deltas, conversation_presets=conv_presets, circuit_key=circuit_key, compiled_user_step=user_step, compiled_clarifications_count=clar_count, registry_version=reg_ver, pending_retry=False, retry_attempts=0, package_sha256=built['package_sha256'], model=str(raw_res.get('model') or ''), platform=str(raw_res.get('platform') or platform), latency_ms=int(raw_res.get('latency_ms') or 0))
			# 2026-12-29
			# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
			# https://github.com/dmitry-ai/harness/issues/1287
			r.update(cls.__telemetry_fields(raw_res))
		except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
			still_pending = next_retries < cls.MAX_PRETOOL_RETRIES
			r = cls.__build_policy_doc(effective=prior_eff, presets=list(prior_presets), deltas=[], conversation_deltas=prior_deltas, conversation_presets=prior_presets, circuit_key=None if still_pending else circuit_key, compiled_user_step=user_step, compiled_clarifications_count=clar_count, registry_version=reg_ver, pending_retry=still_pending, retry_attempts=next_retries, package_sha256=built['package_sha256'], platform=platform, last_error=str(exc), failed_circuit_key=circuit_key if still_pending else None)
		return r
	# @used-by :meth:`PolicyCompilerService.__compile_unlocked()`
	@staticmethod
	def __conversation_carry(prior_policy: Mapping[str, Any] | None) -> tuple[list[dict[str, Any]], list[str]]:
		if not isinstance(prior_policy, Mapping):
			r: tuple[list[dict[str, Any]], list[str]] = ([], [])
		else:
			raw_d = prior_policy.get('conversation_deltas') if isinstance(prior_policy.get('conversation_deltas'), list) else prior_policy.get('deltas')
			raw_p = prior_policy.get('conversation_presets') if isinstance(prior_policy.get('conversation_presets'), list) else prior_policy.get('presets')
			# 2026-12-28
			# "Implement Emergency Mode policy compiler and recent gate denials":
			# https://github.com/dmitry-ai/harness/issues/1146
			r = ([dict(d) for d in (raw_d or ()) if isinstance(d, Mapping) and 'conversation' == d.get('lifetime')], sorted({q for p in (raw_p or ()) if isinstance(p, str) and (q := p.strip().lower()) and 'emergency' != q}))
		return r
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@classmethod
	def __default_registry_for_turn(cls, tdir: Path, turn_key: str) -> AspectRegistry:
		# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
		base, root = (AspectCatalog.default_registry(), JournalReferenceAttachmentReader.resolve_project_root(tdir, turn_key))
		return AppRegistry.merged_registry_for_root(root, base) if None is not root else base
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`PolicyCompilerService.__compile_unlocked()`
	@staticmethod
	def __emergency_revoked_step(ops: Mapping[str, Any]) -> int | None:
		from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
		rec = EmergencyOverrideStore.load(ops.get('turns_dir'), ops.get('conversation_id'))
		rs = rec.get('revoked_step') if isinstance(rec, dict) and 'revoked' == rec.get('status') else None
		return rs if int is type(rs) and 0 <= rs else None
	# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
	# @used-by :meth:`PolicyCompilerService.__compile_unlocked()`
	@staticmethod
	def __extract_revoked_aspects(prior_deltas: Sequence[Mapping[str, Any]]) -> list[dict[str, Any]]:
		return [{'aspect_id': aid, 'native_step': st if int is type(st) and 0 <= st else 0, 'surfaces': surfs} for d in (prior_deltas or ()) if isinstance(d, Mapping) and 'REVOKE' == str(d.get('action') or '').strip().upper() and (aid := str(d.get('aspect_id') or '').strip()) and (surfs := sorted({str(s).strip() for s in (d.get('surfaces') or ()) if str(s).strip()})) for st in (d.get('native_step'),)]
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`PolicyCompilerService.__compile_unlocked()`
	@classmethod
	def __filter_revoked_emergency(cls, requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]], em_rev: int | None) -> tuple[list[Mapping[str, Any]], int | None]:
		steps = [s for it in (*(requests or ()), *(clarifications or ())) if None is not (s := cls.__item_step(it))]
		if None is em_rev:
			r: tuple[list[Mapping[str, Any]], int | None] = (list(requests or ()), max(steps) if steps else None)
		else:
			from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
			filt = [req for idx, req in enumerate(requests or ()) if not (None is not EmergencyOverrideStore.has_slash_emergency((req,)) and cls.__item_step(req, idx) <= em_rev)]
			r = (filt, max((s for s in steps if em_rev < s), default=None))
		return r
	# @used-by :meth:`PolicyCompilerService.__compile_unlocked()`
	# @used-by :meth:`PolicyCompilerService.__compile_via_extractor()`
	@classmethod
	def __fold_deltas(cls, prior_deltas: Sequence[Mapping[str, Any]], current_deltas: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, list[str]]]:
		grants, restrictions = ({}, {})
		for _, _, delta in sorted(((int(d.get('native_step') or 0), idx, d) for idx, d in enumerate((*prior_deltas, *current_deltas))), key=lambda item: (item[0], item[1])):
			cls.__apply_delta(grants, restrictions, delta)
		return {'grants': {k: sorted(v) for k, v in sorted(grants.items()) if v}, 'restrictions': {k: sorted(v) for k, v in sorted(restrictions.items()) if v}}
	# @used-by :meth:`PolicyCompilerService.__compile_via_extractor()`
	@classmethod
	def __invoke_extractor(cls, platform: str, extractor: Any, prompt: str, *, timeout: float, backend: Any, instance: Any, ops: Mapping[str, Any]) -> dict[str, Any]:
		# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
		if None is extractor and None is ops.get('policy_extractor') and (not str(backend or '').strip()) and (not str(instance or '').strip()):
			raise RuntimeError('Daemon policy extraction requires an explicit profile backend or instance')
		port = cls.__resolve_extractor(platform, extractor, backend=backend, instance=instance, ops=ops)
		# 2026-12-29
		# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
		# https://github.com/dmitry-ai/harness/issues/1287
		from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
		return ControlPlaneGateway.invoke_extractor(port, prompt, timeout=min(max(0.01, float(timeout)), cls.DEFAULT_TIMEOUT_S), profile='semantic_compiler')
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`PolicyCompilerService.__run_locked_retry()`
	# @used-by :meth:`PolicyCompilerService.maybe_retry_pending()`
	@classmethod
	def __is_retry_eligible(cls, existing: Mapping[str, Any] | None) -> bool:
		return isinstance(existing, Mapping) and bool(existing.get('pending_retry')) and cls.MAX_PRETOOL_RETRIES > int(existing.get('retry_attempts') or 0)
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`PolicyCompilerService.__compile_unlocked()`
	# @used-by :meth:`PolicyCompilerService.__filter_revoked_emergency()`
	@staticmethod
	def __item_step(item: Any, default: int | None=None) -> int | None:
		raw = item.get('answer_step') if isinstance(item, Mapping) and 'answer_step' in item else (item.get('native_step', item.get('step')) if isinstance(item, Mapping) else None)
		return raw if int is type(raw) and 0 <= raw else default
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@classmethod
	def __load_existing_context(cls, tdir: Path, turn_key: str, existing_policy: Mapping[str, Any] | None, cur_start_step: int | None) -> tuple[Mapping[str, Any] | None, int | None]:
		st = cls.__read_json_dict(tdir / f'{turn_key}.json') or {} if None is existing_policy or None is cur_start_step else {}
		eff_existing = existing_policy if None is not existing_policy else (st.get('aspect_policy') if isinstance(st.get('aspect_policy'), Mapping) else None)
		raw_st = cur_start_step if int is type(cur_start_step) else st.get('native_start_step')
		return (eff_existing, raw_st if int is type(raw_st) else None)
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@staticmethod
	def __prior_retries_for_key(existing: Mapping[str, Any] | None, circuit_key: str) -> int:
		same = isinstance(existing, Mapping) and circuit_key in (str(existing.get('circuit_key') or ''), str(existing.get('failed_circuit_key') or ''))
		return int(existing.get('retry_attempts') or 0) if same else 0
	# @used-by :meth:`PolicyCompilerService.__load_existing_context()`
	# @used-by :meth:`PolicyCompilerService.__run_locked_retry()`
	# @used-by :meth:`PolicyCompilerService.maybe_retry_pending()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any] | None:
		try:
			parsed = json.loads(path.read_text(encoding='utf-8')) if path.is_file() and (not HookWorkspaceLocator.is_link(path)) else None
			r: dict[str, Any] | None = parsed if isinstance(parsed, dict) else None
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	# @used-by :meth:`PolicyCompilerService.sync_begin_projection()`
	@staticmethod
	def __reconcile_emergency_doc(doc: Mapping[str, Any], turns_dir: Path | None, conversation_id: str | None) -> dict[str, Any]:
		out, cid = (dict(doc), str(conversation_id or '').strip())
		if None is not turns_dir and cid:
			from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
			active = None is not EmergencyOverrideStore.load_active(turns_dir, cid)
			cur_p = [q for p in (out.get('presets') or ()) if isinstance(p, str) and (q := p.strip().lower())]
			want_p = sorted((set(cur_p) | {'emergency'}) if active else (set(cur_p) - {'emergency'}))
			want_cp = [p for p in (out.get('conversation_presets') or ()) if 'emergency' != str(p).strip().lower()]
			if want_p != cur_p or want_cp != list(out.get('conversation_presets') or ()):
				eff = out.get('effective') if isinstance(out.get('effective'), Mapping) else {}
				out.update({'conversation_presets': want_cp, 'policy_sha256': hashlib.sha256(json.dumps({'effective': eff, 'presets': want_p}, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest(), 'presets': want_p})
		return out
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@staticmethod
	def __requests_hash(requests: Sequence[Mapping[str, Any]]) -> str:
		norm = [{'native_step': r.get('native_step') if int is type(r.get('native_step')) else (r.get('step') if int is type(r.get('step')) else idx), 'text': str(r.get('text') or '').strip()} for idx, r in enumerate(requests or ()) if isinstance(r, Mapping) and str(r.get('text') or '').strip()]
		return hashlib.sha256(json.dumps(norm, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
	# @used-by :meth:`PolicyCompilerService.__invoke_extractor()`
	@staticmethod
	def __resolve_extractor(platform: str, extractor: Any, *, backend: Any, instance: Any, ops: Mapping[str, Any]) -> PolicyExtractorPort:
		eff, plat = (extractor if None is not extractor else ops.get('policy_extractor'), str(platform or '').strip().lower())
		if None is not eff:
			r = eff
		elif 'antigravity' == plat:
			from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter
			r = DaemonPolicyAdapter(backend=backend, instance=instance, _ops={'expect_json': True, **ops})
		elif 'opencode' == plat:
			from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter as OcAdapter
			r = OcAdapter(backend=backend, instance=instance, _ops={'expect_json': True, **ops})
		else:
			raise RuntimeError(f'No stateless loopback daemon policy adapter configured for platform {platform!r}')
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@staticmethod
	def __resolve_prior_context(prior_policy: Mapping[str, Any] | PriorTurnContext | None, loader: Callable[[], PriorTurnContext]) -> PriorTurnContext:
		return PriorTurnContext.from_value(prior_policy) if None is not prior_policy else loader()
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@staticmethod
	def __retry_cas_key(existing: Mapping[str, Any] | None, cur_key: str) -> str:
		raw = str(existing.get('failed_circuit_key') or existing.get('circuit_key') or '').strip() if isinstance(existing, Mapping) else ''
		return raw or cur_key
	# @used-by :meth:`PolicyCompilerService.__apply_delta()`
	@staticmethod
	def __revoke_aspect(bucket: dict[str, set[str]], aid: str, surfs: set[str]) -> None:
		if aid in bucket:
			rem = set() if 'any' in surfs else (bucket[aid] - surfs)
			if rem:
				bucket[aid] = rem
			else:
				bucket.pop(aid, None)
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`PolicyCompilerService.maybe_retry_pending()`
	@classmethod
	def __run_locked_retry(cls, tdir: Path, turn_key: str, *, conversation_id: str | None, platform: str | None, requests: Sequence[Mapping[str, Any]] | None, clarifications: Sequence[Mapping[str, Any]] | None, registry: AspectRegistry | None, extractor: Any, deadline: float, backend: Any, instance: Any, ops: Mapping[str, Any] | None) -> dict[str, Any] | None:
		st = cls.__read_json_dict(tdir / f'{turn_key}.json') or {}
		ex = st.get('aspect_policy') if isinstance(st.get('aspect_policy'), Mapping) else None
		rem = deadline - time.monotonic()
		r: dict[str, Any] | None = dict(ex) if None is not ex else None
		if cls.__is_retry_eligible(ex) and 0.0 < rem:
			eff_cid = str(conversation_id or st.get('conversation_id') or '').strip()
			eff_plat = str(platform or st.get('platform') or ex.get('platform') or '').strip()
			eff_reqs = st.get('requests') or () if None is requests else requests
			eff_clars = st.get('clarifications') or () if None is clarifications else clarifications
			r = cls.compile_turn_policy(tdir, turn_key, conversation_id=eff_cid, platform=eff_plat, requests=eff_reqs, clarifications=eff_clars, registry=registry, extractor=extractor, timeout=rem, backend=st.get('native_backend') if None is backend else backend, instance=st.get('instance') if None is instance else instance, ops=ops, persist=True, existing_policy=ex, is_retry=True)
		return r
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@staticmethod
	def __should_reuse_existing(existing: Mapping[str, Any] | None, cb: Mapping[str, Any], is_retry: bool) -> bool:
		cur_key = str(cb['circuit_key'])
		hit_clean = (not cb['allowed']) and isinstance(existing, Mapping) and (not bool(existing.get('pending_retry')))
		hit_pending = isinstance(existing, Mapping) and (not is_retry) and bool(existing.get('pending_retry')) and cur_key == str(existing.get('failed_circuit_key') or '')
		return hit_clean or hit_pending
	# @used-by :meth:`PolicyCompilerService.sync_begin_projection()`
	@staticmethod
	def __state_sig(path: Path | None) -> list[int] | None:
		try:
			st = path.stat() if None is not path else None
			r: list[int] | None = [st.st_mtime_ns, st.st_size] if None is not st else None
		except OSError:
			r = None
		return r
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`PolicyCompilerService.__compile_via_extractor()`
	@staticmethod
	def __telemetry_fields(raw_res: Mapping[str, Any]) -> dict[str, Any]:
		return {k: raw_res[k] for k in ('catalog_sha256', 'cognitive_profile', 'fallback_attempts') if k in raw_res}
	# @used-by :meth:`PolicyCompilerService.finalize_begin_locked()`
	# @used-by tests/41–60/42.py::T42::t15
	@classmethod
	def compile_in_begin(cls, root: Path, native: Mapping[str, Any], turn: Mapping[str, Any], value: dict[str, Any], *, ops: Mapping[str, Any] | None=None) -> dict[str, Any]:
		from Df.Harness.lib.completion_core import dfh_turns_folder
		# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
		eff_ops = {'journal_dir': value.get('journal'), 'project_root': root, **(ops or {})}
		tdir = (eff_ops.get('folder') or dfh_turns_folder)(root)
		# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
		# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
		reg = eff_ops.get('policy_registry') or AppRegistry.merged_registry_for_root(root, AspectCatalog.default_registry())
		doc = cls.compile_turn_policy(tdir, str(value.get('key') or ''), conversation_id=str(native.get('conversation_id') or value.get('conversation_id') or ''), platform=str(native.get('platform') or value.get('platform') or ''), requests=turn.get('requests') or value.get('requests') or (), clarifications=turn.get('clarifications') or value.get('clarifications') or (), registry=reg, extractor=eff_ops.get('policy_extractor'), backend=native.get('native_backend'), instance=native.get('instance'), ops=eff_ops, persist=False, existing_policy=value.get('aspect_policy') if isinstance(value.get('aspect_policy'), Mapping) else None, cur_start_step=turn.get('start_step') if int is type(turn.get('start_step')) else None)
		value['aspect_policy'] = doc
		return ActivePolicyProjection.project_digest(doc)
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__refresh_compiled_policy()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__run_locked()`
	# @used-by :meth:`PolicyCompilerService.__run_locked_retry()`
	# @used-by :meth:`PolicyCompilerService.compile_in_begin()`
	# @used-by tests/101–120/106.py::T106::t4
	# @used-by tests/101–120/106.py::T106::t5
	# @used-by tests/101–120/106.py::T106::t6
	# @used-by tests/101–120/106.py::T106::t7
	# @used-by tests/141–160/146.py::T146::t3
	# @used-by tests/41–60/42.py::T42::t10
	# @used-by tests/41–60/42.py::T42::t13
	# @used-by tests/41–60/42.py::T42::t15
	# @used-by tests/41–60/42.py::T42::t4
	# @used-by tests/41–60/42.py::T42::t5
	# @used-by tests/41–60/56.py::T56::t5
	# @used-by tests/41–60/56.py::T56::t6
	# @used-by tests/41–60/56.py::T56::t8
	@classmethod
	def compile_turn_policy(cls, turns_dir: Path | str, turn_key: str, *, conversation_id: str, platform: str, requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]]=(), registry: AspectRegistry | None=None, extractor: Any=None, prior_policy: Mapping[str, Any] | PriorTurnContext | None=None, extra_attachments: Sequence[Mapping[str, Any]]=(), timeout: float=DEFAULT_TIMEOUT_S, backend: Any=None, instance: Any=None, ops: Mapping[str, Any] | None=None, persist: bool=True, existing_policy: Mapping[str, Any] | None=None, cur_start_step: int | None=None, is_retry: bool=False) -> dict[str, Any]:
		# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
		# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
		# 2026-12-28
		# "Implement Emergency Mode CLI commands and policy compiler integration":
		# https://github.com/dmitry-ai/harness/issues/1146
		tdir, eff_ops = (Path(turns_dir).resolve(), {'conversation_id': conversation_id, 'turns_dir': Path(turns_dir).resolve(), **(ops or {})})
		reg = registry or cls.__default_registry_for_turn(tdir, turn_key)
		existing, eff_start = cls.__load_existing_context(tdir, turn_key, existing_policy, cur_start_step)
		# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
		prior_ctx = cls.__resolve_prior_context(prior_policy, lambda: PriorAssistantContextReader.load_prior_context(tdir, conversation_id, turn_key, eff_start))
		req_sha, (clar_sha, clar_cnt) = (cls.__requests_hash(requests), cls.__clarifications_hash(clarifications))
		# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
		ref_specs, ref_sha = JournalReferenceAttachmentReader.resolve_referenced_specs(tdir, turn_key, {'clarifications': clarifications, 'requests': requests}, {'journal_dir': eff_ops.get('journal_dir'), 'project_root': eff_ops.get('project_root')})
		prior_ctx = prior_ctx.with_referenced_specs(ref_specs, ref_sha)
		cb = PolicyCircuitBreaker.check_key(existing, PolicyCircuitBreaker.compute_key(req_sha, clar_sha, reg.registry_version(), prior_ctx))
		reused = cls.__should_reuse_existing(existing, cb, is_retry)
		if reused:
			raw = dict(existing) if isinstance(existing, Mapping) else {}
		else:
			cur_key = str(cb['circuit_key'])
			raw = cls.__compile_unlocked(registry=reg, platform=platform, requests=requests, clarifications=clarifications, prior_policy=prior_ctx, extra_attachments=extra_attachments, extractor=extractor, timeout=timeout, backend=backend, instance=instance, ops=eff_ops, circuit_key=cur_key, clar_count=clar_cnt, prior_retries=cls.__prior_retries_for_key(existing, cur_key), is_retry=is_retry)
		r = cls.__reconcile_emergency_doc(raw, tdir, conversation_id)
		if persist and ((not reused) or (isinstance(existing, Mapping) and r.get('presets') != existing.get('presets'))):
			# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
			# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
			cas_key = cls.__retry_cas_key(existing, str(cb['circuit_key'])) if is_retry and (not reused) else None
			r = TurnPolicyRepository.write_policy(tdir, turn_key, r, conversation_id=conversation_id, lock_timeout=cls.RETRY_LOCK_TIMEOUT_S if is_retry else 15.0, only_if_pending_circuit=cas_key)
		return r
	# @used-by :func:`Df.Harness.lib.completion_commands._persist_begin_state()`
	@classmethod
	def finalize_begin_locked(cls, root: Path, path: Path, native: dict[str, Any], turn: dict[str, Any], value: dict[str, Any], *, launcher_handoff: Sequence[dict[str, Any]], folder_fn: Any, persist_fn: Callable[[Path, dict[str, Any]], Any], ops: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		from Df.Harness.Completion.TurnTelemetryRepository import TurnTelemetryRepository
		if 'open' == value.get('status'):
			cls.compile_in_begin(root, native, turn, value, ops=ops)
		persist_fn(path, value)
		if 'open' == value.get('status'):
			TurnTelemetryRepository.sync_begin_telemetry(root, native, turn, value, launcher_handoff, folder_fn)
		return cls.sync_begin_projection(root, native, value, state_path=path, ops=ops)
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.__retry_pending_policy()`
	@classmethod
	def maybe_retry_pending(cls, turns_dir: Path | str, turn_key: str, *, conversation_id: str | None=None, platform: str | None=None, requests: Sequence[Mapping[str, Any]] | None=None, clarifications: Sequence[Mapping[str, Any]] | None=None, registry: AspectRegistry | None=None, extractor: Any=None, timeout: float=DEFAULT_TIMEOUT_S, backend: Any=None, instance: Any=None, ops: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		tdir = Path(turns_dir).resolve()
		pre_st = cls.__read_json_dict(tdir / f'{turn_key}.json') or {}
		pre_ex = pre_st.get('aspect_policy') if isinstance(pre_st.get('aspect_policy'), Mapping) else None
		r: dict[str, Any] | None = None
		if cls.__is_retry_eligible(pre_ex):
			from Df.Harness.lib.storage import dfh_locked
			budget_s = min(max(0.01, float(timeout)), cls.DEFAULT_TIMEOUT_S)
			deadline = time.monotonic() + budget_s
			with dfh_locked(tdir / f'turn-{turn_key}-policy-retry.lock', timeout=budget_s):
				r = cls.__run_locked_retry(tdir, turn_key, conversation_id=conversation_id, platform=platform, requests=requests, clarifications=clarifications, registry=registry, extractor=extractor, deadline=deadline, backend=backend, instance=instance, ops=ops)
		return r
	# @used-by :meth:`PolicyCompilerService.finalize_begin_locked()`
	# @used-by tests/101–120/106.py::T106::t7
	@classmethod
	def sync_begin_projection(cls, root: Path, native: Mapping[str, Any], value: Mapping[str, Any], *, state_path: Path | None=None, ops: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		from Df.Harness.lib.completion_core import dfh_turns_folder
		doc = value.get('aspect_policy') if isinstance(value.get('aspect_policy'), Mapping) else None
		r: dict[str, Any] | None = None
		if None is not doc:
			tdir = ((ops or {}).get('folder') or dfh_turns_folder)(root)
			cid, tk = (str(native.get('conversation_id') or value.get('conversation_id') or '').strip(), str(value.get('key') or '').strip())
			# 2026-12-28
			# "Implement Emergency Mode policy compiler and recent gate denials":
			# https://github.com/dmitry-ai/harness/issues/1146
			eff_doc = cls.__reconcile_emergency_doc(doc, tdir, cid) if cid else dict(doc)
			if cid and tk:
				ActivePolicyProjection.sync(tdir, cid, tk, eff_doc)
			eff_path = state_path if None is not state_path else (tdir / f'{tk}.json' if tk else None)
			r = {**ActivePolicyProjection.project_digest(eff_doc), 'policy_state_sig': cls.__state_sig(eff_path)}
		return r
