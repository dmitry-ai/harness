# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-29
# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
# https://github.com/dmitry-ai/harness/issues/1208
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Issue.ReadCache import ReadCache
from Df.Harness.Issue.TurnProvenanceRepository import TurnProvenanceRepository
dfh_extract_issue_urls = lambda s: [t for t in s.split() if t.startswith('https://')]
from agent_tools import path_registry
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import atexit
import importlib
import json
import shutil
import tempfile
import unittest
# 2026-12-29
# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
# https://github.com/dmitry-ai/harness/issues/1208
class T123(unittest.TestCase):
	_SLUG = 'dmitry-ai/harness'
	_TMP = Path(tempfile.mkdtemp(prefix='df_t123_')).resolve()
	_WS_ROOT = _TMP / 'client'
	_EXT_REPO = _TMP / 'ext_harness'
	_WARM = (*(importlib.import_module(m) for m in ('Df.Harness.Arch.RegressionGenealogySpecification', 'Df.Harness.Gate.RepoLinkResolver', 'Df.Harness.Issue.Linter', 'Df.Harness.Issue.RepoLocator', 'Df.Harness.Meta.TimestampFormatter', 'Df.Harness.lib.issue_turn')), path_registry)
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		u101, u102, u103 = (self._URLS[n] for n in (101, 102, 103))
		ti = {u: {'actions': ['create', 'close'], 'number': n, 'repo': self._SLUG, 'state': 'closed', 'url': u} for n, u in ((101, u101), (102, u102), (103, u103))}
		p_fn = lambda _s, n, **_k: 100 if 101 == n else None
		prov = TurnProvenanceRepository(EvidenceWorkspace(), self._WS_ROOT, [], self._fake_cache({u101: {'a.py'}, u102: {'b.py'}, u103: {'c.py'}}))
		with self._temp_ws():
			self.assertEqual([], prov.unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u101, u102, u103}, ti, {self._WS_ROOT}, p_fn))
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		u101, u102, u201 = (self._URLS[n] for n in (101, 102, 201))
		ti = {u: {'actions': ['create', 'close'], 'number': n, 'repo': self._SLUG, 'state': 'closed', 'url': u} for n, u in ((101, u101), (102, u102), (201, u201))}
		p_fn = lambda _s, n, **_k: 100 if 101 == n else (200 if 201 == n else None)
		prov = TurnProvenanceRepository(EvidenceWorkspace(), self._WS_ROOT, [], self._fake_cache({u101: {'a.py'}, u102: {'b.py'}, u201: {'f.py'}}))
		with self._temp_ws():
			self.assertEqual([u102], prov.unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u101, u102}, {u101: ti[u101], u102: ti[u102]}, {self._WS_ROOT, self._EXT_REPO}, p_fn))
			self.assertEqual([u102], prov.unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u101, u102}, {u101: ti[u101], u102: ti[u102]}, {self._WS_ROOT}, p_fn, impl_m_roots=('M-1', 'M-2')))
			self.assertEqual([u102], prov.unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u201, u102}, {u201: ti[u201], u102: ti[u102]}, {self._WS_ROOT}, p_fn))
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		u101, u102, u104, u105 = (self._URLS[n] for n in (101, 102, 104, 105))
		ti = {u: {'actions': ['create', 'close'] if n in (101, 102) else ['create'], 'number': n, 'repo': self._SLUG, 'state': 'closed' if n in (101, 102) else 'open', 'url': u} for n, u in ((101, u101), (102, u102), (104, u104), (105, u105))}
		p_fn = lambda _s, n, **_k: 100 if n in (101, 104) else None
		prov = TurnProvenanceRepository(EvidenceWorkspace(), self._WS_ROOT, [], self._fake_cache({u101: {'a.py'}, u102: {'b.py'}, u104: {'d.py'}, u105: {'e.py'}}))
		with self._temp_ws():
			self.assertEqual([u102], prov.unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u101, u102}, {u101: ti[u101], u102: ti[u102], u104: ti[u104]}, {self._WS_ROOT}, p_fn))
			self.assertEqual([u105], prov.unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u101, u105}, {u101: ti[u101], u105: ti[u105]}, {self._WS_ROOT}, p_fn))
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		u101, u102, u105 = (self._URLS[n] for n in (101, 102, 105))
		u102_mix = u102.replace('dmitry-ai', 'Dmitry-AI')
		u105_mix = u105.replace('dmitry-ai', 'Dmitry-AI')
		ti = {u101: {'actions': ['create', 'close'], 'number': 101, 'repo': self._SLUG, 'state': 'closed', 'url': u101}, u102: {'actions': ['create', 'close'], 'number': 102, 'repo': self._SLUG, 'state': 'closed', 'url': u102}, u105: {'actions': ['create'], 'number': 105, 'repo': self._SLUG, 'state': 'open', 'url': u105}}
		p_fn = lambda _s, n, **_k: 100 if 101 == n else None
		prov = TurnProvenanceRepository(EvidenceWorkspace(), self._WS_ROOT, [], self._fake_cache({u101: {'a.py'}, u102: {'b.py'}, u105: {'e.py'}}))
		with self._temp_ws():
			self.assertEqual([], prov.unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u101, u102_mix}, {u101: ti[u101], u102: ti[u102]}, {self._WS_ROOT}, p_fn))
			self.assertEqual([u102, u105_mix], prov.unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u101, u102, u105_mix}, ti, {self._WS_ROOT}, p_fn))
	# 2026-12-29
	# "Fix ReadCache.files_for_issue fallback beyond 100 commits":
	# https://github.com/dmitry-ai/harness/issues/1212
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		u_old = f'https://github.com/{self._SLUG}/issues/1068'
		full100 = ''.join((f"\x1e{i:040x}\x1fhttps://github.com/{self._SLUG}/issues/{2000 + i}\x1fM\tscripts/f{i}.py\n" for i in range(100)))
		grep_out = f"\x1e{'a' * 40}\x1f{u_old}\x1fM\tscripts/old.py\n".encode('utf-8')
		short_log = f"\x1e{'b' * 40}\x1fhttps://github.com/{self._SLUG}/issues/2001\x1fM\ta.py\n"
		rc, rc2 = (ReadCache(), ReadCache())
		with patch.object(ImmutableGitReadCache, 'read_head_oid', return_value='1' * 40), patch.object(ImmutableGitReadCache, 'read_text', return_value=full100), patch.object(ReadCache, '_ReadCache__git_read', return_value=SimpleNamespace(returncode=0, stdout=grep_out)) as mock_git:
			self.assertEqual({'scripts/old.py'}, rc.files_for_issue(self._EXT_REPO, u_old, dfh_extract_issue_urls))
			self.assertEqual(1, mock_git.call_count)
			self.assertIn(f'--grep={u_old}', mock_git.call_args.args[1])
		with patch.object(ImmutableGitReadCache, 'read_head_oid', return_value='2' * 40), patch.object(ImmutableGitReadCache, 'read_text', return_value=short_log), patch.object(ReadCache, '_ReadCache__git_read') as mock_git2:
			self.assertEqual(set(), rc2.files_for_issue(self._EXT_REPO, u_old, dfh_extract_issue_urls))
			self.assertEqual(0, mock_git2.call_count)
	# 2026-12-30
	# "Treat nested vendor repositories as external in dfh_is_external_standalone_defects":
	# https://github.com/dmitry-ai/harness/issues/1389
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		u102, u103, u105 = (self._URLS[n] for n in (102, 103, 105))
		vendor_repo, sub_repo = (self._WS_ROOT / 'site/vendor/dmitry-ai/harness', self._WS_ROOT / 'site/sub')
		ti = {u: {'actions': ['create', 'close'] if 105 != n else ['create'], 'number': n, 'repo': self._SLUG, 'state': 'closed' if 105 != n else 'open', 'url': u} for n, u in ((102, u102), (103, u103), (105, u105))}
		p_fn = lambda _s, _n, **_k: None
		prov = TurnProvenanceRepository(EvidenceWorkspace(), self._WS_ROOT, [], self._fake_cache({u102: {'a.php'}, u103: {'a.php'}, u105: {'b.php'}}))
		with self._temp_ws():
			self.assertEqual([], prov.unparented_multi_commit_urls(vendor_repo, self._SLUG, {u102, u103}, {u102: ti[u102], u103: ti[u103]}, {self._WS_ROOT, self._WS_ROOT / 'site'}, p_fn))
			self.assertEqual([u102, u103], prov.unparented_multi_commit_urls(vendor_repo, self._SLUG, {u102, u103}, {u102: ti[u102], u103: ti[u103]}, {self._WS_ROOT, self._WS_ROOT / 'site'}, p_fn, impl_m_roots=('M-1', 'M-2')))
			self.assertEqual([u102, u105], prov.unparented_multi_commit_urls(vendor_repo, self._SLUG, {u102, u105}, {u102: ti[u102], u105: ti[u105]}, {self._WS_ROOT, self._WS_ROOT / 'site'}, p_fn))
			self.assertEqual([u102, u103], prov.unparented_multi_commit_urls(sub_repo, self._SLUG, {u102, u103}, {u102: ti[u102], u103: ti[u103]}, {self._WS_ROOT, self._WS_ROOT / 'site'}, p_fn))
			self.assertEqual([u102, u103], prov.unparented_multi_commit_urls(vendor_repo, self._SLUG, {u102, u103}, {u102: ti[u102], u103: ti[u103]}, {self._WS_ROOT, vendor_repo}, p_fn))
	# 2026-12-30
	# "Allow distinct pushed semver release batches in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1390
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		u102, u103, u105 = (self._URLS[n] for n in (102, 103, 105))
		rc = ReadCache()
		with patch.object(ImmutableGitReadCache, 'read_text', return_value='11.7.2\n2026-12-30\n') as m_rt:
			self.assertEqual(('11.7.2', '2026-12-30'), rc.tags_for_commit(self._EXT_REPO, 'a' * 40))
			self.assertEqual(('11.7.2', '2026-12-30'), rc.tags_for_commit(self._EXT_REPO, 'a' * 40))
			self.assertEqual(1, m_rt.call_count)
		ti = {u: {'actions': ['create', 'close'] if 105 != n else ['create'], 'number': n, 'repo': self._SLUG, 'state': 'closed' if 105 != n else 'open', 'url': u} for n, u in ((102, u102), (103, u103), (105, u105))}
		shas = {u102: 'a' * 40, u103: 'b' * 40, u105: 'c' * 40}
		mk = lambda tmap, up=True: TurnProvenanceRepository(EvidenceWorkspace(), self._WS_ROOT, [], SimpleNamespace(files_for_issue=lambda *_a: {'same.php'}, find_commit_for_issue=lambda _r, u, _f: shas.get(u, ''), is_commit_on_upstream=lambda _r, _s: up, staged_paths=lambda _r: set(), tags_for_commit=lambda _r, s: tmap.get(s, ())))
		p_fn = lambda _s, _n, **_k: None
		with self._temp_ws():
			self.assertEqual([], mk({'a' * 40: ('11.7.2',), 'b' * 40: ('11.7.3',)}).unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u102, u103}, {u102: ti[u102], u103: ti[u103]}, {self._WS_ROOT, self._EXT_REPO}, p_fn))
			self.assertEqual([u102, u103], mk({'a' * 40: ('11.7.2',), 'b' * 40: ('11.7.3',)}).unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u102, u103}, {u102: ti[u102], u103: ti[u103]}, {self._WS_ROOT, self._EXT_REPO}, p_fn, impl_m_roots=('M-1', 'M-2')))
			self.assertEqual([u102, u103], mk({'a' * 40: ('2026-12-30',), 'b' * 40: ('11.7.3',)}).unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u102, u103}, {u102: ti[u102], u103: ti[u103]}, {self._WS_ROOT, self._EXT_REPO}, p_fn))
			self.assertEqual([u102, u103], mk({'a' * 40: ('11.7.2',), 'b' * 40: ('11.7.2',)}).unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u102, u103}, {u102: ti[u102], u103: ti[u103]}, {self._WS_ROOT, self._EXT_REPO}, p_fn))
			self.assertEqual([u102, u103], mk({'a' * 40: ('11.7.2',), 'b' * 40: ('11.7.3',)}, up=False).unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u102, u103}, {u102: ti[u102], u103: ti[u103]}, {self._WS_ROOT, self._EXT_REPO}, p_fn))
			self.assertEqual([u102, u105], mk({'a' * 40: ('11.7.2',), 'c' * 40: ('11.7.4',)}).unparented_multi_commit_urls(self._EXT_REPO, self._SLUG, {u102, u105}, {u102: ti[u102], u105: ti[u105]}, {self._WS_ROOT, self._EXT_REPO}, p_fn))
	# 2026-12-30
	# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
	# https://github.com/dmitry-ai/harness/issues/1408
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		u101 = self._URLS[101]
		cur_ev = {'created_at': '2026-12-28T03:05:00Z', 'number': 106, 'state': 'open', 'title': 'Fix post-epic bug'}
		git_r = self._TMP / 't8_git'
		(git_r / '.git').mkdir(parents=True, exist_ok=True)
		rc = ReadCache()
		prov = TurnProvenanceRepository(EvidenceWorkspace(), self._WS_ROOT, [], rc)
		meta = {100: {'actions': {'create', 'close'}}, 101: {'actions': {'create', 'close'}, 'parent_number': 100}}
		with self._temp_ws(), patch.object(EvidenceWorkspace, 'find_tracked_child_issues', return_value=[]), patch.object(rc, 'files_for_issue', side_effect=lambda _r, u, _f: {'a.py', 'shared.py'} if u101 == u else set()), patch.object(rc, 'commits_for_issue', side_effect=lambda _r, u, _f: ('a' * 40,) if u101 == u else ()), patch.object(rc, 'staged_paths', return_value={'b.py', 'shared.py'}):
			with patch('Df.Harness.Tdd.DiffExecutability.DiffExecutability.classify_git_range', side_effect=lambda _r, _b, h: {'file_categories': {'b.py': 'executable', 'shared.py': 'comment_only'} if not h else {'a.py': 'executable', 'shared.py': 'comment_only'}}):
				self.assertTrue(prov.is_post_closure_repair_commit(git_r, self._SLUG, 106, [100, 101], current_ev=cur_ev, turn_meta=meta))
			with patch('Df.Harness.Tdd.DiffExecutability.DiffExecutability.classify_git_range', side_effect=lambda _r, _b, h: {'file_categories': {'b.py': 'executable', 'shared.py': 'executable'} if not h else {'a.py': 'executable', 'shared.py': 'executable'}}):
				self.assertFalse(prov.is_post_closure_repair_commit(git_r, self._SLUG, 106, [100, 101], current_ev=cur_ev, turn_meta=meta))
	# 2026-12-30
	# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
	# https://github.com/dmitry-ai/harness/issues/1408
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		u101, u106 = (self._URLS[101], f'https://github.com/{self._SLUG}/issues/106')
		cur_ev = {'created_at': '2026-12-28T03:05:00Z', 'number': 106, 'state': 'open', 'title': 'Fix post-epic bug'}
		git_r = self._TMP / 't8_git'
		(git_r / '.git').mkdir(parents=True, exist_ok=True)
		rc = ReadCache()
		prov = TurnProvenanceRepository(EvidenceWorkspace(), self._WS_ROOT, [], rc)
		meta = {100: {'actions': {'create', 'close'}}, 101: {'actions': {'create', 'close'}, 'parent_number': 100}}
		multi_cats = {'a' * 40: {'a.py': 'executable', 'shared.py': 'comment_only'}, 'b' * 40: {'shared.py': 'executable'}, 'c' * 40: {'b.py': 'executable'}, '': {'shared.py': 'comment_only'}}
		with self._temp_ws(), patch.object(EvidenceWorkspace, 'find_tracked_child_issues', return_value=[]), patch.object(rc, 'files_for_issue', side_effect=lambda _r, u, _f: {'a.py', 'shared.py'} if u101 == u else ({'b.py'} if u106 == u else set())), patch.object(rc, 'staged_paths', return_value={'shared.py'}):
			with patch.object(rc, 'commits_for_issue', side_effect=lambda _r, u, _f: ('a' * 40, 'b' * 40) if u101 == u else ('c' * 40,)), patch('Df.Harness.Tdd.DiffExecutability.DiffExecutability.classify_git_range', side_effect=lambda _r, _b, h: {'file_categories': multi_cats[h]}):
				self.assertTrue(prov.is_post_closure_repair_commit(git_r, self._SLUG, 106, [100, 101], current_ev=cur_ev, turn_meta=meta))
			with patch.object(rc, 'commits_for_issue', side_effect=lambda _r, u, _f: ('a' * 40, 'b' * 40) if u101 == u else ('c' * 40,)), patch('Df.Harness.Tdd.DiffExecutability.DiffExecutability.classify_git_range', side_effect=lambda _r, _b, h: {'file_categories': {'shared.py': 'executable'} if not h else multi_cats[h]}):
				self.assertFalse(prov.is_post_closure_repair_commit(git_r, self._SLUG, 106, [100, 101], current_ev=cur_ev, turn_meta=meta))
		log_txt = f"\x1e{'a' * 40}\x1f{u101}\x1fM\ta.py\n\x1e{'b' * 40}\x1f{u101}\x1fM\tshared.py\n"
		with patch.object(ImmutableGitReadCache, 'read_head_oid', return_value='3' * 40), patch.object(ImmutableGitReadCache, 'read_text', return_value=log_txt):
			self.assertEqual(('a' * 40, 'b' * 40), ReadCache().commits_for_issue(git_r, u101, dfh_extract_issue_urls))
	# 2026-12-30
	# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
	# https://github.com/dmitry-ai/harness/issues/1408
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		u_hit = f'https://github.com/{self._SLUG}/issues/2000'
		u_old = f'https://github.com/{self._SLUG}/issues/1068'
		full100 = ''.join((f"\x1e{i:040x}\x1fhttps://github.com/{self._SLUG}/issues/{2000 + i}\x1fM\tscripts/f{i}.py\n" for i in range(100)))
		grep_out = f"\x1e{'a' * 40}\x1f{u_old}\x1fM\tscripts/old.py\n".encode('utf-8')
		rc = ReadCache()
		with patch.object(ImmutableGitReadCache, 'read_head_oid', return_value='4' * 40), patch.object(ImmutableGitReadCache, 'read_text', return_value=full100), patch('Df.Harness.Issue.ReadCache.subprocess.run', return_value=SimpleNamespace(returncode=0, stdout=grep_out)) as m_git:
			self.assertEqual((f'{0:040x}',), rc.commits_for_issue(self._EXT_REPO, u_hit, dfh_extract_issue_urls))
			self.assertEqual(f'{0:040x}', rc.find_commit_for_issue(self._EXT_REPO, u_hit, dfh_extract_issue_urls))
			self.assertEqual(0, m_git.call_count)
			self.assertEqual({'scripts/old.py'}, rc.files_for_issue(self._EXT_REPO, u_old, dfh_extract_issue_urls))
			self.assertEqual(('a' * 40,), rc.commits_for_issue(self._EXT_REPO, u_old, dfh_extract_issue_urls))
			self.assertEqual(1, m_git.call_count)
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by :meth:`T123.t1()`
	# @used-by :meth:`T123.t2()`
	# @used-by :meth:`T123.t3()`
	# @used-by :meth:`T123.t4()`
	# @used-by :meth:`T123.t6()`
	@staticmethod
	def _fake_cache(files_map: dict[str, set[str]]) -> SimpleNamespace:
		return SimpleNamespace(files_for_issue=lambda _r, u, _fn: set(files_map.get(u, ())), staged_paths=lambda _r: set())
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by :meth:`T123._temp_ws()`
	@staticmethod
	def _fast_pp(rt: Path, **_kw) -> SimpleNamespace:
		p = Path(rt)
		return SimpleNamespace(_direct_similar_projects=(), agent_dir=p / 'ꘖ', auxiliary_repos={}, code_repos=(), data_dir=p / 'ꘖ/data', evidence_dir=p / 'ꘖ/KB/Evidence', fs_version=2, has_overlay=False, root=p, turns_dir=p / 'ꘖ/data/turns')
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by tests/121–140/123.py
	@classmethod
	def _seed_fixture(cls) -> dict[int, str]:
		cls._WS_ROOT.mkdir(parents=True, exist_ok=True)
		cls._EXT_REPO.mkdir(parents=True, exist_ok=True)
		return {
			100: cls._seed_issue(100, {'closed_at': '2026-12-28T03:00:00Z', 'created_at': '2026-12-28T01:00:00Z', 'state': 'closed', 'title': 'Epic parent'}),
			101: cls._seed_issue(101, {'closed_at': '2026-12-28T02:50:00Z', 'created_at': '2026-12-28T01:05:00Z', 'parent_number': 100, 'state': 'closed', 'title': 'Epic child'}),
			102: cls._seed_issue(102, {'closed_at': '2026-12-28T02:00:00Z', 'created_at': '2026-12-28T01:10:00Z', 'state': 'closed', 'title': 'Document concurrent external rule'}),
			103: cls._seed_issue(103, {'closed_at': '2026-12-28T02:10:00Z', 'created_at': '2026-12-28T01:15:00Z', 'state': 'closed', 'title': 'Fix concurrent external bug'}),
			104: cls._seed_issue(104, {'closed_at': None, 'created_at': '2026-12-28T01:20:00Z', 'parent_number': 100, 'state': 'open', 'title': 'Open epic child'}),
			105: cls._seed_issue(105, {'closed_at': None, 'created_at': '2026-12-28T01:25:00Z', 'state': 'open', 'title': 'Open standalone bug'}),
			200: cls._seed_issue(200, {'closed_at': None, 'created_at': '2026-12-28T01:00:00Z', 'state': 'open', 'title': 'Open epic parent'}),
			201: cls._seed_issue(201, {'closed_at': '2026-12-28T02:00:00Z', 'created_at': '2026-12-28T01:05:00Z', 'parent_number': 200, 'state': 'closed', 'title': 'Closed child of open epic'}),
		}
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by :meth:`T123._seed_fixture()`
	@classmethod
	def _seed_issue(cls, num: int, spec: dict) -> str:
		url = f'https://github.com/{cls._SLUG}/issues/{num}'
		ev_dir = cls._WS_ROOT / 'ꘖ/KB/Evidence/GitHub' / cls._SLUG.replace('/', '__')
		ev_dir.mkdir(parents=True, exist_ok=True)
		pnum = spec.get('parent_number')
		body = f'Parent: [Issue #{pnum}](https://github.com/{cls._SLUG}/issues/{pnum})\n' if None is not pnum else 'Standalone external issue\n'
		rec = {'body': body, 'closed_at': spec.get('closed_at'), 'created_at': spec['created_at'], 'number': num, 'parent_number': pnum, 'repo': cls._SLUG, 'state': spec['state'], 'title': spec['title'], 'url': url}
		(ev_dir / f'issue-{num}.json').write_text(json.dumps(rec), encoding='utf-8')
		return url
	# 2026-12-29
	# "Exempt external closed standalone repairs alongside closed epics in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1208
	# @used-by :meth:`T123.t1()`
	# @used-by :meth:`T123.t2()`
	# @used-by :meth:`T123.t3()`
	# @used-by :meth:`T123.t4()`
	# @used-by :meth:`T123.t6()`
	# @used-by :meth:`T123.t7()`
	# @used-by :meth:`T123.t8()`
	# @used-by :meth:`T123.t9()`
	@classmethod
	@contextmanager
	def _temp_ws(cls):
		with patch('agent_tools.path_registry.project_paths', side_effect=cls._fast_pp), patch('agent_tools.path_registry.store_path', side_effect=lambda _k: cls._WS_ROOT / '_store'), patch('agent_tools.path_registry.store_value', return_value=''), patch('agent_tools.path_registry.workspace_override', return_value=None), patch.object(EvidenceWorkspace, 'find_local_code_repo', return_value=cls._EXT_REPO):
			yield cls._WS_ROOT
T123._URLS = T123._seed_fixture()