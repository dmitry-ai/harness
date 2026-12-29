# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Completion.CompletionRefusalClassifier import CompletionRefusalClassifier
from Df.Harness.Gate.AskQuestionGate import AskQuestionGate
from Df.Harness.Issue.IssueAtomicityVerifier import IssueAtomicityVerifier
from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
from Df.Harness.Platform.Antigravity.DaemonPolicyAdapter import DaemonPolicyAdapter as AgAdapter
from Df.Harness.Platform.OpenCode.DaemonPolicyAdapter import DaemonPolicyAdapter as OcAdapter
from Df.Harness.Policy.PolicyCompilerService import PolicyCompilerService
from Df.Harness.Policy.PolicyExtractorPort import PolicyExtractorPort
import inspect
import io
import json
import tempfile
import unittest
import urllib.error
# 2026-12-29
# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
# https://github.com/dmitry-ai/harness/issues/1287
class T146(unittest.TestCase):
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			qstore = ModelQuarantineStore(Path(td) / 'q.json')
			calls: list[tuple[str, dict]] = []
			opener = self._ag_opener(calls, fail_models={'MODEL_GEMINI_5_XENON_HIGH'})
			ad = AgAdapter({'csrf_token': 'tok', 'http_port': 43210, 'pid': 77}, _ops={'quarantine_store': qstore})
			with patch('urllib.request.build_opener', return_value=opener):
				r1 = ad.extract('p1', profile='semantic_compiler')
				r2 = ad.extract('p2', profile='semantic_compiler')
				r3 = ad.extract('p3', profile='fast_classifier')
			self.assertEqual(('MODEL_GEMINI_5_KRYPTON_MED', 1, 'semantic_compiler'), (r1['model'], r1['fallback_attempts'], r1['cognitive_profile']))
			self.assertEqual(('MODEL_GEMINI_5_KRYPTON_MED', 0), (r2['model'], r2['fallback_attempts']))
			self.assertEqual(('MODEL_GEMINI_5_KRYPTON_MED', 'fast_classifier'), (r3['model'], r3['cognitive_profile']))
			resp_models = [b['model'] for m, b in calls if 'GetModelResponse' == m]
			self.assertEqual(['MODEL_GEMINI_5_XENON_HIGH', 'MODEL_GEMINI_5_KRYPTON_MED', 'MODEL_GEMINI_5_KRYPTON_MED', 'MODEL_GEMINI_5_KRYPTON_MED'], resp_models)
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			qstore = ModelQuarantineStore(Path(td) / 'q.json')
			seen: list[tuple[str, dict]] = []
			opener = self._oc_opener(seen)
			svc = {'password': 'pw', 'policy_model': {'id': 'model-v1', 'providerID': 'vendor'}, 'url': 'http://127.0.0.1:28907'}
			ad = OcAdapter(service=svc, _ops={'quarantine_store': qstore})
			with patch('urllib.request.build_opener', return_value=opener):
				r1 = ad.extract('hi', profile='fast_classifier')
				r2 = ad.extract('hi2', profile='fast_classifier')
			self.assertEqual(('vendor/live-fallback', 1, 'fast_classifier', 'opencode'), (r1['model'], r1['fallback_attempts'], r1['cognitive_profile'], r1['platform']))
			self.assertEqual(('vendor/live-fallback', 0), (r2['model'], r2['fallback_attempts']))
			self.assertFalse(any(('/provider' in u for u, _ in seen)))
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		seen_profiles: list[str] = []
		# @used-by :meth:`T146.t3()`
		def _modern_extract(prompt: str, *, profile: str='semantic_compiler', timeout: float=12.0) -> dict:
			seen_profiles.append(profile)
			sha = next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), '')
			return {'catalog_sha256': 'cat123', 'cognitive_profile': profile, 'fallback_attempts': 1, 'latency_ms': 5, 'model': 'M_X', 'platform': 'antigravity', 'raw_text': json.dumps({'deltas': [], 'package_sha256': sha, 'presets': [], 'schema_version': 1})}
		with tempfile.TemporaryDirectory() as td:
			doc = PolicyCompilerService.compile_turn_policy(Path(td), 'tk1', conversation_id='c1', platform='antigravity', requests=[{'native_step': 1, 'text': 'hi'}], registry=AspectCatalog.default_registry(), extractor=SimpleNamespace(extract=_modern_extract), persist=False)
		self.assertEqual(['semantic_compiler'], seen_profiles)
		self.assertEqual(('cat123', 'semantic_compiler', 1), (doc.get('catalog_sha256'), doc.get('cognitive_profile'), doc.get('fallback_attempts')))
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		AskQuestionGate.clear_semantic_cache()
		CompletionRefusalClassifier.clear_cache()
		IssueAtomicityVerifier.clear_cache()
		seen: list[str] = []
		# @used-by :meth:`T146.t4()`
		def _ext(prompt: str, *, profile: str='semantic_compiler', timeout: float=12.0) -> dict:
			seen.append(profile)
			sha = next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), '')
			if 'ask_question' in prompt:
				body = '```json\n{"pads_with_prior_progress_before_blocker":false,"proposes_scope_deferral_or_turn_split":false,"requests_gate_waiver_or_lite":false}\n```'
			elif 'unfinished_items' in prompt:
				body = json.dumps({'has_unfulfilled_or_delegated_to_user_work': False, 'package_sha256': sha, 'schema_version': 1, 'unfinished_items': []})
			else:
				body = '```json\n' + json.dumps({'atomic': True, 'detected_tasks': [], 'package_sha256': sha, 'rationale': 'ok ```code```', 'schema_version': 1}) + '\n```'
			return {'model': 'M_FAST', 'platform': 'antigravity', 'raw_text': body}
		port = SimpleNamespace(extract=_ext)
		self.assertIsNone(AskQuestionGate(extractor=port).check('ask_question', {'questions': [{'options': ['A'], 'question': 'Pick one?'}]}, {}))
		self.assertTrue(CompletionRefusalClassifier.classify(CompletionRefusalClassifier.Input(candidate_response='Done'), extractor=port)['available'])
		self.assertTrue(IssueAtomicityVerifier.verify('Fix X', 'Single fix', {'extractor': port})['available'])
		self.assertEqual(['fast_classifier', 'fast_classifier', 'fast_classifier'], seen)
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertIn('profile', inspect.signature(PolicyExtractorPort.extract).parameters)
		self.assertIn('profile', inspect.signature(AgAdapter.extract).parameters)
		self.assertIn('profile', inspect.signature(OcAdapter.extract).parameters)
		self.assertIn('expect_json', inspect.signature(PolicyExtractorPort.extract).parameters)
		self.assertFalse(hasattr(OcAdapter, 'DEFAULT_MODEL'))
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			qstore = ModelQuarantineStore(Path(td) / 'q.json')
			calls: list[tuple[str, dict]] = []
			opener = self._ag_f_opener(calls, quota_timeout=True, bad_json_models={'MODEL_GEMINI_5_XENON_HIGH'})
			ad = AgAdapter({'csrf_token': 'tok', 'http_port': 43210, 'https_port': 43211, 'pid': 88}, _ops={'expect_json': True, 'quarantine_store': qstore})
			with patch('urllib.request.build_opener', return_value=opener):
				res = ad.extract('p1', profile='semantic_compiler')
			self.assertEqual(('MODEL_GEMINI_5_KRYPTON_MED', '{"ok":true}', 1), (res['model'], res['raw_text'], res['fallback_attempts']))
			calls_fail: list[tuple[str, dict]] = []
			opener_fail = self._ag_f_opener(calls_fail, fail_all=True)
			ad2 = AgAdapter({'csrf_token': 'tok', 'http_port': 43210, 'https_port': 43211, 'pid': 89}, _ops={'quarantine_store': qstore})
			with patch('urllib.request.build_opener', return_value=opener_fail), self.assertRaises(RuntimeError):
				ad2.extract('p2', profile='semantic_compiler')
			self.assertEqual(1, sum((1 for m, _ in calls_fail if 'GetUserStatus' == m)))
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			qstore = ModelQuarantineStore(Path(td) / 'q.json')
			seen_to: list[float] = []
			# @used-by :meth:`T146.t7()`
			def _timeout_open(_req, timeout=1.0):
				seen_to.append(float(timeout))
				raise TimeoutError('slow')
			oc = OcAdapter(service={'password': 'pw', 'url': 'http://127.0.0.1:28907'}, _ops={'quarantine_store': qstore})
			with patch('urllib.request.build_opener', return_value=SimpleNamespace(open=_timeout_open)), self.assertRaises(TimeoutError):
				oc.extract('hi', profile='fast_classifier', timeout=12.0)
			self.assertLessEqual(seen_to[0], 10.0)
			seen_oc: list[tuple[str, dict]] = []
			svc = {'password': 'pw', 'policy_model': {'id': 'm1', 'providerID': 'vendor'}, 'url': 'http://127.0.0.1:28907'}
			oc2 = OcAdapter(service=svc, model={'id': 'm1', 'providerID': 'vendor'}, _ops={'expect_json': True, 'quarantine_store': qstore})
			with patch('urllib.request.build_opener', return_value=self._oc_opener(seen_oc)):
				res = oc2.extract('hi', profile='fast_classifier')
			self.assertEqual(('vendor/live-fallback', 1), (res['model'], res['fallback_attempts']))
			self.assertEqual(1, sum((1 for _, b in seen_oc if 'model' in b)))
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`T146.t6()`
	@staticmethod
	def _ag_f_opener(calls: list[tuple[str, dict]], *, bad_json_models: set[str]=frozenset(), fail_all: bool=False, quota_timeout: bool=False) -> SimpleNamespace:
		cfgs = [
			{'label': 'Gemini 5 Xenon (High)', 'modelOrAlias': {'model': 'MODEL_GEMINI_5_XENON_HIGH'}, 'quotaInfo': {'remainingFraction': 0.9}, 'supportedThinkingLevels': ['high'], 'tagDescription': 'Fast efficient model'},
			{'label': 'Gemini 5 Krypton (Medium)', 'modelOrAlias': {'model': 'MODEL_GEMINI_5_KRYPTON_MED'}, 'quotaInfo': {'remainingFraction': 0.9}, 'supportedThinkingLevels': ['medium'], 'tagDescription': 'Fast efficient model'},
		]
		# @used-by :meth:`T146._ag_f_opener()`
		def _open(req, timeout=1.0):
			method, body = (req.full_url.rsplit('/', 1)[-1], json.loads(req.data.decode('utf-8')) if req.data else {})
			calls.append((method, body))
			if 'GetUserStatus' == method:
				raw = json.dumps({'userStatus': {'cascadeModelConfigData': {'clientModelConfigs': cfgs}}})
			elif 'RetrieveUserQuotaSummary' == method:
				if quota_timeout:
					raise TimeoutError('quota slow')
				raw = json.dumps({})
			elif fail_all:
				raise urllib.error.HTTPError(req.full_url, 500, 'Err', {}, io.BytesIO(b''))
			elif body.get('model') in bad_json_models:
				raw = json.dumps({'response': 'not valid json prose'})
			else:
				raw = json.dumps({'response': '```json\n{"ok":true}\n```'})
			return io.BytesIO(raw.encode('utf-8'))
		return SimpleNamespace(open=_open)
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`T146.t1()`
	@staticmethod
	def _ag_opener(calls: list[tuple[str, dict]], *, fail_models: set[str]) -> SimpleNamespace:
		cfgs = [
			{'label': 'Gemini 5 Xenon (High)', 'modelOrAlias': {'model': 'MODEL_GEMINI_5_XENON_HIGH'}, 'quotaInfo': {'remainingFraction': 0.9}, 'supportedThinkingLevels': ['high'], 'tagDescription': 'Fast efficient model'},
			{'label': 'Gemini 5 Krypton (Medium)', 'modelOrAlias': {'model': 'MODEL_GEMINI_5_KRYPTON_MED'}, 'quotaInfo': {'remainingFraction': 0.9}, 'supportedThinkingLevels': ['medium'], 'tagDescription': 'Fast efficient model'},
			{'label': 'Orchestrator (Carbon)', 'modelOrAlias': {'model': 'MODEL_ORCH_CARBON'}, 'quotaInfo': {'remainingFraction': 0.9}},
		]
		# @used-by :meth:`T146._ag_opener()`
		def _open(req, timeout=1.0):
			method = req.full_url.rsplit('/', 1)[-1]
			body = json.loads(req.data.decode('utf-8')) if req.data else {}
			calls.append((method, body))
			if 'GetUserStatus' == method:
				raw = json.dumps({'userStatus': {'cascadeModelConfigData': {'clientModelConfigs': cfgs}}})
			elif 'RetrieveUserQuotaSummary' == method:
				raw = json.dumps({'quotaSummary': {'groups': [{'buckets': [{'remainingFraction': 0.9, 'window': '5h'}], 'displayName': 'Gemini Models'}]}})
			elif body.get('model') in fail_models:
				raise urllib.error.HTTPError(req.full_url, 404, 'Not Found', {}, io.BytesIO(b''))
			else:
				raw = json.dumps({'response': '{"ok":true}'})
			return io.BytesIO(raw.encode('utf-8'))
		return SimpleNamespace(open=_open)
	# 2026-12-29
	# "Route daemon policy adapters and classifiers through ControlPlaneGateway":
	# https://github.com/dmitry-ai/harness/issues/1287
	# @used-by :meth:`T146.t2()`
	# @used-by :meth:`T146.t7()`
	@staticmethod
	def _oc_opener(seen: list[tuple[str, dict]]) -> SimpleNamespace:
		# @used-by :meth:`T146._oc_opener()`
		def _open(req, timeout=1.0):
			body = json.loads(req.data.decode('utf-8')) if req.data else {}
			seen.append((req.full_url, body))
			if 'model' in body or req.full_url.endswith('/generate/text'):
				raise urllib.error.HTTPError(req.full_url, 404, 'Not Found', {}, io.BytesIO(b''))
			raw = json.dumps({'data': {'model': {'id': 'live-fallback', 'providerID': 'vendor'}, 'text': '{"ok":true}'}})
			return io.BytesIO(raw.encode('utf-8'))
		return SimpleNamespace(open=_open)
if '__main__' == __name__:
	unittest.main()