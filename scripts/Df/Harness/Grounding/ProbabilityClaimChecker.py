# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import re
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
_EQUALITY_RE = re.compile('(?i)равн\\w*\\s+(?:процент\\w*|вероятност\\w*|оценк\\w*)|равновероят\\w*|equal\\s+(?:probabilit\\w*|likelihood\\w*|percentage\\w*)|50\\s*[/—–:-]\\s*50')
_IGNORANCE_RE = re.compile('(?i)отсутств\\w*\\s+(?:доказатель\\w*\\s+)?(?:основан\\w*|данн\\w*|свидетельств\\w*)|не\\s+(?:зна\\w*|нахожу\\s+основан\\w*)|(?:lack|absence)\\s+of\\s+(?:evidentiary\\s+)?(?:basis|data|evidence|information)|no\\s+(?:evidentiary\\s+)?(?:basis|evidence)')
_LINK_RE = re.compile('(?i)означа\\w*|следоват\\w*|поэтому|потому\\s+что|поскольку|because|therefore|implies|mean\\w*')
_NEGATION_RE = re.compile('(?i)\\b(?:не\\s+(?:означа\\w*|доказыва\\w*|устанавлива\\w*|следу\\w*)|does\\s+not|cannot\\s+(?:establish|prove|imply))\\b')
class ProbabilityClaimChecker:
	# @used-by :func:`agent_tools.causal_checks.unsupported_probability_claims()`
	def __init__(self, text: str) -> None:
		self.__text = text
	# @used-by :func:`agent_tools.causal_checks.unsupported_probability_claims()`
	def check(self) -> list[str]:
		from Df.Harness.lib.text_core import dfh_scan
		r: list[str] = []
		for line in (ln for ln in dfh_scan(self.__text) if 'prose' == ln.kind):
			value = re.sub('\\[[^\\]]*\\]\\([^)]*\\)', ' ', re.sub('`[^`]*`|«[^»]*»|"[^"\\n]*"', ' ', line.raw))
			if (not _NEGATION_RE.search(value)) and _EQUALITY_RE.search(value) and _IGNORANCE_RE.search(value) and _LINK_RE.search(value):
				r.append(f'CAUSAL-PROBABILITY:{line.no}: absence of discriminating evidence does not establish equal probabilities; state the prior/basis or leave the cause unresolved')
		return r
