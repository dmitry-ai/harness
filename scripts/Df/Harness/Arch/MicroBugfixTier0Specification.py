# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.ResourceAtomicitySpecification import ResourceAtomicitySpecification
from Df.Harness.Arch.TriggerClassifier import TriggerClassifier
from agent_tools.tdd.classifier import classify_code_path
from agent_tools.tdd.enforcement import _git_head_text, _git_index_text
import difflib
# 2026-12-31
# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
# https://github.com/dmitry-ai/harness/issues/1589
class MicroBugfixTier0Specification:
	MAX_CHANGED_SLOC = 40
	MAX_PROD_FILES = 2
	__ALLOWED_REASON_PREFIXES = ('large_sloc_delta:', 'multi_file_production_change:')
	# 2026-12-31
	# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
	# https://github.com/dmitry-ai/harness/issues/1589
	# @used-by :meth:`MicroBugfixTier0Specification.__entry_texts()`
	@classmethod
	def __entry_atomicity_clean(cls, rel: str, head_txt: str, new_txt: str) -> bool:
		r = (not ResourceAtomicitySpecification.check_tracked_path(rel)) and (not ResourceAtomicitySpecification.check_raw_bytes(rel, new_txt.encode('utf-8')))
		if r and ResourceAtomicitySpecification.is_target_rel(rel):
			r = not ResourceAtomicitySpecification.filter_new(ResourceAtomicitySpecification.check_source(rel, new_txt), ResourceAtomicitySpecification.check_source(rel, head_txt))
		return r
	# 2026-12-31
	# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
	# https://github.com/dmitry-ai/harness/issues/1589
	# @used-by :meth:`MicroBugfixTier0Specification.is_satisfied()`
	@classmethod
	def __entry_texts(cls, repo: Path, entries: Sequence[Mapping[str, Any]], use_index: bool) -> list[str] | None:
		rels: list[str] = []
		total_sloc = 0
		ok = True
		for entry in entries:
			rel = str(entry.get('rel') or '').strip()
			if (not cls.__entry_trig_clean(rel, entry.get('trig') or {})) or (None is (pair := cls.__read_pair(repo, rel, use_index))):
				ok = False
				break
			head_txt, new_txt = pair
			total_sloc += cls.changed_sloc(head_txt, new_txt)
			if cls.MAX_CHANGED_SLOC < total_sloc or (not cls.__entry_atomicity_clean(rel, head_txt, new_txt)):
				ok = False
				break
			rels.append(rel)
		return rels if ok else None
	# 2026-12-31
	# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
	# https://github.com/dmitry-ai/harness/issues/1589
	# @used-by :meth:`MicroBugfixTier0Specification.__entry_texts()`
	@classmethod
	def __entry_trig_clean(cls, rel: str, trig: Mapping[str, Any]) -> bool:
		r = bool(rel) and (not cls.__is_cli_or_registry(rel)) and (not trig.get('regression_escalated')) and (not trig.get('added_classes')) and (not trig.get('added_cross_imports'))
		return r and all((str(reason).startswith(cls.__ALLOWED_REASON_PREFIXES) for reason in (trig.get('reasons') or ())))
	# 2026-12-31
	# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
	# https://github.com/dmitry-ai/harness/issues/1589
	# @used-by :meth:`MicroBugfixTier0Specification.__entry_trig_clean()`
	@staticmethod
	def __is_cli_or_registry(rel: str) -> bool:
		norm = rel.strip().replace('\\', '/').lstrip('./').lower()
		return '/cli/' in f'/{norm}' or any((norm.endswith(h.lower()) for h in TriggerClassifier.REGISTRY_PATH_HINTS))
	# 2026-12-31
	# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
	# https://github.com/dmitry-ai/harness/issues/1589
	# @used-by :meth:`MicroBugfixTier0Specification.__entry_texts()`
	@staticmethod
	def __read_pair(repo: Path, rel: str, use_index: bool) -> tuple[str, str] | None:
		head_txt = _git_head_text(repo, rel)
		new_txt = _git_index_text(repo, rel) if use_index else ((repo / rel).read_text(encoding='utf-8', errors='replace') if (repo / rel).is_file() else None)
		return None if None is head_txt or None is new_txt else (head_txt, new_txt)
	# 2026-12-31
	# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
	# https://github.com/dmitry-ai/harness/issues/1589
	# @used-by :meth:`MicroBugfixTier0Specification.changed_sloc()`
	@staticmethod
	def __sloc_lines(src: str) -> list[str]:
		return [ln.strip() for ln in (src or '').splitlines() if ln.strip() and (not ln.strip().startswith(('#', '//', '/*', '*')))]
	# 2026-12-31
	# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
	# https://github.com/dmitry-ai/harness/issues/1589
	# @used-by :meth:`MicroBugfixTier0Specification.__entry_texts()`
	@classmethod
	def changed_sloc(cls, head_txt: str, new_txt: str) -> int:
		sm = difflib.SequenceMatcher(None, cls.__sloc_lines(head_txt), cls.__sloc_lines(new_txt))
		return sum((max(i2 - i1, j2 - j1) for tag, i1, i2, j1, j2 in sm.get_opcodes() if 'equal' != tag))
	# 2026-12-31
	# "Add MicroBugfixTier0Specification for isolated Tier-0 bugfix clearance":
	# https://github.com/dmitry-ai/harness/issues/1589
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__verify_staged_design()`
	# @used-by tests/201–220/207.py::T207::t10
	@classmethod
	def is_satisfied(cls, repo: Path, entries: Sequence[Mapping[str, Any]], staged_paths: Sequence[str], *, use_index: bool=True) -> bool:
		has_test = any(('test' == classify_code_path(Path(p)) for p in staged_paths or ()))
		rels = cls.__entry_texts(repo, entries, use_index) if has_test and entries and cls.MAX_PROD_FILES >= len(entries) else None
		if None is rels:
			r = False
		else:
			from Df.Harness.Gate.StagedGates import StagedGates
			r = not StagedGates(repo, rels, use_index=use_index).verify_per_file()
		return r