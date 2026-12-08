# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Extract acyclic code_size_ops and hook_budget_ops with Tier-0 AST manifest": https://github.com/dmitry-ai/harness/issues/612
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
_REPO = Path(__file__).resolve().parents[1]
_SCRIPTS = _REPO / 'scripts'
if str(_SCRIPTS) not in sys.path:
	sys.path.insert(0, str(_SCRIPTS))
class HookPayloadContractsTests(unittest.TestCase):
	_SYNTHETIC_HOST_KEYS = frozenset({'compaction_count', 'turnKey', 'turn_key'})
	_TEST_ONLY_KEYS = frozenset({'enforce_arch_audit'})
	_PRE_INVOCATION_INPUT_KEYS = frozenset({'conversationId', 'cwd', 'sessionId', 'transcriptPath', 'workspacePaths'})
	_PRE_INVOCATION_OUTPUT_KEYS = frozenset({'injectSteps', 'terminationBehavior'})
	_PRE_TOOL_INPUT_KEYS = frozenset({'conversationId', 'cwd', 'sessionId', 'toolCall', 'transcriptPath'})
	_PRE_TOOL_OUTPUT_KEYS = frozenset({'decision', 'overwrite', 'reason'})
	_STOP_INPUT_KEYS = frozenset({'continuationActive', 'conversationId', 'cwd', 'error', 'executionNum', 'fullyIdle', 'hookEventName', 'lastUserInput', 'sessionId', 'terminationReason', 'transcriptPath', 'workspacePaths'})
	_STOP_OUTPUT_KEYS = frozenset({'decision', 'reason'})
	# @used-by :mod:`unittest`
	def test_01_live_antigravity_hooks_json_registers_only_supported_events(self) -> None:
		cfg = json.loads((_REPO / 'platforms/antigravity/hooks.json').read_text(encoding='utf-8'))
		events = {ev for grp in cfg.values() if isinstance(grp, dict) for ev in grp}
		self.assertEqual({'PreInvocation', 'PreToolUse', 'Stop'}, events)
		self.assertNotIn('PostToolUse', events)
		self.assertNotIn('SubagentStop', events)
	# @used-by :mod:`unittest`
	def test_02_pre_invocation_input_and_output_contract(self) -> None:
		from Df.Harness.Hook.PreInvocationGate import PreInvocationGate
		from Df.Harness.lib.hook_pre_invocation_ops import dfh_terminate_error
		payload = {'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': str(_REPO), 'workspacePaths': [str(_REPO)]}
		self.assertTrue(set(payload).issubset(self._PRE_INVOCATION_INPUT_KEYS))
		self.assertFalse(set(payload) & self._SYNTHETIC_HOST_KEYS)
		out_empty = PreInvocationGate({}).run()
		self.assertEqual({}, out_empty)
		out_term = dfh_terminate_error('Contract violation')
		self.assertTrue(set(out_term).issubset(self._PRE_INVOCATION_OUTPUT_KEYS), out_term)
		self.assertNotIn('terminationReason', out_term)
		self.assertEqual('terminate', out_term['terminationBehavior'])
	# @used-by :mod:`unittest`
	def test_03_pre_tool_use_and_stop_gate_envelopes_and_synthetic_ban(self) -> None:
		from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
		from Df.Harness.Hook.RulesServerGate import RulesServerGate
		from Df.Harness.Hook.StopGate import StopGate
		with tempfile.TemporaryDirectory() as td:
			pt_in = {'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': td, 'toolCall': {'name': 'read_file', 'args': {'Path': str(Path(td) / 'a.txt')}}}
			self.assertTrue(set(pt_in).issubset(self._PRE_TOOL_INPUT_KEYS))
			self.assertFalse(set(pt_in) & (self._SYNTHETIC_HOST_KEYS | self._TEST_ONLY_KEYS))
			dec_r = RulesServerGate(pt_in).run()
			self.assertIn(dec_r.get('decision'), ('allow', 'deny'))
			self.assertTrue(set(dec_r).issubset(self._PRE_TOOL_OUTPUT_KEYS))
			dec_m = MarkdownSlopGate(pt_in).run()
			self.assertIn(dec_m.get('decision'), ('allow', 'deny'))
			self.assertTrue(set(dec_m).issubset(self._PRE_TOOL_OUTPUT_KEYS))
			st_in = {'hookEventName': 'Stop', 'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': td, 'terminationReason': 'NO_TOOL_CALL', 'continuationActive': False, 'executionNum': 0, 'lastUserInput': 'hi', 'fullyIdle': True, 'error': False}
			self.assertTrue(set(st_in).issubset(self._STOP_INPUT_KEYS))
			self.assertFalse(set(st_in) & self._SYNTHETIC_HOST_KEYS)
			dec_s = StopGate(st_in).run()
			self.assertIn(dec_s.get('decision'), ('allow', 'continue'))
			self.assertTrue(set(dec_s).issubset(self._STOP_OUTPUT_KEYS))
if '__main__' == __name__:
	unittest.main()
