# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
from collections.abc import Sequence
from pathlib import Path
# 2026-12-24 "Memoize immutable commit-addressed Git reads in ImmutableGitReadCache": https://github.com/dmitry-ai/harness/issues/908
from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
from Df.Core.lib.array.other.unique_fast import dfa_unique_fast
from Df.Core.lib.fs import df_path_suffix
import os
import subprocess
_LOG_MAX_COUNT = 100
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class ReadCache:
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.verify()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.check_commit_requires_parent()`
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__init__()`
	# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__init__()`
	# @used-by tests/121–140/123.py::T123::t10
	# @used-by tests/121–140/123.py::T123::t5
	# @used-by tests/121–140/123.py::T123::t7
	# @used-by tests/121–140/123.py::T123::t8
	# @used-by tests/121–140/123.py::T123::t9
	# @used-by tests/21–40/29.py::T29::t1
	# @used-by tests/21–40/29.py::T29::t12
	# @used-by tests/21–40/29.py::T29::t5
	def __init__(self) -> None:
		self.__diff_cache: dict[tuple[Path, str, tuple[str, ...]], dict[str, set[str]]] = {}
		# 2026-12-30
		# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
		# https://github.com/dmitry-ai/harness/issues/1408
		self.__grep_cache: dict[tuple[Path, str, str], tuple[tuple[str, ...], set[str]]] = {}
		# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
		# 2026-12-30
		# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
		# https://github.com/dmitry-ai/harness/issues/1408
		self.__log_cache: dict[tuple[Path, str], tuple[dict[str, list[str]], dict[str, list[str]], dict[str, set[str]], dict[str, list[str]], bool]] = {}
		self.__status_cache: dict[tuple[Path, str], list[tuple[str, str, str]]] = {}
		# 2026-12-30
		# "Allow distinct pushed semver release batches in TurnProvenanceRepository":
		# https://github.com/dmitry-ai/harness/issues/1390
		self.__tag_cache: dict[tuple[Path, str], tuple[str, ...]] = {}
		# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
		self.__upstream_ancestor_cache: dict[tuple[Path, str, str], bool] = {}
		self.__upstream_cache: dict[tuple[Path, str], tuple[bool, int]] = {}
	# 2026-12-30
	# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
	# https://github.com/dmitry-ai/harness/issues/1408
	# @used-by :meth:`ReadCache.commits_for_issue()`
	# @used-by :meth:`ReadCache.files_for_issue()`
	def __cached_grep_issue(self, repo: Path, issue_url: str, extract_urls_fn) -> tuple[tuple[str, ...], set[str]]:
		key = (*self.__key(repo), issue_url)
		cached = self.__grep_cache.get(key)
		if None is cached:
			cached = self.__grep_issue_log(key[0], issue_url, extract_urls_fn)
			self.__grep_cache[key] = cached
		return cached
	# @used-by :meth:`ReadCache.dirty_paths()`
	# @used-by :meth:`ReadCache.dirty_referencing_issue()`
	def __dirty_entries(self, repo: Path) -> list[tuple[str, str]]:
		# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
		return [(code, rel_path) for code, rel_path, _ in self.__status_records(repo)]
	# @used-by :meth:`ReadCache.__cached_grep_issue()`
	# @used-by :meth:`ReadCache.__load_log()`
	# @used-by :meth:`ReadCache.__status_records()`
	# @used-by :meth:`ReadCache.__tracked_diff_urls()`
	# @used-by :meth:`ReadCache.is_commit_on_upstream()`
	# @used-by :meth:`ReadCache.upstream_unpushed()`
	def __key(self, repo: Path) -> tuple[Path, str]:
		resolved = Path(repo).resolve()
		return (resolved, self.__read_head_oid(resolved))
	# 2026-12-24 "Memoize immutable commit-addressed Git reads in ImmutableGitReadCache": https://github.com/dmitry-ai/harness/issues/908
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`ReadCache.commits_for_issue()`
	# @used-by :meth:`ReadCache.file_commit_url_history()`
	# @used-by :meth:`ReadCache.files_for_issue()`
	# @used-by :meth:`ReadCache.latest_commit_urls_for_files()`
	def __load_log(self, repo: Path, extract_urls_fn) -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, set[str]], dict[str, list[str]], bool]:
		key = self.__key(repo)
		cached = self.__log_cache.get(key)
		if None is cached:
			raw = ImmutableGitReadCache.read_text(key[0], ('-c', 'core.quotepath=false', 'log', f'-n{_LOG_MAX_COUNT}', '--format=%x1e%H%x1f%B%x1f', '--name-status'), timeout=60) or ''
			issue_to_shas, file_to_urls, issue_to_files, file_to_hist, count = self.__parse_log_index(raw, extract_urls_fn)
			cached = (issue_to_shas, file_to_urls, issue_to_files, file_to_hist, _LOG_MAX_COUNT > count)
			self.__log_cache[key] = cached
		return cached
	# @used-by :meth:`ReadCache.__tracked_diff_urls()`
	def __parse_diff_changed_urls(self, diff_text: str, extract_urls_fn) -> dict[str, set[str]]:
		changed: dict[str, set[str]] = {}
		cur_path, prev_minus = ('', '')
		for line in (diff_text or '').splitlines():
			if line.startswith('--- '):
				prev_minus = self.__extract_diff_header_path(line)
			elif line.startswith('+++ '):
				plus_path = self.__extract_diff_header_path(line)
				cur_path = plus_path if plus_path else prev_minus
			elif cur_path and line.startswith(('+', '-')):
				urls = extract_urls_fn(line[1:])
				if urls:
					changed.setdefault(cur_path, set()).update(urls)
		return changed
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`ReadCache.__dirty_entries()`
	# @used-by :meth:`ReadCache.staged_paths()`
	def __status_records(self, repo: Path) -> list[tuple[str, str, str]]:
		key = self.__key(repo)
		cached = self.__status_cache.get(key)
		if None is cached:
			proc = self.__git_read(key[0], ['status', '--porcelain', '-z'])
			raw = proc.stdout.decode('utf-8', errors='replace') if 0 == proc.returncode else ''
			cached = self.__parse_porcelain_z_records(raw)
			self.__status_cache[key] = cached
		return cached
	# @used-by :meth:`ReadCache.dirty_referencing_issue()`
	def __tracked_diff_urls(self, resolved: Path, tracked_rels: list[str], extract_urls_fn) -> dict[str, set[str]]:
		if not tracked_rels:
			r: dict[str, set[str]] = {}
		else:
			repo_key, head_oid = self.__key(resolved)
			dkey = (repo_key, head_oid, tuple(tracked_rels))
			cached = self.__diff_cache.get(dkey)
			if None is cached:
				proc = self.__git_read(repo_key, ['-c', 'core.quotepath=false', 'diff', '--unified=0', '--no-prefix', 'HEAD', '--', *tracked_rels])
				if 0 == proc.returncode:
					cached = self.__parse_diff_changed_urls(proc.stdout.decode('utf-8', errors='replace'), extract_urls_fn)
				else:
					cached = {rel: self.__file_urls(repo_key / rel, extract_urls_fn) for rel in tracked_rels if (repo_key / rel).is_file()}
				self.__diff_cache[dkey] = cached
			r = cached
		return r
	# 2026-12-30
	# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
	# https://github.com/dmitry-ai/harness/issues/1408
	# @used-by :meth:`ReadCache.find_commit_for_issue()`
	# @used-by tests/121–140/123.py::T123::t10
	# @used-by tests/121–140/123.py::T123::t9
	def commits_for_issue(self, repo: Path, issue_url: str, extract_urls_fn) -> tuple[str, ...]:
		issue_to_shas, _, _, _, complete = self.__load_log(repo, extract_urls_fn)
		found = tuple(issue_to_shas.get(issue_url) or ())
		if (not found) and (not complete):
			found = self.__cached_grep_issue(repo, issue_url, extract_urls_fn)[0]
		return found
	# @used-by :meth:`ReadCache.has_dirty_for_paths()`
	# @used-by tests/21–40/29.py::T29::t1
	def dirty_paths(self, repo: Path) -> list[str]:
		return [rel_path for _, rel_path in self.__dirty_entries(repo)]
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__ensure_clean()`
	def dirty_referencing_issue(self, repo: Path, issue_url: str, suffixes: frozenset[str], extract_urls_fn) -> list[str]:
		resolved = Path(repo).resolve()
		entries = self.__dirty_entries(resolved)
		tracked_rels = [rel for code, rel in entries if '??' != code and df_path_suffix(rel) in suffixes]
		untracked_rels = [rel for code, rel in entries if '??' == code]
		diff_map = self.__tracked_diff_urls(resolved, tracked_rels, extract_urls_fn)
		hits = [rel for rel in tracked_rels if issue_url in diff_map.get(rel, ())]
		for rel in untracked_rels:
			for u_rel, u_path in self.__iter_untracked_files(resolved, rel, suffixes):
				if issue_url in self.__file_urls(u_path, extract_urls_fn):
					hits.append(u_rel)
		return hits
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by tests/21–40/29.py::T29::t1
	# @used-by tests/21–40/29.py::T29::t12
	def file_commit_url_history(self, repo: Path, rel_paths: str | Sequence[str], extract_urls_fn) -> list[str]:
		paths = (rel_paths,) if isinstance(rel_paths, str) else rel_paths
		_, _, _, file_to_hist, _ = self.__load_log(repo, extract_urls_fn)
		return dfa_unique_fast([u for rel in paths for u in file_to_hist.get(rel.replace('\\', '/').removeprefix('./'), ())])
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by tests/121–140/123.py::T123::t10
	# @used-by tests/121–140/123.py::T123::t5
	# @used-by tests/21–40/29.py::T29::t1
	# @used-by tests/21–40/29.py::T29::t12
	def files_for_issue(self, repo: Path, issue_url: str, extract_urls_fn) -> set[str]:
		_, _, issue_to_files, _, complete = self.__load_log(repo, extract_urls_fn)
		# 2026-12-29
		# "Fix ReadCache.files_for_issue fallback beyond 100 commits":
		# https://github.com/dmitry-ai/harness/issues/1212
		r = set(issue_to_files.get(issue_url) or ())
		if (not r) and (not complete):
			# 2026-12-30
			# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
			# https://github.com/dmitry-ai/harness/issues/1408
			r = set(self.__cached_grep_issue(repo, issue_url, extract_urls_fn)[1])
		return r
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.verify()`
	# @used-by tests/121–140/123.py::T123::t10
	def find_commit_for_issue(self, repo: Path, issue_url: str, extract_urls_fn) -> str:
		# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
		# 2026-12-30
		# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
		# https://github.com/dmitry-ai/harness/issues/1408
		shas = self.commits_for_issue(repo, issue_url, extract_urls_fn)
		return shas[0] if shas else ''
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__check_repo_commits_and_files()`
	def has_dirty_for_paths(self, repo: Path, rel_paths: list[str]) -> bool:
		dirty = self.dirty_paths(repo)
		norms = [p.replace('\\', '/').lstrip('./') for p in rel_paths]
		return any((d == n or (d.endswith('/') and n.startswith(d)) for d in dirty for n in norms))
	# 2026-12-01 "Implement ParentChildCommitSpecification for pre-commit blocking and post-push closure reconciliation": https://github.com/dmitry-ai/harness/issues/499
	# @used-by :meth:`Df.Harness.Git.IssueCloseVerifier.IssueCloseVerifier.__verify_parent_children()`
	# @used-by :meth:`ReadCache.verify_commit_pushed()`
	def is_commit_on_upstream(self, repo: Path, commit_sha: str) -> bool:
		sha = str(commit_sha or '').strip()
		key = (*self.__key(repo), sha)
		cached = self.__upstream_ancestor_cache.get(key)
		if None is cached:
			has_upstream, _ = self.upstream_unpushed(repo)
			if (not has_upstream) or (not sha):
				cached = False
			else:
				cached = 0 == self.__git_read(key[0], ['merge-base', '--is-ancestor', sha, '@{u}']).returncode
			self.__upstream_ancestor_cache[key] = cached
		return cached
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.__inspect_latest_commits()`
	# @used-by tests/21–40/29.py::T29::t1
	def latest_commit_urls_for_files(self, repo: Path, rel_paths: list[str], extract_urls_fn) -> list[str]:
		# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
		_, file_to_urls, _, _, complete = self.__load_log(repo, extract_urls_fn)
		found: list[str] = []
		resolved = Path(repo).resolve()
		for rel in rel_paths:
			norm = rel.replace('\\', '/')
			urls = file_to_urls.get(norm)
			if None is urls and (not complete):
				proc = self.__git_read(resolved, ['log', '-n', '1', '--format=%B', '--', f':(literal){rel}'])
				urls = extract_urls_fn(proc.stdout.decode('utf-8', errors='replace')) if 0 == proc.returncode else []
			for cu in urls or ():
				if cu not in found:
					found.append(cu)
		return found
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by tests/21–40/29.py::T29::t1
	def staged_paths(self, repo: Path) -> set[str]:
		return {p for code, rel_path, orig_path in self.__status_records(repo) if code and code[0] not in (' ', '?', '!') for p in (rel_path, orig_path) if p}
	# 2026-12-30
	# "Allow distinct pushed semver release batches in TurnProvenanceRepository":
	# https://github.com/dmitry-ai/harness/issues/1390
	# @used-by tests/121–140/123.py::T123::t7
	def tags_for_commit(self, repo: Path, commit_sha: str) -> tuple[str, ...]:
		sha = str(commit_sha or '').strip()
		if not sha:
			r: tuple[str, ...] = ()
		else:
			key = (Path(repo).resolve(), sha)
			cached = self.__tag_cache.get(key)
			if None is cached:
				raw = ImmutableGitReadCache.read_text(key[0], ('tag', '--points-at', sha), timeout=30) or ''
				cached = tuple((t.strip() for t in raw.splitlines() if t.strip()))
				self.__tag_cache[key] = cached
			r = cached
		return r
	# @used-by :meth:`ReadCache.is_commit_on_upstream()`
	# @used-by :meth:`ReadCache.verify_commit_pushed()`
	def upstream_unpushed(self, repo: Path) -> tuple[bool, int]:
		key = self.__key(repo)
		cached = self.__upstream_cache.get(key)
		if None is cached:
			up_proc = self.__git_read(key[0], ['rev-parse', '--abbrev-ref', '--symbolic-full-name', '@{u}'])
			if 0 != up_proc.returncode:
				cached = (False, 0)
			else:
				cnt_proc = self.__git_read(key[0], ['rev-list', '--count', '@{u}..HEAD'])
				raw_cnt = cnt_proc.stdout.decode('utf-8', errors='replace').strip() if 0 == cnt_proc.returncode else '0'
				cached = (True, int(raw_cnt) if raw_cnt.isdigit() else 0)
			self.__upstream_cache[key] = cached
		return cached
	# 2026-12-16 "ReadCache.verify_commit_pushed false-positives when parallel session adds local commit ahead of origin/main": https://github.com/dmitry-ai/harness/issues/758
	# @used-by unused
	def verify_commit_pushed(self, repo: Path, commit_sha: str, issue_url: str) -> bool:
		has_upstream, unpushed = self.upstream_unpushed(repo)
		if has_upstream and 0 < unpushed and (not (commit_sha and self.is_commit_on_upstream(repo, commit_sha))):
			raise ValueError(f'EXEC-5 violation: commit {commit_sha[:12]} referencing {issue_url} in {Path(repo).resolve()} has not been pushed to upstream (run git push before df_github_issue.py close)')
		return True
	# @used-by :meth:`ReadCache.__parse_diff_changed_urls()`
	@staticmethod
	def __extract_diff_header_path(line: str) -> str:
		raw = line[4:].split('\t', 1)[0].strip().replace('\\', '/')
		return '' if '/dev/null' == raw else raw
	# @used-by :meth:`ReadCache.__tracked_diff_urls()`
	# @used-by :meth:`ReadCache.dirty_referencing_issue()`
	@staticmethod
	def __file_urls(fpath: Path, extract_urls_fn) -> set[str]:
		try:
			r = set(extract_urls_fn(fpath.read_text(encoding='utf-8', errors='replace')))
		except OSError:
			r = set()
		return r
	# @used-by :meth:`ReadCache.__grep_issue_log()`
	# @used-by :meth:`ReadCache.__status_records()`
	# @used-by :meth:`ReadCache.__tracked_diff_urls()`
	# @used-by :meth:`ReadCache.is_commit_on_upstream()`
	# @used-by :meth:`ReadCache.latest_commit_urls_for_files()`
	# @used-by :meth:`ReadCache.upstream_unpushed()`
	@staticmethod
	def __git_read(repo: Path, args: list[str]) -> subprocess.CompletedProcess:
		env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
		return subprocess.run(['git', '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, env=env, check=False, timeout=60, creationflags=_NO_WINDOW)
	# 2026-12-29
	# "Fix ReadCache.files_for_issue fallback beyond 100 commits":
	# https://github.com/dmitry-ai/harness/issues/1212
	# 2026-12-30
	# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
	# https://github.com/dmitry-ai/harness/issues/1408
	# @used-by :meth:`ReadCache.__cached_grep_issue()`
	@classmethod
	def __grep_issue_log(cls, repo: Path, issue_url: str, extract_urls_fn) -> tuple[tuple[str, ...], set[str]]:
		proc = cls.__git_read(repo, ['-c', 'core.quotepath=false', 'log', f'--grep={issue_url}', '--fixed-strings', '--format=%x1e%H%x1f%B%x1f', '--name-status'])
		raw = proc.stdout.decode('utf-8', errors='replace') if 0 == proc.returncode and proc.stdout else ''
		by_shas, _, by_issue, _, _ = cls.__parse_log_index(raw, extract_urls_fn)
		return (tuple(by_shas.get(issue_url) or ()), set(by_issue.get(issue_url) or ()))
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`ReadCache.__parse_log_index()`
	@staticmethod
	def __index_log_record(sha: str, urls: list[str], files_blob: str, issue_to_shas: dict[str, list[str]], file_to_urls: dict[str, list[str]], issue_to_files: dict[str, set[str]], file_to_hist: dict[str, list[str]]) -> None:
		rels = ReadCache.__parse_log_paths(files_blob)
		for url in urls:
			# 2026-12-30
			# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
			# https://github.com/dmitry-ai/harness/issues/1408
			shas = issue_to_shas.setdefault(url, [])
			if sha and sha not in shas:
				shas.append(sha)
			issue_to_files.setdefault(url, set()).update(rels)
		for rel in rels:
			file_to_urls.setdefault(rel, urls)
			hist = file_to_hist.setdefault(rel, [])
			for url in urls:
				if url not in hist:
					hist.append(url)
	# @used-by :meth:`ReadCache.dirty_referencing_issue()`
	@staticmethod
	def __iter_untracked_files(resolved: Path, rel_path: str, suffixes: frozenset[str]) -> list[tuple[str, Path]]:
		fpath = resolved / rel_path
		if fpath.is_file():
			r = [(rel_path, fpath)] if df_path_suffix(fpath) in suffixes else []
		elif fpath.is_dir():
			r = sorted(((p.relative_to(resolved).as_posix(), p) for p in fpath.rglob('*') if p.is_file() and df_path_suffix(p) in suffixes))
		else:
			r = []
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`ReadCache.__grep_issue_log()`
	# @used-by :meth:`ReadCache.__load_log()`
	@staticmethod
	def __parse_log_index(raw_out: str, extract_urls_fn) -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, set[str]], dict[str, list[str]], int]:
		# 2026-12-30
		# "Fix TurnProvenanceRepository counting comment-only xref files in disjointness checks":
		# https://github.com/dmitry-ai/harness/issues/1408
		issue_to_shas: dict[str, list[str]] = {}
		file_to_urls: dict[str, list[str]] = {}
		issue_to_files: dict[str, set[str]] = {}
		file_to_hist: dict[str, list[str]] = {}
		rec_count = 0
		for rec in (raw_out or '').split('\x1e'):
			parts = rec.split('\x1f')
			if 3 <= len(parts):
				rec_count += 1
				ReadCache.__index_log_record(parts[0].strip(), dfa_unique_fast(extract_urls_fn(parts[1])), parts[2], issue_to_shas, file_to_urls, issue_to_files, file_to_hist)
		return (issue_to_shas, file_to_urls, issue_to_files, file_to_hist, rec_count)
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`ReadCache.__index_log_record()`
	@staticmethod
	def __parse_log_paths(files_blob: str) -> list[str]:
		return [rel for ln in files_blob.splitlines() if ln.strip() for raw_p in (ln.split('\t')[1:] if '\t' in ln else (ln,)) if (rel := raw_p.strip().replace('\\', '/'))]
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`ReadCache.__status_records()`
	# @used-by :meth:`ReadCache.parse_porcelain_z_entries()`
	@staticmethod
	def __parse_porcelain_z_records(status_out: str) -> list[tuple[str, str, str]]:
		entries = [e for e in (status_out or '').split('\x00') if e]
		parsed: list[tuple[str, str, str]] = []
		idx = 0
		while idx < len(entries):
			entry = entries[idx]
			status_code = entry[:2]
			rel_path = entry[3:].replace('\\', '/')
			orig_path = ''
			if ('R' in status_code or 'C' in status_code) and idx + 1 < len(entries):
				idx += 1
				orig_path = entries[idx].replace('\\', '/')
			if rel_path:
				parsed.append((status_code, rel_path, orig_path))
			idx += 1
		return parsed
	# 2026-12-24 "Memoize immutable commit-addressed Git reads in ImmutableGitReadCache": https://github.com/dmitry-ai/harness/issues/908
	# @used-by :meth:`ReadCache.__key()`
	@staticmethod
	def __read_head_oid(repo: Path) -> str:
		return ImmutableGitReadCache.read_head_oid(repo)
	# @used-by unused
	@staticmethod
	def __read_packed_ref(gdir: Path, ref_name: str) -> str:
		return ImmutableGitReadCache.read_packed_ref(gdir, ref_name)
	# @used-by unused
	@staticmethod
	def __read_ref_oid(gdir: Path, ref_name: str) -> str:
		return ImmutableGitReadCache.read_ref_oid(gdir, ImmutableGitReadCache.resolve_common_dir(gdir), ref_name)
	# @used-by unused
	@staticmethod
	def __resolve_git_dir(repo: Path) -> Path | None:
		return ImmutableGitReadCache.resolve_git_dir(repo)
	# @used-by :func:`agent_tools.issues.git_read_cache._parse_porcelain_z()`
	# @used-by :meth:`Df.Harness.Git.RepoWaiter.RepoWaiter.__dirty_files()`
	@staticmethod
	def parse_porcelain_z(status_out: str) -> list[str]:
		return [rel_path for _, rel_path in ReadCache.parse_porcelain_z_entries(status_out)]
	# @used-by :meth:`ReadCache.parse_porcelain_z()`
	@staticmethod
	def parse_porcelain_z_entries(status_out: str) -> list[tuple[str, str]]:
		# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
		return [(code, rel_path) for code, rel_path, _ in ReadCache.__parse_porcelain_z_records(status_out)]
