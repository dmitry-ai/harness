# 2026-12-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.DesignProxyEvaluator import DesignProxyEvaluator
from Df.Harness.Arch.Enforcement import Enforcement
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.lib.path_template import dfh_is_linked
# 2026-12-28
# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
# https://github.com/dmitry-ai/harness/issues/1171
class DesignlessCodeDiffCapSpecification:
	MAX_DESIGNLESS_DIFF_SLOC = 450
	MAX_DESIGNLESS_PROD_FILES = 2
	# 2026-12-30
	# "Fix DesignlessCodeDiffCapSpecification ignoring unified_design flag":
	# https://github.com/dmitry-ai/harness/issues/1400
	MAX_UNIFIED_DESIGN_PROD_FILES = WorktreeAuditPolicy.MAX_WORKTREE_PROD_FILES
	__WAIVE_ASPECTS = ('gate.arch_audit',)
	__WAIVE_SURFACES = ('any', 'code_file', 'markdown_file')
	# 2026-12-30
	# "Fix DesignlessCodeDiffCapSpecification ignoring unified_design flag":
	# https://github.com/dmitry-ai/harness/issues/1400
	# @used-by :meth:`DesignlessCodeDiffCapSpecification.evaluate()`
	@classmethod
	def __cap_for(cls, is_uni: bool) -> tuple[int, str]:
		return (cls.MAX_UNIFIED_DESIGN_PROD_FILES, 'Unified') if is_uni else (cls.MAX_DESIGNLESS_PROD_FILES, 'Designless')
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :meth:`DesignlessCodeDiffCapSpecification.evaluate()`
	@classmethod
	def __has_covering_approved_design(cls, issue_url: str | None, root: Path | None, repo: Path | None) -> bool:
		norm_u = str(issue_url or '').strip().lower()
		if not norm_u or (None is root and None is repo):
			r = False
		else:
			idx, idx_roots = cls.__load_merged_index(root, repo)
			scoped = {norm_u, DesignProxyEvaluator.resolve_parent_issue_url(norm_u, idx_roots, repo).lower()}
			r = any((isinstance(v, Mapping) and 'design' == v.get('kind') and str(v.get('issue_url') or '').strip().lower() in scoped for v in (idx.get('approved_subjects') or {}).values()))
		return r
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :meth:`DesignlessCodeDiffCapSpecification.evaluate()`
	@classmethod
	def __is_waived(cls, repo: Path | None, root: Path | None, conversation_id: str | None) -> bool:
		r = False
		for base in dict.fromkeys((b for b in (root, repo) if None is not b)):
			pol = StageAdapter.resolve_live_policy(base, conversation_id=conversation_id)
			if pol.is_unrestricted() or any((pol.grants_aspect(aid, surf) for aid in cls.__WAIVE_ASPECTS for surf in cls.__WAIVE_SURFACES)):
				r = True
				break
		return r
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :meth:`DesignlessCodeDiffCapSpecification.__has_covering_approved_design()`
	@staticmethod
	def __load_merged_index(root: Path | None, repo: Path | None) -> tuple[dict[str, Any], list[Path]]:
		anchor = root if None is not root else repo
		if None is not anchor and RepoOwnerResolver.is_in_tempdir(anchor):
			cands = [p for b in dict.fromkeys((x for x in (root, repo) if None is not x)) for p in RepoOwnerResolver.index_paths_for_root(b)]
		else:
			cands = Enforcement.arch_index_paths(repo, root)
		unlinked = list(dict.fromkeys((p for p in cands if not dfh_is_linked(p))))
		return Enforcement.load_merged_index(unlinked) if unlinked else ({}, [anchor] if None is not anchor else [])
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :meth:`DesignlessCodeDiffCapSpecification.evaluate()`
	@classmethod
	def __measure_scope(cls, modules: Mapping[str, Any], ast_manifest: Mapping[str, Any], repo_p: Path | None) -> tuple[int, int]:
		prod_rels = sorted({norm for raw in modules if (norm := str(raw).strip().replace('\\', '/').lstrip('./')) and 'production' == CodeClassifier(norm).classify()})
		if not prod_rels:
			r = (0, 0)
		else:
			unit_cnt = WorktreeAuditPolicy.logical_unit_count(repo_p, prod_rels) if None is not repo_p and repo_p.is_dir() else len(prod_rels)
			r = (unit_cnt, cls.__total_diff_sloc(prod_rels, ast_manifest))
		return r
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :meth:`DesignlessCodeDiffCapSpecification.__measure_scope()`
	@staticmethod
	def __total_diff_sloc(prod_rels: Sequence[str], ast_manifest: Mapping[str, Any]) -> int:
		total = 0
		for rel in prod_rels:
			entry = ast_manifest.get(rel)
			if isinstance(entry, Mapping):
				if 'diff_sloc' in entry:
					total += int(entry.get('diff_sloc') or 0)
				elif 0 == int(entry.get('base_file_sloc') or 0):
					total += int(entry.get('file_sloc') or 0)
		return total
	# 2026-12-28
	# "Enforce DesignlessCodeDiffCapSpecification in PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1171
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.prepare_artifacts()`
	# @used-by tests/101–120/115.py::T115::t1
	# @used-by tests/101–120/115.py::T115::t2
	# @used-by tests/101–120/115.py::T115::t3
	# @used-by tests/101–120/115.py::T115::t8
	@classmethod
	def evaluate(cls, kind: str, modules: Mapping[str, Any], ast_manifest: Mapping[str, Any], ctx: Mapping[str, Any] | None=None) -> list[str]:
		if 'code_diff' != kind:
			r: list[str] = []
		else:
			c = ctx if isinstance(ctx, Mapping) else {}
			repo_p = Path(c['repo']).resolve() if None is not c.get('repo') else None
			root_p = Path(c['root']).resolve() if None is not c.get('root') else None
			unit_cnt, diff_sloc = cls.__measure_scope(modules, ast_manifest, repo_p)
			# 2026-12-30
			# "Fix DesignlessCodeDiffCapSpecification ignoring unified_design flag":
			# https://github.com/dmitry-ai/harness/issues/1400
			max_files, label = cls.__cap_for(True is c.get('unified_design'))
			if max_files >= unit_cnt and cls.MAX_DESIGNLESS_DIFF_SLOC >= diff_sloc:
				r = []
			elif cls.__is_waived(repo_p, root_p, c.get('conversation_id')) or cls.__has_covering_approved_design(c.get('issue_url'), root_p, repo_p):
				r = []
			else:
				r = [f'DESIGNLESS_CODE_DIFF_CAP_EXCEEDED: {label} code_diff exceeds cap ({unit_cnt}/{max_files} logical production units, {diff_sloc}/{cls.MAX_DESIGNLESS_DIFF_SLOC} diff_sloc) without a covering APPROVED design receipt; approve arch-prepare --kind design on the parent issue first and decompose into bounded subtask slices.']
		return r
