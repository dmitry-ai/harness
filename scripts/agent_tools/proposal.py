# 2026-10-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Mapping
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
from Df.Harness.Text.Proposal.Block import Block as ProposalBlock
from Df.Harness.Text.Proposal.FieldLinter import FieldLinter
from Df.Harness.Text.Proposal.Linter import Linter
from Df.Harness.Text.Proposal.Parser import Parser
from Df.Harness.Text.Proposal.Renderer import Renderer
from Df.Harness.Text.Proposal.SourceExporter import SourceExporter
from Df.Harness.lib.text_sections import KEYED_REF as KEY_REF, PROPOSAL_KEYED as KEYED, PROPOSAL_MARKDOWN_LINK as MARKDOWN_LINK, PROPOSAL_NUMBERED as NUMBERED, PROPOSAL_PREFIX as PREFIX, PROPOSAL_REF as REF, PROPOSAL_URL as URL
from .text_core import Finding, Line
# @used-by unused
def lint_fields(fields: Mapping[str, str], limits: Mapping[str, int], *, count_mode: str='utf16') -> list[Finding]:
	return FieldLinter(fields, limits, count_mode=count_mode).lint()
# @used-by unused
def lint_text(text: str, *, kind: str | None=None, lang: str | None=None, path: Path | None=None, lexicon=None, bans=None, profile: Mapping | None=None) -> list[Finding]:
	return Linter(text, kind=kind, lang=lang, path=path, lexicon=lexicon, bans=bans, profile=profile).lint()
# @used-by :mod:`agent_tools.proposal`
def parse_blocks(value: str | list[Line], findings: list[Finding] | None=None, *, keyed: bool=False) -> list[ProposalBlock]:
	return Parser(value, findings, keyed=keyed).parse()
parse_sections = parse_blocks
parse = parse_blocks
# @used-by unused
def render(source: str, previous: str | None=None):
	return Renderer(source, previous).render()
# @used-by unused
def to_source(text: str) -> str:
	return SourceExporter(text).export()
