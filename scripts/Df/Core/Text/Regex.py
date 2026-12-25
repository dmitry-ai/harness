# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from typing import Any
import re
from Df.Core.O import O
from Df.Core.lib.array.first import df_last
from Df.Core.lib.array.part import df_tail
from Df.Core.lib.cache.dfc import dfc
from Df.Core.lib.text.n.cc import df_cc_n
from Df.Core.lib.text.n.explode import df_explode_n
from Df.Core.lib.text.n.has import df_is_multiline
# 2026-11-26 "Port Df/Core/lib/text and reflection helper libraries": https://github.com/dmitry-ai/harness/issues/324
# PCRE-style regex helper supporting delimited patterns (e.g., `#pattern#i`) and rich error diagnostics.
# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L3-L278
class Regex(O):
	__P__PATTERN = 'pattern'
	__P__SUBJECT = 'subject'
	__P__THROW_ON_ERROR = 'throw_on_error'
	__P__THROW_ON_NOT_MATCH = 'throw_on_not_match'
	# Compile PCRE-delimited pattern (e.g., `#foo#imsx`) or raw Python regex.
	# @used-by :meth:`Regex.__execMatch()`
	def __compile(self) -> re.Pattern[str]:
		pat = self.__getPattern()
		flags = 0
		if 2 <= len(pat) and pat[0] in '#/~!%@':
			delim = pat[0]
			pos = pat.rfind(delim)
			if 0 < pos:
				body, mod = (pat[1:pos], pat[pos + 1:])
				flags = (re.IGNORECASE if 'i' in mod else 0) | (re.MULTILINE if 'm' in mod else 0) | (re.DOTALL if 's' in mod else 0) | (re.VERBOSE if 'x' in mod else 0)
				pat = body
		return re.compile(pat, flags)
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L16-L47
	# @used-by :meth:`Regex.match()`
	def __execMatch(self) -> str | list[str] | None | bool:
		try:
			m = self.__compile().search(self.__getSubject())
		except re.error as exc:
			if self[Regex.__P__THROW_ON_ERROR]:
				self.__throwInternalError(str(exc))
			r: str | list[str] | None | bool = False
		else:
			if None is not m:
				groups = [m.group(0), *m.groups()]
				r = df_last(groups) if 3 > len(groups) else df_tail(groups)
			else:
				if self.__needThrowOnNotMatch():
					self.__throwNotMatch()
				r = None
		return r
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L69-L74
	# @used-by :meth:`Regex.__compile()`
	# @used-by :meth:`Regex.__throwInternalError()`
	# @used-by :meth:`Regex.__throwNotMatch()`
	def __getPattern(self) -> str:
		return str(self[Regex.__P__PATTERN])
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L89-L97
	# @used-by :meth:`Regex.__execMatch()`
	# @used-by :meth:`Regex.__getSubjectReportPart()`
	# @used-by :meth:`Regex.__getSubjectSplitted()`
	# @used-by :meth:`Regex.__isSubjectMultiline()`
	# @used-by :meth:`Regex.__throwInternalError()`
	# @used-by :meth:`Regex.__throwNotMatch()`
	def __getSubject(self) -> str:
		return str(self[Regex.__P__SUBJECT])
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L99-L108
	# @used-by :meth:`Regex.__getSubjectReportPart()`
	# @used-by :meth:`Regex.__isSubjectTooLongToReport()`
	def __getSubjectMaxLinesToReport(self) -> int:
		return 5
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L110-L118
	# @used-by :meth:`Regex.__throwInternalError()`
	# @used-by :meth:`Regex.__throwNotMatch()`
	def __getSubjectReportPart(self) -> str:
		return dfc(self, lambda: self.__getSubject() if not self.__isSubjectTooLongToReport() else df_cc_n(self.__getSubjectSplitted()[:self.__getSubjectMaxLinesToReport()]))
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L120-L125
	# @used-by :meth:`Regex.__getSubjectReportPart()`
	# @used-by :meth:`Regex.__isSubjectTooLongToReport()`
	def __getSubjectSplitted(self) -> list[str]:
		return dfc(self, lambda: df_explode_n(self.__getSubject()))
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L127-L132
	# @used-by :meth:`Regex.__isSubjectTooLongToReport()`
	# @used-by :meth:`Regex.__throwInternalError()`
	# @used-by :meth:`Regex.__throwNotMatch()`
	def __isSubjectMultiline(self) -> bool:
		return dfc(self, lambda: df_is_multiline(self.__getSubject()))
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L134-L142
	# @used-by :meth:`Regex.__getSubjectReportPart()`
	def __isSubjectTooLongToReport(self) -> bool:
		return dfc(self, lambda: self.__isSubjectMultiline() and self.__getSubjectMaxLinesToReport() < len(self.__getSubjectSplitted()))
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L144-L148
	# @used-by :meth:`Regex.__execMatch()`
	# @used-by :meth:`Regex.matchInt()`
	def __needThrowOnNotMatch(self) -> bool:
		return bool(self[Regex.__P__THROW_ON_NOT_MATCH])
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L150-L199
	# @used-by :meth:`Regex.__execMatch()`
	def __throwInternalError(self, detail: str='') -> None:
		from Df.Qa.lib.validation.error import df_error
		suffix = f' ({detail})' if detail else ''
		if not self.__isSubjectMultiline():
			m = f'Applying regular expression «{self.__getPattern()}» to «{self.__getSubject()}» failed{suffix}.'
		else:
			m = f'Applying regular expression «{self.__getPattern()}» failed{suffix}.\nSubject:\n{self.__getSubjectReportPart()}'
		df_error(m)
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L201-L226
	# @used-by :meth:`Regex.__execMatch()`
	# @used-by :meth:`Regex.matchInt()`
	def __throwNotMatch(self) -> None:
		from Df.Qa.lib.validation.error import df_error
		if not self.__isSubjectMultiline():
			m = f'String «{self.__getSubject()}» does not match regular expression «{self.__getPattern()}».'
		else:
			m = f'Text does not match regular expression «{self.__getPattern()}»:\n{self.__getSubjectReportPart()}'
		df_error(m)
	# Return matched string, list of capture groups (when >= 2 groups), None on no match, or False on regex error.
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L4-L47
	# @used-by :func:`Df.Core.lib.text.regex.df_preg_match()`
	# @used-by :meth:`Regex.matchInt()`
	# @used-by :meth:`Regex.test()`
	# @used-by :meth:`test_df_core_text_misc.DfCoreTextMiscTests.test_text_helpers_part1()`
	def match(self) -> str | list[str] | None | bool:
		return dfc(self, self.__execMatch)
	# Return matched integer when the pattern matches an integer string, else None (or throw).
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L49-L61
	# @used-by :func:`Df.Core.lib.text.regex.df_preg_int()`
	def matchInt(self) -> int | None | bool:
		from Df.Qa.lib.validation.check import df_is_int
		matched = self.match() if self.test() else None
		if None is not matched and df_is_int(matched):
			r: int | None | bool = int(str(matched))
		else:
			if self.__needThrowOnNotMatch():
				self.__throwNotMatch()
			r = None
		return r
	# Return True iff the subject matches the pattern without error.
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L63-L67
	# @used-by :func:`Df.Core.lib.text.regex.df_preg_test()`
	# @used-by :meth:`Regex.matchInt()`
	def test(self) -> bool:
		return dfc(self, lambda: None is not self.match() and False is not self.match())
	# https://github.com/mage2pro/core/blob/11.6.1/Core/Text/Regex.php#L247-L259
	# @used-by :func:`Df.Core.lib.text.regex.df_preg_int()`
	# @used-by :func:`Df.Core.lib.text.regex.df_preg_match()`
	# @used-by :func:`Df.Core.lib.text.regex.df_preg_test()`
	# @used-by :meth:`test_df_core_text_misc.DfCoreTextMiscTests.test_text_helpers_part1()`
	@staticmethod
	def i(pattern: str, subject: str, throwOnError: bool=True, throwOnNotMatch: bool=False) -> Regex:
		return Regex({Regex.__P__PATTERN: pattern, Regex.__P__SUBJECT: subject, Regex.__P__THROW_ON_ERROR: throwOnError, Regex.__P__THROW_ON_NOT_MATCH: throwOnNotMatch})
