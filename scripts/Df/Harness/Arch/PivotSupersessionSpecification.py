# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
from __future__ import annotations
from collections.abc import Mapping, Sequence
from typing import Any
from Df.Harness.Arch.ConvergenceLedger import ConvergenceLedger
from Df.Harness.Arch.FindingScopeSpecification import FindingScopeSpecification
class PivotSupersessionSpecification:
	SUPERSEDED_STATUS = 'superseded_by_pivot'
	# @used-by :meth:`PivotSupersessionSpecification.apply_pivot_supersession()`
	@staticmethod
	def __matches_scope(finding: Mapping[str, Any], *, artifact_key: str, issue_url: str | None, target_repo: str | None, modules: Sequence[str]) -> bool:
		norm_iss = str(issue_url or '').strip().lower()
		f_iss = str(finding.get('issue_url') or '').strip().lower()
		norm_repo = PivotSupersessionSpecification.__norm_repo(target_repo)
		f_repo = PivotSupersessionSpecification.__norm_repo(finding.get('target_repo'))
		f_key = ConvergenceLedger.artifact_key(finding.get('issue_url'), str(finding.get('subject_kind') or 'design'), target_repo=finding.get('target_repo'))
		scope_ok = f_key.casefold() == str(artifact_key or '').strip().casefold() and f_iss == norm_iss and f_repo == norm_repo
		tgt_ok = any((FindingScopeSpecification.target_matches(finding.get('target'), mod) for mod in modules))
		return 'open' == finding.get('status') and scope_ok and tgt_ok
	# @used-by :meth:`PivotSupersessionSpecification.__matches_scope()`
	@staticmethod
	def __norm_repo(value: Any) -> str:
		return str(value or '').strip().replace('\\', '/').rstrip('/').casefold()
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__apply_pivot_commit()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_01_pivot_supersession_marks_deleted_and_reset_module_findings_non_blocking()`
	# @used-by :meth:`test_arch_pivot_supersession_and_boundary_ruling.ArchPivotSupersessionAndBoundaryRulingTests.test_06_r1_r2_delta_composition_pivot_scope_and_remediation()`
	@staticmethod
	def apply_pivot_supersession(index: dict[str, Any], *, artifact_key: str, issue_url: str | None, target_repo: str | None=None, removed_modules: Sequence[str]=(), reset_modules: Sequence[str]=(), pivot_id: str) -> list[str]:
		modules = [str(m).strip() for m in (*removed_modules, *reset_modules) if str(m or '').strip()]
		changed: list[str] = []
		if modules and str(artifact_key or '').strip():
			for finding in index.get('open_findings') or ():
				if isinstance(finding, dict) and PivotSupersessionSpecification.__matches_scope(finding, artifact_key=artifact_key, issue_url=issue_url, target_repo=target_repo, modules=modules):
					finding['status'] = PivotSupersessionSpecification.SUPERSEDED_STATUS
					finding['superseded_by_pivot_id'] = str(pivot_id)
					finding['superseded_artifact_key'] = str(artifact_key)
					changed.append(str(finding.get('id') or ''))
		return changed
