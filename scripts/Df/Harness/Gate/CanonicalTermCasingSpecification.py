# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
import re
# 2026-12-30
# "Enforce canonical technical term casing across all languages":
# https://github.com/dmitry-ai/harness/issues/1345
class CanonicalTermCasingSpecification:
	CANONICAL_TERMS: dict[str, tuple[str, ...]] = {
		'devtools': ('DevTools',),
		'github': ('GitHub',),
		'graphql': ('GraphQL',),
		'javascript': ('JavaScript',),
		'mariadb': ('MariaDB',),
		'mysql': ('MySQL',),
		'oauth': ('OAuth',),
		'opencode': ('OpenCode',),
		'postgresql': ('PostgreSQL',),
		'powershell': ('PowerShell',),
		'recaptcha': ('ReCaptcha', 'reCAPTCHA'),
		'typescript': ('TypeScript',),
		'websocket': ('WebSocket',),
		'wordpress': ('WordPress',),
	}
	TERM_RE = re.compile('|'.join(sorted(CANONICAL_TERMS.keys(), key=len, reverse=True)), re.IGNORECASE)
	__SELF_SUFFIXES = (
		'canonicaltermcasingspecification.py',
		'code1canonicaltermcasingcheck.py',
		'tests/161–180/171.py',
	)
	__URL_RE = re.compile(r'https?://[^\s\'"<>)\]]+', re.IGNORECASE)
	__VENDOR_RE = re.compile(r'(?:(?<![A-Za-z0-9_])|\\)Magento(?:\s*\\+\s*[A-Za-z0-9_]+|_[A-Za-z0-9_]+)+')
	__XML_COMMENT_RE = re.compile(r'<!--.*?-->', re.DOTALL)
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`CanonicalTermCasingSpecification.__is_violation_match()`
	@staticmethod
	def __at_boundaries(text: str, start: int, end: int) -> bool:
		ok_l = 0 == start or (not text[start - 1].isalpha()) or (text[start - 1].islower() and text[start].isupper()) or (text[start - 1].isupper() and text[start].isupper() and start + 1 < end and text[start + 1].islower())
		ok_r = len(text) == end or (not text[end].isalpha()) or text[end].isupper()
		return ok_l and ok_r
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`CanonicalTermCasingSpecification.findings()`
	@classmethod
	def __code_text(cls, rel: str, source: str) -> str:
		from Df.Harness.Tdd.CommentDiff import CommentDiff
		lang = CommentDiff.detect_language(rel, content=source)
		if None is not lang:
			lexed = CommentDiff.lex_language(lang, source)
			r = ' '.join(lexed[0]) if None is not lexed else source
		else:
			r = cls.__XML_COMMENT_RE.sub(' ', source)
		return r
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`CanonicalTermCasingSpecification.findings()`
	@classmethod
	def __is_self_file(cls, norm_rel: str) -> bool:
		low = norm_rel.lower()
		return any((low == sfx or low.endswith(f'/{sfx}') for sfx in cls.__SELF_SUFFIXES))
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`CanonicalTermCasingSpecification.__scan_text()`
	# @used-by :meth:`CanonicalTermCasingSpecification.has_suspect_token()`
	@classmethod
	def __is_violation_match(cls, text: str, m: re.Match[str]) -> tuple[str, str] | None:
		tok, start, end = (m.group(0), m.start(), m.end())
		allowed = cls.CANONICAL_TERMS[tok.lower()]
		at_ident_start = 0 == start or (not text[start - 1].isalpha())
		lower_camel = tuple((c[0].lower() + c[1:] for c in allowed)) if at_ident_start else ()
		bad = (not tok.islower()) and (not tok.isupper()) and tok not in allowed and tok not in lower_camel and cls.__at_boundaries(text, start, end)
		return (tok, allowed[0]) if bad else None
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`CanonicalTermCasingSpecification.__scan_text()`
	@classmethod
	def __mask_exempt(cls, text: str) -> str:
		return cls.__VENDOR_RE.sub(' ', cls.__URL_RE.sub(' ', text))
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`CanonicalTermCasingSpecification.findings()`
	@classmethod
	def __scan_text(cls, norm_rel: str, text: str, scope: str) -> list[tuple[str, str, str]]:
		masked = cls.__mask_exempt(text)
		out: list[tuple[str, str, str]] = []
		for m in cls.TERM_RE.finditer(masked):
			hit = cls.__is_violation_match(masked, m)
			if None is not hit:
				out.append((f'{norm_rel}|{scope}|{hit[0]}|{hit[1]}', hit[0], hit[1]))
		return out
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`CanonicalTermCasingSpecification.violations()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck.Code1CanonicalTermCasingCheck.__eval_raw()`
	@classmethod
	def findings(cls, rel: str, source: str) -> list[tuple[str, str, str]]:
		norm = Path(str(rel or '')).as_posix()
		out: list[tuple[str, str, str]] = []
		if norm and (not cls.__is_self_file(norm)):
			out.extend(cls.__scan_text(norm, norm, 'path'))
			if source and cls.has_suspect_token(source):
				out.extend(cls.__scan_text(norm, cls.__code_text(norm, source), 'code'))
		return out
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`CanonicalTermCasingSpecification.violations()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck.Code1CanonicalTermCasingCheck.__eval_raw()`
	@staticmethod
	def format_message(rel: str, found: str, canonical: str) -> str:
		return f"CODE-1 ({rel}): non-canonical technical term casing '{found}'; use '{canonical}' (see references/code-formatting/canonical-terms.md)."
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by :meth:`CanonicalTermCasingSpecification.findings()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck.Code1CanonicalTermCasingCheck.__is_candidate()`
	# @used-by tests/161–180/174.py::T174::t6
	@classmethod
	def has_suspect_token(cls, text: str) -> bool:
		return any((None is not cls.__is_violation_match(text, m) for m in cls.TERM_RE.finditer(text)))
	# 2026-12-30
	# "Enforce canonical technical term casing across all languages":
	# https://github.com/dmitry-ai/harness/issues/1345
	# @used-by tests/161–180/174.py::T174::t1
	# @used-by tests/161–180/174.py::T174::t2
	# @used-by tests/161–180/174.py::T174::t6
	@classmethod
	def violations(cls, rel: str, source: str) -> list[str]:
		return [cls.format_message(rel, found, canonical) for _, found, canonical in cls.findings(rel, source)]