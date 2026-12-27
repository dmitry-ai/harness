# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable
from pathlib import Path
from typing import Any
from Df.Harness.Idea.IdeaModels import IdeaModels
# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
class IdeaCli:
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`IdeaCli.register()`
	# @uses :class:`Df.Harness.Idea.WorkspaceGenerator.WorkspaceGenerator`
	@staticmethod
	def __exec_apply(args: Any) -> dict[str, Any]:
		from Df.Harness.Idea.WorkspaceGenerator import WorkspaceGenerator
		req = tuple((p for p in (args.profile or ()) if p)) or None
		opts = IdeaModels.ApplyOptions(auto_title_prefix=bool(args.auto_title_prefix), dry_run=bool(args.dry_run), icon_path=args.icon, instances=int(args.instances), jvm_check=bool(args.jvm_check), name_prefix=args.name_prefix, rename_only=bool(args.rename_only), requested=req, title_prefix=args.title_prefix)
		return WorkspaceGenerator().apply(args.project, opts)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`IdeaCli.register()`
	# @uses :class:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor`
	@staticmethod
	def __exec_audit(args: Any) -> dict[str, Any]:
		from Df.Harness.Idea.WorkspaceAuditor import WorkspaceAuditor
		req = tuple((p for p in (args.profile or ()) if p)) or None
		return WorkspaceAuditor().audit(args.project, requested=req, jvm_check=bool(args.jvm_check), strict_names=bool(args.strict_names))
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`IdeaCli.register()`
	# @uses :class:`Df.Harness.Idea.ProjectDetector.ProjectDetector`
	@staticmethod
	def __exec_detect(args: Any) -> dict[str, Any]:
		from Df.Harness.Idea.ProjectDetector import ProjectDetector
		from Df.Harness.Idea.WorkspaceAuditor import WorkspaceAuditor
		req = tuple((p for p in (args.profile or ()) if p)) or None
		return ProjectDetector(registry=WorkspaceAuditor.default_registry()).detect(args.project, requested=req)
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :meth:`IdeaCli.register()`
	@staticmethod
	def __format_result(res: dict[str, Any], args: Any) -> str | None:
		if 'json' == args.format:
			r = None
		else:
			mode = 'DRY-RUN' if res.get('dry_run') else ('PASS' if res.get('valid') else 'FAIL')
			lines = [f"idea {mode}: root={res.get('project_root')} profiles={','.join(res.get('profiles') or ())}"]
			for msg in res.get('errors') or ():
				lines.append(f'ERROR: {msg}')
			for msg in res.get('warnings') or ():
				lines.append(f'WARN: {msg}')
			r = '\n'.join(lines) + '\n'
		return r
	# 2026-12-27 "Implement V2 IDEA workspace automation engine and CLI facade": https://github.com/dmitry-ai/harness/issues/1011
	# @used-by :func:`Df.Harness.lib.cli_registry_defs._register_lazy_group()`
	def register(self, register_fn: Callable) -> None:
		exit_fn = lambda res: 0 if res.get('valid') else 2
		register_fn('idea-apply', 'Generate, update, or rename \ua668 multi-instance IntelliJ IDEA workspace files', (('project', {'type': Path}), ('--instances', {'type': int, 'default': 12, 'help': 'Number of parallel instances (default: 12)'}), ('--title-prefix', {'help': 'Instance display-name prefix for .idea/.name (§4-§5)'}), ('--auto-title-prefix', {'action': 'store_true', 'help': 'Derive short title prefix automatically in autonomous mode (§6)'}), ('--rename-only', {'action': 'store_true', 'help': 'Update only .idea/.name across existing instances without touching XML files'}), ('--name-prefix', {'help': 'Optional instance directory slug prefix'}), ('--profile', {'action': 'append', 'default': [], 'help': 'Profile id override; repeatable'}), ('--icon', {'type': Path, 'help': 'Optional icon.svg path'}), ('--dry-run', {'action': 'store_true', 'help': 'Preview planned files without writing'}), ('--jvm-check', {'action': 'store_true', 'help': 'Verify macros with real jps-model.jar and df-idea.jar'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), IdeaCli.__exec_apply, exit_code_fn=exit_fn, text_fn=IdeaCli.__format_result)
		register_fn('idea-audit', 'Audit \ua668 layout, IntelliJ IDEA .idea invariants, exclude patterns, titles, and optional JVM macro resolution', (('project', {'type': Path}), ('--profile', {'action': 'append', 'default': [], 'help': 'Profile id override; repeatable'}), ('--jvm-check', {'action': 'store_true', 'help': 'Verify macros with real jps-model.jar and df-idea.jar'}), ('--strict-names', {'action': 'store_true', 'help': 'Treat missing or non-standard .idea/.name titles as errors'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), IdeaCli.__exec_audit, exit_code_fn=exit_fn, text_fn=IdeaCli.__format_result)
		register_fn('idea-detect', 'Detect active \ua668 IntelliJ IDEA project profiles, macros, module specs, and title prefixes', (('project', {'type': Path}), ('--profile', {'action': 'append', 'default': [], 'help': 'Profile id override; repeatable'}), ('--format', {'choices': ('json', 'text'), 'default': 'json', 'help': 'Output format (default: json)'})), IdeaCli.__exec_detect, exit_code_fn=exit_fn, text_fn=IdeaCli.__format_result)