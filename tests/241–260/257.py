# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
# 2027-01-02
# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1682
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
# 2027-01-02
# "Route ReviewIndexRepository arch_dir and temp_arch_dir for V3 (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1680
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
# 2027-01-02
# "Resolve V3 turns and worktree paths in EmergencyOverrideStore (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1681
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.EmergencyOverrideStore import EmergencyOverrideStore
# 2027-01-02
# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1682
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Gate.V3ContourStagedSpecification import V3ContourStagedSpecification
from Df.Harness.Git.HookRunner import HookRunner
# 2027-01-02
# "Route LandingLease and LandingQueue to V3 temp leases dir (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1678
from Df.Harness.Git.LandingLease import LandingLease
from Df.Harness.Git.LandingQueue import LandingQueue
# 2027-01-02
# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
# https://github.com/dmitry-ai/harness/issues/1712
from Df.Harness.Git.PolyglotTestRunner import PolyglotTestRunner
# 2027-01-02
# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1682
from Df.Harness.Git.RepoGate import RepoGate
# 2027-01-02
# "Route WorkerSemaphore default slots dir to V3 temp dir (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1679
from Df.Harness.TestRunner.WorkerSemaphore import WorkerSemaphore
import os
import tempfile
import unittest
# 2027-01-02
# "Skip all Harness checks for human Git invocations in HookRunner (Slice S4)":
# https://github.com/dmitry-ai/harness/issues/1677
class T257(unittest.TestCase):
	# 2027-01-02
	# "Skip all Harness checks for human Git invocations in HookRunner (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1677
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		calls: list[str] = []
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			msg_f = root / 'COMMIT_EDITMSG'
			msg_f.write_text('human msg\n', encoding='utf-8')
			gate = SimpleNamespace(root=root, staged_paths=lambda: (calls.append('staged') or ['a.py']), verify_agent_staged=lambda *_a, **_k: calls.append('agent'), verify_issue_workflow=lambda *_a, **_k: calls.append('issue'), verify_push_blob_sizes=lambda **_k: calls.append('push') or (_ for _ in ()).throw(ValueError('PUSH')), verify_staged_blob_sizes=lambda *_a: calls.append('blob') or (_ for _ in ()).throw(ValueError('BLOB')))
			hr = HookRunner(gate)
			with mock.patch.object(StageAdapter, 'resolve_live_policy', side_effect=lambda _r: (calls.append('policy') or TurnAspectPolicy.empty())):
				self.assertEqual((0, 0, 0), (hr.run('pre-commit', agent_context=False), hr.run('commit-msg', [str(msg_f)], agent_context=False), hr.run('pre-push', stdin_text='a b c d\n', agent_context=False)))
				self.assertEqual([], calls)
				self.assertEqual((2, 2), (hr.run('pre-commit', agent_context=True), hr.run('pre-push', stdin_text='a b c d\n', agent_context=True)))
				self.assertIn('blob', calls)
				self.assertIn('push', calls)
	# 2027-01-02
	# "Route LandingLease and LandingQueue to V3 temp leases dir (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1678
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3, leg = (Path(tmp).resolve() / 'v3', Path(tmp).resolve() / 'leg')
			(v3 / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(leg / 'ꘖ/data').mkdir(parents=True)
			self.assertEqual(v3 / 'ꘖ/♺/leases', Path(LandingLease(v3).status()['lease_file']).parent)
			self.assertEqual(leg / 'ꘖ/data/repo-leases', Path(LandingLease(leg).status()['lease_file']).parent)
			t_v3 = LandingQueue(v3).enqueue({'branch': 'task/a', 'head_sha': 'a' * 40, 'worktree_path': str(v3)})
			t_leg = LandingQueue(leg).enqueue({'branch': 'task/b', 'head_sha': 'b' * 40, 'worktree_path': str(leg)})
			self.assertTrue(any((p.name == f'{t_v3.ticket_id}.json' for p in (v3 / 'ꘖ/♺/leases').glob('*-tickets/*.json'))))
			self.assertTrue(any((p.name == f'{t_leg.ticket_id}.json' for p in (leg / 'ꘖ/data/repo-leases').glob('*-tickets/*.json'))))
	# 2027-01-02
	# "Route WorkerSemaphore default slots dir to V3 temp dir (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1679
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3, leg = (Path(tmp).resolve() / 'v3', Path(tmp).resolve() / 'leg')
			(v3 / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(leg / 'ꘖ/data').mkdir(parents=True)
			with mock.patch('Df.Harness.TestRunner.WorkerSemaphore.PRIMARY', v3):
				self.assertEqual(v3 / 'ꘖ/♺/test-worker-slots', WorkerSemaphore.default_slots_dir())
			with mock.patch('Df.Harness.TestRunner.WorkerSemaphore.PRIMARY', leg):
				self.assertEqual(leg / 'ꘖ/data/test-worker-slots', WorkerSemaphore.default_slots_dir())
	# 2027-01-02
	# "Route ReviewIndexRepository arch_dir and temp_arch_dir for V3 (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1680
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3, leg = (Path(tmp).resolve() / 'v3', Path(tmp).resolve() / 'leg')
			(v3 / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(leg / 'ꘖ/data').mkdir(parents=True)
			self.assertEqual(v3 / 'ꘖ/Ⰿ/♕/arch-reviews', ReviewIndexRepository.arch_dir(v3))
			self.assertEqual(v3 / 'ꘖ/♺/arch-reviews', ReviewIndexRepository.temp_arch_dir(v3))
			self.assertEqual(leg / 'ꘖ/data/arch-reviews', ReviewIndexRepository.arch_dir(leg))
			self.assertEqual(leg / 'ꘖ/data/arch-reviews', ReviewIndexRepository.temp_arch_dir(leg))
	# 2027-01-02
	# "Resolve V3 turns and worktree paths in EmergencyOverrideStore (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1681
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		self.assertTrue(EmergencyOverrideStore.is_clean_emergency_cli('python "C:/work/proj/ꘖ/♺/worktrees/wt1/scripts/harness.py" emergency-status "C:/work/proj"'))
		with tempfile.TemporaryDirectory() as tmp, mock.patch('os.fsync'):
			src, dst, cid = (Path(tmp).resolve() / 'src', Path(tmp).resolve() / 'dst', '11111111-1681-4111-8111-000000000001')
			for r in (src, dst):
				(r / 'ꘖ/Ⰿ/♕/turns').mkdir(parents=True)
				(r / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
				EmergencyOverrideStore.enable(r / 'ꘖ/Ⰿ/♕/turns', cid, reason='outage', options={'trigger_source': 'slash_command'})
			ActiveTurnPointer.write(src / 'ꘖ/Ⰿ/♕/turns', cid, {'conversation_id': cid, 'handoff_target_root': str(dst), 'role': 'primary', 'turn_key': 'tk1'})
			with mock.patch.dict(os.environ, {'HARNESS_PATHS_FILE': str(src / 'custom-paths.json')}, clear=False):
				EmergencyOverrideStore.record_bypassed_for_payload({'conversationId': cid, 'cwd': str(src)}, 'GATE-V3')
			self.assertEqual(['GATE-V3'], EmergencyOverrideStore.load(src / 'ꘖ/Ⰿ/♕/turns', cid)['bypassed_gates'])
			self.assertEqual(['GATE-V3'], EmergencyOverrideStore.load(dst / 'ꘖ/Ⰿ/♕/turns', cid)['bypassed_gates'])
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			meta = Path(tmp).resolve() / 'meta'
			for rel in ('ꘖ/Ⰿ/♙/cache.bin', 'ꘖ/ⰿ/♙/x.json', 'ꘖ/♺/tmp.txt', 'ꘖ/Ⰿ/♕/KB/note.md'):
				fp = meta / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text('ok\n', encoding='utf-8')
			staged = ['ꘖ/Ⰿ/♙/cache.bin', 'ꘖ/ⰿ/♙/x.json', 'ꘖ/♺/tmp.txt', 'ꘖ/Ⰿ/♕/KB/note.md']
			strict_errs = StagedGates(meta, staged, use_index=False, policy=TurnAspectPolicy.empty()).verify()
			self.assertEqual(3, len(strict_errs))
			self.assertTrue(all(('V3-CONTOUR-GATE' in e for e in strict_errs)))
			fs_pol = TurnAspectPolicy.empty().with_freestyle(True)
			self.assertEqual([], StagedGates(meta, staged, use_index=False, policy=fs_pol).verify())
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			code = base / 'meta/Ⰿ/≻/♕/⛯'
			(base / 'meta/ꘖ/Ⰿ/♕').mkdir(parents=True)
			(code / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(code / 'ꘖ/Ⰿ/♕/leak.md').write_text('x\n', encoding='utf-8')
			errs = V3ContourStagedSpecification.verify_staged(code, ['ꘖ/Ⰿ/♕/leak.md'], use_index=False)
			self.assertEqual(1, len(errs))
			self.assertIn('nested code_repo', errs[0])
			child = base / 'meta/child'
			(child / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(child / 'ꘖ/Ⰿ/♕/ok.md').write_text('ok\n', encoding='utf-8')
			self.assertEqual([], V3ContourStagedSpecification.verify_staged(child, ['ꘖ/Ⰿ/♕/ok.md'], use_index=False))
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			meta = Path(tmp).resolve() / 'meta'
			for rel, raw in (('ꘖ/Ⰿ/♕/turns/bad.bin', b'a\x00b'), ('ꘖ/Ⰿ/♕/KB/Evidence/shot.png', b'\x89PNG\x00'), ('ꘖ/Ⰿ/♕/turns/ok.json', b'{}\n')):
				fp = meta / rel
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_bytes(raw)
			paths = ['ꘖ/Ⰿ/♕/turns/bad.bin', 'ꘖ/Ⰿ/♕/KB/Evidence/shot.png', 'ꘖ/Ⰿ/♕/turns/ok.json']
			errs = V3ContourStagedSpecification.verify_staged(meta, paths, use_index=False)
			self.assertEqual(1, len(errs))
			self.assertIn('bad.bin', errs[0])
			with mock.patch.object(GitBatchBlobReader, 'read_batch_bytes', return_value={':ꘖ/Ⰿ/♕/turns/bad.bin': b'\x00', ':ꘖ/Ⰿ/♕/turns/ok.json': b'{}'}):
				idx_errs = V3ContourStagedSpecification.verify_staged(meta, paths, use_index=True)
				self.assertEqual(1, len(idx_errs))
				self.assertIn('bad.bin', idx_errs[0])
	# 2027-01-02
	# "Enforce V3 contour staging invariants via V3ContourStagedSpecification (Slice S4)":
	# https://github.com/dmitry-ai/harness/issues/1682
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			base = Path(tmp).resolve()
			repo = base / 'dual'
			(repo / '.git').mkdir(parents=True)
			(repo / '_/ꘖ/Ⰿ/♕/turns').mkdir(parents=True)
			(repo / '_/ꘖ/Ⰿ/♕/turns/bad.bin').write_bytes(b'x\x00y')
			self.assertEqual([], V3ContourStagedSpecification.verify_staged(repo, ['ꘖ/Ⰿ/♙/deleted.bin', '_/ꘖ/♺/gone.tmp'], use_index=False))
			with mock.patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'')):
				self.assertEqual([], V3ContourStagedSpecification.verify_staged(repo, ['ꘖ/Ⰿ/♙/deleted.bin'], use_index=True))
			dual_errs = V3ContourStagedSpecification.verify_staged(repo, ['_/ꘖ/Ⰿ/♕/turns/bad.bin'], use_index=False)
			self.assertEqual(1, len(dual_errs))
			self.assertIn('_/ꘖ/Ⰿ/♕/turns/bad.bin', dual_errs[0])
			ov_anc, custom = (base / 'ov', base / 'ov/store')
			(ov_anc / '.agents').mkdir(parents=True)
			(ov_anc / '.agents/paths.json').write_text('{"code_repos":["store"]}\n', encoding='utf-8')
			(custom / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(custom / 'ꘖ/Ⰿ/♕/leak.md').write_text('x\n', encoding='utf-8')
			self.assertEqual(1, len(V3ContourStagedSpecification.verify_staged(custom, ['ꘖ/Ⰿ/♕/leak.md'], use_index=False)))
	# 2027-01-02
	# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
	# https://github.com/dmitry-ai/harness/issues/1712
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3 = Path(tmp).resolve() / 'v3'
			code, wt = (v3 / 'Ⰿ/≻/♕/⛯', v3 / 'ꘖ/♺/worktrees/w1')
			(v3 / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			code.mkdir(parents=True)
			wt.mkdir(parents=True)
			self.assertEqual((v3 / 'ꘖ/♺').resolve(), PolyglotTestRunner(code, wt)._PolyglotTestRunner__sandbox_root().resolve())
