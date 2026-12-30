# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-30
# "Key cross-revision review finding tracking by requests and operation":
# https://github.com/dmitry-ai/harness/issues/1313
from Df.Core.lib.sha256 import df_sha256
from agent_tools.research import inside
import json
REVIEW_SCHEMA = 2
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class SignificantFindingScanner:
	# @used-by :meth:`Df.Harness.Review.QuorumEvaluator.QuorumEvaluator.significant_findings()`
	def __init__(self, root, state: dict, evaluator, subject: str | dict) -> None:
		self.__root = root
		self.__state = state
		self.__evaluator = evaluator
		self.__subject = subject
	# @used-by :meth:`Df.Harness.Review.QuorumEvaluator.QuorumEvaluator.significant_findings()`
	def has_significant(self) -> bool:
		r = False
		for entry in self.__state['reviews']:
			# 2026-12-30
			# "Key cross-revision review finding tracking by requests and operation":
			# https://github.com/dmitry-ai/harness/issues/1313
			if REVIEW_SCHEMA == entry.get('schema_version') and self.__evaluator.matches_scope(entry, self.__subject, root=self.__root):
				rep_p = inside(self.__root, entry['report'])
				same_subj = isinstance(self.__subject, str) or entry.get('subject_sha256') == self.__subject.get('subject_sha256')
				if (self.__evaluator.entry_proof_current(entry) if same_subj else SignificantFindingScanner.__report_digest_valid(rep_p, entry)):
					report = json.loads(rep_p.read_text(encoding='utf-8'))
					if any((f.get('severity') in ('significant', 'critical') for f in report.get('findings', []))):
						r = True
						break
		return r
	# 2026-12-30
	# "Key cross-revision review finding tracking by requests and operation":
	# https://github.com/dmitry-ai/harness/issues/1313
	# @used-by :meth:`SignificantFindingScanner.has_significant()`
	@staticmethod
	def __report_digest_valid(rep_p, entry: dict) -> bool:
		r = False
		if rep_p.is_file():
			expected = (entry.get('proof') or {}).get(entry.get('report'))
			r = (not expected) or df_sha256(rep_p.read_bytes()) == expected
		return r
