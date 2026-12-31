# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Gate.BatchSynthesisGate import BatchSynthesisGate
from agent_tools.gates import batch_synthesis
import unittest
# 2026-12-31 "Drop obsolete shell check in BatchSynthesisGate":
# https://github.com/dmitry-ai/harness/issues/1574
class T233(unittest.TestCase):
	# 2026-12-31 "Drop obsolete shell check in BatchSynthesisGate":
	# https://github.com/dmitry-ai/harness/issues/1574
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		expected = frozenset({'edit_file', 'write_file'})
		self.assertEqual(expected, BatchSynthesisGate.TOOLS)
		self.assertEqual(expected, batch_synthesis.TOOLS)
		gate = BatchSynthesisGate()
		for tool in ('run_command', 'bash', 'exec_command', 'exec', 'shell'):
			self.assertIsNone(gate.check(tool, {'CommandLine': 'python build_analyses.py', 'command': 'python build_analyses.py'}, {}))
	# 2026-12-31 "Drop obsolete shell check in BatchSynthesisGate":
	# https://github.com/dmitry-ai/harness/issues/1574
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		gate = BatchSynthesisGate()
		script = "p.write_text('analysis.md')"
		self.assertIsNotNone(gate.check('write_file', {'Path': 'C:/proj/ꘖ/data/scratch/gen.py', 'Content': script}, {}))
		self.assertIsNotNone(gate.check('edit_file', {'Path': 'C:/proj/ꘖ/helper.py', 'Replacement': script}, {}))
		self.assertIsNone(gate.check('write_file', {'Path': 'C:/proj/ꘖ/data/worktrees/t1/gen.py', 'Content': script}, {}))
		self.assertIsNone(gate.check('write_file', {'Path': 'C:/proj/ꘖ/data/scratch/note.md', 'Content': script}, {}))
