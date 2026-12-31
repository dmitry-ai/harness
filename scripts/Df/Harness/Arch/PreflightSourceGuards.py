# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
from Df.Core.lib.fs import df_path_suffix
from Df.Harness.App.AppBoundarySpecification import AppBoundarySpecification
# 2026-12-31
# "Implement polyglot operational atomicity gate and AspectCatalog registration":
# https://github.com/dmitry-ai/harness/issues/1470
from Df.Harness.Arch.ResourceAtomicitySpecification import ResourceAtomicitySpecification
from Df.Harness.Arch.SingleClassModuleSpecification import SingleClassModuleSpecification
from Df.Harness.Arch.SingleCodecAstChecker import SingleCodecAstChecker
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
from Df.Harness.Gate.InlinePythonBlobSpecification import InlinePythonBlobSpecification
from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Gate.PolyglotFuncParamsAnalyzer import PolyglotFuncParamsAnalyzer
from Df.Harness.Tdd.Enforcement import Enforcement as TddEnforcement
from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hook_source
# 2026-12-27
# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
# https://github.com/dmitry-ai/harness/issues/1074
class PreflightSourceGuards:
	__AST_GUARD_ASPECTS = ('gate.arch_audit', 'gate.command_regex_ban', 'staged.ast_guards')
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`PreflightSourceGuards.evaluate_targets()`
	@classmethod
	def __check_nonpy(cls, repo_p: Path, rel: str, src: str, base_texts: Mapping[str, str | None] | None) -> list[str]:
		cur = PolyglotFuncParamsAnalyzer.analyze_source(rel, src)
		if not PolyglotFuncParamsAnalyzer.has_over_limit(cur):
			r: list[str] = []
		else:
			base = cls.resolve_base(repo_p, rel, base_texts)
			r = PolyglotFuncParamsAnalyzer.check_analyzed(rel, cur, baseline_source=base)
		return r
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`PreflightSourceGuards.evaluate_targets()`
	@classmethod
	def __check_python(cls, repo_p: Path, rel: str, src: str, ctx: tuple[Mapping[str, str | None] | None, tuple[bool, bool, bool]]) -> list[str]:
		base_texts, (py_size_on, py_params_on, ast_on) = ctx
		errs = CodeSizeChecker(rel, src, baseline_source=None).check(check_size=py_size_on, check_params=py_params_on)
		if errs and None is not (base := cls.resolve_base(repo_p, rel, base_texts)):
			errs = CodeSizeChecker(rel, src, baseline_source=base).check(check_size=py_size_on, check_params=py_params_on)
		errs.extend((*dfh_evaluate_hook_source(rel, src), *AppBoundarySpecification.evaluate_source(src, rel_path=rel), *SingleCodecAstChecker.evaluate_source(src, rel_path=rel)))
		if ast_on:
			errs.extend(cls.__check_ratcheted_guard(InlinePythonBlobSpecification, repo_p, rel, (src, base_texts)))
			errs.extend(cls.__check_ratcheted_guard(NlParserBanSpecification, repo_p, rel, (src, base_texts)))
		return errs
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`PreflightSourceGuards.__check_python()`
	@classmethod
	def __check_ratcheted_guard(cls, spec: Any, repo_p: Path, rel: str, payload: tuple[str, Mapping[str, str | None] | None]) -> list[str]:
		src, base_texts = payload
		r: list[str] = []
		if spec.is_target(rel) and (found := spec.evaluate_source(src, rel_path=rel)):
			base = cls.resolve_base(repo_p, rel, base_texts)
			r = spec.evaluate_source(src, rel_path=rel, baseline_source=base) if None is not base else found
		return r
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`PreflightSourceGuards.evaluate_targets()`
	@classmethod
	def __policy_flags(cls, pol: TurnAspectPolicy) -> tuple[bool, bool, bool, bool]:
		py_size_on = not pol.grants_aspect('gate.code_size', 'code_file')
		py_params_on = py_size_on and (not pol.grants_aspect('code4.func_params', 'code_file'))
		nonpy_params_on = not (pol.grants_aspect('code4.func_params', 'code_file') or pol.grants_aspect('gate.code_style', 'code_file'))
		ast_on = not any((pol.grants_aspect(aid, 'code_file') for aid in cls.__AST_GUARD_ASPECTS))
		return (py_size_on, py_params_on, nonpy_params_on, ast_on)
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# 2026-12-29
	# "Forward TurnAspectPolicy in PreflightSourceGuards and PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1216
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_python_modules()`
	# @used-by tests/81–100/89.py::T89::t9
	@classmethod
	def evaluate_python_modules(cls, repo: Path | None, targets: Sequence[str], opts: Mapping[str, Any] | None=None) -> tuple[list[str], bool]:
		o = opts or {}
		base_texts, root, pol = (o.get('base_texts'), o.get('root'), o.get('policy'))
		syn_errs, mod_errs, has_syntax = ([], [], False)
		if None is not repo:
			repo_p = Path(repo).resolve()
			for rel in targets:
				fp = repo_p / rel
				if rel.endswith('.py') and fp.is_file():
					src = fp.read_text(encoding='utf-8', errors='replace')
					f_errs, syn = SingleClassModuleSpecification.evaluate_source(src, rel_path=rel)
					if f_errs and (not syn) and None is not (base := cls.resolve_base(repo_p, rel, base_texts)):
						f_errs, syn = SingleClassModuleSpecification.evaluate_source(src, rel_path=rel, baseline_source=base)
					(syn_errs if syn else mod_errs).extend(f_errs)
					has_syntax = has_syntax or syn
			if mod_errs and cls.is_aspect_waived(repo, root, ('gate.arch_audit',), policy=pol):
				mod_errs = []
		return (syn_errs + mod_errs, has_syntax)
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# 2026-12-29
	# "Forward TurnAspectPolicy in PreflightSourceGuards and PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1216
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_code_budgets()`
	# @used-by tests/81–100/89.py::T89::t9
	@classmethod
	def evaluate_targets(cls, repo_p: Path, targets: Sequence[str], opts: Mapping[str, Any] | None=None) -> list[str]:
		o = opts or {}
		base_texts, root, pol = (o.get('base_texts'), o.get('root'), o.get('policy'))
		eff_pol = pol if None is not pol else cls.resolve_policy(repo_p, root)
		py_size_on, py_params_on, nonpy_params_on, ast_on = cls.__policy_flags(eff_pol)
		errs: list[str] = []
		for rel in targets:
			fp = repo_p / rel
			if not fp.is_file():
				continue
			if rel.endswith('.py'):
				src = fp.read_text(encoding='utf-8', errors='replace')
				errs.extend(cls.__check_python(repo_p, rel, src, (base_texts, (py_size_on, py_params_on, ast_on))))
			elif nonpy_params_on and df_path_suffix(rel) in NonPyCodeStyleSpecification.PARAM_CHECK_EXTS:
				src = fp.read_text(encoding='utf-8', errors='replace')
				errs.extend(cls.__check_nonpy(repo_p, rel, src, base_texts))
		return errs
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# 2026-12-29
	# "Forward TurnAspectPolicy in PreflightSourceGuards and PrePrepareStaticGate":
	# https://github.com/dmitry-ai/harness/issues/1216
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__filter_staged_per_file()`
	# @used-by :meth:`PreflightSourceGuards.evaluate_python_modules()`
	# @used-by tests/81–100/89.py::T89::t9
	@classmethod
	def is_aspect_waived(cls, repo: Path | None, root: Path | None, aspect_ids: tuple[str, ...], *, policy: TurnAspectPolicy | None=None) -> bool:
		pol = policy if None is not policy else cls.resolve_policy(repo, root)
		return bool(pol.is_unrestricted()) or any((pol.grants_aspect(aid, 'code_file') for aid in aspect_ids))
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__eval_code_diff_files()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__manifest_base_texts()`
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__scan_dirty_prod()`
	# @used-by tests/81–100/89.py::T89::t6
	@staticmethod
	def is_ratchet_target(rel: str) -> bool:
		# 2026-12-31
		# "Implement polyglot operational atomicity gate and AspectCatalog registration":
		# https://github.com/dmitry-ai/harness/issues/1470
		return rel.endswith('.py') or df_path_suffix(rel) in NonPyCodeStyleSpecification.PARAM_CHECK_EXTS or ResourceAtomicitySpecification.is_target_rel(rel)
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`PreflightSourceGuards.__check_nonpy()`
	# @used-by :meth:`PreflightSourceGuards.__check_python()`
	# @used-by :meth:`PreflightSourceGuards.__check_ratcheted_guard()`
	# @used-by :meth:`PreflightSourceGuards.evaluate_python_modules()`
	@staticmethod
	def resolve_base(repo_p: Path, rel: str, base_texts: Mapping[str, str | None] | None) -> str | None:
		return base_texts[rel] if None is not base_texts and rel in base_texts else TddEnforcement.git_head_text(repo_p, rel)
	# 2026-12-27
	# "Unify code4.func_params policy enforcement across Python gates and Tier-0 preflight":
	# https://github.com/dmitry-ai/harness/issues/1074
	# @used-by :meth:`Df.Harness.Arch.PrePrepareStaticGate.PrePrepareStaticGate.__guard_opts()`
	# @used-by :meth:`Df.Harness.Arch.ReviewContextEnricher.ReviewContextEnricher.check_modified_tests()`
	# @used-by :meth:`PreflightSourceGuards.evaluate_targets()`
	# @used-by :meth:`PreflightSourceGuards.is_aspect_waived()`
	# @used-by tests/61–80/70.py
	@staticmethod
	def resolve_policy(repo: Path | None, root: Path | None) -> TurnAspectPolicy:
		tgt = root if None is not root else repo
		return StageAdapter.resolve_live_policy(tgt) if None is not tgt else TurnAspectPolicy.empty()
