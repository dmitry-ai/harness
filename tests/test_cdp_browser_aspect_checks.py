# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Decompose CDP and browser MCP guards into atomic AspectCatalog checks":
# https://github.com/dmitry-ai/harness/issues/870
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import sys
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_HARD_IDS = ('cdp.active_port', 'cdp.cookie_storage', 'cdp.loopback_script', 'browser.mcp_config_autoconnect', 'browser.user_tab_guard')
_WAIVABLE_IDS = ('cdp.windows_lnk_max_path', 'browser.profile_access')
_FAKE_PERIM = {'active_port_files': ['c:/users/demo/appdata/local/google/chrome/user data/devtoolsactiveport', 'c:/custom/chrome/local state'], 'ports': [9222], 'profile_dirs': ['c:/users/demo/appdata/local/google/chrome/user data']}
# @used-by :meth:`CdpBrowserAspectChecksTests.test_02_cdp_hard_invariants_cannot_be_waived_and_windows_lnk_is_waivable()`
# @used-by :meth:`CdpBrowserAspectChecksTests.test_03_secondary_profile_grant_and_traversal_and_write_hardening()`
# @used-by :meth:`CdpBrowserAspectChecksTests.test_04_browser_mcp_hard_invariants_lazy_selector_and_hot_hook_budgets()`
def _eval_pre_tool(aspect_ids, tool_name: str, args: dict, *, policy=None, cwd: str='', payload_extra: dict | None=None) -> dict:
	from Df.Harness.Aspect.AspectCatalog import AspectCatalog
	from Df.Harness.Aspect.GateEngine import GateEngine
	from Df.Harness.Aspect.StageAdapter import StageAdapter
	from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
	pol = policy if None is not policy else TurnAspectPolicy.empty()
	pay: dict = {'toolCall': {'args': args, 'name': tool_name}}
	if cwd:
		pay['cwd'] = cwd
	if payload_extra:
		pay.update(payload_extra)
	tgt, ctx = StageAdapter.for_pre_tool(pay, policy=pol)
	return GateEngine(AspectCatalog.sub_registry(aspect_ids)).evaluate(ctx.stage, tgt, ctx, pol)
# @used-by :mod:`unittest`
class CdpBrowserAspectChecksTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_aspect_catalog_registers_cdp_and_browser_specs_with_hard_invariants_excluded_from_policy_schema(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.Polarity import Polarity
		from Df.Harness.Policy.PolicyPromptBuilder import PolicyPromptBuilder
		from Df.Harness.Policy.PolicyReportValidator import PolicyReportValidator
		check_mods = ('Df.Harness.Aspect.Checks.CdpActivePortCheck', 'Df.Harness.Aspect.Checks.CdpCookieStorageCheck', 'Df.Harness.Aspect.Checks.CdpLoopbackScriptCheck', 'Df.Harness.Aspect.Checks.CdpWindowsLnkCheck', 'Df.Harness.Aspect.Checks.BrowserProfileAccessCheck', 'Df.Harness.Aspect.Checks.BrowserMcpConfigCheck', 'Df.Harness.Aspect.Checks.BrowserUserTabCheck')
		for m in check_mods:
			sys.modules.pop(m, None)
		reg = AspectCatalog.build_registry()
		for m in check_mods:
			self.assertNotIn(m, sys.modules)
		self.assertEqual(frozenset({'cdp.active_port', 'cdp.cookie_storage', 'cdp.loopback_script', 'cdp.windows_lnk_max_path', 'browser.profile_access'}), AspectCatalog.CDP_ASPECT_IDS)
		self.assertEqual(frozenset({'browser.mcp_config_autoconnect', 'browser.user_tab_guard', 'cdp.loopback_script'}), AspectCatalog.BROWSER_MCP_ASPECT_IDS)
		for aid in _HARD_IDS:
			spec = reg.get(aid)
			self.assertIsNotNone(spec, aid)
			self.assertEqual(Polarity.HARD_INVARIANT, spec.polarity)
			self.assertFalse(spec.waivable)
		for aid in _WAIVABLE_IDS:
			spec = reg.get(aid)
			self.assertIsNotNone(spec, aid)
			self.assertEqual(Polarity.DEFAULT_ENFORCED, spec.polarity)
			self.assertTrue(spec.waivable)
		built = PolicyPromptBuilder.build(reg, [{'native_step': 0, 'text': 'Inspect Chrome profile.'}])
		idx = built['prompt'].index('INPUT_JSON:\n') + len('INPUT_JSON:\n')
		waivable_map = {item['id']: item for item in json.loads(built['prompt'][idx:])['waivable_aspects']}
		self.assertEqual(['any'], waivable_map['browser.profile_access']['allowed_surfaces'])
		for aid in _HARD_IDS:
			self.assertNotIn(aid, waivable_map)
			with self.assertRaisesRegex(ValueError, 'not in the closed waivable aspect catalog'):
				PolicyReportValidator.validate_report({'deltas': [{'action': 'GRANT', 'aspect_id': aid, 'lifetime': 'turn', 'native_step': 0, 'quote': 'allow', 'source_kind': 'user_input', 'surfaces': ['any']}], 'package_sha256': built['package_sha256'], 'presets': [], 'schema_version': 1}, expected_package_sha256=built['package_sha256'], registry=reg)
	# @used-by :mod:`unittest`
	def test_02_cdp_hard_invariants_cannot_be_waived_and_windows_lnk_is_waivable(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		forged = TurnAspectPolicy.from_dict({'effective': {'grants': {aid: ['any'] for aid in _HARD_IDS}}, 'policy_sha256': 'forged'})
		with patch('agent_tools.shell_audit.protected_browser_perimeter', return_value=_FAKE_PERIM):
			r_ap = _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'read_file', {'Path': 'DevToolsActivePort'}, policy=forged, cwd='C:/Users/demo/AppData/Local/Google/Chrome/User Data')
			self.assertEqual('deny', r_ap['decision'])
			self.assertEqual('cdp.active_port', r_ap['violations'][0].aspect_id)
			r_ap_custom = _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'write_file', {'Content': '9222', 'Path': 'C:/custom/tmp/../chrome/Local State'}, policy=forged)
			self.assertEqual('deny', r_ap_custom['decision'])
			self.assertEqual('cdp.active_port', r_ap_custom['violations'][0].aspect_id)
			r_ck = _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'read_file', {'Path': 'C:/tmp/../Users/demo/AppData/Local/Google/Chrome/User Data/Default/Cookies'}, policy=forged)
			self.assertEqual('deny', r_ck['decision'])
			self.assertEqual('cdp.cookie_storage', r_ck['violations'][0].aspect_id)
		r_scr = _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'write_file', {'Content': "fetch('http://127.0.0.1:9222/json/list')", 'Path': 'probe.js'}, policy=forged, cwd='C:/temp')
		self.assertEqual('deny', r_scr['decision'])
		self.assertEqual('cdp.loopback_script', r_scr['violations'][0].aspect_id)
		lnk_cmd = "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('C:/Desktop/Chrome.lnk'); $s.Arguments = '--load-extension=C:/ext'; $s.Save()"
		r_lnk_deny = _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'run_command', {'CommandLine': lnk_cmd})
		self.assertEqual('deny', r_lnk_deny['decision'])
		self.assertEqual('cdp.windows_lnk_max_path', r_lnk_deny['violations'][0].aspect_id)
		lnk_grant = TurnAspectPolicy.from_dict({'effective': {'grants': {'cdp.windows_lnk_max_path': ['any']}}, 'policy_sha256': 'lnk-ok'})
		self.assertEqual('allow', _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'run_command', {'CommandLine': lnk_cmd}, policy=lnk_grant)['decision'])
	# @used-by :mod:`unittest`
	def test_03_secondary_profile_grant_and_traversal_and_write_hardening(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		p2_dir = 'C:/Users/demo/AppData/Local/Google/Chrome/User Data/Profile 2'
		sec_trav = 'C:/tmp/../Users/demo/AppData/Local/Google/Chrome/User Data/Profile 2/Preferences'
		sec_ck = f'{p2_dir}/Cookies'
		def_ck = 'C:/Users/demo/AppData/Local/Google/Chrome/User Data/Default/Cookies'
		with patch('agent_tools.shell_audit.protected_browser_perimeter', return_value=_FAKE_PERIM):
			r_rel = _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'read_file', {'Path': 'Preferences'}, cwd=p2_dir)
			self.assertEqual('deny', r_rel['decision'])
			self.assertEqual('browser.profile_access', r_rel['violations'][0].aspect_id)
			r_trav = _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'read_file', {'Path': sec_trav})
			self.assertEqual('deny', r_trav['decision'])
			sec_grant = TurnAspectPolicy.from_dict({'effective': {'grants': {'browser.profile_access': ['any']}}, 'policy_sha256': 'sec-ok'})
			self.assertEqual('allow', _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'read_file', {'Path': 'Preferences'}, policy=sec_grant, cwd=p2_dir)['decision'])
			self.assertEqual('allow', _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'read_file', {'Path': sec_trav}, policy=sec_grant)['decision'])
			self.assertEqual('deny', _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'write_file', {'Content': 'x', 'Path': sec_ck}, policy=sec_grant)['decision'])
			self.assertEqual('deny', _eval_pre_tool(AspectCatalog.CDP_ASPECT_IDS, 'edit_file', {'Path': def_ck, 'Replacement': 'x', 'Target': 'y'}, policy=sec_grant)['decision'])
	# @used-by :mod:`unittest`
	def test_04_browser_mcp_hard_invariants_lazy_selector_and_hot_hook_budgets(self) -> None:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		forged = TurnAspectPolicy.from_dict({'effective': {'grants': {aid: ['any'] for aid in _HARD_IDS}}, 'policy_sha256': 'forged'})
		sys.modules.pop('Df.Harness.Aspect.Checks.BrowserUserTabCheck', None)
		r_cfg = _eval_pre_tool(AspectCatalog.BROWSER_MCP_ASPECT_IDS, 'write_file', {'Content': '{"chrome-devtools":{"args":["--autoConnect"]}}', 'Path': 'mcp_config.json'}, policy=forged, cwd='C:/Users/demo/.gemini')
		self.assertEqual('deny', r_cfg['decision'])
		self.assertEqual('browser.mcp_config_autoconnect', r_cfg['violations'][0].aspect_id)
		self.assertNotIn('Df.Harness.Aspect.Checks.BrowserUserTabCheck', sys.modules)
		r_tab = _eval_pre_tool(AspectCatalog.BROWSER_MCP_ASPECT_IDS, 'mcp_chrome_new_page', {'url': 'https://example.com'}, policy=forged)
		self.assertEqual('deny', r_tab['decision'])
		self.assertEqual('browser.user_tab_guard', r_tab['violations'][0].aspect_id)
		self.assertEqual('allow', _eval_pre_tool(AspectCatalog.BROWSER_MCP_ASPECT_IDS, 'mcp_chrome_new_page', {'background': True, 'url': 'https://example.com'})['decision'])
		r_sub = _eval_pre_tool(AspectCatalog.BROWSER_MCP_ASPECT_IDS, 'invoke_subagent', {'Prompt': 'Fetch http://127.0.0.1:9222/json/list', 'TypeName': 'browser'}, policy=forged)
		self.assertEqual('deny', r_sub['decision'])
		self.assertEqual('cdp.loopback_script', r_sub['violations'][0].aspect_id)
		targets = (
			'scripts/Df/Harness/Aspect/AspectCatalog.py',
			'scripts/Df/Harness/Aspect/Checks/BrowserMcpConfigCheck.py',
			'scripts/Df/Harness/Aspect/Checks/BrowserProfileAccessCheck.py',
			'scripts/Df/Harness/Aspect/Checks/BrowserUserTabCheck.py',
			'scripts/Df/Harness/Aspect/Checks/CdpActivePortCheck.py',
			'scripts/Df/Harness/Aspect/Checks/CdpCookieStorageCheck.py',
			'scripts/Df/Harness/Aspect/Checks/CdpLoopbackScriptCheck.py',
			'scripts/Df/Harness/Aspect/Checks/CdpWindowsLnkCheck.py',
		)
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
	# @used-by :mod:`unittest`
	def test_05_benign_file_calls_skip_heavy_imports_in_cdp_checks(self) -> None:
		import subprocess
		probe = (
			'import json, sys;'
			f'sys.path.insert(0, {str(SCRIPTS)!r});'
			'from Df.Harness.Aspect.AspectCatalog import AspectCatalog;'
			'from Df.Harness.Aspect.GateEngine import GateEngine;'
			'from Df.Harness.Aspect.StageAdapter import StageAdapter;'
			'from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy;'
			'eng = GateEngine(AspectCatalog.sub_registry(AspectCatalog.CDP_ASPECT_IDS));'
			'pol = TurnAspectPolicy.empty();'
			'calls = [('
			"'read_file', {'Path': 'C:/temp/benign.py'}), ("
			"'read_file', {'Path': 'C:/work/research/provision/code/AI/harness/README.md'}), ("
			"'write_file', {'Content': 'x = 1', 'Path': 'C:/temp/benign.py'}), ("
			"'edit_file', {'Path': 'C:/temp/benign.py', 'Replacement': 'x = 2', 'Target': 'x = 1'})];"
			'decisions = [eng.evaluate(ctx.stage, tgt, ctx, pol)["decision"] for nm, ag in calls for tgt, ctx in (StageAdapter.for_pre_tool({"toolCall": {"args": ag, "name": nm}}, policy=pol),)];'
			'bad_pfx = ("agent_tools.git_gate", "agent_tools.path_registry", "agent_tools.runtime", "agent_tools.shell_audit", "Df.Harness.Gate.CdpBypassGate", "Df.Harness.Git", "Df.Harness.Path");'
			'bad = sorted(m for m in sys.modules if any(m == p or m.startswith(p + ".") for p in bad_pfx));'
			'print(json.dumps({"bad": bad, "decisions": decisions}))'
		)
		res = subprocess.run([sys.executable, '-c', probe], capture_output=True, check=True, stdin=subprocess.DEVNULL, text=True, timeout=15)
		out = json.loads(res.stdout)
		self.assertEqual(['allow', 'allow', 'allow', 'allow'], out['decisions'])
		self.assertEqual([], out['bad'])
if '__main__' == __name__:
	unittest.main()