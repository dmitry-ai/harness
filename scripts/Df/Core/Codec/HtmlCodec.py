# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
import html
# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
class HtmlCodec:
	# @used-by :meth:`Df.Core.Html.Tag.Tag.__formatAttr()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_consumer_delegation_and_behavior()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_html_codec()`
	@staticmethod
	def escape_single_quoted_attr(value: str) -> str:
		return html.escape(str(value), quote=False).replace("'", '&#39;')
	# @used-by :func:`Df.Core.lib.text.filter.df_e()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_consumer_delegation_and_behavior()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_html_codec()`
	@staticmethod
	def escape_text(value: str) -> str:
		return html.escape(str(value), quote=True)
