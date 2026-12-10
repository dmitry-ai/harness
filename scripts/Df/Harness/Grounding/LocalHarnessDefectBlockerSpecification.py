# 2026-12-10 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import re
# 2026-12-10 "Reject blocked reports that blame a local Harness defect": https://github.com/dmitry-ai/harness/issues/672
class LocalHarnessDefectBlockerSpecification:
	__COMPONENT = r'(?:GuardedCdp|PreflightChecker|TabCreator|CdpBypassGate|M-2A|browser_extension|harness\.py|df_text\.py)'
	__EXTERNAL = re.compile(r'(?i)\b(?:captcha|cloudflare|turnstile|40[13]|429|log\s*in|login|credential\w*|password|2fa|rate[\s-]+limit\w*)\b|\u043a\u0430\u043f\u0447|\u043b\u043e\u0433\u0438\u043d|\u043f\u0430\u0440\u043e\u043b')
	__SIGNATURE = r'(?:PermissionError|ImportError|ModuleNotFoundError|FileNotFoundError|Traceback|regression|not\s+loaded|\u0441\u043b\u0435\u0442\u0435\u043b\w*|\u0441\u043b\u043e\u043c\u0430\u043d\w*|\u043d\u0435\s+\u0437\u0430\u0433\u0440\u0443\u0436\u0435\u043d\w*|\u0440\u0435\u0433\u0440\u0435\u0441\u0441\u0438\w*)'
	__PATTERN = re.compile(r'(?i)\b' + __COMPONENT + r'\b[^\n]{0,120}\b' + __SIGNATURE + r'|\b' + __SIGNATURE + r'\b[^\n]{0,120}\b' + __COMPONENT + r'\b')
	# @used-by :func:`Df.Harness.lib.blocked_report_ops._local_defect_blocker_issue()`
	# @used-by :meth:`test_blocked_report_local_defect.BlockedReportLocalDefectTests.test_04_external_causes_and_generic_failure_words_are_not_local_defects()`
	@staticmethod
	def issue(prose: str) -> str | None:
		hit = next((m for line in (prose or '').splitlines() if not LocalHarnessDefectBlockerSpecification.__EXTERNAL.search(line) for m in [LocalHarnessDefectBlockerSpecification.__PATTERN.search(line)] if m), None)
		return None if None is hit else 'EXEC-1 / FILE-3 blocked-report: a local Harness defect (' + hit.group(0)[:60].strip() + ') is not an external blocker; open an issue, fix the tool in an isolated worktree with Red-First tests, run install-global, and finish the original task without asking the user to run commands'
