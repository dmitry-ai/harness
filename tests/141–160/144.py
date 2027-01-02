# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import json
import tempfile
import unittest
# 2026-12-29
# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
# https://github.com/dmitry-ai/harness/issues/1286
class T144(unittest.TestCase):
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		from Df.Harness.Model.CapabilityModelRanker import CapabilityModelRanker
		from Df.Harness.Model.CognitiveProfile import CognitiveProfile
		from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
		cfg = self._runtime_cfg()
		cat = LiveModelCatalog.from_antigravity(self._synthetic_status(), quota_summary=self._synthetic_quota(0.85, 0.80))
		sem = CapabilityModelRanker.rank(cat, CognitiveProfile.for_name('semantic_compiler', config=cfg))
		fast = CapabilityModelRanker.rank(cat, CognitiveProfile.for_name('fast_classifier', config=cfg))
		self.assertEqual(['MODEL_LITHIUM_HIGH', 'MODEL_BERYLLIUM_MED', 'MODEL_BORON_LOW', 'MODEL_TITANIUM_HIGH'], [e.model_id for e in sem])
		self.assertEqual(['MODEL_BERYLLIUM_MED', 'MODEL_BORON_LOW', 'MODEL_LITHIUM_HIGH', 'MODEL_TITANIUM_HIGH'], [e.model_id for e in fast])
		ids = {e.model_id for e in sem}
		self.assertFalse('MODEL_PRECURSOR_OLD' in ids or 'MODEL_ORCH_THORIUM' in ids or 'MODEL_DEPLETED' in ids)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
		from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
		st = self._synthetic_status()
		c1 = LiveModelCatalog.from_antigravity(st, quota_summary=self._synthetic_quota(0.90, 0.80))
		c2 = LiveModelCatalog.from_antigravity(st, quota_summary=self._synthetic_quota(0.25, 0.40))
		self.assertEqual(c1.catalog_sha256, c2.catalog_sha256)
		st2 = json.loads(json.dumps(st))
		st2['userStatus']['cascadeModelConfigData']['clientModelConfigs'][0]['label'] = 'Lithium 2 (High)'
		c3 = LiveModelCatalog.from_antigravity(st2, quota_summary=self._synthetic_quota(0.90, 0.80))
		self.assertNotEqual(c1.catalog_sha256, c3.catalog_sha256)
		with tempfile.TemporaryDirectory() as td:
			store = ModelQuarantineStore(Path(td) / 'q.json')
			k1 = store.build_key(store.make_instance_key(pid=42), c1.catalog_sha256, 'semantic_compiler')
			k3 = store.build_key(store.make_instance_key(pid=42), c3.catalog_sha256, 'semantic_compiler')
			store.save_candidates(k1, ['MODEL_LITHIUM_HIGH', 'MODEL_BERYLLIUM_MED'], now=100.0)
			self.assertEqual(['MODEL_LITHIUM_HIGH', 'MODEL_BERYLLIUM_MED'], store.load_candidates(k1))
			self.assertIsNone(store.load_candidates(k3))
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		from Df.Harness.Model.CapabilityModelRanker import CapabilityModelRanker
		from Df.Harness.Model.CognitiveProfile import CognitiveProfile
		from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
		from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
		from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
		with tempfile.TemporaryDirectory() as td:
			store = ModelQuarantineStore(Path(td) / 'q.json')
			prof = CognitiveProfile.for_name('semantic_compiler', config=self._runtime_cfg())
			cat = LiveModelCatalog.from_antigravity(self._synthetic_status(), quota_summary=self._synthetic_quota(0.85, 0.80))
			cands = CapabilityModelRanker.rank(cat, prof)
			calls: list[str] = []
			# @used-by :meth:`T144.t3()`
			def _run(entry, _rem):
				calls.append(entry.model_id)
				if 'MODEL_LITHIUM_HIGH' == entry.model_id:
					raise RuntimeError('HTTP 404 model retired')
				return (entry.model_id, '```json\n{"ok":true}\n```')
			gw = ControlPlaneGateway(quarantine=store, now_fn=lambda: 1000.0)
			res = gw.execute(cands, _run, {'catalog': cat, 'expect_json': True, 'instance_key': 'pid:99', 'profile': prof, 'timeout': 5.0})
			self.assertEqual(('MODEL_BERYLLIUM_MED', '{"ok":true}', 1, 'semantic_compiler', 'antigravity'), (res['model'], res['raw_text'], res['fallback_attempts'], res['cognitive_profile'], res['platform']))
			self.assertEqual(['MODEL_LITHIUM_HIGH', 'MODEL_BERYLLIUM_MED'], calls)
			res2 = gw.execute(cands, _run, {'catalog': cat, 'expect_json': True, 'instance_key': 'pid:99', 'profile': prof, 'timeout': 5.0})
			self.assertEqual(('MODEL_BERYLLIUM_MED', 0), (res2['model'], res2['fallback_attempts']))
			self.assertEqual(['MODEL_LITHIUM_HIGH', 'MODEL_BERYLLIUM_MED', 'MODEL_BERYLLIUM_MED'], calls)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		from Df.Harness.Model.CapabilityModelRanker import CapabilityModelRanker
		from Df.Harness.Model.CognitiveProfile import CognitiveProfile
		from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
		from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
		from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
		cat_oc = LiveModelCatalog.from_opencode({'policy_model': {'id': 'lithium-med', 'providerID': 'vendor-x'}, 'url': 'http://127.0.0.1:28907'})
		self.assertEqual(['vendor-x/lithium-med', ''], [e.model_id for e in cat_oc.entries])
		ikey = ModelQuarantineStore.make_instance_key(base_url='http://127.0.0.1:28907')
		self.assertTrue(ikey.startswith('url:'))
		cfg = self._runtime_cfg()
		cfg['control_plane']['profiles']['fast_classifier']['explicit_pins'] = ['MODEL_TITANIUM_HIGH']
		cat_ag = LiveModelCatalog.from_antigravity(self._synthetic_status(), quota_summary=self._synthetic_quota(0.85, 0.80))
		ranked = CapabilityModelRanker.rank(cat_ag, CognitiveProfile.for_name('fast_classifier', config=cfg))
		self.assertEqual('MODEL_TITANIUM_HIGH', ranked[0].model_id)
		legacy_stub = SimpleNamespace(extract=lambda p, timeout=12.0: {'model': 'legacy', 'raw_text': p})
		modern_stub = SimpleNamespace(extract=lambda p, *, profile='semantic_compiler', timeout=12.0: {'model': profile, 'raw_text': p})
		self.assertEqual('legacy', ControlPlaneGateway.invoke_extractor(legacy_stub, 'hi', profile='fast_classifier')['model'])
		self.assertEqual('fast_classifier', ControlPlaneGateway.invoke_extractor(modern_stub, 'hi', profile='fast_classifier')['model'])
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		from Df.Harness.Model.CognitiveProfile import CognitiveProfile
		from Df.Harness.Runtime.SettingsLoader import SettingsLoader
		rt_path = Path(__file__).resolve().parents[2] / 'runtime.json'
		cfg = SettingsLoader(rt_path).run()
		sem = CognitiveProfile.for_name('semantic_compiler', config=cfg)
		fast = CognitiveProfile.for_name('fast_classifier', config=cfg)
		self.assertEqual(('economy', ('high', 'medium'), False), (sem.preferred_tier, sem.preferred_thinking_levels, sem.allow_orchestrator))
		self.assertEqual(('economy', ('medium', 'low'), False), (fast.preferred_tier, fast.preferred_thinking_levels, fast.allow_orchestrator))
		self.assertEqual(9.0, float(CognitiveProfile.control_plane_config(cfg).get('denial_refresh_timeout_s', 0.0)))
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		from Df.Harness.Model.CapabilityModelRanker import CapabilityModelRanker
		from Df.Harness.Model.CognitiveProfile import CognitiveProfile
		from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
		q_multi = {'quota_summary': {'response': {'groups': [{'buckets': [{'bucketId': 'gemini-5h', 'remainingFraction': 0.95, 'window': '5h'}, {'bucketId': 'gemini-weekly', 'remainingFraction': 0.90, 'window': 'weekly'}], 'label': 'Gemini Models'}, {'buckets': [{'bucketId': 'claude-5h', 'remainingFraction': 0.01, 'window': '5h'}], 'label': 'Claude and GPT'}]}}}
		st = {'userStatus': {'cascadeModelConfigData': {'clientModelConfigs': [{'label': 'Gemini Adaptive', 'modelOrAlias': {'model': 'M_GEM'}, 'quotaInfo': {'remainingFraction': 0.9}, 'supportedThinkingLevels': ['high', 'medium', 'low'], 'tagDescription': 'Fast efficient model'}, {'label': 'Claude Old', 'modelOrAlias': {'model': 'M_CLAUDE'}, 'quotaInfo': {'remainingFraction': 0.9}}, {'label': 'Precursor X', 'modelOrAlias': {'model': 'M_PREC'}, 'quotaInfo': {'remainingFraction': 0.05}, 'tagDescription': 'Precursor model'}, {'label': 'Edge Floor', 'modelOrAlias': {'model': 'M_EDGE'}, 'quotaInfo': {'remainingFraction': 0.05}, 'tagDescription': 'Fast efficient model'}]}}}
		cat = LiveModelCatalog.from_antigravity(st, quota_summary=q_multi)
		by_id = {e.model_id: e for e in cat.entries}
		self.assertEqual(('', 0.9, 0.01), (by_id['M_GEM'].thinking_level, by_id['M_GEM'].quota_fraction_5h, by_id['M_CLAUDE'].quota_fraction_5h))
		fast = CapabilityModelRanker.rank(cat, CognitiveProfile.for_name('fast_classifier', config=self._runtime_cfg()))
		self.assertEqual(['M_GEM', 'M_EDGE'], [e.model_id for e in fast])
		low_cat = LiveModelCatalog(platform='antigravity', entries=(LiveModelCatalog.Entry(model_id='M_PREC', tag_description='precursor', quota_fraction_5h=0.01), LiveModelCatalog.Entry(model_id='M_LIVE', quota_fraction_5h=0.01)), catalog_sha256='x')
		self.assertEqual(['M_LIVE'], [e.model_id for e in CapabilityModelRanker.rank(low_cat, CognitiveProfile.for_name('fast_classifier', config=self._runtime_cfg()))])
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		from Df.Harness.Model.CognitiveProfile import CognitiveProfile
		from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
		from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
		from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
		self.assertEqual('{"code":"```py\\nx=1\\n```"}', ControlPlaneGateway.strip_json_fences('```json\n{"code":"```py\\nx=1\\n```"}\n```'))
		with tempfile.TemporaryDirectory() as td:
			store = ModelQuarantineStore(Path(td) / 'q.json')
			ticks = iter([100.0, 100.5, 106.0])
			cat = LiveModelCatalog(platform='antigravity', entries=(LiveModelCatalog.Entry(model_id='M1'), LiveModelCatalog.Entry(model_id='M2')), catalog_sha256='abc')
			prof = CognitiveProfile.for_name('fast_classifier', config=self._runtime_cfg())
			gw = ControlPlaneGateway(config={'control_plane': {'quarantine_ttl_seconds': 42.0}}, now_fn=lambda: 500.0, quarantine=store)
			with patch('Df.Harness.Model.ControlPlaneGateway.time.monotonic', side_effect=lambda: next(ticks, 106.0)):
				with self.assertRaises(RuntimeError):
					gw.execute(cat.entries, lambda _e, _r: (_ for _ in ()).throw(TimeoutError('slow')), {'catalog': cat, 'instance_key': 'p:1', 'profile': prof, 'timeout': 5.0})
			q_key = store.build_key('p:1', 'abc', 'fast_classifier')
			self.assertEqual({'M1'}, store.load_active_quarantine(q_key, now=510.0))
			self.assertEqual(set(), store.load_active_quarantine(q_key, now=543.0))
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
		with tempfile.TemporaryDirectory() as td:
			qpath = Path(td) / 'q.json'
			cands = {f'k_{66 - i:03d}': {'models': [f'm{i}'], 'updated_at': 100.0 + i} for i in range(64)}
			qpath.write_text(json.dumps({'candidates': cands, 'quarantine': {'bad_k': {'M_BAD': {'cooldown_until': 'corrupted', 'reason': 'x'}}}, 'schema_version': 1}), encoding='utf-8')
			store = ModelQuarantineStore(qpath)
			store.save_candidates('k_001', ['m65'], now=165.0)
			self.assertIsNone(store.load_candidates('k_066'))
			self.assertEqual(['m65'], store.load_candidates('k_001'))
			self.assertEqual(set(), store.load_active_quarantine('bad_k', now=10.0))
			self.assertEqual({}, store.snapshot(now=10.0)['active_quarantine'])
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
		q_disp = {'quotaSummary': {'groups': [{'buckets': [{'remainingFraction': 0.88, 'window': '5h'}], 'displayName': 'Gemini Models'}, {'buckets': [{'remainingFraction': 0.02, 'window': '5h'}], 'displayName': 'Claude and GPT'}]}}
		st1 = {'userStatus': {'cascadeModelConfigData': {'clientModelConfigs': [{'label': 'Gemini Future', 'modelOrAlias': {'model': 'M_GEM'}, 'quotaInfo': {'remainingFraction': 0.9}}, {'label': 'Claude Future', 'modelOrAlias': {'model': 'M_CL'}, 'quotaInfo': {'remainingFraction': 0.9}}]}}}
		by1 = {e.model_id: e.quota_fraction_5h for e in LiveModelCatalog.from_antigravity(st1, quota_summary=q_disp).entries}
		self.assertEqual({'M_CL': 0.02, 'M_GEM': 0.88}, by1)
		q_sib = {'quotaSummary': {'groups': [{'buckets': [{'remainingFraction': 0.01, 'window': '5h'}], 'displayName': 'Gemini Pro', 'modelIds': ['MODEL_GEMINI_PRO']}, {'buckets': [{'remainingFraction': 0.90, 'window': '5h'}], 'displayName': 'Gemini Flash', 'modelIds': ['MODEL_GEMINI_FLASH']}]}}
		st2 = {'userStatus': {'cascadeModelConfigData': {'clientModelConfigs': [{'label': 'Gemini Pro', 'modelOrAlias': {'model': 'MODEL_GEMINI_PRO'}, 'quotaInfo': {'remainingFraction': 0.9}}, {'label': 'Gemini Flash', 'modelOrAlias': {'model': 'MODEL_GEMINI_FLASH'}, 'quotaInfo': {'remainingFraction': 0.9}}]}}}
		by2 = {e.model_id: e.quota_fraction_5h for e in LiveModelCatalog.from_antigravity(st2, quota_summary=q_sib).entries}
		self.assertEqual({'MODEL_GEMINI_FLASH': 0.9, 'MODEL_GEMINI_PRO': 0.01}, by2)
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		from Df.Harness.Model.ControlPlaneGateway import ControlPlaneGateway
		from Df.Harness.Model.LiveModelCatalog import LiveModelCatalog
		from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
		self.assertTrue(ModelQuarantineStore().snapshot()['store_path'].endswith(ModelQuarantineStore.FILENAME))
		with tempfile.TemporaryDirectory() as td:
			store = ModelQuarantineStore(Path(td) / 'q.json')
			gw = ControlPlaneGateway(quarantine=store, now_fn=lambda: 100.0)
			cat = LiveModelCatalog.from_antigravity(self._synthetic_status(), quota_summary=self._synthetic_quota(0.85, 0.80))
			prof, ranked = gw.resolve_candidates(cat, 'semantic_compiler', 'pid:7', config=self._runtime_cfg())
			self.assertEqual(('semantic_compiler', 'MODEL_LITHIUM_HIGH'), (prof.name, ranked[0].model_id))
			self.assertEqual([e.model_id for e in ranked], store.load_candidates(store.build_key('pid:7', cat.catalog_sha256, 'semantic_compiler')))
	# 2027-01-02
	# "Route Harness store paths and ModelQuarantineStore to V3 contours (Slice R1)":
	# https://github.com/dmitry-ai/harness/issues/1697
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t11(self) -> None:
		from Df.Harness.Model.ModelQuarantineStore import ModelQuarantineStore
		from Df.Harness.lib.path_resolve import dfh_load_registry
		reg = dfh_load_registry(Path(__file__).resolve().parents[2] / 'paths.json')
		rv, hs = (reg.resolved_variables, reg.harness_stores)
		upw = next(iter(reg.workspace_overrides.values()))
		self.assertTrue(rv['HARNESS_DATA_DIR'].endswith('/ꘖ/Ⰿ/♕') and rv['HARNESS_KB_DIR'].endswith('/ꘖ/Ⰿ/♕/KB') and rv['HARNESS_EVIDENCE_DIR'].endswith('/ꘖ/Ⰿ/♕/KB/Evidence') and rv['HARNESS_TEMP_DIR'].endswith('/ꘖ/♺'))
		self.assertTrue(hs['browser_locks_dir'].endswith('/ꘖ/♺/locks/browser') and upw['browser_locks_dir'].endswith('/ꘖ/♺/locks/browser') and hs['cleanup_lock'].endswith('/ꘖ/♺/locks/cleanup.lock'))
		with patch('Df.Harness.Model.ModelQuarantineStore.dfh_var_value', side_effect=lambda k: rv[k]):
			self.assertTrue(ModelQuarantineStore().snapshot()['store_path'].endswith('/ꘖ/♺/' + ModelQuarantineStore.FILENAME))
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`T144.t1()`
	# @used-by :meth:`T144.t10()`
	# @used-by :meth:`T144.t3()`
	# @used-by :meth:`T144.t4()`
	# @used-by :meth:`T144.t6()`
	# @used-by :meth:`T144.t7()`
	@staticmethod
	def _runtime_cfg() -> dict:
		base = {'allow_orchestrator': False, 'exclude_tag_markers': ['precursor', 'deprecated', 'legacy', 'retired'], 'explicit_pins': [], 'min_remaining_quota_fraction': 0.05, 'preferred_tier': 'economy'}
		return {'control_plane': {'denial_refresh_timeout_s': 9.0, 'profiles': {'fast_classifier': {**base, 'preferred_thinking_levels': ['medium', 'low'], 'timeout_seconds': 10.0}, 'semantic_compiler': {**base, 'preferred_thinking_levels': ['high', 'medium'], 'timeout_seconds': 12.0}}, 'quarantine_ttl_seconds': 300.0}}
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`T144.t1()`
	# @used-by :meth:`T144.t10()`
	# @used-by :meth:`T144.t2()`
	# @used-by :meth:`T144.t3()`
	# @used-by :meth:`T144.t4()`
	@staticmethod
	def _synthetic_quota(g5: float, gwk: float) -> dict:
		return {'quota_summary': {'response': {'groups': [{'buckets': [{'bucketId': '5h', 'remainingFraction': g5, 'window': '5h'}, {'bucketId': 'weekly', 'remainingFraction': gwk, 'window': 'weekly'}], 'label': 'Primary Models'}]}}}
	# 2026-12-29
	# "Implement model-agnostic ControlPlaneGateway, LiveModelCatalog, and CapabilityModelRanker core":
	# https://github.com/dmitry-ai/harness/issues/1286
	# @used-by :meth:`T144.t1()`
	# @used-by :meth:`T144.t10()`
	# @used-by :meth:`T144.t2()`
	# @used-by :meth:`T144.t3()`
	# @used-by :meth:`T144.t4()`
	@staticmethod
	def _synthetic_status() -> dict:
		cfgs = [
			{'label': 'Lithium (High)', 'modelOrAlias': {'model': 'MODEL_LITHIUM_HIGH'}, 'quotaInfo': {'remainingFraction': 0.8}, 'supportedThinkingLevels': ['high', 'medium'], 'tagDescription': 'Fast efficient model'},
			{'label': 'Beryllium (Medium)', 'modelOrAlias': {'model': 'MODEL_BERYLLIUM_MED'}, 'quotaInfo': {'remainingFraction': 0.8}, 'supportedThinkingLevels': ['medium', 'low'], 'tagDescription': 'Fast efficient model'},
			{'label': 'Boron (Low)', 'modelOrAlias': {'model': 'MODEL_BORON_LOW'}, 'quotaInfo': {'remainingFraction': 0.8}, 'supportedThinkingLevels': ['low'], 'tagDescription': 'Fast efficient model'},
			{'label': 'OldOne (Low)', 'modelOrAlias': {'model': 'MODEL_PRECURSOR_OLD'}, 'quotaInfo': {'remainingFraction': 0.9}, 'tagDescription': 'The precursor to Lithium'},
			{'label': 'Orchestrator (Thorium)', 'modelOrAlias': {'model': 'MODEL_ORCH_THORIUM'}, 'quotaInfo': {'remainingFraction': 0.9}},
			{'label': 'Depleted (High)', 'modelOrAlias': {'model': 'MODEL_DEPLETED'}, 'quotaInfo': {'remainingFraction': 0.01}, 'tagDescription': 'Fast efficient model'},
			{'label': 'Titanium (High)', 'modelOrAlias': {'model': 'MODEL_TITANIUM_HIGH'}, 'quotaInfo': {'remainingFraction': 0.9}, 'supportedThinkingLevels': ['high'], 'tagDescription': 'Flagship frontier model'},
		]
		sorts = [{'groups': [{'modelLabels': ['Titanium (High)']}, {'modelLabels': ['Lithium (High)', 'Beryllium (Medium)', 'Boron (Low)', 'Depleted (High)']}]}]
		return {'userStatus': {'cascadeModelConfigData': {'clientModelConfigs': cfgs, 'clientModelSorts': sorts}}}
if '__main__' == __name__:
	unittest.main()