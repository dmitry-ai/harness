# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Git.ShellSegmenter import ShellSegmenter
# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
from Df.Harness.lib.path_template import dfh_is_linked
from agent_tools.shell_audit import normalize_host_path
import os
import re
class ArchPrepareCommandParser:
	# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
	# 2026-12-22 "Implement Lyapunov pivot divergence trigger and clean-head builder gate": https://github.com/dmitry-ai/harness/issues/827
	__FLAG_MAP = {'--issue': 'issue_url', '--kind': 'kind', '--parent': 'parent_id', '--pivot-builder': 'pivot_builder', '--remediation-log': 'remediation_log', '--repo': 'repo', '--spec-file': 'spec_file'}
	__LIST_FLAGS = {'--file': 'files', '--remediation': 'remediations'}
	__PKG_REF_RE = re.compile(r'((?:[^\s"\'`]*[/\\])?\ua616[/\\]data[/\\]arch-reviews[/\\]packages[/\\][A-Za-z0-9._-]+\.json)')
	# @used-by :meth:`ArchPrepareCommandParser.__parse_tokens()`
	@staticmethod
	def __consume_opt(tokens: list[str], idx: int) -> tuple[str | None, str | None, int]:
		tok = tokens[idx]
		key, val, step = (None, None, 1)
		if tok in ArchPrepareCommandParser.__FLAG_MAP and idx + 1 < len(tokens):
			key, val, step = (ArchPrepareCommandParser.__FLAG_MAP[tok], tokens[idx + 1], 2)
		elif '=' in tok:
			flag, rhs = tok.split('=', 1)
			if flag in ArchPrepareCommandParser.__FLAG_MAP:
				key, val, step = (ArchPrepareCommandParser.__FLAG_MAP[flag], rhs, 1)
		return (key, val, step)
	# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
	# @used-by :meth:`ArchPrepareCommandParser.parse_prepare_commands()`
	@staticmethod
	def __parse_segment(seg: str, cwd: Path | None) -> dict[str, Any] | None:
		tokens = [t.value for t in ShellLexer(seg).tokenize() if 'word' == t.kind]
		return ArchPrepareCommandParser.__parse_tokens(tokens[tokens.index('arch-prepare') + 1:], cwd) if 'arch-prepare' in tokens else None
	# @used-by :meth:`ArchPrepareCommandParser.__parse_segment()`
	@staticmethod
	def __parse_tokens(args: list[str], cwd: Path | None) -> dict[str, Any]:
		rec: dict[str, Any] = {'project': None, 'parent_id': None, 'kind': None, 'issue_url': None, 'repo': None, 'spec_file': None, 'remediation_log': None, 'pivot_builder': None, 'files': [], 'remediations': []}
		pos = 0
		while pos < len(args):
			tok = args[pos]
			key, val, step = ArchPrepareCommandParser.__consume_opt(args, pos)
			if None is not key:
				rec[key] = val
			else:
				step = ArchPrepareCommandParser.__consume_list_or_pos(args, pos, tok, rec, cwd)
			pos += step
		# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
		if None is not rec['repo']:
			rec['repo'] = ArchPrepareCommandParser.__resolve_path(rec['repo'], cwd, preserve_links=True)
		return rec
	# 2026-12-08 "Implement ReviewLedgerWriter and bounded Round 2 delta convergence": https://github.com/dmitry-ai/harness/issues/611
	# @used-by :meth:`ArchPrepareCommandParser.__parse_tokens()`
	@staticmethod
	def __consume_list_or_pos(args: list[str], pos: int, tok: str, rec: dict[str, Any], cwd: Path | None) -> int:
		step = 1
		if tok in ArchPrepareCommandParser.__LIST_FLAGS and pos + 1 < len(args):
			rec[ArchPrepareCommandParser.__LIST_FLAGS[tok]].append(args[pos + 1])
			step = 2
		elif '=' in tok and tok.split('=', 1)[0] in ArchPrepareCommandParser.__LIST_FLAGS:
			flag, rhs = tok.split('=', 1)
			rec[ArchPrepareCommandParser.__LIST_FLAGS[flag]].append(rhs)
		elif (not tok.startswith('-')) and None is rec['project']:
			rec['project'] = ArchPrepareCommandParser.__resolve_path(tok, cwd)
		return step
	# @used-by :meth:`ArchPrepareCommandParser.__consume_list_or_pos()`
	# @used-by :meth:`ArchPrepareCommandParser.__parse_tokens()`
	@staticmethod
	def __resolve_path(raw: str, cwd: Path | None, *, preserve_links: bool=False) -> Path:
		cand = normalize_host_path(raw)
		joined = cand if cand.is_absolute() else ((cwd / cand) if None is not cwd else cand)
		if preserve_links:
			abs_p = Path(os.path.abspath(str(joined)))
			r = abs_p if dfh_is_linked(abs_p) else joined.resolve()
		else:
			r = joined.resolve()
		return r
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_dispatch()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_send_message()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_subagent()`
	@staticmethod
	def extract_package_refs(text: str) -> list[str]:
		found: list[str] = []
		for raw in ArchPrepareCommandParser.__PKG_REF_RE.findall(str(text or '')):
			norm = raw.replace('\\', '/')
			if norm not in found:
				found.append(norm)
		return found
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_run_command()`
	# @used-by :meth:`test_arch_bounded_delta_convergence.ArchBoundedDeltaConvergenceTests.test_05_cli_remediation_flags_parser_and_protocol()`
	# @used-by :meth:`test_arch_pivot_divergence_and_builder_gate.ArchPivotDivergenceAndBuilderGateTests.test_04_epistemic_gate_blocks_pivot_required_and_verifies_writable_builder_receipt()`
	# @used-by :meth:`test_tier0_symbol_contract_verifier.Tier0SymbolContractVerifierTests.test_05_resolve_default_repo_acyclic_kind_scoping_and_convergence_key_roundtrip()`
	@staticmethod
	def parse_prepare_commands(command: str, *, cwd: Path | None=None) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		if 'arch-prepare' in str(command or ''):
			for seg in ShellSegmenter(command).split():
				parsed = ArchPrepareCommandParser.__parse_segment(seg, cwd)
				if None is not parsed:
					out.append(parsed)
		return out
