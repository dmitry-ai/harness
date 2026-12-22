# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest import mock
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WT_ROOT / 'scripts'))
# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
class ArchStrategistRoleAndEnvelopeTests(unittest.TestCase):
	# @used-by :meth:`ArchStrategistRoleAndEnvelopeTests.test_02_doctor_auditor_validates_read_only_strategist_on_antigravity_and_opencode()`
	@staticmethod
	def _seed_ag_primary(root: Path, strat_text: str | None) -> Path:
		prim = root / 'ag-prim'
		for sub in ('agents', 'rules', 'scripts', 'skills/upwork-init/references'):
			(prim / sub).mkdir(parents=True, exist_ok=True)
		(prim / 'agents/arch-auditor.md').write_text('---\nname: arch-auditor\ntools: [read_file, run_command, manage_task]\nexcludeDefaultComponents: true\nsubagent: true\nmainAgent: false\n---\nBody\n', encoding='utf-8')
		if None is not strat_text:
			(prim / 'agents/arch-strategist.md').write_text(strat_text, encoding='utf-8')
		(prim / 'rules/00-scope.md').write_text('---\ntrigger: always_on\n---\n# Scope\n', encoding='utf-8')
		(prim / 'scripts/README-agent-tools.md').write_text('# Tools\n', encoding='utf-8')
		(prim / 'skills/upwork-init/references/workflow.md').write_text('# Workflow\n', encoding='utf-8')
		cfg = {'version': 2, 'workspace_root': str(root), 'platforms': {'antigravity': {'surface': 'antigravity-ui', 'roles': {'AA': {'agent': 'self'}, 'ARCH': {'agent': 'arch-auditor', 'selection': 'parent'}, 'STRATEGIST': {'agent': 'arch-strategist', 'selection': 'parent'}}, 'subagents': {'selection': 'parent'}, 'delegation': {'tool': 'invoke_subagent'}}}}
		(prim / 'runtime.json').write_text(json.dumps(cfg), encoding='utf-8')
		return prim
	# @used-by :mod:`unittest`
	def test_01_native_role_and_codex_generate_read_only_arch_strategist_across_three_platforms(self) -> None:
		from Df.Harness.Arch.NativeRole import NativeRole
		from Df.Harness.lib.native_ag_plan import dfh_role_values, dfh_shared_native_outputs
		from Df.Harness.lib.native_links import PURPOSES
		self.assertIn('STRATEGIST', PURPOSES)
		self.assertTrue(NativeRole.codex_protocol_path(WT_ROOT, 'STRATEGIST').endswith('agents/arch-strategist-protocol.md'))
		rt = json.loads((WT_ROOT / 'runtime.json').read_text(encoding='utf-8'))
		for plat in ('antigravity', 'codex', 'opencode'):
			self.assertEqual('arch-strategist', (rt['platforms'][plat]['roles'].get('STRATEGIST') or {}).get('agent'))
		self.assertIn('STRATEGIST', [r for r, _, _, _ in dfh_role_values(WT_ROOT)])
		shared = dfh_shared_native_outputs(WT_ROOT)
		ag_p = WT_ROOT / 'agents/arch-strategist.md'
		oc_p = WT_ROOT / 'platforms/opencode/agents/arch-strategist.md'
		cx_p = WT_ROOT / 'platforms/codex/agents/arch-strategist.toml'
		for p in (ag_p, oc_p, cx_p):
			self.assertIn(p, shared)
			self.assertEqual(shared[p], p.read_text(encoding='utf-8'))
		self.assertIn('excludeDefaultComponents: true\n', shared[ag_p])
		self.assertIn('tools: [read_file, run_command, manage_task]\n', shared[ag_p])
		self.assertNotIn('write_file', shared[ag_p])
		self.assertIn('arch-pivot-input', shared[ag_p])
		self.assertIn('action: edit\n    resource: "*"\n    effect: deny', shared[oc_p])
		self.assertIn('action: subagent\n    resource: "*"\n    effect: deny', shared[oc_p])
		self.assertIn('arch-strategist-protocol.md', shared[cx_p])
		self.assertIn('StrategicPivotReport', (WT_ROOT / 'agents/arch-strategist-protocol.md').read_text(encoding='utf-8'))
		self.assertIn('scoped_boundary_ruling', (WT_ROOT / 'agents/arch-protocol.md').read_text(encoding='utf-8'))
	# @used-by :mod:`unittest`
	def test_02_doctor_auditor_validates_read_only_strategist_on_antigravity_and_opencode(self) -> None:
		from Df.Harness.Arch.NativeRole import NativeRole
		from Df.Harness.Upwork.DoctorAuditor import DoctorAuditor
		with tempfile.TemporaryDirectory() as td:
			root = Path(td)
			good_ag = '---\nname: arch-strategist\ntools: [read_file, run_command, manage_task]\nexcludeDefaultComponents: true\nsubagent: true\nmainAgent: false\n---\nBody\n'
			prim_ok = self._seed_ag_primary(root / 'ok', good_ag)
			res_ok = DoctorAuditor(prim_ok, check_global_fn=lambda **_kw: {'valid': True, 'issues': []}).audit()
			self.assertTrue(res_ok['arch_strategist']['checked'])
			self.assertTrue(res_ok['arch_strategist']['valid'], res_ok['arch_strategist'])
			self.assertTrue(res_ok['valid'])
			prim_miss = self._seed_ag_primary(root / 'miss', None)
			res_miss = DoctorAuditor(prim_miss, check_global_fn=lambda **_kw: {'valid': True, 'issues': []}).audit()
			self.assertFalse(res_miss['arch_strategist']['valid'])
			self.assertFalse(res_miss['valid'])
			prim_wr = self._seed_ag_primary(root / 'wr', '---\nname: arch-strategist\ntools: [read_file, write_file, run_command]\nsubagent: true\nmainAgent: false\n---\nBody\n')
			res_wr = DoctorAuditor(prim_wr, check_global_fn=lambda **_kw: {'valid': True, 'issues': []}).audit()
			self.assertFalse(res_wr['arch_strategist']['valid'])
			oc_prim = root / 'oc-prim'
			(oc_prim / 'platforms/opencode/agents').mkdir(parents=True)
			oc_cfg = {'default_platform': 'opencode', 'platforms': {'opencode': {'adapter': 'opencode', 'surface': 'opencode-ui', 'roles': {'ARCH': {'agent': 'arch-auditor', 'selection': 'parent'}, 'STRATEGIST': {'agent': 'arch-strategist', 'selection': 'parent'}}, 'subagents': {'selection': 'parent'}, 'delegation': {'tool': 'subagent'}}}, 'version': 2, 'workspace_root': str(root)}
			(oc_prim / 'runtime.json').write_text(json.dumps(oc_cfg), encoding='utf-8')
			outs: dict[Path, str] = {}
			NativeRole.populate_opencode(outs, oc_prim, WT_ROOT, oc_cfg['platforms']['opencode'])
			for p, txt in outs.items():
				p.write_text(txt, encoding='utf-8')
			with mock.patch('agent_tools.rules_manifest.validate_shared_rules_for_doctor', return_value=([], {}, {})), mock.patch('agent_tools.path_registry.paths_report', return_value={'discovered_overlays': [], 'issues': [], 'registry_file': 'paths.json', 'valid': True}), mock.patch('agent_tools.path_registry.load_registry', return_value={}):
				oc_ok = DoctorAuditor(oc_prim, settings_fn=lambda *a: oc_cfg, platform_settings_fn=lambda *a: oc_cfg['platforms']['opencode'], check_global_fn=lambda **k: {'git_ignore': {}, 'valid': True}).audit()
				self.assertTrue(oc_ok['arch_strategist']['valid'], oc_ok['arch_strategist'])
				(oc_prim / 'platforms/opencode/agents/arch-strategist.md').write_text('---\nname: arch-strategist\nmode: subagent\npermissions:\n  - action: edit\n    resource: "*"\n    effect: allow\n  - action: subagent\n    resource: "*"\n    effect: deny\n  - action: shell\n    resource: "*"\n    effect: allow\n  - action: read\n    resource: "*"\n    effect: allow\n---\nBody\n', encoding='utf-8')
				oc_bad = DoctorAuditor(oc_prim, settings_fn=lambda *a: oc_cfg, platform_settings_fn=lambda *a: oc_cfg['platforms']['opencode'], check_global_fn=lambda **k: {'git_ignore': {}, 'valid': True}).audit()
				self.assertFalse(oc_bad['arch_strategist']['valid'])
				self.assertFalse(oc_bad['valid'])
	# @used-by :mod:`unittest`
	def test_03_pivot_prompt_envelope_specification_enforces_strict_template_and_320_char_cap(self) -> None:
		from Df.Harness.Arch.PivotPromptEnvelopeSpecification import PivotPromptEnvelopeSpecification
		pkg = '\ua616/data/arch-reviews/packages/pivot-0123456789ab.json'
		good = PivotPromptEnvelopeSpecification.build_prompt('C:/work/proj', pkg)
		self.assertLessEqual(len(good), PivotPromptEnvelopeSpecification.MAX_PROMPT_CHARS)
		self.assertEqual([], PivotPromptEnvelopeSpecification.issues(good))
		self.assertTrue(bool(PivotPromptEnvelopeSpecification.issues(good + ' I think Strategy pattern is better here.')))
		self.assertTrue(bool(PivotPromptEnvelopeSpecification.issues('Please redesign this module without pivot input.')))
		self.assertTrue(bool(PivotPromptEnvelopeSpecification.issues(f'Run arch-pivot-input on C:/work/proj --package {pkg} and return bare JSON StrategicPivotReport\nExtra line')))
		self.assertTrue(bool(PivotPromptEnvelopeSpecification.issues('Run arch-pivot-input on ' + ('a/' * 180) + f' --package {pkg} and return bare JSON StrategicPivotReport')))
		self.assertTrue(bool(PivotPromptEnvelopeSpecification.issues(f'Run arch-pivot-input on "C:/work/proj; keep parser" --package {pkg} and return bare JSON StrategicPivotReport.')))
		self.assertTrue(bool(PivotPromptEnvelopeSpecification.issues(f'Run arch-pivot-input on C:/work/proj --package "keep parser {pkg}" and return bare JSON StrategicPivotReport.')))
	# @used-by :mod:`unittest`
	def test_04_review_prompt_pre_tool_gate_enforces_strategist_envelope_across_surfaces_and_hook_budget(self) -> None:
		from Df.Harness.Arch.PivotPromptEnvelopeSpecification import PivotPromptEnvelopeSpecification
		from Df.Harness.Gate.ReviewPromptPreToolGate import ReviewPromptPreToolGate
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		from agent_tools.gates import review_prompt as rp_plugin
		pkg = '\ua616/data/arch-reviews/packages/pivot-abcdef012345.json'
		good = PivotPromptEnvelopeSpecification.build_prompt('C:/work/proj', pkg)
		bad = good + ' Parent note: keep existing parser.'
		gate = ReviewPromptPreToolGate()
		self.assertEqual('strategist', ReviewPromptPreToolGate.classify_review_kind({'TypeName': 'arch-strategist', 'Prompt': good}))
		self.assertIsNone(ReviewPromptPreToolGate.classify_review_kind({'TypeName': 'self', 'Prompt': f'Implement builder for {pkg}'}))
		self.assertIsNone(gate.check('invoke_subagent', {'TypeName': 'self', 'Prompt': f'Implement builder for {pkg}'}))
		self.assertIsNone(gate.check('subagent', {'subagent_type': 'code-worker', 'prompt': f'Implement builder for {pkg}'}))
		self.assertIsNotNone(rp_plugin.check('subagent', {'subagent_type': 'arch-strategist', 'prompt': 'Free-form narrative without package path'}))
		self.assertIsNone(gate.check('invoke_subagent', {'TypeName': 'arch-strategist', 'Prompt': good}))
		self.assertIsNotNone(gate.check('invoke_subagent', {'TypeName': 'arch-strategist', 'Prompt': bad}))
		self.assertIsNone(gate.check('subagent', {'subagent_type': 'arch-strategist', 'prompt': good}))
		self.assertIsNotNone(gate.check('subagent', {'subagent_type': 'arch-strategist', 'prompt': bad}))
		self.assertIsNone(gate.check('send_message', {'Message': good, 'Recipient': '22222222-2222-4222-8222-222222222222'}))
		self.assertIsNotNone(gate.check('send_message', {'Message': bad, 'Recipient': '22222222-2222-4222-8222-222222222222'}))
		self.assertIsNone(gate.check('send_message', {'Message': bad, 'Recipient': '11111111-1111-4111-8111-111111111111'}, {'parentConversationId': '11111111-1111-4111-8111-111111111111'}))
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, ['scripts/Df/Harness/Gate/ReviewPromptPreToolGate.py', 'scripts/agent_tools/gates/review_prompt.py']))
if '__main__' == __name__:
	unittest.main()
