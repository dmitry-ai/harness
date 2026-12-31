# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.StopChecksGate import StopChecksGate
from Df.Harness.Journal.JournalBaselineSpecification import JournalBaselineSpecification
from Df.Harness.lib import journal_integrity_ops as jio
import json
import os
import stat
import unittest
# 2026-12-31
# "Verify pre-existing journal baseline integrity in StopChecksGate":
# https://github.com/dmitry-ai/harness/issues/1535
class T224(unittest.TestCase):
	_WARM = (GateEnforcementPolicy, HarnessGateSpecs, JournalBaselineSpecification, StopChecksGate, TurnAspectPolicy, jio)
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`T224.t1()`
	# @used-by :meth:`T224.t2()`
	# @used-by :meth:`T224.t3()`
	# @used-by :meth:`T224.t4()`
	# @used-by :meth:`T224.t5()`
	def _seed_journal(self, root: Path, steps: tuple[int, ...]=(1, 20)) -> Path:
		jdir = root / 'ꙮ'
		for side in ('≻', '≺'):
			for st in steps:
				b_start = ((st - 1) // 20) * 20 + 1
				fp = jdir / side / f'{b_start}–{b_start + 19}' / f'{st}.md'
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(f'step {st} {side}\n', encoding='utf-8')
		return jdir
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with TemporaryDirectory() as td:
			jdir = self._seed_journal(Path(td), (1, 20, 21))
			f20 = jdir / '≺/1–20/20.md'
			before_mode = stat.S_IMODE(f20.stat().st_mode)
			snap = JournalBaselineSpecification.capture(jdir, reserved_steps=(21,))
			entries = snap.get('entries') or {}
			self.assertIn('≺/1–20/20.md', entries)
			self.assertEqual(64, len(entries['≺/1–20/20.md']['sha256']))
			self.assertNotIn('≺/21–40/21.md', entries)
			self.assertEqual(before_mode, stat.S_IMODE(f20.stat().st_mode))
			self.assertTrue(bool(f20.stat().st_mode & stat.S_IWRITE))
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with TemporaryDirectory() as td:
			root = Path(td)
			jdir = self._seed_journal(root, (19, 20))
			tdir = root / 'ꘖ/data/turns'
			tdir.mkdir(parents=True)
			(tdir / 'sib.json').write_text(json.dumps({'delivery': None, 'journal': str(jdir), 'key': 'sib', 'prepared': {'journal_steps': [20]}, 'status': 'prepared'}), encoding='utf-8')
			val = {'journal': str(jdir), 'key': 'tk1', 'status': 'open'}
			turn = {'completed': False, 'requests': [{'id': 'r1'}]}
			jio.dfh_sync_begin_turn_state(root, val, {'conversation_id': 'c1'}, turn, None, dir_fn=lambda r, j: Path(j), recorded_fn=lambda v: False, reserve_fn=lambda j, k, c, r: [21])
			first = dict(val.get('journal_baseline') or {})
			self.assertIn('≺/1–20/19.md', first.get('entries') or {})
			self.assertNotIn('≺/1–20/20.md', first.get('entries') or {})
			(jdir / '≺/1–20/19.md').write_text('tampered\n', encoding='utf-8')
			jio.dfh_sync_begin_turn_state(root, val, {'conversation_id': 'c1'}, turn, None, dir_fn=lambda r, j: Path(j), recorded_fn=lambda v: False, reserve_fn=lambda j, k, c, r: [21])
			self.assertEqual(first, val.get('journal_baseline'))
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertEqual([], JournalBaselineSpecification.verify({'status': 'prepared'}))
		with TemporaryDirectory() as td:
			jdir = self._seed_journal(Path(td), (19, 20))
			snap = JournalBaselineSpecification.capture(jdir, reserved_steps=(21,))
			f19 = jdir / '≺/1–20/19.md'
			orig = f19.read_bytes()
			f19.write_bytes(orig)
			st = f19.stat()
			os.utime(f19, ns=(st.st_atime_ns, st.st_mtime_ns + 5000000))
			state = {'journal_baseline': snap, 'reserved_journal_steps': [21]}
			self.assertEqual([], JournalBaselineSpecification.verify(state))
			(jdir / '≺/1–20/20.md').write_text('rewritten committed\n', encoding='utf-8')
			state['prepared'] = {'journal_steps': [20]}
			self.assertEqual([], JournalBaselineSpecification.verify(state))
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with TemporaryDirectory() as td:
			jdir = self._seed_journal(Path(td), (19, 20))
			snap = JournalBaselineSpecification.capture(jdir)
			f19, f20 = (jdir / '≺/1–20/19.md', jdir / '≻/1–20/20.md')
			f19.write_text('tampered content longer\n', encoding='utf-8')
			f20.unlink()
			errs = JournalBaselineSpecification.verify({'journal_baseline': snap})
			self.assertEqual(2, len(errs))
			self.assertTrue(any(('19.md' in e and 'modified' in e for e in errs)))
			self.assertTrue(any(('20.md' in e and 'deleted' in e for e in errs)))
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertIn('journal_integrity', GateEnforcementPolicy.NON_WAIVABLE_ANSWER_GATES)
		self.assertEqual(('file3.journal_required', 'gate.journal_write'), HarnessGateSpecs.aspect_ids_for_answer('journal_integrity'))
		with TemporaryDirectory() as td:
			jdir = self._seed_journal(Path(td), (20,))
			snap = JournalBaselineSpecification.capture(jdir)
			base = {'key': 'k1', 'prepared': {'journal_steps': [21]}, 'project_root': td, 'readiness_check': {'verified': True}, 'status': 'prepared', 'unfinished_work_banner_check': {'verified': True}, 'journal_baseline': snap}
			self.assertIsNone(StopChecksGate().run(base))
			(jdir / '≺/1–20/20.md').write_text('corrupted pre-existing entry\n', encoding='utf-8')
			hit = StopChecksGate().run(base)
			self.assertTrue(None is not hit and 'continue' == hit['decision'] and 'JOURNAL-INTEGRITY' in hit['reason'])
			for surf in ('markdown_file', 'shell'):
				pol = TurnAspectPolicy(grants={'gate.journal_write': frozenset({surf})}, policy_sha256='j1')
				self.assertTrue(GateEnforcementPolicy.allows_answer_gate('journal_integrity', pol), surf)
				self.assertIsNone(StopChecksGate().run({**base, 'aspect_policy': {'effective': {'grants': {'gate.journal_write': [surf]}, 'restrictions': {}}, 'policy_sha256': 'j1'}}))