# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Issue.IssueAtomicityVerifier import IssueAtomicityVerifier
from Df.Harness.Issue.IssueLintRunner import IssueLintRunner
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.RepoAuditor import RepoAuditor
from Df.Harness.Issue.Service import Service
from agent_tools import github_issue
import json
import tempfile
import unittest
# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
# @used-by :mod:`unittest`
class T80(unittest.TestCase):
	_GOOD_BODY = 'Scope Kind: `executable_code`\nTarget Slice: `scripts/a.py`\nAcceptance Invariant: Validates the single cohesive parser contract.\n'
	# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertFalse(hasattr(Linter, 'has_enumerated_slop_title'))
		self.assertFalse(hasattr(Linter, 'extract_unlinked_m_subtasks'))
		self.assertFalse(hasattr(github_issue, 'has_enumerated_slop_title'))
		self.assertFalse(hasattr(github_issue, 'extract_unlinked_m_subtask_roots'))
		self.assertNotIn('has_enumerated_slop_title', github_issue.__all__)
		self.assertNotIn('extract_unlinked_m_subtask_roots', github_issue.__all__)
		linter = Linter()
		self.assertEqual([], linter.lint('Implement encode, decode, and verify helpers', is_title=True, check_structure_policy=True))
		self.assertEqual([], linter.lint('Parent: #10\n## Plan\n- M-1: First item\n- M-2: Second item\n', is_title=False, check_structure_policy=True, parent_number=10))
		self.assertEqual(8, WorktreeAuditPolicy.MAX_WORKTREE_PROD_FILES)
	# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		IssueAtomicityVerifier.clear_cache()
		linter, empty = (Linter(), TurnAspectPolicy.empty())
		for hist in ('Fix #773 single child and #850 hook budgets', 'Combine #868 renderer and #873 lite preset', 'Bundle #959 sanitizer cleanup and T10 warmup'):
			errs_m = linter.lint_issue_scope(hist, 'Unstructured body.', {'extractor': self._fake_ext(False, ['A', 'B']), 'policy': empty})
			self.assertTrue({'BUNDLED_CONCERNS_DETECTED', 'MISSING_ATOMIC_ISSUE_PASSPORT'}.issubset({e['code'] for e in errs_m}), hist)
		for legit in ('Implement encode and decode helpers', 'Apply Pipes and Filters pipeline'):
			self.assertEqual([], linter.lint_issue_scope(legit, self._GOOD_BODY, {'extractor': self._fake_ext(True), 'policy': empty}), legit)
		cont = f'Old title\n{self._GOOD_BODY}'
		self.assertEqual([], linter.lint_issue_scope('Updated title', None, {'container_text': cont, 'extractor': self._fake_ext(True), 'policy': empty}))
		self.assertEqual([], linter.lint_issue_scope(None, self._GOOD_BODY, {'container_text': cont, 'extractor': self._fake_ext(True), 'policy': empty}))
		self.assertEqual([], linter.lint_issue_scope(None, None, {'policy': empty}))
		waived = TurnAspectPolicy(grants={'exec5.issue_atomic_scope': frozenset({'markdown_file'})})
		self.assertEqual([], linter.lint_issue_scope('Bundle A and B', 'No passport.', {'extractor': self._fake_ext(False, ['A', 'B']), 'policy': waived}))
	# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		dumped: list[dict] = []
		svc = Service(api_fn=lambda *_a, **_kw: {}, linter=Linter())
		with patch.object(Service, '_Service__dump', side_effect=dumped.append), patch.object(svc.workspace, 'persist_issue_evidence', return_value=None), patch('Df.Harness.Issue.Service.ExecutionReceiptRepository.record_issue_action'):
			rc_bad = svc.run_verified_mutation(action='create', repo='acme/demo', consumable=[], target_locale='en-US', container_text=None, expected_title='Fix parser', expected_body='No passport body.', write_fn=lambda: (_ for _ in ()).throw(AssertionError('must not write')), read_fn=lambda _i: {}, kind='issue', id_key='number', consume_input=False, project_root=None, parent_number=1)
			self.assertTrue(2 == rc_bad and any(('MISSING_ATOMIC_ISSUE_PASSPORT' == e['code'] for e in dumped[-1]['body_errors'])))
			good = f'Parent: #1\n{self._GOOD_BODY}'
			rc_ok = svc.run_verified_mutation(action='create', repo='acme/demo', consumable=[], target_locale='en-US', container_text=None, expected_title='Fix parser', expected_body=good, write_fn=lambda: 2, read_fn=lambda _i: {'body': good, 'html_url': 'https://github.com/acme/demo/issues/2', 'number': 2, 'state': 'open', 'title': 'Fix parser'}, kind='issue', id_key='number', consume_input=False, project_root=None, parent_number=1)
			rc_state = svc.run_verified_mutation(action='edit', repo='acme/demo', consumable=[], target_locale='en-US', container_text=None, expected_title=None, expected_body=None, write_fn=lambda: 2, read_fn=lambda _i: {'body': 'Legacy body.', 'html_url': 'https://github.com/acme/demo/issues/2', 'number': 2, 'state': 'closed', 'title': 'Legacy'}, kind='issue', id_key='number', consume_input=False, project_root=None, parent_number=1)
			rc_cmt = svc.run_verified_mutation(action='comment', repo='acme/demo', consumable=[], target_locale='en-US', container_text=None, expected_title=None, expected_body='Plain comment text.', write_fn=lambda: 9, read_fn=lambda _i: {'body': 'Plain comment text.', 'html_url': 'https://github.com/acme/demo/issues/2#issuecomment-9', 'id': 9}, kind='comment', id_key='comment_id', consume_input=False, project_root=None)
			self.assertEqual((0, 0, 0), (rc_ok, rc_state, rc_cmt))
	# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			bad_f, ok_f = (root / 'bad.md', root / 'ok.md')
			bad_f.write_text('Legacy issue body without passport.\n', encoding='utf-8')
			ok_f.write_text(f'Parent: #1\n{self._GOOD_BODY}', encoding='utf-8')
			out: list[dict] = []
			with patch('Df.Harness.Issue.IssueLintRunner.dump_json', side_effect=out.append):
				rc_b = IssueLintRunner(Linter(), SimpleNamespace(body_file=str(bad_f), conversation=None, parent='1', project_root=None, repo='acme/demo', target_locale='en-US', title='Fix parser', title_file=None)).run()
				rc_g = IssueLintRunner(Linter(), SimpleNamespace(body_file=str(ok_f), conversation=None, parent='1', project_root=None, repo='acme/demo', target_locale='en-US', title='Fix parser', title_file=None)).run()
			self.assertEqual((2, 0), (rc_b, rc_g))
			self.assertTrue(any(('MISSING_ATOMIC_ISSUE_PASSPORT' == e['code'] for e in out[0]['body_errors'])))
			with patch('Df.Harness.Issue.RepoAuditor.dump_json'):
				rc_aud = RepoAuditor(lambda *_a, **_kw: [{'body': 'Historical issue without passport.', 'html_url': 'https://github.com/acme/demo/issues/1', 'number': 1, 'title': 'Fix old bug'}], Linter(), SimpleNamespace(include_comments=False, repo='acme/demo', state='all', strict_structure=True, target_locale='en-US')).audit()
			self.assertEqual(0, rc_aud)
	# 2026-12-27 "Retire legacy issue regex heuristics and wire atomic scope enforcement": https://github.com/dmitry-ai/harness/issues/1054
	# @used-by :meth:`T80.t2()`
	@staticmethod
	def _fake_ext(atomic: bool, tasks: list[str] | None=None):
		# @used-by :meth:`T80._fake_ext()`
		def _extract(prompt: str, *, timeout: float=12.0) -> dict:
			sha = next((ln.split(':', 1)[1].strip() for ln in prompt.splitlines() if ln.startswith('package_sha256:')), '')
			pay = {'atomic': atomic, 'detected_tasks': list(tasks or ()), 'package_sha256': sha, 'rationale': 'checked', 'schema_version': 1}
			return {'latency_ms': 1, 'model': 'test', 'platform': 'antigravity', 'raw_text': json.dumps(pay)}
		return type('_Ext', (), {'extract': staticmethod(_extract)})()
if '__main__' == __name__:
	unittest.main()