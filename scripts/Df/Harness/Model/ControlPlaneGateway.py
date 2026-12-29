# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from typing import Any
from Df.Harness.Model.CapabilityModelRanker import CapabilityModelRanker
from Df.Harness.Model.CognitiveProfile import CognitiveProfile
from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
import inspect
import json
import time
# 2026-12-29
# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
# https://github.com/dmitry-ai/harness/issues/1286
class ControlPlaneGateway:
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Platform.Antigravity.DaemonPolicyAdapter.DaemonPolicyAdapter.__build_run_cfg()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.DaemonPolicyAdapter.DaemonPolicyAdapter.extract()`
	# @used-by tests/141–160/144.py::T144::t10
	# @used-by tests/141–160/144.py::T144::t3
	# @used-by tests/141–160/144.py::T144::t7
	def __init__(self, *, config: Mapping[str, Any] | None=None, now_fn: Callable[[], float] | None=None, quarantine: ModelQuarantineStore | None=None, ttl_seconds: float | None=None) -> None:
		self.__quarantine = quarantine if None is not quarantine else ModelQuarantineStore()
		self.__now_fn = now_fn if None is not now_fn else time.time
		self.__ttl_s = self.__resolve_ttl(ttl_seconds, config)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ControlPlaneGateway.execute()`
	def __run_candidates(self, ordered: Sequence[LiveModelCatalog.Entry], invoke_fn: Callable[[LiveModelCatalog.Entry, float], tuple[str, str]], run_ctx: Mapping[str, Any]) -> tuple[dict[str, Any] | None, Exception | None]:
		attempts, last_err, result = (0, None, None)
		for entry in ordered:
			rem = float(run_ctx['deadline']) - time.monotonic()
			if 0.0 >= rem:
				last_err = last_err or TimeoutError('ControlPlaneGateway exceeded timeout budget')
				break
			try:
				model_id, text = self.__try_candidate(entry, invoke_fn, rem, bool(run_ctx['expect_json']))
				result = self.__build_envelope(run_ctx, model_id, text, attempts)
				break
			except (OSError, RuntimeError, TimeoutError, ValueError) as exc:
				last_err, attempts = (exc, attempts + 1)
				self.__quarantine.record_failure(str(run_ctx['key']), entry.model_id, opts={'now': self.__now_fn(), 'reason': str(exc), 'ttl_seconds': self.__ttl_s})
		return (result, last_err)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ControlPlaneGateway.__run_candidates()`
	def __try_candidate(self, entry: LiveModelCatalog.Entry, invoke_fn: Callable[[LiveModelCatalog.Entry, float], tuple[str, str]], rem: float, expect_json: bool) -> tuple[str, str]:
		used_model, raw_text = invoke_fn(entry, rem)
		cleaned = self.strip_json_fences(raw_text) if expect_json else str(raw_text)
		if expect_json:
			json.loads(cleaned)
		return (used_model or entry.model_id, cleaned)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Platform.Antigravity.DaemonPolicyAdapter.DaemonPolicyAdapter.__run_endpoint()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.DaemonPolicyAdapter.DaemonPolicyAdapter.extract()`
	# @used-by tests/141–160/144.py::T144::t3
	# @used-by tests/141–160/144.py::T144::t7
	def execute(self, candidates: Sequence[LiveModelCatalog.Entry], invoke_fn: Callable[[LiveModelCatalog.Entry, float], tuple[str, str]], ctx: Mapping[str, Any]) -> dict[str, Any]:
		t0, profile, catalog = (time.monotonic(), ctx['profile'], ctx['catalog'])
		deadline = t0 + max(0.01, float(ctx.get('timeout', profile.timeout_seconds)))
		key = ModelQuarantineStore.build_key(str(ctx.get('instance_key') or 'default'), catalog.catalog_sha256, profile.name)
		ordered = self.__order_candidates(candidates, self.__quarantine.load_active_quarantine(key, now=self.__now_fn()))
		run_ctx = {'catalog': catalog, 'deadline': deadline, 'expect_json': bool(ctx.get('expect_json')), 'key': key, 'profile': profile, 't0': t0}
		res, last_err = self.__run_candidates(ordered, invoke_fn, run_ctx)
		if None is res:
			raise RuntimeError(f'ControlPlaneGateway failed across {len(ordered)} candidate(s): {last_err}') from last_err
		return res
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Platform.Antigravity.DaemonPolicyAdapter.DaemonPolicyAdapter.__run_endpoint()`
	# @used-by :meth:`Df.Harness.Platform.OpenCode.DaemonPolicyAdapter.DaemonPolicyAdapter.extract()`
	# @used-by tests/141–160/144.py::T144::t10
	def resolve_candidates(self, catalog: LiveModelCatalog, profile_name: str, instance_key: str, *, config: Mapping[str, Any] | None=None) -> tuple[CognitiveProfile, list[LiveModelCatalog.Entry]]:
		profile = CognitiveProfile.for_name(profile_name, config=config)
		ranked = CapabilityModelRanker.rank(catalog, profile)
		key = ModelQuarantineStore.build_key(instance_key, catalog.catalog_sha256, profile.name)
		self.__quarantine.save_candidates(key, [e.model_id for e in ranked], now=self.__now_fn())
		return (profile, ranked)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ControlPlaneGateway.__run_candidates()`
	@staticmethod
	def __build_envelope(run_ctx: Mapping[str, Any], model_id: str, text: str, attempts: int) -> dict[str, Any]:
		catalog, profile = (run_ctx['catalog'], run_ctx['profile'])
		return {'catalog_sha256': catalog.catalog_sha256, 'cognitive_profile': profile.name, 'fallback_attempts': attempts, 'latency_ms': int((time.monotonic() - float(run_ctx['t0'])) * 1000), 'model': model_id, 'platform': catalog.platform, 'raw_text': text}
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ControlPlaneGateway.execute()`
	@staticmethod
	def __order_candidates(candidates: Sequence[LiveModelCatalog.Entry], quarantined: set[str]) -> list[LiveModelCatalog.Entry]:
		fresh = [e for e in candidates if e.model_id not in quarantined]
		return fresh if fresh else list(candidates)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ControlPlaneGateway.__init__()`
	@staticmethod
	def __resolve_ttl(ttl_seconds: float | None, config: Mapping[str, Any] | None) -> float:
		if None is not ttl_seconds:
			r = max(1.0, float(ttl_seconds))
		else:
			raw = CognitiveProfile.control_plane_config(config).get('quarantine_ttl_seconds')
			r = max(1.0, float(raw)) if isinstance(raw, (int, float)) and (not isinstance(raw, bool)) else CognitiveProfile.DEFAULT_QUARANTINE_TTL_S
		return r
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`Df.Harness.Completion.CompletionRefusalClassifier.CompletionRefusalClassifier.__invoke_port()`
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__extract_semantic_flags()`
	# @used-by :meth:`Df.Harness.Issue.IssueAtomicityVerifier.IssueAtomicityVerifier.__attempt_extract()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneCanaryCorpus.ControlPlaneCanaryCorpus.__run_one()`
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.__invoke_extractor()`
	# @used-by tests/141–160/144.py::T144::t4
	@staticmethod
	def invoke_extractor(port: Any, prompt: str, *, timeout: float=12.0, profile: str=CognitiveProfile.SEMANTIC_COMPILER) -> dict[str, Any]:
		fn = port.extract
		accepts_profile = False
		try:
			params = inspect.signature(fn).parameters
			accepts_profile = 'profile' in params or any((inspect.Parameter.VAR_KEYWORD == p.kind for p in params.values()))
		except (TypeError, ValueError):
			accepts_profile = False
		res = fn(prompt, timeout=timeout, profile=profile) if accepts_profile else fn(prompt, timeout=timeout)
		if not isinstance(res, Mapping):
			raise RuntimeError('PolicyExtractorPort.extract must return a mapping')
		return dict(res)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`ControlPlaneGateway.__try_candidate()`
	# @used-by :meth:`Df.Harness.Completion.CompletionRefusalClassifier.CompletionRefusalClassifier.__parse_raw()`
	# @used-by :meth:`Df.Harness.Gate.AskQuestionGate.AskQuestionGate.__parse_semantic_flags()`
	# @used-by :meth:`Df.Harness.Issue.IssueAtomicityVerifier.IssueAtomicityVerifier.__parse_raw()`
	# @used-by :meth:`Df.Harness.Model.ControlPlaneCanaryCorpus.ControlPlaneCanaryCorpus.__run_one()`
	# @used-by tests/141–160/144.py::T144::t7
	@staticmethod
	def strip_json_fences(raw_text: Any) -> str:
		txt = str(raw_text or '').strip()
		if txt.startswith('```'):
			lines = txt.splitlines()
			if lines and lines[0].strip().startswith('```'):
				lines = lines[1:]
			if lines and lines[-1].strip().startswith('```'):
				lines = lines[:-1]
			txt = '\n'.join(lines).strip()
		return txt