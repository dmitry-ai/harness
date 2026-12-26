# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Implement triage split and zero-subprocess regression genealogy": https://github.com/dmitry-ai/harness/issues/579
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.TriageIssuePolicy import TriageIssuePolicy
from Df.Harness.lib.path_resolve import dfh_project_paths
import json
import re
class RegressionGenealogySpecification:
	REPEAT_DEFECT_THRESHOLD = 2
	__CODE3_QUOTED_TITLE_RE = re.compile(r'"([^"\r\n]{3,240})"')
	__CODE3_URL_RE = re.compile(r'https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/(\d+)\b', re.I)
	__CODE_PATH_RE = re.compile(r'(?:scripts|src|app|lib)/[A-Za-z0-9_./-]+\.(?:py|js|ts|java|php|go|rs)\b')
	__DEFECT_KW_RE = re.compile(r'(?i)(?:\b(?:fix(?:es|ed|ing)?|bug|defect|regression|prevent|block(?:s|ing)?|reject(?:s|ing)?|deadlock|crash(?:es|ing)?|broken|fail(?:s|ed|ure|ing)?|bypass(?:es|ing)?|escape|leak(?:s|ing)?|false[\s-]+positive|corrupt(?:s|ed|ion)?|mismatch|stale|harden|guard|repair|error|exception|infinite|race|hang|timeout)\b|\u0438\u0441\u043f\u0440\u0430\u0432|\u0441\u0431\u043e[\u0439\u044f]|\u0434\u0435\u0444\u0435\u043a\u0442|\u0443\u0442\u0435\u0447\u043a|\u043e\u0431\u0445\u043e\u0434|\u0437\u0430\u0432\u0438\u0441\u0430\u043d|\u043e\u0448\u0438\u0431\u043a)')
	__DEFECT_LABELS = frozenset({'bug', 'defect', 'fix', 'hotfix', 'incident', 'regression', 'security'})
	__DEFECT_NOUN_OVERRIDE_RE = re.compile(r'(?i)\b(?:fix|bug|defect|regression|deadlock|crash|bypass|leak|false[\s-]+positive|corrupt|mismatch|broken|failure|escape)\b')
	__DOMAIN_TOKENS = frozenset({'anchor', 'bom', 'bypass', 'cache', 'checkpoint', 'compaction', 'cycle', 'deadlock', 'encoding', 'grounding', 'import', 'lazy', 'lease', 'lock', 'memento', 'parser', 'powershell', 'pretooluse', 'proxy', 'quoting', 'ratchet', 'regex', 'shlex', 'stale', 'subprocess', 'triage', 'truncat', 'utf8', 'worktree', 'xref'})
	__FEATURE_LABELS = frozenset({'chore', 'docs', 'documentation', 'enhancement', 'feature', 'refactor'})
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	__FEATURE_PFX_RE = re.compile(r'(?i)^(?:reorganize|move|migrate|add|implement|document|codify|extract|introduce|create|decompose|split|rename|wire|expose|enable|support|sync(?:hroniz(?:e|es|ed|ing)|s|ed|ing)?)\b')
	# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
	__SUBSYSTEM_RE = re.compile(r'scripts/Df/Apps/([A-Za-z0-9_.-]+)(?:/([A-Za-z0-9_.-]+)(?=/))?/|(?:\bscripts/Df/Harness|\b(?:src|app|lib))/([A-Za-z0-9_.-]+)/')
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`RegressionGenealogySpecification.find_sibling_clusters()`
	@classmethod
	def __check_sibling_code_modules(cls, repo_root: Path | None, target_paths: Sequence[str], gh_dirs: Sequence[Path], clusters: list[dict[str, Any]], *, repo: str | None=None) -> None:
		if None is not repo_root and repo_root.is_dir():
			repo_p: Path | None = repo_root.resolve()
			if repo and str(repo).strip():
				from Df.Harness.Issue.RepoLocator import RepoLocator
				if not RepoLocator.repo_matches_slug(repo_p, repo):
					repo_p = None
			by_dir: dict[Path, list[Path]] = {}
			seen: set[Path] = set()
			for rel in target_paths if None is not repo_p else ():
				target = (repo_p / rel).resolve()
				if target.is_file() and target.is_relative_to(repo_p) and target not in seen:
					seen.add(target)
					by_dir.setdefault(target.parent, []).append(target)
			for pkg_dir, target_files in by_dir.items():
				cls.__scan_pkg_sibling_defects(repo_p, pkg_dir, target_files, gh_dirs, clusters, repo=repo)
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# @used-by :meth:`RegressionGenealogySpecification.find_sibling_clusters()`
	@classmethod
	def __cluster_open_issues(cls, open_issues: Sequence[dict[str, Any]], target_subsystems: set[str], target_tokens: set[str]) -> list[dict[str, Any]]:
		by_sub: dict[str, list[dict[str, Any]]] = {}
		for item in open_issues:
			for sub in item['subsystems']:
				if sub in target_subsystems:
					by_sub.setdefault(sub, []).append(item)
		clusters: list[dict[str, Any]] = [{'kind': 'subsystem', 'key': sub, 'issues': [i['url'] for i in items]} for sub, items in sorted(by_sub.items()) if cls.REPEAT_DEFECT_THRESHOLD <= len(items)]
		if 2 <= len(target_tokens):
			tok_hits = [i for i in open_issues if 2 <= len(i['tokens'] & target_tokens)]
			if cls.REPEAT_DEFECT_THRESHOLD <= len(tok_hits):
				shared = sorted(set.intersection(*(i['tokens'] & target_tokens for i in tok_hits)))
				clusters.append({'kind': 'domain_tokens', 'key': ','.join(shared[:4]) or 'shared', 'issues': [i['url'] for i in tok_hits]})
		return clusters
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`RegressionGenealogySpecification.__scan_pkg_sibling_defects()`
	@classmethod
	def __collect_sibling_mod_tokens(cls, repo_p: Path, pkg_dir: Path, target_set: set[Path], gh_dirs: Sequence[Path], *, repo: str | None=None) -> list[tuple[str, set[str]]]:
		out: list[tuple[str, set[str]]] = []
		for pyf in sorted(pkg_dir.glob('*.py')):
			rp = pyf.resolve()
			if rp in target_set or (not rp.is_relative_to(repo_p)):
				continue
			toks = cls.__module_defect_tokens(pyf, gh_dirs, repo=repo)
			if toks:
				out.append((rp.relative_to(repo_p).as_posix(), toks))
		return out
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`RegressionGenealogySpecification.__module_defect_tokens()`
	# @used-by :meth:`RegressionGenealogySpecification.evaluate_code_change()`
	# @used-by :meth:`RegressionGenealogySpecification.evaluate_markdown()`
	@classmethod
	def __count_defect_issues(cls, issues: Sequence[dict[str, Any]], gh_dirs: Sequence[Path], *, repo: str | None=None) -> list[dict[str, Any]]:
		repo_low = str(repo or '').strip().lower()
		defects: list[dict[str, Any]] = []
		for item in issues:
			if repo_low and str(item.get('repo') or '').strip().lower() != repo_low:
				continue
			saved = cls.__load_issue_json(gh_dirs, item['repo'], item['number'])
			title = str((saved or {}).get('title') or item.get('title') or '')
			labels = cls.__normalize_labels((saved or {}).get('labels'))
			if 'defect' == cls.classify_issue_kind(title, labels):
				defects.append({'url': item['url'], 'title': title, 'labels': labels})
		return defects
	# @used-by :meth:`RegressionGenealogySpecification.evaluate_code_change()`
	# @used-by :meth:`RegressionGenealogySpecification.evaluate_markdown()`
	# @used-by :meth:`RegressionGenealogySpecification.find_sibling_clusters()`
	@staticmethod
	def __evidence_gh_dirs(roots: Sequence[Path | str | None]) -> list[Path]:
		cands: list[Path] = []
		for raw in roots:
			if None is raw or not str(raw).strip():
				continue
			rp = Path(raw).resolve()
			cands.extend((rp / '\ua616/KB/Evidence/GitHub', rp / '_/\ua616/KB/Evidence/GitHub'))
			if 4 <= len(rp.parts) and ('\u2c0f', '\u227b', '\u2655', '\u26ef') == rp.parts[-4:]:
				cands.append(rp.parents[3] / '\ua616/KB/Evidence/GitHub')
			if 4 <= len(rp.parts) and 'worktrees' == rp.parent.name and 'data' == rp.parents[1].name:
				cands.append(rp.parents[3] / '\ua616/KB/Evidence/GitHub')
		return list(dict.fromkeys((p.resolve() for p in cands if p.is_dir())))
	# @used-by :meth:`RegressionGenealogySpecification.__module_defect_tokens()`
	# @used-by :meth:`RegressionGenealogySpecification.__parse_open_defect_file()`
	# @used-by :meth:`RegressionGenealogySpecification.find_sibling_clusters()`
	@classmethod
	def __extract_domain_tokens(cls, text: str) -> set[str]:
		low = (text or '').lower()
		return {tok for tok in cls.__DOMAIN_TOKENS if tok in low}
	# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
	# @used-by :meth:`RegressionGenealogySpecification.__parse_open_defect_file()`
	# @used-by :meth:`RegressionGenealogySpecification.find_sibling_clusters()`
	@classmethod
	def __extract_subsystems(cls, text: str) -> set[str]:
		return {(f'{m.group(1)}/{m.group(2)}' if m.group(2) else (m.group(1) or m.group(3))).lower() for m in cls.__SUBSYSTEM_RE.finditer((text or '').replace('\\', '/'))}
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`RegressionGenealogySpecification.find_sibling_clusters()`
	@classmethod
	def __get_open_defect_issues(cls, gh_dirs: Sequence[Path], issue_cache: dict[tuple[tuple[Path, ...], str], list[dict[str, Any]]] | None, *, repo: str | None=None) -> list[dict[str, Any]]:
		repo_low = str(repo or '').strip().lower()
		key = (tuple(gh_dirs), repo_low)
		if None is not issue_cache and key in issue_cache:
			r = issue_cache[key]
		else:
			r = cls.__load_open_defect_issues(gh_dirs, repo_low)
			if None is not issue_cache:
				issue_cache[key] = r
		return r
	# @used-by :meth:`RegressionGenealogySpecification.__count_defect_issues()`
	@staticmethod
	def __load_issue_json(gh_dirs: Sequence[Path], slug: str, number: int) -> dict[str, Any] | None:
		safe = slug.replace('/', '__')
		r: dict[str, Any] | None = None
		for base in gh_dirs:
			cand = base / safe / f'issue-{int(number)}.json'
			if cand.is_file():
				try:
					loaded = json.loads(cand.read_text(encoding='utf-8'))
				except (OSError, ValueError):
					loaded = None
				if isinstance(loaded, dict):
					r = loaded.get('issue') if isinstance(loaded.get('issue'), dict) else loaded
					break
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`RegressionGenealogySpecification.__get_open_defect_issues()`
	@classmethod
	def __load_open_defect_issues(cls, gh_dirs: Sequence[Path], repo_low: str='') -> list[dict[str, Any]]:
		want = repo_low.replace('/', '__')
		out: list[dict[str, Any]] = []
		seen: set[str] = set()
		for base in gh_dirs:
			try:
				rdirs = [d for d in sorted(base.iterdir()) if d.is_dir() and ((not want) or d.name.lower() == want)]
			except OSError:
				rdirs = []
			for rdir in rdirs:
				for ifile in sorted(rdir.glob('issue-*.json')):
					item = cls.__parse_open_defect_file(ifile, seen, repo_low=repo_low)
					if None is not item:
						out.append(item)
		return out
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`RegressionGenealogySpecification.__collect_sibling_mod_tokens()`
	# @used-by :meth:`RegressionGenealogySpecification.__scan_pkg_sibling_defects()`
	@classmethod
	def __module_defect_tokens(cls, pyf: Path, gh_dirs: Sequence[Path], *, repo: str | None=None) -> set[str]:
		try:
			src = pyf.read_text(encoding='utf-8', errors='replace')
		except OSError:
			src = ''
		defects = cls.__count_defect_issues(cls.extract_code3_issues(src), gh_dirs, repo=repo) if src else []
		return cls.__extract_domain_tokens(' '.join((d['title'] for d in defects))) if defects else set()
	# @used-by :meth:`RegressionGenealogySpecification.__count_defect_issues()`
	# @used-by :meth:`RegressionGenealogySpecification.__parse_open_defect_file()`
	@staticmethod
	def __normalize_labels(raw: Any) -> list[str]:
		out: list[str] = []
		for lb in raw or ():
			val = str(lb.get('name') if isinstance(lb, dict) else lb).strip().lower()
			if val and val not in out:
				out.append(val)
		return out
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`RegressionGenealogySpecification.__load_open_defect_issues()`
	@classmethod
	def __parse_open_defect_file(cls, ifile: Path, seen: set[str], *, repo_low: str='') -> dict[str, Any] | None:
		try:
			loaded = json.loads(ifile.read_text(encoding='utf-8'))
		except (OSError, ValueError):
			loaded = None
		r: dict[str, Any] | None = None
		iss = loaded.get('issue') if isinstance(loaded, dict) and isinstance(loaded.get('issue'), dict) else loaded
		iss_repo = str(iss.get('repo') or '').strip().lower() if isinstance(iss, dict) else ''
		if isinstance(iss, dict) and 'open' == str(iss.get('state') or '').strip().lower() and ((not repo_low) or iss_repo in ('', repo_low)):
			url = str(iss.get('html_url') or iss.get('url') or '').strip()
			title, body = (str(iss.get('title') or ''), str(iss.get('body') or ''))
			labels = cls.__normalize_labels(iss.get('labels'))
			is_def = TriageIssuePolicy.is_triage_only_record(iss) or 'defect' == cls.classify_issue_kind(title, labels)
			if url and url.lower() not in seen and is_def:
				seen.add(url.lower())
				blob = f'{title}\n{body}'
				r = {'url': url, 'subsystems': cls.__extract_subsystems(blob), 'tokens': cls.__extract_domain_tokens(blob)}
		return r
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`RegressionGenealogySpecification.evaluate_markdown()`
	@staticmethod
	def __resolve_repo_file(rel: str, workspace_root: Path | None, *, repo: str | None=None) -> Path | None:
		r: Path | None = None
		if None is not workspace_root:
			ws = Path(workspace_root).resolve()
			roots = [ws, ws / '\u2c0f/\u227b/\u2655/\u26ef', ws / 'code']
			try:
				roots.extend((Path(cr).resolve() for cr in dfh_project_paths(ws, exact_root=True).code_repos))
			except (OSError, ValueError):
				pass
			if repo and str(repo).strip():
				from Df.Harness.Issue.RepoLocator import RepoLocator
				roots = [rt for rt in dict.fromkeys(roots) if rt.is_dir() and RepoLocator.repo_matches_slug(rt, repo)]
			r = next((rt / rel for rt in roots if (rt / rel).is_file()), None)
		return r
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`RegressionGenealogySpecification.__check_sibling_code_modules()`
	@classmethod
	def __scan_pkg_sibling_defects(cls, repo_p: Path, pkg_dir: Path, target_files: Sequence[Path], gh_dirs: Sequence[Path], clusters: list[dict[str, Any]], *, repo: str | None=None) -> None:
		target_mods = [(tf.relative_to(repo_p).as_posix(), toks) for tf in target_files for toks in (cls.__module_defect_tokens(tf, gh_dirs, repo=repo),) if toks]
		if target_mods:
			target_tokens = set().union(*(t for _, t in target_mods))
			sib_mods = cls.__collect_sibling_mod_tokens(repo_p, pkg_dir, set(target_files), gh_dirs, repo=repo)
			mod_tokens = sorted((*target_mods, *sib_mods), key=lambda x: x[0])
			shared = [tok for tok in sorted(target_tokens) if cls.REPEAT_DEFECT_THRESHOLD <= sum((1 for _, t in mod_tokens if tok in t))]
			if shared:
				clusters.append({'kind': 'sibling_modules', 'key': f'{pkg_dir.name}:{shared[0]}', 'modules': [m for m, t in mod_tokens if shared[0] in t]})
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.__is_defect_markdown()`
	# @used-by :meth:`Df.Harness.Issue.TurnProvenanceRepository.TurnProvenanceRepository.__issue_kind()`
	# @used-by :meth:`RegressionGenealogySpecification.__count_defect_issues()`
	# @used-by :meth:`RegressionGenealogySpecification.__parse_open_defect_file()`
	# @used-by tests/21–40/29.py::T29::t8
	@classmethod
	def classify_issue_kind(cls, title: str, labels: Sequence[str]=()) -> str:
		norm_lbs = {str(lb).strip().lower() for lb in (labels or ()) if str(lb).strip()}
		if norm_lbs & cls.__DEFECT_LABELS:
			r = 'defect'
		elif norm_lbs and norm_lbs.issubset(cls.__FEATURE_LABELS):
			r = 'feature'
		else:
			t = (title or '').strip()
			has_kw = bool(cls.__DEFECT_KW_RE.search(t))
			is_feat_pfx = bool(cls.__FEATURE_PFX_RE.search(t))
			has_override = bool(cls.__DEFECT_NOUN_OVERRIDE_RE.search(t))
			r = 'defect' if has_kw and ((not is_feat_pfx) or has_override) else 'feature'
		return r
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.classify_code_change()`
	@classmethod
	def evaluate_code_change(cls, rel_path: str, old_text: str | None, new_text: str | None, *, repo_root: Path | None=None, workspace_root: Path | None=None) -> dict[str, Any]:
		norm = Path(rel_path).as_posix()
		gh_dirs = cls.__evidence_gh_dirs((workspace_root, repo_root))
		prior = cls.extract_code3_issues(old_text if None is not old_text else (new_text or ''))
		defects = cls.__count_defect_issues(prior, gh_dirs)
		repeat = [{'rel': norm, 'defect_count': len(defects), 'defect_issues': defects}] if cls.REPEAT_DEFECT_THRESHOLD <= len(defects) else []
		sib = cls.find_sibling_clusters(workspace_root or repo_root, target_paths=(norm,), text=f'{norm}\n' + ' '.join((d['title'] for d in defects)), repo_root=repo_root)
		reasons = [f'repeat_defect_regression:{norm}:{len(defects)}'] if repeat else []
		reasons.extend(sib['reasons'])
		return {'escalated': bool(repeat or sib['escalated']), 'repeat_defect_modules': repeat, 'sibling_clusters': sib['sibling_clusters'], 'reasons': reasons}
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`Df.Harness.Arch.ParadigmInvariantSpecification.ParadigmInvariantSpecification.__is_regression_escalated()`
	# @used-by :meth:`Df.Harness.Arch.TriggerClassifier.TriggerClassifier.__eval_markdown_genealogy()`
	# @used-by tests/21–40/29.py::T29::t9
	@classmethod
	def evaluate_markdown(cls, text: str, *, workspace_root: Path | None=None, issue_cache: dict[tuple[tuple[Path, ...], str], list[dict[str, Any]]] | None=None, repo: str | None=None) -> dict[str, Any]:
		paths = list(dict.fromkeys(cls.__CODE_PATH_RE.findall((text or '').replace('\\', '/'))))
		gh_dirs = cls.__evidence_gh_dirs((workspace_root,))
		repeat: list[dict[str, Any]] = []
		for rel in paths[:24]:
			fpath = cls.__resolve_repo_file(rel, workspace_root, repo=repo)
			if None is not fpath:
				try:
					src = fpath.read_text(encoding='utf-8', errors='replace')
				except OSError:
					src = ''
				defects = cls.__count_defect_issues(cls.extract_code3_issues(src), gh_dirs, repo=repo)
				if cls.REPEAT_DEFECT_THRESHOLD <= len(defects):
					repeat.append({'rel': rel, 'defect_count': len(defects), 'defect_issues': defects})
		sib = cls.find_sibling_clusters(workspace_root, target_paths=paths, text=text, issue_cache=issue_cache, repo=repo)
		reasons = [f"repeat_defect_regression:{it['rel']}:{it['defect_count']}" for it in repeat] + list(sib['reasons'])
		return {'escalated': bool(repeat or sib['escalated']), 'repeat_defect_modules': repeat, 'sibling_clusters': sib['sibling_clusters'], 'reasons': reasons}
	# @used-by :meth:`RegressionGenealogySpecification.__module_defect_tokens()`
	# @used-by :meth:`RegressionGenealogySpecification.evaluate_code_change()`
	# @used-by :meth:`RegressionGenealogySpecification.evaluate_markdown()`
	@classmethod
	def extract_code3_issues(cls, source_text: str) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		seen: set[tuple[str, int]] = set()
		lines = (source_text or '').splitlines()
		for idx, raw_ln in enumerate(lines):
			st = raw_ln.strip()
			if not st.startswith('#'):
				continue
			for slug, num_s in cls.__CODE3_URL_RE.findall(st):
				key = (slug.lower(), int(num_s))
				if key in seen:
					continue
				seen.add(key)
				ctx_lines = [st] + ([lines[idx - 1].strip()] if 0 < idx and lines[idx - 1].strip().startswith('#') else [])
				m_title = next((cls.__CODE3_QUOTED_TITLE_RE.search(cl) for cl in ctx_lines if cls.__CODE3_QUOTED_TITLE_RE.search(cl)), None)
				out.append({'repo': slug, 'number': int(num_s), 'url': f'https://github.com/{slug}/issues/{int(num_s)}', 'title': m_title.group(1) if None is not m_title else ''})
		return out
	# 2026-12-07 "Scope regression genealogy triggers and test paths in response proxy": https://github.com/dmitry-ai/harness/issues/582
	# 2026-12-26 "Fix TurnAuditor foreign commit attribution and cross-repo genealogy leakage": https://github.com/dmitry-ai/harness/issues/960
	# @used-by :meth:`RegressionGenealogySpecification.evaluate_code_change()`
	# @used-by :meth:`RegressionGenealogySpecification.evaluate_markdown()`
	# @used-by tests/21–40/29.py::T29::t8
	@classmethod
	def find_sibling_clusters(cls, workspace_root: Path | str | None, *, target_paths: Sequence[str]=(), text: str='', repo_root: Path | None=None, issue_cache: dict[tuple[tuple[Path, ...], str], list[dict[str, Any]]] | None=None, repo: str | None=None) -> dict[str, Any]:
		gh_dirs = cls.__evidence_gh_dirs((workspace_root, repo_root))
		target_blob = '\n'.join((*target_paths, text or ''))
		target_subsystems = cls.__extract_subsystems(target_blob)
		target_tokens = cls.__extract_domain_tokens(target_blob)
		if target_subsystems or 2 <= len(target_tokens):
			open_issues = cls.__get_open_defect_issues(gh_dirs, issue_cache, repo=repo)
			clusters = cls.__cluster_open_issues(open_issues, target_subsystems, target_tokens)
		else:
			clusters = []
		cls.__check_sibling_code_modules(repo_root, target_paths, gh_dirs, clusters, repo=repo)
		reasons = [f"sibling_defect_cluster:{c['kind']}:{c['key']}" for c in clusters]
		return {'escalated': bool(clusters), 'sibling_clusters': clusters, 'reasons': reasons}
