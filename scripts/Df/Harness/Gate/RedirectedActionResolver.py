# 2027-01-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any
from Df.Core.lib.state import df_is_windows
# 2027-01-01
# "Resolve redirected CLI denials in UnresolvedActionLedger":
# https://github.com/dmitry-ai/harness/issues/1592
class RedirectedActionResolver:
	ADVISORY_PREFIXES = ('[HARNESS ADVISORY]', '[HARNESS HINT]')
	SKIP_DENY_GATES = frozenset({'EXEC-1-LEGACY-POWERSHELL-GATE', 'EXEC-2-TEST-FAILFAST-GATE', 'FILE-3-JOURNAL-GATE', 'ON-DEMAND-RULE-READ-GATE', 'REVIEWER-ISOLATION-GATE', 'STALL-CIRCUIT-GATE'})
	__DEL_EXES = frozenset({'del', 'erase', 'rd', 'remove-item', 'ri', 'rm', 'rmdir'})
	__DEPLOY_EXES = frozenset({'ftp', 'lftp', 'ncftp', 'plink', 'pscp', 'psftp', 'rclone', 'rsync', 'scp', 'sftp', 'ssh', 'winscp'})
	__DEPLOY_GATES = frozenset({'APP-ASPECTS-GATE', 'MAGENTO-3'})
	__GH_ISSUE_WRITE_KEYS = frozenset({'cmd:df_github_issue:batch-close', 'cmd:df_github_issue:batch-create', 'cmd:df_github_issue:close', 'cmd:df_github_issue:comment', 'cmd:df_github_issue:create', 'cmd:df_github_issue:edit', 'cmd:df_github_issue:transfer-repo'})
	__SHELL_ONLY_SKIP_GATES = frozenset({'SUBPROCESS-HYGIENE-GATE'})
	__SHELL_WRAPPERS = frozenset({'bash', 'bash.exe', 'cmd', 'cmd.exe', 'powershell', 'powershell.exe', 'pwsh', 'pwsh.exe', 'sh'})
	__WORKTREE_CANONICAL_KEYS = frozenset({'cmd:harness:worktree-cleanup', 'cmd:harness:worktree-land'})
	# 2027-01-02
	# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
	# https://github.com/dmitry-ai/harness/issues/1711
	__WT_SEGS = ('ꘖ/♺/worktrees/', 'ꘖ/data/worktrees/')
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`RedirectedActionResolver.__matches_git_redirect()`
	@staticmethod
	def __cmd_has_path(cmd_norm: str, path_norm: str) -> bool:
		idx, plen, clen, r = (0, len(path_norm), len(cmd_norm), False)
		while path_norm and -1 != (pos := cmd_norm.find(path_norm, idx)):
			if (0 == pos or cmd_norm[pos - 1] in ' "\'=') and (pos + plen == clen or cmd_norm[pos + plen] in ' "\'/'):
				r = True
				break
			idx = pos + 1
		return r
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`RedirectedActionResolver.resolve_redirected_entries()`
	@classmethod
	def __matches_deploy(cls, allowed_key: str, entry_key: str, entry: Mapping[str, Any], outcome: Mapping[str, Any]) -> bool:
		toks = str(outcome.get('command') or '').lower().split() if 'cmd:harness:magento-deploy' == allowed_key and entry_key.startswith('cmd:exe:') and entry_key[8:].split(':', 1)[0] in cls.__DEPLOY_EXES else []
		return bool(toks) and any((a in toks for a in ('recover', 'run', 'stage'))) and '--dry-run' not in toks and 'verify-local' not in toks and str(entry.get('gate_name') or '') in cls.__DEPLOY_GATES and 'magento-deploy' in str(entry.get('reason') or '').lower()
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`RedirectedActionResolver.resolve_redirected_entries()`
	@classmethod
	def __matches_gh(cls, allowed_key: str, entry_key: str, entry: Mapping[str, Any]) -> bool:
		reason_low = str(entry.get('reason') or '').lower()
		return 'SCOPE-2-EXTERNAL-WRITE-GATE' == str(entry.get('gate_name') or '') and entry_key.startswith('cmd:exe:gh:') and ((allowed_key in cls.__GH_ISSUE_WRITE_KEYS and 'df_github_issue.py' in reason_low) or ('cmd:harness:github-release' == allowed_key and 'github-release' in reason_low))
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`RedirectedActionResolver.resolve_redirected_entries()`
	@classmethod
	def __matches_git_redirect(cls, allowed_key: str, entry_key: str, entry: Mapping[str, Any], outcome: Mapping[str, Any]) -> bool:
		cmd_n = cls.__norm_text(str(outcome.get('command') or ''))
		is_wt = allowed_key in cls.__WORKTREE_CANONICAL_KEYS and (not ('cmd:harness:worktree-land' == allowed_key and '--keep' in cmd_n.split())) and ('cmd:harness:worktree-cleanup' == entry_key or ('EXEC-5-GIT-GATE' == str(entry.get('gate_name') or '') and entry_key.startswith('cmd:git:') and entry_key.endswith(':worktree')))
		e_wts, c_wts = (cls.__wt_slugs(cls.__norm_text(str(entry.get('target_display') or ''))), cls.__wt_slugs(cmd_n)) if is_wt else (frozenset(), frozenset())
		return is_wt and (e_wts.issubset(c_wts) if e_wts else ((not c_wts) and bool(rr := cls.__norm_text(str(entry.get('repo_root') or '').strip()).rstrip('/')) and cls.__cmd_has_path(cmd_n, rr)))
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`RedirectedActionResolver.__matches_git_redirect()`
	@staticmethod
	def __norm_text(raw: str) -> str:
		return raw.replace('\\', '/').casefold() if df_is_windows() else raw.replace('\\', '/')
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`RedirectedActionResolver.__matches_git_redirect()`
	@classmethod
	def __wt_slugs(cls, text_norm: str) -> frozenset[str]:
		# 2027-01-02
		# "Route Gate and TurnStatePerimeterCheck runtime lookups to V3 contours (Slice B2)":
		# https://github.com/dmitry-ai/harness/issues/1711
		slugs: set[str] = set()
		for seg in cls.__WT_SEGS:
			idx, seg_len = (0, len(seg))
			while -1 != (pos := text_norm.find(seg, idx)):
				if (0 == pos or text_norm[pos - 1] in '/ "\'=') and (slug := text_norm[pos + seg_len:].split('/', 1)[0].split(' ', 1)[0].strip('"\'')):
					slugs.add(slug)
				idx = pos + seg_len
		return frozenset(slugs)
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__shell_inv_target()`
	@classmethod
	def build_shell_key(cls, inv: Any, scope: str, norm_cmd: str, git_sub_fn: Callable[[tuple[str, ...]], str]) -> str:
		from Df.Harness.Command.CommandParser import CommandParser
		hit = CommandParser.classify_invocation(inv)
		if None is not hit:
			r = f"cmd:{hit[0]}:{'worktree-cleanup' if 'harness' == hit[0] and hit[1] in ('worktree-clean', 'worktree-cleanup') else hit[1]}"
		elif 'git' == inv.executable:
			r = f"cmd:git:{scope}:{git_sub_fn(inv.args) or 'mut'}"
		elif inv.executable in cls.__SHELL_WRAPPERS:
			r = f'cmd:shell:{scope}'
		elif inv.executable in cls.__DEL_EXES and 'worktrees' in norm_cmd.lower():
			r = 'cmd:harness:worktree-cleanup'
		else:
			r = f'cmd:exe:{stem}:{scope}' if cls.is_valid_exe_stem(stem := Path(inv.executable).stem.lower()) else ''
		return r
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.read_unresolved()`
	@classmethod
	def is_ignored_entry(cls, entry: Mapping[str, Any]) -> bool:
		tk, gate = (str(entry.get('target_key') or ''), str(entry.get('gate_name') or ''))
		return bool(entry.get('resolved')) or gate in cls.SKIP_DENY_GATES or (gate in cls.__SHELL_ONLY_SKIP_GATES and tk.startswith('cmd:')) or (tk.startswith('cmd:exe:') and (not cls.is_valid_exe_stem(tk[8:].split(':', 1)[0])))
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`RedirectedActionResolver.build_shell_key()`
	# @used-by :meth:`RedirectedActionResolver.is_ignored_entry()`
	# @used-by tests/241–260/241.py::T241::t3
	@staticmethod
	def is_valid_exe_stem(stem: str) -> bool:
		return bool(stem) and any((ch.isalpha() for ch in stem)) and all((ch.isalnum() or ch in ('-', '_', '.') for ch in stem))
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.__update_locked()`
	# @used-by tests/241–260/241.py::T241::t5
	@classmethod
	def resolve_redirected_entries(cls, entries: dict[str, Any], target: Mapping[str, str], outcome: Mapping[str, Any], now: str) -> bool:
		allowed_key, changed = (str(target.get('target_key') or ''), False)
		for ek, entry in list(entries.items()):
			if isinstance(entry, dict) and (not entry.get('resolved')) and (cls.__matches_gh(allowed_key, ek, entry) or cls.__matches_git_redirect(allowed_key, ek, entry, outcome) or cls.__matches_deploy(allowed_key, ek, entry, outcome)):
				entries[ek] = {**entry, 'resolved': True, 'resolved_at': now, 'resolved_by': f'redirect:{allowed_key}'}
				changed = True
		return changed
	# 2027-01-01
	# "Resolve redirected CLI denials in UnresolvedActionLedger":
	# https://github.com/dmitry-ai/harness/issues/1592
	# @used-by :meth:`Df.Harness.Gate.UnresolvedActionLedger.UnresolvedActionLedger.record_outcome()`
	@classmethod
	def should_skip_denial(cls, gate: str, decision: Mapping[str, Any], *, is_shell: bool=True) -> bool:
		return gate in cls.SKIP_DENY_GATES or (is_shell and gate in cls.__SHELL_ONLY_SKIP_GATES) or bool((decision or {}).get('advisory')) or bool((decision or {}).get('soft_redirect')) or str((decision or {}).get('reason') or '').strip().startswith(cls.ADVISORY_PREFIXES)