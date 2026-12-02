# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Check not_planned state_reason in TurnAuditor.__bind_issue_repos": https://github.com/dmitry-ai/harness/issues/534
from __future__ import annotations
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
_REPO = 'org/demo'
# @used-by :meth:`TurnAuditorNotPlannedCloseTests.test_completed_close_without_commit_still_fails_audit()`
# @used-by :meth:`TurnAuditorNotPlannedCloseTests.test_not_planned_close_without_commit_passes_audit()`
def _seed_project(base: Path, issue_num: int, state_reason: str) -> tuple[Path, dict, dict, str]:
	proj = (base / 'proj').resolve()
	(proj / '.agents').mkdir(parents=True)
	repo = proj / 'code'
	repo.mkdir(parents=True)
	(repo / 'README.md').write_text('# Demo\n', encoding='utf-8', newline='\n')
	for args in (('init', '-b', 'main'), ('config', 'user.email', 't@example.com'), ('config', 'user.name', 'Test'), ('remote', 'add', 'origin', f'https://github.com/{_REPO}.git'), ('add', '.'), ('commit', '--no-verify', '-m', 'init')):
		subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, timeout=30, check=True)
	ev_dir = proj / '\ua616/KB/Evidence/GitHub/org__demo'
	ev_dir.mkdir(parents=True)
	url = f'https://github.com/{_REPO}/issues/{issue_num}'
	(ev_dir / f'issue-{issue_num}.json').write_text(json.dumps({'url': url, 'html_url': url, 'repo': _REPO, 'kind': 'issue', 'number': issue_num, 'issue_number': issue_num, 'title': 'Demo issue', 'state': 'closed', 'state_reason': state_reason, 'body': '# Problem\n\nDemo.  \n'}), encoding='utf-8')
	turn = {'issue_actions': [{'repo': _REPO, 'number': issue_num, 'url': url, 'action': 'close', 'state': 'closed'}]}
	turn_state = {'github_issues': {url: {'repo': _REPO, 'number': issue_num, 'url': url, 'state': 'closed', 'state_reason': state_reason, 'last_action': 'close', 'actions': ['close'], 'comment_ids': []}}}
	resp = f'Closed [Issue #{issue_num}]({url}).  \n'
	return (proj, turn, turn_state, resp)
class TurnAuditorNotPlannedCloseTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_completed_close_without_commit_still_fails_audit(self) -> None:
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		with tempfile.TemporaryDirectory() as td:
			proj, turn, turn_state, resp = _seed_project(Path(td), 11, 'completed')
			res = TurnAuditor(proj, turn, turn_state, resp).audit()
			self.assertFalse(res['verified'], res)
			self.assertTrue(any(('no commit' in v for v in res['violations'])), res['violations'])
	# @used-by :mod:`unittest`
	def test_not_planned_close_without_commit_passes_audit(self) -> None:
		from Df.Harness.Issue.TurnAuditor import TurnAuditor
		with tempfile.TemporaryDirectory() as td:
			proj, turn, turn_state, resp = _seed_project(Path(td), 10, 'not_planned')
			res = TurnAuditor(proj, turn, turn_state, resp).audit()
			self.assertTrue(res['verified'], res)
			self.assertEqual([], res['violations'])
if '__main__' == __name__:
	unittest.main()
