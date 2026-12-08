# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-08 "Introduce layered Core and Harness text codecs with initial consumer migration": https://github.com/dmitry-ai/harness/issues/622
class MarkdownLinkCodec:
	# @used-by :meth:`MarkdownLinkCodec.format_link()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_markdown_link_codec()`
	@staticmethod
	def escape_label(text: str) -> str:
		return text.replace('\\', '\\\\').replace('[', '\\[').replace(']', '\\]')
	# @used-by :meth:`MarkdownLinkCodec.format_link()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_markdown_link_codec()`
	@staticmethod
	def format_destination(target: str) -> str:
		if any((char in target for char in '\r\n<>')):
			raise ValueError('A document link cannot contain line endings or literal angle brackets')
		return f'<{target}>' if any((char.isspace() or char in '()' for char in target)) else target
	# @used-by :func:`Df.Harness.lib.research.dfh_markdown_link()`
	# @used-by :meth:`test_core_and_harness_codecs.CoreAndHarnessCodecsTests.test_markdown_link_codec()`
	# @used-by :meth:`test_remaining_codec_consumers.RemainingCodecConsumersTests.test_file_uri_codec_decode_percent_and_research_helpers()`
	@staticmethod
	def format_link(label: str | None, target: str) -> str:
		destination = MarkdownLinkCodec.format_destination(target)
		escaped_label = MarkdownLinkCodec.escape_label(target if None is label else label)
		return f'[{escaped_label}]({destination})'
