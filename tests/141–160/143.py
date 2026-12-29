# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreePathResolver import WorktreePathResolver
from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor
from Df.Harness.Issue.CommentGrounder import CommentGrounder
from Df.Harness.Issue.CompetingTurnChecker import CompetingTurnChecker
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.IssueEvidenceGrounder import IssueEvidenceGrounder
from Df.Harness.Issue.IssueLintRunner import IssueLintRunner
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.OrphanTurnIssueSpecification import OrphanTurnIssueSpecification
from Df.Harness.Issue.ParityAuditor import ParityAuditor
from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
from Df.Harness.Issue.ReadCache import ReadCache
from Df.Harness.Issue.RepoLocator import RepoLocator
from Df.Harness.Issue.ScopeCompletenessChecker import ScopeCompletenessChecker
from Df.Harness.Issue.Service import Service
from Df.Harness.Issue.TurnAuditor import TurnAuditor
from Df.Harness.Issue.TurnIssueDisclosureSpecification import TurnIssueDisclosureSpecification
from Df.Harness.Issue.TurnProvenanceRepository import TurnProvenanceRepository
from Df.Harness.lib.grounding import dfh_markdown_parser
from agent_tools import path_registry
import argparse
import atexit
import json
import shutil
import tempfile
import unittest
# 2026-12-29
# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
# https://github.com/dmitry-ai/harness/issues/1279
class T143(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t143_')).resolve()
	_WARM = (CompetingTurnChecker, EvidenceWorkspace(), IssueEvidenceGrounder.ground_text('Warm.\n', None, {'project_root': _TMP_ROOT}), Linter(), LocalSourceAuditor, OrphanTurnIssueSpecification, ParityAuditor, ProblemBlockTargetResolver, ReadCache, ReadOnlyTurnSpecification, RepoGate, ScopeCompletenessChecker, TurnIssueDisclosureSpecification, TurnProvenanceRepository, WorktreePathResolver, dfh_markdown_parser(), path_registry.project_paths(_TMP_ROOT, exact_root=True))
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :meth:`T143.t1()`
	# @used-by :meth:`T143.t2()`
	# @used-by :meth:`T143.t3()`
	def _make_proj(self, name: str) -> tuple[Path, str]:
		root = self._TMP_ROOT / name
		(root / 'source').mkdir(parents=True, exist_ok=True)
		(root / 'source/metrics.txt').write_text('latency = 100 ms\n', encoding='utf-8')
		return (root, '## Summary\n\nSee [metrics.txt](source/metrics.txt): measured latency is 999 ms.\n')
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root, bad_body = self._make_proj('preflight_cli')
		bf = root / 'body.md'
		bf.write_text(bad_body, encoding='utf-8')
		lint_out: list[dict] = []
		args_ws = argparse.Namespace(body_file=str(bf), conversation=None, parent=None, project_root=str(root), repo='acme/demo', repo_root=None, target_locale='en-US', title='Check grounding', title_file=None)
		args_none = argparse.Namespace(body_file=str(bf), conversation=None, parent=None, project_root=None, repo='acme/demo', repo_root=None, target_locale='en-US', title='Check grounding', title_file=None)
		linter = SimpleNamespace(extract_parent_number=lambda *a, **k: None, lint=lambda *a, **k: [], lint_issue_scope=lambda *a, **k: [], parse_parent_arg=lambda *a, **k: None, read_utf8_no_bom_file=lambda p: (Path(p), Path(p).read_bytes(), Path(p).read_text(encoding='utf-8')), validate_repo=lambda r: r)
		with mock.patch('Df.Harness.Issue.IssueLintRunner.dump_json', side_effect=lint_out.append):
			rc_ws = IssueLintRunner(linter, args_ws).run()
			rc_none = IssueLintRunner(linter, args_none).run()
		self.assertEqual((2, 0), (rc_ws, rc_none))
		self.assertTrue(any(('LOCAL_SOURCE_GROUNDING_FAILED' == e.get('code') for e in lint_out[0]['body_errors'])))
		svc_out, api_calls = ([], [])
		self.addCleanup(Service.bind_runtime_hooks, dump_fn=None)
		Service.bind_runtime_hooks(dump_fn=svc_out.append)
		rc_mut = Service(api_fn=lambda *a, **k: api_calls.append(a), linter=linter).run_verified_mutation(action='create', consume_input=False, consumable=[], container_text=None, expected_body=bad_body, expected_title='Check grounding', id_key='number', kind='issue', project_root=root, read_fn=lambda _i: {}, repo='acme/demo', target_locale='en-US', write_fn=lambda: api_calls.append('write') or 1)
		self.assertEqual((2, []), (rc_mut, api_calls))
		self.assertTrue(any(('LOCAL_SOURCE_GROUNDING_FAILED' == e.get('code') for e in svc_out[0]['body_errors'])))
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root, bad_body = self._make_proj('parent_edit_and_comment')
		(root / 'ꘖ').mkdir(exist_ok=True)
		(root / 'code/.git').mkdir(parents=True, exist_ok=True)
		(root / 'code/.git/config').write_text('[remote "origin"]\n\turl = https://github.com/acme/local.git\n', encoding='utf-8')
		svc_out, methods = ([], [])
		self.addCleanup(Service.bind_runtime_hooks, dump_fn=None)
		Service.bind_runtime_hooks(dump_fn=svc_out.append)
		linter = SimpleNamespace(extract_parent_number=lambda *a, **k: None, lint=lambda *a, **k: [], parse_parent_arg=lambda p, _r: int(p) if p else None, validate_repo=lambda r: r)
		api_fn = lambda ep, method='GET', **_k: methods.append(method) or {'body': bad_body, 'id': 7, 'title': 'Existing'}
		args = argparse.Namespace(body_file=None, issue=12, label=None, parent='10', project_root=None, repo='acme/local', repo_root=str(root / 'code'), state=None, target_locale='en-US', title=None, title_file=None)
		rc_edit = Service(api_fn=api_fn, linter=linter).cmd_edit(args)
		self.assertEqual((2, ['GET']), (rc_edit, methods))
		self.assertTrue(any(('LOCAL_SOURCE_GROUNDING_FAILED' == e.get('code') for e in svc_out[0]['body_errors'])))
		cg_err = CommentGrounder(EvidenceWorkspace(), 'acme/local', [], project_root=root).check_grounding(bad_body)
		with mock.patch.object(RepoLocator, 'search_registry_and_roots', return_value=None), mock.patch.object(Path, 'cwd', return_value=self._TMP_ROOT), mock.patch.object(LocalSourceAuditor, 'run', side_effect=AssertionError('must skip zero-corpus plain text')):
			cg_cwd = CommentGrounder(EvidenceWorkspace(), 'acme/nonexistent', [], project_root=None).check_grounding('Plain comment without file links.')
		self.assertTrue(cg_err and (not cg_cwd))
	# 2026-12-29
	# "Unify pre-flight and post-flight issue body grounding in IssueEvidenceGrounder":
	# https://github.com/dmitry-ai/harness/issues/1279
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root, bad_body = self._make_proj('turn_auditor_parity')
		ev_dir = root / 'ꘖ/KB/Evidence/GitHub/acme__demo'
		ev_dir.mkdir(parents=True, exist_ok=True)
		(ev_dir / 'issue-10.json').write_text(json.dumps({'body': bad_body, 'number': 10, 'parent_number': 9, 'state': 'closed', 'title': 'Child issue'}), encoding='utf-8')
		(ev_dir / 'comment-20.json').write_text(json.dumps({'body': bad_body, 'id': 20}), encoding='utf-8')
		turn_state = {'conversation_id': 'c1', 'github_issues': {'https://github.com/acme/demo/issues/10': {'actions': ['create', 'comment'], 'comment_ids': [20], 'last_action': 'comment', 'number': 10, 'repo': 'acme/demo', 'state': 'closed', 'url': 'https://github.com/acme/demo/issues/10'}}, 'platform': 'antigravity'}
		linter = SimpleNamespace(extract_parent_number=lambda *a, **k: None, lint=lambda *a, **k: [])
		with mock.patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None):
			ta = TurnAuditor(root, {'touched_files': []}, turn_state, 'Done https://github.com/acme/demo/issues/10', linter=linter)
			res = ta.audit()
		self.assertEqual(9, ta.resolve_parent_number('acme/demo', 10, require_parent_evidence=False))
		self.assertTrue(any(('body grounding error:' in v and '999' in v for v in res['violations'])))
		self.assertTrue(any(('comment https://github.com/acme/demo/issues/10#issuecomment-20 grounding error:' in v and '999' in v for v in res['violations'])))
		self.assertTrue(any(('missing saved API read-back Evidence JSON (issue-9.json)' in v for v in res['violations'])))
