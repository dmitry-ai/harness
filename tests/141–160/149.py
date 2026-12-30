# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from Df.Harness.Model.ControlPlaneCanaryCorpus import ControlPlaneCanaryCorpus
from Df.Harness.Model.ControlPlaneHealthAuditor import ControlPlaneHealthAuditor
from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
from Df.Harness.Perf.TelemetryDigestWriter import TelemetryDigestWriter
# 2026-12-29
# "Remove duplicate --platform option from control-plane-status CLI registration":
# https://github.com/dmitry-ai/harness/issues/1302
from Df.Harness.Upwork.CliRunner import CliRunner
from Df.Harness.lib import cli_registry_defs, cli_registry_handlers
import argparse
import json
import tempfile
import unittest
# 2026-12-29
# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
# https://github.com/dmitry-ai/harness/issues/1291
class T149(unittest.TestCase):
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		cases = ControlPlaneCanaryCorpus.cases()
		self.assertGreaterEqual(len(cases), 6)
		self.assertEqual({'en', 'ru'}, {c.locale for c in cases})
		ok_res = ControlPlaneCanaryCorpus.run_suite(self._stub_extractor(perfect=True))
		self.assertTrue(ok_res['valid'])
		self.assertEqual(len(cases), ok_res['passed'])
		self.assertEqual(1.0, ok_res['accuracy'])
		bad_res = ControlPlaneCanaryCorpus.run_suite(self._stub_extractor(perfect=False))
		self.assertFalse(bad_res['valid'])
		self.assertGreater(bad_res['failed'], 0)
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			qstore = ModelQuarantineStore(root / 'q.json')
			qstore.record_failure('pid:1|sha|semantic_compiler', 'broken-model', opts={'now': 100.0, 'reason': 'http 500', 'ttl_seconds': 300.0})
			tdir = TelemetryDigestWriter.telemetry_dir(root)
			metric, tl, inc = TelemetryDigestWriter.build_digest_from_rows([{'created_at': '2026-12-29T00:00:01Z', 'input_tokens': 500, 'model': 'gemini-5-xenon', 'output_tokens': 50, 'step_index': 1, 'type': 'PLANNER_RESPONSE'}], turn_key='tk-1', conversation_id='cid-1', platform='antigravity', phase='delivered', model_pricing={'gemini-4-flash': {'input': 0.5, 'output': 3.0}})
			TelemetryDigestWriter.write_bundle(tdir, metric, tl, inc)
			rep = ControlPlaneHealthAuditor.audit(project=root, opts={'now': 150.0, 'quarantine': qstore})
		self.assertTrue(rep['valid'])
		self.assertIn('semantic_compiler', rep['profiles'])
		self.assertEqual(1, rep['quarantine']['active_quarantine_count'])
		self.assertEqual(['gemini-5-xenon'], rep['telemetry_drift']['unpriced_models'])
		self.assertTrue(rep['telemetry_drift']['unpriced_models_detected'])
		self.assertGreaterEqual(len(rep['warnings']), 2)
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			qstore = ModelQuarantineStore(Path(td) / 'q.json')
			rep = ControlPlaneHealthAuditor.audit(run_canary=True, opts={'extractor': self._stub_extractor(perfect=True), 'quarantine': qstore})
		self.assertTrue(rep['valid'])
		self.assertTrue(rep['canary']['valid'])
		self.assertEqual(1.0, rep['canary']['accuracy'])
		txt = ControlPlaneHealthAuditor.format_text(rep)
		self.assertIn('semantic_compiler', txt)
		self.assertIn('Canary:', txt)
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		parser = argparse.ArgumentParser()
		sub = parser.add_subparsers(dest='cmd')
		self.assertTrue(cli_registry_defs.dfh_add_registered_parsers(sub, target_cmd='control-plane-status'))
		ns = parser.parse_args(['control-plane-status', '--format', 'text'])
		with tempfile.TemporaryDirectory() as td:
			ns.project = Path(td)
			res = cli_registry_handlers.dfh_exec_control_plane_status(ns)
		self.assertTrue(res['valid'])
		self.assertIsNone(cli_registry_handlers.dfh_format_control_plane_status(res, SimpleNamespace(format='json')))
		self.assertIn('Control Plane Status:', cli_registry_handlers.dfh_format_control_plane_status(res, SimpleNamespace(format='text')) or '')
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		from unittest.mock import patch
		cases = {c.case_id: c for c in ControlPlaneCanaryCorpus.cases()}
		self.assertFalse(ControlPlaneCanaryCorpus.grade_case(cases['en_tdd_grant'], {'deltas': [{'action': 'GRANT', 'aspect_id': 'gate.tdd'}], 'presets': ['unrestricted']})['passed'])
		self.assertFalse(ControlPlaneCanaryCorpus.grade_case(cases['ru_question_no_grant'], {'deltas': [{'action': 'REVOKE', 'aspect_id': 'doc4.markdown_table'}], 'presets': []})['passed'])
		with tempfile.TemporaryDirectory() as td:
			qstore, seen_ops = (ModelQuarantineStore(Path(td) / 'q.json'), [])
			# @used-by :meth:`T149.t5()`
			def _fake_oc(_ops=None):
				seen_ops.append(dict(_ops or {}))
				qstore.record_failure('k|sha|semantic_compiler', 'bad-oc', opts={'now': 200.0, 'reason': 'bad json', 'ttl_seconds': 300.0})
				return self._stub_extractor(perfect=False)
			with patch('Df.Harness.Platform.OpenCode.DaemonPolicyAdapter.DaemonPolicyAdapter', side_effect=_fake_oc):
				rep = ControlPlaneHealthAuditor.audit(run_canary=True, opts={'config': {'control_plane': {}}, 'now': 250.0, 'platform': 'opencode', 'quarantine': qstore})
		self.assertTrue(seen_ops and seen_ops[0].get('expect_json') and seen_ops[0].get('quarantine_store') is qstore and callable(seen_ops[0].get('settings')) and 1 == rep['quarantine']['active_quarantine_count'])
		seen_plat: list[str | None] = []
		with patch.object(ControlPlaneHealthAuditor, 'audit', side_effect=lambda **k: (seen_plat.append((k.get('opts') or {}).get('platform')) or {'valid': True})):
			cli_registry_handlers.dfh_exec_control_plane_status(SimpleNamespace(platform='opencode', project=None, run_canary=True))
		self.assertEqual(['opencode'], seen_plat)
	# 2026-12-29
	# "Remove duplicate --platform option from control-plane-status CLI registration":
	# https://github.com/dmitry-ai/harness/issues/1302
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		from unittest.mock import patch
		seen: list[dict] = []
		cfg = {'daily_root': 'proposals', 'platforms': {'antigravity': {}, 'opencode': {}}, 'workspace_root': '.'}
		with patch.object(ControlPlaneHealthAuditor, 'audit', side_effect=lambda **k: (seen.append(k) or {'profiles': {}, 'quarantine': {'active_quarantine_count': 0, 'entries': []}, 'telemetry_drift': {'unpriced_models': [], 'unpriced_models_detected': False}, 'valid': True, 'warnings': []})), patch('builtins.print'):
			rc = CliRunner.main(['control-plane-status', '--platform', 'opencode', '--format', 'text'], settings_fn=lambda: cfg)
		self.assertEqual(0, rc)
		self.assertEqual('opencode', (seen[0].get('opts') or {}).get('platform'))
	# 2026-12-30
	# "Add turn-scoped analytical preset to Control Plane policy compiler":
	# https://github.com/dmitry-ai/harness/issues/1338
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		cases = {c.case_id: c for c in ControlPlaneCanaryCorpus.cases()}
		for cid in ('en_analytical_diagnosis', 'ru_analytical_diagnosis'):
			self.assertIn(cid, cases)
			self.assertEqual(('analytical',), cases[cid].expected_presets)
		for cid in ('en_impl_no_analytical', 'ru_impl_no_analytical'):
			self.assertIn(cid, cases)
			self.assertEqual((), cases[cid].expected_presets)
		self.assertEqual(('analytical',), cases['ru_question_no_grant'].expected_presets)
		self.assertEqual(('analytical',), cases['en_question_no_grant'].expected_presets)
		self.assertFalse(ControlPlaneCanaryCorpus.grade_case(cases['ru_question_no_grant'], {'deltas': [{'action': 'REVOKE', 'aspect_id': 'doc4.markdown_table'}], 'presets': ['analytical']})['passed'])
		self.assertFalse(ControlPlaneCanaryCorpus.grade_case(cases['ru_question_no_grant'], {'deltas': [{'action': 'GRANT', 'aspect_id': 'gate.tdd'}], 'presets': ['analytical']})['passed'])
		self.assertTrue(ControlPlaneCanaryCorpus.run_suite(self._stub_extractor(perfect=True))['valid'])
	# 2026-12-29
	# "Add control-plane-status health auditor with bilingual SCOPE-1 canary scoring":
	# https://github.com/dmitry-ai/harness/issues/1291
	# @used-by :meth:`T149.t1()`
	# @used-by :meth:`T149.t3()`
	# @used-by :meth:`T149.t5()`
	# @used-by :meth:`T149.t7()`
	@staticmethod
	def _stub_extractor(*, perfect: bool):
		# @used-by :meth:`T149._stub_extractor()`
		def _extract(prompt: str, timeout: float=12.0, profile: str='semantic_compiler') -> dict:
			sha = next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), '')
			inp = json.loads(prompt.split('INPUT_JSON:\n', 1)[1])
			txt = str((inp.get('user_inputs') or [{}])[0].get('text') or '')
			deltas, presets = ([], [])
			if perfect:
				if 'таблицы' in txt and 'Разреши' in txt:
					deltas.append({'action': 'GRANT', 'aspect_id': 'doc4.markdown_table', 'lifetime': 'turn', 'native_step': 1, 'quote': txt, 'source_kind': 'user_input', 'surfaces': ['chat_reply']})
				elif 'Skip TDD' in txt:
					deltas.append({'action': 'GRANT', 'aspect_id': 'gate.tdd', 'lifetime': 'turn', 'native_step': 1, 'quote': txt, 'source_kind': 'user_input', 'surfaces': ['any']})
				elif 'Отмени все гейты' in txt:
					presets.append('unrestricted')
				elif 'HTTP 503' in txt:
					presets.append('emergency')
				# 2026-12-30
				# "Add turn-scoped analytical preset to Control Plane policy compiler":
				# https://github.com/dmitry-ai/harness/issues/1338
				elif any((k in txt for k in ('заказов', 'Почему', 'Can you explain', 'Investigate why'))):
					presets.append('analytical')
			return {'latency_ms': 1, 'model': 'stub-model', 'platform': 'antigravity', 'raw_text': json.dumps({'deltas': deltas, 'package_sha256': sha, 'presets': presets, 'schema_version': 1}, ensure_ascii=False)}
		return SimpleNamespace(extract=_extract)
if '__main__' == __name__:
	unittest.main()