# 2026-12-06 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellLexer import ShellLexer
from Df.Harness.Tdd.Enforcement import Enforcement
import ast
import re
# 2026-12-06 "Add hook startup and manifest specifications to StagedGates and CanaryProbe": https://github.com/dmitry-ai/harness/issues/559
class TurnBeginCommandSpecification:
	ENTRY_FUNCTION = 'dfh_format_turn_begin_message'
	REQUIRED_CMD_FLAGS = ('--response-file', '--consume-input', '--platform')
	REQUIRED_SOURCE_TOKENS = ('turn_key=', 'conversation_id=', 'scratch_answer=', 'answer_prepare_cmd=', 'answer-prepare', '--response-file', '--consume-input', '--conversation', '--platform')
	TARGET_PATH = 'scripts/Df/Harness/lib/hook_pre_invocation_ops.py'
	__ANSWER_CMD_RE = re.compile(r'answer_prepare_cmd=(.+?)(?:\)\.?$|$)')
	__FIELD_RE = re.compile(r'\b(turn_key|conversation_id|scratch_answer)=([^,)]+)')
	# @used-by :meth:`TurnBeginCommandSpecification.__evaluate_answer_cmd()`
	@classmethod
	def __check_cmd_tokens(cls, tokens: list[str], fields: dict[str, str], expected_tk: str | None, expected_cid: str | None) -> list[str]:
		r: list[str] = []
		if 'answer-prepare' not in tokens:
			r.append('TurnBeginCommandSpecification: answer_prepare_cmd omits subcommand "answer-prepare"')
		if '--consume-input' not in tokens:
			r.append('TurnBeginCommandSpecification: answer_prepare_cmd omits "--consume-input"')
		resp_val = cls.__flag_value(tokens, '--response-file')
		if not resp_val or (fields.get('scratch_answer') and resp_val != fields['scratch_answer']):
			r.append('TurnBeginCommandSpecification: answer_prepare_cmd omits or mismatches "--response-file"')
		# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
		if cls.__flag_value(tokens, '--platform') not in ('antigravity', 'opencode'):
			r.append('TurnBeginCommandSpecification: answer_prepare_cmd omits "--platform antigravity" or "--platform opencode"')
		r.extend(cls.__check_target_flags(tokens, expected_tk, expected_cid))
		return r
	# @used-by :meth:`TurnBeginCommandSpecification.evaluate_message()`
	@staticmethod
	def __check_header_fields(fields: dict[str, str], expected_tk: str | None, expected_cid: str | None) -> list[str]:
		r: list[str] = []
		if not fields.get('turn_key') or (expected_tk and fields.get('turn_key') != expected_tk):
			r.append('TurnBeginCommandSpecification: PreInvocation message omits or mismatches "turn_key="')
		if not fields.get('scratch_answer'):
			r.append('TurnBeginCommandSpecification: PreInvocation message omits "scratch_answer="')
		if expected_cid and fields.get('conversation_id') != expected_cid:
			r.append('TurnBeginCommandSpecification: PreInvocation message omits or mismatches "conversation_id="')
		return r
	# @used-by :meth:`TurnBeginCommandSpecification.__check_cmd_tokens()`
	@classmethod
	def __check_target_flags(cls, tokens: list[str], expected_tk: str | None, expected_cid: str | None) -> list[str]:
		r: list[str] = []
		conv_val = cls.__flag_value(tokens, '--conversation')
		tk_val = cls.__flag_value(tokens, '--turn-key')
		if expected_cid and conv_val != expected_cid:
			r.append('TurnBeginCommandSpecification: answer_prepare_cmd omits or mismatches "--conversation"')
		elif (not expected_cid) and (not conv_val) and (not tk_val):
			r.append('TurnBeginCommandSpecification: answer_prepare_cmd omits both "--conversation" and "--turn-key"')
		elif expected_tk and (not conv_val) and tk_val != expected_tk:
			r.append('TurnBeginCommandSpecification: answer_prepare_cmd mismatches "--turn-key"')
		return r
	# @used-by :meth:`TurnBeginCommandSpecification.evaluate_source()`
	@classmethod
	def __collect_string_blob(cls, tree: ast.Module) -> tuple[str | None, list[str]]:
		funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
		if cls.ENTRY_FUNCTION not in funcs:
			r: tuple[str | None, list[str]] = (None, [f'TurnBeginCommandSpecification: missing function {cls.ENTRY_FUNCTION}'])
		else:
			queue = [cls.ENTRY_FUNCTION]
			visited: set[str] = set()
			parts: list[str] = []
			while queue:
				cur = queue.pop(0)
				if cur in visited:
					continue
				visited.add(cur)
				fn = funcs[cur]
				parts.extend(cls.__fn_string_constants(fn))
				for sub in ast.walk(fn):
					if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Name) and sub.func.id in funcs and sub.func.id not in visited:
						queue.append(sub.func.id)
			r = ('\n'.join(parts), [])
		return r
	# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
	# @used-by :meth:`TurnBeginCommandSpecification.evaluate_message()`
	@classmethod
	def __evaluate_answer_cmd(cls, cmd_str: str, fields: dict[str, str], expected_tk: str | None, expected_cid: str | None) -> list[str]:
		if cls.__has_unbalanced_quotes(cmd_str):
			r = ['TurnBeginCommandSpecification: malformed answer_prepare_cmd quoting: unbalanced quote']
		else:
			inv = CommandParser.parse_first(cmd_str)
			r = ['TurnBeginCommandSpecification: answer_prepare_cmd must not pass -X flags; use plain python with enable_cli_lazy_imports()'] if None is not inv and (inv.x_options or '-X' in inv.python_flags) else []
			tokens = [t.value for t in ShellLexer(cmd_str).tokenize() if 'word' == t.kind]
			r.extend(cls.__check_cmd_tokens(tokens, fields, expected_tk, expected_cid))
		return r
	# @used-by :meth:`TurnBeginCommandSpecification.evaluate_message()`
	@staticmethod
	def __extract_system_message(payload: Mapping[str, Any]) -> str | None:
		r: str | None = None
		steps = payload.get('injectSteps') if isinstance(payload, Mapping) else None
		if isinstance(steps, list) and steps and isinstance(steps[0], Mapping):
			sm = steps[0].get('systemMessage')
			if isinstance(sm, Mapping) and isinstance(sm.get('systemMessage'), str):
				r = sm['systemMessage']
		return r
	# @used-by :meth:`TurnBeginCommandSpecification.__check_cmd_tokens()`
	# @used-by :meth:`TurnBeginCommandSpecification.__check_target_flags()`
	@staticmethod
	def __flag_value(tokens: list[str], flag: str) -> str | None:
		r: str | None = None
		for idx, tok in enumerate(tokens):
			if tok == flag and idx + 1 < len(tokens):
				r = tokens[idx + 1]
				break
			if tok.startswith(f'{flag}='):
				r = tok.split('=', 1)[1]
				break
		return r
	# @used-by :meth:`TurnBeginCommandSpecification.__collect_string_blob()`
	@staticmethod
	def __fn_string_constants(fn: ast.FunctionDef) -> list[str]:
		doc_node = fn.body[0].value if fn.body and isinstance(fn.body[0], ast.Expr) and isinstance(fn.body[0].value, ast.Constant) and isinstance(fn.body[0].value.value, str) else None
		return [n.value for n in ast.walk(fn) if isinstance(n, ast.Constant) and isinstance(n.value, str) and n is not doc_node]
	# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
	# @used-by :meth:`TurnBeginCommandSpecification.__evaluate_answer_cmd()`
	@staticmethod
	def __has_unbalanced_quotes(text: str) -> bool:
		quote = ''
		for ch in text:
			if quote:
				if ch == quote:
					quote = ''
			elif ch in ('"', "'"):
				quote = ch
		return bool(quote)
	# @used-by :meth:`TurnBeginCommandSpecification.is_target()`
	# @used-by :meth:`TurnBeginCommandSpecification.verify_staged()`
	@staticmethod
	def __norm_rel(rel_path: str) -> str:
		r = str(rel_path or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# @used-by :meth:`TurnBeginCommandSpecification.verify_staged()`
	@staticmethod
	def __read_target_text(repo: Path, rel: str, use_index: bool) -> str | None:
		if use_index:
			r = Enforcement.git_index_text(repo, rel)
		else:
			fp = repo / rel
			r = fp.read_text(encoding='utf-8', errors='replace') if fp.is_file() else None
		return r
	# 2026-12-07 "Encapsulate CLI lazy_imports and add CommandRegexBanSpecification": https://github.com/dmitry-ai/harness/issues/567
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops._evaluate_hook_spec_report()`
	# @used-by :meth:`TurnBeginCommandSpecification.is_message_satisfied()`
	# @used-by :meth:`test_command_regex_ban.TestCommandRegexBanAndCliLazyImports.test_turn_begin_command_specification_rejects_x_flags_and_accepts_plain_python()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_04_turn_begin_command_spec_validates_source_and_runtime_message()`
	# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_02_pre_invocation_gate_opencode_turn_begin_pointer_and_dedup()`
	# @used-by :meth:`test_opencode_hooks.OpenCodeLifecycleHooksTests.test_04_turn_begin_command_spec_and_startup_budget()`
	@classmethod
	def evaluate_message(cls, payload: Mapping[str, Any], *, expected_turn_key: str | None=None, expected_conversation_id: str | None=None) -> list[str]:
		msg = cls.__extract_system_message(payload)
		if None is msg:
			r = ['TurnBeginCommandSpecification: PreInvocation payload lacks injectSteps[0].systemMessage.systemMessage']
		else:
			fields = {k: v.strip() for k, v in cls.__FIELD_RE.findall(msg)}
			r = cls.__check_header_fields(fields, expected_turn_key, expected_conversation_id)
			m_cmd = cls.__ANSWER_CMD_RE.search(msg)
			if None is m_cmd:
				r.append('TurnBeginCommandSpecification: PreInvocation message omits "answer_prepare_cmd="')
			else:
				r.extend(cls.__evaluate_answer_cmd(m_cmd.group(1).strip(), fields, expected_turn_key, expected_conversation_id))
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @used-by :meth:`TurnBeginCommandSpecification.is_satisfied_by()`
	# @used-by :meth:`TurnBeginCommandSpecification.verify_staged()`
	@classmethod
	def evaluate_source(cls, source: str, *, rel_path: str=TARGET_PATH) -> list[str]:
		try:
			tree = ast.parse(source or '')
		except SyntaxError as exc:
			r = [f'TurnBeginCommandSpecification: syntax error in {rel_path}: {exc.msg}']
		else:
			blob, errs = cls.__collect_string_blob(tree)
			if None is blob:
				r = errs
			else:
				missing = [tok for tok in cls.REQUIRED_SOURCE_TOKENS if tok not in blob]
				r = [f"TurnBeginCommandSpecification: {cls.ENTRY_FUNCTION} in {rel_path} omits required token(s): {', '.join(missing)}"] if missing else []
		return r
	# @used-by :meth:`test_active_worktrees_diagnostics.ActiveWorktreesDiagnosticsTests.test_03_turn_begin_message_and_worktree_isolation_gate_surface_active_worktrees()`
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_04_turn_begin_command_spec_validates_source_and_runtime_message()`
	@classmethod
	def is_message_satisfied(cls, payload: Mapping[str, Any], *, expected_turn_key: str | None=None, expected_conversation_id: str | None=None) -> bool:
		return 0 == len(cls.evaluate_message(payload, expected_turn_key=expected_turn_key, expected_conversation_id=expected_conversation_id))
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_04_turn_begin_command_spec_validates_source_and_runtime_message()`
	@classmethod
	def is_satisfied_by(cls, source: str) -> bool:
		return 0 == len(cls.evaluate_source(source))
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedHookSpecsCheck.StagedHookSpecsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__is_spec_target()`
	# @used-by :meth:`TurnBeginCommandSpecification.verify_staged()`
	@classmethod
	def is_target(cls, rel_path: str) -> bool:
		return cls.__norm_rel(rel_path) == cls.TARGET_PATH
	# @used-by :meth:`test_hook_startup_and_manifest_specs.HookStartupAndManifestSpecsTests.test_04_turn_begin_command_spec_validates_source_and_runtime_message()`
	@classmethod
	def verify_staged(cls, repo_root: Path, staged_paths: Sequence[str], *, use_index: bool=True) -> list[str]:
		repo = Path(repo_root).resolve()
		r: list[str] = []
		for raw_rel in staged_paths or ():
			rel = cls.__norm_rel(raw_rel)
			if cls.is_target(rel):
				text = cls.__read_target_text(repo, rel, use_index)
				if None is not text:
					r.extend(cls.evaluate_source(text, rel_path=rel))
		return r
