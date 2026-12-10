# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from functools import cache
from pathlib import Path
import re
# 2026-12-10 "Reject blocked reports that blame a local Harness defect": https://github.com/dmitry-ai/harness/issues/672
# 2026-12-10 "Close the external-word and component-list holes in the local Harness defect blocker": https://github.com/dmitry-ai/harness/issues/672
class LocalHarnessDefectBlockerSpecification:
	__BROAD = re.compile(r'\b\w+(?:Error|Exception)\b|(?i:\bTraceback\b|\bregression\b|\bnot\s+loaded\b|\u0441\u043b\u0435\u0442\u0435\u043b\w*|\u0441\u043b\u043e\u043c\u0430\u043d\w*|\u043d\u0435\s+\u0437\u0430\u0433\u0440\u0443\u0436\u0435\u043d\w*|\u0440\u0435\u0433\u0440\u0435\u0441\u0441\u0438\w*|\u043d\u0435\u043e\u0431\u0440\u0430\u0431\u043e\u0442\u0430\u043d\u043d\w*)')
	__CAMEL = re.compile(r'\b[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+\b')
	__NARROW = re.compile(r'(?i:PermissionError|ImportError|ModuleNotFoundError|FileNotFoundError|\bTraceback\b|\bregression\b|\bnot\s+loaded\b|\u0441\u043b\u0435\u0442\u0435\u043b\w*|\u0441\u043b\u043e\u043c\u0430\u043d\w*|\u043d\u0435\s+\u0437\u0430\u0433\u0440\u0443\u0436\u0435\u043d\w*|\u0440\u0435\u0433\u0440\u0435\u0441\u0441\u0438\w*)')
	__STRONG = re.compile(r'(?i:\bDf[./\\]Harness\b|\bM-2[AB]\b|\bbrowser_extension\b)')
	__WEAK = re.compile(r'(?i:\bagent_tools\b)')
	__WEAK_SCRIPT = re.compile(r'(?i:\bdf_\w+\.py\b)')
	__WINDOW = 240
	# @used-by :meth:`LocalHarnessDefectBlockerSpecification.__paragraph_hit()`
	@staticmethod
	def __near(components: list, signatures: list) -> tuple | None:
		return next(((c[1], s[1]) for c in components for s in signatures if LocalHarnessDefectBlockerSpecification.__WINDOW >= abs(c[0] - s[0])), None)
	# @used-by :meth:`LocalHarnessDefectBlockerSpecification.__paragraph_hit()`
	@staticmethod
	def __spans(pattern: re.Pattern, text: str, *, keep=None) -> list:
		return [(m.start(), m.group(0)) for m in pattern.finditer(text) if None is keep or m.group(0) in keep]
	# @used-by :meth:`LocalHarnessDefectBlockerSpecification.__paragraph_hit()`
	@staticmethod
	@cache
	def __stems() -> frozenset:
		root = Path(__file__).resolve().parents[1]
		return frozenset((p.stem for p in root.rglob('*.py') if LocalHarnessDefectBlockerSpecification.__CAMEL.fullmatch(p.stem)))
	# @used-by :meth:`LocalHarnessDefectBlockerSpecification.issue()`
	@staticmethod
	def __paragraph_hit(text: str) -> tuple | None:
		cls = LocalHarnessDefectBlockerSpecification
		strong = cls.__spans(cls.__CAMEL, text, keep=cls.__stems()) + cls.__spans(cls.__STRONG, text)
		weak = cls.__spans(cls.__WEAK, text) + cls.__spans(cls.__WEAK_SCRIPT, text) + [(m.start(), 'harness.py') for m in re.finditer(re.escape('harness.py'), text, re.IGNORECASE)]
		return cls.__near(strong, cls.__spans(cls.__BROAD, text)) or cls.__near(weak, cls.__spans(cls.__NARROW, text))
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._local_defect_blocker_issue()`
	# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_04_external_causes_and_generic_failure_words_are_not_local_defects()`
	# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_06_external_words_never_exempt_a_local_exception()`
	# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_07_any_harness_class_or_path_with_an_exception_is_a_local_defect()`
	# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_08_a_wrapped_paragraph_is_checked_as_one_unit_and_client_errors_stay_accepted()`
	@staticmethod
	def issue(prose: str) -> str | None:
		hit = next((h for para in re.split(r'\n\s*\n', prose or '') for h in [LocalHarnessDefectBlockerSpecification.__paragraph_hit(' '.join(para.split()))] if h), None)
		return None if None is hit else 'EXEC-1 / FILE-3 blocked-report: a local Harness defect (' + (hit[0] + ' ... ' + hit[1])[:60].strip() + ') is not an external blocker; open an issue, fix the tool in an isolated worktree with Red-First tests, run install-global, and finish the original task without asking the user to run commands'
