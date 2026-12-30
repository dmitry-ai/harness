# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Apps.Magento.Common.ComposerVersionPolicy import ComposerVersionPolicy
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Tdd.Enforcement import Enforcement
import json
# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
# https://github.com/dmitry-ai/harness/issues/1316
class ComposerVersionDigitsCheck:
	ASPECT_ID = ComposerVersionPolicy.ASPECT_ID
	RULE_REF = ComposerVersionPolicy.RULE_REF
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by tests/161–180/166.py::T166::t2
	# @used-by tests/161–180/166.py::T166::t3
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		target = self.__resolve_target(ctx)
		if None is not target:
			cand = self.__parse_manifest(ctx.raw_text())
			if ComposerVersionPolicy.is_governed_manifest(cand):
				old_ver = self.__manifest_version(self.__parse_manifest(self.__read_baseline(ctx, target)))
				new_ver = self.__manifest_version(cand)
				if new_ver and old_ver != new_ver:
					label = str((cand or {}).get('name') or target.parent.name).strip()
					msg = ComposerVersionPolicy.violation_message(new_ver, prev_version=old_ver or None, repo_label=label)
					if None is not msg:
						r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg),)
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ComposerVersionDigitsCheck.evaluate()`
	@staticmethod
	def __manifest_version(manifest: dict[str, Any] | None) -> str:
		return str(manifest.get('version') or '').strip() if isinstance(manifest, dict) else ''
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ComposerVersionDigitsCheck.evaluate()`
	@staticmethod
	def __parse_manifest(raw: str | None) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if isinstance(raw, str) and raw.strip():
			try:
				doc = json.loads(raw.lstrip('\ufeff'))
				r = doc if isinstance(doc, dict) else None
			except ValueError:
				r = None
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ComposerVersionDigitsCheck.evaluate()`
	@staticmethod
	def __read_baseline(ctx: StageContext, target: Path) -> str | None:
		bt = ctx.baseline_text()
		if None is not bt:
			r: str | None = bt
		elif Stage.GIT_STAGED == ctx.stage and ctx.target.repo_root:
			repo = Path(ctx.target.repo_root).resolve()
			rel = target.relative_to(repo).as_posix() if target.is_relative_to(repo) else 'composer.json'
			r = Enforcement.git_head_text(repo, rel) if (repo / '.git').exists() else None
		elif target.is_file():
			try:
				r = target.read_text(encoding='utf-8-sig', errors='replace')
			except OSError:
				r = None
		else:
			r = None
		return r
	# 2026-12-30 "Enforce single-digit minor and patch Composer release versions by default":
	# https://github.com/dmitry-ai/harness/issues/1316
	# @used-by :meth:`ComposerVersionDigitsCheck.evaluate()`
	@classmethod
	def __resolve_target(cls, ctx: StageContext) -> Path | None:
		tool = str(ctx.target.tool_name or '')
		if Stage.GIT_STAGED == ctx.stage and ctx.target.repo_root and ctx.target.path:
			cand: Path | None = (Path(ctx.target.repo_root).resolve() / ctx.target.path).resolve()
		elif Stage.PRE_TOOL == ctx.stage and tool in cls.__WRITE_TOOLS and ctx.target.path:
			cand = Path(ctx.target.path).resolve()
		else:
			cand = None
		return cand if None is not cand and 'composer.json' == cand.name.lower() else None
