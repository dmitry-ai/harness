# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.TestPolicyInvariantSpecification import TestPolicyInvariantSpecification
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
from Df.Harness.Policy.PolicyReportValidator import PolicyReportValidator
import json
import markdown_it
import tempfile
import unittest
# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
class T36(unittest.TestCase):
	_WARM = DfAnalysisValidator('# 1. W\nOk.  \n', mode='auto').validate()
	_WT = Path(__file__).resolve().parents[2]
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		s_plain = AspectSpec(id='x.plain', rule_ref='SCOPE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset(), allowed_surfaces=frozenset({'any'}), module_path='', class_name='')
		s_desc = AspectSpec(id='x.desc', rule_ref='SCOPE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, stages=frozenset(), allowed_surfaces=frozenset({'any'}), module_path='', class_name='', description='Guard sample')
		self.assertEqual('', s_plain.description)
		self.assertNotIn('description', s_plain.to_metadata())
		self.assertEqual('Guard sample', s_desc.description)
		self.assertEqual('Guard sample', s_desc.to_metadata()['description'])
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		reg = AspectCatalog.build_registry()
		waivable = reg.waivable_ids()
		for k in PreToolRegistry.BUILTIN_TOOLS_MANIFEST:
			aids = HarnessGateSpecs.aspect_ids_for_pre_tool(k)
			self.assertTrue(bool(aids) and all((aid in waivable for aid in aids)), k)
		for k in GateEnforcementPolicy.DEFERRABLE_HOOK_GATES | GateEnforcementPolicy.NON_WAIVABLE_HOOK_GATES:
			aids = HarnessGateSpecs.aspect_ids_for_hook(k)
			self.assertTrue(bool(aids) and all((aid in waivable for aid in aids)), k)
		for k in GateEnforcementPolicy.DEFERRABLE_ANSWER_GATES | GateEnforcementPolicy.NON_WAIVABLE_ANSWER_GATES:
			aids = HarnessGateSpecs.aspect_ids_for_answer(k)
			self.assertTrue(bool(aids) and all((aid in waivable for aid in aids)), k)
		for k in ('arch_audit', 'repo_link', 'rules_audit', 'xref'):
			aids = HarnessGateSpecs.aspect_ids_for_staged(k)
			self.assertTrue(bool(aids) and all((aid in waivable for aid in aids)), k)
		self.assertIn('gate.test_duration', waivable)
		self.assertEqual(('gate.test_duration', 'gate.tdd'), HarnessGateSpecs.aspect_ids_for_duration())
		self.assertTrue(all((Polarity.DEFAULT_ENFORCED == s.polarity and s.waivable and (not s.stages) and bool(s.description) for s in HarnessGateSpecs.specs())))
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		reg = AspectCatalog.build_registry()
		all_specs = reg.all_specs()
		self.assertTrue(bool(all_specs))
		non_waivable = [s.id for s in all_specs if (not s.waivable) or Polarity.HARD_INVARIANT == s.polarity]
		self.assertEqual([], non_waivable)
		empty = TurnAspectPolicy.empty()
		for aid in ('browser.user_tab_guard', 'cdp.active_port', 'code4.test_subprocess_guard', 'doc4.markdown_table.rule_file', 'file3.turn_state_perimeter', 'file6.refusal_banner', 'file6.scatter_banner', 'staged.ast_guards'):
			spec = reg.get(aid)
			self.assertIsNotNone(spec, aid)
			surf = next(iter(spec.allowed_surfaces))
			self.assertTrue(empty.is_active(spec, TargetDescriptor(surface=surf)), aid)
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		spec = AspectCatalog.build_registry().get('file6.scatter_banner')
		self.assertIsNotNone(spec)
		tgt = TargetDescriptor(surface='chat_reply')
		pol_empty = TurnAspectPolicy.empty()
		self.assertFalse(pol_empty.is_unrestricted())
		self.assertFalse(pol_empty.grants_aspect('file6.scatter_banner', 'chat_reply'))
		self.assertTrue(pol_empty.is_active(spec, tgt))
		pol_grant = TurnAspectPolicy(grants={'file6.scatter_banner': frozenset({'chat_reply'})}, policy_sha256='g1')
		self.assertTrue(pol_grant.grants_aspect('file6.scatter_banner', 'chat_reply'))
		self.assertFalse(pol_grant.is_active(spec, tgt))
		self.assertEqual('GRANT', pol_grant.applied_event(spec, tgt)['action'])
		pol_unr = TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1')
		self.assertTrue(pol_unr.is_unrestricted())
		self.assertTrue(pol_unr.grants_aspect('file6.scatter_banner', 'chat_reply'))
		self.assertFalse(pol_unr.is_active(spec, tgt))
		self.assertEqual('PRESET_UNRESTRICTED', pol_unr.applied_event(spec, tgt)['action'])
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		specs = AppRegistry.aspect_specs_for_apps(('magento',), primary=self._WT)
		self.assertEqual(('magento.foreign_vendor_patch', 'magento.vendor_patch_hygiene', 'magento.deploy_lockdown', 'magento.module_release'), tuple((s.id for s in specs)))
		self.assertTrue(all((Polarity.DEFAULT_ENFORCED == s.polarity and s.waivable and bool(s.description) for s in specs)))
		found = AppRegistry.find_aspect_spec('magento.module_release', primary=self._WT)
		self.assertIsNotNone(found)
		self.assertEqual('MAGENTO-2', found.rule_ref)
		with tempfile.TemporaryDirectory() as td:
			prim = Path(td).resolve()
			m_dir = prim / 'apps/demo'
			m_dir.mkdir(parents=True)
			for bad in ({'polarity': 'HARD_INVARIANT', 'waivable': False}, {'polarity': 'DEFAULT_ENFORCED', 'waivable': False}):
				doc = {'aspects': [{'allowed_surfaces': ['any'], 'class_name': 'X', 'id': 'demo.x', 'module_path': 'Df.Apps.Demo.X', 'rule_ref': 'DEMO-1', 'stages': ['PRE_TOOL'], **bad}], 'id': 'demo', 'schema_version': 1}
				(m_dir / 'app.json').write_text(json.dumps(doc), encoding='utf-8')
				with self.assertRaises(ValueError):
					AppRegistry.aspect_specs_for_apps(('demo',), primary=prim)
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			(proj / '\ua616').mkdir()
			(proj / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
			reg = AppRegistry.merged_registry_for_root(proj, AspectCatalog.build_registry(), primary=self._WT)
		sha = 'a' * 64
		pairs = (('code4.test_subprocess_guard', 'code_file'), ('gate.main_checkout_git_mutation', 'any'), ('magento.deploy_lockdown', 'any'), ('magento.module_release', 'any'), ('staged.ast_guards', 'any'))
		deltas = [{'action': 'GRANT', 'aspect_id': aid, 'lifetime': 'turn', 'native_step': 1, 'quote': 'cancel', 'source_kind': 'user_input', 'surfaces': [surf]} for aid, surf in pairs]
		rep = PolicyReportValidator.validate_report({'deltas': deltas, 'package_sha256': sha, 'presets': ['unrestricted'], 'schema_version': 1}, expected_package_sha256=sha, registry=reg)
		self.assertEqual(['unrestricted'], rep['presets'])
		self.assertEqual(5, len(rep['deltas']))
		with self.assertRaises(ValueError):
			PolicyReportValidator.validate_report({'deltas': [], 'package_sha256': sha, 'presets': ['bogus'], 'schema_version': 1}, expected_package_sha256=sha, registry=reg)
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		good = "class AspectCatalog:\n\t@staticmethod\n\tdef f():\n\t\treturn (AspectSpec(id='code3.test_structure_header', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False), AspectSpec(id='code4.test_quality_hygiene', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False), AspectSpec(id='code4.test_sleep_budget', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False), AspectSpec(id='code4.test_subprocess_guard', polarity=Polarity.DEFAULT_ENFORCED, waivable=True, ratchet_legacy=False))\n"
		self.assertEqual([], TestPolicyInvariantSpecification.evaluate_source(good, rel_path='scripts/Df/Harness/Aspect/AspectCatalog.py'))
		for bad in (good.replace('ratchet_legacy=False', 'ratchet_legacy=True', 1), good.replace('waivable=True', 'waivable=False', 1), good.replace('Polarity.DEFAULT_ENFORCED', 'Polarity.OPT_IN_RESTRICTION', 1)):
			self.assertTrue(bool(TestPolicyInvariantSpecification.evaluate_source(bad, rel_path='scripts/Df/Harness/Aspect/AspectCatalog.py')))
	# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			plain, mag = (base / 'plain', base / 'mag')
			(plain / '\ua616').mkdir(parents=True)
			(mag / '\ua616').mkdir(parents=True)
			(mag / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
			self.assertIsNone(AppRegistry.find_aspect_spec('magento.module_release', root=plain, primary=self._WT))
			self.assertIsNotNone(AppRegistry.find_aspect_spec('magento.module_release', root=mag, primary=self._WT))
		locked = AspectSpec(id='x.locked', rule_ref='SCOPE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=False, stages=frozenset(), allowed_surfaces=frozenset({'any'}), module_path='', class_name='')
		pol_d = TurnAspectPolicy.from_dict({'presets': ['UNRESTRICTED'], 'policy_sha256': 'u2'})
		pol_g = TurnAspectPolicy.from_digest({'presets': [' Unrestricted '], 'policy_sha256': 'u3'})
		self.assertTrue(pol_d.is_unrestricted() and pol_g.is_unrestricted())
		self.assertTrue(pol_d.is_active(locked, TargetDescriptor(surface='any')))
		self.assertIsNone(pol_d.applied_event(locked, TargetDescriptor(surface='any')))
		self.assertEqual([], DfAnalysisValidator('# H\nMove logs to `%TEMP%/x`.\n', mode='auto', turn_context={'aspect_policy': {'effective': {'grants': {'doc4.heading_numbering': ['chat_reply'], 'file6.scatter_banner': ['chat_reply']}}, 'policy_sha256': 's-3'}}).validate())