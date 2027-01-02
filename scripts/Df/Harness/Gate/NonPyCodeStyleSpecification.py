# 2026-12-17 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any, TYPE_CHECKING
from Df.Core.lib.fs import df_path_suffix
from Df.Core.lib.git import df_git_root
from agent_tools.shell_audit import normalize_host_path
if TYPE_CHECKING:
	from Df.Harness.Aspect.Stage import Stage
	from Df.Harness.Aspect.StageContext import StageContext
# 2026-12-17 "Enforce mage2pro non-Python coding conventions in rules and gates": https://github.com/dmitry-ai/harness/issues/772
# 2026-12-24 "Implement JsLexerProvider and non-Python code-style checks on GateEngine": https://github.com/dmitry-ai/harness/issues/889
class NonPyCodeStyleSpecification:
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	LITERAL_UNICODE_EXTRA_EXTS = frozenset({'.c', '.cc', '.cpp', '.cxx', '.h', '.hpp', '.hxx', '.kt', '.kts', '.ps1', '.psd1', '.psm1'})
	MAGENTO_EOF_EXTS = frozenset({'.html', '.js', '.json', '.less', '.mjs', '.php', '.phtml', '.xml'})
	PARAM_CHECK_EXTS = frozenset({'.cjs', '.java', '.js', '.jsx', '.mjs', '.php', '.phtml', '.ts', '.tsx'})
	# 2026-12-30
	# "Extend code1.yoda check to polyglot code and SQL predicates":
	# https://github.com/dmitry-ai/harness/issues/1387
	# 2026-12-31
	# "Enforce literal UTF-8 Unicode via code1.literal_unicode gate":
	# https://github.com/dmitry-ai/harness/issues/1499
	EXTS = LITERAL_UNICODE_EXTRA_EXTS | MAGENTO_EOF_EXTS | PARAM_CHECK_EXTS | frozenset({'.sql'})
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	__UPSTREAM_PREFIXES = ('app/', 'bin/', 'lib/', 'phpserver/', 'pub/', 'setup/', 'vendor/')
	__WIN_ADAPTATION_NAMES = frozenset({'classesscanner.php', 'gd2.php', 'get.php', 'image.php', 'pluginlistgenerator.php', 'validator.php'})
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.__check_nonpy()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.verify()`
	# @used-by tests/121–140/126.py::T126::t2
	# @used-by tests/121–140/130.py::T130::t6
	# @used-by tests/161–180/173.py::T173::t6
	# @used-by tests/161–180/174.py::T174::t5
	# @used-by tests/181–200/187.py::T187::t4
	# @used-by tests/181–200/187.py::T187::t6
	# @used-by tests/1–20/20.py
	# @used-by tests/1–20/20.py::T20::t4
	# @used-by tests/201–220/213.py
	# @used-by tests/201–220/213.py::T213::t6
	# @used-by tests/261–280/263.py
	# @used-by tests/261–280/263.py::T263::t4
	# @used-by tests/261–280/263.py::T263::t5
	# @used-by tests/41–60/45.py::T45::t8
	# @used-by tests/61–80/71.py
	# @used-by tests/61–80/71.py::T71::t11
	# @used-by tests/61–80/71.py::T71::t7
	def __init__(self, repo_root: Path | None, rel: str, source: str, *, policy: Any=None, stage: Stage | None=None, tool_name: str | None=None) -> None:
		self.__repo_root = repo_root
		self.__rel = rel
		self.__source = source or ''
		self.__policy = policy
		self.__stage = stage
		self.__tool_name = tool_name
	# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
	# @used-by :meth:`NonPyCodeStyleSpecification.violations()`
	def __git_head_resolver(self):
		r = None
		# 2026-12-30
		# "Enforce canonical technical term casing across all languages":
		# https://github.com/dmitry-ai/harness/issues/1345
		if None is not self.__repo_root and df_path_suffix(self.__rel) in self.EXTS and (self.__repo_root / '.git').exists():
			repo, rel = (self.__repo_root, self.__rel)
			# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
			# @used-by :meth:`NonPyCodeStyleSpecification.__git_head_resolver()`
			def _load() -> str | None:
				from Df.Harness.Tdd.Enforcement import Enforcement
				return Enforcement.git_head_text(repo, rel)
			r = _load
		return r
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.__check_nonpy()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.verify()`
	# @used-by tests/121–140/126.py::T126::t2
	# @used-by tests/121–140/130.py::T130::t6
	# @used-by tests/161–180/173.py::T173::t6
	# @used-by tests/161–180/174.py::T174::t5
	# @used-by tests/181–200/187.py::T187::t4
	# @used-by tests/181–200/187.py::T187::t6
	# @used-by tests/1–20/20.py
	# @used-by tests/1–20/20.py::T20::t4
	# @used-by tests/201–220/213.py
	# @used-by tests/201–220/213.py::T213::t6
	# @used-by tests/261–280/263.py
	# @used-by tests/261–280/263.py::T263::t4
	# @used-by tests/261–280/263.py::T263::t5
	# @used-by tests/41–60/45.py::T45::t8
	# @used-by tests/61–80/71.py
	# @used-by tests/61–80/71.py::T71::t11
	# @used-by tests/61–80/71.py::T71::t7
	def violations(self) -> list[str]:
		from Df.Harness.Aspect.AspectCatalog import AspectCatalog
		from Df.Harness.Aspect.GateEngine import GateEngine
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		eff_stage = self.__stage if None is not self.__stage else Stage.GIT_STAGED
		root_str = str(self.__repo_root) if None is not self.__repo_root else ''
		if Stage.PRE_TOOL == eff_stage:
			tgt, ctx = StageAdapter.for_pre_tool({'cwd': root_str, 'toolCall': {'name': self.__tool_name or 'edit_file', 'args': {'Path': self.__rel}}}, raw_text=self.__source, baseline_text=None, surface='code_file', allow_disk_baseline=False, policy=self.__policy)
		else:
			tgt, ctx = StageAdapter.for_git_staged(self.__rel, self.__source, baseline_text=None, repo_root=root_str, surface='code_file', policy=self.__policy)
		# 2026-12-26 "Enforce polyglot four-parameter limit and exception taxonomy in AspectCatalog": https://github.com/dmitry-ai/harness/issues/998
		resolver = self.__git_head_resolver()
		if None is not resolver:
			ctx.extra['git_head_resolver'] = resolver
		res = GateEngine(AspectCatalog.sub_registry(AspectCatalog.NON_PY_CODE_STYLE_ASPECT_IDS)).evaluate(eff_stage, tgt, ctx)
		return [v.message for v in res['violations']]
	# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
	# @used-by :meth:`NonPyCodeStyleSpecification.is_magento_context()`
	@classmethod
	def __is_canonical_win_file(cls, ctx: StageContext) -> bool:
		rel, r = (cls.rel_for_context(ctx), False)
		if rel and Path(rel).name.lower() in cls.__WIN_ADAPTATION_NAMES:
			from Df.Harness.App.AppRegistry import AppRegistry
			try:
				cat = AppRegistry.load_symbol('magento', 'win_adaptation_catalog')
			except (AttributeError, ImportError, KeyError, OSError, ValueError):
				cat = None
			r = bool(cat.is_canonical_path(rel)) if None is not cat else False
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MagentoEofNewlineCheck.Code1MagentoEofNewlineCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck.Code2JsPrivateJsdocCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck.Code2PhpDirectorySeparatorCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck.Code2PhpPrivatePropNamingCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpUseAliasCheck.Code2PhpUseAliasCheck.evaluate()`
	@classmethod
	def is_magento_context(cls, ctx: StageContext) -> bool:
		raw_root = str(ctx.target.repo_root or '').strip()
		# 2026-12-27 "Unblock canonical Magento Windows adaptations in upstream read-only repositories and client stores": https://github.com/dmitry-ai/harness/issues/1039
		# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
		return bool(ctx.get_or_compute('is_magento_repo', lambda: cls.is_magento_repo(Path(raw_root) if raw_root else None))) and (not cls.__is_canonical_win_file(ctx)) and (not cls.is_upstream_magento_core_file(ctx))
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck.Code1CanonicalTermCasingCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck.Code1HardcodedPathLiteralCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck.Code1StringifiedClassNameCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck.Code1StringifiedCodeBlobCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1YodaCheck.Code1YodaCheck.__eval_non_py()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck.Code2PhpDirectorySeparatorCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck.Code2PhpPrivatePropNamingCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code3BlockCommentContinuityCheck.Code3BlockCommentContinuityCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code3IssueCommentWrapCheck.Code3IssueCommentWrapCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.StagedIssueCommentCheck.StagedIssueCommentCheck.evaluate()`
	# @used-by :meth:`NonPyCodeStyleSpecification.is_magento_context()`
	@classmethod
	def is_upstream_magento_core_file(cls, ctx: StageContext) -> bool:
		raw_root = str(ctx.target.repo_root or '').strip()
		rel = cls.rel_for_context(ctx)
		return bool(ctx.get_or_compute('is_upstream_magento_core', lambda: cls.is_upstream_magento_core_path(Path(raw_root) if raw_root else None, rel)))
	# 2026-12-29
	# "Exempt upstream Magento core files from personal style, param, and arch gates":
	# https://github.com/dmitry-ai/harness/issues/1225
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__resolve_pre_tool_target()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__staged_code_entries()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentPreToolGate.IssueCommentPreToolGate.__eval_resolved()`
	# @used-by :meth:`Df.Harness.Gate.IssueCommentStagedGate.IssueCommentStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.LiteralUnicodeFixer.LiteralUnicodeFixer.__walk_dir()`
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.classify_git_path()`
	# @used-by :meth:`Df.Harness.Tdd.Exemption.Exemption.__read_staged_code_text()`
	# @used-by :meth:`Df.Harness.Tdd.MagentoDiffClassifier.MagentoDiffClassifier.classify()`
	# @used-by :meth:`NonPyCodeStyleSpecification.is_upstream_magento_core_file()`
	# @used-by tests/121–140/126.py::T126::t1
	# @used-by tests/121–140/128.py
	@classmethod
	def is_upstream_magento_core_path(cls, repo_root: Path | str | None, rel: str) -> bool:
		r = False
		low = str(rel or '').replace('\\', '/').lstrip('/').lower()
		if None is not repo_root and low.startswith(cls.__UPSTREAM_PREFIXES) and (not low.startswith('vendor/mage2pro/')):
			root = Path(repo_root)
			if cls.is_magento_repo(root):
				from Df.Harness.App.AppRegistry import AppRegistry
				try:
					clf = AppRegistry.load_symbol('magento', 'vendor_path_classifier')
				except (AttributeError, ImportError, KeyError, OSError, ValueError):
					clf = None
				r = bool(clf.is_upstream_store_path(root, rel)) if None is not clf else False
		return r
	# @used-by :meth:`NonPyCodeStyleSpecification.is_magento_context()`
	# @used-by :meth:`NonPyCodeStyleSpecification.is_upstream_magento_core_path()`
	# @used-by tests/1–20/20.py::T20::t8
	@staticmethod
	def is_magento_repo(repo_root: Path | None) -> bool:
		r = False
		if None is not repo_root:
			if (repo_root / 'app/etc/env.php').is_file() or (repo_root / 'bin/magento').is_file():
				r = True
			elif (repo_root / 'composer.json').is_file():
				txt = (repo_root / 'composer.json').read_text(encoding='utf-8', errors='replace')
				r = 'magento2-' in txt or 'mage2pro/' in txt
		return r
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MagentoEofNewlineCheck.Code1MagentoEofNewlineCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck.Code2JsPrivateJsdocCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck.Code2PhpDirectorySeparatorCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck.Code2PhpPrivatePropNamingCheck.__is_candidate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpUseAliasCheck.Code2PhpUseAliasCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Gate.CodeStyleStagedGate.CodeStyleStagedGate.verify()`
	# @used-by :meth:`Df.Harness.Gate.StagedGates.StagedGates.__is_code_style_target()`
	# @used-by :meth:`NonPyCodeStyleSpecification.resolve_target()`
	@staticmethod
	def is_supported_rel(rel: str) -> bool:
		return (not rel.casefold().startswith(('ꘖ/', 'ꙮ/', '.git/'))) and df_path_suffix(rel) in NonPyCodeStyleSpecification.EXTS
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1CanonicalTermCasingCheck.Code1CanonicalTermCasingCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1HardcodedPathLiteralCheck.Code1HardcodedPathLiteralCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1LiteralUnicodeCheck.Code1LiteralUnicodeCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MagentoEofNewlineCheck.Code1MagentoEofNewlineCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1MemberStaticOrderCheck.Code1MemberStaticOrderCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedClassNameCheck.Code1StringifiedClassNameCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1StringifiedCodeBlobCheck.Code1StringifiedCodeBlobCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code1YodaCheck.Code1YodaCheck.__eval_non_py()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2JsPrivateJsdocCheck.Code2JsPrivateJsdocCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpDirectorySeparatorCheck.Code2PhpDirectorySeparatorCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpPrivatePropNamingCheck.Code2PhpPrivatePropNamingCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code2PhpUseAliasCheck.Code2PhpUseAliasCheck.evaluate()`
	# @used-by :meth:`Df.Harness.Aspect.Checks.Code4FuncParamsCheck.Code4FuncParamsCheck.evaluate()`
	# @used-by :meth:`NonPyCodeStyleSpecification.__is_canonical_win_file()`
	# @used-by :meth:`NonPyCodeStyleSpecification.is_upstream_magento_core_file()`
	@staticmethod
	def rel_for_context(ctx: StageContext) -> str:
		raw_p = str(ctx.target.path or '').strip()
		raw_r = str(ctx.target.repo_root or '').strip()
		if raw_p and raw_r:
			p = Path(raw_p)
			if p.is_absolute():
				rp = Path(raw_r).resolve()
				p_res = p.resolve()
				r = p_res.relative_to(rp).as_posix() if p_res.is_relative_to(rp) else p.as_posix()
			else:
				r = p.as_posix()
		else:
			r = Path(raw_p).as_posix() if raw_p else ''
		return r
	# @used-by :meth:`Df.Harness.Gate.CodeStylePreToolGate.CodeStylePreToolGate.check()`
	@staticmethod
	def resolve_target(args: dict, payload: dict) -> tuple[Path, Path, str] | None:
		r, raw_p = (None, str(args.get('Path') or '').strip())
		if raw_p:
			cwd_raw = str(payload.get('cwd') or '').strip()
			cand = normalize_host_path(raw_p)
			target = cand.resolve() if cand.is_absolute() else ((Path(cwd_raw).resolve() / cand).resolve() if cwd_raw else cand.resolve())
			repo_root = df_git_root(target)
			if None is not repo_root and target.is_relative_to(repo_root):
				rel = target.relative_to(repo_root).as_posix()
				if NonPyCodeStyleSpecification.is_supported_rel(rel):
					r = (repo_root, target, rel)
		return r