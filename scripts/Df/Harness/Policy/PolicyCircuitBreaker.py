# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement POLICY provenance verification and circuit breaker": https://github.com/dmitry-ai/harness/issues/849
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
from Df.Harness.Policy.PriorTurnContext import PriorTurnContext
import hashlib
import json
class PolicyCircuitBreaker:
	# @used-by tests/21–40/25.py::T25::t6
	@staticmethod
	def check(existing_policy: Mapping[str, Any] | None, *, requests_sha256: str, clarifications_sha256: str, registry_version: str) -> dict[str, Any]:
		# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
		ckey = PolicyCircuitBreaker.compute_key(requests_sha256, clarifications_sha256, registry_version)
		return PolicyCircuitBreaker.check_key(existing_policy, ckey)
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by :meth:`PolicyCircuitBreaker.check()`
	# @used-by tests/41–60/42.py::T42::t2
	@staticmethod
	def check_key(existing_policy: Mapping[str, Any] | None, circuit_key: str) -> dict[str, Any]:
		hit = isinstance(existing_policy, Mapping) and existing_policy.get('circuit_key') == circuit_key and (not bool(existing_policy.get('policy_verification_required')))
		if hit:
			r: dict[str, Any] = {'allowed': False, 'cached': True, 'circuit_key': circuit_key, 'policy_sha256': existing_policy.get('policy_sha256'), 'reason': 'PolicyCircuitBreaker: Policy already compiled for identical circuit_key; reuse cached aspect_policy.'}
		else:
			r = {'allowed': True, 'cached': False, 'circuit_key': circuit_key, 'policy_sha256': None, 'reason': None}
		return r
	# 2026-12-26 "Fix multi-turn SCOPE-1 policy compilation and cross-repo gate enforcement": https://github.com/dmitry-ai/harness/issues/993
	# @used-by :meth:`Df.Harness.Policy.PolicyCompilerService.PolicyCompilerService.compile_turn_policy()`
	# @used-by :meth:`PolicyCircuitBreaker.check()`
	# @used-by tests/101–120/106.py::T106::t2
	# @used-by tests/21–40/25.py::T25::t6
	# @used-by tests/41–60/42.py::T42::t12
	# @used-by tests/41–60/42.py::T42::t2
	# @used-by tests/41–60/56.py::T56::t3
	@staticmethod
	def compute_key(requests_sha256: str, clarifications_sha256: str, registry_version: str, prior_context: str | PriorTurnContext='') -> str:
		data = {'clarifications_sha256': str(clarifications_sha256 or ''), 'registry_version': str(registry_version or ''), 'requests_sha256': str(requests_sha256 or '')}
		# 2026-12-27 "Resolve user-referenced journal sections in PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/997
		# 2026-12-27 "Add multi-turn conversation obligation memory and conversation default lifetime to PolicyCompilerService": https://github.com/dmitry-ai/harness/issues/1019
		# 2026-12-28
		# "Implement Emergency Mode CLI commands and policy compiler integration":
		# https://github.com/dmitry-ai/harness/issues/1146
		if isinstance(prior_context, PriorTurnContext):
			ctx, att, hist, den = (str(prior_context.excerpt_sha256 or ''), str(prior_context.referenced_specs_sha256 or ''), str(prior_context.history_sha256 or ''), str(prior_context.denials_sha256 or ''))
		else:
			ctx, att, hist, den = (str(prior_context or ''), '', '', '')
		if ctx:
			data['prior_context_sha256'] = ctx
		if att:
			data['attachments_sha256'] = att
		if hist:
			data['prior_history_sha256'] = hist
		if den:
			data['recent_gate_denials_sha256'] = den
		payload = json.dumps(data, sort_keys=True, separators=(',', ':'))
		return hashlib.sha256(payload.encode('utf-8')).hexdigest()