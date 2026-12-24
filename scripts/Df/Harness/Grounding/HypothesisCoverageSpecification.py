# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Enforce HypothesisCoverageSpec traceability and multi-issue problem metadata": https://github.com/dmitry-ai/harness/issues/455
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Grounding.ProblemIssueSpecification import ProblemIssueSpecification
from Df.Harness.Meta.HeaderRenderer import HeaderRenderer
from Df.Harness.lib.issue_turn import dfh_load_issue_record
import re
class HypothesisCoverageSpecification:
	__ALPHA_RE = re.compile(r'[A-Za-z]')
	__BACKTICK_RE = re.compile(r'`([^`\n]{2,120})`')
	__CAMEL_RE = re.compile(r'\b[A-Z][a-z]+[A-Z][A-Za-z0-9]*\b')
	__CYR_RE = re.compile(r'[\u0400-\u04ff]')
	__CYR_WORD_RE = re.compile(r'[\u0400-\u04ff]{5,}')
	__GENERIC_BACKTICKS = frozenset({'code', 'false', 'html', 'json', 'null', 'text', 'true', 'yaml'})
	__HYPHEN_ID_RE = re.compile(r'\b[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+\b')
	__LATIN_CAP_RE = re.compile(r'\b[A-Z][A-Za-z0-9]{4,}\b')
	__LATIN_WORD_RE = re.compile(r'\b[A-Za-z]{5,}\b')
	__LINK_RE = re.compile(r'\[([^\]]*)\]\([^)]+\)|https?://\S+', re.I)
	__PATH_RE = re.compile(r'(?<![A-Za-z0-9_])(?:[A-Za-z0-9_.-]+/)+[A-Za-z0-9_.-]+(?![A-Za-z0-9_])|\b[A-Za-z][A-Za-z0-9_.-]*\.(?:py|php|js|ts|jsx|tsx|java|go|rs|json|yaml|yml|toml|md|sh|ps1|xml|sql)\b')
	__SNAKE_RE = re.compile(r'\b[A-Za-z][A-Za-z0-9]*_[A-Za-z0-9_]+\b')
	__STOP_CYR = frozenset({'\u0431\u043e\u043b\u0435\u0435', '\u0431\u0443\u0434\u0435\u0442', '\u0432\u043e\u043f\u0440\u043e\u0441', '\u0432\u0441\u0435\u0433\u043e', '\u0434\u0430\u043d\u043d\u044b\u0439', '\u0434\u0435\u0444\u0435\u043a\u0442', '\u0437\u0430\u0434\u0430\u0447\u0430', '\u0437\u0430\u043f\u0438\u0441\u044c', '\u0438\u043c\u0435\u043d\u043d\u043e', '\u043a\u0430\u0436\u0434\u044b\u0439', '\u043a\u043e\u0433\u0434\u0430', '\u043a\u0440\u043e\u043c\u0435', '\u043b\u044e\u0431\u043e\u0439', '\u043c\u0435\u0436\u0434\u0443', '\u043c\u0435\u0442\u043e\u0434', '\u043c\u043e\u0436\u0435\u0442', '\u043c\u043e\u0436\u043d\u043e', '\u043d\u0430\u043b\u0438\u0447\u0438\u0435', '\u043d\u0430\u0448\u0435\u0433\u043e', '\u043d\u0435\u043b\u044c\u0437\u044f', '\u043d\u043e\u0432\u044b\u0439', '\u043e\u0431\u0449\u0438\u0439', '\u043e\u0434\u043d\u0430\u043a\u043e', '\u043e\u0441\u043d\u043e\u0432\u043d', '\u043e\u0442\u0441\u0443\u0442\u0441\u0442\u0432', '\u043e\u0448\u0438\u0431\u043a', '\u043f\u0435\u0440\u0435\u0434', '\u043f\u043e\u0441\u043b\u0435', '\u043f\u043e\u0442\u043e\u043c\u0443', '\u043f\u043e\u0447\u0435\u043c\u0443', '\u043f\u0440\u0438\u0447\u0438\u043d', '\u043f\u0440\u043e\u0431\u043b\u0435\u043c', '\u043f\u0440\u043e\u0432\u0435\u0440\u043a', '\u043f\u0440\u043e\u0441\u0442\u043e', '\u0440\u0430\u0431\u043e\u0442\u0430', '\u0440\u0435\u0436\u0438\u043c', '\u0440\u0435\u0448\u0435\u043d\u0438', '\u0441\u0430\u043c\u043e\u043c', '\u0441\u0432\u043e\u0435\u0439', '\u0441\u0434\u0435\u043b\u0430\u0442', '\u0441\u0435\u0439\u0447\u0430\u0441', '\u0441\u0438\u0441\u0442\u0435\u043c', '\u0441\u043b\u0443\u0447\u0430', '\u0441\u043f\u0438\u0441\u043e\u043a', '\u0441\u043f\u043e\u0441\u043e\u0431', '\u0441\u0442\u0430\u0442\u0443\u0441', '\u0442\u0430\u043a\u0436\u0435', '\u0442\u0430\u043a\u043e\u0439', '\u0442\u0435\u043a\u0443\u0449', '\u0442\u043e\u0433\u0434\u0430', '\u0442\u043e\u043b\u044c\u043a\u043e', '\u0443\u0440\u043e\u0432\u043d', '\u0444\u0430\u043a\u0442\u043e\u0440', '\u0446\u0435\u043b\u043e\u043c', '\u0447\u0435\u0440\u0435\u0437', '\u0447\u0442\u043e\u0431\u044b', '\u044d\u0444\u0444\u0435\u043a\u0442'})
	__STOP_LATIN = frozenset({'about', 'above', 'after', 'again', 'against', 'agent', 'agents', 'analysis', 'because', 'before', 'being', 'below', 'between', 'cause', 'check', 'checks', 'could', 'defect', 'during', 'error', 'every', 'failure', 'first', 'found', 'given', 'harness', 'issue', 'issues', 'leading', 'local', 'missing', 'model', 'module', 'never', 'other', 'output', 'primary', 'problem', 'report', 'result', 'second', 'section', 'should', 'since', 'source', 'stage', 'state', 'still', 'system', 'their', 'there', 'these', 'third', 'those', 'through', 'under', 'using', 'valid', 'where', 'which', 'while', 'without', 'would'})
	# @used-by :meth:`HypothesisCoverageSpecification.__is_covered()`
	@classmethod
	def __anchor_matches(cls, anchor: str, corpus: str) -> bool:
		cand = [anchor]
		if '/' in anchor or '.' in anchor:
			stem = Path(anchor).stem
			if 3 <= len(stem) and cls.__ALPHA_RE.search(stem):
				cand.append(stem)
		return any((cls.__word_present(tok, corpus) for tok in cand))
	# @used-by :meth:`HypothesisCoverageSpecification.__tier1_anchors()`
	@classmethod
	def __append_named_latin(cls, plain: str, out: list[str]) -> None:
		has_cyr = bool(cls.__CYR_RE.search(plain))
		pat = cls.__LATIN_WORD_RE if has_cyr else cls.__LATIN_CAP_RE
		for m in pat.finditer(plain):
			tok = m.group(0)
			if (has_cyr or 0 < m.start()) and tok.lower() not in cls.__STOP_LATIN and tok not in out:
				out.append(tok)
	# @used-by :meth:`HypothesisCoverageSpecification.__tier1_anchors()`
	# @used-by :meth:`HypothesisCoverageSpecification.__tier2_anchors()`
	@classmethod
	def __backtick_anchors(cls, text: str) -> list[str]:
		out: list[str] = []
		for raw in cls.__BACKTICK_RE.findall(text or ''):
			tok = raw.strip().strip('.,;:()[]{}<>')
			if 3 <= len(tok) and cls.__ALPHA_RE.search(tok) and tok.lower() not in cls.__GENERIC_BACKTICKS and tok not in out:
				out.append(tok)
		return out
	# @used-by :meth:`HypothesisCoverageSpecification.__is_covered()`
	@classmethod
	def __clean_heading(cls, hyp: dict[str, Any]) -> str:
		head = re.sub(r'^\s*(?:#{1,6}\s+|[-*+]\s+)?(?:(?:\d+(?:\.\d+)*[.)]?|[IVX\u2160-\u216f]+[.)])\s+)?', '', str(hyp.get('label') or '').strip())
		head = re.sub(r'^(?:[*_]+\s*)*', '', head)
		head = re.sub(r'^(?:hypothesis|\u0433\u0438\u043f\u043e\u0442\u0435\u0437\u0430|\u043f\u0440\u0438\u0447\u0438\u043d\u0430)\s+', '', head, flags=re.I)
		head = re.sub(r'^(?:[*_]+\s*)*', '', head)
		for variant in cls.__id_variants(str(hyp.get('id') or '')):
			updated = re.sub(rf'^(?:`{re.escape(variant)}`|{re.escape(variant)}(?![A-Za-z0-9_\u0400-\u04ff]))[*_]*[\s.:\u2014\u2013-]*[*_]*', '', head, flags=re.I).strip()
			if updated != head:
				head = updated
				break
		return re.sub(r'^(?:[*_]+\s*)+', '', head).strip()
	# @used-by :meth:`HypothesisCoverageSpecification.__tier3_anchors()`
	@classmethod
	def __cyrillic_stems(cls, text: str) -> list[str]:
		out: list[str] = []
		for word in cls.__CYR_WORD_RE.findall((text or '').lower()):
			if not any((word.startswith(st) for st in cls.__STOP_CYR)):
				stem = word[:5] if 6 <= len(word) else word[:4]
				if stem not in out:
					out.append(stem)
		return out
	# @used-by :meth:`HypothesisCoverageSpecification.__clean_heading()`
	# @used-by :meth:`HypothesisCoverageSpecification.__is_covered()`
	@staticmethod
	def __id_variants(hid: str) -> tuple[str, ...]:
		clean = str(hid or '').strip()
		if not clean:
			r: tuple[str, ...] = ()
		elif clean[0] in ('H', 'h'):
			r = (clean, '\u0413' + clean[1:])
		elif clean[0] in ('\u0413', '\u0433'):
			r = (clean, 'H' + clean[1:])
		else:
			r = (clean,)
		return r
	# @used-by :meth:`HypothesisCoverageSpecification.validate()`
	@classmethod
	def __is_covered(cls, hyp: dict[str, Any], corpus: str) -> bool:
		variants = cls.__id_variants(str(hyp.get('id') or ''))
		if any((cls.__word_present(v, corpus) for v in variants)):
			r = True
		else:
			head = cls.__clean_heading(hyp)
			id_cf = {v.casefold() for v in variants}
			t1 = [a for a in cls.__tier1_anchors(head) if a.casefold() not in id_cf]
			if t1:
				r = any((cls.__anchor_matches(a, corpus) for a in t1))
			else:
				t2 = cls.__tier2_anchors(str(hyp.get('essence') or ''))
				if t2:
					r = any((cls.__anchor_matches(a, corpus) for a in t2))
				else:
					t3, is_cyr = cls.__tier3_anchors(head, corpus)
					r = True if not t3 else any(((a in corpus) if is_cyr else cls.__word_present(a, corpus) for a in t3))
		return r
	# @used-by :meth:`HypothesisCoverageSpecification.validate()`
	@staticmethod
	def __leading_hypotheses(hyps: list[dict[str, Any]]) -> list[dict[str, Any]]:
		scored = [float(h['score_pct']) for h in hyps if None is not h.get('score_pct')]
		top = max(scored) if scored else 0.0
		return [h for h in hyps if None is not h.get('score_pct') and (50.0 <= float(h['score_pct']) or float(h['score_pct']) >= top)]
	# @used-by :meth:`HypothesisCoverageSpecification.validate()`
	@staticmethod
	def __load_issue_corpus(issue_urls: Sequence[str], root: Path | str | None) -> tuple[str, list[str]]:
		root_p = Path(root).resolve() if None is not root and str(root).strip() else None
		allow_global = None is not root_p and root_p.is_dir() and (not ProblemIssueSpecification.is_temp_path(root_p))
		chunks: list[str] = []
		labels: list[str] = []
		for url in issue_urls:
			parsed = ProblemIssueSpecification.parse_issue_url(url)
			if None is parsed:
				continue
			rec = dfh_load_issue_record(ProblemIssueSpecification.find_evidence_files(root_p, parsed[0], parsed[1], include_global=allow_global))
			if isinstance(rec, dict):
				title = str(rec.get('title') or '').strip()
				body = HeaderRenderer.strip_leading(str(rec.get('body') or ''))
				chunks.append(f'{title}\n{body}')
				labels.append(f'#{parsed[1]}')
		return ('\n'.join(chunks).casefold(), labels)
	# @used-by :meth:`HypothesisCoverageSpecification.__is_covered()`
	@classmethod
	def __tier1_anchors(cls, head: str) -> list[str]:
		out = cls.__backtick_anchors(head)
		plain = cls.__LINK_RE.sub(r'\1', head or '')
		for pat in (cls.__PATH_RE, cls.__CAMEL_RE, cls.__SNAKE_RE, cls.__HYPHEN_ID_RE):
			for tok in pat.findall(plain):
				if 4 <= len(tok) and cls.__ALPHA_RE.search(tok) and tok.lower() not in cls.__STOP_LATIN and tok not in out:
					out.append(tok)
		cls.__append_named_latin(plain, out)
		return out
	# @used-by :meth:`HypothesisCoverageSpecification.__is_covered()`
	@classmethod
	def __tier2_anchors(cls, essence: str) -> list[str]:
		return cls.__backtick_anchors(cls.__LINK_RE.sub(r'\1', essence or ''))
	# @used-by :meth:`HypothesisCoverageSpecification.__is_covered()`
	@classmethod
	def __tier3_anchors(cls, head: str, corpus: str) -> tuple[list[str], bool]:
		plain = cls.__LINK_RE.sub(r'\1', head or '')
		if cls.__CYR_RE.search(plain):
			r: tuple[list[str], bool] = (cls.__cyrillic_stems(plain), True) if cls.__CYR_RE.search(corpus) else ([], True)
		else:
			r = ([w.lower() for w in cls.__LATIN_WORD_RE.findall(plain) if w.lower() not in cls.__STOP_LATIN], False)
		return r
	# @used-by :meth:`HypothesisCoverageSpecification.__anchor_matches()`
	# @used-by :meth:`HypothesisCoverageSpecification.__is_covered()`
	@staticmethod
	def __word_present(token: str, corpus: str) -> bool:
		return bool(re.search(rf'(?<![A-Za-z0-9_\u0400-\u04ff]){re.escape(token.casefold())}(?![A-Za-z0-9_\u0400-\u04ff])', corpus))
	# @used-by :meth:`Df.Harness.Aspect.Checks.Doc2HypothesesCheck.Doc2HypothesesCheck.__evaluate_problem_blocks()`
	# @used-by :meth:`Df.Harness.Grounding.DfAnalysisValidator.DfAnalysisValidator.__check_hypothesis_coverage()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_07_r2_mode_consistency_numeric_tier2_multirepo_and_null_guard()`
	# @used-by :meth:`test_hypothesis_coverage_and_multi_issue.HypothesisCoverageAndMultiIssueTests.test_08_code_r1_f1_to_f4_bold_cyrillic_url_norm_unverified_pair_and_acyclic_lib()`
	@classmethod
	def validate(cls, hyps: list[dict[str, Any]], *, issue_urls: Sequence[str], root: Path | str | None=None) -> list[str]:
		errs: list[str] = []
		if hyps and issue_urls:
			corpus, labels = cls.__load_issue_corpus(issue_urls, root)
			if corpus.strip():
				lbl = ', '.join(labels)
				for hyp in cls.__leading_hypotheses(hyps):
					if not cls.__is_covered(hyp, corpus):
						hid = hyp.get('id') or hyp.get('label')
						hlabel = hyp.get('label')
						errs.append(f'DOC-5 (ISSUE_HYPOTHESIS_DIVERGENCE): leading hypothesis "{hid}" ({hlabel}) is not covered by saved parent GitHub issue evidence ({lbl})')
		return errs
