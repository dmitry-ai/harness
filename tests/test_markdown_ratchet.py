# 2026-11-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Enforce one-way legacy ratchet on edits to existing Markdown files in MarkdownSlopGate and ResponseAuditor":
# https://github.com/dmitry-ai/harness/issues/470
from __future__ import annotations
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor
from Df.Harness.Grounding.MarkdownBaselineResolver import MarkdownBaselineResolver
from Df.Harness.Grounding.MarkdownRatchet import MarkdownRatchet
from Df.Harness.Grounding.ResponseAuditor import ResponseAuditor
from Df.Harness.Hook.MarkdownSlopGate import MarkdownSlopGate
from Df.Harness.Text.DraftSnapshotter import DraftSnapshotter
# @used-by :func:`_init_git_repo()`
# @used-by :meth:`MarkdownRatchetTests.test_response_auditor_ratchets_against_pre_turn_commit_not_in_turn_commit()`
def _git(repo: Path, *args: str, commit_date: str | None=None) -> None:
	env = {**os.environ, 'GIT_AUTHOR_DATE': commit_date, 'GIT_COMMITTER_DATE': commit_date} if None is not commit_date else None
	subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], check=True, capture_output=True, stdin=subprocess.DEVNULL, timeout=30, env=env)
# @used-by :meth:`MarkdownRatchetTests.test_response_auditor_ratchets_against_pre_turn_commit_not_in_turn_commit()`
def _init_git_repo(root: Path) -> None:
	_git(root, 'init', '-b', 'main')
	cfg = root / '.git/config'
	cfg.write_text(cfg.read_text(encoding='utf-8') + '[user]\n\temail = test@example.com\n\tname = Test\n', encoding='utf-8')
# @used-by :mod:`unittest`
class MarkdownRatchetTests(unittest.TestCase):
	# 2026-11-29 "Lazy-load LocalSourceAuditor.ledger_tuples to prevent PreToolUse hook timeouts": https://github.com/dmitry-ai/harness/issues/471
	# @used-by :mod:`unittest`
	def test_local_source_auditor_lazy_loads_ledger_tuples_only_when_accessed(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			ev = root / '\ua616/KB/Evidence/srv_metrics.json'
			ev.parent.mkdir(parents=True, exist_ok=True)
			ev.write_text('{"plan": "M4", "vcpu": null, "mem_total": 16384, "swap_total": 0}\n', encoding='utf-8')
			draft = root / '\u2c0f/\u227b/\u2655/\U0001f582/Articles/2026/11/25/result/draft.md'
			draft.parent.mkdir(parents=True, exist_ok=True)
			cache: dict = {}
			auditor = LocalSourceAuditor(root, '# I\nPlan M4 saw 20 orders failed.\n', doc_path=draft, cache=cache)
			errs = auditor.run()
			self.assertTrue(any('VERIFY-1' in e for e in errs), errs)
			self.assertEqual({}, cache)
			self.assertTrue(bool(auditor.ledger_tuples))
			self.assertTrue(bool(cache))
	# @used-by :mod:`unittest`
	def test_markdown_ratchet_prioritizes_new_slop_and_preserves_grounding_multiplicity(self) -> None:
		before_slop = ['DOC-4 Line 10: Markdown table detected; Markdown tables are forbidden by rule DOC-4.', "DOC-4 Line 15: run-on text without a CommonMark hard line break detected.\nLine: old line"]
		same_slop = ['DOC-4 Line 22: Markdown table detected; Markdown tables are forbidden by rule DOC-4.', "DOC-4 Line 30: run-on text without a CommonMark hard line break detected.\nLine: old line"]
		self.assertEqual([], MarkdownRatchet.new_slop_issues(before_slop, same_slop))
		added_runon = [*same_slop, "DOC-4 Line 40: run-on text without a CommonMark hard line break detected.\nLine: brand new line"]
		new_slop = MarkdownRatchet.new_slop_issues(before_slop, added_runon)
		self.assertEqual(1, len(new_slop))
		self.assertIn('brand new line', new_slop[0])
		before_g = ['VERIFY-1 / LINK-1: Client deliverable metric', 'VERIFY-1 / LINK-1: Unverified metric (line 5)']
		shifted_g = ['VERIFY-1 / LINK-1: Client deliverable metric', 'VERIFY-1 / LINK-1: Unverified metric (line 18)']
		self.assertEqual([], MarkdownRatchet.new_grounding_issues(before_g, shifted_g))
		extra_dup = [*shifted_g, 'VERIFY-1 / LINK-1: Client deliverable metric']
		self.assertEqual(['VERIFY-1 / LINK-1: Client deliverable metric'], MarkdownRatchet.new_grounding_issues(before_g, extra_dup))
	# @used-by :mod:`unittest`
	def test_markdown_slop_gate_ratchets_legacy_edits_blocks_new_blocks_and_handles_cwd_and_mismatch(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			(root / '\ua616/KB/Evidence').mkdir(parents=True, exist_ok=True)
			rel_str = '\u2c0f/\u227b/\u2655/\U0001f582/Articles/2026/11/25/result/draft.md'
			draft = root / rel_str
			draft.parent.mkdir(parents=True, exist_ok=True)
			legacy = '# I\n## 1\nSee **\u00a71** below.\nNext line without break.\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\nOver the last month, 20 orders failed.\n'
			draft.write_text(legacy, encoding='utf-8')
			ok_rel = {'cwd': str(root), 'toolCall': {'name': 'edit_file', 'args': {'Path': rel_str, 'Target': '# I\n## 1\nSee **\u00a71** below.', 'Replacement': "# I\n<a name='I'></a>\n## 1\n<a name='I.1'></a>\nSee **[§1](#I.1)** below."}}}
			self.assertEqual({'decision': 'allow'}, MarkdownSlopGate(ok_rel).run())
			extra_metric = {'toolCall': {'name': 'edit_file', 'args': {'Path': str(draft), 'Target': '20 orders failed.', 'Replacement': '20 orders failed.\n\nAnother paragraph with 35 orders failed.'}}}
			self.assertEqual('deny', MarkdownSlopGate(extra_metric).run()['decision'])
			bad_table = {'toolCall': {'name': 'edit_file', 'args': {'Path': str(draft), 'Target': '20 orders failed.', 'Replacement': '20 orders failed.\n\n| C | D |\n| --- | --- |\n| 3 | 4 |'}}}
			self.assertEqual('deny', MarkdownSlopGate(bad_table).run()['decision'])
			mismatch_snip = {'toolCall': {'name': 'edit_file', 'args': {'Path': str(draft), 'Target': 'NO SUCH TARGET', 'Replacement': '| X | Y |\n| --- | --- |\n| 1 | 2 |\n'}}}
			self.assertEqual('deny', MarkdownSlopGate(mismatch_snip).run()['decision'])
			new_bad = {'toolCall': {'name': 'write_file', 'args': {'Path': str(draft.parent / 'brand_new.md'), 'Content': legacy}}}
			self.assertEqual('deny', MarkdownSlopGate(new_bad).run()['decision'])
	# @used-by :mod:`unittest`
	def test_response_auditor_ratchets_against_pre_turn_commit_not_in_turn_commit(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			(root / '\ua616/KB/Evidence').mkdir(parents=True, exist_ok=True)
			_init_git_repo(root)
			draft = root / '\u2c0f/\u227b/\u2655/\U0001f582/Articles/2026/11/25/result/draft.md'
			draft.parent.mkdir(parents=True, exist_ok=True)
			legacy = '# I\nOver the last month, 20 orders failed.\n'
			draft.write_text(legacy, encoding='utf-8')
			_git(root, 'add', '.')
			_git(root, 'commit', '-m', 'init', commit_date='2026-11-28T10:00:00Z')
			turn_state = {'created_at': '2026-11-29T10:00:00+00:00'}
			self.assertEqual(legacy, MarkdownBaselineResolver(draft).resolve())
			self.assertIsNone(MarkdownBaselineResolver(draft, turn={'turn_id': 'child-1'}).resolve())
			draft.write_text("# I\n<a name='I'></a>\nOver the last month, 20 orders failed.\n", encoding='utf-8')
			self.assertEqual([], ResponseAuditor(root, 'Done.  \n', [], touched_files=[str(draft)], turn_state=turn_state).validate())
			draft.write_text("# I\n<a name='I'></a>\nOver the last month, 20 orders failed.\n\nSecond block with 40 orders failed.\n", encoding='utf-8')
			_git(root, 'add', '.')
			_git(root, 'commit', '-m', 'in-turn', commit_date='2026-11-29T10:05:00Z')
			errs = ResponseAuditor(root, 'Done.  \n', [], touched_files=[str(draft)], turn_state=turn_state).validate()
			self.assertTrue(any('VERIFY-1' in e for e in errs), errs)
			new_doc = draft.parent / 'new_in_turn.md'
			new_doc.write_text(legacy, encoding='utf-8')
			_git(root, 'add', '.')
			_git(root, 'commit', '-m', 'new-in-turn', commit_date='2026-11-29T10:06:00Z')
			n_errs = ResponseAuditor(root, 'Done.  \n', [], touched_files=[str(new_doc)], turn_state=turn_state).validate()
			self.assertTrue(any('VERIFY-1' in e for e in n_errs), n_errs)
	# @used-by :mod:`unittest`
	def test_response_auditor_uses_draft_snapshot_on_non_git_workspace(self) -> None:
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve()
			(root / '\ua616/data').mkdir(parents=True, exist_ok=True)
			draft = root / '\u2c0f/\u227b/\u2655/\U0001f582/Articles/2026/11/25/result/draft.md'
			draft.parent.mkdir(parents=True, exist_ok=True)
			legacy = '# I\nOver the last month, 20 orders failed.\n'
			draft.write_text(legacy, encoding='utf-8')
			DraftSnapshotter(draft, 'turn-snap-1').snapshot()
			draft.write_text("# I\n<a name='I'></a>\nOver the last month, 20 orders failed.\n", encoding='utf-8')
			self.assertEqual(legacy, MarkdownBaselineResolver(draft, turn_state={'turn_key': 'turn-snap-1'}).resolve())
			self.assertEqual([], ResponseAuditor(root, 'Done.  \n', [], touched_files=[str(draft)], turn_state={'turn_key': 'turn-snap-1'}).validate())
			draft.write_text("# I\n<a name='I'></a>\nOver the last month, 20 orders failed.\n\nSecond block with 55 orders failed.\n", encoding='utf-8')
			errs = ResponseAuditor(root, 'Done.  \n', [], touched_files=[str(draft)], turn_state={'turn_key': 'turn-snap-1'}).validate()
			self.assertTrue(any('VERIFY-1' in e for e in errs), errs)
if '__main__' == __name__:
	unittest.main()
