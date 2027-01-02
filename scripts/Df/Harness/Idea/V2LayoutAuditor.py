# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Idea.Profile.BaseProfile import BaseProfile
from Df.Harness.Idea.ProjectContext import ProjectContext
import re
# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
class V2LayoutAuditor:
	# 2026-12-30
	# "Reject deprecated legacy manual journal paths in V2LayoutAuditor":
	# https://github.com/dmitry-ai/harness/issues/1406
	__BOOK_JOURNAL_REF_RE = re.compile(r'🕮/(ꙮ(?: - (?:Manual|Legacy)|[^\s`,;)}\]/"\'«»]*))')
	__DEPRECATED_DIRS = ('ꙮ - Manual', 'ꙮ - Legacy', '🕮/ꙮ - Manual', '🕮/ꙮ - Legacy', '🕮/Legacy/ꙮ')
	__DEPRECATED_RULE_TOKENS = ('ꙮ - Manual', 'ꙮ - Legacy', '🕮/Legacy/ꙮ')
	__REQUIRED_DIRS = ('ꙮ/≻', 'ꙮ/≺', '🕮', 'Ⰿ')
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`V2LayoutAuditor.audit()`
	@staticmethod
	def __audit_agents_and_gitignore(ctx: ProjectContext, warnings: list[str]) -> None:
		if not (ctx.root / '.agents/context.json').is_file():
			warnings.append('Missing .agents/context.json')
		if not (ctx.root / '.agents/rules/90-project.md').is_file():
			warnings.append('Missing .agents/rules/90-project.md project passport')
		if (ctx.root / '.git').exists():
			# 2027-01-02
			# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
			# https://github.com/dmitry-ai/harness/issues/1703
			gi_warn = V2LayoutAuditor.__gitignore_warning(ctx)
			if None is not gi_warn:
				warnings.append(gi_warn)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`V2LayoutAuditor.audit()`
	@staticmethod
	def __audit_dirs(ctx: ProjectContext, is_v2: bool, errors: list[str], warnings: list[str]) -> None:
		sink = errors if is_v2 else warnings
		for rel in V2LayoutAuditor.__REQUIRED_DIRS:
			if not (ctx.root / rel).is_dir():
				sink.append(f'Missing required Ꙩ (V2) directory: {rel}')
	# 2026-12-30
	# "Reject deprecated legacy manual journal paths in V2LayoutAuditor":
	# https://github.com/dmitry-ai/harness/issues/1406
	# @used-by :meth:`V2LayoutAuditor.audit()`
	@staticmethod
	def __audit_manual_journals(ctx: ProjectContext, is_v2: bool, errors: list[str], warnings: list[str]) -> None:
		sink = errors if is_v2 else warnings
		man_name = V2LayoutAuditor.__manual_dir_name()
		for rel in V2LayoutAuditor.__DEPRECATED_DIRS:
			if (ctx.root / rel).exists():
				sink.append(f'Deprecated legacy manual journal directory present: {rel} (use 🕮/{man_name} or 🕮/ꙮL)')
		V2LayoutAuditor.__audit_rule_journal_refs(ctx, man_name, sink)
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`V2LayoutAuditor.audit()`
	@staticmethod
	def __audit_paths_overlay(ctx: ProjectContext, errors: list[str], warnings: list[str]) -> bool:
		is_v2 = False
		if not ctx.paths_overlay:
			# 2027-01-02
			# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
			# https://github.com/dmitry-ai/harness/issues/1703
			warnings.append('Missing ꘖ/Ⰿ/♕/paths.json overlay')
		else:
			fs_v = ctx.paths_overlay.get('fs_version')
			j_v = ctx.paths_overlay.get('journal_version')
			# 2027-01-02
			# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
			# https://github.com/dmitry-ai/harness/issues/1703
			prof = str(ctx.paths_overlay.get('profile') or '')
			is_v2 = fs_v in (2, 3) or 'v2' in prof or 'v3' in prof
			if None is not fs_v and fs_v not in (2, 3):
				errors.append(f'ꘖ/Ⰿ/♕/paths.json fs_version={fs_v} (expected 3 for Ꙩ)')
			if None is not j_v and 3 != j_v:
				errors.append(f'ꘖ/Ⰿ/♕/paths.json journal_version={j_v} (expected 3 for Ꙩ)')
		return is_v2
	# 2026-12-30
	# "Reject deprecated legacy manual journal paths in V2LayoutAuditor":
	# https://github.com/dmitry-ai/harness/issues/1406
	# @used-by :meth:`V2LayoutAuditor.__audit_manual_journals()`
	@staticmethod
	def __audit_rule_journal_refs(ctx: ProjectContext, man_name: str, sink: list[str]) -> None:
		rules_dir = ctx.root / '.agents/rules'
		if rules_dir.is_dir():
			for rf in sorted(rules_dir.glob('*.md')):
				txt = rf.read_text(encoding='utf-8-sig', errors='replace')
				for tok in V2LayoutAuditor.__DEPRECATED_RULE_TOKENS:
					if tok in txt:
						sink.append(f'Deprecated manual journal reference in .agents/rules/{rf.name}: {tok} (use 🕮/{man_name})')
				for seg in dict.fromkeys((m.rstrip('.') for m in V2LayoutAuditor.__BOOK_JOURNAL_REF_RE.findall(txt))):
					if seg and seg not in V2LayoutAuditor.__DEPRECATED_RULE_TOKENS and (not (ctx.root / '🕮' / seg).exists()):
						sink.append(f'Nonexistent manual journal reference in .agents/rules/{rf.name}: 🕮/{seg} (expected existing 🕮/{man_name} or 🕮/ꙮL)')
	# 2027-01-02
	# "Unify V3 path profiles, ProjectInitializer provisioning, and IDEA V3 metadata loading (Slice A1)":
	# https://github.com/dmitry-ai/harness/issues/1703
	# @used-by :meth:`V2LayoutAuditor.__audit_agents_and_gitignore()`
	@staticmethod
	def __gitignore_warning(ctx: ProjectContext) -> str | None:
		gi = ctx.root / '.gitignore'
		r: str | None = None
		if not gi.is_file():
			r = 'Root Git repository is missing .gitignore'
		else:
			gi_txt = gi.read_text(encoding='utf-8-sig', errors='replace')
			has_v3_ign = 'ꘖ/Ⰿ/♙/' in gi_txt and 'ꘖ/♺/' in gi_txt
			is_v3 = 3 == ctx.paths_overlay.get('fs_version') or 'v3' in str(ctx.paths_overlay.get('profile') or '') or (ctx.root / 'ꘖ/Ⰿ/♕/.v3-layout.json').is_file()
			if is_v3 and (not has_v3_ign):
				r = 'Root .gitignore must ignore both ꘖ/Ⰿ/♙/ and ꘖ/♺/ ephemeral contours'
			elif (not is_v3) and (not has_v3_ign) and ('ꘖ/data' not in gi_txt):
				r = 'Root .gitignore does not mention ꘖ/Ⰿ/♙/ or ꘖ/♺/ ephemeral state'
		return r
	# 2026-12-30
	# "Reject deprecated legacy manual journal paths in V2LayoutAuditor":
	# https://github.com/dmitry-ai/harness/issues/1406
	# @used-by :meth:`V2LayoutAuditor.__audit_manual_journals()`
	@staticmethod
	def __manual_dir_name() -> str:
		try:
			from Df.Harness.lib.path_resolve import dfh_var_value
			val = str(dfh_var_value('MANUAL_JOURNAL_DIR_NAME') or '').strip()
			r = val if val else 'ꙮM'
		except Exception:
			r = 'ꙮM'
		return r
	# 2026-12-27 "Implement Magento profile and XML builders for V2 IDEA workspaces": https://github.com/dmitry-ai/harness/issues/1008
	# @used-by :meth:`Df.Harness.Idea.WorkspaceAuditor.WorkspaceAuditor.audit()`
	# @used-by tests/241–260/254.py::T254::t9
	# @used-by tests/41–60/49.py::T49::t10
	# @used-by tests/41–60/49.py::T49::t7
	# @uses :meth:`Df.Harness.Idea.Profile.BaseProfile.BaseProfile.audit_v2_layout()`
	# @uses :meth:`Df.Harness.Idea.Profile.MagentoProfile.MagentoProfile.audit_v2_layout()`
	@staticmethod
	def audit(ctx: ProjectContext, profiles: list[BaseProfile]) -> tuple[list[str], list[str]]:
		errors: list[str] = []
		warnings: list[str] = []
		is_v2 = V2LayoutAuditor.__audit_paths_overlay(ctx, errors, warnings)
		V2LayoutAuditor.__audit_dirs(ctx, is_v2, errors, warnings)
		# 2026-12-30
		# "Reject deprecated legacy manual journal paths in V2LayoutAuditor":
		# https://github.com/dmitry-ai/harness/issues/1406
		V2LayoutAuditor.__audit_manual_journals(ctx, is_v2, errors, warnings)
		V2LayoutAuditor.__audit_agents_and_gitignore(ctx, warnings)
		for prof in profiles:
			p_errs, p_warns = prof.audit_v2_layout(ctx)
			errors.extend(p_errs)
			warnings.extend(p_warns)
		return (errors, warnings)