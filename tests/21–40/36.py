# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
# https://github.com/dmitry-ai/harness/issues/1316
from Df.Apps.Magento.Aspect.ComposerVersionDigitsCheck import ComposerVersionDigitsCheck
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.AspectSpec import AspectSpec
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.BrowserMcpGate import BrowserMcpGate
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.JournalWriteGate import JournalWriteGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.TestPolicyInvariantSpecification import TestPolicyInvariantSpecification
from Df.Harness.Grounding.DfAnalysisValidator import DfAnalysisValidator
from Df.Harness.Hook.RulesServerGate import RulesServerGate
# 2026-12-27 "Scope PreToolUse gate pipelines under a shared TranscriptSpanReader session": https://github.com/dmitry-ai/harness/issues/1044
from Df.Harness.Hook.TranscriptSpanReader import TranscriptSpanReader
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
from Df.Harness.Policy.PolicyReportValidator import PolicyReportValidator
from Df.Harness.lib.hook_trace_cache import dfh_clear_in_process_trace_cache
from Df.Harness.lib.lite_lease import dfh_resolve_turn_lite_lease
# 2026-12-27 "Fix cold-start duration spikes in staged and policy test modules": https://github.com/dmitry-ai/harness/issues/1006
from agent_tools import failfast_gate
# 2026-12-27 "Scope PreToolUse gate pipelines under a shared TranscriptSpanReader session": https://github.com/dmitry-ai/harness/issues/1044
import importlib
import json
import markdown_it
import os
import tempfile
import unittest
# 2026-12-26 "Enable universal SCOPE-1 waivability across Harness and App aspect registries": https://github.com/dmitry-ai/harness/issues/980
class T36(unittest.TestCase):
	_W_GATES = tuple((g for g in PreToolRegistry.discover(tool_name='write_file') if g['module'] in ('agent_tools.gates.journal_write', 'agent_tools.gates.markdown_slop')))
	# 2026-12-27 "Fix cold-start duration spikes in staged and policy test modules": https://github.com/dmitry-ai/harness/issues/1006
	# 2026-12-27 "Scope PreToolUse gate pipelines under a shared TranscriptSpanReader session": https://github.com/dmitry-ai/harness/issues/1044
	_WARM = (DfAnalysisValidator('# 1. W\nOk.  \n', mode='auto').validate(), tuple((g['check']('write_file', {'Content': 'Ok.  \n', 'Path': 'x.md'}, {}) for g in _W_GATES)), PreToolRegistry.discover(tool_name='run_command'), failfast_gate.evaluate_pre_tool_use_test_failfast('run_command', {'CommandLine': 'echo ok'}), RulesServerGate({'toolCall': {'args': {'CommandLine': 'echo ok'}, 'name': 'run_command'}}).run(), *(importlib.import_module(m) for m in ('agent_tools.trace_event_cache', 'Df.Harness.Gate.RepoOwnershipSpecification', 'Df.Harness.Git.RepoGate', 'Df.Harness.Hook.ActiveSegmentCache', 'Df.Harness.Issue.IssueFirstBgScanner', 'Df.Harness.Issue.IssueFirstCheckpointStore', 'Df.Harness.Issue.IssueFirstPreToolReceipt', 'Df.Harness.Receipt.ExecutionReceiptRepository', 'Df.Harness.Tdd.CodeClassifier')))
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
		# 2026-12-27 "Implement PhpTestHygieneCheck Magento app aspect": https://github.com/dmitry-ai/harness/issues/1020
		# 2026-12-27 "Magento DI/ABI compatibility": https://github.com/dmitry-ai/harness/issues/1084
		# 2026-12-28
		# "Enforce SCOPE-1 gating for privileged magento-deploy flags and setup:db:status classification":
		# https://github.com/dmitry-ai/harness/issues/1158
		# RATCHET-OK: Issue #1158 adds registered waivable Magento aspect magento.env_config_transfer (priority 132) to apps/magento/app.json
		# 2026-12-30
		# "Enforce shared module scope for Magento core di.xml bindings":
		# https://github.com/dmitry-ai/harness/issues/1328
		# RATCHET-OK: Issue #1328 adds registered waivable Magento aspect magento.core_fix_module_scope (priority 147) to apps/magento/app.json
		# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
		# https://github.com/dmitry-ai/harness/issues/1316
		# RATCHET-OK: Issue #1316 adds registered waivable Magento aspect magento.composer_version_digits (priority 136) to apps/magento/app.json
		# 2026-12-30
		# "Enforce Magento module mirroring and optional-module compatibility":
		# https://github.com/dmitry-ai/harness/issues/1333
		# RATCHET-OK: Issue #1333 adds registered waivable Magento aspect magento.module_mirror_compat (priority 148) to apps/magento/app.json
		# 2026-12-30
		# "Enforce mage2pro/core reuse-first policy and 3x-in-5-years helper uniqueness gate":
		# https://github.com/dmitry-ai/harness/issues/1336
		# RATCHET-OK: Issue #1336 adds registered waivable Magento aspect magento.core_reuse_first (priority 149) to apps/magento/app.json
		# 2026-12-30
		# "Enforce inline 130-column PHPDoc @var placement and Interface|Implementation unions":
		# https://github.com/dmitry-ai/harness/issues/1386
		# RATCHET-OK: Issue #1386 adds registered waivable Magento aspect magento.php_doc_style (priority 150) to apps/magento/app.json
		# 2026-12-30 "Fix brittle positional Magento aspect assertions in T16 and T36":
		# https://github.com/dmitry-ai/harness/issues/1417
		by_id, prios = ({s.id: s for s in specs}, tuple((s.priority for s in specs)))
		self.assertTrue(bool(specs) and len(by_id) == len(specs) and prios == tuple(sorted(prios)) and ComposerVersionDigitsCheck.ASPECT_ID in by_id and all((Polarity.DEFAULT_ENFORCED == s.polarity and s.waivable and bool(s.description) and ((not s.stages) or bool(s.module_path)) for s in specs)))
		self.assertEqual(('Df.Apps.Magento.Aspect.MagentoEnvConfigTransferCheck', 'Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck', 'Df.Apps.Magento.Aspect.MagentoModuleMirrorCompatCheck', 'Df.Apps.Magento.Aspect.MagentoCoreReuseCheck'), tuple((by_id[k].module_path for k in ('magento.env_config_transfer', 'magento.core_fix_module_scope', 'magento.module_mirror_compat', 'magento.core_reuse_first'))))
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
			(proj / 'ꘖ').mkdir()
			(proj / 'ꘖ/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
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
			(plain / 'ꘖ').mkdir(parents=True)
			(mag / 'ꘖ').mkdir(parents=True)
			(mag / 'ꘖ/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
			self.assertIsNone(AppRegistry.find_aspect_spec('magento.module_release', root=plain, primary=self._WT))
			self.assertIsNotNone(AppRegistry.find_aspect_spec('magento.module_release', root=mag, primary=self._WT))
		locked = AspectSpec(id='x.locked', rule_ref='SCOPE-1', polarity=Polarity.DEFAULT_ENFORCED, waivable=False, stages=frozenset(), allowed_surfaces=frozenset({'any'}), module_path='', class_name='')
		pol_d = TurnAspectPolicy.from_dict({'presets': ['UNRESTRICTED'], 'policy_sha256': 'u2'})
		pol_g = TurnAspectPolicy.from_digest({'presets': [' Unrestricted '], 'policy_sha256': 'u3'})
		self.assertTrue(pol_d.is_unrestricted() and pol_g.is_unrestricted())
		self.assertTrue(pol_d.is_active(locked, TargetDescriptor(surface='any')))
		self.assertIsNone(pol_d.applied_event(locked, TargetDescriptor(surface='any')))
		self.assertEqual([], DfAnalysisValidator('# H\nMove logs to `%TEMP%/x`.\n', mode='auto', turn_context={'aspect_policy': {'effective': {'grants': {'doc4.heading_numbering': ['chat_reply'], 'file6.scatter_banner': ['chat_reply']}}, 'policy_sha256': 's-3'}}).validate())
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		res = PolicyPromptBuilder.build(AspectCatalog.build_registry(), [{'native_step': 1, 'text': 'cancel all gates'}])
		self.assertIn('unrestricted', res['prompt'])
		raw_json = res['prompt'].split('INPUT_JSON:\n', 1)[1]
		entries = {it['id']: it for it in json.loads(raw_json)['waivable_aspects']}
		self.assertIn('description', entries['gate.subprocess_hygiene'])
		self.assertTrue(bool(entries['gate.subprocess_hygiene']['description']))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			tdir = proj / 'ꘖ/data/turns'
			tdir.mkdir(parents=True)
			(proj / 'ꘖ/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
			cid, tk = ('11111111-1111-4111-8111-111111111111', 'tk-live-1')
			ap = {'effective': {'grants': {'magento.module_release': ['any']}, 'restrictions': {}}, 'policy_sha256': 'p1', 'presets': []}
			(tdir / f'{tk}.json').write_text(json.dumps({'aspect_policy': ap, 'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, cid, {'conversation_id': cid, 'role': 'primary', 'turn_key': tk})
			self.assertFalse(StageAdapter.allows_aspect_for_turn('magento.module_release', 'any', root=proj, policy=TurnAspectPolicy.empty()))
			self.assertTrue(StageAdapter.allows_aspect_for_turn('magento.module_release', 'any', root=proj, policy=TurnAspectPolicy(grants={'magento.module_release': frozenset({'any'})}, policy_sha256='m1')))
			live = StageAdapter.resolve_live_policy(proj, conversation_id=cid)
			self.assertTrue(live.grants_aspect('magento.module_release', 'any'))
			self.assertFalse(StageAdapter.resolve_live_policy(proj, conversation_id='22222222-2222-4222-8222-222222222222').grants_aspect('magento.module_release', 'any'))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		self.assertIn('app_aspects', GateEnforcementPolicy.DEFERRABLE_PRE_TOOL_MODULES)
		empty = TurnAspectPolicy.empty()
		unr = TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1')
		self.assertFalse(GateEnforcementPolicy.allows_pre_tool_module('subprocess_hygiene', empty))
		self.assertTrue(GateEnforcementPolicy.allows_pre_tool_module('subprocess_hygiene', TurnAspectPolicy(grants={'gate.subprocess_hygiene': frozenset({'any'})}, policy_sha256='g1')))
		self.assertTrue(GateEnforcementPolicy.allows_hook_gate('test_failfast', TurnAspectPolicy(grants={'gate.test_failfast': frozenset({'any'})}, policy_sha256='g2')))
		self.assertTrue(GateEnforcementPolicy.allows_answer_gate('scatter_banner', TurnAspectPolicy(grants={'file6.scatter_banner': frozenset({'any'})}, policy_sha256='g3')))
		self.assertTrue(GateEnforcementPolicy.allows_staged_gate('arch_audit', unr))
		self.assertTrue(GateEnforcementPolicy.is_unrestricted_lease({'mode': 'unrestricted'}))
		self.assertFalse(GateEnforcementPolicy.is_unrestricted_lease({'mode': 'lite'}))
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td).resolve()
			cid, tk = ('11111111-1111-4111-8111-111111111111', 'tk-unr-1')
			(tdir / f'{tk}.json').write_text(json.dumps({'aspect_policy': {'policy_sha256': 'u9', 'presets': ['unrestricted']}, 'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
			lease = dfh_resolve_turn_lite_lease(tdir, cid, tk, allow_prepared=False, require_on_disk_turn=True)
			self.assertTrue(None is not lease and 'unrestricted' == lease['mode'])
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		# 2026-12-31
		# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
		# https://github.com/dmitry-ai/harness/issues/1552
		args = {'CommandLine': 'echo a >con'}
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
			self.assertEqual('deny', PreToolRegistry().run('run_command', args, {}, record_stall=False)['decision'])
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(grants={'gate.subprocess_hygiene': frozenset({'any'})}, policy_sha256='s1')):
			self.assertEqual('allow', PreToolRegistry().run('run_command', args, {}, record_stall=False)['decision'])
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u1')):
			self.assertEqual('allow', PreToolRegistry().run('run_command', args, {}, record_stall=False)['decision'])
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		pay = {'cwd': str(self._WT), 'toolCall': {'args': {'CommandLine': 'echo ok && pytest tests/1–20/1.py'}, 'name': 'run_command'}}
		pay_rew = {'cwd': str(self._WT), 'toolCall': {'args': {'CommandLine': 'pytest tests/1–20/1.py'}, 'name': 'run_command'}}
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
			# 2026-12-31
			# "Rewrite compound test commands in FailfastGate":
			# https://github.com/dmitry-ai/harness/issues/1548
			res_cmp = RulesServerGate(pay).run()
			self.assertTrue('allow' == res_cmp['decision'] and 'overwrite' in res_cmp)
			self.assertIn('overwrite', RulesServerGate(pay_rew).run())
		for pol in (TurnAspectPolicy(grants={'gate.test_failfast': frozenset({'any'})}, policy_sha256='f1'), TurnAspectPolicy(presets=frozenset({'unrestricted'}), policy_sha256='u2')):
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol):
				res = RulesServerGate(pay).run()
				self.assertEqual('allow', res['decision'])
				self.assertNotIn('overwrite', res)
				self.assertNotIn('overwrite', RulesServerGate(pay_rew).run())
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		b_args = {'Path': str(self._WT / 'mcp_config.json'), 'Content': '{"chrome-devtools":{"args":["--autoConnect"]}}'}
		j_path = str(self._WT / 'ꙮ/≺/1–20/1.md')
		t_path = str(self._WT / 'ꘖ/data/turns/x.json')
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
			self.assertIsNotNone(BrowserMcpGate().check('write_file', b_args, {'cwd': str(self._WT)}))
			self.assertIsNotNone(JournalWriteGate().check('write_file', {'Path': j_path, 'Content': 'x'}, {'cwd': str(self._WT)}))
			self.assertIsNotNone(JournalWriteGate().check('write_file', {'Path': t_path, 'Content': '{}'}, {'cwd': str(self._WT)}))
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(grants={'browser.mcp_config_autoconnect': frozenset({'any'}), 'file3.turn_state_perimeter': frozenset({'any'}), 'gate.journal_write': frozenset({'any'})}, policy_sha256='g9')):
			self.assertIsNone(BrowserMcpGate().check('write_file', b_args, {'cwd': str(self._WT)}))
			self.assertIsNone(JournalWriteGate().check('write_file', {'Path': j_path, 'Content': 'x'}, {'cwd': str(self._WT)}))
			self.assertIsNone(JournalWriteGate().check('write_file', {'Path': t_path, 'Content': '{}'}, {'cwd': str(self._WT)}))
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		self.assertTrue(GateEnforcementPolicy.allows_answer_gate('scatter_banner', TurnAspectPolicy(grants={'file6.scatter_banner': frozenset({'chat_reply'})}, policy_sha256='g4')))
		self.assertTrue(GateEnforcementPolicy.allows_answer_gate('heading_numbering', TurnAspectPolicy(grants={'doc4.heading_numbering': frozenset({'chat_reply'})}, policy_sha256='g5')))
		self.assertTrue(GateEnforcementPolicy.allows_pre_tool_module('code_style', TurnAspectPolicy(grants={'gate.code_style': frozenset({'code_file'})}, policy_sha256='g6'), surface='code_file'))
		self.assertFalse(GateEnforcementPolicy.allows_pre_tool_module('code_style', TurnAspectPolicy(grants={'gate.code_style': frozenset({'code_file'})}, policy_sha256='g6'), surface='markdown_file'))
		self.assertTrue(GateEnforcementPolicy.allows_hook_gate('test_failfast', TurnAspectPolicy(grants={'gate.test_failfast': frozenset({'shell'})}, policy_sha256='g7'), surface='shell'))
		b_args = {'Path': str(self._WT / 'mcp_config.json'), 'Content': '{"chrome-devtools":{"args":["--autoConnect"]}}'}
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(grants={'gate.browser_mcp': frozenset({'code_file'})}, policy_sha256='b1')):
			self.assertIsNone(BrowserMcpGate().check('write_file', b_args, {'cwd': str(self._WT)}))
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(grants={'gate.browser_mcp': frozenset({'shell'})}, policy_sha256='b2')):
			self.assertIsNotNone(BrowserMcpGate().check('write_file', b_args, {'cwd': str(self._WT)}))
		with tempfile.TemporaryDirectory() as td:
			tdir, cid, tk = (Path(td).resolve(), '11111111-1111-4111-8111-111111111111', 'tk-unr-2')
			(tdir / f'{tk}.json').write_text(json.dumps({'aspect_policy': {'policy_sha256': 'u9', 'presets': ['unrestricted']}, 'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
			for sidecar_st in ('active', 'revoked'):
				(tdir / f'{tk}-lite-override.json').write_text(json.dumps({'conversation_id': cid, 'mode': 'lite', 'schema_version': 1, 'status': sidecar_st, 'turn_key': tk}), encoding='utf-8')
				lease = dfh_resolve_turn_lite_lease(tdir, cid, tk, allow_prepared=False, require_on_disk_turn=True)
				self.assertTrue(None is not lease and 'unrestricted' == lease['mode'])
	# 2026-12-26 "Wire SCOPE-1 policy overrides into PreToolUse and hook gate pipelines": https://github.com/dmitry-ai/harness/issues/983
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		# 2026-12-31
		# "Retire shell AST perimeter blocking in JournalWriteGate":
		# https://github.com/dmitry-ai/harness/issues/1531
		t_args = {'Path': str(self._WT / 'ꘖ/data/turns/evil.json'), 'Content': '{}'}
		j_args = {'Path': str(self._WT / 'ꙮ/≺/1–20/1.md'), 'Content': 'x'}
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(grants={'file3.journal_required': frozenset({'any'})}, policy_sha256='j1')):
			self.assertIsNotNone(JournalWriteGate().check('write_file', t_args, {'cwd': str(self._WT)}))
		with patch.object(PreToolRegistry, 'discover', return_value=self._W_GATES):
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(grants={'file3.turn_state_perimeter': frozenset({'any'})}, policy_sha256='p1')):
				self.assertEqual('deny', PreToolRegistry().run('write_file', j_args, {'cwd': str(self._WT)}, record_stall=False)['decision'])
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(grants={'gate.journal_write': frozenset({'markdown_file'})}, policy_sha256='p2')):
				self.assertEqual('allow', PreToolRegistry().run('write_file', j_args, {'cwd': str(self._WT)}, record_stall=False)['decision'])
			with tempfile.TemporaryDirectory() as td:
				tdir, sdir = (Path(td).resolve() / 'ꘖ/data/turns', Path(td).resolve() / 'ꘖ/data/scratch')
				tdir.mkdir(parents=True)
				sdir.mkdir(parents=True)
				w_args = {'Content': '| a | b |\n| --- | --- |\n| 1 | 2 |\n', 'Path': str(sdir / 'answer-tk-scratch-1.md')}
				w_pay = {'cwd': str(Path(td).resolve()), 'toolCall': {'args': w_args, 'name': 'write_file'}}
				(tdir / 'tk-scratch-1.json').write_text(json.dumps({'aspect_policy': {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 's0'}, 'key': 'tk-scratch-1', 'status': 'open'}), encoding='utf-8')
				self.assertEqual('deny', PreToolRegistry().run('write_file', w_args, w_pay, record_stall=False)['decision'])
				(tdir / 'tk-scratch-1.json').write_text(json.dumps({'aspect_policy': {'effective': {'grants': {'gate.markdown_slop': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 's1'}, 'key': 'tk-scratch-1', 'status': 'open'}), encoding='utf-8')
				self.assertEqual('allow', PreToolRegistry().run('write_file', w_args, w_pay, record_stall=False)['decision'])
	# 2026-12-27 "Scope PreToolUse gate pipelines under a shared TranscriptSpanReader session": https://github.com/dmitry-ai/harness/issues/1044
	# @used-by :mod:`unittest`
	def t17(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tx = (Path(td).resolve() / 'transcript_full.jsonl')
			tx.write_text('{"step_index":0,"type":"USER_INPUT","content":"hi"}\n', encoding='utf-8')
			seen: list = []
			gate = lambda name, args, pay: (seen.append(TranscriptSpanReader.get_session_handle(tx)) and None)
			gates = [{'check': gate, 'module': 'x.g1', 'name': 'G1', 'priority': 1, 'tools': None}, {'check': gate, 'module': 'x.g2', 'name': 'G2', 'priority': 2, 'tools': None}]
			pay = {'cwd': str(Path(td).resolve()), 'transcriptPath': str(tx)}
			with patch.object(PreToolRegistry, 'discover', return_value=gates):
				self.assertEqual('allow', PreToolRegistry().run('write_file', {'Path': str(Path(td) / 'a.py')}, pay, record_stall=False)['decision'])
				self.assertEqual('allow', PreToolRegistry().run('bash', {'command': 'echo ok'}, pay, record_stall=False)['decision'])
				with patch('Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_telemetry', side_effect=lambda *_a, **_k: seen.append(TranscriptSpanReader.get_session_handle(tx))):
					self.assertEqual('allow', RulesServerGate({**pay, 'toolCall': {'args': {'Path': str(Path(td) / 'a.py')}, 'name': 'write_file'}}).run()['decision'])
			self.assertTrue(None is not seen[0] and seen[0] is seen[1] and seen[0].closed)
			self.assertTrue(None is not seen[2] and seen[2] is seen[3] and seen[2].closed)
			self.assertTrue(None is not seen[4] and seen[4] is seen[5] and seen[4] is seen[6] and seen[4].closed)
			self.assertIsNone(TranscriptSpanReader.get_session_handle(tx))
	# 2026-12-27 "Scope PreToolUse gate pipelines under a shared TranscriptSpanReader session": https://github.com/dmitry-ai/harness/issues/1044
	# @used-by :mod:`unittest`
	def t18(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root, cid = (Path(td).resolve(), '11111111-1111-4111-8111-111111111118')
			repo, turns, tx = (root / 'repo', root / 'ꘖ/data/turns', root / f'ag/brain/{cid}/.system_generated/logs/transcript_full.jsonl')
			for d in (repo / '.git/refs/heads', turns, tx.parent):
				d.mkdir(parents=True)
			(repo / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/acme/demo.git\n', encoding='utf-8')
			tx.write_text('\n'.join((json.dumps(r) for r in ({'content': 'go', 'created_at': '2026-12-27T01:00:00+00:00', 'step_index': 0, 'type': 'USER_INPUT'}, {'created_at': '2026-12-27T01:00:01+00:00', 'step_index': 1, 'tool_calls': [{'args': {'Content': 'x = 1', 'Path': str(repo / 'a.py')}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'ok', 'step_index': 2, 'type': 'GENERIC'}))) + '\n', encoding='utf-8')
			(turns / 'execution-receipts.jsonl').write_text(json.dumps({'actor_conversation_id': cid, 'conversation_id': cid, 'kind': 'issue_first_pretool', 'resolved_targets': [{'classification': 'production', 'path': str(repo / 'a.py'), 'rel_path': 'a.py', 'repo_root': str(repo), 'repo_slug': 'acme/demo'}], 'target_path': str(repo / 'a.py'), 'tool': 'write_file', 'ts': '2026-12-27T01:00:01+00:00', 'turn_key': 'tk-s'}) + '\n', encoding='utf-8')
			pay, opens, norm_tx, real_open = ({'conversationId': cid, 'cwd': str(root), 'transcriptPath': str(tx), 'turn_key': 'tk-s'}, [0], os.path.normcase(str(tx.resolve())), open)
			cnt_open = lambda p, *a, **k: (opens.__setitem__(0, opens[0] + (1 if os.path.normcase(str(Path(p).resolve())) == norm_tx else 0)) or real_open(p, *a, **k))
			with patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': str(turns)}), patch('Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.resolve_turn_binding', return_value=(cid, turns, 'tk-s')):
				IssueFirstPreToolEvaluator.extract_antigravity_events(tx, cwd=root, payload=pay, turn_key='tk-s', turns_dir=turns)
				tx.write_text(tx.read_text(encoding='utf-8') + json.dumps({'step_index': 3, 'tool_calls': [{'args': {'Path': str(repo / 'a.py')}, 'name': 'read_file'}], 'type': 'PLANNER_RESPONSE'}) + '\n' + json.dumps({'content': 'r', 'step_index': 4, 'type': 'GENERIC'}) + '\n', encoding='utf-8')
				dfh_clear_in_process_trace_cache()
				with patch('Df.Harness.Hook.TranscriptSpanReader.open', side_effect=cnt_open, create=True), patch('Df.Harness.lib.hook_trace_cache.open', side_effect=cnt_open, create=True):
					evs, _ = IssueFirstPreToolEvaluator.extract_antigravity_events(tx, cwd=root, payload=pay, turn_key='tk-s', turns_dir=turns)
			self.assertEqual((1, 1), (len(evs), opens[0]))
			self.assertIsNone(TranscriptSpanReader.get_session_handle(tx))