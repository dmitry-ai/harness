# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.RedirectedActionResolver import RedirectedActionResolver
from Df.Harness.Gate.SubprocessHygienePreToolGate import SubprocessHygienePreToolGate
from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
import atexit
import importlib
import json
import tempfile
import unittest
for _m in ('Df.Harness.Command.CommandParser', 'Df.Harness.Command.GitWriteCommandInspector', 'Df.Harness.Gate.GeneratedArtifactSpecification', 'Df.Harness.Gate.LandedRepoResolutionSpecification', 'Df.Harness.Git.MainCheckoutMutationSpecification'):
	importlib.import_module(_m)
# 2027-01-01
# "Resolve redirected CLI denials in UnresolvedActionLedger":
# https://github.com/dmitry-ai/harness/issues/1592
class T241(unittest.TestCase):
	_TD = tempfile.TemporaryDirectory()
	atexit.register(_TD.cleanup)
	_BASE = Path(_TD.name).resolve()
	_RA = _BASE / 'ra'
	(_RA / '.git').mkdir(parents=True, exist_ok=True)
	_WARM = ExecutionReceiptRepository.resolve_turns_dir(_RA)
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(ShellCallNormalizer.SHELL_TOOLS, UnresolvedActionLedger.SHELL_TOOLS)
		tdir, pay, bind = self._seed_turn('t1', '11111111-1111-4111-8111-111111111111', 'tk1')
		issue_deny = {'decision': 'deny', 'reason': 'REJECTED (SCOPE-2-EXTERNAL-WRITE-GATE): Direct gh issue write prohibited; use df_github_issue.py.'}
		rel_deny = {'decision': 'deny', 'reason': 'REJECTED (SCOPE-2-EXTERNAL-WRITE-GATE): Direct gh release write prohibited; use harness.py github-release.'}
		other_deny = {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-ISSUE-FIRST-GATE): open issue first'}
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			UnresolvedActionLedger.record_outcome('exec', {'cmd': 'gh issue create --title x'}, pay, issue_deny)
			UnresolvedActionLedger.record_outcome('exec', {'cmd': 'python harness.py github-release --tag v1'}, pay, {'decision': 'allow'})
			self.assertEqual(1, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk1')))
			UnresolvedActionLedger.record_outcome('exec', {'cmd': 'python df_github_issue.py create --title x'}, pay, {'decision': 'allow'})
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk1'))
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'gh release create v1'}, pay, rel_deny)
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'python df_github_issue.py edit --issue 1'}, pay, {'decision': 'allow'})
			self.assertEqual(1, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk1')))
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'python harness.py github-release --tag v1'}, pay, {'decision': 'allow'})
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk1'))
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'gh pr merge 1'}, pay, other_deny)
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'python df_github_issue.py create --title x'}, pay, {'decision': 'allow'})
			self.assertEqual(1, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk1')))
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		tdir, pay, bind = self._seed_turn('t2', '22222222-2222-4222-8222-222222222222', 'tk2')
		wta, wtb = (self._BASE / 'ꘖ/data/worktrees/wta', self._BASE / 'ꘖ/data/worktrees/wtb')
		wt_deny = {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-GIT-GATE): use harness.py worktree-cleanup'}
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{self._RA}" worktree remove "ꘖ/data/worktrees/wta"'}, pay, wt_deny)
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'python harness.py worktree-cleanup "{wtb}"'}, pay, {'decision': 'allow'})
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'python harness.py worktree-land --repo "{self._RA}" --wait-ticket t1'}, pay, {'decision': 'allow'})
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'python harness.py worktree-land "{wta}" --keep'}, pay, {'decision': 'allow'})
			self.assertEqual(1, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk2')))
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'python harness.py worktree-land "{wtb}" "{wta}" --batch'}, pay, {'decision': 'allow'})
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk2'))
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'git -C "{self._RA}" worktree remove custom_wt'}, pay, wt_deny)
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': f'python harness.py worktree-cleanup "{self._RA}" custom_wt'}, pay, {'decision': 'allow'})
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk2'))
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		self.assertTrue(all((RedirectedActionResolver.is_valid_exe_stem(s) for s in ('gh', '7z', 'python3.12', 'docker-compose'))))
		self.assertFalse(any((RedirectedActionResolver.is_valid_exe_stem(s) for s in ('', '101', '123.45', '}', 'a;b'))))
		tdir, pay, bind = self._seed_turn('t3', '33333333-3333-4333-8333-333333333333', 'tk3')
		skips = ({'advisory': {'rule_id': 'R1'}, 'decision': 'deny', 'reason': 'REJECTED (G): hint'}, {'decision': 'deny', 'reason': '[HARNESS HINT] use pwsh', 'soft_redirect': True}, {'decision': 'deny', 'reason': 'REJECTED (ON-DEMAND-RULE-READ-GATE): read 11'}, {'decision': 'deny', 'reason': 'REJECTED (EXEC-2-TEST-FAILFAST-GATE): add -x'}, {'decision': 'deny', 'reason': f'REJECTED ({SubprocessHygienePreToolGate.NAME}): >nul'}, {'decision': 'deny', 'reason': 'REJECTED (EXEC-1-LEGACY-POWERSHELL-GATE): use pwsh'})
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': '101 --status'}, pay, {'decision': 'deny', 'reason': 'REJECTED (EXEC-5-GATE): blocked'})
			for dec in skips:
				UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'custom-tool --write'}, pay, dec)
			self.assertEqual([], UnresolvedActionLedger.read_unresolved(tdir, 'tk3'))
			UnresolvedActionLedger.record_outcome('edit_file', {'Path': str(self._BASE / 'real.py')}, pay, {'decision': 'deny', 'reason': f'REJECTED ({SubprocessHygienePreToolGate.NAME}): missing DEVNULL'})
			self.assertEqual(1, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk3')))
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		tdir, pay, bind = self._seed_turn('t4', '44444444-4444-4444-8444-444444444444', 'tk4')
		dep_deny = {'decision': 'deny', 'reason': 'REJECTED (APP-ASPECTS-GATE): Raw remote transfer (sftp) blocked; use harness.py magento-deploy'}
		hyg_deny = {'decision': 'deny', 'reason': 'REJECTED (SERVER-HYGIENE-GATE): no .bak over ssh'}
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'sftp prod:/var/www'}, pay, dep_deny)
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'ssh prod "cp a a.bak"'}, pay, hyg_deny)
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'python harness.py magento-deploy verify-local .'}, pay, {'decision': 'allow'})
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'python harness.py magento-deploy run . --dry-run'}, pay, {'decision': 'allow'})
			self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk4')))
			UnresolvedActionLedger.record_outcome('run_command', {'CommandLine': 'python harness.py magento-deploy run . --env prod'}, pay, {'decision': 'allow'})
			rem = UnresolvedActionLedger.read_unresolved(tdir, 'tk4')
			self.assertEqual([f'cmd:exe:ssh:{self._BASE.as_posix().lower()}'], [e['target_key'] for e in rem])
			UnresolvedActionLedger.record_outcome('apply_patch', {'Path': str(self._BASE / 'fb.py'), 'input': 'no headers here'}, pay, {'decision': 'deny', 'reason': 'REJECTED (EXEC-2-TDD-GATE): no red'})
			self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk4')))
		lp = UnresolvedActionLedger.ledger_path(tdir, 'tk4')
		doc = json.loads(lp.read_text(encoding='utf-8'))
		doc['entries']['cmd:exe:101:x'] = {'denied_at': '2027-01-01T00:00:00+00:00', 'gate_name': 'EXEC-5-GATE', 'repo_root': '', 'resolved': False, 'target_display': '101', 'target_key': 'cmd:exe:101:x'}
		lp.write_text(json.dumps(doc), encoding='utf-8')
		self.assertEqual(2, len(UnresolvedActionLedger.read_unresolved(tdir, 'tk4')))
	# 2027-01-02
	# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
	# https://github.com/dmitry-ai/harness/issues/1711
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		entries = {'cmd:git:repo:worktree': {'denied_at': '2027-01-02T00:00:00+00:00', 'gate_name': 'EXEC-5-GIT-GATE', 'repo_root': '', 'resolved': False, 'target_display': 'git worktree remove C:/proj/ꘖ/♺/worktrees/w_v3', 'target_key': 'cmd:git:repo:worktree'}}
		ok = RedirectedActionResolver.resolve_redirected_entries(entries, {'target_key': 'cmd:harness:worktree-cleanup'}, {'command': 'python harness.py worktree-cleanup C:/proj/ꘖ/♺/worktrees/w_v3'}, '2027-01-02T00:01:00+00:00')
		self.assertTrue(ok and entries['cmd:git:repo:worktree']['resolved'])
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`T241.t1()`
	# @used-by :meth:`T241.t2()`
	# @used-by :meth:`T241.t3()`
	# @used-by :meth:`T241.t4()`
	@classmethod
	def _seed_turn(cls, sub: str, cid: str, tk: str) -> tuple[Path, dict, dict]:
		tdir = cls._BASE / sub / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		return (tdir, {'conversationId': cid, 'cwd': str(cls._BASE)}, {'session_id': cid, 'turn_key': tk, 'turns_dir': tdir})