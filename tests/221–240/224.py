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
from Df.Harness.lib.admission_ops import dfh_admission_binding, dfh_capture_admission, dfh_verify_admission
from Df.Harness.lib.journal_core import dfh_state_dir
from agent_tools import text_workflow as _tw
import atexit
import hashlib
import json
import os
import stat
import unittest
# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
# https://github.com/dmitry-ai/harness/issues/1645
_TD = TemporaryDirectory()
atexit.register(_TD.cleanup)
_TD_ROOT = Path(_TD.name).resolve()
# 2026-12-31
# "Verify pre-existing journal baseline integrity in StopChecksGate":
# https://github.com/dmitry-ai/harness/issues/1535
class T224(unittest.TestCase):
	_WARM = (GateEnforcementPolicy, HarnessGateSpecs, JournalBaselineSpecification, StopChecksGate, TurnAspectPolicy, _tw, dfh_admission_binding, dfh_capture_admission, dfh_state_dir, dfh_verify_admission, jio)
	# 2026-12-31
	# "Verify pre-existing journal baseline integrity in StopChecksGate":
	# https://github.com/dmitry-ai/harness/issues/1535
	# @used-by :meth:`T224.t1()`
	# @used-by :meth:`T224.t2()`
	# @used-by :meth:`T224.t3()`
	# @used-by :meth:`T224.t4()`
	# @used-by :meth:`T224.t5()`
	# @used-by :meth:`T224.t6()`
	# @used-by :meth:`T224.t7()`
	# @used-by :meth:`T224.t8()`
	# @used-by :meth:`T224.t9()`
	def _seed_journal(self, root: Path, steps: tuple[int, ...]=(1, 20)) -> Path:
		jdir = root / 'ꙮ'
		for side in ('≻', '≺'):
			for st in steps:
				b_start = ((st - 1) // 20) * 20 + 1
				fp = jdir / side / f'{b_start}–{b_start + 19}' / f'{st}.md'
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text(f'step {st} {side}\n', encoding='utf-8')
		return jdir
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :meth:`T224.t6()`
	# @used-by :meth:`T224.t7()`
	# @used-by :meth:`T224.t8()`
	def _write_admitted_group(self, jdir: Path, step: int, req_text: str, res_text: str) -> Path:
		ident = dfh_admission_binding(jdir, [req_text], res_text, f'native-tk{step}', [f'rid-{step}'])
		cap = dfh_capture_admission([jdir], [req_text], res_text, ident)
		gdir = dfh_state_dir(jdir) / 'answer-groups'
		gdir.mkdir(parents=True, exist_ok=True)
		gf = gdir / f'native-tk{step}.json'
		grp = {'admission': dict(cap.reference), 'journal': str(jdir.resolve()), 'request_ids': [f'rid-{step}'], 'requests': [req_text], 'response_sha256': ident['response_sha256'], 'status': 'complete', 'steps': [step], 'turn': f'native-tk{step}', 'version': 1}
		gf.write_text(json.dumps(grp), encoding='utf-8')
		return gf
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
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = _TD_ROOT / 't6'
		jdir = self._seed_journal(root, (19, 20))
		snap = JournalBaselineSpecification.capture(jdir)
		new_req, new_res = ('reunited request 19\n', 'reunited response 19\n')
		self._write_admitted_group(jdir, 19, new_req, new_res)
		(jdir / '≻/1–20/19.md').write_bytes(new_req.encode('utf-8'))
		(jdir / '≺/1–20/19.md').write_bytes(new_res.encode('utf-8'))
		self.assertEqual([], JournalBaselineSpecification.verify({'journal_baseline': snap}))
		base = {'journal_baseline': snap, 'key': 'k2', 'prepared': {'journal_steps': [21]}, 'project_root': str(root), 'readiness_check': {'verified': True}, 'status': 'prepared', 'unfinished_work_banner_check': {'verified': True}}
		self.assertIsNone(StopChecksGate().run(base))
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		jdir_a, jdir_b = (self._seed_journal(_TD_ROOT / 't7a', (19, 20)), self._seed_journal(_TD_ROOT / 't7b', (20,)))
		snap = JournalBaselineSpecification.capture(jdir_a)
		grp_b = json.loads(self._write_admitted_group(jdir_b, 20, 'req b\n', 'res b\n').read_text(encoding='utf-8'))
		gdir_a = dfh_state_dir(jdir_a) / 'answer-groups'
		gdir_a.mkdir(parents=True, exist_ok=True)
		(gdir_a / 'forged-19.json').write_text(json.dumps({**grp_b, 'admission': {'file': grp_b['admission']['file'], 'schema_version': 1, 'sha256': '0' * 64}, 'journal': str(jdir_a.resolve()), 'steps': [19]}), encoding='utf-8')
		(gdir_a / 'cross-20.json').write_text(json.dumps({**grp_b, 'journal': str(jdir_a.resolve()), 'steps': [20]}), encoding='utf-8')
		(jdir_a / '≺/1–20/19.md').write_bytes(b'res b\n')
		(jdir_a / '≺/1–20/20.md').write_bytes(b'res b\n')
		errs = JournalBaselineSpecification.verify({'journal_baseline': snap})
		self.assertEqual(2, len(errs))
		self.assertTrue(any(('19.md' in e and 'modified' in e for e in errs)) and any(('20.md' in e and 'modified' in e for e in errs)))
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		jdir_a = self._seed_journal(_TD_ROOT / 't8', (19,))
		snap = JournalBaselineSpecification.capture(jdir_a)
		self._write_admitted_group(jdir_a, 19, 'step 19 ≻\n', 'res b\n')
		(jdir_a / '≺/1–20/19.md').unlink()
		self.assertTrue(any(('19.md' in e and 'deleted' in e for e in JournalBaselineSpecification.verify({'journal_baseline': snap}))))
	# 2027-01-01 "Accept admitted concurrent journal updates in JournalBaselineSpecification":
	# https://github.com/dmitry-ai/harness/issues/1645
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		jdir = self._seed_journal(_TD_ROOT / 't9', (19, 20))
		snap = JournalBaselineSpecification.capture(jdir)
		ident = dfh_admission_binding(jdir, ['req19\n'], 'res19\n', 'manual-19', None)
		cap = dfh_capture_admission([jdir], ['req19\n'], 'res19\n', ident)
		gdir = dfh_state_dir(jdir) / 'answer-groups'
		gdir.mkdir(parents=True, exist_ok=True)
		(gdir / 'manual-19.json').write_text(json.dumps({'admission': dict(cap.reference), 'journal': str(jdir.resolve()), 'request_ids': None, 'requests': ['req19\n'], 'response_sha256': ident['response_sha256'], 'status': 'complete', 'steps': [19], 'turn': 'manual-19', 'version': 1}), encoding='utf-8')
		(jdir / '≺/1–20/19.md').write_bytes(b'res19\n')
		self.assertEqual([], JournalBaselineSpecification.verify({'journal_baseline': snap}))
		id20 = dfh_admission_binding(jdir, ['req20\n'], 'res20\n', 'bad-20', None)
		raw20 = json.dumps({'binding': id20, 'integrity': [{'broken': True}], 'kind': 'publication_admission', 'schema_version': 1}).encode('utf-8')
		sha20 = hashlib.sha256(raw20).hexdigest()
		p20 = Path(cap.reference['file']).parent / f'{sha20}.json'
		p20.write_bytes(raw20)
		(gdir / 'bad-20.json').write_text(json.dumps({'admission': {'file': str(p20), 'schema_version': 1, 'sha256': sha20}, 'journal': str(jdir.resolve()), 'request_ids': None, 'requests': ['req20\n'], 'response_sha256': id20['response_sha256'], 'status': 'complete', 'steps': [20], 'turn': 'bad-20', 'version': 1}), encoding='utf-8')
		(jdir / '≺/1–20/20.md').write_bytes(b'res20\n')
		self.assertEqual(['Pre-existing journal entry modified: ≺/1–20/20.md'], JournalBaselineSpecification.verify({'journal_baseline': snap}))