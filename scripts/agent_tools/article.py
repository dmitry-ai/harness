# 2026-10-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
from Df.Harness.Text.Article.GraphAuditor import GraphAuditor
from Df.Harness.Text.Article.KeyedParser import KeyedParser
from Df.Harness.Text.Article.LinkStyleAuditor import LinkStyleAuditor
from Df.Harness.Text.Article.Linter import Linter
from Df.Harness.Text.Article.NumberedParser import NumberedParser
from Df.Harness.Text.Article.Renderer import Renderer
from Df.Harness.Text.Article.Section import Section
from Df.Harness.Text.Article.SourceExporter import SourceExporter
from Df.Harness.Text.Article.StructureAuditor import StructureAuditor
from Df.Harness.lib.text_sections import ARTICLE_BARE_REF as BARE_REF, ARTICLE_KEYED as KEYED, ARTICLE_NUMBERED as NUMBERED, ARTICLE_SECTION_LABEL as SECTION_LABEL, ARTICLE_SOURCE_META as SOURCE_META, dfh_detect_kind as detect_kind
from .text_core import ABBREVIATIONS, ANCHOR, ARROW_CONNECTIVE, BANS, BOLD_LEADIN, FENCE, Finding, HEADING, INLINE_LITERAL, KEPT, LEXICON, LIST_MARK, Line, REMOVAL, REPLACED, THRESHOLDS, _excerpt, _plain, author_text, bold_spans, changed_command_lines, check_code, check_markdown_lists, check_prose, check_response, clean, command_blocks, default_shell, detect_language, external_section_ref, find_bans, load_lexicon, normalize_external_refs, normalized, replay, scan, sentences, transform_prose
from .text_sections import ANCHOR_LINK, ARTICLE_NUMBER_KEY, AddressedSection, KEYED_REF as SOURCE_REF, PART, assign_tree_numbers, build_render_report, close_spans as _close, lint_document, part_at, rewrite_keyed_prose, section_at, validate_ref_range
# @used-by unused
def check_graph(lines, sections, findings):
	GraphAuditor(lines, sections, findings).audit()
# @used-by unused
def check_link_style(lines, findings, link_style):
	LinkStyleAuditor(lines, findings, link_style).audit()
# @used-by unused
def check_proposal(lines, findings):
	findings.extend(lint_document('\n'.join((line.raw for line in lines)), 'proposal', lexicon=[], bans=[]))
# @used-by unused
def check_structure(lines, sections, findings):
	StructureAuditor(lines, sections, findings).audit()
# @used-by unused
def lint_text(text: str, *, kind: str | None=None, lang: str | None=None, path: Path | None=None, lexicon=None, bans=None, link_style=None) -> list[Finding]:
	return Linter(text, kind=kind, lang=lang, path=path, lexicon=lexicon, bans=bans, link_style=link_style).lint()
# @used-by :mod:`df_article`
def main(argv=None) -> int:
	from .text_cli import main as common_main
	return common_main(argv, default_kind='article')
# @used-by :func:`render_map()`
def parse_keyed(lines: list[Line], findings: list[Finding]):
	return KeyedParser(lines, findings).parse()
# @used-by :func:`render_map()`
def parse_sections(lines: list[Line], findings: list[Finding] | None=None):
	return NumberedParser(lines, findings).parse()
# @used-by :func:`render_map()`
def render(source: str, previous: str | None=None):
	return Renderer(source, previous).render()
# @used-by unused
def render_map(source: str, markdown: str | None=None):
	source_sections, _ = parse_keyed(scan(source), [])
	if None is markdown:
		markdown, _, _ = render(source)
	rendered = parse_sections(scan(markdown))
	return [{'key': original.name, 'number': current.key, 'part': current.part, 'anchor': current.anchor, 'source': original.span_dict(), 'rendered': current.span_dict()} for original, current in zip(source_sections, rendered)]
# @used-by unused
def to_source(text: str) -> str:
	return SourceExporter(text).export()
