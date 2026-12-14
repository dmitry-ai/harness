# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from Df.Harness.Tdd.Evaluator import Evaluator
from Df.Harness.Tdd.EventsExtractor import EventsExtractor
from Df.Harness.Tdd.OutcomeParser import OutcomeParser
# 2026-12-14 "Detect git rebase conflicts in compound PowerShell commands with exit code 0 in OutcomeParser": https://github.com/dmitry-ai/harness/issues/727
class TddCompoundRebaseConflictTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_outcome_parser_detects_compound_exit_zero_rebase_conflict_without_done_marker(self) -> None:
		conflict_zero = (
			'Command exited with code 0.\n\nCommand output:\n'
			'CONFLICT (content): Merge conflict in scripts/Df/Harness/Arch/Evaluator.py\n'
			'error: could not apply abc1234... https://github.com/dmitry-ai/harness/issues/724\n'
			'hint: Resolve all conflicts manually, mark them as resolved with\n'
			'scripts/Df/Harness/Arch/Evaluator.py\n'
		)
		res_conflict = OutcomeParser(conflict_zero).parse()
		self.assertEqual(0, res_conflict['exit_code'])
		self.assertTrue(res_conflict['has_rebase_conflict'])
		resolved_zero = conflict_zero + 'Successfully rebased and updated refs/heads/task/demo.\n'
		res_done = OutcomeParser(resolved_zero).parse()
		self.assertEqual(0, res_done['exit_code'])
		self.assertFalse(res_done['has_rebase_conflict'])
		clean_zero = 'Command exited with code 0.\n\nCommand output:\nSuccessfully rebased and updated refs/heads/task/demo.\n'
		self.assertFalse(OutcomeParser(clean_zero).parse()['has_rebase_conflict'])
		for banner in ('Current branch task/demo is up to date.', 'HEAD is up to date.', 'Fast-forwarded task/demo to main.'):
			up_to_date = f'Command exited with code 0.\n\nCommand output:\n{banner}\nResolve all conflicts manually\n'
			self.assertFalse(OutcomeParser(up_to_date).parse()['has_rebase_conflict'], banner)
	# @used-by :mod:`unittest`
	def test_02_evaluator_enters_rebase_conflict_on_compound_ps_rebase_exit_zero_and_clears_on_continue(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = root / 'repo'
			(repo / '.git').mkdir(parents=True)
			wt = root / '\ua616/data/worktrees/wt-compound-rebase'
			test_p, prod_p, extra_p = (wt / 'tests/test_a.py', wt / 'scripts/a.py', wt / 'scripts/b.py')
			compound_cmd = f'$wt = "{wt}"; git -C "$wt" rebase main; git --no-optional-locks -C "$wt" diff --name-only --diff-filter=U'
			compound_out = (
				'Command exited with code 0.\n\nCommand output:\n'
				'CONFLICT (content): Merge conflict in scripts/a.py\n'
				'error: could not apply 1111111... https://github.com/dmitry-ai/harness/issues/727\n'
				'scripts/a.py\n'
			)
			events = [
				EventsExtractor.build_file_write_event(1, test_p),
				EventsExtractor.build_command_event(2, f'python -m unittest -f "{test_p}"', 'Command exited with code 1.\nFAIL\n', cwd=root),
				EventsExtractor.build_file_write_event(3, prod_p),
				EventsExtractor.build_command_event(4, f'git -C "{wt}" commit -m "c1"', 'Command exited with code 0.\n[task/wt-compound-rebase 1111111] c1\n', cwd=root),
				EventsExtractor.build_command_event(5, compound_cmd, compound_out, cwd=root),
				EventsExtractor.build_file_write_event(6, prod_p),
				EventsExtractor.build_command_event(7, f'git -C "{wt}" rebase --continue', 'Command exited with code 0.\nSuccessfully rebased and updated refs/heads/task/wt-compound-rebase.\n', cwd=root),
				EventsExtractor.build_command_event(8, f'python -m unittest discover -s "{wt}/tests"', 'Command exited with code 0.\nRan 2 tests in 0.1s\nOK\n', cwd=root),
			]
			res_ok = Evaluator(events, project_root=root).evaluate()
			self.assertTrue(res_ok['verified'], res_ok['violations'])
			res_after = Evaluator([*events[:-1], EventsExtractor.build_file_write_event(8, extra_p), EventsExtractor.build_command_event(9, f'python -m unittest discover -s "{wt}/tests"', 'Command exited with code 0.\nRan 2 tests in 0.1s\nOK\n', cwd=root)], project_root=root).evaluate()
			self.assertFalse(res_after['verified'])
			self.assertTrue(any(('TDD-RED-GATE' in v for v in res_after['violations'])), res_after['violations'])
	# @used-by :mod:`unittest`
	def test_03_compound_abort_clears_or_prevents_rebase_conflict_and_preserves_red_gate(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = root / 'repo'
			(repo / '.git').mkdir(parents=True)
			wt = root / '\ua616/data/worktrees/wt-compound-abort'
			prod_p = wt / 'scripts/a.py'
			status_abort_events = [
				EventsExtractor.build_command_event(1, f'git -C "{wt}" rebase main', 'Command exited with code 1.\nCONFLICT (content): Merge conflict in scripts/a.py\n', cwd=root),
				EventsExtractor.build_command_event(2, f'git --no-optional-locks -C "{wt}" status; git -C "{wt}" rebase --abort', 'Command exited with code 0.\n(fix conflicts and then run "git rebase --continue")\n', cwd=root),
				EventsExtractor.build_file_write_event(3, prod_p),
			]
			res_status_abort = Evaluator(status_abort_events, require_final_full_green=False, project_root=root).evaluate()
			self.assertFalse(res_status_abort['verified'])
			self.assertTrue(any(('TDD-RED-GATE' in v for v in res_status_abort['violations'])), res_status_abort['violations'])
			start_abort_cmd = f'$wt = "{wt}"; git -C "$wt" rebase main; git -C "$wt" rebase --abort'
			self.assertEqual('abort', EventsExtractor.is_git_rebase_command(start_abort_cmd, cwd=root)[0])
			start_abort_events = [
				EventsExtractor.build_command_event(1, start_abort_cmd, 'Command exited with code 0.\nCONFLICT (content): Merge conflict in scripts/a.py\nerror: could not apply 1111111\n', cwd=root),
				EventsExtractor.build_file_write_event(2, prod_p),
			]
			res_start_abort = Evaluator(start_abort_events, require_final_full_green=False, project_root=root).evaluate()
			self.assertFalse(res_start_abort['verified'])
			self.assertTrue(any(('TDD-RED-GATE' in v for v in res_start_abort['violations'])), res_start_abort['violations'])
			abort_then_start_events = [
				EventsExtractor.build_command_event(1, f'git -C "{wt}" rebase main', 'Command exited with code 1.\nCONFLICT (content): Merge conflict in scripts/a.py\n', cwd=root),
				EventsExtractor.build_command_event(2, f'git -C "{wt}" rebase --abort; git -C "{wt}" rebase main', 'Command exited with code 0.\nSuccessfully rebased and updated refs/heads/task/wt-compound-abort.\n', cwd=root),
				EventsExtractor.build_file_write_event(3, prod_p),
			]
			res_abort_start = Evaluator(abort_then_start_events, require_final_full_green=False, project_root=root).evaluate()
			self.assertFalse(res_abort_start['verified'])
			self.assertTrue(any(('TDD-RED-GATE' in v for v in res_abort_start['violations'])), res_abort_start['violations'])
			already_rebasing_events = [
				EventsExtractor.build_command_event(1, f'git -C "{wt}" rebase main', 'Command exited with code 1.\nCONFLICT (content): Merge conflict in scripts/a.py\n', cwd=root),
				EventsExtractor.build_command_event(2, f'git -C "{wt}" rebase main; git --no-optional-locks -C "{wt}" diff --name-only --diff-filter=U', 'Command exited with code 0.\nfatal: It seems that there is already a rebase-merge directory, and I wonder if you are in the middle of another rebase.\nscripts/a.py\n', cwd=root),
				EventsExtractor.build_file_write_event(3, prod_p),
			]
			res_still_conflict = Evaluator(already_rebasing_events, require_final_full_green=False, project_root=root).evaluate()
			self.assertTrue(res_still_conflict['verified'], res_still_conflict['violations'])
	# @used-by :mod:`unittest`
	def test_04_readonly_rebase_inspection_and_unresolved_continue_keep_rebase_conflict(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			repo = root / 'repo'
			(repo / '.git').mkdir(parents=True)
			wt = root / '\ua616/data/worktrees/wt-rebase-liveness'
			prod_p = wt / 'scripts/a.py'
			for inspect_cmd in (f'git -C "{wt}" rebase --show-current-patch', f'git -C "{wt}" rebase --edit-todo'):
				inspect_events = [
					EventsExtractor.build_command_event(1, f'git -C "{wt}" rebase main', 'Command exited with code 1.\nCONFLICT (content): Merge conflict in scripts/a.py\n', cwd=root),
					EventsExtractor.build_command_event(2, inspect_cmd, 'Command exited with code 0.\ndiff --git a/scripts/a.py b/scripts/a.py\n', cwd=root),
					EventsExtractor.build_file_write_event(3, prod_p),
				]
				res_ins = Evaluator(inspect_events, require_final_full_green=False, project_root=root).evaluate()
				self.assertTrue(res_ins['verified'], (inspect_cmd, res_ins['violations']))
			for diag in ('scripts/a.py: needs merge\n', 'You must edit all merge conflicts and then\nmark them as resolved using git add\n', 'error: Committing is not possible because you have unmerged files.\n'):
				cont_events = [
					EventsExtractor.build_command_event(1, f'git -C "{wt}" rebase main', 'Command exited with code 1.\nCONFLICT (content): Merge conflict in scripts/a.py\n', cwd=root),
					EventsExtractor.build_command_event(2, f'git -C "{wt}" rebase --continue; git --no-optional-locks -C "{wt}" diff --name-only --diff-filter=U', f'Command exited with code 0.\n{diag}scripts/a.py\n', cwd=root),
					EventsExtractor.build_file_write_event(3, prod_p),
				]
				res_cont = Evaluator(cont_events, require_final_full_green=False, project_root=root).evaluate()
				self.assertTrue(res_cont['verified'], (diag, res_cont['violations']))
if '__main__' == __name__:
	unittest.main()