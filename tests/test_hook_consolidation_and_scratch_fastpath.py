# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = WT_ROOT / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPTS_DIR))
from Df.Harness.Hook.RulesServerGate import RulesServerGate
from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
from Df.Harness.lib import hook_markdown_ops
from agent_tools import native_profiles as native
# 2026-12-06 "Consolidate doc4-anti-slop-gate into RulesServerGate and skip scratch root scan": https://github.com/dmitry-ai/harness/issues/557
class HookConsolidationAndScratchFastpathTests(unittest.TestCase):
	# @used-by :meth:`HookConsolidationAndScratchFastpathTests.test_install_native_profiles_retires_owned_doc4_hook_and_preserves_custom_hook()`
	def _seed_primary(self, root: Path) -> Path:
		primary = root / 'primary'
		for rel in ('rules', 'skills', 'agents'):
			(primary / rel).mkdir(parents=True, exist_ok=True)
		(primary / 'rules/00-scope.md').write_text('# Scope\n', encoding='utf-8')
		(primary / 'skills/df-article').mkdir(parents=True, exist_ok=True)
		(primary / 'skills/df-article/SKILL.md').write_text('---\nname: df-article\ndescription: "Test skill"\n---\n# Article\n', encoding='utf-8')
		(primary / 'agents/worker.md').write_text('# Worker\n', encoding='utf-8')
		(primary / 'runtime.json').write_text(json.dumps({'version': 2, 'workspace_root': str(root), 'platforms': {'antigravity': {'enabled': True, 'instances': {'A6': {'enabled': True, 'home': str((root / 'A6').resolve())}}}}}), encoding='utf-8')
		return primary
	# @used-by :mod:`unittest`
	def test_canonical_hooks_and_manifest_omit_doc4_anti_slop_gate(self) -> None:
		canon = GlobalCustomizationManager.canonical_global_hooks(WT_ROOT)
		manifest = json.loads((WT_ROOT / 'platforms/antigravity/hooks.json').read_text(encoding='utf-8'))
		self.assertNotIn('doc4-anti-slop-gate', canon)
		self.assertIn('rules-and-server-gate', canon)
		self.assertIn('final-turn-gate', canon)
		self.assertIn('doc4-anti-slop-gate', GlobalCustomizationManager.RETIRED_GLOBAL_HOOKS)
		self.assertEqual(canon, manifest)
		self.assertTrue((WT_ROOT / 'scripts/check_markdown_slop.py').is_file())
	# @used-by :mod:`unittest`
	def test_install_native_profiles_retires_owned_doc4_hook_and_preserves_custom_hook(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			primary = self._seed_primary(root)
			cfg = root / 'A6/.gemini/config'
			cfg.mkdir(parents=True, exist_ok=True)
			custom_other = {'Stop': [{'type': 'command', 'command': 'python custom.py'}]}
			seeded = GlobalCustomizationManager.legacy_runner_global_hooks(primary) | {'my-custom': custom_other}
			(cfg / 'hooks.json').write_text(json.dumps(seeded), encoding='utf-8')
			res = native.install_native_profiles(('A6',), primary=primary, config_dirs={'A6': cfg}, codex_homes={})
			self.assertTrue(res['valid'], res)
			installed = json.loads((cfg / 'hooks.json').read_text(encoding='utf-8'))
			self.assertNotIn('doc4-anti-slop-gate', installed)
			self.assertIn('rules-and-server-gate', installed)
			self.assertIn('final-turn-gate', installed)
			self.assertEqual(custom_other, installed['my-custom'])
			self.assertTrue(native.install_native_profiles(('A6',), primary=primary, check=True, config_dirs={'A6': cfg}, codex_homes={})['valid'])
			cfg2 = root / 'A7/.gemini/config'
			cfg2.mkdir(parents=True, exist_ok=True)
			custom_doc4 = {'PreToolUse': [{'matcher': 'write_file', 'hooks': [{'type': 'command', 'command': 'python user_doc4.py'}]}]}
			(cfg2 / 'hooks.json').write_text(json.dumps({'doc4-anti-slop-gate': custom_doc4}), encoding='utf-8')
			res2 = native.install_native_profiles(('A7',), primary=primary, config_dirs={'A7': cfg2}, codex_homes={})
			self.assertTrue(res2['valid'], res2)
			installed2 = json.loads((cfg2 / 'hooks.json').read_text(encoding='utf-8'))
			self.assertEqual(custom_doc4, installed2.get('doc4-anti-slop-gate'))
	# @used-by :mod:`unittest`
	def test_rules_server_gate_enforces_markdown_slop_in_single_process(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			scratch_md = Path(td).resolve() / '\ua616/data/scratch/answer-deadbeef.md'
			payload = {'toolCall': {'name': 'write_file', 'args': {'Path': str(scratch_md), 'Content': 'First short sentence. Second sentence on same line.\n'}}}
			with patch.object(hook_markdown_ops, 'dfh_infer_project_root', side_effect=AssertionError('root scan must not run on scratch')):
				decision = RulesServerGate(payload).run()
			self.assertEqual('deny', decision.get('decision'), decision)
			self.assertIn('multiple sentences', str(decision.get('reason') or ''))
	# @used-by :mod:`unittest`
	def test_scratch_markdown_draft_enforces_doc4_without_root_inference_or_budget_scan(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			scratch_md = proj / '\ua616/data/scratch/answer-0123456789abcdef.md'
			normal_md = proj / 'notes.md'
			with patch.object(hook_markdown_ops, 'dfh_infer_project_root', side_effect=AssertionError('must not scan root on scratch')), patch.object(hook_markdown_ops, 'dfh_check_turn_budget_gate', side_effect=AssertionError('must not scan budget on scratch')):
				self.assertIsNone(hook_markdown_ops.dfh_check_markdown_content('Clean single sentence.  \n', path=scratch_md))
				slop = hook_markdown_ops.dfh_check_markdown_content('First short sentence. Second sentence on same line.\n', path=scratch_md)
			self.assertIsNotNone(slop)
			self.assertIn('multiple sentences', str(slop))
			with patch.object(hook_markdown_ops, 'dfh_infer_project_root', return_value=proj) as mock_root, patch.object(hook_markdown_ops, 'dfh_check_turn_budget_gate', return_value=None) as mock_budget, patch.object(hook_markdown_ops, 'dfh_check_doc_grounding_and_links', return_value=None) as mock_ground:
				self.assertIsNone(hook_markdown_ops.dfh_check_markdown_content('Clean single sentence.  \n', path=normal_md))
			mock_root.assert_called_once()
			mock_budget.assert_called_once()
			mock_ground.assert_called_once()
if '__main__' == __name__:
	unittest.main()
