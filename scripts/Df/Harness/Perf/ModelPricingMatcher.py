# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from typing import Any
import re
# 2026-12-29
# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
# https://github.com/dmitry-ai/harness/issues/1290
class ModelPricingMatcher:
	__NON_MODEL_NAMES = frozenset({'', 'auto', 'default', 'inherit', 'none', 'unknown'})
	__NON_ALNUM_RE = re.compile(r'[^a-z0-9]+')
	# 2026-12-29
	# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
	# https://github.com/dmitry-ai/harness/issues/1290
	# @used-by :meth:`ModelPricingMatcher.compute_usage_cost()`
	@classmethod
	def __entry_usd(cls, counts: Mapping[str, Any], rate: Mapping[str, Any]) -> float:
		in_r = cls.__safe_float(rate.get('input'), 0.0)
		cr_r = cls.__safe_float(rate.get('cache_read'), 0.0)
		out_r = cls.__safe_float(rate.get('output'), 0.0)
		th_r = cls.__safe_float(rate.get('thinking'), out_r)
		total = cls.__safe_float(counts.get('input'), 0.0) * in_r + cls.__safe_float(counts.get('cache_read'), 0.0) * cr_r + cls.__safe_float(counts.get('output'), 0.0) * out_r + cls.__safe_float(counts.get('thinking'), 0.0) * th_r
		return total / 1_000_000.0
	# 2026-12-29
	# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
	# https://github.com/dmitry-ai/harness/issues/1290
	# @used-by :meth:`ModelPricingMatcher.__entry_usd()`
	@staticmethod
	def __safe_float(raw: Any, default: float) -> float:
		return float(raw) if isinstance(raw, (int, float)) and (not isinstance(raw, bool)) else default
	# 2026-12-29
	# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
	# https://github.com/dmitry-ai/harness/issues/1290
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.build_digest_from_rows()`
	# @used-by tests/141–160/148.py::T148::t2
	@classmethod
	def compute_usage_cost(cls, model_tokens: Mapping[str, Mapping[str, Any]], pricing: Mapping[str, Any]) -> tuple[float | None, list[str]]:
		total, matched, unpriced = (0.0, False, set())
		eff_pricing = pricing if isinstance(pricing, Mapping) else {}
		for model, counts in sorted((model_tokens or {}).items()):
			if not isinstance(counts, Mapping):
				continue
			rate = cls.match_rate(model, eff_pricing)
			if None is not rate:
				matched = True
				total += cls.__entry_usd(counts, rate)
			elif (norm := cls.normalize_model_id(model)) not in cls.__NON_MODEL_NAMES:
				unpriced.add(norm)
		return (round(total, 6) if matched else None, sorted(unpriced))
	# 2026-12-29
	# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
	# https://github.com/dmitry-ai/harness/issues/1290
	# @used-by :meth:`Df.Harness.Perf.TelemetryDigestWriter.TelemetryDigestWriter.__record_phase()`
	@staticmethod
	def load_pricing(ops: Mapping[str, Any] | None=None) -> Mapping[str, Any]:
		eff = ops if isinstance(ops, Mapping) else {}
		r: Mapping[str, Any] = eff['model_pricing'] if isinstance(eff.get('model_pricing'), Mapping) else {}
		if 'model_pricing' not in eff:
			try:
				from Df.Harness.Runtime.SettingsLoader import SettingsLoader
				cfg = (eff.get('settings') or (lambda: SettingsLoader().run()))()
				r = cfg.get('model_pricing') if isinstance(cfg, Mapping) and isinstance(cfg.get('model_pricing'), Mapping) else {}
			except (ImportError, OSError, ValueError):
				r = {}
		return r
	# 2026-12-29
	# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
	# https://github.com/dmitry-ai/harness/issues/1290
	# @used-by :meth:`ModelPricingMatcher.compute_usage_cost()`
	# @used-by tests/141–160/148.py::T148::t1
	@classmethod
	def match_rate(cls, model: str, pricing: Mapping[str, Any]) -> Mapping[str, Any] | None:
		norm = cls.normalize_model_id(model)
		best_key, best_rate = ('', None)
		if norm and isinstance(pricing, Mapping):
			for key, rate in pricing.items():
				k_norm = cls.normalize_model_id(str(key))
				if isinstance(rate, Mapping) and k_norm and (norm == k_norm or norm.startswith(f'{k_norm}-')) and len(k_norm) > len(best_key):
					best_key, best_rate = (k_norm, rate)
		return best_rate
	# 2026-12-29
	# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
	# https://github.com/dmitry-ai/harness/issues/1290
	# @used-by :meth:`ModelPricingMatcher.compute_usage_cost()`
	# @used-by :meth:`ModelPricingMatcher.match_rate()`
	# @used-by tests/141–160/148.py::T148::t1
	@classmethod
	def normalize_model_id(cls, raw_model: str) -> str:
		text = str(raw_model or '').strip()
		if '/' in text:
			parts = [p.strip() for p in text.split('/') if p.strip()]
			text = parts[-1] if parts else ''
		return cls.__NON_ALNUM_RE.sub('-', text.lower()).strip('-')