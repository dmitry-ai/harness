# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Git.IssueCloseVerifier import IssueCloseVerifier
from Df.Harness.Issue.CrossRepoIssueLinkageSpecification import CrossRepoIssueLinkageSpecification
from Df.Harness.Issue.CrossRepoLinkSynchronizer import CrossRepoLinkSynchronizer
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.IssueEvidenceGrounder import IssueEvidenceGrounder
from Df.Harness.Issue.IssueScopeContextResolver import IssueScopeContextResolver
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.ParentRequirementSpecification import ParentRequirementSpecification
from Df.Harness.Issue.Service import Service
from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from agent_tools.github_issue import build_parser
from agent_tools.path_registry import project_paths
# 2026-12-31
# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
# https://github.com/dmitry-ai/harness/issues/1455
import atexit
import json
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch
# 2026-12-30
# "Add bidirectional --related cross-repo issue linking and closure verification":
# https://github.com/dmitry-ai/harness/issues/1403
_WARM = (build_parser(), AspectCatalog.sub_registry(AspectCatalog.ISSUE_SCOPE_ASPECT_IDS), IssueScopeContextResolver.resolve({'env': {}}), Linter().lint('Warm body.\n', is_title=False, parent_number=1), Linter().lint_issue_scope('Warm', 'Scope Kind: `test_refactor`\nTarget Slice: `a.php`\nAcceptance Invariant: Passes unit tests.\n', {'env': {}, 'policy': TurnAspectPolicy.empty()}), ReadOnlyTurnSpecification.workspace_issue_allowances(None), StageAdapter.resolve_policy(), IssueEvidenceGrounder.lint_errors('Warm.', 'acme/core', {}), project_paths(Path(__file__).resolve().parent), ParentRequirementSpecification, ActivePolicyProjection, TurnPolicyRepository, ExecutionReceiptRepository)
# 2026-12-30
# "Add bidirectional --related cross-repo issue linking and closure verification":
# https://github.com/dmitry-ai/harness/issues/1403
class T193(unittest.TestCase):
	# 2026-12-31
	# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
	# https://github.com/dmitry-ai/harness/issues/1455
	_CLEAN_ENV = {k: v for k, v in os.environ.items() if k in ('HARNESS_TEST_NO_FSYNC', 'TEMP', 'TMP')}
	_TMP = Path(tempfile.mkdtemp(prefix='df_t193_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		u1, u2 = ('https://github.com/dmitry-ai/harness/issues/1336', 'https://github.com/mage2pro/core/issues/513')
		parsed = CrossRepoIssueLinkageSpecification.parse_related_args([f'{u1}/, {u2}', u1], self_url='https://github.com/dmitry-ai/harness/issues/1403')
		self.assertEqual([u1, u2], parsed)
		with self.assertRaises(ValueError):
			CrossRepoIssueLinkageSpecification.parse_related_args(['not-a-url'])
		with self.assertRaises(ValueError):
			CrossRepoIssueLinkageSpecification.parse_related_args([u1], self_url=u1)
		body1 = CrossRepoIssueLinkageSpecification.merge_related_block('## Problem\nText.', [u1, u2])
		self.assertEqual(body1, CrossRepoIssueLinkageSpecification.merge_related_block(body1, [u2, u1]))
		self.assertEqual({u1, u2}, CrossRepoIssueLinkageSpecification.extract_related_urls(body1))
		u3 = 'https://github.com/mage2pro/core/issues/515'
		body2 = CrossRepoIssueLinkageSpecification.merge_related_block(body1, [u3])
		self.assertEqual({u1, u2, u3}, CrossRepoIssueLinkageSpecification.extract_related_urls(body2))
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		root = self._TMP / 't2'
		with patch.dict(os.environ, self._CLEAN_ENV, clear=True), patch('agent_tools.path_registry.store_value', return_value=''), patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None), patch.object(ExecutionReceiptRepository, 'record_issue_action'), patch.object(Linter, 'lint', return_value=[]), patch.object(Linter, 'lint_issue_scope', return_value=[]), patch.object(IssueEvidenceGrounder, 'lint_errors', return_value=[]), patch('Df.Harness.Issue.SessionDetector.SessionDetector.detect', return_value=('antigravity', 'test-cid')):
			store = {('dmitry-ai/harness', 1336): {'body': '## Problem\nRule.', 'html_url': 'https://github.com/dmitry-ai/harness/issues/1336', 'id': 1336, 'number': 1336, 'state': 'closed', 'title': 'Rule'}}
			bf = root / 'body.md'
			out: list[dict[str, Any]] = []
			svc = self._make_service(store, out)
			args = build_parser().parse_args(['create', '--repo', 'mage2pro/core', '--title', 'Fix test', '--body-file', str(bf), '--related', 'https://github.com/dmitry-ai/harness/issues/1336', '--no-metadata', '--project-root', str(root)])
			self.assertEqual(0, svc.cmd_create(args), out)
			self.assertIn('https://github.com/dmitry-ai/harness/issues/1336', store[('mage2pro/core', 1)]['body'])
			self.assertIn('https://github.com/mage2pro/core/issues/1', store[('dmitry-ai/harness', 1336)]['body'])
			self.assertTrue((root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__harness/issue-1336.json').is_file())
			self.assertTrue((root / 'ꘖ/KB/Evidence/GitHub/mage2pro__core/issue-1.json').is_file())
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		root = self._TMP / 't3'
		with patch.dict(os.environ, self._CLEAN_ENV, clear=True), patch('agent_tools.path_registry.store_value', return_value=''), patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None), patch.object(ExecutionReceiptRepository, 'record_issue_action'), patch('Df.Harness.Issue.SessionDetector.SessionDetector.detect', return_value=('antigravity', 'test-cid')):
			(root / 'ꘖ/KB/Evidence/GitHub').mkdir(parents=True)
			(root / 'ꘖ/data/turns').mkdir(parents=True)
			store = {('mage2pro/core', 513): {'body': '## Problem\nClosed.', 'html_url': 'https://github.com/mage2pro/core/issues/513', 'id': 513, 'number': 513, 'state': 'closed', 'title': 'Reuse'}, ('dmitry-ai/harness', 1336): {'body': '## Problem\nRule.', 'html_url': 'https://github.com/dmitry-ai/harness/issues/1336', 'id': 1336, 'number': 1336, 'state': 'closed', 'title': 'Rule'}}
			out: list[dict[str, Any]] = []
			svc = self._make_service(store, out)
			args = build_parser().parse_args(['edit', '--repo', 'mage2pro/core', '--issue', '513', '--related', 'https://github.com/dmitry-ai/harness/issues/1336', '--project-root', str(root)])
			self.assertEqual(0, svc.cmd_edit(args), out)
			self.assertIn('https://github.com/dmitry-ai/harness/issues/1336', store[('mage2pro/core', 513)]['body'])
			self.assertIn('https://github.com/mage2pro/core/issues/513', store[('dmitry-ai/harness', 1336)]['body'])
			ev_h = json.loads((root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__harness/issue-1336.json').read_text(encoding='utf-8'))
			self.assertIn('https://github.com/mage2pro/core/issues/513', ev_h['body'])
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		root = self._TMP / 't4'
		gh = root / 'ꘖ/KB/Evidence/GitHub'
		self._write_ev(gh, 'dmitry-ai/harness', 1336, '## Problem\nRule.')
		self._write_ev(gh, 'mage2pro/core', 513, '## Problem\nNo link.')
		ti = {'https://github.com/dmitry-ai/harness/issues/1336': {'actions': ['create'], 'last_action': 'create', 'number': 1336, 'repo': 'dmitry-ai/harness', 'state': 'closed'}, 'https://github.com/mage2pro/core/issues/513': {'actions': ['create'], 'last_action': 'create', 'number': 513, 'repo': 'mage2pro/core', 'state': 'closed'}}
		errs = CrossRepoIssueLinkageSpecification.audit_turn(root, ti, (), EvidenceWorkspace())
		self.assertTrue(any(('dmitry-ai/harness' in e and 'mage2pro/core' in e for e in errs)), errs)
		self._write_ev(gh, 'dmitry-ai/harness', 1336, '## Problem\nRule.\n\nRelated:\n- https://github.com/mage2pro/core/issues/513')
		self._write_ev(gh, 'mage2pro/core', 513, '## Problem\nLinked.\n\nRelated:\n- https://github.com/dmitry-ai/harness/issues/1336')
		self.assertEqual([], CrossRepoIssueLinkageSpecification.audit_turn(root, ti, (), EvidenceWorkspace()))
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		root = self._TMP / 't5'
		with patch('Df.Harness.Issue.SessionDetector.SessionDetector.detect', return_value=('antigravity', '')):
			gh, td_dir = (root / 'ꘖ/KB/Evidence/GitHub', root / 'ꘖ/data/turns')
			td_dir.mkdir(parents=True)
			self._write_ev(gh, 'dmitry-ai/harness', 1336, '## Problem\nRule.')
			self._write_ev(gh, 'mage2pro/core', 513, '## Problem\nNo link.')
			(td_dir / 'active.json').write_text(json.dumps({'github_issues': {'https://github.com/dmitry-ai/harness/issues/1336': {'actions': ['create'], 'last_action': 'create', 'number': 1336, 'repo': 'dmitry-ai/harness', 'state': 'closed'}, 'https://github.com/mage2pro/core/issues/513': {'actions': ['create'], 'last_action': 'create', 'number': 513, 'repo': 'mage2pro/core', 'state': 'open'}}, 'status': 'open'}), encoding='utf-8')
			err = CrossRepoIssueLinkageSpecification.verify_close_linkage('mage2pro/core', 513, root, ())
			self.assertIsNotNone(err)
			self._write_ev(gh, 'dmitry-ai/harness', 1336, '## Problem\nRule.\n\nRelated:\n- https://github.com/mage2pro/core/issues/513')
			self._write_ev(gh, 'mage2pro/core', 513, '## Problem\nLinked.\n\nRelated:\n- https://github.com/dmitry-ai/harness/issues/1336')
			self.assertIsNone(CrossRepoIssueLinkageSpecification.verify_close_linkage('mage2pro/core', 513, root, ()))
			self.assertIsNone(CrossRepoIssueLinkageSpecification.verify_close_linkage('mage2pro/core', 513, None, ()))
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		u1, u2 = ('https://github.com/acme/harness/issues/1336', 'https://github.com/acme/core/issues/513')
		fenced = f'```json\n{{"url": "{u1}"}}\n```\n## Problem\n```md\nRelated:\n- {u1}\n```\nText.'
		self.assertEqual(set(), CrossRepoIssueLinkageSpecification.extract_related_urls(fenced))
		merged = CrossRepoIssueLinkageSpecification.merge_related_block(fenced, [u1, u2])
		self.assertTrue(merged.startswith('```json\n'))
		self.assertEqual({u1, u2}, CrossRepoIssueLinkageSpecification.extract_related_urls(merged))
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		root = self._TMP / 't6'
		root.mkdir(parents=True, exist_ok=True)
		store = {('acme/core', 513): {'body': 'Orig core.', 'html_url': u2, 'id': 513, 'number': 513, 'state': 'open', 'title': 'Core'}, ('acme/harness', 1336): {'body': 'Orig harness.', 'html_url': u1, 'id': 1336, 'number': 1336, 'state': 'open', 'title': 'Rule'}, ('acme/harness', 99): {'body': 'PR', 'html_url': 'https://github.com/acme/harness/pull/99', 'id': 99, 'number': 99, 'pull_request': {'url': 'x'}, 'state': 'open', 'title': 'PR'}}
		svc = self._make_service(store, [], fail_patch=('acme/harness', 1336))
		with self.assertRaises(ValueError):
			CrossRepoLinkSynchronizer.preflight_targets(svc, ['https://github.com/acme/harness/issues/99'])
		with self.assertRaises(RuntimeError):
			CrossRepoLinkSynchronizer.apply_related_only(svc, ('acme/core', 513), {'project_root': root, 'related': [u1]})
		self.assertEqual('Orig core.', store[('acme/core', 513)]['body'])
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		u1, u2 = ('https://github.com/acme/harness/issues/1336', 'https://github.com/acme/core/issues/513')
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		root = self._TMP / 't7'
		with patch.dict(os.environ, self._CLEAN_ENV, clear=True), patch('agent_tools.path_registry.store_value', return_value=''), patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None), patch.object(ExecutionReceiptRepository, 'record_issue_action'), patch.object(Linter, 'lint', return_value=[]), patch.object(Linter, 'lint_issue_scope', return_value=[]), patch.object(IssueEvidenceGrounder, 'lint_errors', return_value=[]), patch('Df.Harness.Issue.SessionDetector.SessionDetector.detect', return_value=('antigravity', 'test-cid')):
			store = {('acme/core', 513): {'body': '## Problem\nOrig.', 'html_url': u2, 'id': 513, 'number': 513, 'state': 'open', 'title': 'Old'}, ('acme/harness', 1336): {'body': '## Problem\nRule.', 'html_url': u1, 'id': 1336, 'number': 1336, 'state': 'open', 'title': 'Rule'}, ('acme/harness', 1337): {'body': '## Problem\nR2.', 'html_url': 'https://github.com/acme/harness/issues/1337', 'id': 1337, 'number': 1337, 'state': 'open', 'title': 'R2'}}
			out: list[dict[str, Any]] = []
			self.assertEqual(0, self._make_service(store, out).cmd_edit(build_parser().parse_args(['edit', '--repo', 'acme/core', '--issue', '513', '--title', 'New Title', '--related', u1, '--project-root', str(root)])), out)
			self.assertTrue('New Title' == store[('acme/core', 513)]['title'] and u1 in store[('acme/core', 513)]['body'] and (u2 in store[('acme/harness', 1336)]['body']))
			bf = root / 'e.md'
			before_body = store[('acme/core', 513)]['body']
			with self.assertRaises(RuntimeError):
				self._make_service(store, [], fail_patch=('acme/harness', 1337)).cmd_edit(build_parser().parse_args(['edit', '--repo', 'acme/core', '--issue', '513', '--body-file', str(bf), '--related', 'https://github.com/acme/harness/issues/1337', '--no-metadata', '--project-root', str(root)]))
			self.assertEqual(before_body, store[('acme/core', 513)]['body'])
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		u1, u2 = ('https://github.com/acme/harness/issues/1336', 'https://github.com/acme/core/issues/513')
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		root = self._TMP / 't8'
		with patch('Df.Harness.Issue.SessionDetector.SessionDetector.detect', return_value=('antigravity', 'cid-a')):
			gh, td_dir, code_dir = (root / '_/ꘖ/KB/Evidence/GitHub', root / '_/ꘖ/data/turns', root / 'code')
			td_dir.mkdir(parents=True)
			code_dir.mkdir(parents=True)
			self._write_ev(gh, 'acme/harness', 1336, '## Problem\nRule.')
			self._write_ev(gh, 'acme/core', 513, '## Problem\nNo link.')
			(td_dir / 't1.json').write_text(json.dumps({'conversation_id': 'cid-a', 'github_issues': {u1: {'actions': ['create'], 'last_action': 'create', 'number': 1336, 'repo': 'acme/harness', 'state': 'closed'}, u2: {'actions': ['fetch'], 'last_action': 'fetch', 'number': 513, 'repo': 'acme/core', 'state': 'open'}}, 'platform': 'antigravity', 'status': 'open'}), encoding='utf-8')
			self.assertIsNotNone(CrossRepoIssueLinkageSpecification.verify_close_linkage('acme/core', 513, None, (code_dir,)))
			with IssueCloseVerifier.scoped_linkage('cid-a', (u1,)):
				self.assertIsNone(CrossRepoIssueLinkageSpecification.verify_close_linkage('acme/core', 513, None, (code_dir,)))
			with IssueCloseVerifier.scoped_linkage(skip=True):
				self.assertIsNone(CrossRepoIssueLinkageSpecification.verify_close_linkage('acme/core', 513, None, (code_dir,)))
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`T193._warm_create()`
	# @used-by :meth:`T193.t2()`
	# @used-by :meth:`T193.t3()`
	# @used-by :meth:`T193.t6()`
	# @used-by :meth:`T193.t7()`
	@staticmethod
	def _make_service(store: dict[tuple[str, int], dict[str, Any]], out: list[dict[str, Any]], *, fail_patch: tuple[str, int] | None=None) -> Service:
		# @used-by :meth:`T193._make_service()`
		def _api(endpoint: str, *, method: str='GET', payload: dict[str, Any] | None=None, paginate: bool=False) -> Any:
			parts = endpoint.split('/')
			repo = f'{parts[1]}/{parts[2]}'
			if 'POST' == method and 'issues' == parts[3]:
				num = max((n for r, n in store if r == repo), default=0) + 1
				rec = {'body': (payload or {}).get('body', ''), 'html_url': f'https://github.com/{repo}/issues/{num}', 'id': num, 'number': num, 'state': 'open', 'title': (payload or {}).get('title', '')}
				store[(repo, num)] = rec
				r: Any = dict(rec)
			elif 'PATCH' == method:
				key = (repo, int(parts[4]))
				if fail_patch == key and 'Related:' in str((payload or {}).get('body') or ''):
					raise RuntimeError('Simulated PATCH failure')
				store[key].update(payload or {})
				r = dict(store[key])
			else:
				r = dict(store[(repo, int(parts[4]))])
			return r
		svc = Service(api_fn=_api, conversation_id='test-cid')
		Service.bind_runtime_hooks(dump_fn=out.append)
		return svc
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by tests/181–200/193.py
	@classmethod
	def _warm_create(cls) -> None:
		with tempfile.TemporaryDirectory() as td, patch.dict(os.environ, {}, clear=True), patch('agent_tools.path_registry.store_value', return_value=''), patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None), patch.object(ExecutionReceiptRepository, 'record_issue_action'), patch('Df.Harness.Issue.SessionDetector.SessionDetector.detect', return_value=('antigravity', 'warm')):
			root = Path(td).resolve()
			(root / 'ꘖ/KB/Evidence/GitHub').mkdir(parents=True)
			(root / 'ꘖ/data/turns').mkdir(parents=True)
			bf = root / 'b.md'
			bf.write_text('## Problem\nW.\n\n## Scope\n\n- Scope Kind: `test_refactor`\n- Target Slice: `a.php`\n- Acceptance Invariant: Passes.\n', encoding='utf-8')
			st = {('acme/harness', 1): {'body': '## Problem\nR.', 'html_url': 'https://github.com/acme/harness/issues/1', 'id': 1, 'number': 1, 'state': 'closed', 'title': 'R'}}
			cls._make_service(st, []).cmd_create(build_parser().parse_args(['create', '--repo', 'acme/core', '--title', 'Warm', '--body-file', str(bf), '--related', 'https://github.com/acme/harness/issues/1', '--no-metadata', '--project-root', str(root)]))
		# 2026-12-31
		# "Eliminate per-test TemporaryDirectory duration spikes in T189 and T193":
		# https://github.com/dmitry-ai/harness/issues/1455
		for sub in ('t2', 't7'):
			(cls._TMP / sub / 'ꘖ/KB/Evidence/GitHub').mkdir(parents=True, exist_ok=True)
			(cls._TMP / sub / 'ꘖ/data/turns').mkdir(parents=True, exist_ok=True)
		(cls._TMP / 't2/body.md').write_text('## Problem\nFix.\n\n## Scope\n\n- Scope Kind: `test_refactor`\n- Target Slice: `a.php`\n- Acceptance Invariant: Passes all unit tests cleanly.\n', encoding='utf-8')
		(cls._TMP / 't7/e.md').write_text('## Problem\nEdited.\n\n## Scope\n\n- Scope Kind: `test_refactor`\n- Target Slice: `a.php`\n- Acceptance Invariant: Passes.\n', encoding='utf-8')
	# 2026-12-30
	# "Add bidirectional --related cross-repo issue linking and closure verification":
	# https://github.com/dmitry-ai/harness/issues/1403
	# @used-by :meth:`T193.t4()`
	# @used-by :meth:`T193.t5()`
	# @used-by :meth:`T193.t8()`
	@staticmethod
	def _write_ev(gh: Path, repo: str, num: int, body: str) -> None:
		d = gh / repo.replace('/', '__')
		d.mkdir(parents=True, exist_ok=True)
		(d / f'issue-{num}.json').write_text(json.dumps({'body': body, 'html_url': f'https://github.com/{repo}/issues/{num}', 'kind': 'issue', 'number': num, 'repo': repo, 'state': 'open'}), encoding='utf-8')
# 2026-12-30
# "Add bidirectional --related cross-repo issue linking and closure verification":
# https://github.com/dmitry-ai/harness/issues/1403
T193._warm_create()