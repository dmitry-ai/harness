# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Idea.Profile.BaseProfile import BaseProfile
from Df.Harness.Idea.ProjectContext import ProjectContext
# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
class V2LayoutAuditor:
	__REQUIRED_DIRS = ('\ua66e/\u227b', '\ua66e/\u227a', '\U0001f56e', '\u2c0f')
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`V2LayoutAuditor.audit()`
	@staticmethod
	def __audit_agents_and_gitignore(ctx: ProjectContext, warnings: list[str]) -> None:
		if not (ctx.root / '.agents/context.json').is_file():
			warnings.append('Missing .agents/context.json')
		if not (ctx.root / '.agents/rules/90-project.md').is_file():
			warnings.append('Missing .agents/rules/90-project.md project passport')
		if (ctx.root / '.git').exists():
			gi = ctx.root / '.gitignore'
			if not gi.is_file():
				warnings.append('Root Git repository is missing .gitignore')
			elif '\ua616/data' not in gi.read_text(encoding='utf-8-sig', errors='replace'):
				warnings.append('Root .gitignore does not mention \ua616/data ephemeral state')
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`V2LayoutAuditor.audit()`
	@staticmethod
	def __audit_dirs(ctx: ProjectContext, is_v2: bool, errors: list[str], warnings: list[str]) -> None:
		sink = errors if is_v2 else warnings
		for rel in V2LayoutAuditor.__REQUIRED_DIRS:
			if not (ctx.root / rel).is_dir():
				sink.append(f'Missing required \ua668 (V2) directory: {rel}')
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`V2LayoutAuditor.audit()`
	@staticmethod
	def __audit_paths_overlay(ctx: ProjectContext, errors: list[str], warnings: list[str]) -> bool:
		is_v2 = False
		if not ctx.paths_overlay:
			warnings.append('Missing \ua616/paths.json V2 overlay')
		else:
			fs_v = ctx.paths_overlay.get('fs_version')
			j_v = ctx.paths_overlay.get('journal_version')
			is_v2 = 2 == fs_v or 'v2' in str(ctx.paths_overlay.get('profile') or '')
			if None is not fs_v and 2 != fs_v:
				errors.append(f'\ua616/paths.json fs_version={fs_v} (expected 2 for \ua668)')
			if None is not j_v and 3 != j_v:
				errors.append(f'\ua616/paths.json journal_version={j_v} (expected 3 for \ua668)')
		return is_v2
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.audit()`
	# @used-by tests/41–60/49.py::T49::t7
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.audit_v2_layout()`
	# @uses :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.audit_v2_layout()`
	@staticmethod
	def audit(ctx: ProjectContext, profiles: list[BaseProfile]) -> tuple[list[str], list[str]]:
		errors: list[str] = []
		warnings: list[str] = []
		is_v2 = V2LayoutAuditor.__audit_paths_overlay(ctx, errors, warnings)
		V2LayoutAuditor.__audit_dirs(ctx, is_v2, errors, warnings)
		V2LayoutAuditor.__audit_agents_and_gitignore(ctx, warnings)
		for prof in profiles:
			p_errs, p_warns = prof.audit_v2_layout(ctx)
			errors.extend(p_errs)
			warnings.extend(p_warns)
		return (errors, warnings)