# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Preserve multi-request mid-turn USER_INPUT steps in hook_crash_ops._slice_turn_rows": https://github.com/dmitry-ai/harness/issues/830
from __future__ import annotations
from pathlib import Path
import json
import sys
import tempfile
import unittest
SCRIPTS_DIR = Path(__file__).resolve().parents[1] / 'scripts'
if str(SCRIPTS_DIR) not in sys.path:
	sys.path.insert(0, str(SCRIPTS_DIR))
from Df.Harness.Hook.VerificationObserver import VerificationObserver
from Df.Harness.lib.hook_crash_ops import dfh_load_turn_rows
class HookSliceMultiRequestTurnTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_multi_request_turn_preserves_post_steering_shadow_replay_and_stops_at_next_turn(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			tpath = Path(td).resolve() / 'transcript_full.jsonl'
			rows = [
				{'step_index': 0, 'type': 'USER_INPUT', 'content': 'First prompt'},
				{'step_index': 1, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python harness.py shadow-replay proj --command rules-audit'}}]},
				{'step_index': 2, 'type': 'GENERIC', 'content': 'Command exited with code 1.\n{"valid": false}'},
				{'step_index': 5, 'type': 'USER_INPUT', 'content': 'Mid-turn steering message'},
				{'step_index': 6, 'type': 'PLANNER_RESPONSE', 'tool_calls': [{'name': 'run_command', 'args': {'CommandLine': 'python harness.py shadow-replay proj --command rules-audit'}}]},
				{'step_index': 7, 'type': 'GENERIC', 'content': 'Command exited with code 0.\n{"valid": true}'},
				{'step_index': 10, 'type': 'USER_INPUT', 'content': 'Next separate turn prompt'},
				{'step_index': 11, 'type': 'GENERIC', 'content': 'Next turn output'},
			]
			tpath.write_text('\n'.join((json.dumps(r) for r in rows)) + '\n', encoding='utf-8')
			turn = {'start_step': 0, 'completed': False, 'requests': [{'native_step': 0}, {'native_step': 5}], 'issue_actions': [{'action': 'close', 'repo': 'dmitry-ai/harness', 'number': 801, 'step': 3}]}
			sliced = dfh_load_turn_rows({'source_file': str(tpath)}, turn)
			self.assertEqual([0, 1, 2, 5, 6, 7], [r['step_index'] for r in sliced])
			chk = VerificationObserver(Path(td), {'source_file': str(tpath)}, turn, {}, 'ok').run()
			self.assertTrue(chk['verified'], chk)
			single_turn = {'start_step': 0, 'completed': False, 'requests': [{'native_step': 0}]}
			single_sliced = dfh_load_turn_rows({'source_file': str(tpath)}, single_turn)
			self.assertEqual([0, 1, 2], [r['step_index'] for r in single_sliced])
if '__main__' == __name__:
	unittest.main()