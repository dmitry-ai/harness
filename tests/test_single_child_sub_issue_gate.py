# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
import argparse
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
SLUG = 'acme/demo'
# @used-by :meth:`SingleChildSubIssueGateTests.test_acceptance_gate_blocks_completed_close_for_single_child_parent_but_allows_not_planned_or_two_children()`
# @used-by :meth:`SingleChildSubIssueGateTests.test_turn_auditor_exempts_not_planned_parent_closure()`
# @used-by :meth:`SingleChildSubIssueGateTests.test_turn_auditor_flags_single_child_created_and_closed_in_same_turn()`
def _seed_single_child_repo(base: Path) -> tuple[Path, Path]:
	repo = base / 'repo'
	ev_dir = base / 'ꘖ/KB/Evidence/GitHub/acme__demo'
	ev_dir.mkdir(parents=True, exist_ok=True)
	repo.mkdir(parents=True, exist_ok=True)
	subprocess.run(['git', 'init'], cwd=str(repo), stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	subprocess.run(['git', 'config', 'user.email', 't@example.com'], cwd=str(repo), stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	subprocess.run(['git', 'config', 'user.name', 'Test'], cwd=str(repo), stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	url_p = f'https://github.com/{SLUG}/issues/14'
	url_c = f'https://github.com/{SLUG}/issues/15'
	(ev_dir / 'issue-14.json').write_text(json.dumps({'url': url_p, 'html_url': url_p, 'repo': SLUG, 'number': 14, 'state': 'open', 'title': 'Parent', 'body': 'Parent body.'}), encoding='utf-8')
	(ev_dir / 'issue-15.json').write_text(json.dumps({'url': url_c, 'html_url': url_c, 'repo': SLUG, 'number': 15, 'state': 'closed', 'title': 'Sole child', 'parent_number': 14, 'body': f'Parent: #14\n// {url_c}\n'}), encoding='utf-8')
	(repo / 'app.py').write_text(f'# {url_c}\nX = 1\n', encoding='utf-8')
	subprocess.run(['git', 'add', 'app.py'], cwd=str(repo), stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	subprocess.run(['git', 'commit', '--no-verify', '-m', url_c], cwd=str(repo), stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	return (base, repo)
# 2026-12-17
# "Block single-child sub-issue decomposition and multi-task bundling in Harness":
# https://github.com/dmitry-ai/harness/issues/773
class SingleChildSubIssueGateTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_acceptance_gate_blocks_completed_close_for_single_child_parent_but_allows_not_planned_or_two_children(self) -> None:
		from Df.Harness.Issue.AcceptanceGate import AcceptanceGate
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		with tempfile.TemporaryDirectory() as tmp:
			proj, repo = _seed_single_child_repo(Path(tmp))
			ws = EvidenceWorkspace()
			with patch('agent_tools.addon_observability.check_close_companion_health', return_value=None):
				_, err, stage = AcceptanceGate(repo, SLUG, 14, project_root=proj).check_readiness(ws, argparse.Namespace(repo_root=str(repo), reason='completed'), [], verify_fn=lambda *_a, **_k: {'child_issues': [15], 'commit_sha': 'abc'}, is_tracked_fn=lambda _p: True)
			self.assertEqual('pre_flight_commit_check', stage)
			self.assertIsNotNone(err)
			self.assertIn('SINGLE_CHILD_SUB_ISSUE', err)
			with patch('agent_tools.addon_observability.check_close_companion_health', return_value=None), patch.object(AcceptanceGate, 'check_receipt', return_value=None):
				_, err_np, _ = AcceptanceGate(repo, SLUG, 14, project_root=proj).check_readiness(ws, argparse.Namespace(repo_root=str(repo), reason='not_planned'), [], verify_fn=lambda *_a, **_k: {'child_issues': [15], 'commit_sha': 'abc'}, is_tracked_fn=lambda _p: True)
			self.assertIsNone(err_np)
			ev_dir = proj / 'ꘖ/KB/Evidence/GitHub/acme__demo'
			url_c2 = f'https://github.com/{SLUG}/issues/16'
			(ev_dir / 'issue-16.json').write_text(json.dumps({'url': url_c2, 'html_url': url_c2, 'repo': SLUG, 'number': 16, 'state': 'closed', 'title': 'Second child', 'parent_number': 14, 'body': 'Parent: #14\n'}), encoding='utf-8')
			with patch('agent_tools.addon_observability.check_close_companion_health', return_value=None), patch.object(AcceptanceGate, 'check_receipt', return_value=None):
				_, err_two, _ = AcceptanceGate(repo, SLUG, 14, project_root=proj).check_readiness(ws, argparse.Namespace(repo_root=str(repo), reason='completed'), [], verify_fn=lambda *_a, **_k: {'child_issues': [15, 16], 'commit_sha': 'abc'}, is_tracked_fn=lambda _p: True)
			self.assertIsNone(err_two)
			(ev_dir / 'issue-16.json').write_text(json.dumps({'url': url_c2, 'html_url': url_c2, 'repo': SLUG, 'number': 16, 'state': 'closed', 'state_reason': 'not_planned', 'title': 'Cancelled second child', 'parent_number': 14, 'body': 'Parent: #14\n'}), encoding='utf-8')
			with patch('agent_tools.addon_observability.check_close_companion_health', return_value=None):
				_, err_mixed, _ = AcceptanceGate(repo, SLUG, 14, project_root=proj).check_readiness(ws, argparse.Namespace(repo_root=str(repo), reason='completed'), [], verify_fn=lambda *_a, **_k: {'child_issues': [15], 'commit_sha': 'abc'}, is_tracked_fn=lambda _p: True)
			self.assertIsNotNone(err_mixed)
			self.assertIn('SINGLE_CHILD_SUB_ISSUE', err_mixed)
	# @used-by :mod:`unittest`
	def test_turn_auditor_flags_single_child_created_and_closed_in_same_turn(self) -> None:
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		with tempfile.TemporaryDirectory() as tmp:
			proj, repo = _seed_single_child_repo(Path(tmp))
			url_p = f'https://github.com/{SLUG}/issues/14'
			url_c = f'https://github.com/{SLUG}/issues/15'
			turn = {
				'touched_files': [str(repo / 'app.py')],
				'issue_actions': [
					{'action': 'create', 'repo': SLUG, 'number': 14, 'url': url_p, 'state': 'open'},
					{'action': 'create', 'repo': SLUG, 'number': 15, 'url': url_c, 'state': 'open', 'parent_number': 14},
					{'action': 'close', 'repo': SLUG, 'number': 15, 'url': url_c, 'state': 'closed', 'parent_number': 14},
				],
			}
			aud = TurnAuditor(proj, turn, turn_state={})
			aud.candidate_repos = (repo,)
			aud.workspace.origin_repo_slug = lambda _p: SLUG
			aud.repo_touched = {repo: {'app.py'}}
			aud.turn_issues = TurnAuditor.collect_turn_issues(turn, {})
			aud.check_multi_subtask_decomposition({repo: {url_c}}, {repo: {url_c}})
			self.assertTrue(any(('SINGLE_CHILD_SUB_ISSUE' in v for v in aud.violations)), aud.violations)
			hist_aud = TurnAuditor(proj, {'touched_files': [str(repo / 'app.py')], 'issue_actions': [{'action': 'close', 'repo': SLUG, 'number': 15, 'url': url_c, 'state': 'closed', 'parent_number': 14}]}, turn_state={})
			hist_aud.candidate_repos = (repo,)
			hist_aud.workspace.origin_repo_slug = lambda _p: SLUG
			hist_aud.repo_touched = {repo: {'app.py'}}
			hist_aud.turn_issues = TurnAuditor.collect_turn_issues(hist_aud.turn, {})
			hist_aud.check_multi_subtask_decomposition({repo: {url_c}}, {repo: {url_c}})
			self.assertFalse(any(('SINGLE_CHILD_SUB_ISSUE' in v for v in hist_aud.violations)), hist_aud.violations)
			np_turn = {'touched_files': [str(repo / 'app.py')], 'issue_actions': [{'action': 'create', 'repo': SLUG, 'number': 14, 'url': url_p, 'state': 'open'}, {'action': 'create', 'repo': SLUG, 'number': 15, 'url': url_c, 'state': 'open', 'parent_number': 14}, {'action': 'close', 'repo': SLUG, 'number': 15, 'url': url_c, 'state': 'closed', 'state_reason': 'not_planned', 'parent_number': 14}]}
			(proj / 'ꘖ/KB/Evidence/GitHub/acme__demo/issue-15.json').write_text(json.dumps({'url': url_c, 'html_url': url_c, 'repo': SLUG, 'number': 15, 'state': 'closed', 'state_reason': 'not_planned', 'title': 'Cancelled child', 'parent_number': 14, 'body': f'Parent: #14\n// {url_c}\n'}), encoding='utf-8')
			np_aud = TurnAuditor(proj, np_turn, turn_state={})
			np_aud.candidate_repos = (repo,)
			np_aud.workspace.origin_repo_slug = lambda _p: SLUG
			np_aud.repo_touched = {repo: {'app.py'}}
			np_aud.turn_issues = TurnAuditor.collect_turn_issues(np_turn, {})
			np_aud.check_multi_subtask_decomposition({repo: {url_c}}, {repo: {url_c}})
			self.assertFalse(any(('SINGLE_CHILD_SUB_ISSUE' in v for v in np_aud.violations)), np_aud.violations)
	# @used-by :mod:`unittest`
	def test_turn_auditor_exempts_not_planned_parent_closure(self) -> None:
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		with tempfile.TemporaryDirectory() as tmp:
			proj, repo = _seed_single_child_repo(Path(tmp))
			url_p, url_c = (f'https://github.com/{SLUG}/issues/14', f'https://github.com/{SLUG}/issues/15')
			ev_dir = proj / 'ꘖ/KB/Evidence/GitHub/acme__demo'
			(ev_dir / 'issue-14.json').write_text(json.dumps({'url': url_p, 'html_url': url_p, 'repo': SLUG, 'number': 14, 'state': 'closed', 'state_reason': 'not_planned', 'title': 'Aborted parent', 'body': 'Parent body.'}), encoding='utf-8')
			turn = {'touched_files': [str(repo / 'app.py')], 'issue_actions': [{'action': 'create', 'repo': SLUG, 'number': 14, 'url': url_p, 'state': 'open'}, {'action': 'create', 'repo': SLUG, 'number': 15, 'url': url_c, 'state': 'open', 'parent_number': 14}, {'action': 'close', 'repo': SLUG, 'number': 15, 'url': url_c, 'state': 'closed', 'parent_number': 14}, {'action': 'close', 'repo': SLUG, 'number': 14, 'url': url_p, 'state': 'closed', 'state_reason': 'not_planned'}]}
			aud = TurnAuditor(proj, turn, turn_state={})
			aud.candidate_repos = (repo,)
			aud.workspace.origin_repo_slug = lambda _p: SLUG
			aud.repo_touched = {repo: {'app.py'}}
			aud.turn_issues = TurnAuditor.collect_turn_issues(turn, {})
			aud.check_multi_subtask_decomposition({repo: {url_c}}, {repo: {url_c}})
			self.assertFalse(any(('SINGLE_CHILD_SUB_ISSUE' in v for v in aud.violations)), aud.violations)
