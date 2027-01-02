# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Gate.RecoveryExemptionPolicy import RecoveryExemptionPolicy
from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
from Df.Harness.Gate.StallCircuitState import StallCircuitState
from pathlib import Path
import tempfile
import unittest
# 2026-12-28
# "Unblock recover-turn-violation under StallCircuitGate": https://github.com/dmitry-ai/harness/issues/1196
class T120(unittest.TestCase):
	# 2026-12-28 "Allow recover-turn-violation": https://github.com/dmitry-ai/harness/issues/1196
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		cmd = 'python "C:/repo/scripts/harness.py" recover-turn-violation "C:/proj" --conversation abc --reason "read-only git rev-parse"'
		self.assertTrue(CommandParser.is_clean_harness_recovery(cmd))
		self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': cmd}))
	# 2026-12-28 "Check tripped stall message": https://github.com/dmitry-ai/harness/issues/1196
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			st = StallCircuitState(Path(td), 'tk-120', 'cid-120', max_consecutive_denials=1)
			st.record_denial('ON-DEMAND-RULE-READ-GATE', 'missing rule')
			msg = str(st.check_allowed() or '')
			self.assertIn('emergency-enable', msg)
			self.assertIn('SCOPE-0', msg)
			# 2027-01-02
			# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
			# https://github.com/dmitry-ai/harness/issues/1711
			self.assertIn('ꘖ/♺/scratch/answer-tk-120.md', msg)
			self.assertIsNone(StallCircuitGate(max_consecutive_denials=1).check('run_command', {'CommandLine': 'python "C:/repo/scripts/harness.py" recover-turn-violation "C:/proj" --conversation abc --reason "ok"'}, {'cwd': td}))
