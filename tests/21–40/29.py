# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
from Df.Harness.Arch.RegressionGenealogySpecification import RegressionGenealogySpecification
from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Grounding.ScopeDeferralEvaluator import ScopeDeferralEvaluator
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.ParentRequirementSpecification import ParentRequirementSpecification
from Df.Harness.Issue.ReadCache import ReadCache
from Df.Harness.Issue.SingleChildSubIssueSpecification import SingleChildSubIssueSpecification
from Df.Harness.Issue.TurnAuditor import TurnAuditor
from Df.Harness.Issue.TurnProvenanceRepository import TurnProvenanceRepository
from Df.Harness.Meta.TimestampFormatter import TimestampFormatter
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.lib.shell import dfh_extract_issue_urls
from agent_tools import path_registry
from agent_tools.arch.triggers import classify_markdown_arch_trigger
from agent_tools.issues.linter import _check_arch_policy
import atexit
import json
import shutil
import tempfile
import unittest
# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
class T29(unittest.TestCase):
	_CID_A = '11111111-1111-4111-8111-111111111111'
	_CID_B = '22222222-2222-4222-8222-222222222222'
	_EPIC_URLS: dict[int, str] = {}
	_SLUG = 'dmitry-ai/harness'
	_TMP = Path(tempfile.mkdtemp(prefix='df_t29_')).resolve()
	_WARM = (ExecutionReceiptRepository, ScopeDeferralEvaluator, SingleChildSubIssueSpecification, TimestampFormatter, TriageIssuePolicy, path_registry)
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = Path(td).resolve()
			u949, u950, u953 = (f'https://github.com/{self._SLUG}/issues/{n}' for n in (949, 950, 953))
			raw_log = self._log_payload([('a' * 40, u953, ['scripts/a.py']), ('b' * 40, u949, ['scripts/a.py', 'scripts/b.py']), ('c' * 40, u950, [])])
			porcelain = b'R  dest.py\x00orig.py\x00C  dup.py\x00src.py\x00M  mod.py\x00 M unstaged.py\x00?? untrk.py\x00'
			cache = ReadCache()
			with patch.object(ImmutableGitReadCache, 'read_head_oid', return_value='1' * 40), patch.object(ImmutableGitReadCache, 'read_text', return_value=raw_log) as mock_log, patch.object(ReadCache, '_ReadCache__git_read', return_value=SimpleNamespace(returncode=0, stdout=porcelain)) as mock_git:
				self.assertEqual([u953], cache.latest_commit_urls_for_files(repo, ['scripts/a.py'], dfh_extract_issue_urls))
				self.assertEqual({'scripts/a.py', 'scripts/b.py'}, cache.files_for_issue(repo, u949, dfh_extract_issue_urls))
				self.assertEqual(set(), cache.files_for_issue(repo, u950, dfh_extract_issue_urls))
				self.assertEqual([u953, u949], cache.file_commit_url_history(repo, 'scripts/a.py', dfh_extract_issue_urls))
				self.assertEqual(1, mock_log.call_count)
				self.assertEqual({'dest.py', 'dup.py', 'mod.py', 'orig.py', 'src.py'}, cache.staged_paths(repo))
				self.assertIn('dest.py', cache.dirty_paths(repo))
				self.assertEqual(1, mock_git.call_count)
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with self._temp_ws() as root:
			ws = EvidenceWorkspace()
			fetched = {'body': 'Closed issue', 'closed_at': '2026-12-26T02:00:00Z', 'created_at': '2026-12-26T01:00:00Z', 'html_url': f'https://github.com/{self._SLUG}/issues/949', 'id': 10, 'number': 949, 'state': 'closed', 'title': 'Fix bug', 'updated_at': '2026-12-26T02:05:00Z'}
			rec_closed = ws._EvidenceWorkspace__build_issue_record([], self._SLUG, fetched, 949, 'issue', root, None)
			self.assertEqual(('2026-12-26T01:00:00Z', '2026-12-26T02:00:00Z', '2026-12-26T02:05:00Z'), (rec_closed.get('created_at'), rec_closed.get('closed_at'), rec_closed.get('updated_at')))
			rec_open = ws._EvidenceWorkspace__build_issue_record([], self._SLUG, {**fetched, 'closed_at': None, 'state': 'open'}, 949, 'issue', root, None)
			self.assertNotIn('closed_at', rec_open)
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with self._temp_ws() as root:
			u948 = self._seed_issue(root, self._SLUG, 948, body=self._trace_body(self._CID_B), state='open')
			u949 = self._seed_issue(root, self._SLUG, 949, body=self._trace_body(self._CID_A), state='closed')
			u953 = self._seed_issue(root, self._SLUG, 953, state='closed')
			u955 = self._seed_issue(root, self._SLUG, 955, state='open')
			u956 = self._seed_issue(root, self._SLUG, 956, body=self._trace_body(self._CID_A), state='closed')
			shas = {u948: '1' * 40, u949: '2' * 40, u953: '3' * 40, u955: '4' * 40, u956: '5' * 40}
			pushed = {'1' * 40, '3' * 40, '4' * 40, '5' * 40}
			cache = SimpleNamespace(file_commit_url_history=lambda _r, _p, _fn: [u953, u949], find_commit_for_issue=lambda _r, u, _fn: shas.get(u, ''), is_commit_on_upstream=lambda _r, s: s in pushed)
			prov = TurnProvenanceRepository(EvidenceWorkspace(), root, [root], cache)
			turn_issues = {u949: {'actions': ['create', 'close'], 'number': 949, 'repo': self._SLUG, 'state': 'closed', 'url': u949}}
			self.assertEqual([u949], prov.scope_turn_commit_urls(root, ['scripts/shared.py'], [u953, u948], turn_issues, active_cid=self._CID_A))
			self.assertEqual([u955, u956], prov.scope_turn_commit_urls(root, ['scripts/x.py'], [u955, u956], turn_issues, active_cid=self._CID_A))
			pushed.discard('1' * 40)
			self.assertEqual([u948], prov.scope_turn_commit_urls(root, ['scripts/shared.py'], [u948], turn_issues, active_cid=self._CID_A))
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with self._temp_ws() as root:
			u949 = self._seed_issue(root, self._SLUG, 949, closed_at='2026-12-26T01:10:00Z', created_at='2026-12-26T01:00:00Z', labels=['feature'], state='closed', title='Add feature', updated_at='2026-12-26T02:00:00Z')
			u950 = self._seed_issue(root, self._SLUG, 950, closed_at='2026-12-26T01:20:00Z', created_at='2026-12-26T01:15:00Z', labels=['bug'], state='closed', title='Fix first defect')
			u951 = self._seed_issue(root, self._SLUG, 951, closed_at=None, created_at='2026-12-26T01:25:00Z', labels=['bug'], state='open', title='Fix gate deadlock')
			u952 = self._seed_issue(root, self._SLUG, 952, closed_at=None, created_at='2026-12-26T01:00:00Z', state='closed', title='Legacy closed', updated_at='2026-12-26T01:10:00Z')
			cache = self._fake_cache({u949: {'a.py'}, u950: {'b.py'}, u952: {'d.py'}}, staged={'c.py'})
			prov = TurnProvenanceRepository(EvidenceWorkspace(), root, [root], cache)
			self.assertTrue(prov.is_post_closure_repair_commit(root, self._SLUG, 951, [949]))
			self.assertTrue(prov.is_post_closure_repair_commit(root, self._SLUG, 951, [949, 950]))
			self.assertTrue(prov.is_post_closure_repair_commit(root, self._SLUG, 951, [952]))
			self.assertTrue(u951)
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with self._temp_ws() as root:
			u949 = self._seed_issue(root, self._SLUG, 949, closed_at='2026-12-26T01:10:00Z', created_at='2026-12-26T01:00:00Z', state='closed')
			self._seed_issue(root, self._SLUG, 951, closed_at=None, created_at='2026-12-26T01:05:00Z', labels=['bug'], state='open', title='Fix overlapping defect')
			u_ov = self._seed_issue(root, self._SLUG, 952, closed_at='2026-12-26T01:20:00Z', created_at='2026-12-26T01:05:00Z', labels=['bug'], state='closed', title='Fix overlap pred')
			self._seed_issue(root, self._SLUG, 953, closed_at=None, created_at='2026-12-26T01:25:00Z', labels=['feature'], state='open', title='Add follow-up feature')
			self._seed_issue(root, self._SLUG, 954, closed_at=None, created_at='2026-12-26T01:25:00Z', labels=['bug'], state='open', title='Fix valid defect')
			ws = EvidenceWorkspace()
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u949: {'a.py'}}, staged={'b.py'})).is_post_closure_repair_commit(root, self._SLUG, 951, [949]))
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u949: {'a.py'}, u_ov: {'b.py'}}, staged={'c.py'})).is_post_closure_repair_commit(root, self._SLUG, 954, [949, 952]))
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u949: {'a.py'}}, staged={'b.py'})).is_post_closure_repair_commit(root, self._SLUG, 953, [949]))
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u949: {'a.py'}}, staged={'a.py', 'b.py'})).is_post_closure_repair_commit(root, self._SLUG, 954, [949]))
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u949: {'a.py'}}, staged=set())).is_post_closure_repair_commit(root, self._SLUG, 954, [949]))
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u949: set()}, staged={'b.py'})).is_post_closure_repair_commit(root, self._SLUG, 954, [949]))
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u949: {'a.py'}}, staged={'b.py'})).is_post_closure_repair_commit(root, self._SLUG, 954, [949], turn_parents={100}))
			rc = ReadCache()
			raw_log = self._log_payload([('a' * 40, u949, ['a.py'])])
			with patch.object(ImmutableGitReadCache, 'read_head_oid', return_value='1' * 40), patch.object(ImmutableGitReadCache, 'read_text', return_value=raw_log), patch.object(ReadCache, '_ReadCache__git_read', return_value=SimpleNamespace(returncode=0, stdout=b'R  b.py\x00a.py\x00')):
				self.assertFalse(TurnProvenanceRepository(ws, root, [root], rc).is_post_closure_repair_commit(root, self._SLUG, 954, [949]))
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with self._temp_ws() as root:
			self._make_git_repo(root, self._SLUG)
			tdir = root / '\ua616/data/turns'
			tdir.mkdir(parents=True, exist_ok=True)
			u949 = self._seed_issue(root, self._SLUG, 949, closed_at='2026-12-26T01:10:00Z', created_at='2026-12-26T01:00:00Z', state='closed')
			u951 = self._seed_issue(root, self._SLUG, 951, closed_at=None, created_at='2026-12-26T01:15:00Z', labels=['bug'], state='open', title='Fix gate bug')
			u952 = self._seed_issue(root, self._SLUG, 952, closed_at=None, created_at='2026-12-26T01:05:00Z', labels=['bug'], state='open', title='Fix overlap')
			turn_doc = {'conversation_id': self._CID_A, 'github_issues': {u949: {'actions': ['create', 'close'], 'number': 949, 'repo': self._SLUG, 'state': 'closed', 'url': u949}, u951: {'actions': ['create'], 'number': 951, 'repo': self._SLUG, 'state': 'open', 'url': u951}}, 'key': 't1', 'started_at': '2026-12-26T00:50:00Z', 'status': 'open'}
			(tdir / 't1.json').write_text(json.dumps(turn_doc), encoding='utf-8')
			fc_ok = self._fake_cache({u949: {'a.py'}}, staged={'b.py'})
			with patch.object(ParentRequirementSpecification, '_ParentRequirementSpecification__resolve_session_cids', return_value=(self._CID_A,)), patch.object(ParentRequirementSpecification, '_ParentRequirementSpecification__committed_issue_numbers', return_value={949}), patch('Df.Harness.Issue.ReadCache.ReadCache', return_value=fc_ok):
				self.assertIsNone(ParentRequirementSpecification.check_commit_requires_parent(root, root, u951))
				turn_doc['github_issues'] = {u949: turn_doc['github_issues'][u949], u952: {'actions': ['create'], 'number': 952, 'repo': self._SLUG, 'state': 'open', 'url': u952}}
				(tdir / 't1.json').write_text(json.dumps(turn_doc), encoding='utf-8')
				self.assertIn('EXEC-5 ISSUE-FIRST-GATE', str(ParentRequirementSpecification.check_commit_requires_parent(root, root, u952)))
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with self._temp_ws() as base:
			root, ext_repo = (base / 'ws', base / 'ext')
			root.mkdir()
			ext_repo.mkdir()
			u949 = self._seed_issue(root, self._SLUG, 949, closed_at='2026-12-26T01:10:00Z', created_at='2026-12-26T01:00:00Z', labels=['feature'], state='closed', title='Add feature')
			u951 = self._seed_issue(root, self._SLUG, 951, closed_at='2026-12-26T01:25:00Z', created_at='2026-12-26T01:15:00Z', labels=['bug'], state='closed', title='Fix repair')
			u_ext1 = self._seed_issue(root, 'ext/repo', 1, closed_at='2026-12-26T01:10:00Z', created_at='2026-12-26T01:00:00Z', state='closed')
			u_ext2 = self._seed_issue(root, 'ext/repo', 2, closed_at='2026-12-26T01:10:00Z', created_at='2026-12-26T01:05:00Z', state='closed')
			ti = {u949: {'actions': ['create', 'close'], 'number': 949, 'repo': self._SLUG, 'state': 'closed', 'url': u949}, u951: {'actions': ['create', 'close'], 'number': 951, 'repo': self._SLUG, 'state': 'closed', 'url': u951}}
			prov = TurnProvenanceRepository(EvidenceWorkspace(), root, [root], self._fake_cache({u949: {'a.py'}, u951: {'b.py'}}))
			no_p = lambda _s, _n, **_k: None
			self.assertEqual([], prov.unparented_multi_commit_urls(root, self._SLUG, {u949, f'https://github.com/{self._SLUG}/issues/948'}, {u949: ti[u949]}, {root}, no_p))
			self.assertEqual([], prov.unparented_multi_commit_urls(root, self._SLUG, {u949, u951}, ti, {root}, no_p))
			self.assertEqual([u949, u951], prov.unparented_multi_commit_urls(root, self._SLUG, {u949, u951}, ti, {root}, no_p, impl_m_roots=('M-1', 'M-2')))
			self.assertEqual([u951], prov.unparented_multi_commit_urls(root, self._SLUG, {u949, u951}, ti, {root}, lambda _s, n, **_k: 100 if 949 == n else None))
			ext_ti = {u_ext1: {'actions': ['create', 'close'], 'number': 1, 'repo': 'ext/repo', 'state': 'closed', 'url': u_ext1}, u_ext2: {'actions': ['create', 'close'], 'number': 2, 'repo': 'ext/repo', 'state': 'closed', 'url': u_ext2}}
			self.assertEqual([], prov.unparented_multi_commit_urls(ext_repo, 'ext/repo', {u_ext1, u_ext2}, ext_ti, {root}, no_p))
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		self.assertEqual('feature', RegressionGenealogySpecification.classify_issue_kind('Sync proxy comment wording with stale docs'))
		self.assertEqual('feature', RegressionGenealogySpecification.classify_issue_kind('Synchronize stale cache reference comments'))
		self.assertEqual('defect', RegressionGenealogySpecification.classify_issue_kind('Sync fix for proxy crash'))
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self._seed_issue(root, self._SLUG, 461, body='Proxy stale session bug', closed_at=None, labels=['bug'], state='open', title='Fix proxy stale bug')
			self._seed_issue(root, self._SLUG, 954, body='Stale proxy cache failure', closed_at=None, labels=['bug'], state='open', title='Fix stale proxy leak')
			self._seed_issue(root, 'dmitry-ai/other', 1, body='Proxy stale item', closed_at=None, labels=['bug'], state='open', title='Fix proxy stale once')
			icache: dict = {}
			res_other = RegressionGenealogySpecification.find_sibling_clusters(root, text='proxy stale', issue_cache=icache, repo='dmitry-ai/other')
			res_same = RegressionGenealogySpecification.find_sibling_clusters(root, text='proxy stale', issue_cache=icache, repo='DMITRY-AI/HARNESS')
			self.assertFalse(res_other['escalated'])
			self.assertTrue(res_same['escalated'])
			self.assertEqual(2, len(icache))
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			main_repo, wt = (root / 'main', root / 'wt')
			self._make_git_repo(main_repo, 'fork/other', extra_remote=self._SLUG)
			self._make_worktree(wt, main_repo)
			src_f = wt / 'scripts/Df/Harness/Arch/Foo.py'
			src_f.parent.mkdir(parents=True, exist_ok=True)
			src_f.write_text('# 2026-12-25 "Fix crash": https://github.com/dmitry-ai/harness/issues/1\n# 2026-12-26 "Fix leak": https://github.com/dmitry-ai/harness/issues/2\n# 2026-12-26 "Fix ext": https://github.com/dmitry-ai/other/issues/3\nx = 1\n', encoding='utf-8')
			self.assertFalse(RegressionGenealogySpecification.evaluate_markdown('Check scripts/Df/Harness/Arch/Foo.py', workspace_root=wt, repo='dmitry-ai/other')['escalated'])
			self.assertTrue(RegressionGenealogySpecification.evaluate_markdown('Check scripts/Df/Harness/Arch/Foo.py', workspace_root=wt, repo=self._SLUG)['escalated'])
			self.assertTrue(RegressionGenealogySpecification.evaluate_markdown('Check scripts/Df/Harness/Arch/Foo.py', workspace_root=wt)['escalated'])
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			root = Path(td).resolve()
			self._seed_issue(root, self._SLUG, 461, body='Proxy stale session bug', closed_at=None, labels=['bug'], state='open', title='Fix proxy stale bug')
			self._seed_issue(root, self._SLUG, 954, body='Stale proxy cache failure', closed_at=None, labels=['bug'], state='open', title='Fix stale proxy leak')
			sync_md = '## Summary\nSynchronize comment wording for proxy and stale upstream docs.\n'
			bug_md = '## Problem\nFix proxy returning stale cache entries on reconnect.\n'
			arch_md = '## Architecture\nUpdate `scripts/Df/Harness/Arch/Foo.py` proxy stale handler.\n'
			out_ext, out_sync = ([], [])
			_check_arch_policy(bug_md, out_ext, repo='dmitry-ai/antigravity-addons', workspace_root=root)
			Linter.check_arch_policy(sync_md, out_sync, repo=self._SLUG, workspace_root=root)
			self.assertEqual(([], []), (out_ext, out_sync))
			self.assertFalse(classify_markdown_arch_trigger(sync_md, is_issue=True, is_parent_issue=True, repo=self._SLUG, workspace_root=root)['triggered'])
			self.assertTrue(TriggerClassifier.classify_markdown(bug_md, is_issue=True, is_parent_issue=True, repo=self._SLUG, workspace_root=root)['regression_escalated'])
			self.assertFalse(classify_markdown_arch_trigger(arch_md, is_issue=False, repo='dmitry-ai/antigravity-addons', workspace_root=root)['regression_escalated'])
			self.assertTrue(classify_markdown_arch_trigger(arch_md, is_issue=False, repo=self._SLUG, workspace_root=root)['regression_escalated'])
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with self._temp_ws() as root:
			u949 = self._seed_issue(root, self._SLUG, 949, closed_at='2026-12-26T01:10:00Z', created_at='2026-12-26T01:00:00Z', labels=['feature'], state='closed', title='Add feature')
			u951 = self._seed_issue(root, self._SLUG, 951, closed_at='2026-12-26T01:25:00Z', created_at='2026-12-26T01:15:00Z', labels=['bug'], state='closed', title='Fix repair')
			u953 = self._seed_issue(root, self._SLUG, 953, state='closed')
			aud = TurnAuditor(root, {}, {'conversation_id': self._CID_A})
			aud.candidate_repos, aud.workspace_code_repos = ([], {root})
			aud.repo_touched = {root: {'a.py', 'b.py'}}
			aud.turn_issues = {u949: {'actions': ['create', 'close'], 'number': 949, 'repo': self._SLUG, 'state': 'closed', 'url': u949}, u951: {'actions': ['create', 'close'], 'number': 951, 'repo': self._SLUG, 'state': 'closed', 'url': u951}}
			aud.git_cache = SimpleNamespace(file_commit_url_history=lambda _r, _p, _fn: [u953, u949], files_for_issue=lambda _r, u, _fn: {'a.py'} if u == u949 else {'b.py'}, find_commit_for_issue=lambda _r, _u, _fn: 'a' * 40, is_commit_on_upstream=lambda _r, _s: True, latest_commit_urls_for_files=lambda _r, _p, _fn: [u953])
			req, comm = (set(), set())
			aud._TurnAuditor__inspect_latest_commits(root, ['a.py'], req, comm)
			self.assertEqual(({u949}, {u949}), (req, comm))
			with patch.object(EvidenceWorkspace, 'origin_repo_slug', return_value=self._SLUG):
				aud.check_multi_subtask_decomposition({root: {u949, u951}}, {root: {u949, u951}})
			self.assertEqual([], aud.violations)
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with self._temp_ws() as root:
			u949 = self._seed_issue(root, self._SLUG, 949, closed_at='2026-12-26T01:10:00Z', created_at='2026-12-26T01:00:00Z', labels=['feature'], state='closed', title='Add feature')
			u951 = self._seed_issue(root, self._SLUG, 951, closed_at='2026-12-26T01:25:00Z', created_at='2026-12-26T01:15:00Z', labels=['bug'], state='closed', title='Fix repair')
			raw_log = self._log_payload([('a' * 40, u949, ['R100\tscripts/old.py\tscripts/new.py', 'C095\tscripts/src.py\tscripts/dup.py', 'M\tscripts/mod.py'])])
			rc = ReadCache()
			with patch.object(ImmutableGitReadCache, 'read_head_oid', return_value='1' * 40), patch.object(ImmutableGitReadCache, 'read_text', return_value=raw_log) as mock_log:
				self.assertEqual({'scripts/dup.py', 'scripts/mod.py', 'scripts/new.py', 'scripts/old.py', 'scripts/src.py'}, rc.files_for_issue(root, u949, dfh_extract_issue_urls))
				self.assertEqual([u949], rc.file_commit_url_history(root, 'scripts/old.py', dfh_extract_issue_urls))
				self.assertIn('--name-status', mock_log.call_args.args[1])
			ws = EvidenceWorkspace()
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u949: {'a.py'}, u951: {'b.py'}}, staged={'a.py'})).is_post_closure_repair_commit(root, self._SLUG, 951, [949]))
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u949: {'a.py'}, u951: {'b.py'}}, staged={'c.py'})).is_post_closure_repair_commit(root, self._SLUG, 949, [951]))
			self.assertTrue(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u949: {'a.py'}, u951: {'b.py'}}, staged=set())).is_post_closure_repair_commit(root, self._SLUG, 951, [949]))
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with self._temp_ws(self._TMP / 'epic') as root:
			u101, u201, u401 = (self._EPIC_URLS[n] for n in (101, 201, 401))
			ws = EvidenceWorkspace()
			prov = TurnProvenanceRepository(ws, root, [root], self._fake_cache({u101: {'a.py'}, u201: {'b.py'}, u401: {'d.py'}}, staged={'c.py'}))
			self.assertTrue(prov.is_post_closure_repair_commit(root, self._SLUG, 301, [100, 101, 102, 200, 201]))
			self.assertFalse(prov.is_post_closure_repair_commit(root, self._SLUG, 302, [100, 101]))
			self.assertFalse(prov.is_post_closure_repair_commit(root, self._SLUG, 303, [200, 201]))
			self.assertFalse(prov.is_post_closure_repair_commit(root, self._SLUG, 301, [400, 401]))
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u101: {'a.py'}}, staged={'a.py'})).is_post_closure_repair_commit(root, self._SLUG, 301, [100, 101]))
			self.assertFalse(TurnProvenanceRepository(ws, root, [root], self._fake_cache({u101: set()}, staged={'c.py'})).is_post_closure_repair_commit(root, self._SLUG, 301, [100, 101]))
			p109 = root / '\ua616/KB/Evidence/GitHub' / self._SLUG.replace('/', '__') / 'issue-109.json'
			try:
				self._seed_issue(root, self._SLUG, 109, closed_at=None, created_at='2026-12-28T01:16:00Z', parent_number=100, state='open', title='Open tracked child')
				self.assertFalse(prov.is_post_closure_repair_commit(root, self._SLUG, 301, [100, 101]))
			finally:
				p109.unlink(missing_ok=True)
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with self._temp_ws(self._TMP / 'epic') as root:
			u101, u105, u106, u107, u401 = (self._EPIC_URLS[n] for n in (101, 105, 106, 107, 401))
			ti = {u: {'actions': ['create', 'close'], 'number': n, 'repo': self._SLUG, 'state': 'closed', 'url': u} for n, u in ((101, u101), (105, u105), (106, u106), (107, u107), (401, u401))}
			p_fn, ws = (lambda _s, n, **_k: 100 if 101 == n else (400 if 401 == n else None), EvidenceWorkspace())
			prov = TurnProvenanceRepository(ws, root, [root], self._fake_cache({u101: {'a.py'}, u105: {'b.py'}, u106: {'c.py'}, u107: {'d.py'}, u401: {'e.py'}}))
			self.assertEqual([], prov.unparented_multi_commit_urls(root, self._SLUG, {u101, u105}, {u101: ti[u101], u105: ti[u105]}, {root}, p_fn))
			self.assertEqual([u105], prov.unparented_multi_commit_urls(root, self._SLUG, {u101, u105}, {u101: ti[u101], u105: ti[u105]}, {root}, p_fn, impl_m_roots=('M-1', 'M-2')))
			self.assertEqual([u106], prov.unparented_multi_commit_urls(root, self._SLUG, {u101, u106}, {u101: ti[u101], u106: ti[u106]}, {root}, p_fn))
			self.assertEqual([u107], prov.unparented_multi_commit_urls(root, self._SLUG, {u101, u107}, {u101: ti[u101], u107: ti[u107]}, {root}, p_fn))
			self.assertEqual([u105], prov.unparented_multi_commit_urls(root, self._SLUG, {u401, u105}, {u401: ti[u401], u105: ti[u105]}, {root}, p_fn))
			prov_ov = TurnProvenanceRepository(ws, root, [root], self._fake_cache({u101: {'a.py'}, u105: {'a.py', 'b.py'}}))
			self.assertEqual([u105], prov_ov.unparented_multi_commit_urls(root, self._SLUG, {u101, u105}, {u101: ti[u101], u105: ti[u105]}, {root}, p_fn))
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`T29.t12()`
	# @used-by :meth:`T29.t13()`
	# @used-by :meth:`T29.t14()`
	# @used-by :meth:`T29.t4()`
	# @used-by :meth:`T29.t5()`
	# @used-by :meth:`T29.t6()`
	# @used-by :meth:`T29.t7()`
	@staticmethod
	def _fake_cache(files_by_url: dict[str, set[str]], *, staged: set[str] | None=None) -> SimpleNamespace:
		return SimpleNamespace(files_for_issue=lambda _r, u, _fn: set(files_by_url.get(u, ())), staged_paths=lambda _r: set(staged or ()))
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`T29._temp_ws()`
	@staticmethod
	def _fast_pp(rt: Path, **_kw) -> SimpleNamespace:
		p = Path(rt)
		return SimpleNamespace(_direct_similar_projects=(), agent_dir=p / '\ua616', auxiliary_repos={}, code_repos=(), data_dir=p / '\ua616/data', evidence_dir=p / '\ua616/KB/Evidence', fs_version=2, has_overlay=False, root=p, turns_dir=p / '\ua616/data/turns')
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`T29.t1()`
	# @used-by :meth:`T29.t12()`
	# @used-by :meth:`T29.t5()`
	@staticmethod
	def _log_payload(records: list[tuple[str, str, list[str]]]) -> str:
		return ''.join((f'\x1e{sha}\x1f{body}\x1f' + '\n'.join(files) + '\n' for sha, body, files in records))
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`T29.t6()`
	# @used-by :meth:`T29.t9()`
	@staticmethod
	def _make_git_repo(repo: Path, slug: str, *, extra_remote: str='') -> None:
		(repo / '.git').mkdir(parents=True, exist_ok=True)
		(repo / '.git/HEAD').write_text('0' * 40 + '\n', encoding='utf-8')
		cfg = f'[remote "origin"]\n\turl = https://github.com/{slug}.git\n'
		if extra_remote:
			cfg += f'[remote "upstream"]\n\turl = https://github.com/{extra_remote}.git\n'
		(repo / '.git/config').write_text(cfg, encoding='utf-8')
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`T29.t9()`
	@staticmethod
	def _make_worktree(wt: Path, main_repo: Path) -> None:
		wt.mkdir(parents=True, exist_ok=True)
		wt_git = main_repo / '.git/worktrees/wt1'
		wt_git.mkdir(parents=True, exist_ok=True)
		(wt_git / 'commondir').write_text('../..\n', encoding='utf-8')
		(wt_git / 'HEAD').write_text('0' * 40 + '\n', encoding='utf-8')
		(wt / '.git').write_text(f'gitdir: {wt_git.as_posix()}\n', encoding='utf-8')
	# 2026-12-28
	# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1184
	# @used-by tests/21–40/29.py
	@classmethod
	def _seed_closed_epic_fixture(cls, root: Path) -> dict[int, str]:
		specs = ((100, {'closed_at': '2026-12-28T01:20:00Z', 'created_at': '2026-12-28T01:00:00Z', 'labels': ['feature'], 'title': 'Add epic'}), (101, {'closed_at': '2026-12-28T01:15:00Z', 'created_at': '2026-12-28T01:05:00Z', 'parent_number': 100, 'title': 'Add slice'}), (105, {'closed_at': '2026-12-28T01:30:00Z', 'created_at': '2026-12-28T01:25:00Z', 'labels': ['bug'], 'title': 'Fix post-closure bug'}), (106, {'closed_at': '2026-12-28T01:30:00Z', 'created_at': '2026-12-28T01:25:00Z', 'labels': ['feature'], 'title': 'Add extra feature'}), (107, {'closed_at': '2026-12-28T01:25:00Z', 'created_at': '2026-12-28T01:15:00Z', 'labels': ['bug'], 'title': 'Fix overlap bug'}), (200, {'closed_at': '2026-12-28T01:40:00Z', 'created_at': '2026-12-28T01:25:00Z', 'labels': ['feature'], 'title': 'Add epic two'}), (201, {'closed_at': '2026-12-28T01:35:00Z', 'created_at': '2026-12-28T01:28:00Z', 'parent_number': 200, 'title': 'Add slice two'}), (301, {'closed_at': None, 'created_at': '2026-12-28T01:45:00Z', 'labels': ['bug'], 'state': 'open', 'title': 'Fix post-closure gate'}), (302, {'closed_at': None, 'created_at': '2026-12-28T01:45:00Z', 'labels': ['feature'], 'state': 'open', 'title': 'Add extra feature'}), (303, {'closed_at': None, 'created_at': '2026-12-28T01:38:00Z', 'labels': ['bug'], 'state': 'open', 'title': 'Fix overlap bug'}), (400, {'closed_at': None, 'created_at': '2026-12-28T01:00:00Z', 'labels': ['feature'], 'state': 'open', 'title': 'Open epic'}), (401, {'closed_at': '2026-12-28T01:10:00Z', 'created_at': '2026-12-28T01:05:00Z', 'parent_number': 400, 'title': 'Closed child'}))
		urls = {num: cls._seed_issue(root, cls._SLUG, num, **kw) for num, kw in specs}
		(root / '\ua616/KB/Evidence/GitHub' / cls._SLUG.replace('/', '__') / 'issue-102.json').write_text(json.dumps({'closed_at': '2026-12-28T01:08:00Z', 'created_at': '2026-12-28T01:06:00Z', 'number': 102, 'parent_number': 100, 'repo': cls._SLUG, 'state': 'closed', 'state_reason': 'not_planned', 'title': 'Dropped slice'}), encoding='utf-8')
		return urls
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`T29._seed_closed_epic_fixture()`
	# @used-by :meth:`T29.t10()`
	# @used-by :meth:`T29.t11()`
	# @used-by :meth:`T29.t12()`
	# @used-by :meth:`T29.t13()`
	# @used-by :meth:`T29.t3()`
	# @used-by :meth:`T29.t4()`
	# @used-by :meth:`T29.t5()`
	# @used-by :meth:`T29.t6()`
	# @used-by :meth:`T29.t7()`
	# @used-by :meth:`T29.t8()`
	@staticmethod
	def _seed_issue(root: Path, slug: str, num: int, *, body: str='', closed_at: str | None='2026-12-26T01:10:00Z', created_at: str='2026-12-26T01:00:00Z', labels: list[str] | None=None, parent_number: int | None=None, state: str='closed', title: str='Fix defect', updated_at: str | None=None) -> str:
		url = f'https://github.com/{slug}/issues/{num}'
		rec: dict = {'body': body, 'created_at': created_at, 'html_url': url, 'issue_number': num, 'kind': 'issue', 'number': num, 'repo': slug, 'state': state, 'title': title, 'url': url}
		for k, v in (('closed_at', closed_at), ('labels', labels), ('parent_number', parent_number), ('updated_at', updated_at)):
			if None is not v:
				rec[k] = v
		dest = root / '\ua616/KB/Evidence/GitHub' / slug.replace('/', '__') / f'issue-{num}.json'
		dest.parent.mkdir(parents=True, exist_ok=True)
		dest.write_text(json.dumps(rec, indent=2), encoding='utf-8')
		return url
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`T29.t11()`
	# @used-by :meth:`T29.t12()`
	# @used-by :meth:`T29.t13()`
	# @used-by :meth:`T29.t14()`
	# @used-by :meth:`T29.t2()`
	# @used-by :meth:`T29.t3()`
	# @used-by :meth:`T29.t4()`
	# @used-by :meth:`T29.t5()`
	# @used-by :meth:`T29.t6()`
	# @used-by :meth:`T29.t7()`
	@classmethod
	@contextmanager
	def _temp_ws(cls, shared: Path | None=None):
		# 2026-12-28
		# "Allow post-closure disjoint defect repairs after closed parent-child epics in TurnProvenanceRepository":
		# https://github.com/dmitry-ai/harness/issues/1184
		root = shared if None is not shared else Path(tempfile.mkdtemp(dir=cls._TMP)).resolve()
		with patch('agent_tools.path_registry.project_paths', side_effect=cls._fast_pp), patch('agent_tools.path_registry.store_path', side_effect=lambda _k: root / '_store'), patch('agent_tools.path_registry.store_value', return_value=''), patch('agent_tools.path_registry.workspace_override', return_value=None), patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=root):
			yield root
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`T29.t3()`
	@staticmethod
	def _trace_body(cid: str) -> str:
		payload = json.dumps({'Trace': {'Conversation ID': cid, 'Turn': {'Tool Step': 1}}})
		return f'```json\n{payload}\n```\n'
T29._EPIC_URLS.update(T29._seed_closed_epic_fixture(T29._TMP / 'epic'))