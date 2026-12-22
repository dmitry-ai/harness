# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from Df.Harness.Issue.RepoLocator import V2_CODE_RELS
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any
import keyword
import os
import re
# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
class FindingScopeSpecification:
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	__CODE_PREFIXES = tuple((f'{p}/' for p in (*V2_CODE_RELS, 'code')))
	__CONFIG_NAMES = frozenset({'hooks.json', 'paths.json', 'runtime.json'})
	__DOTTED_BAD_FIRST = frozenset({'cls', 'http', 'https', 'self', 'super', 'this', 'www'})
	__HOOK_DIRS = frozenset({'git_hooks', 'hooks'})
	__NON_CODE_LAST = frozenset({'adoc', 'ai', 'app', 'bak', 'biz', 'cfg', 'cloud', 'co', 'com', 'conf', 'csv', 'db', 'de', 'dev', 'dll', 'dylib', 'edu', 'exe', 'fr', 'gg', 'gif', 'gov', 'gz', 'htm', 'html', 'ico', 'info', 'ini', 'io', 'jpeg', 'jpg', 'json', 'jsonl', 'lock', 'log', 'ly', 'map', 'md', 'me', 'net', 'online', 'org', 'pdf', 'png', 'rst', 'ru', 'site', 'so', 'sqlite', 'sqlite3', 'svg', 'tar', 'tips', 'tmp', 'to', 'toml', 'tsv', 'tv', 'txt', 'uk', 'webp', 'whl', 'xml', 'xyz', 'yaml', 'yml', 'zip'})
	__PATH_TOKEN_RE = re.compile(r'[A-Za-z0-9_.\-/\\\u2c0f\u227b\u2655\u26ef\ua616\ua66e\U0001f56e]+')
	__ROUND_KINDS = frozenset({'design', 'response'})
	__SKIP_DIRS = CodeClassifier.SKIP_SCAN_DIRS | frozenset({'.agents'})
	__URL_RE = re.compile(r'https?://\S+', re.I)
	__WT_PREFIX_RE = re.compile(r'^(?:_/)?\ua616/data/worktrees/[^/]+/')
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`FindingScopeSpecification.__extract_target_groups()`
	@staticmethod
	def __dotted_candidates(tok: str) -> tuple[tuple[str, bool], ...]:
		parts = tok.split('.')
		cands: list[tuple[str, bool]] = []
		if 4 <= len(parts) and (parts[-2] == parts[-3] or (parts[-2][:1].isupper() and (not parts[-1][:1].isupper()))):
			cands.append(('/'.join(parts[:-2]) + '.py', False))
		for end in (len(parts) - 1, len(parts)):
			pair = ('/'.join(parts[:end]) + '.py', False)
			if pair not in cands:
				cands.append(pair)
		return tuple(cands)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`FindingScopeSpecification.__is_module_target()`
	# @used-by :meth:`FindingScopeSpecification.__is_test_target()`
	# @used-by :meth:`FindingScopeSpecification.__target_modules_covered()`
	# @used-by :meth:`FindingScopeSpecification.target_matches()`
	@staticmethod
	def __extract_target_groups(target: Any) -> tuple[tuple[tuple[str, bool], ...], ...]:
		cleaned = FindingScopeSpecification.__URL_RE.sub(' ', str(target or ''))
		groups: list[tuple[tuple[str, bool], ...]] = []
		for raw_tok in FindingScopeSpecification.__PATH_TOKEN_RE.findall(cleaned):
			tok = FindingScopeSpecification.__norm_rel(raw_tok.strip('`"\'(),;:[]{}').rstrip('.'))
			if not tok:
				continue
			is_base = '/' not in tok
			stripped = FindingScopeSpecification.__strip_code_prefixes(tok)
			if stripped and (FindingScopeSpecification.__is_code_token(stripped) or FindingScopeSpecification.__is_config_target(stripped)):
				grp: tuple[tuple[str, bool], ...] = ((stripped, is_base),)
			elif FindingScopeSpecification.__is_dotted_python_target(tok):
				grp = FindingScopeSpecification.__dotted_candidates(tok)
			else:
				grp = ()
			if grp and grp not in groups:
				groups.append(grp)
		return tuple(groups)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__extract_target_groups()`
	@staticmethod
	def __is_code_token(tok: str) -> bool:
		p = Path(tok)
		parts_low = [part.lower() for part in p.parts]
		if any((part in FindingScopeSpecification.__SKIP_DIRS for part in parts_low)):
			r = False
		else:
			name_low = p.name.lower()
			suffix = p.suffix.lower() or (name_low if name_low.startswith('.') and ('/' in tok or '.dockerfile' == name_low) else '')
			is_hook = (not suffix) and name_low in CodeClassifier.GIT_HOOK_SCRIPT_NAMES and any((seg in FindingScopeSpecification.__HOOK_DIRS for seg in parts_low[:-1]))
			r = suffix in CodeClassifier.SOFTWARE_CODE_SUFFIXES or name_low in CodeClassifier.EXTENSIONLESS_CODE_NAMES or is_hook
		return r
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`FindingScopeSpecification.__extract_target_groups()`
	@staticmethod
	def __is_config_target(stripped: str) -> bool:
		p = Path(stripped)
		parts_low = [part.lower() for part in p.parts]
		if any((part in FindingScopeSpecification.__SKIP_DIRS for part in parts_low)):
			r = False
		else:
			low = stripped.lower()
			r = p.name.lower() in FindingScopeSpecification.__CONFIG_NAMES or any((low == h.lower() or low.endswith('/' + h.lower()) for h in TriggerClassifier.REGISTRY_PATH_HINTS))
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`FindingScopeSpecification.__is_rotation_remediating()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_commit()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	@staticmethod
	def __is_disjoint_repo(finding: Mapping[str, Any], repo_root: Path | str | None) -> bool:
		f_repo = FindingScopeSpecification.__norm_repo(finding.get('target_repo'))
		r_repo = FindingScopeSpecification.__norm_repo(repo_root)
		return finding.get('subject_kind') in ('code_diff', 'design') and bool(f_repo) and bool(r_repo) and f_repo != r_repo
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`FindingScopeSpecification.__extract_target_groups()`
	@staticmethod
	def __is_dotted_python_target(tok: str) -> bool:
		if '/' in tok:
			r = False
		else:
			parts = tok.split('.')
			r = 3 <= len(parts) and parts[0].lower() not in FindingScopeSpecification.__DOTTED_BAD_FIRST and parts[-1].lower() not in FindingScopeSpecification.__NON_CODE_LAST and all((part.isidentifier() and (not keyword.iskeyword(part)) and 2 <= len(part) for part in parts))
		return r
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__unified_design_supersedes()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_commit()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __is_module_target(target: Any) -> bool:
		return bool(FindingScopeSpecification.__extract_target_groups(target))
	# @used-by :meth:`FindingScopeSpecification.applies_to_commit()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_response()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	@staticmethod
	def __is_owned_or_unknown(finding: Mapping[str, Any], conversation_id: str | None, owners: Mapping[str, Any]) -> bool:
		owner = FindingScopeSpecification.finding_owner(finding, owners)
		cid = FindingScopeSpecification.__norm(conversation_id)
		return (not cid) or (not owner) or cid == owner
	# @used-by :meth:`FindingScopeSpecification.applies_to_commit()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	@staticmethod
	def __is_response(finding: Mapping[str, Any]) -> bool:
		return 'response' == finding.get('subject_kind')
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	@staticmethod
	def __is_rotation_remediating(finding: Mapping[str, Any], conversation_id: str | None, rel: str, repo_root: Path | str | None, convergence_ledgers: Mapping[str, Any] | None) -> bool:
		r = False
		if 'code_diff' == finding.get('subject_kind') and bool(FindingScopeSpecification.__norm(conversation_id)) and isinstance(convergence_ledgers, Mapping) and FindingScopeSpecification.target_matches(finding.get('target'), rel) and (not FindingScopeSpecification.__is_disjoint_repo(finding, repo_root)):
			iss = FindingScopeSpecification.__norm(finding.get('issue_url'))
			f_repo = FindingScopeSpecification.__norm_repo(finding.get('target_repo'))
			if iss and f_repo:
				key = f'{iss}::code_diff::{f_repo}'
			elif iss:
				key = f'{iss}::code_diff'
			else:
				key = f"no-issue::{f_repo or 'local'}::code_diff"
			led = convergence_ledgers.get(key)
			# 2026-12-08 "Remove TurnCompactionAdapter and CONTEXT_ROTATION_REQUIRED blocks from convergence gates": https://github.com/dmitry-ai/harness/issues/630
			# 2026-12-14 "Remove HARD_BLOCKED and USER_ADR_REQUIRED round-cap locks from convergence gates": https://github.com/dmitry-ai/harness/issues/726
			r = isinstance(led, Mapping) and None is not led.get('remediation') and led.get('state') in ('CONVERGING', 'CONTEXT_ROTATION_REQUIRED', 'HARD_BLOCKED', 'USER_ADR_REQUIRED')
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	@staticmethod
	def __is_strictly_owned(finding: Mapping[str, Any], conversation_id: str | None, owners: Mapping[str, Any]) -> bool:
		owner = FindingScopeSpecification.finding_owner(finding, owners)
		cid = FindingScopeSpecification.__norm(conversation_id)
		return bool(cid) and bool(owner) and cid == owner
	# 2026-12-16 "FindingScopeSpecification.is_superseded_by_approval leaves code_diff test-file findings open": https://github.com/dmitry-ai/harness/issues/767
	# @used-by :meth:`FindingScopeSpecification.__same_code_diff_round()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __is_test_target(target: Any) -> bool:
		groups = FindingScopeSpecification.__extract_target_groups(target)
		return bool(groups) and all((any((CodeClassifier.is_test_file(cand[0]) for cand in grp)) for grp in groups))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`FindingScopeSpecification.__target_modules_covered()`
	@staticmethod
	def __mod_covered(cand: tuple[str, bool], covered: set[str], repo_root: Path | str | None) -> bool:
		mod_path, is_base = cand
		covered_cf = {FindingScopeSpecification.__strip_code_prefixes(rel).casefold() for rel in covered}
		mod_cf = mod_path.casefold()
		if not is_base:
			r = mod_cf in covered_cf
		else:
			repo_hits = {FindingScopeSpecification.__strip_code_prefixes(hit).casefold() for hit in FindingScopeSpecification.__repo_basename_matches(repo_root, mod_path)}
			r = repo_hits.issubset(covered_cf) if repo_hits else any((FindingScopeSpecification.__mod_matches_rel(cand, crel) for crel in covered))
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`FindingScopeSpecification.__mod_covered()`
	# @used-by :meth:`FindingScopeSpecification.target_matches()`
	@staticmethod
	def __mod_matches_rel(cand: tuple[str, bool], rel: str) -> bool:
		mod_path, is_base = cand
		mod_cf = mod_path.casefold()
		rel_cf = FindingScopeSpecification.__strip_code_prefixes(rel).casefold()
		return mod_cf == rel_cf or (is_base and '/' not in mod_cf and rel_cf.endswith(f'/{mod_cf}'))
	# @used-by :meth:`FindingScopeSpecification.__is_owned_or_unknown()`
	# @used-by :meth:`FindingScopeSpecification.__is_rotation_remediating()`
	# @used-by :meth:`FindingScopeSpecification.__is_strictly_owned()`
	# @used-by :meth:`FindingScopeSpecification.__same_code_diff_round()`
	# @used-by :meth:`FindingScopeSpecification.__same_round()`
	# @used-by :meth:`FindingScopeSpecification.__unified_design_supersedes()`
	# @used-by :meth:`FindingScopeSpecification.finding_owner()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __norm(value: Any) -> str:
		return str(value or '').strip().lower()
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__extract_target_groups()`
	# @used-by :meth:`FindingScopeSpecification.__same_code_diff_round()`
	# @used-by :meth:`FindingScopeSpecification.__strip_code_prefixes()`
	# @used-by :meth:`FindingScopeSpecification.__target_modules_covered()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	# @used-by :meth:`FindingScopeSpecification.target_matches()`
	@staticmethod
	def __norm_rel(value: Any) -> str:
		r = str(value or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__is_disjoint_repo()`
	# @used-by :meth:`FindingScopeSpecification.__is_rotation_remediating()`
	# @used-by :meth:`FindingScopeSpecification.__same_code_diff_round()`
	# @used-by :meth:`FindingScopeSpecification.__same_repo_scope()`
	# @used-by :meth:`FindingScopeSpecification.__same_round()`
	@staticmethod
	def __norm_repo(value: Any) -> str:
		if None is value:
			r = ''
		elif isinstance(value, Path):
			r = value.resolve().as_posix().rstrip('/').casefold()
		else:
			r = str(value).strip().replace('\\', '/').rstrip('/').casefold()
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__mod_covered()`
	@staticmethod
	def __repo_basename_matches(repo_root: Path | str | None, basename: str) -> set[str]:
		hits: set[str] = set()
		base = Path(str(repo_root)) if repo_root else None
		if None is not base and base.is_dir():
			target_cf = basename.casefold()
			for dirpath, dirnames, filenames in os.walk(base):
				dirnames[:] = [d for d in dirnames if d.lower() not in FindingScopeSpecification.__SKIP_DIRS]
				rel_dir = Path(dirpath).relative_to(base).as_posix()
				prefix = '' if '.' == rel_dir else f'{rel_dir}/'
				hits.update((f'{prefix}{fn}' for fn in filenames if fn.casefold() == target_cf))
		return hits
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_rejection()`
	@staticmethod
	def __same_code_diff_round(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, owners: Mapping[str, Any], covered_rels: Collection[str] | None) -> bool:
		kind = pkg.get('subject_kind')
		owner = FindingScopeSpecification.finding_owner(finding, owners)
		same_owner = bool(owner) and FindingScopeSpecification.__norm(parent_id) == owner
		same_issue = FindingScopeSpecification.__norm(finding.get('issue_url')) == FindingScopeSpecification.__norm(pkg.get('issue_url'))
		same_repo = FindingScopeSpecification.__norm_repo(finding.get('target_repo')) == FindingScopeSpecification.__norm_repo(pkg.get('target_repo'))
		rels = set((pkg.get('module_hashes') or {}).keys()) if None is covered_rels else covered_rels
		has_covered = any((FindingScopeSpecification.__norm_rel(item) for item in rels))
		covered = FindingScopeSpecification.__target_modules_covered(finding.get('target'), rels, repo_root=pkg.get('target_repo') or finding.get('target_repo')) or (has_covered and FindingScopeSpecification.__is_test_target(finding.get('target')))
		return 'code_diff' == kind and kind == finding.get('subject_kind') and same_owner and same_issue and same_repo and covered
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __same_repo_scope(finding: Mapping[str, Any], pkg: Mapping[str, Any]) -> bool:
		f_slug = RepoReceiptSpecification.issue_slug(finding.get('issue_url'))
		p_slug = RepoReceiptSpecification.issue_slug(pkg.get('issue_url'))
		if (None is not f_slug or None is not p_slug) and f_slug != p_slug:
			r = False
		elif None is not finding.get('target_repo') or None is not pkg.get('target_repo'):
			r = FindingScopeSpecification.__norm_repo(finding.get('target_repo')) == FindingScopeSpecification.__norm_repo(pkg.get('target_repo'))
		else:
			r = True
		return r
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_rejection()`
	@staticmethod
	def __same_round(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, owners: Mapping[str, Any]) -> bool:
		kind = pkg.get('subject_kind')
		owner = FindingScopeSpecification.finding_owner(finding, owners)
		f_issue, p_issue = (FindingScopeSpecification.__norm(finding.get('issue_url')), FindingScopeSpecification.__norm(pkg.get('issue_url')))
		f_repo, p_repo = (FindingScopeSpecification.__norm_repo(finding.get('target_repo')), FindingScopeSpecification.__norm_repo(pkg.get('target_repo')))
		same_owner = bool(owner) and FindingScopeSpecification.__norm(parent_id) == owner
		design_null_repo = 'design' == kind and bool(f_issue) and f_issue == p_issue and ((not f_repo) or (not p_repo))
		same_scope = (f_issue == p_issue or ('response' == kind and (not f_issue))) and (f_repo in ('', p_repo) or design_null_repo)
		return kind in FindingScopeSpecification.__ROUND_KINDS and kind == finding.get('subject_kind') and same_owner and same_scope
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`FindingScopeSpecification.__extract_target_groups()`
	# @used-by :meth:`FindingScopeSpecification.__mod_covered()`
	# @used-by :meth:`FindingScopeSpecification.__mod_matches_rel()`
	@staticmethod
	def __strip_code_prefixes(path: str) -> str:
		r = FindingScopeSpecification.__norm_rel(path)
		m_wt = FindingScopeSpecification.__WT_PREFIX_RE.match(r)
		if None is not m_wt:
			r = r[m_wt.end():]
		for pfx in FindingScopeSpecification.__CODE_PREFIXES:
			if r.startswith(pfx):
				r = r[len(pfx):]
				break
		if r.startswith('scripts/') and '/' in r[len('scripts/'):]:
			r = r[len('scripts/'):]
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.applies_to_commit()`
	@staticmethod
	def __target_matches_any(target: Any, rels: Collection[str]) -> bool:
		return any((FindingScopeSpecification.target_matches(target, rel) for rel in rels))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`FindingScopeSpecification.__same_code_diff_round()`
	# @used-by :meth:`FindingScopeSpecification.__unified_design_supersedes()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __target_modules_covered(target: Any, covered_rels: Collection[str], *, repo_root: Path | str | None=None) -> bool:
		covered = {rel for rel in (FindingScopeSpecification.__norm_rel(item) for item in covered_rels) if rel}
		groups = FindingScopeSpecification.__extract_target_groups(target)
		return bool(covered) and all((any((FindingScopeSpecification.__mod_covered(cand, covered, repo_root) for cand in group)) for group in groups))
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __unified_design_supersedes(finding: Mapping[str, Any], pkg: Mapping[str, Any], covered_rels: Collection[str], roots: Sequence[Path] | None) -> bool:
		r = False
		if 'code_diff' == pkg.get('subject_kind') and True is pkg.get('unified_design') and 'design' == finding.get('subject_kind'):
			f_issue, p_issue = (FindingScopeSpecification.__norm(finding.get('issue_url')), FindingScopeSpecification.__norm(pkg.get('issue_url')))
			f_slug, p_slug = (RepoReceiptSpecification.issue_slug(f_issue), RepoReceiptSpecification.issue_slug(p_issue))
			repo_root = pkg.get('target_repo') or finding.get('target_repo')
			if bool(f_issue) and bool(p_issue) and bool(f_slug) and f_slug == p_slug and FindingScopeSpecification.__is_module_target(finding.get('target')) and FindingScopeSpecification.__target_modules_covered(finding.get('target'), covered_rels, repo_root=repo_root):
				if f_issue == p_issue:
					r = True
				else:
					from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
					repo_p = Path(str(repo_root)) if repo_root else None
					eff_roots = list(roots or ()) or ([repo_p] if None is not repo_p else [])
					r = f_issue == DesignProxyEvaluator.resolve_parent_issue_url(str(pkg.get('issue_url') or ''), eff_roots, repo_p).lower()
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__commit_finding_messages()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_02_design_finding_isolation_across_null_repo_and_disjoint_worktrees()`
	@staticmethod
	def applies_to_commit(finding: Mapping[str, Any], conversation_id: str | None, staged_rels: Collection[str], owners: Mapping[str, Any], *, repo_root: Path | str | None=None) -> bool:
		target, kind = (finding.get('target'), finding.get('subject_kind'))
		has_mod = FindingScopeSpecification.__is_module_target(target)
		if FindingScopeSpecification.__is_response(finding):
			r = False
		elif FindingScopeSpecification.__is_disjoint_repo(finding, repo_root):
			r = 'design' == kind and has_mod and FindingScopeSpecification.__target_matches_any(target, staged_rels)
		elif FindingScopeSpecification.__target_matches_any(target, staged_rels):
			r = True
		else:
			r = False if 'design' == kind and has_mod else FindingScopeSpecification.__is_owned_or_unknown(finding, conversation_id, owners)
		return r
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.blocking_findings()`
	@staticmethod
	def applies_to_response(finding: Mapping[str, Any], conversation_id: str | None, owners: Mapping[str, Any]) -> bool:
		return FindingScopeSpecification.__is_owned_or_unknown(finding, conversation_id, owners)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# 2026-12-05 "Allow cross-conversation code_diff remediation writes in FindingScopeSpecification": https://github.com/dmitry-ai/harness/issues/550
	# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
	# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_against_index()`
	# @used-by :meth:`test_arch_convergence_contracts.ArchConvergenceContractsTests.test_02_user_adr_and_hard_blocked_never_rotate_and_child_subagent_delegates()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_02_design_finding_isolation_across_null_repo_and_disjoint_worktrees()`
	# @used-by :meth:`test_convergence_unlimited_rounds.ConvergenceUnlimitedRoundsTests.test_02_legacy_retired_lock_states_unblocked_while_single_flight_enforced()`
	@staticmethod
	def applies_to_write(finding: Mapping[str, Any], conversation_id: str | None, rel: str, triggered: bool, owners: Mapping[str, Any], *, repo_root: Path | str | None=None, convergence_ledgers: Mapping[str, Any] | None=None) -> bool:
		target, kind = (finding.get('target'), finding.get('subject_kind'))
		remediating = 'code_diff' == kind and (FindingScopeSpecification.__is_strictly_owned(finding, conversation_id, owners) or FindingScopeSpecification.__is_rotation_remediating(finding, conversation_id, rel, repo_root, convergence_ledgers))
		has_mod = FindingScopeSpecification.__is_module_target(target)
		if FindingScopeSpecification.__is_response(finding) or remediating:
			r = False
		elif FindingScopeSpecification.__is_disjoint_repo(finding, repo_root):
			r = 'design' == kind and has_mod and FindingScopeSpecification.target_matches(target, rel)
		elif FindingScopeSpecification.target_matches(target, rel):
			r = True
		else:
			r = False if 'design' == kind and has_mod else (triggered or (not target)) and FindingScopeSpecification.__is_owned_or_unknown(finding, conversation_id, owners)
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	# @used-by :meth:`FindingScopeSpecification.__is_owned_or_unknown()`
	# @used-by :meth:`FindingScopeSpecification.__is_strictly_owned()`
	# @used-by :meth:`FindingScopeSpecification.__same_code_diff_round()`
	# @used-by :meth:`FindingScopeSpecification.__same_round()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def finding_owner(finding: Mapping[str, Any], owners: Mapping[str, Any]) -> str:
		return FindingScopeSpecification.__norm(finding.get('parent_id') or owners.get(str(finding.get('review_id') or '')))
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-08 "Harden unified design supersession and Round 2 convergence gates": https://github.com/dmitry-ai/harness/issues/616
	# 2026-12-17 "Supersede resolved findings on approved verdicts and auto-collect code_diff files in arch-prepare": https://github.com/dmitry-ai/harness/issues/771
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__update_approved_state()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_case_insensitive_module_matching_and_basename_coverage()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_dotfile_entrypoints_and_dockerfile_match_code_classifier()`
	# @used-by :meth:`test_arch_same_issue_worktree_supersession.ArchSameIssueWorktreeSupersessionTests.test_01_deleted_worktree_code_diff_findings_superseded_by_later_same_issue_approval()`
	@staticmethod
	def is_superseded_by_approval(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, covered_rels: Collection[str], owners: Mapping[str, Any], *, roots: Sequence[Path] | None=None, resolved_findings: Sequence[Mapping[str, Any]] | None=None) -> bool:
		kind = pkg.get('subject_kind')
		issue = FindingScopeSpecification.__norm(pkg.get('issue_url'))
		same_issue = FindingScopeSpecification.__norm(finding.get('issue_url')) == issue
		same_kind = finding.get('subject_kind') == kind
		same_scope = FindingScopeSpecification.__same_repo_scope(finding, pkg)
		has_covered = any((FindingScopeSpecification.__norm_rel(rel) for rel in covered_rels))
		repo_root = pkg.get('target_repo') or finding.get('target_repo')
		target_cov = FindingScopeSpecification.__is_module_target(finding.get('target')) and FindingScopeSpecification.__target_modules_covered(finding.get('target'), covered_rels, repo_root=repo_root)
		by_module = 'code_diff' == kind and same_kind and same_scope and same_issue and target_cov
		by_issue = bool(issue) and same_issue and same_kind and ('code_diff' != kind or (has_covered and same_scope and ((not FindingScopeSpecification.__is_module_target(finding.get('target'))) or FindingScopeSpecification.__is_test_target(finding.get('target')))))
		# 2026-12-14 "Enforce artifact-hash anti-ping-pong and guarded sibling supersession lifecycle": https://github.com/dmitry-ai/harness/issues/733
		from Df.Harness.Arch.ResolvedFindingSpecification import ResolvedFindingSpecification
		from Df.Harness.Arch.SiblingSupersessionSpecification import SiblingSupersessionSpecification
		f_owner = FindingScopeSpecification.finding_owner(finding, owners)
		by_sibling = SiblingSupersessionSpecification.supersedes(finding, pkg, parent_id, finding_owner=f_owner, target_covered=target_cov, roots=roots)
		return finding.get('subject_sha256') == pkg.get('subject_sha256') or by_module or by_issue or by_sibling or (bool(resolved_findings) and same_kind and same_scope and same_issue and ResolvedFindingSpecification.matches(finding, resolved_findings, same_owner=bool(f_owner) and FindingScopeSpecification.__norm(parent_id) == f_owner, target_matches_fn=FindingScopeSpecification.target_matches)) or FindingScopeSpecification.__same_round(finding, pkg, parent_id, owners) or FindingScopeSpecification.__same_code_diff_round(finding, pkg, parent_id, owners, covered_rels) or FindingScopeSpecification.__unified_design_supersedes(finding, pkg, covered_rels, roots)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.__update_rejected_state()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_02_design_finding_isolation_across_null_repo_and_disjoint_worktrees()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_review_store_collect_modules_preserves_dotfile_and_forwards_rejection_covered_rels()`
	@staticmethod
	def is_superseded_by_rejection(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, owners: Mapping[str, Any], *, covered_rels: Collection[str] | None=None) -> bool:
		return finding.get('subject_sha256') == pkg.get('subject_sha256') or FindingScopeSpecification.__same_round(finding, pkg, parent_id, owners) or FindingScopeSpecification.__same_code_diff_round(finding, pkg, parent_id, owners, covered_rels)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# 2026-12-05 "Scope design findings by worktree and add HALF_OPEN lite recovery": https://github.com/dmitry-ai/harness/issues/547
	# @used-by :meth:`Df.Harness.Arch.ConvergenceMetricsEvaluator.ConvergenceMetricsEvaluator.update_cycle_baseline()`
	# @used-by :meth:`Df.Harness.Arch.DeltaPinnedAudit.DeltaPinnedAudit.__is_in_scope_finding()`
	# @used-by :meth:`Df.Harness.Arch.DeltaPinnedAudit.DeltaPinnedAudit.classify_late_discoveries()`
	# @used-by :meth:`Df.Harness.Arch.DeltaPinnedAudit.DeltaPinnedAudit.compute_clean_module_hashes()`
	# @used-by :meth:`Df.Harness.Arch.DeltaPinnedAudit.DeltaPinnedAudit.has_new_in_changed()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_against_index()`
	# @used-by :meth:`Df.Harness.Arch.PivotSupersessionSpecification.PivotSupersessionSpecification.__matches_scope()`
	# @used-by :meth:`Df.Harness.Arch.ReviewInputProjector.ReviewInputProjector.__narrow_ast_manifest()`
	# @used-by :meth:`Df.Harness.Arch.ScopedBoundaryRulingSpecification.ScopedBoundaryRulingSpecification.__finding_matches_ruling()`
	# @used-by :meth:`FindingScopeSpecification.__is_rotation_remediating()`
	# @used-by :meth:`FindingScopeSpecification.__target_matches_any()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	# @used-by :meth:`test_arch_cross_issue_design_isolation.CrossIssueDesignIsolationTests.test_01_finding_scope_prefix_worktree_config_and_dotted_target_parsing()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_dotfile_entrypoints_and_dockerfile_match_code_classifier()`
	@staticmethod
	def target_matches(target: Any, rel: str | None) -> bool:
		rel_norm = FindingScopeSpecification.__norm_rel(rel)
		if not rel_norm:
			r = False
		else:
			groups = FindingScopeSpecification.__extract_target_groups(target)
			r = any((any((FindingScopeSpecification.__mod_matches_rel(cand, rel_norm) for cand in grp)) for grp in groups)) or FindingScopeSpecification.__norm_rel(target).casefold() == rel_norm.casefold()
		return r
