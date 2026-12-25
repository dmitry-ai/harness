# 2026-10-11 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from datetime import datetime
from Df.Harness.Project.Context.ContextAssembler import ContextAssembler
from Df.Harness.Project.Context.ContextGenerator import ContextGenerator
from Df.Harness.Project.Context.LetterDiscoverer import LetterDiscoverer
from pathlib import Path
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
# @used-by :mod:`agent_tools.context`
def _expand_entry(pp, raw: str | Path) -> str:
	return LetterDiscoverer.expand_entry(pp, raw)
# @used-by :mod:`agent_tools.context`
def _fence(text: str) -> str:
	return LetterDiscoverer.fence(text)
# @used-by :mod:`agent_tools.context`
def _inside_allowed(root: Path, path: str | Path, allowed_roots: tuple[Path, ...]=()) -> Path:
	return LetterDiscoverer.inside_allowed(root, path, allowed_roots)
# @used-by :mod:`agent_tools.context`
def _is_excluded(rel_path: Path, patterns: list[str]) -> bool:
	return LetterDiscoverer.is_excluded(rel_path, patterns)
# @used-by :mod:`agent_tools.context`
def assemble(root: Path, manifest: dict | None=None, now: datetime | None=None) -> tuple[str, list[Path]]:
	return ContextAssembler(root, manifest, now=now).assemble()
# @used-by :mod:`agent_tools.context`
def default_context_config(root: Path | str | None=None) -> dict:
	return LetterDiscoverer.default_config(root)
# @used-by :mod:`agent_tools.context`
def discover_letters(root: Path, languages=('EN', 'RU')) -> list[Path]:
	return LetterDiscoverer(root, languages).discover()
# @used-by :meth:`Df.Harness.Cli.Dispatcher.Dispatcher.__run_generate_context()`
# @used-by :mod:`agent_tools.context`
def generate(root: Path, config: Path | dict | None=None, output: Path | None=None, dry_run=False, now: datetime | None=None):
	return ContextGenerator(root, config, output, dry_run=dry_run, now=now).generate()
# @used-by :mod:`agent_tools.context`
def inside(root: Path, path: str | Path) -> Path:
	return LetterDiscoverer.inside(root, path)
# @used-by :mod:`agent_tools.context`
def resolve_letter_file(path: Path, languages=('EN', 'RU')) -> Path | None:
	return LetterDiscoverer.resolve_letter_file(path, languages)
__all__ = ['_expand_entry', '_fence', '_inside_allowed', '_is_excluded', 'assemble', 'default_context_config', 'discover_letters', 'generate', 'inside', 'resolve_letter_file']
