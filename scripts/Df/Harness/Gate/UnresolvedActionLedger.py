# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from Df.Core.lib.git import df_git_root
from Df.Core.lib.state import df_is_windows
# 2027-01-01
# "Resolve redirected CLI denials in UnresolvedActionLedger":
# https://github.com/dmitry-ai/harness/issues/1592
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.RedirectedActionResolver import RedirectedActionResolver
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
import json
import re
_GATE_RE = re.compile(r'^REJECTED\s*\(([^)]+)\)\s*:', re.I)
_SAFE_KEY_RE = re.compile(r'[^A-Za-z0-9_.-]+')
# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
class UnresolvedActionLedger:
	LOCK_TIMEOUT_SECONDS = 1.5
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	SHELL_TOOLS = ShellCallNormalizer.SHELL_TOOLS
	SUFFIX = '-unresolved-actions.json'
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	TARGET_DISPLAY_MAX_LEN = 160
	WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	__CD_EXES = frozenset({'cd', 'chdir', 'push-location', 'pushd', 'set-location', 'sl'})
	__DIR_ARG_KEYS = ('Cwd', 'DirectoryPath', 'cwd', 'workdir')
	__GIT_READ_SUBCMDS = frozenset({'cat-file', 'check-ignore', 'describe', 'diff', 'grep', 'log', 'ls-files', 'ls-remote', 'ls-tree', 'merge-base', 'rev-list', 'rev-parse', 'show', 'status'})
	__HARNESS_READ_CMDS = frozenset({'answer-check', 'answer-prepare', 'arch-check', 'arch-pivot-input', 'arch-prepare', 'arch-prepare-pivot', 'arch-review-input', 'arch-verify-factual-claim', 'code-outline', 'doctor', 'evidence-excerpt', 'git-read', 'issue-first-check', 'land-status', 'lite-status', 'policy-instructions', 'recover-checkpoint', 'rules-audit', 'tdd-check', 'test-watchdog', 'turn-begin', 'worktree-status', 'xref-check'})
	__ISSUE_READ_CMDS = frozenset({'audit-repo', 'fetch', 'lint'})
	__NULL_SINKS = frozenset({'$null', '/dev/null', 'nul', 'nul:'})
	__PATCH_FILE_PREFIXES = ('*** Add File:', '*** Delete File:', '*** Move to:', '*** Update File:')
	__PATCH_KEYS = ('diff', 'input', 'patch', 'patchText')
	__READONLY_EXES = frozenset({'cat', 'cd', 'chdir', 'dir', 'echo', 'find', 'findstr', 'get-childitem', 'get-content', 'get-item', 'get-location', 'grep', 'head', 'ls', 'pop-location', 'popd', 'printf', 'push-location', 'pushd', 'pwd', 'pytest', 'rg', 'select-string', 'set-location', 'sl', 'stat', 'tail', 'test-path', 'type', 'unittest', 'wc', 'where', 'which'})
	__WRITE_PATH_KEYS = ('AbsolutePath', 'FilePath', 'Path', 'TargetFile', 'filePath', 'file_path', 'path')
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__resolve_file_targets()`
	# @used-by :meth:`UnresolvedActionLedger.__shell_inv_target()`
	@classmethod
	def __build_file_target(cls, full: Path) -> dict[str, str] | None:
		return None if cls.__is_scratch_path(full) else {'repo_root': cls.__norm_path(repo) if None is not (repo := df_git_root(full)) else '', 'target_display': full.as_posix(), 'target_key': f'file:{cls.__norm_path(full)}'}
	# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
	# @used-by :meth:`UnresolvedActionLedger.__parent_binding()`
	# @used-by tests/1–20/19.py::T19::t11
	@classmethod
	def __can_have_parent_binding(cls, turns_dir: Path, raw_cid: str) -> bool:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		p = turns_dir / f'{raw_cid.strip().lower()}-active-context.json'
		return turns_dir.is_dir() and any(turns_dir.glob('*.json')) and (not (p.is_file() and (not HookWorkspaceLocator.is_link(p)) and 'primary' == str(cls.__read_raw(p).get('role') or '').strip().lower()))
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`UnresolvedActionLedger.__update_locked()`
	@classmethod
	def __denied_entry(cls, prev: Mapping[str, Any], target: Mapping[str, str], outcome: Mapping[str, Any], now: str) -> dict[str, Any]:
		from Df.Harness.Gate.LandedRepoResolutionSpecification import LandedRepoResolutionSpecification
		r: dict[str, Any] = {'denied_at': now, 'first_denied_at': str(prev.get('first_denied_at') or now), 'gate_name': str(outcome['gate']), 'reason': str(outcome['reason'])[:400], 'repo_root': target['repo_root'], 'resolved': False, 'resolved_at': None, 'resolved_by': None, 'target_display': target['target_display'], 'target_key': target['target_key'], 'tool_name': str(outcome['tool'])}
		prev_git = isinstance(prev, Mapping) and (not prev.get('resolved')) and ('target_repos' in prev or 'EXEC-5-MAIN-CHECKOUT-GIT-GATE' == str(prev.get('gate_name') or ''))
		return LandedRepoResolutionSpecification.enrich_denied_entry(r, prev, outcome, cls.__norm_path) if prev_git or ('EXEC-5-MAIN-CHECKOUT-GIT-GATE' == outcome['gate'] and outcome['tool'] in cls.SHELL_TOOLS) else r
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__resolve_file_targets()`
	# @used-by :meth:`UnresolvedActionLedger.__resolve_shell_targets()`
	# @used-by :meth:`UnresolvedActionLedger.record_outcome()`
	# @used-by tests/101–120/106.py::T106::t17
	@classmethod
	def __effective_cwd(cls, args: Mapping[str, Any], payload: Mapping[str, Any]) -> Path | None:
		# 2026-12-28
		# "Resolve landed worktree git denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1149
		base = p.resolve() if (s := cls.__fix_msys_path(str(payload.get('cwd') or '').strip())) and (p := Path(s)).is_absolute() else None
		arg = Path(a) if (a := cls.__fix_msys_path(cls.__first_arg(args, cls.__DIR_ARG_KEYS))) else None
		return (arg.resolve() if arg.is_absolute() else ((base / arg).resolve() if None is not base and (not arg.drive) else None)) if None is not arg else base
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__shell_inv_target()`
	@classmethod
	def __extract_git_repo(cls, inv: Any, cwd: Path | None) -> str:
		# 2026-12-28
		# "Resolve landed worktree git denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1149
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		cand = cwd
		for k, raw in (GitWriteCommandInspector.parse_git_argv(inv.args)[1] if 'git' == inv.executable else ()):
			cand = cls.__resolve_abs_path(raw.strip(), cand) if '-C' == k and raw.strip() else cand
		return cls.__norm_path(repo) if None is not (repo := df_git_root(cand) if None is not cand else None) else ''
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__resolve_file_targets()`
	@classmethod
	def __extract_patch_paths(cls, raw_patch: str, cwd: Path | None) -> list[Path]:
		# 2027-01-01
		# "Resolve redirected CLI denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1592
		lines = (raw_patch or '').splitlines()
		end = next((i for i, ln in enumerate(lines) if ln.startswith('*** End Patch')), len(lines))
		raws = [ln.split(':', 1)[1].strip() for ln in lines[:end] if ln.startswith(cls.__PATCH_FILE_PREFIXES)] if any((ln.startswith('*** Begin Patch') or ln.startswith(cls.__PATCH_FILE_PREFIXES) for ln in lines)) else cls.__parse_unified_headers(lines)
		return [cls.__resolve_abs_path(p, cwd) for p in raws if p and '/dev/null' != p]
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__effective_cwd()`
	# @used-by :meth:`UnresolvedActionLedger.__resolve_file_targets()`
	# @used-by :meth:`UnresolvedActionLedger.__resolve_shell_targets()`
	# @used-by :meth:`UnresolvedActionLedger.record_outcome()`
	@staticmethod
	def __first_arg(args: Mapping[str, Any], keys: tuple[str, ...]) -> str:
		return next((str(args.get(k) or '').strip() for k in keys if str(args.get(k) or '').strip()), '')
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__effective_cwd()`
	# @used-by :meth:`UnresolvedActionLedger.__resolve_abs_path()`
	# @used-by tests/101–120/106.py::T106::t17
	# @used-by tests/61–80/63.py::T63::t8
	@staticmethod
	def __fix_msys_path(raw: str) -> str:
		# 2026-12-28
		# "Resolve landed worktree git denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1149
		r = raw
		if df_is_windows() and str(raw).startswith('/'):
			from Df.Harness.Git.MainCheckoutMutationSpecification import MainCheckoutMutationSpecification
			r = MainCheckoutMutationSpecification.normalize_host_path_str(raw)
		return r
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__is_mutating_inv()`
	# @used-by :meth:`UnresolvedActionLedger.__shell_inv_target()`
	@staticmethod
	def __git_subcommand(args: tuple[str, ...]) -> str:
		# 2026-12-28
		# "Resolve landed worktree git denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1149
		from Df.Harness.Command.GitWriteCommandInspector import GitWriteCommandInspector
		return str(args[sub_idx]).lower() if None is not (sub_idx := GitWriteCommandInspector.parse_git_argv(args)[0]) else ''
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__resolve_shell_targets()`
	@classmethod
	def __is_mutating_inv(cls, inv: Any, cwd: Path | None=None) -> bool:
		# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
		from Df.Harness.Command.CommandParser import CommandParser
		hit = None if inv.is_non_exec else CommandParser.classify_invocation(inv)
		if any((None is not cls.__is_mutating_redirect(op, tgt, cwd) for op, tgt in inv.redirects)):
			r = True
		elif inv.is_non_exec or (inv.is_python and 'module' == inv.python_target_kind and inv.python_target in ('pytest', 'unittest')):
			r = False
		elif None is not hit:
			r = not (('harness' == hit[0] and hit[1] in cls.__HARNESS_READ_CMDS) or ('df_github_issue' == hit[0] and hit[1] in cls.__ISSUE_READ_CMDS) or 'validate_links' == hit[0])
		else:
			r = cls.__git_subcommand(inv.args) not in cls.__GIT_READ_SUBCMDS if 'git' == inv.executable else inv.executable not in cls.__READONLY_EXES
		return r
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__is_mutating_inv()`
	# @used-by :meth:`UnresolvedActionLedger.__shell_inv_target()`
	@classmethod
	def __is_mutating_redirect(cls, op: str, tgt: str, cwd: Path | None) -> Path | None:
		raw = str(tgt or '').strip().strip('\'"') if op.endswith('>') else ''
		return full if raw and (not raw.startswith('&')) and raw.lower() not in cls.__NULL_SINKS and (not cls.__is_scratch_path(full := cls.__resolve_abs_path(raw, cwd))) else None
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__build_file_target()`
	# @used-by :meth:`UnresolvedActionLedger.__is_mutating_redirect()`
	@staticmethod
	def __is_scratch_path(full: Path) -> bool:
		parts = [p.casefold() for p in full.parts]
		return any((2 + idx < len(parts) and ('ꘖ', 'data', 'scratch') == (parts[idx], parts[idx + 1], parts[idx + 2]) for idx in range(len(parts))))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__build_file_target()`
	# @used-by :meth:`UnresolvedActionLedger.__denied_entry()`
	# @used-by :meth:`UnresolvedActionLedger.__extract_git_repo()`
	# @used-by :meth:`UnresolvedActionLedger.__receipt_turns_dirs()`
	# @used-by :meth:`UnresolvedActionLedger.__shell_inv_target()`
	# @used-by :meth:`UnresolvedActionLedger.read_unresolved()`
	@staticmethod
	def __norm_path(raw: Path | str) -> str:
		try:
			txt = Path(raw).resolve().as_posix()
		except OSError:
			txt = str(raw).replace('\\', '/')
		return txt.rstrip('/').casefold() if df_is_windows() else txt.rstrip('/')
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__resolve_binding()`
	@classmethod
	def __parent_binding(cls, norm: dict) -> dict[str, Any] | None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		raw_cid, _, t_path, found = HookWorkspaceLocator.resolve_payload_workspace(norm)
		r: dict[str, Any] | None = None
		# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
		if raw_cid and None is not found and cls.__can_have_parent_binding(found[1], raw_cid):
			be = HookWorkspaceLocator.active_backend(t_path, None)
			if (prim := cls.__parent_cid(norm, raw_cid, t_path, be)) and prim.lower() != raw_cid.lower():
				key = 'sessionId' if norm.get('sessionId') and (not norm.get('conversationId')) and None is t_path else 'conversationId'
				r = ActiveTurnPointer.resolve_turn_context({**{k: v for k, v in norm.items() if k not in ('conversationId', 'conversation_id', 'sessionId', 'session_id', 'transcriptPath')}, key: prim}, backend_override=be)
		return r
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__parent_binding()`
	@staticmethod
	def __parent_cid(norm: dict, raw_cid: str, t_path: Path | None, be: Path | None) -> str | None:
		from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
		from Df.Harness.Issue.TurnScopeResolver import TurnScopeResolver
		prim = HookWorkspaceLocator.summary_parent_cid(be, raw_cid.lower()) if None is not be else None
		return prim if None is not prim else TurnScopeResolver.resolve_primary_cid('opencode' if raw_cid.startswith('ses_') and None is t_path else ('antigravity' if norm.get('conversationId') or None is not t_path else 'codex'), raw_cid)
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__extract_patch_paths()`
	@staticmethod
	def __parse_unified_headers(lines: list[str]) -> list[str]:
		out, minus = ([], '')
		for ln in lines:
			if ln.startswith('--- '):
				minus = '' if '/dev/null' == (c := ln[4:].split('\t', 1)[0].strip().removeprefix('a/')) else c
			elif ln.startswith('+++ '):
				p = ln[4:].split('\t', 1)[0].strip().removeprefix('b/')
				out.extend((hit,) if (hit := minus if '/dev/null' == p else p) else ())
				minus = ''
		return out
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__can_have_parent_binding()`
	# @used-by :meth:`UnresolvedActionLedger.__update_locked()`
	# @used-by :meth:`UnresolvedActionLedger.read_unresolved()`
	@staticmethod
	def __read_raw(path: Path) -> dict[str, Any]:
		try:
			doc = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else None
		except (OSError, ValueError):
			doc = None
		return doc if isinstance(doc, dict) else {}
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.read_unresolved()`
	@classmethod
	def __receipt_turns_dirs(cls, turns_dir: Path, entries: Mapping[str, Any]) -> list[Path]:
		seen, dirs = ({cls.__norm_path(turns_dir)}, [turns_dir])
		# 2026-12-28
		# "Resolve landed worktree git denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1149
		for raw in dict.fromkeys((str(v).strip() for it in entries.values() if isinstance(it, dict) and (not it.get('resolved')) for v in (it.get('repo_root'), *(it.get('target_repos') if isinstance(it.get('target_repos'), list) else ())) if isinstance(v, (str, Path)) and str(v).strip())):
			if None is not (cand := ExecutionReceiptRepository.resolve_turns_dir(Path(raw))) and (nk := cls.__norm_path(cand)) not in seen:
				seen.add(nk)
				dirs.append(cand)
		return dirs
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__extract_git_repo()`
	# @used-by :meth:`UnresolvedActionLedger.__extract_patch_paths()`
	# @used-by :meth:`UnresolvedActionLedger.__is_mutating_redirect()`
	# @used-by :meth:`UnresolvedActionLedger.__resolve_file_targets()`
	# @used-by :meth:`UnresolvedActionLedger.__step_cwd_stack()`
	@classmethod
	def __resolve_abs_path(cls, raw: str, cwd: Path | None) -> Path:
		return p.resolve() if (p := Path(cls.__fix_msys_path(raw))).is_absolute() else ((cwd / p).resolve() if None is not cwd else p.resolve())
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.record_outcome()`
	@classmethod
	def __resolve_binding(cls, payload: dict) -> dict[str, Any] | None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		# 2027-01-01
		# "Resolve redirected CLI denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1592
		norm = {**payload, **({'conversationId': payload['conversation_id']} if payload.get('conversation_id') and (not payload.get('conversationId')) else {}), **({'sessionId': payload['session_id']} if payload.get('session_id') and (not payload.get('sessionId')) else {})}
		return r if None is not (r := ActiveTurnPointer.resolve_turn_context(norm)) else cls.__parent_binding(norm)
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__resolve_targets()`
	@classmethod
	def __resolve_file_targets(cls, name: str, args: dict, payload: dict) -> list[dict[str, str]]:
		cwd, raw_p = (cls.__effective_cwd(args, payload), cls.__first_arg(args, cls.__PATCH_KEYS) if name in ('apply_patch', 'patch') else '')
		paths = cls.__extract_patch_paths(raw_p, cwd) if raw_p else []
		if not paths and (raw := cls.__first_arg(args, cls.__WRITE_PATH_KEYS)):
			paths = [cls.__resolve_abs_path(raw, cwd)]
		return list({t['target_key']: t for fp in paths if None is not (t := cls.__build_file_target(fp))}.values())
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__resolve_targets()`
	# @used-by tests/101–120/106.py::T106::t17
	@classmethod
	def __resolve_shell_targets(cls, args: dict, payload: dict, verdict: str) -> list[dict[str, str]]:
		# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
		from Df.Harness.Command.CommandParser import CommandParser
		# 2027-01-01
		# "Resolve redirected CLI denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1592
		cmd = cls.__first_arg(args, ShellCallNormalizer.CMD_KEYS)
		stack, muts = ([cls.__effective_cwd(args, payload)], [])
		for inv in (CommandParser.parse_all(cmd) if cmd else ()):
			if (not cls.__step_cwd_stack(stack, inv)) and cls.__is_mutating_inv(inv, stack[-1]):
				muts.append((inv, stack[-1]))
		norm_cmd, chosen = (' '.join(cmd.split()), [muts[-1]] if muts and 'deny' == verdict else muts)
		return list({t['target_key']: t for inv, icwd in chosen if None is not (t := cls.__shell_inv_target(inv, icwd, norm_cmd))}.values())
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.record_outcome()`
	@classmethod
	def __resolve_targets(cls, name: str, args: dict, payload: dict, verdict: str) -> list[dict[str, str]]:
		return cls.__resolve_file_targets(name, args, payload) if name in cls.WRITE_TOOLS else (cls.__resolve_shell_targets(args, payload, verdict) if name in cls.SHELL_TOOLS else [])
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.ledger_path()`
	# @used-by :meth:`UnresolvedActionLedger.record_outcome()`
	@staticmethod
	def __safe_key(turn_key: str) -> str:
		return _SAFE_KEY_RE.sub('_', str(turn_key or '').strip()).strip('_') or 'turn'
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.__resolve_shell_targets()`
	@classmethod
	def __shell_inv_target(cls, inv: Any, cwd: Path | None, norm_cmd: str) -> dict[str, str] | None:
		redir = next((rp for op, tgt in inv.redirects if None is not (rp := cls.__is_mutating_redirect(op, tgt, cwd))), None)
		ft = cls.__build_file_target(redir) if None is not redir else None
		# 2027-01-01
		# "Resolve redirected CLI denials in UnresolvedActionLedger":
		# https://github.com/dmitry-ai/harness/issues/1592
		repo = '' if None is not ft else cls.__extract_git_repo(inv, cwd)
		sk = '' if None is not ft else RedirectedActionResolver.build_shell_key(inv, repo or (cls.__norm_path(cwd) if None is not cwd else ''), norm_cmd, cls.__git_subcommand)
		return ft if None is not ft else ({'repo_root': repo, 'target_display': norm_cmd[:cls.TARGET_DISPLAY_MAX_LEN], 'target_key': sk} if sk else None)
	# 2026-12-28
	# "Resolve landed worktree git denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1149
	# @used-by :meth:`UnresolvedActionLedger.__resolve_shell_targets()`
	@classmethod
	def __step_cwd_stack(cls, stack: list[Path | None], inv: Any) -> bool:
		exe = inv.executable
		if exe in ('pop-location', 'popd') and 1 < len(stack):
			stack.pop()
		elif exe in cls.__CD_EXES and (nxt := next((a.split(':', 1)[1] if a.lower().startswith(('-path:', '-literalpath:')) else a for a in inv.args if a and '/d' != a.lower() and (a.lower().startswith(('-path:', '-literalpath:')) or (not a.startswith('-')))), '')) and '-' != nxt:
			stack.append(cls.__resolve_abs_path(nxt, stack[-1])) if exe in ('push-location', 'pushd') else stack.__setitem__(-1, cls.__resolve_abs_path(nxt, stack[-1]))
		return exe in cls.__CD_EXES or exe in ('pop-location', 'popd')
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.record_outcome()`
	@classmethod
	def __update_locked(cls, path: Path, binding: dict[str, Any], targets: list[dict[str, str]], outcome: Mapping[str, Any]) -> None:
		entries = dict(raw_e) if isinstance((raw_e := cls.__read_raw(path).get('entries')), dict) else {}
		now, verdict, changed = (datetime.now(timezone.utc).isoformat(), str(outcome['verdict']), False)
		for target in targets:
			tk_key = target['target_key']
			if 'deny' == verdict:
				# 2026-12-28
				# "Resolve landed worktree git denials in UnresolvedActionLedger":
				# https://github.com/dmitry-ai/harness/issues/1149
				entries[tk_key] = cls.__denied_entry(entries.get(tk_key) if isinstance(entries.get(tk_key), dict) else {}, target, outcome, now)
				changed = True
			elif tk_key in entries and isinstance(entries[tk_key], dict) and (not entries[tk_key].get('resolved')):
				entries[tk_key] = {**entries[tk_key], 'resolved': True, 'resolved_at': now, 'resolved_by': f"allow:{outcome['tool']}"}
				changed = True
			# 2027-01-01
			# "Resolve redirected CLI denials in UnresolvedActionLedger":
			# https://github.com/dmitry-ai/harness/issues/1592
			changed = ('allow' == verdict and RedirectedActionResolver.resolve_redirected_entries(entries, target, outcome, now)) or changed
		if changed:
			out = {'conversation_id': str(binding.get('session_id') or '').strip().lower(), 'entries': {str(k): v for k, v in sorted(entries.items())}, 'turn_key': str(binding.get('turn_key') or '').strip(), 'updated_at': now}
			dfh_replace_bytes(path, (json.dumps(out, ensure_ascii=False, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`UnresolvedActionLedger.read_unresolved()`
	# @used-by :meth:`UnresolvedActionLedger.record_outcome()`
	# @used-by tests/101–120/106.py::T106::t10
	# @used-by tests/101–120/106.py::T106::t11
	# @used-by tests/101–120/106.py::T106::t12
	# @used-by tests/101–120/106.py::T106::t13
	# @used-by tests/101–120/106.py::T106::t14
	# @used-by tests/101–120/106.py::T106::t17
	# @used-by tests/101–120/106.py::T106::t19
	# @used-by tests/101–120/106.py::T106::t3
	# @used-by tests/101–120/106.py::T106::t5
	# @used-by tests/101–120/106.py::T106::t8
	# @used-by tests/101–120/106.py::T106::t9
	# @used-by tests/241–260/241.py::T241::t4
	# @used-by tests/241–260/256.py::T256::t9
	# @used-by tests/61–80/66.py::T66::t12
	# @used-by tests/61–80/66.py::T66::t14
	# @used-by tests/61–80/66.py::T66::t15
	# @used-by tests/61–80/66.py::T66::t16
	@classmethod
	def ledger_path(cls, turns_dir: Path, turn_key: str) -> Path:
		return Path(turns_dir) / f'{cls.__safe_key(turn_key)}{cls.SUFFIX}'
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`Df.Harness.Gate.RefusalBannerSpecification.RefusalBannerSpecification.evaluate_unfinished_work()`
	# @used-by :meth:`Df.Harness.Gate.SelfRepairContextSpecification.SelfRepairContextSpecification.__has_active_blocker()`
	# @used-by :meth:`Df.Harness.Gate.StopChecksGate.StopChecksGate.__check_unfinished_work_banner()`
	# @used-by :meth:`Df.Harness.Policy.PriorAssistantContextReader.PriorAssistantContextReader.__collect_recent_denials()`
	# @used-by tests/101–120/106.py::T106::t10
	# @used-by tests/101–120/106.py::T106::t11
	# @used-by tests/101–120/106.py::T106::t12
	# @used-by tests/101–120/106.py::T106::t13
	# @used-by tests/101–120/106.py::T106::t14
	# @used-by tests/101–120/106.py::T106::t15
	# @used-by tests/101–120/106.py::T106::t17
	# @used-by tests/101–120/106.py::T106::t18
	# @used-by tests/101–120/106.py::T106::t19
	# @used-by tests/101–120/106.py::T106::t8
	# @used-by tests/101–120/106.py::T106::t9
	# @used-by tests/201–220/219.py::T219::t3
	# @used-by tests/201–220/220.py::T220::t3
	# @used-by tests/241–260/241.py::T241::t1
	# @used-by tests/241–260/241.py::T241::t2
	# @used-by tests/241–260/241.py::T241::t3
	# @used-by tests/241–260/241.py::T241::t4
	# @used-by tests/241–260/256.py::T256::t9
	# @used-by tests/61–80/63.py::T63::t1
	# @used-by tests/61–80/63.py::T63::t12
	# @used-by tests/61–80/63.py::T63::t14
	# @used-by tests/61–80/63.py::T63::t16
	# @used-by tests/61–80/63.py::T63::t17
	# @used-by tests/61–80/63.py::T63::t18
	# @used-by tests/61–80/63.py::T63::t19
	# @used-by tests/61–80/63.py::T63::t2
	# @used-by tests/61–80/63.py::T63::t3
	# @used-by tests/61–80/63.py::T63::t8
	# @used-by tests/61–80/66.py::T66::t11
	# @used-by tests/61–80/66.py::T66::t12
	# @used-by tests/61–80/66.py::T66::t13
	# @used-by tests/61–80/66.py::T66::t14
	# @used-by tests/61–80/66.py::T66::t15
	# @used-by tests/61–80/66.py::T66::t16
	# @used-by tests/61–80/66.py::T66::t6
	@classmethod
	def read_unresolved(cls, turns_dir: Path | None, turn_key: str | None, *, conversation_id: str | None=None) -> list[dict[str, Any]]:
		out: list[dict[str, Any]] = []
		if None is not turns_dir and str(turn_key or '').strip():
			doc = cls.__read_raw(cls.ledger_path(Path(turns_dir), str(turn_key)))
			raw = doc.get('entries') if isinstance(doc.get('entries'), dict) else {}
			from Df.Harness.Gate.GeneratedArtifactSpecification import GeneratedArtifactSpecification
			# 2026-12-29
			# "Resolve rotated worktree landings in LandedRepoResolutionSpecification":
			# https://github.com/dmitry-ai/harness/issues/1210
			from Df.Harness.Gate.LandedRepoResolutionSpecification import LandedRepoResolutionSpecification
			# 2026-12-30
			# "Use cleanup timestamp after verified fast-forward merge in LandedRepoResolutionSpecification":
			# https://github.com/dmitry-ai/harness/issues/1344
			spec = LandedRepoResolutionSpecification.for_turns(cls.__receipt_turns_dirs(Path(turns_dir), raw), str(conversation_id or doc.get('conversation_id') or '').strip(), cls.__norm_path) if raw else LandedRepoResolutionSpecification({}, cls.__norm_path)
			for _, it in sorted(raw.items()):
				# 2027-01-01
				# "Resolve redirected CLI denials in UnresolvedActionLedger":
				# https://github.com/dmitry-ai/harness/issues/1592
				if isinstance(it, dict) and (not RedirectedActionResolver.is_ignored_entry(it)):
					d_ts = ExecutionReceiptRepository.parse_iso_ts(it.get('denied_at'))
					if (not spec.is_entry_resolved(it, d_ts, cls.TARGET_DISPLAY_MAX_LEN)) and (not GeneratedArtifactSpecification.is_rebuilt_generated(it, d_ts)):
						out.append(dict(it))
		return out
	# 2026-12-27 "Implement unfinished-work refusal ledger and semantic completion classifier core": https://github.com/dmitry-ai/harness/issues/1024
	# @used-by :meth:`Df.Harness.Gate.PreToolPostAllowRecorder.PreToolPostAllowRecorder.record_unresolved_action()`
	# @used-by tests/101–120/106.py::T106::t15
	# @used-by tests/101–120/106.py::T106::t18
	# @used-by tests/241–260/241.py::T241::t1
	# @used-by tests/241–260/241.py::T241::t2
	# @used-by tests/241–260/241.py::T241::t3
	# @used-by tests/241–260/241.py::T241::t4
	# @used-by tests/61–80/63.py::T63::t1
	# @used-by tests/61–80/63.py::T63::t11
	# @used-by tests/61–80/63.py::T63::t12
	# @used-by tests/61–80/63.py::T63::t16
	# @used-by tests/61–80/63.py::T63::t17
	# @used-by tests/61–80/63.py::T63::t18
	# @used-by tests/61–80/63.py::T63::t19
	# @used-by tests/61–80/63.py::T63::t2
	# @used-by tests/61–80/63.py::T63::t6
	# @used-by tests/61–80/63.py::T63::t8
	# @used-by tests/61–80/66.py::T66::_seed_denial
	# @used-by tests/61–80/66.py::T66::t12
	# @used-by tests/61–80/66.py::T66::t14
	@classmethod
	def record_outcome(cls, name: str, args: dict, payload: dict | None, decision: dict) -> None:
		verdict = str((decision or {}).get('decision') or '')
		if verdict in ('allow', 'deny') and (name in cls.WRITE_TOOLS or name in cls.SHELL_TOOLS) and isinstance(payload, dict) and payload:
			# 2026-12-27 "Eliminate PreToolUse lazy-import and env-audit duration regressions": https://github.com/dmitry-ai/harness/issues/1042
			if None is not (binding := cls.__resolve_binding(payload)) and binding.get('turn_key'):
				tdir, tk = (Path(binding['turns_dir']), str(binding['turn_key']))
				path = cls.ledger_path(tdir, tk)
				# 2027-01-01
				# "Resolve redirected CLI denials in UnresolvedActionLedger":
				# https://github.com/dmitry-ai/harness/issues/1592
				targets = cls.__resolve_targets(name, args or {}, payload, verdict) if 'deny' == verdict or path.is_file() else []
				reason = str((decision or {}).get('reason') or '')
				gate = m.group(1).strip() if None is not (m := _GATE_RE.search(reason.strip())) else 'PRE-TOOL-GATE'
				if targets and (not ('deny' == verdict and RedirectedActionResolver.should_skip_denial(gate, decision or {}, is_shell=name in cls.SHELL_TOOLS))):
					try:
						with dfh_locked(tdir / f'{cls.__safe_key(tk)}-unresolved-actions.lock', timeout=cls.LOCK_TIMEOUT_SECONDS):
							cls.__update_locked(path, binding, targets, {'command': cls.__first_arg(args or {}, ShellCallNormalizer.CMD_KEYS), 'cwd': cls.__effective_cwd(args or {}, payload), 'gate': gate, 'reason': reason, 'tool': name, 'verdict': verdict})
					except (OSError, TimeoutError):
						pass