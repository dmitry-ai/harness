# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
# 2026-12-30
# "Add turn-scoped analytical preset to Control Plane policy compiler":
# https://github.com/dmitry-ai/harness/issues/1338
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.FreestyleOverrideStore import FreestyleOverrideStore
from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
from Df.Harness.Policy.PolicyReportValidator import PolicyReportValidator
from Df.Harness.lib.completion_core import dfh_now
from Df.Harness.lib.storage import dfh_locked
import atexit
import json
import re
import shutil
import tempfile
import unittest
# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
# https://github.com/dmitry-ai/harness/issues/1301
# @used-by :mod:`unittest`
class T153(unittest.TestCase):
	_REG = AspectCatalog.default_registry()
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t153_')).resolve()
	_WARMED = (ControlPlaneGateway, dfh_locked, dfh_now)
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertIn('freestyle', PolicyReportValidator.VALID_PRESETS)
		out = PolicyReportValidator.validate_report({'deltas': [], 'package_sha256': 'sha1', 'presets': ['freestyle'], 'schema_version': 1}, expected_package_sha256='sha1', registry=self._REG)
		self.assertEqual(['freestyle'], out['presets'])
		built = PolicyPromptBuilder.build(self._REG, [{'native_step': 5, 'text': 'switch to freestyle analysis'}], prior_policy={'effective': {'grants': {}, 'restrictions': {}}, 'freestyle_revoked_step': 3, 'presets': []})
		self.assertIn('"freestyle"', built['prompt'])
		self.assertIn('"freestyle_revoked_step":3', built['prompt'])
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		tdir, cid, calls = (self._turns('c2'), '11111111-1111-4111-8111-111111111111', [])
		ext = self._mk_ext([], calls)
		d1 = PolicyCompilerService.compile_turn_policy(tdir, 'tk1', conversation_id=cid, platform='antigravity', requests=[{'native_step': 2, 'text': '/df--freestyle analyze architecture'}], registry=self._REG, extractor=ext, persist=False)
		self.assertEqual([], calls)
		self.assertEqual((0, True, False), (d1['latency_ms'], 'freestyle' in d1['presets'], 'freestyle' in d1['conversation_presets']))
		self.assertEqual('slash_command', (FreestyleOverrideStore.load_active(tdir, cid) or {}).get('trigger_source'))
		d2 = PolicyCompilerService.compile_turn_policy(tdir, 'tk2', conversation_id=cid, platform='antigravity', requests=[{'native_step': 4, 'text': 'now compare three options'}], registry=self._REG, extractor=ext, persist=False)
		self.assertEqual([], calls)
		self.assertIn('freestyle', d2['presets'])
		self.assertEqual(0, d2['latency_ms'])
		tdir2, cid2 = (self._turns('c2b'), '22222222-2222-4222-8222-222222222222')
		d3 = PolicyCompilerService.compile_turn_policy(tdir2, 'tk3', conversation_id=cid2, platform='codex', requests=[{'native_step': 1, 'text': '$df--freestyle'}], registry=self._REG, extractor=ext, persist=False)
		self.assertEqual([], calls)
		self.assertIn('freestyle', d3['presets'])
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		tdir, cid, calls = (self._turns('c3'), '33333333-3333-4333-8333-333333333333', [])
		ext = self._mk_ext([], calls)
		FreestyleOverrideStore.enable(tdir, cid, reason='explore', options={'activated_step': 2, 'trigger_source': 'slash_command'})
		d_ex = PolicyCompilerService.compile_turn_policy(tdir, 'tk_ex', conversation_id=cid, platform='antigravity', requests=[{'native_step': 5, 'text': '/df--strict resume coding'}], registry=self._REG, extractor=ext, persist=False)
		self.assertEqual([], calls)
		self.assertNotIn('freestyle', d_ex['presets'])
		self.assertIsNone(FreestyleOverrideStore.load_active(tdir, cid))
		self.assertEqual(5, (FreestyleOverrideStore.load(tdir, cid) or {}).get('revoked_step'))
		d_zomb = PolicyCompilerService.compile_turn_policy(tdir, 'tk_z', conversation_id=cid, platform='antigravity', requests=[{'native_step': 5, 'text': '/df--freestyle old'}], registry=self._REG, extractor=ext, persist=False)
		self.assertNotIn('freestyle', d_zomb['presets'])
		self.assertEqual(1, len(calls))
		d_re = PolicyCompilerService.compile_turn_policy(tdir, 'tk_re', conversation_id=cid, platform='antigravity', requests=[{'native_step': 7, 'text': '/df--freestyle again'}], registry=self._REG, extractor=ext, persist=False)
		self.assertIn('freestyle', d_re['presets'])
		self.assertEqual(1, len(calls))
		d_off = PolicyCompilerService.compile_turn_policy(tdir, 'tk_off', conversation_id=cid, platform='antigravity', requests=[{'native_step': 9, 'text': '/df--freestyle off'}], registry=self._REG, extractor=ext, persist=False)
		self.assertNotIn('freestyle', d_off['presets'])
		self.assertIsNone(FreestyleOverrideStore.load_active(tdir, cid))
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		tdir, cid, seen = (self._turns('c4'), '44444444-4444-4444-8444-444444444444', [])
		d1 = PolicyCompilerService.compile_turn_policy(tdir, 'tk_nl1', conversation_id=cid, platform='antigravity', requests=[{'native_step': 4, 'text': 'turn on freestyle mode please'}], registry=self._REG, extractor=self._mk_ext(['freestyle'], seen), persist=False)
		self.assertIn('freestyle', d1['presets'])
		self.assertNotIn('freestyle', d1['conversation_presets'])
		self.assertEqual('user_nl_directive', (FreestyleOverrideStore.load_active(tdir, cid) or {}).get('trigger_source'))
		d2 = PolicyCompilerService.compile_turn_policy(tdir, 'tk_nl2', conversation_id=cid, platform='antigravity', requests=[{'native_step': 6, 'text': 'follow up'}], registry=self._REG, extractor=self._mk_ext([], seen), persist=False)
		self.assertEqual(1, len(seen))
		self.assertIn('freestyle', d2['presets'])
		FreestyleOverrideStore.revoke(tdir, cid, reason='done', revoked_step=6)
		d3 = PolicyCompilerService.compile_turn_policy(tdir, 'tk_nl3', conversation_id=cid, platform='antigravity', requests=[{'native_step': 6, 'text': 'stale replay'}], registry=self._REG, extractor=self._mk_ext(['freestyle'], seen), persist=False)
		self.assertNotIn('freestyle', d3['presets'])
		d_em = PolicyCompilerService.compile_turn_policy(tdir, 'tk_em', conversation_id=cid, platform='antigravity', requests=[{'native_step': 8, 'text': '/df--emergency 503 outage'}], registry=self._REG, extractor=self._mk_ext([], seen), persist=False)
		self.assertIn('emergency', d_em['presets'])
		self.assertIsNotNone(EmergencyOverrideStore.load_active(tdir, cid))
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		from Df.Harness.Policy.PresetPolicyReconciler import PresetPolicyReconciler
		tdir, cid = (self._turns('c5'), '55555555-5555-4555-8555-555555555555')
		base = {'conversation_presets': ['emergency', 'freestyle', 'lite'], 'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'old', 'presets': ['lite']}
		FreestyleOverrideStore.enable(tdir, cid, reason='on', options={'activated_step': 1, 'trigger_source': 'slash_command'})
		rec_on = PresetPolicyReconciler.reconcile_doc(base, tdir, cid)
		self.assertEqual((['freestyle', 'lite'], ['lite']), (rec_on['presets'], rec_on['conversation_presets']))
		self.assertNotEqual('old', rec_on['policy_sha256'])
		FreestyleOverrideStore.revoke(tdir, cid, reason='off', revoked_step=2)
		rec_off = PresetPolicyReconciler.reconcile_doc(rec_on, tdir, cid)
		self.assertEqual((['lite'], ['lite']), (rec_off['presets'], rec_off['conversation_presets']))
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		tdir, cid, calls = (self._turns('c6'), '66666666-6666-4666-8666-666666666666', [])
		ext = self._mk_ext(['lite'], calls)
		FreestyleOverrideStore.enable(tdir, cid, reason='on', options={'activated_step': 2, 'trigger_source': 'slash_command'})
		d1 = PolicyCompilerService.compile_turn_policy(tdir, 'tk6a', conversation_id=cid, platform='antigravity', requests=[{'native_step': 5, 'text': '/df--strict'}], registry=self._REG, extractor=ext, persist=False)
		self.assertEqual((0, []), (len(calls), d1['presets']))
		d2 = PolicyCompilerService.compile_turn_policy(tdir, 'tk6b', conversation_id=cid, platform='antigravity', requests=[{'native_step': 5, 'text': '/df--strict'}], clarifications=[{'answer_step': 6, 'answers': [{'id': 'q', 'text': 'use lite'}]}], registry=self._REG, extractor=ext, persist=False)
		self.assertEqual((1, ['lite']), (len(calls), d2['presets']))
		FreestyleOverrideStore.enable(tdir, cid, reason='cli re-enable', options={'activated_step': 7, 'trigger_source': 'user_cli'})
		d3 = PolicyCompilerService.compile_turn_policy(tdir, 'tk6c', conversation_id=cid, platform='antigravity', requests=[{'native_step': 5, 'text': '/df--strict'}], registry=self._REG, extractor=ext, persist=False)
		self.assertEqual((1, True), (len(calls), 'freestyle' in d3['presets']))
		self.assertIsNotNone(FreestyleOverrideStore.load_active(tdir, cid))
		d4 = PolicyCompilerService.compile_turn_policy(tdir, 'tk6d', conversation_id=cid, platform='antigravity', requests=[{'native_step': 8, 'text': '/df--strict'}, {'native_step': 9, 'text': 'use lite'}], registry=self._REG, extractor=ext, persist=False)
		self.assertEqual((2, ['lite']), (len(calls), d4['presets']))
		self.assertIsNone(FreestyleOverrideStore.load_active(tdir, cid))
	# 2026-12-30
	# "Add turn-scoped analytical preset to Control Plane policy compiler":
	# https://github.com/dmitry-ai/harness/issues/1338
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		self.assertEqual('analytical', TurnAspectPolicy.ANALYTICAL_PRESET)
		self.assertIn('analytical', PolicyReportValidator.VALID_PRESETS)
		out = PolicyReportValidator.validate_report({'deltas': [], 'package_sha256': 'sha2', 'presets': ['analytical'], 'schema_version': 1}, expected_package_sha256='sha2', registry=self._REG)
		self.assertEqual(['analytical'], out['presets'])
		pol = TurnAspectPolicy(presets=frozenset({'analytical'}), policy_sha256='p-an')
		self.assertTrue(pol.is_analytical())
		tdd_sp = self._REG.get('gate.tdd')
		cdp_sp = self._REG.get('gate.cdp_bypass')
		opt_sp = AspectSpec(id='opt.demo', rule_ref='SCOPE-1', polarity=Polarity.OPT_IN_RESTRICTION, waivable=True, stages=frozenset({Stage.PRE_TOOL}), allowed_surfaces=frozenset({'any'}), module_path='', class_name='')
		tgt = TargetDescriptor(surface='shell')
		self.assertFalse(pol.is_active(tdd_sp, tgt))
		self.assertEqual('PRESET_ANALYTICAL', pol.applied_event(tdd_sp, tgt)['action'])
		self.assertTrue(pol.is_active(cdp_sp, tgt))
		self.assertFalse(pol.is_active(opt_sp, tgt))
		built = PolicyPromptBuilder.build(self._REG, [{'native_step': 2, 'text': 'Investigate why orders stopped'}])
		self.assertIn('"analytical"', built['prompt'])
	# 2026-12-30
	# "Add turn-scoped analytical preset to Control Plane policy compiler":
	# https://github.com/dmitry-ai/harness/issues/1338
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		from Df.Harness.Policy.PresetPolicyReconciler import PresetPolicyReconciler
		tdir, cid, calls = (self._turns('c8'), '88888888-8888-4888-8888-888888888888', [])
		d1 = PolicyCompilerService.compile_turn_policy(tdir, 'tk8a', conversation_id=cid, platform='antigravity', requests=[{'native_step': 2, 'text': 'Разберись, почему нет заказов'}], registry=self._REG, extractor=self._mk_ext(['analytical'], calls), persist=False)
		self.assertEqual((['analytical'], [], ''), (d1['presets'], d1['conversation_presets'], d1['compiled_ref_sha']))
		self.assertIsNone(FreestyleOverrideStore.load_active(tdir, cid))
		d2 = PolicyCompilerService.compile_turn_policy(tdir, 'tk8b', conversation_id=cid, platform='antigravity', requests=[{'native_step': 5, 'text': 'Исправь баг и задеплой'}], prior_policy=d1, registry=self._REG, extractor=self._mk_ext([], calls), persist=False)
		self.assertEqual((2, [], []), (len(calls), d2['presets'], d2['conversation_presets']))
		FreestyleOverrideStore.enable(tdir, cid, reason='on', options={'activated_step': 5, 'trigger_source': 'slash_command'})
		d_sc = PolicyCompilerService.compile_turn_policy(tdir, 'tk8c', conversation_id=cid, platform='antigravity', requests=[{'native_step': 6, 'text': '/df--strict'}], registry=self._REG, extractor=self._mk_ext([], calls), persist=False)
		self.assertNotIn('compiled_ref_sha', d_sc)
		rec = PresetPolicyReconciler.reconcile_doc({'conversation_presets': ['analytical', 'lite'], 'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'old', 'presets': ['analytical', 'lite']}, tdir, cid)
		self.assertEqual((['analytical', 'lite'], ['lite']), (rec['presets'], rec['conversation_presets']))
	# 2026-12-30
	# "Clarify analytical preset boundary for plan authoring in PolicyPromptBuilder":
	# https://github.com/dmitry-ai/harness/issues/1404
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		built = PolicyPromptBuilder.build(self._REG, [{'native_step': 2, 'text': 'Составь итоговый план работ для будущего поручения в формате «Делай ꙮ.<ID>»'}])
		prompt = built['prompt']
		self.assertIn('«Делай ꙮ.<ID>»', prompt)
		self.assertIn('authoring a plan for future', prompt)
		self.assertIn('Делай ꙮ...', prompt)
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`T153.t2()`
	# @used-by :meth:`T153.t3()`
	# @used-by :meth:`T153.t4()`
	# @used-by :meth:`T153.t6()`
	# @used-by :meth:`T153.t8()`
	@staticmethod
	def _mk_ext(presets: list[str], calls: list[str]):
		# @used-by :meth:`T153._mk_ext()`
		def _extract(prompt: str, timeout: float=1.0) -> dict[str, object]:
			calls.append(prompt)
			m = re.search(r'package_sha256:\s*([0-9a-f]{64})', prompt)
			sha = m.group(1) if None is not m else ''
			return {'latency_ms': 3, 'model': 'stub', 'platform': 'antigravity', 'raw_text': json.dumps({'deltas': [], 'package_sha256': sha, 'presets': list(presets), 'schema_version': 1})}
		return type('_Ext', (), {'extract': staticmethod(_extract)})()
	# 2026-12-30 "Reconcile freestyle preset at turn-begin in PolicyCompilerService":
	# https://github.com/dmitry-ai/harness/issues/1301
	# @used-by :meth:`T153.t2()`
	# @used-by :meth:`T153.t3()`
	# @used-by :meth:`T153.t4()`
	# @used-by :meth:`T153.t5()`
	# @used-by :meth:`T153.t6()`
	# @used-by :meth:`T153.t8()`
	@classmethod
	def _turns(cls, name: str) -> Path:
		tdir = cls._TMP_ROOT / name / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		return tdir
if '__main__' == __name__:
	unittest.main()