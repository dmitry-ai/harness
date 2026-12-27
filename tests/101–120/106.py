# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.Policy.PolicyCircuitBreaker import PolicyCircuitBreaker
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
from Df.Harness.Policy.PolicyReportValidator import PolicyReportValidator
from Df.Harness.Policy.PriorAssistantContextReader import PriorAssistantContextReader
from Df.Harness.Policy.PriorTurnContext import PriorTurnContext
import atexit
import json
import tempfile
import unittest
# 2026-12-28
# "Implement Emergency Mode policy compiler and recent gate denials":
# https://github.com/dmitry-ai/harness/issues/1146
class T106(unittest.TestCase):
	_td: tempfile.TemporaryDirectory[str] | None = None
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`T106.t4()`
	# @used-by :meth:`T106.t5()`
	# @used-by :meth:`T106.t6()`
	# @used-by :meth:`T106.t7()`
	@staticmethod
	def _mk_extractor(presets: list[str], seen: list[str]) -> SimpleNamespace:
		return SimpleNamespace(extract=lambda p, timeout=1.0: (seen.append(p), {'model': 'm', 'platform': 'antigravity', 'raw_text': json.dumps({'deltas': [], 'package_sha256': p.split('package_sha256: ', 1)[1].split('\n', 1)[0], 'presets': presets, 'schema_version': 1})})[1])
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :meth:`T106.t3()`
	# @used-by :meth:`T106.t4()`
	# @used-by :meth:`T106.t5()`
	# @used-by :meth:`T106.t6()`
	# @used-by :meth:`T106.t7()`
	@classmethod
	def _tmp_turns(cls, name: str) -> tuple[Path, Path]:
		if None is cls._td:
			cls._td = tempfile.TemporaryDirectory()
			atexit.register(cls._td.cleanup)
		root = Path(cls._td.name).resolve() / name
		tdir = root / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		return (root, tdir)
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		reg = AspectCatalog.default_registry()
		self.assertIn('emergency', PolicyReportValidator.VALID_PRESETS)
		out = PolicyReportValidator.validate_report({'deltas': [], 'package_sha256': 'sha1', 'presets': ['emergency'], 'schema_version': 1}, expected_package_sha256='sha1', registry=reg)
		self.assertEqual(['emergency'], out['presets'])
		with self.assertRaises(ValueError):
			PolicyReportValidator.validate_report({'deltas': [], 'package_sha256': 'sha1', 'presets': ['bogus'], 'schema_version': 1}, expected_package_sha256='sha1', registry=reg)
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		denials = [{'gate_name': 'MAGENTO-3', 'reason': 'Blocked SSH', 'target_display': 'ssh prod', 'tool_name': 'run_command'}]
		norm, sha = PriorTurnContext.normalize_denials(denials)
		self.assertEqual(1, len(norm))
		self.assertTrue(bool(sha))
		ctx0 = PriorTurnContext.empty()
		ctx1 = ctx0.with_recent_gate_denials(norm)
		self.assertNotEqual(PolicyCircuitBreaker.compute_key('r', 'c', 'v1', ctx0), PolicyCircuitBreaker.compute_key('r', 'c', 'v1', ctx1))
		built = PolicyPromptBuilder.build(AspectCatalog.default_registry(), [{'native_step': 1, 'text': 'fix prod now'}], prior_policy=ctx1)
		self.assertIn('"emergency"', built['prompt'])
		self.assertIn('recent_gate_denials', built['prompt'])
		self.assertIn('MAGENTO-3', built['prompt'])
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		_, tdir = self._tmp_turns('reader_denials')
		cid, tk = ('33333333-3333-3333-3333-333333333333', 'tk_cur')
		lpath = UnresolvedActionLedger.ledger_path(tdir, tk)
		lpath.write_text(json.dumps({'conversation_id': cid, 'entries': {'cmd:ssh': {'denied_at': '2026-12-28T00:00:00+00:00', 'gate_name': 'MAGENTO-3', 'reason': 'Blocked raw SSH', 'repo_root': '', 'resolved': False, 'target_display': 'ssh prod', 'target_key': 'cmd:ssh', 'tool_name': 'run_command'}}, 'turn_key': tk}), encoding='utf-8')
		ctx = PriorAssistantContextReader.load_prior_context(tdir, cid, tk, 5)
		self.assertEqual(1, len(ctx.recent_gate_denials))
		self.assertEqual('MAGENTO-3', ctx.recent_gate_denials[0]['gate_name'])
		self.assertTrue(bool(ctx.denials_sha256))
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		_, tdir = self._tmp_turns('slash_compile')
		cid, tk = ('44444444-4444-4444-4444-444444444444', 'tk_slash')
		calls: list[str] = []
		doc = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=[{'native_step': 4, 'text': '/df--emergency site down 503'}], extractor=self._mk_extractor([], calls), persist=False)
		self.assertEqual([], calls)
		self.assertIn('emergency', doc['presets'])
		self.assertNotIn('emergency', doc['conversation_presets'])
		self.assertEqual('slash_command', (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('trigger_source'))
		EmergencyOverrideStore.revoke(tdir, cid, reason='Site up', revoked_step=4)
		doc2 = PolicyCompilerService.compile_turn_policy(tdir, 'tk_slash2', conversation_id=cid, platform='antigravity', requests=[{'native_step': 4, 'text': '/df--emergency site down 503'}], extractor=self._mk_extractor([], calls), persist=False)
		self.assertNotIn('emergency', doc2['presets'])
		self.assertEqual(1, len(calls))
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		_, tdir = self._tmp_turns('nl_compile')
		cid, tk = ('55555555-5555-5555-5555-555555555555', 'tk_nl1')
		seen: list[str] = []
		UnresolvedActionLedger.ledger_path(tdir, tk).write_text(json.dumps({'conversation_id': cid, 'entries': {'cmd:ssh': {'denied_at': '2026-12-28T00:00:00+00:00', 'gate_name': 'MAGENTO-3', 'reason': 'Blocked raw SSH', 'repo_root': '', 'resolved': False, 'target_display': 'ssh prod', 'target_key': 'cmd:ssh', 'tool_name': 'run_command'}}, 'turn_key': tk}), encoding='utf-8')
		doc = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=[{'native_step': 6, 'text': 'fix production right now'}], extractor=self._mk_extractor(['emergency'], seen), persist=False)
		self.assertIn('MAGENTO-3', seen[0])
		self.assertIn('emergency', doc['presets'])
		self.assertNotIn('emergency', doc['conversation_presets'])
		self.assertEqual('user_nl_directive', (EmergencyOverrideStore.load_active(tdir, cid) or {}).get('trigger_source'))
		EmergencyOverrideStore.revoke(tdir, cid, reason='Site up', revoked_step=6)
		doc_next = PolicyCompilerService.compile_turn_policy(tdir, 'tk_nl2', conversation_id=cid, platform='antigravity', requests=[{'native_step': 8, 'text': 'normal question'}], prior_policy={'conversation_presets': ['emergency', 'lite'], 'presets': ['emergency', 'lite']}, extractor=self._mk_extractor([], []), persist=False)
		self.assertEqual(['lite'], doc_next['presets'])
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		_, tdir = self._tmp_turns('revoked_no_zombie')
		cid, seen = ('66666666-6666-6666-6666-666666666666', [])
		EmergencyOverrideStore.enable(tdir, cid, reason='Outage', options={'activated_step': 4, 'trigger_source': 'slash_command'})
		EmergencyOverrideStore.revoke(tdir, cid, reason='Fixed', revoked_step=4)
		doc_same = PolicyCompilerService.compile_turn_policy(tdir, 'tk_r1', conversation_id=cid, platform='antigravity', requests=[{'native_step': 4, 'text': '/df--emergency site down'}], extractor=self._mk_extractor(['emergency'], seen), persist=False)
		self.assertNotIn('emergency', doc_same['presets'])
		self.assertIsNone(EmergencyOverrideStore.load_active(tdir, cid))
		seen2: list[str] = []
		PolicyCompilerService.compile_turn_policy(tdir, 'tk_r2', conversation_id=cid, platform='antigravity', requests=[{'native_step': 4, 'text': '/df--emergency site down'}, {'native_step': 6, 'text': 'check logs'}], extractor=self._mk_extractor([], seen2), persist=False)
		self.assertIn('"emergency_revoked_step":4', seen2[0])
		self.assertNotIn('/df--emergency', seen2[0].split('INPUT_JSON:\n', 1)[1])
	# 2026-12-28
	# "Implement Emergency Mode policy compiler and recent gate denials":
	# https://github.com/dmitry-ai/harness/issues/1146
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root, tdir = self._tmp_turns('reconcile_sot')
		cid, tk = ('77777777-7777-7777-7777-777777777777', 'tk_sot')
		reqs = [{'native_step': 2, 'text': 'status'}]
		base = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=reqs, extractor=self._mk_extractor([], []), persist=False)
		EmergencyOverrideStore.enable(tdir, cid, reason='CLI emergency', options={'activated_step': 2, 'trigger_source': 'agent_cli'})
		cached_on = PolicyCompilerService.compile_turn_policy(tdir, tk, conversation_id=cid, platform='antigravity', requests=reqs, existing_policy=base, extractor=self._mk_extractor([], []), persist=False)
		self.assertIn('emergency', cached_on['presets'])
		fail_ext = SimpleNamespace(extract=lambda _p, timeout=1.0: (_ for _ in ()).throw(TimeoutError('boom')))
		fb = PolicyCompilerService.compile_turn_policy(tdir, 'tk_fb', conversation_id=cid, platform='antigravity', requests=[{'native_step': 3, 'text': 'next'}], extractor=fail_ext, persist=False)
		self.assertIn('emergency', fb['presets'])
		EmergencyOverrideStore.revoke(tdir, cid, reason='Recovered', revoked_step=3)
		dig = PolicyCompilerService.sync_begin_projection(root, {'conversation_id': cid}, {'aspect_policy': cached_on, 'conversation_id': cid, 'key': tk}, ops={'folder': lambda _r: tdir})
		self.assertNotIn('emergency', dig['presets'])
		self.assertNotIn('emergency', (ActivePolicyProjection.read_digest(tdir, cid, tk) or {}).get('presets') or ())
if '__main__' == __name__:
	unittest.main()