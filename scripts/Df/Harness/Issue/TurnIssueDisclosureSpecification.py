# 2026-12-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-02 "Implement TurnIssueDisclosureSpecification and bidirectional DOC-5 issue completeness": https://github.com/dmitry-ai/harness/issues/515
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Issue.EvidenceWorkspace import EvidenceWorkspace
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
import re
class TurnIssueDisclosureSpecification:
	__MUTATING_ACTIONS = frozenset({'close', 'comment', 'create', 'edit'})
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.audit()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_turn_issue_disclosure_specification_rejects_omitted_mutations_and_allows_fetch_or_disclosed()`
	def __init__(self, turn_issues: dict[str, dict[str, Any]], response: str | None, *, root: Path | None=None, candidate_repos: list[Path] | tuple[Path, ...]=()) -> None:
		self.__turn_issues = turn_issues if isinstance(turn_issues, dict) else {}
		self.__response = response
		self.__root = Path(root).resolve() if None is not root else None
		self.__candidate_repos = tuple(candidate_repos or ())
	# @used-by :meth:`TurnIssueDisclosureSpecification.validate()`
	@staticmethod
	def __is_disclosed(prose: str, slug: str, num: int) -> bool:
		esc = re.escape(slug)
		url_pat = rf'https://github\.com/{esc}/issues/{int(num)}(?!\d)'
		short_pat = rf'(?<![A-Za-z0-9_.-]){esc}#{int(num)}(?!\d)'
		return bool(re.search(url_pat, prose, re.I) or re.search(short_pat, prose, re.I))
	# @used-by :meth:`TurnIssueDisclosureSpecification.validate()`
	@classmethod
	def __mutating_actions(cls, info: dict[str, Any]) -> list[str]:
		raw = [str(a).strip().lower() for a in (info.get('actions') or ()) if a]
		last = str(info.get('last_action') or '').strip().lower()
		if last and last not in raw:
			raw.append(last)
		return sorted({a for a in raw if a in cls.__MUTATING_ACTIONS})
	# @used-by :meth:`Df.Harness.Issue.TurnAuditor.TurnAuditor.audit()`
	# @used-by :meth:`test_turn_issue_disclosure.TurnIssueDisclosureTests.test_turn_issue_disclosure_specification_rejects_omitted_mutations_and_allows_fetch_or_disclosed()`
	def validate(self) -> list[str]:
		r: list[str] = []
		if isinstance(self.__response, str) and self.__response.strip() and self.__turn_issues:
			prose = HeaderRenderer.strip_leading(self.__response)
			for url, info in sorted(self.__turn_issues.items()):
				mut_acts = self.__mutating_actions(info) if isinstance(info, dict) else []
				if not mut_acts:
					continue
				slug, num = (str(info.get('repo') or '').strip(), int(info['number']))
				if slug and (not self.__is_disclosed(prose, slug, num)):
					eff_st = (EvidenceWorkspace.evidence_issue_state(self.__root, slug, num, self.__candidate_repos) if None is not self.__root else None) or info.get('state') or 'open'
					acts_s = ', '.join(mut_acts)
					r.append(f'EXEC-5 / UNDISCLOSED_TURN_ISSUE: Active turn mutated GitHub issue {url} ({acts_s}, state={eff_st}) without disclosing it in the response prose')
		return r
