# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Route CdpBypassGate and BrowserMcpGate through AspectCatalog GateEngine":
# https://github.com/dmitry-ai/harness/issues/871
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_CID = '11111111-2222-4333-8444-555555555555'
_TK = 'a' * 40
_FAKE_PERIM = {'active_port_files': ['c:/users/demo/appdata/local/google/chrome/user data/devtoolsactiveport'], 'ports': [9222], 'profile_dirs': ['c:/users/demo/appdata/local/google/chrome/user data']}
# @used-by :meth:`CdpBrowserGateSwitchTests.test_01_cdp_bypass_gate_honors_secondary_profile_and_lnk_grants_while_blocking_hard_invariants()`
def _seed_policy_turn(proj: Path, grants: dict[str, list[str]]) -> dict:
	from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
	from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
	tdir = proj / '\ua616/data/turns'
	tdir.mkdir(parents=True, exist_ok=True)
	(tdir / f'{_TK}.json').write_text(json.dumps({'conversation_id': _CID, 'key': _TK, 'status': 'open'}), encoding='utf-8')
	ActiveTurnPointer.write(tdir, _CID, {'canon_root': str(proj.resolve()), 'conversation_id': _CID, 'role': 'primary', 'turn_key': _TK, 'turns_dir': str(tdir.resolve())})
	TurnPolicyRepository.write_policy(tdir, _TK, {'effective': {'grants': grants, 'restrictions': {}}, 'policy_sha256': 'pol-871', 'presets': []}, conversation_id=_CID)
	return {'conversationId': _CID, 'cwd': str(proj.resolve())}
# @used-by :mod:`unittest`
class CdpBrowserGateSwitchTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_cdp_bypass_gate_honors_secondary_profile_and_lnk_grants_while_blocking_hard_invariants(self) -> None:
		from Df.Harness.Gate.CdpBypassGate import CdpBypassGate
		gate = CdpBypassGate()
		p2_pref = 'C:/Users/demo/AppData/Local/Google/Chrome/User Data/Profile 2/Preferences'
		p2_ck = 'C:/Users/demo/AppData/Local/Google/Chrome/User Data/Profile 2/Cookies'
		ap_file = 'C:/Users/demo/AppData/Local/Google/Chrome/User Data/DevToolsActivePort'
		lnk_cmd = "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('C:/Desktop/Chrome.lnk'); $s.Arguments = '--load-extension=C:/ext'; $s.Save()"
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve() / 'proj'
			pay_empty = _seed_policy_turn(proj, {})
			with patch('agent_tools.shell_audit.protected_browser_perimeter', return_value=_FAKE_PERIM):
				self.assertIsNotNone(gate.check('read_file', {'Path': p2_pref}, pay_empty))
				self.assertIsNotNone(gate.check('run_command', {'CommandLine': lnk_cmd}, pay_empty))
				pay_granted = _seed_policy_turn(proj, {'browser.profile_access': ['any'], 'cdp.active_port': ['any'], 'cdp.cookie_storage': ['any'], 'cdp.loopback_script': ['any'], 'cdp.windows_lnk_max_path': ['any']})
				self.assertIsNone(gate.check('read_file', {'Path': p2_pref}, pay_granted))
				self.assertIsNone(gate.check('run_command', {'CommandLine': lnk_cmd}, pay_granted))
				self.assertIsNotNone(gate.check('read_file', {'Path': p2_ck}, pay_granted))
				self.assertIsNotNone(gate.check('write_file', {'Content': '9222', 'Path': ap_file}, pay_granted))
				self.assertIsNotNone(gate.check('write_file', {'Content': "fetch('http://127.0.0.1:9222/json/list')", 'Path': 'C:/temp/probe.js'}, pay_granted))
	# @used-by :mod:`unittest`
	def test_02_browser_mcp_gate_routes_through_gate_engine_and_enforces_hard_invariants(self) -> None:
		from Df.Harness.Gate.BrowserMcpGate import BrowserMcpGate
		gate = BrowserMcpGate()
		self.assertIsNotNone(gate.check('write_file', {'Content': '{"chrome-devtools":{"args":["--autoConnect"]}}', 'Path': 'mcp_config.json'}, {'cwd': 'C:/Users/demo/.gemini'}))
		self.assertIsNone(gate.check('write_file', {'Content': '{"ok":true}', 'Path': 'C:/temp/app.json'}, {}))
		self.assertIsNotNone(gate.check('mcp_chrome_new_page', {'url': 'https://example.com'}, {}))
		self.assertIsNone(gate.check('mcp_chrome_new_page', {'background': True, 'url': 'https://example.com'}, {}))
		self.assertIsNotNone(gate.check('mcp_chrome_navigate_page', {'url': 'https://example.com'}, {}))
		self.assertIsNotNone(gate.check('invoke_subagent', {'Prompt': 'Fetch http://127.0.0.1:9222/json/list', 'TypeName': 'browser'}, {}))
		self.assertIsNone(gate.check('invoke_subagent', {'Prompt': 'Open https://example.com cleanly', 'TypeName': 'browser'}, {}))
	# @used-by :mod:`unittest`
	def test_03_cdp_and_browser_gates_preserve_hot_hook_budgets(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		targets = ('scripts/Df/Harness/Gate/CdpBypassGate.py', 'scripts/Df/Harness/Gate/BrowserMcpGate.py')
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, targets))
	# @used-by :mod:`unittest`
	def test_04_prefilters_handle_cwd_alternate_keys_and_skip_non_browser_mcp_imports(self) -> None:
		from Df.Harness.Gate.BrowserMcpGate import BrowserMcpGate
		from Df.Harness.Gate.CdpBypassGate import CdpBypassGate
		cdp, mcp = (CdpBypassGate(), BrowserMcpGate())
		with patch('agent_tools.shell_audit.protected_browser_perimeter', return_value=_FAKE_PERIM):
			self.assertIsNotNone(cdp.check('read_file', {'Path': 'Preferences'}, {'cwd': 'C:/Users/demo/AppData/Local/Google/Chrome/User Data/Profile 2'}))
			self.assertIsNotNone(cdp.check('read_file', {'TargetFile': 'C:/Users/demo/AppData/Local/Google/Chrome/User Data/DevToolsActivePort'}, {}))
			self.assertIsNotNone(cdp.check('run_command', {'command': "$ws = New-Object -ComObject WScript.Shell; $s = $ws.CreateShortcut('C:/Desktop/Chrome.lnk'); $s.Arguments = '--load-extension=C:/ext'; $s.Save()"}, {}))
		self.assertIsNotNone(mcp.check('write_file', {'Content': '{"chrome-devtools":{"args":["--autoConnect"]}}', 'TargetFile': 'C:/Users/demo/.gemini/mcp_config.json'}, {}))
		code = f"import sys; sys.path.insert(0, {str(SCRIPTS)!r}); from Df.Harness.Gate.BrowserMcpGate import BrowserMcpGate; assert BrowserMcpGate().check('mcp_github_get_issue', {{}}, {{}}) is None; loaded = [m for m in sys.modules if m.startswith('Df.Harness.Aspect')]; assert not loaded, loaded"
		proc = subprocess.run([sys.executable, '-c', code], capture_output=True, check=False, stdin=subprocess.DEVNULL, text=True, timeout=30)
		self.assertEqual(0, proc.returncode, proc.stderr)
if '__main__' == __name__:
	unittest.main()
