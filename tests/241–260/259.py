# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
# 2027-01-02
# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
# https://github.com/dmitry-ai/harness/issues/1713
from Df.Harness.Arch.StrategicPivotPackager import StrategicPivotPackager
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.WorktreeIsolationGate import WorktreeIsolationGate
from Df.Harness.Git.ActiveWorktreeLocator import ActiveWorktreeLocator
from Df.Harness.Git.LandTimeoutEscalationSpecification import LandTimeoutEscalationSpecification
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreeCreator import WorktreeCreator
from Df.Harness.Git.WorktreeExcludeManager import WorktreeExcludeManager
from Df.Harness.Git.WorktreeRegistryLock import WorktreeRegistryLock
from Df.Harness.Issue.IssueFirstPostToolReceipt import IssueFirstPostToolReceipt
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.Journal.TurnSanitizer import TurnSanitizer
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.lib import browser as _browser_mod
import importlib.util
import json
import os
import tempfile
import unittest
# 2027-01-02
# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
# https://github.com/dmitry-ai/harness/issues/1684
class T259(unittest.TestCase):
	# 2027-01-02
	# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1684
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		self.assertFalse(hasattr(TurnSanitizer, 'CHILD_SIDECAR_MAX_AGE_SECONDS'))
		now_ts = 1_800_000_000.0
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p1'
			tdir, jdir = (root / 'ꘖ/Ⰿ/♕/turns', root / 'ꙮ')
			for d in (tdir, jdir / '≻/1–20', jdir / '≺/1–20', root / 'ꘖ/♺/turns/tk-new'):
				d.mkdir(parents=True, exist_ok=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(tdir / 'tk-new.json').write_text(json.dumps({'conversation_id': 'c-dead', 'key': 'tk-new', 'platform': 'antigravity', 'started_at': '2027-01-02T00:00:00+00:00', 'status': 'open', 'updated_at': '2027-01-02T00:00:00+00:00'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, 'c-dead', {'conversation_id': 'c-dead', 'role': 'primary', 'turn_key': 'tk-new'})
			c_child = ActiveTurnPointer.write(tdir, 'c-child', {'conversation_id': 'c-child', 'platform': 'antigravity', 'role': 'child'})
			os.utime(c_child, (now_ts - 5.0, now_ts - 5.0))
			with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED):
				rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, now_ts=now_ts).run()
			self.assertEqual(['tk-new'], rep['abandoned_turns'])
			self.assertTrue((root / 'ꘖ/♺/turns/tk-new').is_dir() and (not c_child.exists()) and None is ActiveTurnPointer.read(tdir, 'c-dead'))
	# 2027-01-02
	# "Delete retired TurnSidecarCleaner module and warm-import references (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1685
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		self.assertIsNone(importlib.util.find_spec('Df.Harness.Completion.TurnSidecarCleaner'))
	# 2027-01-02
	# "Remove STALE_SECONDS TTL from IssueFirstPostToolReceipt and route V3 snapshots (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1686
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		self.assertFalse(hasattr(IssueFirstPostToolReceipt, 'STALE_SECONDS'))
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p2'
			tdir, snap_dir = (root / 'ꘖ/Ⰿ/♕/turns', root / 'ꘖ/♺/turns/tk-snap/posttool-snapshots')
			tdir.mkdir(parents=True, exist_ok=True)
			snap_dir.mkdir(parents=True, exist_ok=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			old_f = snap_dir / 'keep-old.json'
			old_f.write_text('{}\n', encoding='utf-8')
			os.utime(old_f, (1000.0, 1000.0))
			ctx = {'actor_cid': 'c-1', 'exec_cwd': root, 'platform': 'antigravity', 'primary_cid': 'c-1', 'turn_key': 'tk-snap', 'turns_dir': tdir}
			pay = {'cwd': str(root), 'tool_call_id': 'tc-1'}
			snap_p = IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'echo hi'}, pay, ctx)
			self.assertTrue(None is not snap_p and snap_dir == snap_p.parent and snap_p.is_file() and old_f.is_file())
			with patch.object(ExecutionReceiptRepository, 'record', return_value={'ok': True}):
				IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'echo hi'}, pay, ctx)
			self.assertFalse(snap_p.exists())
	# 2027-01-02
	# "Remove rogue TTLs from WorktreeIsolationGate and add V3 turns discovery + LivenessProbe (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1687
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t4(self) -> None:
		self.assertFalse(hasattr(WorktreeIsolationGate, 'STALLED_FAILED_TURN_MAX_AGE_SECONDS'))
		self.assertFalse(hasattr(WorktreeIsolationGate, '_WorktreeIsolationGate__ACTIVE_TURN_MAX_AGE_SECONDS'))
		with tempfile.TemporaryDirectory() as tmp:
			ws, ext = (Path(tmp).resolve() / 'ws', Path(tmp).resolve() / 'ext')
			tdir = ws / 'ꘖ/Ⰿ/♕/turns'
			tdir.mkdir(parents=True)
			(ext / '.git').mkdir(parents=True)
			(ws / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(ext / 'a.py').write_text('x = 1\n', encoding='utf-8')
			for nm, cid in (('t1.json', 'c1'), ('t2.json', 'c2')):
				(tdir / nm).write_text(json.dumps({'conversation_id': cid, 'platform': 'antigravity', 'project_root': str(ext), 'status': 'open', 'updated_at': '2020-01-01T00:00:00+00:00'}), encoding='utf-8')
			gate = WorktreeIsolationGate()
			with patch.object(ActiveWorktreeLocator, 'list_active_worktrees', return_value=[]):
				with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_RUNNING_LIVE):
					self.assertIsNotNone(gate.check('edit_file', {'Path': str(ext / 'a.py')}, {'cwd': str(ws)}))
				with patch.object(LivenessProbe, 'classify_platform_liveness', side_effect=lambda _s, c: LivenessProbe.STATE_MISSING_OR_KILLED if 'c2' == c else LivenessProbe.STATE_RUNNING_LIVE):
					self.assertIsNone(gate.check('edit_file', {'Path': str(ext / 'a.py')}, {'cwd': str(ws)}))
	# 2027-01-02
	# "Persist locally excluded .harness-owner.json passport in WorktreeCreator.begin() (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1688
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			repo = Path(tmp).resolve() / 'r'
			tdir, wt_base = (repo / 'ꘖ/Ⰿ/♕/turns', repo / 'ꘖ/♺/worktrees')
			for d in (tdir, repo / '.git/info'):
				d.mkdir(parents=True)
			(repo / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			ActiveTurnPointer.write(tdir, 'cid-wt', {'conversation_id': 'cid-wt', 'instance': 'A7', 'platform': 'antigravity', 'turn_key': 'tk-wt'})
			git_fn = lambda _r, *a: (Path(a[4]).mkdir(parents=True, exist_ok=True) if 'worktree' == a[0] and 'add' == a[1] else None) or SimpleNamespace(returncode=0 if 'show-ref' != a[0] else 1, stderr='', stdout='')
			with patch.dict(os.environ, {'ANTIGRAVITY_CONVERSATION_ID': 'cid-wt'}), patch.object(RepoGate, 'main_repo', return_value=repo), patch.object(RepoGate, 'git', return_value=b'deadbeef\n'), patch.object(RepoGate, 'run_read', return_value=SimpleNamespace(returncode=0, stdout=b'task/t-own\n')), patch.object(WorktreeExcludeManager, 'ensure', return_value={}), patch.object(WorktreeRegistryLock, 'hold', return_value=nullcontext()):
				WorktreeCreator(repo, 't-own', worktrees_dir=wt_base, git_exec_fn=git_fn).begin()
			own = json.loads((wt_base / 't-own/.harness-owner.json').read_text(encoding='utf-8'))
			self.assertEqual({'instance': 'A7', 'owner_conversation_id': 'cid-wt', 'owner_turn_key': 'tk-wt', 'platform': 'antigravity'}, own)
			self.assertIn('/.harness-owner.json', (repo / '.git/info/exclude').read_text(encoding='utf-8').splitlines())
	# 2027-01-02
	# "Replace ACTIVE_REPAIR_TTL_SECONDS with owner passport and LivenessProbe in LandTimeoutEscalationSpecification (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1689
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t6(self) -> None:
		self.assertFalse(hasattr(LandTimeoutEscalationSpecification, 'ACTIVE_REPAIR_TTL_SECONDS'))
		self.assertFalse(hasattr(LandTimeoutEscalationSpecification, 'CLOCK_FN'))
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			wt, sib, lp, tdir = (root / 'wt', root / 'sib', root / 'la.jsonl', root / 'ꘖ/Ⰿ/♕/turns')
			for d in (wt, sib, tdir):
				d.mkdir(parents=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(tdir / 'tk-fix.json').write_text(json.dumps({'conversation_id': 'c-fix', 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
			(sib / '.harness-owner.json').write_text(json.dumps({'owner_conversation_id': 'c-fix', 'owner_turn_key': 'tk-fix', 'platform': 'antigravity'}), encoding='utf-8')
			porc = f'worktree {root.as_posix()}\nbranch refs/heads/main\n\nworktree {wt.as_posix()}\nbranch refs/heads/task/a\n\nworktree {sib.as_posix()}\nbranch refs/heads/task/fix\n'.encode()
			row = json.dumps({'failed_module': '46', 'landed': False, 'stage': 'duration_ratchet', 'valid': False, 'worktree': wt.as_posix()})
			lp.write_text(f'{row}\n{row}\n', encoding='utf-8')
			rr = lambda a, check=False: SimpleNamespace(returncode=0, stdout=porc if 'worktree' == a[0] else (b' M scripts/Df/Harness/Tdd/PerTestDurationGate.py\n' if 'status' == a[0] else b''))
			with patch.object(RepoGate, 'run_read', side_effect=rr), patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_RUNNING_LIVE):
				r_live = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp)
			with patch.object(RepoGate, 'run_read', side_effect=rr), patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED):
				r_dead = LandTimeoutEscalationSpecification.check_preflight(root, wt, 'task/a', target_branch='main', workers=2, ledger_path=lp)
		self.assertTrue(None is not r_live and 'awaiting_active_repair_worktree' == r_live['stage'] and None is not r_dead and LandTimeoutEscalationSpecification.ESCALATION_STAGE == r_dead['stage'])
	# 2027-01-02
	# "Route dfh_endpoint_lock browser locks to ꘖ/♺/locks/browser on V3 projects (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1690
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3, v2 = (Path(tmp).resolve() / 'v3', Path(tmp).resolve() / 'v2')
			(v3 / 'ꘖ/Ⰿ/♕').mkdir(parents=True)
			(v3 / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(v2 / 'ꘖ/data').mkdir(parents=True)
			seen: list[Path] = []
			with patch.object(_browser_mod, 'locked', side_effect=lambda p: seen.append(Path(p).resolve()) or nullcontext()):
				with _browser_mod.dfh_endpoint_lock('http://127.0.0.1:9222', {'workspace_root': str(v3)}):
					pass
				with _browser_mod.dfh_endpoint_lock('http://127.0.0.1:9222', {'workspace_root': str(v2)}):
					pass
		self.assertEqual([(v3 / 'ꘖ/♺/locks/browser').resolve(), (v2 / 'ꘖ/data/browser-locks').resolve()], [p.parent for p in seen])
	# 2027-01-02
	# "Route worktree and parity runtime lookups to V3 contours (Slice B3)":
	# https://github.com/dmitry-ai/harness/issues/1712
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3 = Path(tmp).resolve() / 'v3'
			wt, gd = (v3 / 'ꘖ/♺/worktrees/wt-v3', v3 / 'gd')
			wt.mkdir(parents=True)
			gd.mkdir(parents=True)
			(gd / 'HEAD').write_text('ref: refs/heads/task/v3\n', encoding='utf-8')
			(wt / '.git').write_text(f'gitdir: {gd}\n', encoding='utf-8')
			found = ActiveWorktreeLocator.list_active_worktrees(v3)
			self.assertEqual([{'branch': 'task/v3', 'name': 'wt-v3', 'path': wt.resolve().as_posix()}], found)
	# 2027-01-02
	# "Route compaction recovery and arch review lookups to V3 contours (Slice B4)":
	# https://github.com/dmitry-ai/harness/issues/1713
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			v3 = Path(tmp).resolve() / 'v3'
			ev = v3 / 'ꘖ/Ⰿ/♕/KB/Evidence/GitHub/acme__repo/issue-42.json'
			ev.parent.mkdir(parents=True)
			ev.write_text(json.dumps({'body': 'V3 issue body'}), encoding='utf-8')
			with patch('Df.Harness.Arch.StrategicPivotPackager.IssueSpecHydrator.hydrate', return_value=''):
				self.assertEqual('V3 issue body', StrategicPivotPackager._StrategicPivotPackager__load_issue_body('https://github.com/acme/repo/issues/42', (v3, v3), None))