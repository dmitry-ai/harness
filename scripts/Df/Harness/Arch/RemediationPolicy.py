# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path
from typing import Any
import hashlib
import os
class RemediationPolicy:
	COMPACTION_ROTATION_THRESHOLD = 2
	DESIGN_SPLIT_THRESHOLD = 8
	MAX_ROTATIONS = 1
	# @used-by :meth:`RemediationPolicy.decide()`
	@staticmethod
	def __build_ledger(entry: Mapping[str, Any], thrash_reasons: Sequence[str], repeat_set: Collection[str], regression_set: Collection[str]) -> dict[str, Any]:
		return {'artifact_key': entry.get('artifact_key'), 'thrash_reasons': list(thrash_reasons), 'unresolved_signatures': sorted(repeat_set), 'regression_signatures': sorted(regression_set), 'tried_hashes': list(entry.get('seen_artifact_hashes') or ())[-8:], 'last_review_id': entry.get('last_review_id')}
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__commit_needs_changes_state()`
	@staticmethod
	def decide(entry: Mapping[str, Any], *, kind: str, participant_count: int, audit_clusters: Sequence[Sequence[str]], thrash_reasons: Sequence[str], repeat_set: Collection[str], regression_set: Collection[str], repo: Path | None=None) -> dict[str, Any]:
		ledger = RemediationPolicy.__build_ledger(entry, thrash_reasons, repeat_set, regression_set)
		epoch = int(entry.get('rotation_epoch') or 0)
		if RemediationPolicy.MAX_ROTATIONS <= epoch:
			r: dict[str, Any] = {'state': 'HARD_BLOCKED', 'action': 'blocked_report', 'anti_repeat_ledger': ledger, 'message': 'Post-rotation thrashing detected; stop retrying and prepare a structured --blocked-report with the Anti-Repeat Ledger.'}
		elif 'design' == kind and RemediationPolicy.DESIGN_SPLIT_THRESHOLD < participant_count:
			r = {'state': 'CONTEXT_ROTATION_REQUIRED', 'action': 'split_design_into_child_tasks', 'suggested_clusters': [list(c) for c in audit_clusters], 'anti_repeat_ledger': ledger, 'message': 'Split oversized design (> 8 modules) into bounded child tasks (<= 8 modules) or rotate to a clean context with the Anti-Repeat Ledger.'}
		elif 'code_diff' == kind:
			r = {'state': 'CONTEXT_ROTATION_REQUIRED', 'action': 'add_red_first_test_or_rotate', 'blocked_test_fingerprint': RemediationPolicy.test_suite_fingerprint(repo), 'anti_repeat_ledger': ledger, 'message': 'Worktree files remain editable; add or update a behavioral Red-First test under tests/ to auto-unblock arch-prepare, or rotate once to a clean context with the Anti-Repeat Ledger.'}
		else:
			r = {'state': 'CONTEXT_ROTATION_REQUIRED', 'action': 'autonomous_context_rotation', 'anti_repeat_ledger': ledger, 'message': 'Rotate once to a clean context carrying the Anti-Repeat Ledger without re-submitting tried artifact hashes.'}
		return r
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.__check_unblock_condition()`
	@staticmethod
	def has_new_behavioral_test(repo: Path | None, prev_fingerprint: str) -> bool:
		cur = RemediationPolicy.test_suite_fingerprint(repo)
		return bool(cur) and cur != str(prev_fingerprint or '')
	# @used-by :meth:`Df.Harness.Arch.ConvergenceLedger.ConvergenceLedger.check_prepare_allowed()`
	# @used-by :meth:`test_arch_epistemic_convergence.EpistemicConvergenceTests.test_04_design_split_and_compaction_guard()`
	@staticmethod
	def should_rotate_for_compaction(compaction_count: int) -> bool:
		return RemediationPolicy.COMPACTION_ROTATION_THRESHOLD <= int(compaction_count or 0)
	# @used-by :meth:`RemediationPolicy.decide()`
	# @used-by :meth:`RemediationPolicy.has_new_behavioral_test()`
	@staticmethod
	def test_suite_fingerprint(repo: Path | None) -> str:
		r = ''
		if None is not repo:
			tests_dir = Path(repo).resolve() / 'tests'
			if tests_dir.is_dir():
				h = hashlib.sha256()
				found = False
				for dirpath, dirnames, filenames in os.walk(tests_dir):
					dirnames[:] = sorted((d for d in dirnames if '__pycache__' != d and (not d.startswith('.'))))
					for fn in sorted(filenames):
						if fn.endswith('.py'):
							fp = Path(dirpath) / fn
							rel = fp.relative_to(tests_dir).as_posix()
							h.update(f'{rel}\0'.encode('utf-8'))
							h.update(fp.read_bytes())
							found = True
				r = h.hexdigest() if found else ''
		return r
