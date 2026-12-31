# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Common.AuthorExemplarCatalog import AuthorExemplarCatalog
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
# 2026-12-31
# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
# https://github.com/dmitry-ai/harness/issues/1456
class AuthorExemplarGroundingCheck:
	ASPECT_ID = 'magento.exemplar_grounding'
	RULE_REF = 'CODE-2'
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by tests/201–220/203.py::T203::t3
	# @used-by tests/201–220/203.py::T203::t4
	# @used-by tests/201–220/203.py::T203::t5
	# @used-by tests/201–220/203.py::T203::t6
	# @used-by tests/201–220/203.py::T203::t8
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		out: list[Violation] = []
		if self.__is_candidate_write(ctx):
			target, bound = self.__resolve_target(ctx)
			pkg_root, rel = AuthorExemplarCatalog.module_rel(target, bound) if None is not target else (None, '')
			arch = AuthorExemplarCatalog.classify_archetype(rel) if None is not pkg_root else None
			if None is not target and None is not arch:
				data_dirs = AuthorExemplarCatalog.candidate_receipt_roots(target, project_root=bound)
				tk, cid = self.__resolve_turn_key(ctx, data_dirs)
				if not AuthorExemplarCatalog.is_primed(data_dirs, tk, arch):
					cmd = self.__prime_hint(target, bound, tk, cid)
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"CODE-2 ({rel}): Run `{cmd}` before the first write of archetype '{arch}' in this turn (author baseline {AuthorExemplarCatalog.author_gold_tag()})", fingerprint=f'exemplar:{arch}'))
		return tuple(out)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarGroundingCheck.evaluate()`
	@classmethod
	def __is_candidate_write(cls, ctx: StageContext) -> bool:
		raw_p = str(ctx.target.path or '').strip()
		if Stage.PRE_TOOL != ctx.stage or str(ctx.target.tool_name or '') not in cls.__WRITE_TOOLS or (not raw_p.lower().endswith(('.php', '.xml'))):
			r = False
		elif Path(raw_p).is_absolute():
			r = None is not AuthorExemplarCatalog.classify_archetype(raw_p)
		else:
			raw_b = str(ctx.payload.get('cwd') or ctx.target.repo_root or '').strip()
			r = True if not raw_b else None is not AuthorExemplarCatalog.classify_archetype(f'{raw_b}/{raw_p}')
		return r
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarGroundingCheck.evaluate()`
	@staticmethod
	def __prime_hint(target: Path, bound: Path | None, tk: str, cid: str) -> str:
		parts = [f'harness.py magento-context-prime "{target.as_posix()}"']
		if None is not bound:
			parts.append(f'--project-root "{bound.as_posix()}"')
		if cid:
			parts.append(f'--conversation "{cid}"')
		elif tk and 'default' != tk:
			parts.append(f'--turn-key "{tk}"')
		return ' '.join(parts)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarGroundingCheck.evaluate()`
	@staticmethod
	def __resolve_target(ctx: StageContext) -> tuple[Path | None, Path | None]:
		raw_b = str(ctx.payload.get('cwd') or ctx.target.repo_root or '').strip()
		bound = Path(raw_b).resolve() if raw_b else None
		raw_p = str(ctx.target.path or '').strip()
		if raw_p:
			p = Path(raw_p)
			full: Path | None = p.resolve() if p.is_absolute() else ((bound / p).resolve() if None is not bound else p.resolve())
		else:
			full = None
		return (full, bound)
	# 2026-12-31
	# "Add Magento author exemplar catalog and PRE_TOOL grounding gate":
	# https://github.com/dmitry-ai/harness/issues/1456
	# @used-by :meth:`AuthorExemplarGroundingCheck.evaluate()`
	@staticmethod
	def __resolve_turn_key(ctx: StageContext, data_dirs: list[Path]) -> tuple[str, str]:
		cid, _, _ = HookWorkspaceLocator.extract_payload_context(ctx.payload)
		tk = str(ctx.payload.get('turnKey') or ctx.payload.get('turn_key') or '').strip()
		if not tk:
			tk = AuthorExemplarCatalog.resolve_turn_key(data_dirs, conversation=cid or None)
		return (tk, cid)