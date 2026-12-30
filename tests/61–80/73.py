# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from Df.Harness.Arch.ReadOnlyTurnSpecification import ReadOnlyTurnSpecification
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.Gate.RepoOwnershipSpecification import RepoOwnershipSpecification
from Df.Harness.Git.GitHubReleaseService import GitHubReleaseService
from Df.Harness.Git.IssueCloseVerifier import IssueCloseVerifier
from Df.Harness.Git.LocalTagRefReader import LocalTagRefReader
# 2026-12-27
# "Close orphan open issue blind spot in touched repositories":
# https://github.com/dmitry-ai/harness/issues/1081
from Df.Harness.Git.RepoGate import RepoGate
from Df.Harness.Git.WorktreePathResolver import WorktreePathResolver
from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor
# 2026-12-27
# "Close orphan open issue blind spot in touched repositories":
# https://github.com/dmitry-ai/harness/issues/1081
from Df.Harness.Grounding.ScopeDeferralEvaluator import ScopeDeferralEvaluator
from Df.Harness.Issue.CompetingTurnChecker import CompetingTurnChecker
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.Linter import Linter
from Df.Harness.Issue.OrphanTurnIssueSpecification import OrphanTurnIssueSpecification
from Df.Harness.Issue.ParityAuditor import ParityAuditor
# 2026-12-27
# "Close orphan open issue blind spot in touched repositories":
# https://github.com/dmitry-ai/harness/issues/1081
from Df.Harness.Issue.ProblemBlockTargetResolver import ProblemBlockTargetResolver
from Df.Harness.Issue.ReadCache import ReadCache
# 2026-12-27
# "Close orphan open issue blind spot in touched repositories":
# https://github.com/dmitry-ai/harness/issues/1081
from Df.Harness.Issue.ScopeCompletenessChecker import ScopeCompletenessChecker
from Df.Harness.Issue.TurnAuditor import TurnAuditor
from Df.Harness.Issue.TurnIssueDisclosureSpecification import TurnIssueDisclosureSpecification
# 2026-12-27
# "Close orphan open issue blind spot in touched repositories":
# https://github.com/dmitry-ai/harness/issues/1081
from Df.Harness.Issue.TurnProvenanceRepository import TurnProvenanceRepository
from Df.Harness.lib import cli_registry_defs
from agent_tools import path_registry, repo_tag_gate
import argparse
import atexit
import hashlib
import json
import markdown_it
import shutil
import tempfile
import unittest
import zlib
# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
class T73(unittest.TestCase):
	_TMP_ROOT = Path(tempfile.mkdtemp(prefix='df_t73_')).resolve()
	_WARM = (CompetingTurnChecker, Linter, LocalSourceAuditor, LocalTagRefReader, ParityAuditor, ProblemBlockTargetResolver, ReadCache, ReadOnlyTurnSpecification, ScopeCompletenessChecker, ScopeDeferralEvaluator, SpecValidator, TurnIssueDisclosureSpecification, TurnProvenanceRepository, WorktreePathResolver, markdown_it, path_registry.project_paths(_TMP_ROOT), repo_tag_gate)
	atexit.register(shutil.rmtree, _TMP_ROOT, True)
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		root = self._case_dir('orphan_basic')
		ws = EvidenceWorkspace()
		self._write_issue_ev(root, 'dmitry-ai/alpha', 1, {'state': 'open'})
		self._write_issue_ev(root, 'dmitry-ai/alpha', 2, {'state': 'closed'})
		self._write_issue_ev(root, 'dmitry-ai/alpha', 3, {'state': 'open'})
		turn_issues = {'https://github.com/dmitry-ai/alpha/issues/1': {'actions': ['create'], 'last_action': 'create', 'number': 1, 'repo': 'dmitry-ai/alpha', 'state': 'open'}, 'https://github.com/dmitry-ai/alpha/issues/2': {'actions': ['create', 'close'], 'last_action': 'close', 'number': 2, 'repo': 'dmitry-ai/alpha', 'state': 'closed'}, 'https://github.com/dmitry-ai/alpha/issues/3': {'actions': ['fetch'], 'last_action': 'fetch', 'number': 3, 'repo': 'dmitry-ai/alpha', 'state': 'open'}}
		with mock.patch.object(RepoOwnershipSpecification, 'is_owned_repo', side_effect=lambda s: str(s).startswith('dmitry-ai/')):
			errs = OrphanTurnIssueSpecification(root, ws).find_orphan_open_issues(turn_issues, {}, 'Done.')
		self.assertEqual(1, len(errs))
		self.assertIn('ORPHAN_OPEN_TURN_ISSUE', errs[0])
		self.assertIn('https://github.com/dmitry-ai/alpha/issues/1', errs[0])
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		root = self._case_dir('orphan_exempts')
		repo_t = self._make_git_repo('orphan_touched', 'dmitry-ai/touched', 'a' * 40)
		ws = EvidenceWorkspace()
		self._write_issue_ev(root, 'dmitry-ai/touched', 10)
		self._write_issue_ev(root, 'dmitry-ai/draft', 11, {'body': 'Status: design_draft\n\n# Problem\n\nDraft.\n'})
		self._write_issue_ev(root, 'dmitry-ai/blocker', 12)
		self._write_issue_ev(root, 'dmitry-ai/child_draft', 13, {'body': 'Parent: [Issue #1](https://github.com/dmitry-ai/child_draft/issues/1)\nStatus: design_draft\n', 'parent_number': 1})
		ti = {'https://github.com/dmitry-ai/touched/issues/10': {'actions': ['create'], 'last_action': 'create', 'number': 10, 'repo': 'dmitry-ai/touched', 'state': 'open'}, 'https://github.com/dmitry-ai/draft/issues/11': {'actions': ['create'], 'last_action': 'create', 'number': 11, 'repo': 'dmitry-ai/draft', 'state': 'open'}, 'https://github.com/dmitry-ai/blocker/issues/12': {'actions': ['create'], 'last_action': 'create', 'number': 12, 'repo': 'dmitry-ai/blocker', 'state': 'open'}, 'https://github.com/dmitry-ai/child_draft/issues/13': {'actions': ['create'], 'last_action': 'create', 'number': 13, 'repo': 'dmitry-ai/child_draft', 'state': 'open'}}
		resp = '```json\n{"Issue": "https://github.com/dmitry-ai/blocker/issues/12"}\n```\nMention https://github.com/dmitry-ai/child_draft/issues/13 in prose.'
		with mock.patch.object(RepoOwnershipSpecification, 'is_owned_repo', return_value=True):
			# 2026-12-27
			# "Close orphan open issue blind spot in touched repositories":
			# https://github.com/dmitry-ai/harness/issues/1081
			spec = OrphanTurnIssueSpecification(root, ws)
			errs = spec.find_orphan_open_issues(ti, {repo_t: {'a.py'}}, resp)
			urls_ex, errs_ex = spec.evaluate(ti, {'exempt_urls': {'https://github.com/dmitry-ai/touched/issues/10'}, 'repo_touched': {repo_t: {'a.py'}}, 'response': resp})
		self.assertEqual(2, len(errs))
		self.assertTrue(any(('dmitry-ai/touched/issues/10' in e for e in errs)) and any(('dmitry-ai/child_draft/issues/13' in e for e in errs)))
		self.assertEqual((['https://github.com/dmitry-ai/child_draft/issues/13'], 1), (urls_ex, len(errs_ex)))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		root = self._case_dir('auditor_wire')
		self._write_issue_ev(root, 'dmitry-ai/orphan', 5, {'body': '# Problem\n\nOrphan.\n'})
		turn_state = {'conversation_id': 'c1', 'github_issues': {'https://github.com/dmitry-ai/orphan/issues/5': {'actions': ['create'], 'last_action': 'create', 'number': 5, 'repo': 'dmitry-ai/orphan', 'state': 'open', 'url': 'https://github.com/dmitry-ai/orphan/issues/5'}}, 'platform': 'antigravity'}
		with mock.patch.object(RepoOwnershipSpecification, 'is_owned_repo', return_value=True), mock.patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None), mock.patch.object(LocalSourceAuditor, 'run', return_value=[]):
			res = TurnAuditor(root, {'touched_files': []}, turn_state, 'Created https://github.com/dmitry-ai/orphan/issues/5', linter=SimpleNamespace(extract_parent_number=lambda *a, **k: None, lint=lambda *a, **k: [])).audit()
		self.assertFalse(res['verified'])
		self.assertTrue(any(('ORPHAN_OPEN_TURN_ISSUE' in v for v in res['violations'])))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		head, other = ('1' * 40, '2' * 40)
		repo = self._make_git_repo('rel_ok', 'dmitry-ai/mod', head)
		owners = frozenset({'dmitry-ai'})
		(repo / '.git/refs/tags/1.0.0').write_text(f'{head}\n', encoding='utf-8')
		self.assertIsNone(RepoOwnershipSpecification.evaluate('release', 'github-release', ('create', '--repo-root', str(repo), '--tag', '1.0.0'), [{}], owned_owners=owners))
		tag_oid = self._write_loose_tag_obj(repo, head)
		(repo / '.git/refs/tags/1.2.3').write_text(f'{tag_oid}\n', encoding='utf-8')
		self.assertIsNone(RepoOwnershipSpecification.evaluate('release', 'github-release', ('create', '--repo-root', str(repo), '--tag', '1.2.3'), [{}], owned_owners=owners))
		(repo / '.git/packed-refs').write_text(f'# pack-refs with: peeled\n{other} refs/tags/2.0.0\n^{head}\n', encoding='utf-8')
		self.assertIsNone(RepoOwnershipSpecification.evaluate('release', 'github-release', ('edit', '--repo-root', str(repo), '--tag', '2.0.0'), [{}], owned_owners=owners))
		(repo / 'composer.json').write_text(json.dumps({'name': 'dmitry-ai/mod', 'version': '1.0.0'}), encoding='utf-8')
		self.assertIsNone(RepoOwnershipSpecification.evaluate('release', 'github-release', ('create', '--repo-root', str(repo)), [{}], owned_owners=owners))
		# 2026-12-30 "Register df-servers in paths.json owned_github_owners":
		# https://github.com/dmitry-ai/harness/issues/1428
		self.assertTrue(RepoOwnershipSpecification.is_owned_repo('df-servers/meta'))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		head, old = ('a' * 40, 'b' * 40)
		repo = self._make_git_repo('rel_deny', 'dmitry-ai/mod', head)
		owners = frozenset({'dmitry-ai'})
		(repo / '.git/packed-refs').write_text(f'{head} refs/tags/1.0.0\n', encoding='utf-8')
		(repo / '.git/refs/tags/1.0.0').write_text(f'{old}\n', encoding='utf-8')
		self.assertIsNotNone(RepoOwnershipSpecification.evaluate('release', 'github-release', ('create', '--repo-root', str(repo), '--tag', '1.0.0'), [{}], owned_owners=owners))
		self.assertIsNotNone(RepoOwnershipSpecification.evaluate('release', 'github-release', ('create', '--repo-root', str(repo), '--tag', '9.9.9'), [{}], owned_owners=owners))
		(repo / '.git/refs/tags/1.0.0').write_text(f'{head}\n', encoding='utf-8')
		self.assertIsNotNone(RepoOwnershipSpecification.evaluate('release', 'github-release', ('create', '--repo', 'dmitry-ai/other', '--repo-root', str(repo), '--tag', '1.0.0'), [{}], owned_owners=owners))
		foreign = self._make_git_repo('rel_foreign', 'other/mod', head)
		(foreign / '.git/refs/tags/1.0.0').write_text(f'{head}\n', encoding='utf-8')
		self.assertIsNotNone(RepoOwnershipSpecification.evaluate('release', 'github-release', ('create', '--repo-root', str(foreign), '--tag', '1.0.0'), [{}], owned_owners=owners))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		root = self._case_dir('rel_svc_issue')
		with self.assertRaises(ValueError):
			GitHubReleaseService(close_issue=True)
		with self.assertRaises(ValueError):
			GitHubReleaseService(issue_number=0)
		fetched = {'body': 'Notes', 'draft': False, 'html_url': 'https://github.com/dmitry-ai/mod/releases/tag/1.0.0', 'id': 77, 'name': '1.0.0', 'prerelease': False, 'tag_name': '1.0.0', 'target_commitish': 'c' * 40, 'url': 'https://api.github.com/repos/dmitry-ai/mod/releases/77'}
		runner = lambda argv, input_text=None: SimpleNamespace(returncode=0, stderr='', stdout=json.dumps(fetched))
		res = GitHubReleaseService(gh_runner=runner, issue_number=42).create(repo='dmitry-ai/mod', tag='1.0.0', title='1.0.0', body='Notes', project_root=root)
		self.assertEqual((42, 'https://github.com/dmitry-ai/mod/issues/42'), (res['issue_number'], res['issue_url']))
		saved = json.loads((root / '\ua616/KB/Evidence/GitHub/dmitry-ai__mod/release-1.0.0.json').read_text(encoding='utf-8'))
		self.assertEqual((42, 'https://github.com/dmitry-ai/mod/issues/42', True), (saved['issue_number'], saved['issue_url'], saved['verified']))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		root = self._case_dir('rel_svc_close')
		fetched = {'body': '', 'draft': False, 'html_url': 'https://github.com/dmitry-ai/mod/releases/tag/1.0.1', 'id': 78, 'name': '1.0.1', 'prerelease': False, 'tag_name': '1.0.1', 'target_commitish': 'd' * 40, 'url': 'https://api.github.com/repos/dmitry-ai/mod/releases/78'}
		runner = lambda argv, input_text=None: SimpleNamespace(returncode=0, stderr='', stdout=json.dumps(fetched))
		seen: list[argparse.Namespace] = []
		res = GitHubReleaseService(gh_runner=runner, issue_number=43, close_issue=True, close_fn=lambda a: (seen.append(a), 0)[1]).create(repo='dmitry-ai/mod', tag='1.0.1', title='1.0.1', project_root=root)
		self.assertTrue(res['issue_closed'])
		self.assertEqual(('dmitry-ai/mod', 43, 'completed'), (seen[0].repo, seen[0].issue, seen[0].reason))
		with self.assertRaisesRegex(RuntimeError, 'Failed to close bound issue'):
			GitHubReleaseService(gh_runner=runner, issue_number=43, close_issue=True, close_fn=lambda a: 2).create(repo='dmitry-ai/mod', tag='1.0.1', title='1.0.1', project_root=root)
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		cli_registry_defs.dfh_ensure_builtin_plugins('github-release')
		spec = cli_registry_defs.REGISTRY['github-release']
		flags = {item[0] for item in spec['specs']}
		self.assertIn('--issue', flags)
		self.assertIn('--close-issue', flags)
		args = argparse.Namespace(action='create', close_issue=True, consume_input=False, draft=False, issue=55, notes='', notes_file=None, prerelease=False, project_root=None, repo='dmitry-ai/mod', repo_root=None, tag='1.0.0', title='1.0.0', title_file=None)
		with mock.patch.object(GitHubReleaseService, 'create', return_value={'ok': True, 'verified': True}) as m_create:
			GitHubReleaseService.execute_cli(args)
		m_create.assert_called_once()
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		root = self._case_dir('close_ver_rel')
		sha = 'e' * 40
		repo = self._make_git_repo('close_ver_repo', 'dmitry-ai/mod', sha)
		ev_dir = root / '\ua616/KB/Evidence/GitHub/dmitry-ai__mod'
		ev_dir.mkdir(parents=True, exist_ok=True)
		rel_p = ev_dir / 'release-1.0.0.json'
		rel_p.write_text(json.dumps({'draft': False, 'html_url': 'https://github.com/dmitry-ai/mod/releases/tag/1.0.0', 'issue_number': 7, 'issue_url': 'https://github.com/dmitry-ai/mod/issues/7', 'kind': 'release', 'repo': 'dmitry-ai/mod', 'tag_name': '1.0.0', 'target_commitish': sha, 'verified': True}), encoding='utf-8')
		fake_cache = SimpleNamespace(dirty_referencing_issue=lambda *a, **k: [], find_commit_for_issue=lambda *a, **k: None)
		ver = IssueCloseVerifier(SimpleNamespace(root=repo))
		# 2026-12-29
		# "Compact IssueCloseVerifier release verification signatures to four total parameters":
		# https://github.com/dmitry-ai/harness/issues/1205
		with mock.patch.object(path_registry, 'project_paths', side_effect=lambda p, **_k: self._fast_pp(Path(p).resolve())), mock.patch.object(path_registry, 'workspace_override', return_value=None), mock.patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None), mock.patch.object(GitHubReleaseService, 'resolve_pushed_tag_sha', return_value=sha):
			out = ver.verify('dmitry-ai/mod', 7, project_root=root, git_cache=fake_cache)
		self.assertEqual((True, sha, '1.0.0'), (out['verified'], out['commit_sha'], out['release_tag']))
		with mock.patch.object(path_registry, 'project_paths', side_effect=lambda p, **_k: self._fast_pp(Path(p).resolve())), mock.patch.object(path_registry, 'workspace_override', return_value=None), mock.patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None), mock.patch.object(GitHubReleaseService, 'resolve_pushed_tag_sha', return_value='f' * 40), self.assertRaisesRegex(ValueError, 'no commit'):
			ver.verify('dmitry-ai/mod', 7, project_root=root, git_cache=fake_cache)
		rel_p.write_text(json.dumps({'draft': True, 'html_url': 'https://github.com/dmitry-ai/mod/releases/tag/1.0.0', 'issue_number': 7, 'kind': 'release', 'repo': 'dmitry-ai/mod', 'tag_name': '1.0.0', 'target_commitish': sha}), encoding='utf-8')
		with mock.patch.object(path_registry, 'project_paths', side_effect=lambda p, **_k: self._fast_pp(Path(p).resolve())), mock.patch.object(path_registry, 'workspace_override', return_value=None), mock.patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None), mock.patch.object(GitHubReleaseService, 'resolve_pushed_tag_sha', return_value=sha), self.assertRaisesRegex(ValueError, 'no commit'):
			ver.verify('dmitry-ai/mod', 7, project_root=root, git_cache=fake_cache)
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		root = self._case_dir('pushed_sha')
		sha, tag_sha = ('9' * 40, '8' * 40)
		bare = root / 'origin.git'
		(bare / 'refs/tags').mkdir(parents=True, exist_ok=True)
		(bare / 'HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(bare / 'refs/tags/2.0.0').write_text(f'{sha}\n', encoding='utf-8')
		repo = root / 'work'
		(repo / '.git').mkdir(parents=True, exist_ok=True)
		(repo / '.git/config').write_text(f'[remote "origin"]\n\turl = {bare.as_posix()}\n', encoding='utf-8')
		self.assertEqual(sha, GitHubReleaseService.resolve_pushed_tag_sha(repo, '2.0.0'))
		self.assertIsNone(GitHubReleaseService.resolve_pushed_tag_sha(repo, 'missing'))
		(repo / '.git/config').write_text('[remote "origin"]\n\turl = https://github.com/dmitry-ai/mod.git\n', encoding='utf-8')
		ls_out = f'{tag_sha}\trefs/tags/2.0.0\n{sha}\trefs/tags/2.0.0^{{}}\n'
		with mock.patch.object(GitHubReleaseService, '_GitHubReleaseService__git_read', return_value=SimpleNamespace(returncode=0, stderr='', stdout=ls_out)):
			self.assertEqual(sha, GitHubReleaseService.resolve_pushed_tag_sha(repo, '2.0.0'))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		head = '1' * 40
		repo = self._make_git_repo('f1_f2_repo', 'dmitry-ai/mod', head)
		other = self._make_git_repo('f1_f2_other', 'dmitry-ai/other', head)
		for bad in ('../heads/main', '..\\heads\\main', '/heads/main', 'v1..2', 'v1.lock'):
			self.assertIsNone(LocalTagRefReader.read_peeled_tag_oid(repo, bad))
		self.assertIsNotNone(RepoOwnershipSpecification.evaluate('release', 'github-release', ('create', '--repo-root', str(repo), '--tag', '../heads/main'), [{}], owned_owners=frozenset({'dmitry-ai'})))
		args = argparse.Namespace(action='create', close_issue=False, consume_input=False, draft=False, issue=None, notes='', notes_file=None, prerelease=False, project_root=None, repo='dmitry-ai/mod', repo_root=None, tag='1.0.0', title='', title_file=None)
		with mock.patch.object(Path, 'cwd', return_value=repo), mock.patch.object(GitHubReleaseService, 'create', return_value={'ok': True}) as m_same:
			GitHubReleaseService.execute_cli(args)
		self.assertEqual(repo, m_same.call_args.kwargs['repo_root'])
		with mock.patch.object(Path, 'cwd', return_value=other), mock.patch.object(GitHubReleaseService, 'create', return_value={'ok': True}) as m_diff:
			GitHubReleaseService.execute_cli(args)
		self.assertIsNone(m_diff.call_args.kwargs['repo_root'])
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		root = self._case_dir('f3_rel_pack')
		commit_sha, tag_sha = ('6' * 40, '7' * 40)
		bare = root / 'rel_bare.git'
		(bare / 'refs/tags').mkdir(parents=True, exist_ok=True)
		(bare / 'HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(bare / 'refs/tags/3.0.0').write_text(f'{tag_sha}\n', encoding='utf-8')
		work = root / 'sub/work'
		(work / '.git').mkdir(parents=True, exist_ok=True)
		(work / '.git/config').write_text('[remote "origin"]\n\turl = ../../rel_bare.git\n', encoding='utf-8')
		self.assertEqual(tag_sha, GitHubReleaseService.resolve_pushed_tag_sha(work, '3.0.0'))
		(bare / 'objects/pack').mkdir(parents=True, exist_ok=True)
		(bare / 'objects/pack/p.pack').write_bytes(b'PACK')
		self.assertEqual((tag_sha, True), LocalTagRefReader.resolve_tag_oid(bare, '3.0.0'))
		fer_out = f'{tag_sha}\t{commit_sha}\t3.0.0\n'
		with mock.patch.object(GitHubReleaseService, '_GitHubReleaseService__git_read', return_value=SimpleNamespace(returncode=0, stderr='', stdout=fer_out)) as m_git:
			self.assertEqual(commit_sha, GitHubReleaseService.resolve_pushed_tag_sha(work, '3.0.0'))
		self.assertEqual('for-each-ref', m_git.call_args.args[1])
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		root, sha = (self._case_dir('f4_f5_ver'), 'c' * 40)
		repo = self._make_git_repo('f4_f5_repo', 'dmitry-ai/mod', sha)
		legacy_dir, custom_dir = (root / '\ua616/KB/Evidence/GitHub/dmitry-ai__mod', root / 'custom_ev/GitHub/dmitry-ai__mod')
		for d in (legacy_dir, custom_dir):
			d.mkdir(parents=True, exist_ok=True)
		fake_cache = SimpleNamespace(dirty_referencing_issue=lambda *a, **k: [], find_commit_for_issue=lambda *a, **k: None)
		ver = IssueCloseVerifier(SimpleNamespace(root=repo))
		base_rel = {'html_url': 'https://github.com/dmitry-ai/mod/releases/tag/1.0.0', 'issue_number': 9, 'kind': 'release', 'repo': 'dmitry-ai/mod', 'tag_name': '1.0.0', 'target_commitish': sha}
		fake_pp = SimpleNamespace(agent_dir=root / '\ua616', evidence_dir=root / 'custom_ev', fs_version=2, has_overlay=True, root=root, turns_dir=root / '\ua616/data/turns')
		with mock.patch.object(path_registry, 'project_paths', return_value=fake_pp), mock.patch.object(path_registry, 'workspace_override', return_value=None):
			for bad in ({**base_rel, 'draft': False}, {**base_rel, 'verified': True}, {**base_rel, 'draft': 0, 'verified': 1}):
				(legacy_dir / 'release-1.0.0.json').write_text(json.dumps(bad), encoding='utf-8')
				with mock.patch.object(GitHubReleaseService, 'resolve_pushed_tag_sha', return_value=sha), self.assertRaisesRegex(ValueError, 'no commit'):
					ver.verify('dmitry-ai/mod', 9, project_root=root, git_cache=fake_cache)
			(legacy_dir / 'release-1.0.0.json').unlink()
			(custom_dir / 'release-1.0.0.json').write_text(json.dumps({**base_rel, 'draft': False, 'verified': True}), encoding='utf-8')
			with mock.patch.object(GitHubReleaseService, 'resolve_pushed_tag_sha', return_value=sha):
				out = ver.verify('dmitry-ai/mod', 9, project_root=root, git_cache=fake_cache)
		self.assertEqual((True, sha, '1.0.0'), (out['verified'], out['commit_sha'], out['release_tag']))
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		root, repo = (self._case_dir('touched_orphan_auditor'), self._case_dir('touched_orphan_repo'))
		(repo / '.git').mkdir(exist_ok=True)
		self._write_issue_ev(root, 'dmitry-ai/alpha', 1, {'body': '# Problem\n\nDone.\n', 'state': 'closed'})
		self._write_issue_ev(root, 'dmitry-ai/alpha', 2, {'body': '# Problem\n\nOrphan.\n', 'state': 'open'})
		u1, u2 = ('https://github.com/dmitry-ai/alpha/issues/1', 'https://github.com/dmitry-ai/alpha/issues/2')
		ts = {'conversation_id': 'c1', 'github_issues': {u1: {'actions': ['create', 'close'], 'last_action': 'close', 'number': 1, 'repo': 'dmitry-ai/alpha', 'state': 'closed', 'url': u1}, u2: {'actions': ['create'], 'last_action': 'create', 'number': 2, 'repo': 'dmitry-ai/alpha', 'state': 'open', 'url': u2}}, 'platform': 'antigravity'}
		lin = SimpleNamespace(extract_parent_number=lambda *a, **k: None, lint=lambda *a, **k: [])
		with mock.patch.object(path_registry, 'project_paths', side_effect=lambda p, **_k: self._fast_pp(Path(p).resolve())), mock.patch.object(path_registry, 'workspace_override', return_value=None), mock.patch.object(RepoGate, 'is_issue_tracked', new=lambda g: g.root.resolve() == repo), mock.patch.object(RepoOwnershipSpecification, 'is_owned_repo', return_value=True), mock.patch.object(EvidenceWorkspace, 'evidence_issue_files', new=self._ev_files), mock.patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=repo), mock.patch.object(EvidenceWorkspace, 'origin_repo_slug', return_value='dmitry-ai/alpha'), mock.patch('Df.Harness.Issue.TurnAuditor.LocalSourceAuditor', return_value=SimpleNamespace(run=lambda: [])), mock.patch.object(CompetingTurnChecker, 'has_competing', return_value=False), mock.patch.object(ParityAuditor, 'audit', return_value={}), mock.patch.object(ReadOnlyTurnSpecification, 'turn_lint_kwargs', return_value={}), mock.patch.object(TurnIssueDisclosureSpecification, 'validate', return_value=[]), mock.patch.object(TurnProvenanceRepository, 'unparented_multi_commit_urls', return_value=[]), mock.patch.object(ScopeCompletenessChecker, 'check'), mock.patch.object(TurnAuditor, '_TurnAuditor__check_repo_commits_and_files', return_value={u1}), mock.patch.object(TurnAuditor, '_TurnAuditor__verify_required_repo_issues'):
			res = TurnAuditor(root, {'touched_files': [str(repo / 'app.py')]}, ts, f'Closed {u1} and opened {u2}', linter=lin).audit()
		self.assertIn(str(repo), res['touched_repos'])
		self.assertFalse(res['verified'])
		self.assertEqual([u2], res['orphan_open_urls'])
		self.assertTrue(any(('ORPHAN_OPEN_TURN_ISSUE' in v and u2 in v for v in res['violations'])))
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		root, repo = (self._case_dir('mixed_case_parent_exempt'), self._case_dir('mixed_case_repo'))
		(repo / '.git').mkdir(exist_ok=True)
		self._write_issue_ev(root, 'AcmeOrg/CoreApp', 10, {'body': '# Problem\n\nParent.\n', 'state': 'open'})
		u10, u11 = ('https://github.com/AcmeOrg/CoreApp/issues/10', 'https://github.com/AcmeOrg/CoreApp/issues/11')
		ts = {'conversation_id': 'c1', 'github_issues': {u10: {'actions': ['create'], 'last_action': 'create', 'number': 10, 'repo': 'AcmeOrg/CoreApp', 'state': 'open', 'url': u10}, u11: {'actions': ['create', 'close'], 'last_action': 'close', 'number': 11, 'parent_number': 10, 'repo': 'AcmeOrg/CoreApp', 'state': 'closed', 'url': u11}}, 'platform': 'antigravity'}
		lin = SimpleNamespace(extract_parent_number=lambda *a, **k: None, lint=lambda *a, **k: [])
		with mock.patch.object(path_registry, 'project_paths', side_effect=lambda p, **_k: self._fast_pp(Path(p).resolve())), mock.patch.object(path_registry, 'workspace_override', return_value=None), mock.patch.object(RepoGate, 'is_issue_tracked', new=lambda g: g.root.resolve() == repo), mock.patch.object(RepoOwnershipSpecification, 'is_owned_repo', return_value=True), mock.patch.object(EvidenceWorkspace, 'evidence_issue_files', new=self._ev_files), mock.patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=repo), mock.patch.object(EvidenceWorkspace, 'origin_repo_slug', return_value='AcmeOrg/CoreApp'), mock.patch('Df.Harness.Issue.TurnAuditor.LocalSourceAuditor', return_value=SimpleNamespace(run=lambda: [])), mock.patch.object(CompetingTurnChecker, 'has_competing', return_value=False), mock.patch.object(ParityAuditor, 'audit', return_value={}), mock.patch.object(ReadOnlyTurnSpecification, 'turn_lint_kwargs', return_value={}), mock.patch.object(TurnIssueDisclosureSpecification, 'validate', return_value=[]), mock.patch.object(TurnProvenanceRepository, 'unparented_multi_commit_urls', return_value=[]), mock.patch.object(ScopeCompletenessChecker, 'check'), mock.patch.object(TurnAuditor, '_TurnAuditor__check_repo_commits_and_files', return_value={u11}), mock.patch.object(TurnAuditor, '_TurnAuditor__verify_required_repo_issues'):
			res = TurnAuditor(root, {'touched_files': [str(repo / 'app.py')]}, ts, f'Closed {u11}', linter=lin).audit()
		self.assertIn(str(repo), res['touched_repos'])
		self.assertEqual([], res['orphan_open_urls'])
		self.assertFalse(any(('ORPHAN_OPEN_TURN_ISSUE' in v for v in res['violations'])))
	# 2026-12-29
	# "Compact IssueCloseVerifier release verification signatures to four total parameters":
	# https://github.com/dmitry-ai/harness/issues/1205
	# @used-by :mod:`unittest`
	def t16(self) -> None:
		root, sha = (self._case_dir('w5c_sig'), 'a' * 40)
		repo, ev_dir = (self._make_git_repo('w5c_repo', 'dmitry-ai/mod', sha), root / 'ꘖ/KB/Evidence/GitHub/dmitry-ai__mod')
		ev_dir.mkdir(parents=True, exist_ok=True)
		(ev_dir / 'release-2.0.0.json').write_text(json.dumps({'draft': False, 'html_url': 'https://github.com/dmitry-ai/mod/releases/tag/2.0.0', 'issue_number': 12, 'issue_url': 'https://github.com/dmitry-ai/mod/issues/12', 'kind': 'release', 'repo': 'dmitry-ai/mod', 'tag_name': '2.0.0', 'target_commitish': sha, 'verified': True}), encoding='utf-8')
		ver, url = (IssueCloseVerifier(SimpleNamespace(root=repo)), 'https://github.com/dmitry-ai/mod/issues/12')
		with mock.patch.object(path_registry, 'project_paths', side_effect=lambda p, **_k: self._fast_pp(Path(p).resolve())), mock.patch.object(path_registry, 'workspace_override', return_value=None), mock.patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=None), mock.patch.object(GitHubReleaseService, 'resolve_pushed_tag_sha', return_value=sha):
			rels, res = (ver._IssueCloseVerifier__find_bound_releases(('dmitry-ai/mod', 12, url), root), ver._IssueCloseVerifier__verify_release_or_raise(('dmitry-ai/mod', 12, url), root))
		self.assertEqual((1, True, '2.0.0'), (len(rels), res['verified'], res['release_tag']))
		c_cache = SimpleNamespace(dirty_referencing_issue=lambda *a, **k: [], find_commit_for_issue=lambda *a, **k: sha, is_commit_on_upstream=lambda *a, **k: True)
		with mock.patch.object(EvidenceWorkspace, 'find_tracked_child_issues', return_value=[]), mock.patch.object(repo_tag_gate, 'finalize_commit_close_check', return_value={'commit_sha': sha, 'pushed': True, 'verified': True}):
			p_res = ver._IssueCloseVerifier__verify_parent_children(('dmitry-ai/mod', url, None), ([{'number': 13, 'state': 'closed', 'state_reason': 'completed'}], root, {12}), c_cache)
		self.assertEqual((True, [13], sha), (p_res['verified'], p_res['child_issues'], p_res['commit_sha']))
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`T73._make_git_repo()`
	# @used-by :meth:`T73.t1()`
	# @used-by :meth:`T73.t10()`
	# @used-by :meth:`T73.t12()`
	# @used-by :meth:`T73.t13()`
	# @used-by :meth:`T73.t14()`
	# @used-by :meth:`T73.t15()`
	# @used-by :meth:`T73.t16()`
	# @used-by :meth:`T73.t2()`
	# @used-by :meth:`T73.t3()`
	# @used-by :meth:`T73.t6()`
	# @used-by :meth:`T73.t7()`
	# @used-by :meth:`T73.t9()`
	@classmethod
	def _case_dir(cls, name: str) -> Path:
		d = cls._TMP_ROOT / name
		d.mkdir(parents=True, exist_ok=True)
		return d
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`T73.t14()`
	# @used-by :meth:`T73.t15()`
	@staticmethod
	def _ev_files(*args: object) -> list[Path]:
		p = Path(str(args[1])) / '\ua616/KB/Evidence/GitHub' / str(args[2]).replace('/', '__') / str(args[3])
		return [p] if p.is_file() else []
	# 2026-12-27
	# "Close orphan open issue blind spot in touched repositories":
	# https://github.com/dmitry-ai/harness/issues/1081
	# @used-by :meth:`T73.t14()`
	# @used-by :meth:`T73.t15()`
	# @used-by :meth:`T73.t16()`
	# @used-by :meth:`T73.t9()`
	@staticmethod
	def _fast_pp(root: Path) -> SimpleNamespace:
		return SimpleNamespace(agent_dir=root / '\ua616', code_repos=(), evidence_dir=root / '\ua616/KB/Evidence', fs_version=2, grounding_cache_json=root / '\ua616/data/grounding-cache.json', has_overlay=False, journal_dir=root / '\ua66e', kb_dir=root / '\ua616/KB', root=root, turns_dir=root / '\ua616/data/turns')
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`T73.t11()`
	# @used-by :meth:`T73.t13()`
	# @used-by :meth:`T73.t16()`
	# @used-by :meth:`T73.t2()`
	# @used-by :meth:`T73.t4()`
	# @used-by :meth:`T73.t5()`
	# @used-by :meth:`T73.t9()`
	@classmethod
	def _make_git_repo(cls, name: str, slug: str, head_oid: str) -> Path:
		repo = cls._case_dir(name)
		gdir = repo / '.git'
		(gdir / 'refs/heads').mkdir(parents=True, exist_ok=True)
		(gdir / 'refs/tags').mkdir(parents=True, exist_ok=True)
		(gdir / 'HEAD').write_text('ref: refs/heads/main\n', encoding='utf-8')
		(gdir / 'refs/heads/main').write_text(f'{head_oid}\n', encoding='utf-8')
		(gdir / 'config').write_text(f'[remote "origin"]\n\turl = https://github.com/{slug}.git\n', encoding='utf-8')
		return repo
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`T73.t1()`
	# @used-by :meth:`T73.t14()`
	# @used-by :meth:`T73.t15()`
	# @used-by :meth:`T73.t2()`
	# @used-by :meth:`T73.t3()`
	@staticmethod
	def _write_issue_ev(root: Path, slug: str, num: int, extra: dict | None=None) -> Path:
		ev_dir = root / '\ua616/KB/Evidence/GitHub' / slug.replace('/', '__')
		ev_dir.mkdir(parents=True, exist_ok=True)
		rec = {'body': '# Problem\n\nUntouched repo issue.\n', 'html_url': f'https://github.com/{slug}/issues/{num}', 'issue_number': num, 'number': num, 'repo': slug, 'state': 'open', 'title': f'Issue {num}', **(extra or {})}
		p = ev_dir / f'issue-{num}.json'
		p.write_text(json.dumps(rec), encoding='utf-8')
		return p
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`T73.t4()`
	@staticmethod
	def _write_loose_tag_obj(repo: Path, target_oid: str) -> str:
		body = f'object {target_oid}\ntype commit\ntag 1.2.3\ntagger Dev <d@example.com> 1 +0000\n\nRelease\n'.encode('utf-8')
		raw = f'tag {len(body)}\x00'.encode('ascii') + body
		oid = hashlib.sha1(raw).hexdigest()
		obj_p = repo / '.git/objects' / oid[:2] / oid[2:]
		obj_p.parent.mkdir(parents=True, exist_ok=True)
		obj_p.write_bytes(zlib.compress(raw))
		return oid