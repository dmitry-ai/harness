# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Perf.ModelPricingMatcher import ModelPricingMatcher
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
import unittest
# 2026-12-29
# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
# https://github.com/dmitry-ai/harness/issues/1290
class T148(unittest.TestCase):
	# 2026-12-29
	# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
	# https://github.com/dmitry-ai/harness/issues/1290
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual('gemini-4-flash', ModelPricingMatcher.normalize_model_id('google-ai-plan/gemini-4-flash'))
		self.assertEqual('gemini-4-neon-high', ModelPricingMatcher.normalize_model_id('Gemini 4 Neon (High)'))
		pricing = {'gemini-4-flash': {'cache_read': 0.025, 'input': 0.5, 'output': 3.0, 'thinking': 3.0}}
		self.assertIsNotNone(ModelPricingMatcher.match_rate('google-ai-plan/gemini-4-flash-medium', pricing))
		self.assertIsNone(ModelPricingMatcher.match_rate('gemini-4-flashy', pricing))
		self.assertIsNone(ModelPricingMatcher.match_rate('gemini-5-xenon', pricing))
	# 2026-12-29
	# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
	# https://github.com/dmitry-ai/harness/issues/1290
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		pricing = {'gemini-4-flash': {'cache_read': 0.025, 'input': 0.5, 'output': 3.0, 'thinking': 3.0}, 'gemini-4-neon': {'cache_read': 0.15, 'input': 3.0, 'output': 15.0, 'thinking': 15.0}}
		tokens = {'gemini-4-flash': {'cache_read': 0, 'input': 1000000, 'output': 0, 'thinking': 0}, 'gemini-5-xenon': {'cache_read': 0, 'input': 500000, 'output': 100000, 'thinking': 0}, 'unknown': {'cache_read': 0, 'input': 100, 'output': 10, 'thinking': 0}}
		usd, unpriced = ModelPricingMatcher.compute_usage_cost(tokens, pricing)
		self.assertEqual(0.5, usd)
		self.assertEqual(['gemini-5-xenon'], unpriced)
		usd_none, unpriced_only = ModelPricingMatcher.compute_usage_cost({'google-ai-plan/gemini-5-xenon': {'cache_read': 0, 'input': 100, 'output': 50, 'thinking': 0}}, pricing)
		self.assertIsNone(usd_none)
		self.assertEqual(['gemini-5-xenon'], unpriced_only)
	# 2026-12-29
	# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
	# https://github.com/dmitry-ai/harness/issues/1290
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		pricing = {'gemini-4-flash': {'cache_read': 0.025, 'input': 0.5, 'output': 3.0, 'thinking': 3.0}}
		rows = [{'created_at': '2026-12-29T00:00:01Z', 'input_tokens': 1000000, 'model': 'google-ai-plan/gemini-4-flash', 'output_tokens': 0, 'step_index': 1, 'type': 'PLANNER_RESPONSE'}, {'created_at': '2026-12-29T00:00:05Z', 'input_tokens': 500000, 'model': 'gemini-5-xenon', 'output_tokens': 10000, 'step_index': 2, 'type': 'PLANNER_RESPONSE'}]
		metric, _, _ = TelemetryDigestWriter.build_digest_from_rows(rows, turn_key='tk-drift', conversation_id='cid-1', platform='antigravity', phase='delivered', model_pricing=pricing)
		self.assertEqual(0.5, metric['api_usd_equivalent'])
		self.assertEqual(['gemini-5-xenon'], metric['unpriced_models'])
		self.assertTrue(metric['unpriced_models_detected'])
	# 2026-12-29
	# "Extract ModelPricingMatcher with unpriced model drift detection for TelemetryDigestWriter":
	# https://github.com/dmitry-ai/harness/issues/1290
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		pricing = {'gemini-4-flash': {'cache_read': 0.025, 'input': 0.5, 'output': 3.0, 'thinking': 3.0}}
		rows = [{'created_at': '2026-12-29T00:00:01Z', 'cache_read_tokens': 1000000, 'input_tokens': 1000000, 'model': 'Gemini 4 Flash (Medium)', 'output_tokens': 1000000, 'step_index': 1, 'thinking_tokens': 1000000, 'type': 'PLANNER_RESPONSE'}]
		metric, _, _ = TelemetryDigestWriter.build_digest_from_rows(rows, turn_key='tk-clean', conversation_id='cid-2', platform='antigravity', phase='delivered', model_pricing=pricing)
		self.assertEqual(6.525, metric['api_usd_equivalent'])
		self.assertEqual([], metric['unpriced_models'])
		self.assertFalse(metric['unpriced_models_detected'])
if '__main__' == __name__:
	unittest.main()