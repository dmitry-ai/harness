# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gc.RecyclableGcService import RecyclableGcService
from Df.Harness.Git.LandingTicket import LandingTicket
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.Shadow.ReplayRunner import ReplayRunner
from Df.Harness.lib.cli_registry_defs import REGISTRY, dfh_ensure_builtin_plugins
import json
import os
import stat
import tempfile
import unittest
# 2027-01-02
# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
# https://github.com/dmitry-ai/harness/issues/1683
class T258(unittest.TestCase):
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		self.assertEqual(864000, RecyclableGcService.RECYCLABLE_RETENTION_SECONDS)
		now = 1_800_000_000.0
		with tempfile.TemporaryDirectory() as tmp:
			root = T258._seed_v3(Path(tmp).resolve() / 'p1')
			gi, fresh, old = (root / 'ꘖ/♺/.gitignore', root / 'ꘖ/♺/scratch/new.txt', root / 'ꘖ/♺/scratch/old.txt')
			gi.write_text('*\n', encoding='utf-8')
			fresh.parent.mkdir(parents=True, exist_ok=True)
			fresh.write_text('n', encoding='utf-8')
			old.write_text('o', encoding='utf-8')
			os.utime(gi, (now - 900000.0, now - 900000.0))
			os.utime(fresh, (now - 863000.0, now - 863000.0))
			os.utime(old, (now - 865000.0, now - 865000.0))
			rep = RecyclableGcService(root, now_ts=now).run(apply=True)
			self.assertTrue(rep['valid'] and gi.is_file() and fresh.is_file() and (not old.exists()))
			self.assertIn('scratch/old.txt', rep['removed'])
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		now, old_ts = (1_800_000_000.0, 1_800_000_000.0 - 900000.0)
		with tempfile.TemporaryDirectory() as tmp:
			root = T258._seed_v3(Path(tmp).resolve() / 'p2')
			(root / 'ꘖ/Ⰿ/♕/turns/tk-open.json').write_text(json.dumps({'conversation_id': 'c1', 'key': 'tk-open', 'status': 'open'}), encoding='utf-8')
			t_open, t_dead = (root / 'ꘖ/♺/turns/tk-open', root / 'ꘖ/♺/turns/tk-dead')
			for d in (t_open, t_dead):
				d.mkdir(parents=True, exist_ok=True)
				os.utime(d, (old_ts, old_ts))
			(ro_f := t_dead / 'ro.txt').write_text('r', encoding='utf-8')
			os.chmod(ro_f, stat.S_IREAD)
			os.utime(ro_f, (old_ts, old_ts))
			(lease_f := root / 'ꘖ/♺/leases/repo.json').parent.mkdir(parents=True, exist_ok=True)
			lease_f.write_text(json.dumps({'holder': {'owner': 'x', 'pid': 99999}}), encoding='utf-8')
			os.utime(lease_f, (old_ts, old_ts))
			with mock.patch('Df.Harness.Gc.RecyclableGcService.dfh_pid_is_alive', return_value=True):
				rep = RecyclableGcService(root, now_ts=now).run(apply=True)
			self.assertTrue(t_open.is_dir() and lease_f.is_file() and (not t_dead.exists()) and 'turns/tk-open' in rep['pinned'] and 'leases/repo.json' in rep['pinned'])
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as tmp, mock.patch('os.fsync'):
			root, cid = (T258._seed_v3(Path(tmp).resolve() / 'p3'), '11111111-1683-4111-8111-000000000001')
			tdir = root / 'ꘖ/Ⰿ/♕/turns'
			turn_tmp = root / 'ꘖ/♺/turns/tk-1'
			turn_tmp.mkdir(parents=True, exist_ok=True)
			(turn_tmp / 'snap.json').write_text('{}', encoding='utf-8')
			(tdir / 'tk-1-checkpoint-recovery.json').write_text('{}', encoding='utf-8')
			res = RecyclableGcService.dispose_delivered_turn(tdir, 'tk-1')
			self.assertEqual(1, res['turn_temp_dirs'])
			self.assertFalse(turn_tmp.exists() or (tdir / 'tk-1-checkpoint-recovery.json').exists())
			ab_tmp = root / 'ꘖ/♺/turns/tk-ab'
			ab_tmp.mkdir(parents=True, exist_ok=True)
			ActiveTurnPointer.write(tdir, cid, {'conversation_id': cid, 'role': 'primary', 'turn_key': 'tk-ab'})
			RecyclableGcService.on_turn_abandoned(tdir, cid, 'tk-ab')
			self.assertTrue(ab_tmp.is_dir())
			self.assertIsNone(ActiveTurnPointer.read(tdir, cid))
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		now, old_ts = (1_800_000_000.0, 1_800_000_000.0 - 900000.0)
		with tempfile.TemporaryDirectory() as tmp:
			root = T258._seed_v3(Path(tmp).resolve() / 'p4')
			sc = root / 'ꘖ/♺/scratch'
			wt = root / 'ꘖ/♺/worktrees/ab-wt'
			sc.mkdir(parents=True, exist_ok=True)
			wt.mkdir(parents=True, exist_ok=True)
			os.utime(wt, (old_ts, old_ts))
			for idx in range(5):
				fp = sc / f'f{idx}.txt'
				fp.write_text('x', encoding='utf-8')
				os.utime(fp, (old_ts, old_ts))
			rep = RecyclableGcService.sweep_stop_gate(root, limit=3, now_ts=now)
			self.assertEqual(3, len(rep['removed']))
			self.assertTrue(wt.is_dir())
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		now, old_ts = (1_800_000_000.0, 1_800_000_000.0 - 900000.0)
		with tempfile.TemporaryDirectory() as tmp:
			root = T258._seed_v3(Path(tmp).resolve() / 'p5')
			wt = root / 'ꘖ/♺/worktrees/wt-dirty'
			wt.mkdir(parents=True, exist_ok=True)
			(wt / '.git').write_text('gitdir: ../../.git/worktrees/wt-dirty\n', encoding='utf-8')
			(wt / '.harness-owner.json').write_text(json.dumps({'owner_conversation_id': 'c-dead', 'owner_turn_key': 'tk-dead', 'platform': 'antigravity'}), encoding='utf-8')
			os.utime(wt, (old_ts, old_ts))
			with mock.patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED), mock.patch.object(RepoGate, 'run_read', side_effect=T258._fake_git):
				rep = RecyclableGcService(root, now_ts=now).run(apply=True)
			self.assertFalse(wt.exists())
			self.assertEqual(1, len(rep['backed_up_worktrees']))
			bak_dir = Path(rep['backed_up_worktrees'][0]['backup_dir'])
			self.assertTrue((bak_dir / 'wt-dirty.bundle').is_file() and (bak_dir / 'wt-dirty.patch').is_file())
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3, leg = (T258._seed_v3(Path(tmp).resolve() / 'v3'), Path(tmp).resolve() / 'leg')
			(leg / 'ꘖ/data/scratch').mkdir(parents=True, exist_ok=True)
			seen: list[Path] = []
			with mock.patch('Df.Harness.Shadow.ReplayRunner.dfh_stage_command_shadow_copies', side_effect=lambda _p, _l, sr: (seen.append(sr) or (_ for _ in ()).throw(RuntimeError('stop')))), mock.patch('Df.Harness.Shadow.ReplayRunner.dfh_cleanup_shadow_root', return_value=True):
				for root in (v3, leg):
					with self.assertRaises(RuntimeError):
						ReplayRunner(root, command='doctor').run()
			self.assertEqual(v3 / 'ꘖ/♺/shadow-replay', seen[0].parent)
			self.assertEqual(leg / 'ꘖ/data/scratch/shadow-replay', seen[1].parent)
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		dfh_ensure_builtin_plugins(target_cmd='gc')
		self.assertIn('gc', REGISTRY)
		with tempfile.TemporaryDirectory() as tmp:
			root = T258._seed_v3(Path(tmp).resolve() / 'p7')
			rep = REGISTRY['gc']['handler'](SimpleNamespace(project=root, status=True))
			self.assertTrue(rep['valid'] and (not rep['applied']))
			self.assertEqual(864000, rep['retention_seconds'])
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		now, old_ts = (1_800_000_000.0, 1_800_000_000.0 - 900000.0)
		with tempfile.TemporaryDirectory() as tmp:
			root = T258._seed_v3(Path(tmp).resolve() / 'p8')
			wt_unowned = root / 'ꘖ/♺/worktrees/no-owner'
			lk, l_lk, tdir = (root / 'ꘖ/♺/locks/a.lock', root / 'ꘖ/♺/leases/r.lock', root / 'ꘖ/♺/leases/r-tickets')
			for d in (wt_unowned, tdir):
				d.mkdir(parents=True, exist_ok=True)
				os.utime(d, (old_ts, old_ts))
			for fp in (lk, l_lk, tdir / 't1.json'):
				fp.parent.mkdir(parents=True, exist_ok=True)
				fp.write_text('{}', encoding='utf-8')
				os.utime(fp, (old_ts, old_ts))
			rep = RecyclableGcService(root, now_ts=now).run(apply=True)
			self.assertTrue(wt_unowned.is_dir() and lk.is_file() and l_lk.is_file() and tdir.is_dir())
			self.assertEqual([], rep['removed'])
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		now, old_ts = (1_800_000_000.0, 1_800_000_000.0 - 900000.0)
		with tempfile.TemporaryDirectory() as tmp:
			root = T258._seed_v3(Path(tmp).resolve() / 'p9')
			wt = root / 'ꘖ/♺/worktrees/wt-u'
			wt.mkdir(parents=True, exist_ok=True)
			(wt / '.git').write_text('gitdir: ../../.git/worktrees/wt-u\n', encoding='utf-8')
			(wt / '.harness-owner.json').write_text(json.dumps({'owner_conversation_id': 'c-dead', 'owner_turn_key': 'tk-dead', 'platform': 'antigravity'}), encoding='utf-8')
			(wt / 'untracked.txt').write_text('u', encoding='utf-8')
			os.utime(wt, (old_ts, old_ts))
			os.utime(wt / 'untracked.txt', (old_ts, old_ts))
			old_sc = root / 'ꘖ/Ⰿ/♕/turns/old-checkpoint-recovery.json'
			old_sc.write_text('{}', encoding='utf-8')
			os.utime(old_sc, (old_ts, old_ts))
			with mock.patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED), mock.patch.object(RepoGate, 'run_read', side_effect=T258._fake_git):
				rep = RecyclableGcService(root, now_ts=now).run(apply=True)
			pruned = RecyclableGcService.prune_expired_turn_sidecars(root / 'ꘖ/Ⰿ/♕/turns', now_ts=now)
			self.assertTrue((not wt.exists()) and Path(rep['backed_up_worktrees'][0]['untracked_archive']).is_file())
			self.assertEqual(['old-checkpoint-recovery.json'], pruned)
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t10(self) -> None:
		now, old_ts = (1_800_000_000.0, 1_800_000_000.0 - 900000.0)
		with tempfile.TemporaryDirectory() as tmp:
			root = T258._seed_v3(Path(tmp).resolve() / 'p10')
			wt_q, wt_err = (root / 'ꘖ/♺/worktrees/wt-q', root / 'ꘖ/♺/worktrees/wt-err')
			for w in (wt_q, wt_err):
				w.mkdir(parents=True, exist_ok=True)
				(w / '.git').write_text('gitdir: ../../.git/worktrees/' + w.name + '\n', encoding='utf-8')
				(w / '.harness-owner.json').write_text(json.dumps({'owner_conversation_id': 'c-dead', 'owner_turn_key': 'tk-dead', 'platform': 'antigravity'}), encoding='utf-8')
				os.utime(w, (old_ts, old_ts))
			tdir = root / 'ꘖ/♺/leases/repo-tickets'
			tdir.mkdir(parents=True, exist_ok=True)
			tkt = LandingTicket(branch='task/wt-q', head_sha='abc', owner='o', pid=1, repo=root.as_posix(), status='queued', ticket_id='t1', worktree_path=wt_q.as_posix())
			(tdir / 't1.json').write_text(json.dumps(tkt.to_dict()), encoding='utf-8')
			with mock.patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED), mock.patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=128, stdout=b'')):
				rep = RecyclableGcService(root, now_ts=now).run(apply=True)
			self.assertTrue(wt_q.is_dir() and wt_err.is_dir() and (not rep['valid']) and 'worktrees/wt-q' in rep['pinned'])
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`T258.t5()`
	# @used-by :meth:`T258.t9()`
	@staticmethod
	def _fake_git(args: list[str], **_k) -> SimpleNamespace:
		if 'status' == args[0]:
			r = SimpleNamespace(returncode=0, stdout=b' M a.py\n?? untracked.txt\n')
		elif 'ls-files' == args[0]:
			r = SimpleNamespace(returncode=0, stdout=b'untracked.txt\x00')
		elif 'diff' == args[0]:
			r = SimpleNamespace(returncode=0, stdout=b'diff --git a/a.py b/a.py\n')
		elif 'bundle' == args[0]:
			Path(args[2]).write_bytes(b'BUNDLE')
			r = SimpleNamespace(returncode=0, stdout=b'')
		else:
			r = SimpleNamespace(returncode=0, stdout=b'')
		return r
	# 2027-01-02
	# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1683
	# @used-by :meth:`T258.t1()`
	# @used-by :meth:`T258.t10()`
	# @used-by :meth:`T258.t2()`
	# @used-by :meth:`T258.t3()`
	# @used-by :meth:`T258.t4()`
	# @used-by :meth:`T258.t5()`
	# @used-by :meth:`T258.t6()`
	# @used-by :meth:`T258.t7()`
	# @used-by :meth:`T258.t8()`
	# @used-by :meth:`T258.t9()`
	@staticmethod
	def _seed_v3(root: Path) -> Path:
		(root / 'ꘖ/Ⰿ/♕/turns').mkdir(parents=True, exist_ok=True)
		(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
		(root / 'ꘖ/♺').mkdir(parents=True, exist_ok=True)
		return root
