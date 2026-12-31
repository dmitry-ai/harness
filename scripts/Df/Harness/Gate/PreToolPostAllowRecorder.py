# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
# 2026-12-31
# "Normalize cross-platform shell PreToolUse composition pipeline":
# https://github.com/dmitry-ai/harness/issues/1491
class PreToolPostAllowRecorder:
	SHELL_TOOLS = ShellCallNormalizer.SHELL_TOOLS
	__FAST_NON_CODE_EXTS = frozenset({'.csv', '.ini', '.json', '.jsonl', '.log', '.md', '.rst', '.toml', '.txt', '.xml', '.yaml', '.yml'})
	__WRITE_CLASS_TOOLS = frozenset({'edit', 'edit_file', 'multi_replace_file_content', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__run_chain()`
	# @used-by tests/201–220/209.py::T209::t6
	def __init__(self, pkg_name: str='agent_tools.gates') -> None:
		self.__pkg_name = pkg_name
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`PreToolPostAllowRecorder.record_post_allow()`
	def __record_issue_first_receipt(self, call: tuple[str, dict], payload: dict, decision: dict, *, defer_shell: bool=False) -> None:
		name, args = call
		is_shell, is_write = (name in self.SHELL_TOOLS, name in self.__WRITE_CLASS_TOOLS)
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and (is_write or (is_shell and (not defer_shell))) and isinstance(payload, dict) and payload:
			raw_p = str((args or {}).get('Path') or (args or {}).get('TargetFile') or (args or {}).get('AbsolutePath') or (args or {}).get('filePath') or (args or {}).get('file_path') or (args or {}).get('path') or '').strip() if is_write else ''
			if (is_shell or (raw_p and (not self.__is_issue_first_meta_path(raw_p)))) and (not self.__receipts_suppressed()):
				from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
				eff_name = ShellCallNormalizer.canonical_tool_name(name)
				eff_args = ShellCallNormalizer.normalize_args(name, args)
				IssueFirstPreToolReceipt.record_allowed_call(eff_name, eff_args, payload, decision)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`PreToolPostAllowRecorder.record_post_allow()`
	def __record_read_digest(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and (name in ('read', 'read_file', 'view_file') or name.endswith(('read_file', 'view_file'))) and isinstance(payload, dict) and any((payload.get(k) for k in ('conversationId', 'conversation_id', 'sessionId', 'session_id', 'transcriptPath'))):
			raw_p = next((str((args or {}).get(k) or '').strip() for k in ('Path', 'AbsolutePath', 'filePath', 'file_path', 'path') if str((args or {}).get(k) or '').strip()), '')
			if raw_p:
				from Df.Harness.Completion.CompactionHashVerifier import CompactionHashVerifier
				CompactionHashVerifier.record_pre_read_digest(raw_p, payload)
				norm_r = f"/{raw_p.replace('\\', '/').lower().lstrip('/')}"
				if norm_r.endswith('.md') and ('/rules/' in norm_r) and ('/.agents/rules/' not in norm_r):
					from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
					OnDemandRuleReadGate.record_allowed_read(raw_p, args, payload)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`PreToolPostAllowRecorder.record_post_allow()`
	def __record_repo_touch(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and name in self.__WRITE_CLASS_TOOLS and isinstance(payload, dict) and payload:
			from Df.Harness.Gate.RepoTouchLedger import RepoTouchLedger
			RepoTouchLedger.record_allowed_write(name, args, payload, decision)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`PreToolPostAllowRecorder.record_post_allow()`
	def __record_worktree_edit(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and name in ('write_file', 'edit_file'):
			raw_p = str((args or {}).get('Path') or '').strip()
			if raw_p:
				cwd_raw = str((payload or {}).get('cwd') or '').strip()
				cand = Path(raw_p)
				target = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
				start = target if target.is_dir() else target.parent
				wt = next((anc for anc in (start, *start.parents) if (anc / '.git').exists()), None)
				if None is not wt and (wt / '.git').is_file() and target.is_relative_to(wt):
					from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
					from Df.Harness.Tdd.Enforcement import Enforcement as TddEnforcement
					_, new_text, _, _ = TddEnforcement.compute_edited_content(name, args, target)
					WorktreeAuditPolicy.record_allowed_worktree_edit(wt, target.relative_to(wt).as_posix(), new_text=new_text)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`PreToolPostAllowRecorder.record_post_allow()`
	def __record_write_classification(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'allow' == decision.get('decision') and 'agent_tools.gates' == self.__pkg_name and name in self.__WRITE_CLASS_TOOLS:
			raw_p = str((args or {}).get('Path') or (args or {}).get('TargetFile') or (args or {}).get('AbsolutePath') or (args or {}).get('path') or '').strip()
			if raw_p:
				p_obj = Path(raw_p)
				if (p_obj.suffix.lower() not in self.__FAST_NON_CODE_EXTS or 'cmakelists.txt' == p_obj.name.lower()) and (not self.__receipts_suppressed()):
					from Df.Harness.Tdd.WriteClassificationReceipt import WriteClassificationReceipt
					WriteClassificationReceipt.record_allowed_write(name, args, payload, decision)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__run_chain()`
	# @used-by tests/201–220/209.py::T209::t6
	def record_post_allow(self, call: tuple[str, dict], payload: dict, decision: dict, *, defer_shell: bool=False) -> None:
		name, args = call
		self.__record_worktree_edit(name, args, payload, decision)
		self.__record_write_classification(name, args, payload, decision)
		self.__record_read_digest(name, args, payload, decision)
		self.__record_repo_touch(name, args, payload, decision)
		self.__record_issue_first_receipt(call, payload, decision, defer_shell=defer_shell)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__run_chain()`
	# @used-by tests/201–220/209.py::T209::t6
	def record_stall_outcome(self, call: tuple[str, dict], payload: dict, decision: dict, denial: tuple[str | None, str | None]) -> None:
		name, args = call
		if 'agent_tools.gates' == self.__pkg_name and (name in self.SHELL_TOOLS or name in ('edit_file', 'invoke_subagent', 'write_file')) and isinstance(payload, dict) and payload:
			from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
			eff_name = ShellCallNormalizer.canonical_tool_name(name)
			eff_args = ShellCallNormalizer.normalize_args(name, args)
			StallCircuitGate().record_outcome(eff_name, eff_args, payload, decision, denied_gate=denial[0], denied_reason=denial[1])
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__run_chain()`
	# @used-by tests/201–220/209.py::T209::t6
	def record_unresolved_action(self, name: str, args: dict, payload: dict, decision: dict) -> None:
		if 'agent_tools.gates' == self.__pkg_name and isinstance(payload, dict) and payload and name in (self.__WRITE_CLASS_TOOLS | self.SHELL_TOOLS | {'apply_patch', 'patch'}):
			from Df.Harness.Gate.UnresolvedActionLedger import UnresolvedActionLedger
			eff_name = ShellCallNormalizer.canonical_tool_name(name)
			eff_args = ShellCallNormalizer.normalize_args(name, args)
			UnresolvedActionLedger.record_outcome(eff_name, eff_args, payload, decision)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`PreToolPostAllowRecorder.__record_issue_first_receipt()`
	@staticmethod
	def __is_issue_first_meta_path(raw_p: str) -> bool:
		parts = Path(raw_p).parts if raw_p else ()
		wt = next((i + 4 for i in range(len(parts) - 3) if ('\ua616', 'data', 'worktrees') == (parts[i], parts[i + 1].lower(), parts[i + 2].lower())), 0)
		return any((p in ('\ua616', '\ua66e', '.git') for p in parts[wt:]))
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :meth:`PreToolPostAllowRecorder.__record_issue_first_receipt()`
	# @used-by :meth:`PreToolPostAllowRecorder.__record_write_classification()`
	@staticmethod
	def __receipts_suppressed() -> bool:
		from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
		return ExecutionReceiptRepository.is_suppressed(from_runner=True)
