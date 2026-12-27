<!-- 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028 -->  
<!-- 2026-12-27 "Synchronize normative CODE-4 parameter taxonomy and code4.func_params rules": https://github.com/dmitry-ai/harness/issues/1089 -->  
# Code Decomposition, Size Ratchet, and Parameter Limits Specification

This specification provides the uncompressed canonical contract backing [CODE-4](../../rules/11-code-formatting.md#code-4) across Python, PHP, JavaScript, TypeScript, and Java codebases.  

## Module and Function Decomposition Budgets

1. Decompose new and compact Python code (both production and test modules) into small single-purpose functions and modules.  
1. Keep every new or compact source file at most `300` executable SLOC (`CodeSizeChecker` / `code_size_ops.py`).  
1. Keep every new or compact Python function and method at most `20` executable SLOC and McCabe cyclomatic complexity at most `8`, and never join multiple statements onto one line with `;`.  
1. Native `@override` decorators (placed directly above `def`) are excluded from executable SLOC counts.  

## Parameter Limits and Exemptions

1. Keep every function, method, and lambda/closure in Python, PHP, JavaScript, TypeScript, and Java at most `4` parameters (`PROD_FUNC_PARAMS_LIMIT = 4`, `TEST_FUNC_PARAMS_LIMIT = 4`, enforced uniformly across PreTool, Tier-0 Preflight, Staged, `worktree-land`, and `answer-prepare` gates by `code_params_ops.py`, `PolyglotFuncParamsAnalyzer`, `PhpHeaderContextScanner`, `PhpFuncParamsScanner`, `JsTypeContextTracker`, `JsOverrideContextResolver`, `JsFuncParamsScanner`, `PreflightSourceGuards`, and `Code4FuncParamsCheck`).  
1. Exclude receiver parameters (`self`, `cls`, `mcs`, and explicit TypeScript/Java `this` receiver parameters) from the count; include variadic parameters (`*args`, `**kwargs`, `...rest`) as `1` parameter each.  
1. Exempted parameter lists that match external framework, polymorphism, or test-matrix contracts:  
   - Overridden methods marked with Python `@override` (`typing.override` / `typing_extensions.override`), PHP `#[\Override]` / namespace-imported `#[Override]` / `CODE-2` `use Override as Ov;` (`#[Ov]`) attributes or `@override` / `@inheritdoc` PHPDoc, Java `@Override` annotation or `@override` / `{@inheritdoc}` Javadoc, and TypeScript `override` keyword or `@override` / `@inheritdoc` JSDoc.  
   - Anti-gaming inheritance preconditions for overrides: reject override exemptions on private methods (Python name-mangled `__foo` excluding dunders, PHP/Java `private`, JS/TS `private` and `#foo`) and on classes without a real supertype (Python classes lacking non-`object` base classes, PHP classes/enums/interfaces lacking `extends` / `implements` / class-body `use Trait`, Java classes lacking non-`Object` `extends` / `implements`, and ES6 classes lacking `extends` / `implements`).  
   - Explicit JavaScript extension contexts for JSDoc `@override` / `@inheritdoc`: Knockout / Magento UI `.extend({...})`, jQuery UI `.widget('ns.name', {...})`, ES5 `Foo.prototype.bar = function(...)`, and `Object.assign(Foo.prototype, {...})`; reject `@override` / `@inheritdoc` on arbitrary plain object literals.  
   - Dependency-injection, immutable data, and deserialization constructors/factories: Python `@dataclass` / value-object constructors where applicable, PHP `__construct` DI constructors, Java `record` canonical constructors and `@Inject` / `@Autowired` / `@Provides` / `@Produces` / `@Bean` / `@JsonCreator` / `@ConstructorProperties` annotated constructors/factories, and TypeScript constructors using parameter properties (`public`/`protected`/`private`/`readonly`) or `@Inject` / `@Injectable` / `@Autowired` decorators.  
   - Magento 2 interceptor plugin methods (`before*`, `around*`, `after*`) inside `Plugin/` paths, `*Plugin` classes, or methods taking `$subject` as their first parameter, and Magento 2 JavaScript mixins via `mage/utils/wrapper` (`wrapper.wrap` / `wrapper.wrapSuper`).  
   - JavaScript AMD module loader callbacks passed to `define`, `require`, or `requirejs`, and UMD factories passed by identifier to `define([deps], factory)` (both module-level named factories and UMD IIFE factory arguments).  
   - Type-system overload and type-expression forms: Python `@overload` (`typing` / `typing_extensions`) stubs deduplicated with their enclosing implementation without shifting `#2` legacy ratchet keys (while checking non-exempt stubs against `CODE-4`), bodyless TypeScript overload/ambient `declare function` signatures, and TypeScript function types inside `type`, `interface`, variable, and class-field annotations (including nested `{...}` and `[...]`).  
   - Test-matrix parameter injection (test files only): Python `@pytest.mark.parametrize` declared `argnames` (function or class scope), Python `unittest.mock.patch` / `patch.object` injected positional mock parameters when neither keyword `new=` nor positional `new` is supplied, and Java JUnit 5 `@ParameterizedTest`.  
   - Explicit user-authorized `SCOPE-1` grants compiled through `PolicyCompilerService` and `AspectRegistry` under the unified cross-language `code4.func_params` aspect: granting `code4.func_params` waives only parameter-count checks across Python, PHP, JS/TS, and Java across PreTool, Tier-0 Preflight, Staged, `worktree-land`, and `answer-prepare` without disabling SLOC, McCabe, or semicolon budgets (`gate.code_size` remains the umbrella size+params waiver, and `gate.code_style` remains the umbrella style waiver).  

## One-Way Legacy Ratchet and Value Object Refactoring

1. Pre-existing oversized legacy files (`> 300` SLOC), functions (`> 20` SLOC or McCabe `> 8`), and signatures (`> 4` parameters) operate under a strict one-way ratchet: never increase their executable SLOC, McCabe complexity, or parameter count above their `HEAD` / base-branch baseline.  
1. Closure and lambda ratchet scopes resolve to the nearest named enclosing class/method/function frame across intermediate control-flow blocks (`if`/`try`/`for`/`catch`), and PHP heredoc/nowdoc scanning follows PHP 7.3+ flexible closing semantics so wrapping legacy closures or embedding prose lines inside heredocs never triggers false ratchet failures.  
1. When adding new logic or parameters to an existing function or oversized module, extract compact single-purpose helpers and group cohesive arguments into a frozen Value Object (`@dataclass(frozen=True)`) or Parameter Object rather than growing parameter lists.  

## Numbered Test Module Consolidation

1. Place tests strictly in numbered Journal-mirrored modules `tests/<A>–<B>/<N>.py` (`< 300` executable SLOC, one single `class T<N>(unittest.TestCase):`).  
1. Place contextual date+issue headers on both `class T<N>` and every test method `t1`..`tM` (never omit method-level headers).  
1. Keep every test method `t1`..`tM` at most `20` executable SLOC, McCabe complexity at most `8`, and at most `4` parameters, with zero spawned subprocesses, `sleep 0.0s`, wall-clock duration `<= 0.100s` per test (`setup + call + teardown`), and zero duration waivers.  
1. Consolidate new tests into the existing numbered module covering the same `# @used-by` production component before opening a new numbered test file whenever the existing module stays under `< 300` SLOC.  
