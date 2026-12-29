# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Gate.QuotaCachePolicy import QuotaCachePolicy
from Df.Harness.Model.ModelFamilyClassifier import ModelFamilyClassifier
from Df.Harness.lib import ag_inputs, ag_wire
import unittest
# 2026-12-29
# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
# https://github.com/dmitry-ai/harness/issues/1289
class T147(unittest.TestCase):
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual('gemini', ModelFamilyClassifier.classify_family('gemini-5-xenon-high'))
		self.assertEqual('gemini', ModelFamilyClassifier.classify_family('Orchestrator (Xenon)'))
		self.assertEqual('3p', ModelFamilyClassifier.classify_family('claude-sonnet-4-5'))
		self.assertEqual('3p', ModelFamilyClassifier.classify_family('openai/gpt-5-pro'))
		self.assertIsNone(ModelFamilyClassifier.classify_family('inherit'))
		self.assertIsNone(ModelFamilyClassifier.classify_family('unknown-vendor-x'))
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		self.assertFalse(hasattr(ag_wire, '_ORCHESTRATOR_EXECUTORS'))
		self.assertTrue(ag_wire.dfh_generation_matches_executor('gemini-5-xenon-high', 'Orchestrator (Carbon)'))
		self.assertTrue(ag_wire.dfh_generation_matches_executor('gemini-6-krypton-low', 'Orchestrator (Xenon)'))
		self.assertFalse(ag_wire.dfh_generation_matches_executor('claude-sonnet-4-5', 'Orchestrator (Carbon)'))
		self.assertTrue(ag_wire.dfh_generation_matches_executor('gemini-5-flash', 'Orchestrator (Carbon/Flash)'))
		self.assertFalse(ag_wire.dfh_generation_matches_executor('gemini-5-xenon', 'Orchestrator (Carbon/Flash)'))
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertEqual('gemini', QuotaCachePolicy.classify_model_family('gemini-5-xenon-high'))
		self.assertEqual('3p', QuotaCachePolicy.classify_model_family('claude-opus-4'))
		q = {'quotaSummary': {'groups': [{'buckets': [{'remainingFraction': 0.91, 'window': '5h'}], 'displayName': 'Gemini Models'}, {'buckets': [{'remainingFraction': 0.03, 'window': '5h'}], 'displayName': 'Claude and GPT'}]}}
		self.assertEqual(0.91, QuotaCachePolicy.extract_buckets(q, model_family='gemini')[0])
		self.assertEqual(0.03, QuotaCachePolicy.extract_buckets(q, model_family='3p')[0])
		self.assertEqual({'3p', 'gemini'}, QuotaCachePolicy.present_bucket_families(q))
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		explicit_cfg = {'platforms': {'antigravity': {'model_tiers': ['flash_lite', 'flash', 'pro']}}}
		self.assertEqual(('flash_lite', 'flash', 'pro'), ag_inputs.dfh_antigravity_model_tiers(settings_fn=lambda: explicit_cfg))
		cp_cfg = {'control_plane': {'profiles': {'fast_classifier': {'preferred_tier': 'economy'}, 'flagship_audit': {'preferred_tier': 'flagship'}}}, 'platforms': {'antigravity': {}}}
		self.assertEqual(('flash_lite', 'flash', 'pro', 'economy', 'flagship'), ag_inputs.dfh_antigravity_model_tiers(settings_fn=lambda: cp_cfg))
		self.assertEqual(ag_inputs.ANTIGRAVITY_MODEL_TIERS, ag_inputs.dfh_antigravity_model_tiers(settings_fn=lambda: {}))
	# 2026-12-29
	# "Implement structural ModelFamilyClassifier across ag_wire, QuotaCachePolicy, and ag_inputs":
	# https://github.com/dmitry-ai/harness/issues/1289
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertFalse(hasattr(ag_wire, '_EFFORT_SET'))
		self.assertFalse(ModelFamilyClassifier.generation_matches_orchestrator('gemini-5-xenon-high', ()))
		self.assertFalse(ModelFamilyClassifier.generation_matches_orchestrator('gemini-5-xenon-high', ('claude',)))
		self.assertTrue(ModelFamilyClassifier.generation_matches_orchestrator('gemini-5-xenon', ('Xenon', 'Flash')))
		self.assertEqual('3p', ModelFamilyClassifier.classify_family({'modelID': 'sonnet-x', 'providerID': 'anthropic'}))
		self.assertEqual('gemini', ModelFamilyClassifier.classify_family({'id': 'xenon-x', 'provider': 'google'}))
		q = {'quotaSummary': {'groups': [{'buckets': [{'remainingFraction': 0.55, 'window': '5h'}], 'displayName': 'Team Pool', 'modelIds': ['claude-sonnet-4-5']}]}}
		self.assertEqual(0.55, QuotaCachePolicy.extract_buckets(q, model_family='3p')[0])
		self.assertEqual('gemini', ModelFamilyClassifier.iter_quota_buckets({'quotaSummary': {'groups': [{'buckets': [{'remainingFraction': 0.42}], 'modelLabels': ['Gemini 5']}]}})[0][1])
if '__main__' == __name__:
	unittest.main()