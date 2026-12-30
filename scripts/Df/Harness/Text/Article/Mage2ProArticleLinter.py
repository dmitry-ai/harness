# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
import re
# 2026-12-30
# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
# https://github.com/dmitry-ai/harness/issues/1332
class Mage2ProArticleLinter:
	__BOLD_LEADIN_RE = re.compile(r'^\s*(?:[-*]|\d+\.)?\s*\*\*[^*\n]+:\*\*')
	__CODE_FENCE_RE = re.compile(r'^\s*```([A-Za-z0-9_+-]*)')
	__COMPOSER_PATH_RE = re.compile(r'\(composer\s+path:', re.IGNORECASE)
	__HEADING_COLON_RE = re.compile(r'^#{1,6}\s+.+:\s*$')
	__INLINE_CODE_RE = re.compile(r'`([^`\n]+)`')
	__ITALIC_TITLE_RE = re.compile(r':\s+\*[A-Za-zА-Яа-яЁё0-9][^*\n]*\s+[^*\n]*\*')
	__LIST_PREFIX_RE = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+')
	__MAGE2PRO_CODE_LANGS = frozenset({'javascript', 'js', 'less', 'php', 'phtml', 'xml'})
	__MD_LINK_RE = re.compile(r'\[[^\]]*\]\([^)]*\)')
	__MULTI_SENT_RE = re.compile(r'(?<!\be\.g)(?<!\bi\.e)(?<!\betc)(?<!\bvs)(?<=[a-zа-яё0-9»\)])[.!?]\s+[A-ZА-ЯЁ«]')
	__NON_CANON_URL_RE = re.compile(r'https?://(?:www\.)?mage2\.pro/t/topic/\d+', re.IGNORECASE)
	__PAREN_GROUP_RE = re.compile(r'\([^()\n]+\)')
	__PHP_COMMENT_RE = re.compile(r'(?:#|//).*$')
	__PHP_DBL_QUOTE_RE = re.compile(r'"[^"\'\\$\n]{1,80}"')
	__PHP_SGL_QUOTE_RE = re.compile(r"'[^'\\]*(?:\\.[^'\\]*)*'")
	__PHP_VAR_DOC_RE = re.compile(r'/\*\*\s*@var\b[^*]*\*/')
	__QNA_REPLACE_RE = re.compile(r'(?m)^Replace\s*\nhttps?://\S+\s*\n(?:[^\n]*\n)?with\s*$')
	__QNA_SOLUTION_HDR_RE = re.compile(r'(?m)^#{1,6}\s+The solution\b', re.IGNORECASE)
	__SHA_TOKEN_RE = re.compile(r'^(?=.*[a-f])(?=.*\d)[0-9a-f]{7,40}$')
	__URL_RE = re.compile(r'https?://\S+')
	__VER_OR_HTTP_RE = re.compile(r'^(?:\d+\.\d+(?:\.\d+)?(?:-[a-z0-9*]+)?|2\.4-develop|[1-5]\d\d)$', re.IGNORECASE)
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`Mage2ProArticleLinter.__check_prose_line()`
	@classmethod
	def __check_backticks(cls, line: str, lineno: int, out: list[dict[str, Any]]) -> None:
		for tok in cls.__INLINE_CODE_RE.findall(line):
			clean = tok.strip()
			if cls.__SHA_TOKEN_RE.match(clean):
				out.append({'code': 'BACKTICKED_COMMIT_SHA', 'line': lineno, 'message': f'Use clickable GitHub commit URL instead of backticked SHA `{clean}`'})
			elif cls.__VER_OR_HTTP_RE.match(clean):
				out.append({'code': 'BACKTICKED_VERSION_OR_STATUS', 'line': lineno, 'message': f'Write version or HTTP status `{clean}` as bold or plain text'})
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`Mage2ProArticleLinter.lint()`
	@classmethod
	def __check_code_block(cls, lang: str, block: list[tuple[int, str]], out: list[dict[str, Any]]) -> None:
		if lang in cls.__MAGE2PRO_CODE_LANGS:
			blen = len(block)
			for lineno, line in block:
				msg = cls.__check_code_line(lang, line, blen)
				if None is not msg:
					out.append({'code': 'CODE_BLOCK_NON_MAGE2PRO', 'line': lineno, 'message': msg})
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`Mage2ProArticleLinter.__check_code_block()`
	@classmethod
	def __check_code_line(cls, lang: str, line: str, block_len: int) -> str | None:
		is_php = 'php' == lang
		no_var_doc = cls.__PHP_VAR_DOC_RE.sub('', line) if is_php else line
		php_code = cls.__PHP_COMMENT_RE.sub('', cls.__PHP_SGL_QUOTE_RE.sub("''", line)) if is_php else ''
		if line.startswith('    '):
			r: str | None = 'Use tab indentation instead of 4 spaces in embedded code block'
		elif not line.strip():
			r = 'Remove blank line inside embedded code block'
		elif '/**' in no_var_doc and 25 >= block_len:
			r = 'Remove copied upstream docblock comment from embedded patch snippet'
		elif is_php and cls.__PHP_DBL_QUOTE_RE.search(php_code):
			r = 'Use single quotes for non-interpolated PHP string literals'
		else:
			r = None
		return r
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`Mage2ProArticleLinter.lint()`
	@classmethod
	def __check_prose_line(cls, line: str, lineno: int, out: list[dict[str, Any]]) -> None:
		cls.__check_backticks(line, lineno, out)
		stripped = cls.__LIST_PREFIX_RE.sub('', cls.__URL_RE.sub('', cls.__MD_LINK_RE.sub('', cls.__INLINE_CODE_RE.sub('', line))))
		if cls.__BOLD_LEADIN_RE.match(line):
			out.append({'code': 'BOLD_LEADIN_COLON', 'line': lineno, 'message': 'Avoid bold lead-in label before a colon'})
		if cls.__COMPOSER_PATH_RE.search(line):
			out.append({'code': 'COMPOSER_PATH_ANNOTATION', 'line': lineno, 'message': 'Omit redundant (Composer path: ...) parenthetical beneath GitHub blob URL'})
		if cls.__HEADING_COLON_RE.match(line):
			out.append({'code': 'HEADING_TRAILING_COLON', 'line': lineno, 'message': 'Remove trailing colon from ATX heading'})
		if cls.__ITALIC_TITLE_RE.search(line):
			out.append({'code': 'ITALIC_QUOTED_TITLE', 'line': lineno, 'message': 'Use guillemets «...» instead of italics for quoted titles'})
		if cls.__NON_CANON_URL_RE.search(line):
			out.append({'code': 'NON_CANONICAL_MAGE2PRO_LINK', 'line': lineno, 'message': 'Use canonical short https://mage2.pro/t/<id> without /topic/'})
		if cls.__MULTI_SENT_RE.search(stripped):
			out.append({'code': 'MULTI_SENTENCE_LINE', 'line': lineno, 'message': 'Start each prose sentence on its own line with two trailing spaces'})
		if 3 <= len(cls.__PAREN_GROUP_RE.findall(stripped)):
			out.append({'code': 'EXCESSIVE_PARENTHETICALS', 'line': lineno, 'message': 'Limit sentences to concise parentheticals (< 3 per line)'})
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`Mage2ProArticleLinter.lint()`
	@classmethod
	def __check_qna_post1(cls, text: str, title: str, post_number: int, genre: str) -> list[dict[str, Any]]:
		r: list[dict[str, Any]] = []
		if 'issues' == genre and 1 == post_number and title.strip().endswith('?'):
			if cls.__QNA_REPLACE_RE.search(text) or cls.__QNA_SOLUTION_HDR_RE.search(text):
				r.append({'code': 'QNA_SOLUTION_IN_POST1', 'line': 1, 'message': 'Keep Post #1 of a Q&A topic to the problem/links and publish the solution in Post #2 (Accepted Answer)'})
		return r
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`Mage2ProArticleLinter.lint()`
	@classmethod
	def __split_blocks(cls, text: str) -> tuple[list[tuple[int, str]], list[tuple[str, list[tuple[int, str]]]], int]:
		prose, blocks, fence_start, lang, cur = ([], [], 0, '', [])
		for idx, line in enumerate(text.splitlines(), start=1):
			m = cls.__CODE_FENCE_RE.match(line)
			if None is not m:
				if fence_start:
					blocks.append((lang, cur))
					fence_start, lang, cur = (0, '', [])
				else:
					fence_start, lang, cur = (idx, (m.group(1) or '').strip().lower(), [])
			elif fence_start:
				cur.append((idx, line))
			else:
				prose.append((idx, line))
		if fence_start:
			blocks.append((lang, cur))
		return (prose, blocks, fence_start)
	# 2026-12-30
	# "Add deterministic mage2.pro article linter and guarded Discourse CLI":
	# https://github.com/dmitry-ai/harness/issues/1332
	# @used-by :meth:`Df.Harness.Text.Browser.DiscourseArticleClient.DiscourseArticleClient.__lint_or_fail()`
	# @used-by :meth:`Df.Harness.Text.Browser.DiscourseArticleClient.DiscourseArticleClient.lint()`
	# @used-by tests/161–180/168.py::T168::t1
	# @used-by tests/161–180/168.py::T168::t2
	# @used-by tests/161–180/168.py::T168::t3
	# @used-by tests/161–180/168.py::T168::t9
	@classmethod
	def lint(cls, text: str, *, title: str='', post_number: int=1, genre: str='issues') -> dict[str, Any]:
		body = str(text or '')
		violations = cls.__check_qna_post1(body, str(title or ''), int(post_number or 1), str(genre or 'issues').strip().lower())
		prose, blocks, unclosed = cls.__split_blocks(body)
		if unclosed:
			violations.append({'code': 'UNCLOSED_CODE_FENCE', 'line': unclosed, 'message': 'Close fenced code block with matching ```'})
		for lineno, line in prose:
			cls.__check_prose_line(line, lineno, violations)
		for lang, block in blocks:
			cls.__check_code_block(lang, block, violations)
		return {'genre': str(genre or 'issues').strip().lower(), 'post_number': int(post_number or 1), 'valid': not violations, 'violation_count': len(violations), 'violations': violations}