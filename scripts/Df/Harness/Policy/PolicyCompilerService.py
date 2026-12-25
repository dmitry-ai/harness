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
from Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
from Df.Harness.Policy.PolicyReportValidator import PolicyReportValidator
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
		aid, act = (str(delta.get('aspect_id') or '').strip(), str(delta.get('action') or '').strip().upper())
		surfs = {str(s).strip() for s in (delta.get('surfaces') or ()) if str(s).strip()}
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
		canon = json.dumps({'effective': effective, 'presets': presets}, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
		pol_sha = hashlib.sha256(canon.encode('utf-8')).hexdigest()
		doc: dict[str, Any] = {'circuit_key': circuit_key, 'compiled_clarifications_count': compiled_clarifications_count, 'compiled_user_step': compiled_user_step, 'conversation_deltas': conversation_deltas, 'conversation_presets': conversation_presets, 'deltas': deltas, 'effective': effective, 'latency_ms': latency_ms, 'model': model, 'package_sha256': package_sha256, 'pending_retry': pending_retry, 'platform': platform, 'policy_sha256': pol_sha, 'policy_verification_required': False, 'presets': presets, 'registry_version': registry_version, 'retry_attempts': retry_attempts, 'schema_version': 1}
		if None is not last_error:
			doc['last_error'] = last_error
		if None is not failed_circuit_key:
			doc['failed_circuit_key'] = failed_circuit_key
		return doc
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@staticmethod
	def __clarifications_hash(items: Sequence[Mapping[str, Any]]) -> tuple[str, int]:
		norm: list[dict[str, Any]] = []
		for item in items or ():
			if not isinstance(item, Mapping):
				continue
			step = item.get('answer_step')
			if int is not type(step) or 0 > step:
				continue
			answers = [{'id': str(a.get('id') or '').strip(), 'text': str(a.get('text') or '').strip()} for a in (item.get('answers') or ()) if isinstance(a, Mapping) and str(a.get('text') or '').strip()]
			raw = str(item.get('raw_output') or '').strip()
			if answers or raw:
				norm.append({'answers': answers, 'native_step': step, 'raw_output': raw if not answers else ''})
		encoded = json.dumps(norm, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
		return (hashlib.sha256(encoded.encode('utf-8')).hexdigest(), len(norm))
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@classmethod
	def __compile_unlocked(cls, *, registry: AspectRegistry, platform: str, requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]], prior_policy: Mapping[str, Any] | None, extra_attachments: Sequence[Mapping[str, Any]], extractor: Any, timeout: float, backend: Any, instance: Any, ops: Mapping[str, Any], circuit_key: str, clar_count: int, prior_retries: int, is_retry: bool) -> dict[str, Any]:
		prior_deltas, prior_presets = cls.__conversation_carry(prior_policy)
		user_step, reg_ver = (cls.__max_request_step(requests), registry.registry_version())
		prior_eff = cls.__fold_deltas(prior_deltas, ())
		if not registry.waivable_specs() and None is extractor and None is ops.get('policy_extractor'):
			r = cls.__build_policy_doc(effective=prior_eff, presets=list(prior_presets), deltas=[], conversation_deltas=prior_deltas, conversation_presets=prior_presets, circuit_key=circuit_key, compiled_user_step=user_step, compiled_clarifications_count=clar_count, registry_version=reg_ver, pending_retry=False, retry_attempts=0, platform=platform)
		else:
			carried = {'effective': prior_eff, 'presets': list(prior_presets)} if (prior_deltas or prior_presets) else None
			built = PolicyPromptBuilder.build(registry, requests, clarifications=clarifications, prior_policy=carried, extra_attachments=extra_attachments)
			r = cls.__compile_via_extractor(registry=registry, platform=platform, built=built, prior_deltas=prior_deltas, prior_presets=prior_presets, prior_eff=prior_eff, extractor=extractor, timeout=timeout, backend=backend, instance=instance, ops=ops, circuit_key=circuit_key, user_step=user_step, clar_count=clar_count, reg_ver=reg_ver, prior_retries=prior_retries, is_retry=is_retry)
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
			conv_presets = sorted(set(prior_presets) | set(cur_presets))
			eff = cls.__fold_deltas(prior_deltas, cur_deltas)
			r = cls.__build_policy_doc(effective=eff, presets=conv_presets, deltas=cur_deltas, conversation_deltas=conv_deltas, conversation_presets=conv_presets, circuit_key=circuit_key, compiled_user_step=user_step, compiled_clarifications_count=clar_count, registry_version=reg_ver, pending_retry=False, retry_attempts=0, package_sha256=built['package_sha256'], model=str(raw_res.get('model') or ''), platform=str(raw_res.get('platform') or platform), latency_ms=int(raw_res.get('latency_ms') or 0))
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
			deltas = [dict(d) for d in (raw_d or ()) if isinstance(d, Mapping) and 'conversation' == d.get('lifetime')]
			raw_p = prior_policy.get('conversation_presets') if isinstance(prior_policy.get('conversation_presets'), list) else prior_policy.get('presets')
			presets = sorted({str(p).strip().lower() for p in (raw_p or ()) if isinstance(p, str) and p.strip()})
			r = (deltas, presets)
		return r
	# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@classmethod
	def __default_registry_for_turn(cls, tdir: Path, turn_key: str) -> AspectRegistry:
		base = AspectCatalog.default_registry()
		st = cls.__read_json_dict(tdir / f'{turn_key}.json') if turn_key else None
		raw_root = str((st or {}).get('project_root') or '').strip()
		if raw_root:
			root: Path | None = Path(raw_root)
		elif 'turns' == tdir.name and 'data' == tdir.parent.name and '\ua616' == tdir.parent.parent.name:
			root = tdir.parent.parent.parent
		else:
			root = None
		return AppRegistry.merged_registry_for_root(root, base) if None is not root else base
	# @used-by :meth:`PolicyCompilerService.__compile_unlocked()`
	# @used-by :meth:`PolicyCompilerService.__compile_via_extractor()`
	@classmethod
	def __fold_deltas(cls, prior_deltas: Sequence[Mapping[str, Any]], current_deltas: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, list[str]]]:
		grants: dict[str, set[str]] = {}
		restrictions: dict[str, set[str]] = {}
		combined = [(int(d.get('native_step') or 0), idx, d) for idx, d in enumerate((*prior_deltas, *current_deltas))]
		combined.sort(key=lambda item: (item[0], item[1]))
		for _, _, delta in combined:
			cls.__apply_delta(grants, restrictions, delta)
		return {'grants': {k: sorted(v) for k, v in sorted(grants.items()) if v}, 'restrictions': {k: sorted(v) for k, v in sorted(restrictions.items()) if v}}
	# @used-by :meth:`PolicyCompilerService.__compile_via_extractor()`
	@classmethod
	def __invoke_extractor(cls, platform: str, extractor: Any, prompt: str, *, timeout: float, backend: Any, instance: Any, ops: Mapping[str, Any]) -> dict[str, Any]:
		# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
		if None is extractor and None is ops.get('policy_extractor') and (not str(backend or '').strip()) and (not str(instance or '').strip()):
			raise RuntimeError('Daemon policy extraction requires an explicit profile backend or instance')
		port = cls.__resolve_extractor(platform, extractor, backend=backend, instance=instance, ops=ops)
		res = port.extract(prompt, timeout=min(max(0.01, float(timeout)), cls.DEFAULT_TIMEOUT_S))
		if not isinstance(res, Mapping):
			raise RuntimeError('PolicyExtractorPort.extract must return a mapping')
		return dict(res)
	# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
	# @used-by :meth:`PolicyCompilerService.__run_locked_retry()`
	# @used-by :meth:`PolicyCompilerService.maybe_retry_pending()`
	@classmethod
	def __is_retry_eligible(cls, existing: Mapping[str, Any] | None) -> bool:
		return isinstance(existing, Mapping) and bool(existing.get('pending_retry')) and cls.MAX_PRETOOL_RETRIES > int(existing.get('retry_attempts') or 0)
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@classmethod
	def __load_existing_context(cls, tdir: Path, turn_key: str, existing_policy: Mapping[str, Any] | None, cur_start_step: int | None) -> tuple[Mapping[str, Any] | None, int | None]:
		st = cls.__read_json_dict(tdir / f'{turn_key}.json') or {} if None is existing_policy or None is cur_start_step else {}
		eff_existing = existing_policy if None is not existing_policy else (st.get('aspect_policy') if isinstance(st.get('aspect_policy'), Mapping) else None)
		raw_st = cur_start_step if int is type(cur_start_step) else st.get('native_start_step')
		return (eff_existing, raw_st if int is type(raw_st) else None)
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@classmethod
	def __load_prior_conversation_policy(cls, turns_dir: Path, conversation_id: str, turn_key: str, cur_start: int | None) -> dict[str, Any] | None:
		cid_low = str(conversation_id or '').strip().lower()
		best: tuple[int, str, dict[str, Any]] | None = None
		if cid_low and turns_dir.is_dir():
			for sf in sorted(turns_dir.glob('*.json')):
				cand = cls.__prior_candidate(sf, cid_low, turn_key, cur_start)
				if None is not cand and (None is best or (cand[0], cand[1]) > (best[0], best[1])):
					best = cand
		return best[2] if None is not best else None
	# @used-by :meth:`PolicyCompilerService.__compile_unlocked()`
	@staticmethod
	def __max_request_step(requests: Sequence[Mapping[str, Any]]) -> int | None:
		steps = [s for req in (requests or ()) if isinstance(req, Mapping) for s in (req.get('native_step') if 'native_step' in req else req.get('step'),) if int is type(s) and 0 <= s]
		return max(steps) if steps else None
	# @used-by :meth:`PolicyCompilerService.__load_prior_conversation_policy()`
	@classmethod
	def __prior_candidate(cls, sf: Path, cid_low: str, turn_key: str, cur_start: int | None) -> tuple[int, str, dict[str, Any]] | None:
		r: tuple[int, str, dict[str, Any]] | None = None
		if sf.stem != turn_key and (not HookWorkspaceLocator.is_link(sf)):
			st = cls.__read_json_dict(sf)
			if None is not st and cid_low == str(st.get('conversation_id') or '').strip().lower() and isinstance(st.get('aspect_policy'), dict):
				raw_s = st.get('native_start_step')
				step = raw_s if int is type(raw_s) else -1
				if None is cur_start or step < cur_start:
					r = (step, sf.stem, st['aspect_policy'])
		return r
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@staticmethod
	def __prior_retries_for_key(existing: Mapping[str, Any] | None, circuit_key: str) -> int:
		same = isinstance(existing, Mapping) and circuit_key in (str(existing.get('circuit_key') or ''), str(existing.get('failed_circuit_key') or ''))
		return int(existing.get('retry_attempts') or 0) if same else 0
	# @used-by :meth:`PolicyCompilerService.__default_registry_for_turn()`
	# @used-by :meth:`PolicyCompilerService.__load_existing_context()`
	# @used-by :meth:`PolicyCompilerService.__prior_candidate()`
	# @used-by :meth:`PolicyCompilerService.__run_locked_retry()`
	# @used-by :meth:`PolicyCompilerService.maybe_retry_pending()`
	@staticmethod
	def __read_json_dict(path: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if path.is_file() and (not HookWorkspaceLocator.is_link(path)):
			try:
				parsed = json.loads(path.read_text(encoding='utf-8'))
				if isinstance(parsed, dict):
					r = parsed
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`PolicyCompilerService.compile_turn_policy()`
	@staticmethod
	def __requests_hash(requests: Sequence[Mapping[str, Any]]) -> str:
		norm = [{'native_step': r.get('native_step') if int is type(r.get('native_step')) else (r.get('step') if int is type(r.get('step')) else idx), 'text': str(r.get('text') or '').strip()} for idx, r in enumerate(requests or ()) if isinstance(r, Mapping) and str(r.get('text') or '').strip()]
		return hashlib.sha256(json.dumps(norm, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')).hexdigest()
	# @used-by :meth:`PolicyCompilerService.__invoke_extractor()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_05_hot_hook_startup_and_transitive_budgets_clean()`
	@staticmethod
	def __resolve_extractor(platform: str, extractor: Any, *, backend: Any, instance: Any, ops: Mapping[str, Any]) -> Any:
		eff = extractor if None is not extractor else ops.get('policy_extractor')
		if None is not eff:
			r = eff
		else:
			plat = str(platform or '').strip().lower()
			if 'antigravity' == plat:
				from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter
				r = DaemonPolicyAdapter(backend=backend, instance=instance, _ops=dict(ops))
			elif 'opencode' == plat:
				from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter as OcAdapter
				r = OcAdapter(backend=backend, instance=instance, _ops=dict(ops))
			else:
				raise RuntimeError(f'No stateless loopback daemon policy adapter configured for platform {platform!r}')
		return r
	# @used-by :meth:`PolicyCompilerService.__apply_delta()`
	@staticmethod
	def __revoke_aspect(bucket: dict[str, set[str]], aid: str, surfs: set[str]) -> None:
		if aid in bucket:
			if 'any' in surfs:
				bucket.pop(aid, None)
			else:
				bucket[aid].difference_update(surfs)
				if not bucket[aid]:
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
		r: list[int] | None = None
		if None is not path:
			try:
				st = path.stat()
				r = [st.st_mtime_ns, st.st_size]
			except OSError:
				r = None
		return r
	# @used-by :meth:`PolicyCompilerService.finalize_begin_locked()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_10_policy_compiler_and_project_configurator()`
	@classmethod
	def compile_in_begin(cls, root: Path, native: Mapping[str, Any], turn: Mapping[str, Any], value: dict[str, Any], *, ops: Mapping[str, Any] | None=None) -> dict[str, Any]:
		from Df.Harness.lib.completion_core import dfh_turns_folder
		eff_ops = ops or {}
		tdir = (eff_ops.get('folder') or dfh_turns_folder)(root)
		# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
		# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
		reg = eff_ops.get('policy_registry') or AppRegistry.merged_registry_for_root(root, AspectCatalog.default_registry())
		doc = cls.compile_turn_policy(tdir, str(value.get('key') or ''), conversation_id=str(native.get('conversation_id') or value.get('conversation_id') or ''), platform=str(native.get('platform') or value.get('platform') or ''), requests=turn.get('requests') or value.get('requests') or (), clarifications=turn.get('clarifications') or value.get('clarifications') or (), registry=reg, extractor=eff_ops.get('policy_extractor'), backend=native.get('native_backend'), instance=native.get('instance'), ops=eff_ops, persist=False, existing_policy=value.get('aspect_policy') if isinstance(value.get('aspect_policy'), Mapping) else None, cur_start_step=turn.get('start_step') if int is type(turn.get('start_step')) else None)
		value['aspect_policy'] = doc
		return ActivePolicyProjection.project_digest(doc)
	# @used-by :func:`test_policy_timeout_and_pretool_retry._seed_pending_turn()`
	# @used-by :meth:`Df.Harness.Gate.LiteOverrideCli.LiteOverrideCli.__refresh_compiled_policy()`
	# @used-by :meth:`PolicyCompilerService.__run_locked_retry()`
	# @used-by :meth:`PolicyCompilerService.compile_in_begin()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_10_policy_compiler_and_project_configurator()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_02_real_prompts_grants_restrictions_and_non_directive_cases()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_03_multi_turn_grant_inherit_and_revoke_lifecycle()`
	# @used-by :meth:`test_aspect_policy_end_to_end.AspectPolicyEndToEndTests.test_04_live_loopback_http_opencode_daemon_compiles_policy_into_markdown_slop_gate()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_01_compile_turn_policy_circuit_breaker_cache_hit_and_clarification_recompute()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_02_daemon_timeout_fail_closed_pending_retry_and_single_pretool_retry_cap()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_03_multi_turn_conversation_inheritance_chronological_grant_revoke_and_presets()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_06_r1_fixes_exhausted_circuit_key_pending_retry_roundtrip_locked_sig_and_turn_carry()`
	# @used-by :meth:`test_policy_timeout_and_pretool_retry.PolicyTimeoutAndPretoolRetryTests.test_01_daemon_policy_adapters_compiler_and_ask_question_gate_allow_realistic_timeout()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_04_stage_adapter_rule_file_surface_allows_aspect_and_compiler_default_catalog()`
	@classmethod
	def compile_turn_policy(cls, turns_dir: Path | str, turn_key: str, *, conversation_id: str, platform: str, requests: Sequence[Mapping[str, Any]], clarifications: Sequence[Mapping[str, Any]]=(), registry: AspectRegistry | None=None, extractor: Any=None, prior_policy: Mapping[str, Any] | None=None, extra_attachments: Sequence[Mapping[str, Any]]=(), timeout: float=DEFAULT_TIMEOUT_S, backend: Any=None, instance: Any=None, ops: Mapping[str, Any] | None=None, persist: bool=True, existing_policy: Mapping[str, Any] | None=None, cur_start_step: int | None=None, is_retry: bool=False) -> dict[str, Any]:
		# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
		# 2026-12-25 "Wire AppRegistry into PreToolUse and staged gate pipelines": https://github.com/dmitry-ai/harness/issues/925
		tdir, eff_ops = (Path(turns_dir).resolve(), ops or {})
		reg = registry or cls.__default_registry_for_turn(tdir, turn_key)
		existing, eff_start = cls.__load_existing_context(tdir, turn_key, existing_policy, cur_start_step)
		req_sha, (clar_sha, clar_cnt) = (cls.__requests_hash(requests), cls.__clarifications_hash(clarifications))
		cb = PolicyCircuitBreaker.check(existing, requests_sha256=req_sha, clarifications_sha256=clar_sha, registry_version=reg.registry_version())
		if cls.__should_reuse_existing(existing, cb, is_retry):
			r = dict(existing) if isinstance(existing, Mapping) else {}
		else:
			prior = prior_policy if None is not prior_policy else cls.__load_prior_conversation_policy(tdir, conversation_id, turn_key, eff_start)
			cur_key = str(cb['circuit_key'])
			r = cls.__compile_unlocked(registry=reg, platform=platform, requests=requests, clarifications=clarifications, prior_policy=prior, extra_attachments=extra_attachments, extractor=extractor, timeout=timeout, backend=backend, instance=instance, ops=eff_ops, circuit_key=cur_key, clar_count=clar_cnt, prior_retries=cls.__prior_retries_for_key(existing, cur_key), is_retry=is_retry)
			if persist:
				# 2026-12-24 "Raise daemon policy extraction timeout and wire PreToolUse pending retry": https://github.com/dmitry-ai/harness/issues/892
				r = TurnPolicyRepository.write_policy(tdir, turn_key, r, conversation_id=conversation_id, lock_timeout=cls.RETRY_LOCK_TIMEOUT_S if is_retry else 15.0, only_if_pending_circuit=cur_key if is_retry else None)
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
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_02_daemon_timeout_fail_closed_pending_retry_and_single_pretool_retry_cap()`
	# @used-by :meth:`test_policy_compiler_lifecycle.PolicyCompilerLifecycleTests.test_06_r1_fixes_exhausted_circuit_key_pending_retry_roundtrip_locked_sig_and_turn_carry()`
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
	@classmethod
	def sync_begin_projection(cls, root: Path, native: Mapping[str, Any], value: Mapping[str, Any], *, state_path: Path | None=None, ops: Mapping[str, Any] | None=None) -> dict[str, Any] | None:
		from Df.Harness.lib.completion_core import dfh_turns_folder
		doc = value.get('aspect_policy') if isinstance(value.get('aspect_policy'), Mapping) else None
		r: dict[str, Any] | None = None
		if None is not doc:
			tdir = ((ops or {}).get('folder') or dfh_turns_folder)(root)
			cid, tk = (str(native.get('conversation_id') or value.get('conversation_id') or '').strip(), str(value.get('key') or '').strip())
			if cid and tk:
				ActivePolicyProjection.sync(tdir, cid, tk, doc)
			eff_path = state_path if None is not state_path else (tdir / f'{tk}.json' if tk else None)
			r = {**ActivePolicyProjection.project_digest(doc), 'policy_state_sig': cls.__state_sig(eff_path)}
		return r
