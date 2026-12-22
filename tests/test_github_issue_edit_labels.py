# 2026-12-16 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import contextlib
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
# 2026-12-16 "Add --label support to df_github_issue.py edit": https://github.com/dmitry-ai/harness/issues/762
# @used-by :mod:`unittest`
class GithubIssueEditLabelsTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_cli_and_service_support_edit_labels(self) -> None:
		from Df.Harness.Issue.Service import Service
		from agent_tools.env_isolation_contracts import isolated_host_env
		from agent_tools.github_issue import build_parser
		with contextlib.redirect_stderr(io.StringIO()):
			args = build_parser().parse_args(['edit', '--repo', 'o/r', '--issue', '12', '--label', 'bug, QA', '-l', 'Logging', '-l', 'bug'])
		self.assertEqual(['bug, QA', 'Logging', 'bug'], args.label)
		calls: list[tuple[str, str, dict | None]] = []
		dumped: list[dict] = []
		with tempfile.TemporaryDirectory() as td, patch.dict('os.environ', isolated_host_env(), clear=False):
			root = Path(td)
			(root / '\ua616/data').mkdir(parents=True)
			args.project_root = str(root)
			args.repo_root = None
			args.conversation = '11111111-2222-3333-4444-555555555555'
			# @used-by :meth:`GithubIssueEditLabelsTests.test_01_cli_and_service_support_edit_labels()`
			def fake_api(endpoint: str, *, method: str='GET', payload: dict | None=None, paginate: bool=False) -> dict:
				calls.append((method, endpoint, payload))
				r: dict = {'number': 12}
				if 'PATCH' != method:
					r = {'number': 12, 'title': 'T', 'body': 'Body', 'state': 'open', 'html_url': 'https://github.com/o/r/issues/12', 'labels': [{'name': 'bug'}, {'name': 'QA'}, {'name': 'Logging'}]}
				return r
			# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
			prev_v, prev_d = (Service._Service__verify_fn, Service._Service__dump_fn)
			Service.bind_runtime_hooks(verify_fn=prev_v, dump_fn=dumped.append)
			try:
				rc = Service(api_fn=fake_api).cmd_edit(args)
			finally:
				Service.bind_runtime_hooks(verify_fn=prev_v, dump_fn=prev_d)
		self.assertEqual(0, rc)
		self.assertTrue(any(('PATCH' == m and {'labels': ['bug', 'QA', 'Logging']} == p for m, _e, p in calls)))
		self.assertEqual(['bug', 'QA', 'Logging'], dumped[-1].get('labels'))
	# @used-by :mod:`unittest`
	def test_02_requires_at_least_one_edit_field(self) -> None:
		from Df.Harness.Issue.Service import Service
		from agent_tools.github_issue import build_parser
		args = build_parser().parse_args(['edit', '--repo', 'o/r', '--issue', '12'])
		self.assertRaises(ValueError, Service().cmd_edit, args)
	# @used-by :mod:`unittest`
	def test_03_edit_labels_readback_mismatch_fails(self) -> None:
		from Df.Harness.Issue.Service import Service
		from agent_tools.env_isolation_contracts import isolated_host_env
		from agent_tools.github_issue import build_parser
		with contextlib.redirect_stderr(io.StringIO()):
			args = build_parser().parse_args(['edit', '--repo', 'o/r', '--issue', '12', '--label', 'bug, QA'])
		dumped: list[dict] = []
		with tempfile.TemporaryDirectory() as td, patch.dict('os.environ', isolated_host_env(), clear=False):
			root = Path(td)
			(root / '\ua616/data').mkdir(parents=True)
			args.project_root = str(root)
			args.repo_root = None
			args.conversation = '11111111-2222-3333-4444-555555555555'
			# @used-by :meth:`GithubIssueEditLabelsTests.test_03_edit_labels_readback_mismatch_fails()`
			def fake_api(_endpoint: str, *, method: str='GET', payload: dict | None=None, paginate: bool=False) -> dict:
				return {'number': 12} if 'PATCH' == method else {'number': 12, 'title': 'T', 'body': 'Body', 'state': 'open', 'html_url': 'https://github.com/o/r/issues/12', 'labels': [{'name': 'bug'}]}
			# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
			prev_v, prev_d = (Service._Service__verify_fn, Service._Service__dump_fn)
			Service.bind_runtime_hooks(verify_fn=prev_v, dump_fn=dumped.append)
			try:
				rc = Service(api_fn=fake_api).cmd_edit(args)
			finally:
				Service.bind_runtime_hooks(verify_fn=prev_v, dump_fn=prev_d)
		self.assertEqual(2, rc)
		self.assertEqual('post_flight_readback', dumped[-1].get('stage'))
		self.assertFalse(dumped[-1].get('exact_match'))
	# @used-by :mod:`unittest`
	def test_04_handles_string_label_entries_on_readback(self) -> None:
		from Df.Harness.Issue.Service import Service
		from agent_tools.env_isolation_contracts import isolated_host_env
		from agent_tools.github_issue import build_parser
		with contextlib.redirect_stderr(io.StringIO()):
			args = build_parser().parse_args(['edit', '--repo', 'o/r', '--issue', '12', '--label', 'bug, QA'])
		dumped: list[dict] = []
		with tempfile.TemporaryDirectory() as td, patch.dict('os.environ', isolated_host_env(), clear=False):
			root = Path(td)
			(root / '\ua616/data').mkdir(parents=True)
			args.project_root = str(root)
			args.repo_root = None
			args.conversation = '11111111-2222-3333-4444-555555555555'
			# @used-by :meth:`GithubIssueEditLabelsTests.test_04_handles_string_label_entries_on_readback()`
			def fake_api(_endpoint: str, *, method: str='GET', payload: dict | None=None, paginate: bool=False) -> dict:
				return {'number': 12} if 'PATCH' == method else {'number': 12, 'title': 'T', 'body': 'Body', 'state': 'open', 'html_url': 'https://github.com/o/r/issues/12', 'labels': ['bug', 'QA']}
			# 2026-12-22 "Supersede deleted-worktree code_diff findings on same-issue approved receipts": https://github.com/dmitry-ai/harness/issues/829
			prev_v, prev_d = (Service._Service__verify_fn, Service._Service__dump_fn)
			Service.bind_runtime_hooks(verify_fn=prev_v, dump_fn=dumped.append)
			try:
				rc = Service(api_fn=fake_api).cmd_edit(args)
			finally:
				Service.bind_runtime_hooks(verify_fn=prev_v, dump_fn=prev_d)
		self.assertEqual(0, rc)
		self.assertEqual(['bug', 'QA'], dumped[-1].get('labels'))
