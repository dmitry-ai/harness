# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Config.NativeProfile.Plan import Plan
from Df.Harness.Gate.HookManifestOverlapSpecification import HookManifestOverlapSpecification
from Df.Harness.Hook.PostToolDeltaHook import PostToolDeltaHook
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
from Df.Harness.Issue.IssueFirstReceiptReconciler import IssueFirstReceiptReconciler
from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
from Df.Harness.lib.native_ag_plan import _merge_ag_hooks, _populate_ag_shared_outputs
from Df.Harness.lib.native_links import dfh_json_bytes
import re
import tempfile
import unittest
# 2026-12-29
# "Widen Antigravity PreToolUse hook matcher with legacy upgrade parity":
# https://github.com/dmitry-ai/harness/issues/1199
class T121(unittest.TestCase):
	_REQUIRED_TOOLS = ('apply_patch', 'ask_question', 'bash', 'default_api:read_file', 'default_api:view_file', 'edit', 'edit_file', 'exec_command', 'invoke_subagent', 'mcp_chrome_new_page', 'multi_replace_file_content', 'patch', 'read', 'read_file', 'replace_file_content', 'run_command', 'schedule', 'send_message', 'shell', 'view_file', 'write', 'write_file', 'write_to_file')
	_UNRELATED_TOOLS = ('list_resources', 'read_file_extra', 'search_web', 'update_focus')
	# 2026-12-29
	# "Widen Antigravity PreToolUse hook matcher with legacy upgrade parity":
	# https://github.com/dmitry-ai/harness/issues/1199
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		hooks = GlobalCustomizationManager.canonical_global_hooks()
		matcher = hooks['rules-and-server-gate']['PreToolUse'][0]['matcher']
		pat = re.compile(f'^(?:{matcher})$')
		for tool in self._REQUIRED_TOOLS:
			self.assertIsNotNone(pat.match(tool), tool)
		for tool in self._UNRELATED_TOOLS:
			self.assertIsNone(pat.match(tool), tool)
		gcm_src = (Path(__file__).resolve().parents[2] / HookManifestOverlapSpecification.GLOBAL_CUSTOMIZATION_PATH).read_text(encoding='utf-8')
		self.assertEqual([], HookManifestOverlapSpecification.evaluate_global_customization_source(gcm_src))
		self.assertEqual([], HookManifestOverlapSpecification.evaluate_manifest_json(dfh_json_bytes(hooks).decode('utf-8')))
	# 2026-12-29
	# "Widen Antigravity PreToolUse hook matcher with legacy upgrade parity":
	# https://github.com/dmitry-ai/harness/issues/1199
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tmp = Path(td).resolve()
			legacy = GlobalCustomizationManager.legacy_matcher_global_hooks(tmp)
			old_m = legacy['rules-and-server-gate']['PreToolUse'][0]['matcher']
			self.assertEqual(30, legacy['rules-and-server-gate']['PreToolUse'][0]['hooks'][0]['timeout'])
			self.assertNotIn('view_file', old_m)
			plan, profile = (Plan(), {'hook_hashes': {}})
			plan.details['ag'] = {'added_entries': [], 'added_hooks': []}
			hooks = dict(legacy)
			_merge_ag_hooks(plan, 'ag', tmp / 'hooks.json', hooks, tmp, tmp, {}, profile)
			self.assertEqual([], plan.issues)
			self.assertIn('rules-and-server-gate', plan.details['ag']['added_hooks'])
			self.assertEqual(GlobalCustomizationManager.canonical_global_hooks(tmp)['rules-and-server-gate'], hooks['rules-and-server-gate'])
			custom = {'rules-and-server-gate': {'PreToolUse': [{'matcher': 'custom_only', 'hooks': [{'type': 'command', 'command': 'python custom.py', 'timeout': 30}]}]}}
			plan_c = Plan()
			plan_c.details['ag'] = {'added_entries': [], 'added_hooks': []}
			_merge_ag_hooks(plan_c, 'ag', tmp / 'hooks.json', custom, tmp, tmp, {}, {'hook_hashes': {}})
			self.assertEqual(1, len(plan_c.issues))
			self.assertEqual('custom_only', custom['rules-and-server-gate']['PreToolUse'][0]['matcher'])
	# 2026-12-31
	# "Widen Antigravity shell hook matchers with legacy parity":
	# https://github.com/dmitry-ai/harness/issues/1493
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		hooks = GlobalCustomizationManager.canonical_global_hooks()
		pre_pat = re.compile(f"^(?:{hooks['rules-and-server-gate']['PreToolUse'][0]['matcher']})$")
		post_pat = re.compile(f"^(?:{hooks['post-tool-delta-receipt']['PostToolUse'][0]['matcher']})$")
		for tool in ('bash', 'exec', 'exec_command', 'run_command', 'shell'):
			self.assertIsNotNone(pre_pat.match(tool), tool)
			self.assertIsNotNone(post_pat.match(tool), tool)
		with tempfile.TemporaryDirectory() as td:
			tmp = Path(td).resolve()
			legacy = GlobalCustomizationManager.legacy_pre_exec_matcher_global_hooks(tmp)
			plan, profile = (Plan(), {'hook_hashes': {}})
			plan.details['ag'] = {'added_entries': [], 'added_hooks': []}
			merged = dict(legacy)
			_merge_ag_hooks(plan, 'ag', tmp / 'hooks.json', merged, tmp, tmp, {}, profile)
			self.assertEqual([], plan.issues)
			self.assertEqual(hooks['rules-and-server-gate'], merged['rules-and-server-gate'])
			self.assertEqual(hooks['post-tool-delta-receipt'], merged['post-tool-delta-receipt'])
	# 2026-12-31
	# "Widen Antigravity shell hook matchers with legacy parity":
	# https://github.com/dmitry-ai/harness/issues/1493
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		expected = frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'})
		self.assertEqual(expected, PostToolDeltaHook.SHELL_TOOLS)
		self.assertEqual(expected, IssueFirstPreToolReceipt.SHELL_TOOLS)
		self.assertEqual(expected, IssueFirstReceiptReconciler.SHELL_TOOLS)
	# 2026-12-31
	# "Add manage_task and manage_subagents to Antigravity PreToolUse matcher":
	# https://github.com/dmitry-ai/harness/issues/1571
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		hooks = GlobalCustomizationManager.canonical_global_hooks()
		pre_pat = re.compile(f"^(?:{hooks['rules-and-server-gate']['PreToolUse'][0]['matcher']})$")
		for tool in ('manage_subagents', 'manage_task'):
			self.assertIsNotNone(pre_pat.match(tool), tool)
		self.assertIsNone(pre_pat.match('update_focus'))
		# RATCHET-OK: Resolve arch-auditor F1 in T121::t5 (#1571) by replacing live repo hooks.json read with hermetic _populate_ag_shared_outputs emission
		with tempfile.TemporaryDirectory() as td:
			tmp = Path(td).resolve()
			emitted: dict = {}
			_populate_ag_shared_outputs(emitted, tmp, tmp, {})
			hooks_raw = emitted[tmp / HookManifestOverlapSpecification.HOOKS_JSON_PATH]
			self.assertEqual(dfh_json_bytes(GlobalCustomizationManager.canonical_global_hooks(tmp)).decode('utf-8'), hooks_raw)
			self.assertEqual([], HookManifestOverlapSpecification.evaluate_manifest_json(hooks_raw))
			legacy = GlobalCustomizationManager.legacy_pre_wait_matcher_global_hooks(tmp)
			plan, profile = (Plan(), {'hook_hashes': {}})
			plan.details['ag'] = {'added_entries': [], 'added_hooks': []}
			merged = dict(legacy)
			_merge_ag_hooks(plan, 'ag', tmp / 'hooks.json', merged, tmp, tmp, {}, profile)
			self.assertEqual(([], hooks['rules-and-server-gate']), (plan.issues, merged['rules-and-server-gate']))