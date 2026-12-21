# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = WT_ROOT / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPTS_DIR))
from Df.Harness.Runtime.LauncherRenderer import LauncherRenderer
from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
from Df.Harness.lib import hook_pre_invocation_ops, runtime_launcher_templates
from agent_tools import native_profiles as native
# 2026-12-06 "Enable Python 3.15 lazy_imports flag on hook and launcher boundaries": https://github.com/dmitry-ai/harness/issues/558
class Python315LazyImportsLaunchersTests(unittest.TestCase):
	# @used-by :meth:`Python315LazyImportsLaunchersTests.test_install_native_profiles_upgrades_pre_lazy_current_matcher_hooks_without_conflict()`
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
	def test_canonical_hooks_manifest_git_wrapper_runner_and_pre_invocation_emit_lazy_imports(self) -> None:
		prefix = runtime_launcher_templates.dfh_python_cmd_prefix()
		expected_prefix = 'python -X lazy_imports=all' if (3, 15) <= sys.version_info[:2] else 'python'
		self.assertEqual(expected_prefix, prefix)
		canon = GlobalCustomizationManager.canonical_global_hooks(WT_ROOT)
		manifest = json.loads((WT_ROOT / 'platforms/antigravity/hooks.json').read_text(encoding='utf-8'))
		self.assertEqual(canon, manifest)
		self.assertEqual(f'{expected_prefix} harness_hook_runner.py check_rules_and_server_gate.py', canon['rules-and-server-gate']['PreToolUse'][0]['hooks'][0]['command'])
		self.assertEqual(f'{expected_prefix} harness_hook_runner.py check_pre_invocation.py', canon['final-turn-gate']['PreInvocation'][0]['command'])
		self.assertEqual(f'{expected_prefix} harness_hook_runner.py check_stop_gate.py', canon['final-turn-gate']['Stop'][0]['command'])
		wrapper = runtime_launcher_templates.dfh_git_hook_shell_wrapper('pre-commit')
		self.assertIn(f'{expected_prefix} "$LAUNCHER" --hook pre-commit "$@"', wrapper)
		runner_src = LauncherRenderer(WT_ROOT, kind='hook_runner').run()
		# 2026-12-21 "Stage runtime snapshot before ff-merge and unify launcher watchdog": https://github.com/dmitry-ai/harness/issues/801
		self.assertNotIn('import subprocess', runner_src)
		self.assertNotIn('_CHILD_RUNPY', runner_src)
		# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
		msg = hook_pre_invocation_ops.dfh_format_turn_begin_message(WT_ROOT, {'turn_key': 'a' * 40, 'conversation_id': '11111111-2222-4333-8444-555555555555'})['injectSteps'][0]['systemMessage']['systemMessage']
		self.assertIn('answer_prepare_cmd=python ', msg)
		self.assertNotIn('answer_prepare_cmd=python -X lazy_imports=all ', msg)
	# @used-by :mod:`unittest`
	def test_install_native_profiles_upgrades_pre_lazy_current_matcher_hooks_without_conflict(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			primary = self._seed_primary(root)
			cfg = root / 'A6/.gemini/config'
			cfg.mkdir(parents=True, exist_ok=True)
			custom_other = {'Stop': [{'type': 'command', 'command': 'python custom.py'}]}
			pre_lazy = GlobalCustomizationManager.pre_lazy_global_hooks(primary) | {'my-custom': custom_other}
			(cfg / 'hooks.json').write_text(json.dumps(pre_lazy), encoding='utf-8')
			res = native.install_native_profiles(('A6',), primary=primary, config_dirs={'A6': cfg}, codex_homes={})
			self.assertTrue(res['valid'], res)
			self.assertEqual([], res['issues'])
			installed = json.loads((cfg / 'hooks.json').read_text(encoding='utf-8'))
			canon = GlobalCustomizationManager.canonical_global_hooks(primary)
			self.assertEqual(canon['rules-and-server-gate'], installed['rules-and-server-gate'])
			self.assertEqual(canon['final-turn-gate'], installed['final-turn-gate'])
			self.assertEqual(custom_other, installed['my-custom'])
			self.assertTrue(native.install_native_profiles(('A6',), primary=primary, check=True, config_dirs={'A6': cfg}, codex_homes={})['valid'])
			self.assertNotIn('|schedule', GlobalCustomizationManager.legacy_runner_global_hooks(WT_ROOT)['rules-and-server-gate']['PreToolUse'][0]['matcher'])
	# @used-by :mod:`unittest`
	def test_python_lazy_import_helpers_gate_on_python_315(self) -> None:
		self.assertEqual((), runtime_launcher_templates.dfh_python_lazy_import_args((3, 14, 9)))
		self.assertEqual('python', runtime_launcher_templates.dfh_python_cmd_prefix((3, 14, 9)))
		self.assertEqual(('-X', 'lazy_imports=all'), runtime_launcher_templates.dfh_python_lazy_import_args((3, 15, 0)))
		self.assertEqual('python -X lazy_imports=all', runtime_launcher_templates.dfh_python_cmd_prefix((3, 15, 0)))
		self.assertEqual(('-X', 'lazy_imports=all'), runtime_launcher_templates.dfh_python_lazy_import_args((3, 15, 2)))
		self.assertEqual('python -X lazy_imports=all', runtime_launcher_templates.dfh_python_cmd_prefix((3, 15, 2)))
if '__main__' == __name__:
	unittest.main()
