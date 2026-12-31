# 2026-12-18 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import json
# 2026-12-18 "Replace EXTERNAL_WRITE_INTENT_RE with RepoOwnershipSpecification and update EXEC-1/SCOPE-2 rules": https://github.com/dmitry-ai/harness/issues/784
class RepoOwnershipSpecification:
	__NON_REPO_VALUE_FLAGS = frozenset({'--body', '--body-file', '--comment', '--comment-file', '--notes', '--notes-file', '--project', '--project-root', '--tag', '--title', '--title-file', '-F', '-b', '-m', '-t'})
	__SPEC_FILE_FLAGS = frozenset({'--spec-file', '-S'})
	# @used-by :meth:`RepoOwnershipSpecification.__turn_has_issue_for_repo()`
	@staticmethod
	def __entry_matches_repo(key: object, val: object, norm_slug: str) -> bool:
		url_slug = RepoOwnershipSpecification._normalize_repo_slug(key) if isinstance(key, str) else None
		entry_repo = str(val.get('repo') or '').strip().lower() if isinstance(val, dict) else ''
		raw_url = str(val.get('url') or '') if isinstance(val, dict) else (val if isinstance(val, str) else '')
		entry_url = RepoOwnershipSpecification._normalize_repo_slug(raw_url)
		return norm_slug in (url_slug, entry_repo, entry_url)
	# @used-by :meth:`RepoOwnershipSpecification.evaluate()`
	@classmethod
	def __evaluate_slug(cls, slug: str, facade_kind: str, tool_label: str, turn_records: list[dict], *, owned_owners: frozenset[str] | None=None) -> str | None:
		if cls.is_owned_repo(slug, owned_owners=owned_owners):
			if 'issue' == facade_kind or not turn_records:
				r: str | None = None
			elif any((cls.turn_authorizes_repo(t, slug, facade_kind='release', is_owned=True) for t in turn_records)):
				r = None
			else:
				r = f'SCOPE-2 / EXEC-5: {tool_label} for owned repository "{slug}" requires a registered issue for "{slug}" in active turn github_issues or an explicit authorization flag (github_release_authorized / external_write_authorized / external_write_authorized_repos).'
		elif turn_records and any((cls.turn_authorizes_repo(t, slug, facade_kind=facade_kind, is_owned=False) for t in turn_records)):
			r = None
		else:
			r = f'SCOPE-2 / EXEC-5: External write to foreign repository "{slug}" via {tool_label} is denied (default-deny); authorize "{slug}" in active turn external_write_authorized_repos.'
		return r
	# @used-by :meth:`RepoOwnershipSpecification.resolve_target_repos()`
	@staticmethod
	def __extract_spec_file_repos(spec_raw: str, default_slug: str | None, payload: dict | None) -> tuple[bool, list[str]]:
		spec_path = RepoOwnershipSpecification.__resolve_flag_dir(spec_raw, payload)
		items: list = []
		loaded = False
		if None is not spec_path and spec_path.is_file():
			try:
				data = json.loads(spec_path.read_text(encoding='utf-8'))
				items = data if isinstance(data, list) else (data.get('issues') or data.get('items') or [] if isinstance(data, dict) else [])
				loaded = isinstance(items, list) and bool(items)
			except (OSError, ValueError):
				loaded = False
		out: list[str] = []
		if loaded:
			out = [RepoOwnershipSpecification.__item_repo_slug(item, default_slug) or '' for item in items if isinstance(item, dict)]
		return (loaded, out)
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`RepoOwnershipSpecification.__resolve_release_tag()`
	@staticmethod
	def __extract_tag_arg(args: tuple[str, ...]) -> str | None:
		r: str | None = None
		idx = 0
		while idx < len(args):
			tok = args[idx]
			if '--tag' == tok and idx + 1 < len(args):
				r, idx = (args[idx + 1].strip(), idx + 2)
			elif tok.startswith('--tag='):
				r, idx = (tok.partition('=')[2].strip(), idx + 1)
			else:
				idx += 1
		return r
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`RepoOwnershipSpecification.evaluate()`
	@classmethod
	def __is_commitless_tagged_release(cls, slug: str, inv_args: tuple[str, ...], payload: dict | None, owned_owners: frozenset[str] | None=None) -> bool:
		r = False
		if cls.is_owned_repo(slug, owned_owners=owned_owners):
			_, repo_root_raw, has_rr, _, _ = cls.__scan_args_for_repo(inv_args)
			base = cls.__resolve_flag_dir(repo_root_raw, payload) if has_rr else cls.__resolve_flag_dir(str((payload or {}).get('cwd') or ''), None)
			git_root = next((anc for anc in (base, *base.parents) if (anc / '.git').exists()), None) if None is not base else None
			if None is not git_root:
				local_slug = cls.__origin_slug_from_dir(git_root)
				eff_tag = cls.__resolve_release_tag(git_root, inv_args)
				if local_slug and local_slug.lower() == slug.lower() and eff_tag:
					from Df.Core.Git.ImmutableGitReadCache import ImmutableGitReadCache
					from Df.Harness.Git.LocalTagRefReader import LocalTagRefReader
					head_oid = ImmutableGitReadCache.read_head_oid(git_root).strip().lower()
					r = 40 == len(head_oid) and head_oid == LocalTagRefReader.read_peeled_tag_oid(git_root, eff_tag)
		return r
	# @used-by :meth:`RepoOwnershipSpecification._normalize_repo_slug()`
	@staticmethod
	def __is_valid_slug_part(part: str) -> bool:
		return bool(part) and part not in ('.', '..') and all((ch.isalnum() or ch in '._-' for ch in part))
	# @used-by :meth:`RepoOwnershipSpecification.__extract_spec_file_repos()`
	@staticmethod
	def __item_repo_slug(item: dict, default_slug: str | None) -> str | None:
		raw = str(item.get('repo') or item.get('url') or item.get('issue') or '').strip()
		return RepoOwnershipSpecification._normalize_repo_slug(raw) if raw else default_slug
	# @used-by :meth:`RepoOwnershipSpecification.__is_commitless_tagged_release()`
	# @used-by :meth:`RepoOwnershipSpecification.__resolve_origin_fallback()`
	@staticmethod
	def __origin_slug_from_dir(dir_path: Path) -> str | None:
		from Df.Harness.Issue.RepoLocator import RepoLocator
		r = None
		git_root = next((anc for anc in (dir_path, *dir_path.parents) if (anc / '.git').exists()), None)
		if None is not git_root:
			r = RepoOwnershipSpecification._normalize_repo_slug(RepoLocator().origin_repo_slug(git_root) or '')
		return r
	# @used-by :meth:`RepoOwnershipSpecification.__scan_args_for_repo()`
	@staticmethod
	def __parse_arg_step(args: tuple[str, ...], idx: int) -> tuple[str | None, str | None, str | None, str | None, int]:
		tok = args[idx]
		flag_slug, flag_step = RepoOwnershipSpecification.__step_repo_flag(args, idx)
		rr, sf, pos_slug, step = (None, None, None, flag_step)
		if not step:
			rr, sf, pos_slug, step = RepoOwnershipSpecification.__parse_other_token(args, idx, tok)
		return (flag_slug, rr, sf, pos_slug, step)
	# @used-by :meth:`RepoOwnershipSpecification.__parse_other_token()`
	@staticmethod
	def __spec_flag_value(args: tuple[str, ...], idx: int, tok: str) -> tuple[str | None, int]:
		head, sep, rhs = tok.partition('=')
		r: tuple[str | None, int] = (None, 0)
		if tok in RepoOwnershipSpecification.__SPEC_FILE_FLAGS:
			r = (args[idx + 1], 2) if idx + 1 < len(args) else (None, 1)
		elif sep and head in RepoOwnershipSpecification.__SPEC_FILE_FLAGS:
			r = (rhs, 1)
		elif tok.startswith('-S') and 2 < len(tok):
			r = (tok[2:], 1)
		return r
	# @used-by :meth:`RepoOwnershipSpecification.__parse_arg_step()`
	@staticmethod
	def __parse_other_token(args: tuple[str, ...], idx: int, tok: str) -> tuple[str | None, str | None, str | None, int]:
		rr, sf, pos_slug, step = (None, None, None, 1)
		head, sep, rhs = tok.partition('=')
		sf_val, sf_step = RepoOwnershipSpecification.__spec_flag_value(args, idx, tok)
		if sf_step:
			sf, step = (sf_val, sf_step)
		elif '--repo-root' == tok and idx + 1 < len(args):
			rr, step = (args[idx + 1], 2)
		elif sep and '--repo-root' == head:
			rr = rhs
		elif tok in RepoOwnershipSpecification.__NON_REPO_VALUE_FLAGS:
			step = 2
		elif (not (sep and head in RepoOwnershipSpecification.__NON_REPO_VALUE_FLAGS)) and ('github.com/' in tok.lower() or ('#' in tok and '/' in tok)):
			pos_slug = RepoOwnershipSpecification._normalize_repo_slug(tok)
		return (rr, sf, pos_slug, step)
	# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
	# @used-by :meth:`RepoOwnershipSpecification.__is_commitless_tagged_release()`
	@classmethod
	def __resolve_release_tag(cls, git_root: Path, inv_args: tuple[str, ...]) -> str:
		tag = cls.__extract_tag_arg(inv_args)
		if tag:
			r = tag
		else:
			comp = git_root / 'composer.json'
			try:
				data = json.loads(comp.read_text(encoding='utf-8')) if comp.is_file() else {}
			except (OSError, ValueError):
				data = {}
			r = str(data.get('version') or '').strip() if isinstance(data, dict) else ''
		return r
	# @used-by :meth:`RepoOwnershipSpecification.__extract_spec_file_repos()`
	# @used-by :meth:`RepoOwnershipSpecification.__is_commitless_tagged_release()`
	# @used-by :meth:`RepoOwnershipSpecification.__resolve_origin_fallback()`
	@staticmethod
	def __resolve_flag_dir(raw: str, payload: dict | None) -> Path | None:
		cleaned = raw.strip().strip('"\'')
		r = None
		if cleaned:
			cwd_raw = str((payload or {}).get('cwd') or '').strip()
			base = Path(cwd_raw) if cwd_raw else Path.cwd()
			p = Path(cleaned)
			try:
				r = (base / p if not p.is_absolute() else p).resolve()
			except OSError:
				r = None
		return r
	# @used-by :meth:`RepoOwnershipSpecification.resolve_target_repo()`
	@staticmethod
	def __resolve_origin_fallback(repo_root_raw: str, has_repo_root: bool, payload: dict | None) -> str | None:
		if has_repo_root:
			rr = RepoOwnershipSpecification.__resolve_flag_dir(repo_root_raw, payload)
			r = RepoOwnershipSpecification.__origin_slug_from_dir(rr) if None is not rr else None
		else:
			cwd_raw = str((payload or {}).get('cwd') or '').strip()
			r = RepoOwnershipSpecification.__origin_slug_from_dir(Path(cwd_raw).resolve()) if cwd_raw else None
		return r
	# @used-by :meth:`RepoOwnershipSpecification.__is_commitless_tagged_release()`
	# @used-by :meth:`RepoOwnershipSpecification.resolve_target_repo()`
	# @used-by :meth:`RepoOwnershipSpecification.resolve_target_repos()`
	@staticmethod
	def __scan_args_for_repo(args: tuple[str, ...]) -> tuple[str | None, str, bool, str, str | None]:
		explicit_slug: str | None = None
		repo_root_raw, has_repo_root, spec_raw, pos_slug, idx = ('', False, '', None, 0)
		while idx < len(args):
			flag_slug, rr, sf, pos, step = RepoOwnershipSpecification.__parse_arg_step(args, idx)
			explicit_slug = flag_slug if None is not flag_slug else explicit_slug
			if None is not rr:
				repo_root_raw, has_repo_root = (rr, True)
			spec_raw = sf if None is not sf else spec_raw
			pos_slug = pos if None is not pos else pos_slug
			idx += step
		return (explicit_slug, repo_root_raw, has_repo_root, spec_raw, pos_slug)
	# @used-by :meth:`RepoOwnershipSpecification.__parse_arg_step()`
	@staticmethod
	def __step_repo_flag(args: tuple[str, ...], idx: int) -> tuple[str | None, int]:
		tok = args[idx]
		r: tuple[str | None, int] = (None, 0)
		if tok in ('--repo', '-R'):
			r = (RepoOwnershipSpecification._normalize_repo_slug(args[idx + 1]), 2) if idx + 1 < len(args) else (None, 1)
		elif tok.startswith('--repo='):
			r = (RepoOwnershipSpecification._normalize_repo_slug(tok.partition('=')[2]), 1)
		elif tok.startswith('-R') and 2 < len(tok):
			r = (RepoOwnershipSpecification._normalize_repo_slug(tok[2:]), 1)
		return r
	# @used-by :meth:`RepoOwnershipSpecification.turn_authorizes_repo()`
	@staticmethod
	def __turn_has_issue_for_repo(tdata: dict, norm_slug: str) -> bool:
		r = False
		for container_key in ('github_issues', 'issues'):
			container = tdata.get(container_key)
			items = container.items() if isinstance(container, dict) else (enumerate(container) if isinstance(container, list) else ())
			if any((RepoOwnershipSpecification.__entry_matches_repo(k, v, norm_slug) for k, v in items)):
				r = True
				break
		return r
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__collect_gh_target_slugs()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__extract_issue_slug()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__has_open_owned_receipt()`
	# @used-by :meth:`RepoOwnershipSpecification.__entry_matches_repo()`
	# @used-by :meth:`RepoOwnershipSpecification.__item_repo_slug()`
	# @used-by :meth:`RepoOwnershipSpecification.__origin_slug_from_dir()`
	# @used-by :meth:`RepoOwnershipSpecification.__parse_other_token()`
	# @used-by :meth:`RepoOwnershipSpecification.__step_repo_flag()`
	# @used-by :meth:`RepoOwnershipSpecification.is_upstream_readonly_repo()`
	@staticmethod
	def _normalize_repo_slug(raw: str) -> str | None:
		s = raw.strip().strip('"\'')
		r = None
		if s:
			low = s.lower()
			has_gh = 'github.com/' in low or 'github.com:' in low
			idx = low.find('github.com/') if 'github.com/' in low else low.find('github.com:')
			tail = s[idx + 11:] if -1 != idx else s
			head = tail.partition('#')[0].partition('?')[0].strip('/')
			owner, sep, rest = head.partition('/')
			repo_raw, extra_sep, _ = rest.partition('/')
			if sep and (has_gh or (not extra_sep)):
				repo = repo_raw[:-4] if repo_raw.lower().endswith('.git') else repo_raw
				if RepoOwnershipSpecification.__is_valid_slug_part(owner) and RepoOwnershipSpecification.__is_valid_slug_part(repo):
					r = f'{owner.lower()}/{repo.lower()}'
		return r
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__check_facade_write()`
	# @used-by tests/61–80/73.py::T73::t11
	# @used-by tests/61–80/73.py::T73::t4
	# @used-by tests/61–80/73.py::T73::t5
	@classmethod
	def evaluate(cls, facade_kind: str, tool_label: str, inv_args: tuple[str, ...], turn_records: list[dict], *, payload: dict | None=None, owned_owners: frozenset[str] | None=None) -> str | None:
		slugs = cls.resolve_target_repos(inv_args, payload=payload, facade_label=tool_label)
		r: str | None = None
		for slug in slugs:
			if not slug:
				r = f'SCOPE-2 / EXEC-5: Target GitHub repository could not be resolved for {tool_label}; pass --repo <owner>/<repo> or run inside a git repository (unresolvable targets are default-deny).'
				break
			hit = cls.__evaluate_slug(slug, facade_kind, tool_label, turn_records, owned_owners=owned_owners)
			# 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040
			if None is not hit and 'release' == facade_kind and cls.__is_commitless_tagged_release(slug, inv_args, payload, owned_owners):
				hit = None
			if None is not hit:
				r = hit
				break
		return r
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPostToolReceipt.IssueFirstPostToolReceipt.__discover_repos()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__collect_extra_run_targets()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__has_governed_project_repo()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__is_governed_dynamic_target()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__resolve_target_tuple()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.__resolve_shell_targets()`
	# @used-by tests/101–120/105.py
	# @used-by tests/101–120/107.py
	# @used-by tests/101–120/109.py
	# @used-by tests/101–120/111.py
	@staticmethod
	def governed_origin_slug(repo_root: Path, *, fallback_slug: str | None=None) -> str | None:
		slug = RepoOwnershipSpecification.origin_slug(repo_root) or fallback_slug
		return None if RepoOwnershipSpecification.is_upstream_readonly_repo(slug) else slug
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__maybe_soft_redirect()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__has_open_owned_actions()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__has_open_owned_dict()`
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.__has_open_owned_receipt()`
	# @used-by :meth:`Df.Harness.Issue.OrphanTurnIssueSpecification.OrphanTurnIssueSpecification.__is_governed_repo()`
	# @used-by :meth:`RepoOwnershipSpecification.__evaluate_slug()`
	# @used-by :meth:`RepoOwnershipSpecification.__is_commitless_tagged_release()`
	# @used-by tests/61–80/73.py::T73::t4
	@staticmethod
	def is_owned_repo(slug: str | None, *, owned_owners: frozenset[str] | None=None) -> bool:
		r = False
		if slug and '/' in slug:
			if None is owned_owners:
				from agent_tools.path_registry import load_registry
				owners = load_registry().owned_github_owners
			else:
				owners = owned_owners
			owner, _, _ = slug.partition('/')
			r = owner.strip().lower() in owners
		return r
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`Df.Harness.Git.RepoGate.RepoGate.is_issue_tracked()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__is_non_governed_repo_write()`
	# @used-by :meth:`RepoOwnershipSpecification.governed_origin_slug()`
	# @used-by tests/61–80/71.py::T71::t1
	@staticmethod
	def is_upstream_readonly_repo(slug: str | None, *, upstream_repos: frozenset[str] | None=None) -> bool:
		norm = RepoOwnershipSpecification._normalize_repo_slug(slug) if slug else None
		if None is norm:
			r = False
		else:
			if None is upstream_repos:
				from agent_tools.path_registry import load_registry
				repos = load_registry().upstream_readonly_repos
			else:
				repos = upstream_repos
			r = norm in repos
		return r
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__is_non_governed_repo_write()`
	# @used-by :meth:`RepoOwnershipSpecification.governed_origin_slug()`
	@staticmethod
	def origin_slug(repo_root: Path) -> str | None:
		from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
		return EvidenceWorkspace.origin_repo_slug(repo_root)
	# @used-by :meth:`RepoOwnershipSpecification.resolve_target_repos()`
	@staticmethod
	def resolve_target_repo(args: tuple[str, ...], *, payload: dict | None=None) -> str | None:
		explicit_slug, repo_root_raw, has_repo_root, _, pos_slug = RepoOwnershipSpecification.__scan_args_for_repo(args)
		r = explicit_slug if None is not explicit_slug else pos_slug
		return r if None is not r else RepoOwnershipSpecification.__resolve_origin_fallback(repo_root_raw, has_repo_root, payload)
	# @used-by :meth:`Df.Harness.Gate.ExternalWriteGate.ExternalWriteGate.__collect_gh_target_slugs()`
	# @used-by :meth:`RepoOwnershipSpecification.evaluate()`
	@staticmethod
	def resolve_target_repos(args: tuple[str, ...], *, payload: dict | None=None, facade_label: str='') -> list[str]:
		explicit_slug, _, _, spec_raw, _ = RepoOwnershipSpecification.__scan_args_for_repo(args)
		is_batch = facade_label.endswith(('batch-create', 'batch-close'))
		default_slug = RepoOwnershipSpecification.resolve_target_repo(args, payload=payload) if (explicit_slug or (not is_batch)) else explicit_slug
		r: list[str] = [default_slug or '']
		if spec_raw and is_batch:
			loaded, items = RepoOwnershipSpecification.__extract_spec_file_repos(spec_raw, default_slug, payload)
			r = items if loaded else ['']
		return r
	# @used-by :meth:`RepoOwnershipSpecification.__evaluate_slug()`
	@staticmethod
	def turn_authorizes_repo(tdata: dict, slug: str, *, facade_kind: str, is_owned: bool=False) -> bool:
		norm = slug.lower()
		auth_repos = {str(x).strip().lower() for x in (tdata.get('external_write_authorized_repos') or ()) if str(x).strip()}
		if norm in auth_repos:
			r = True
		elif is_owned and 'release' == facade_kind:
			r = True is tdata.get('external_write_authorized') or True is tdata.get('github_release_authorized') or RepoOwnershipSpecification.__turn_has_issue_for_repo(tdata, norm)
		else:
			r = False
		return r
