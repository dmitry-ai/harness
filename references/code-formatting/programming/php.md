<!-- 2026-11-23 "Add PHP and markup formatting standards derived from mage2pro/core": https://github.com/dmitry-ai/harness/issues/155 -->  
# PHP Formatting Standard

Inherits all general rules from [CODE-1](../../../rules/11-code-formatting.md#code-1) (tab indentation, zero blank lines, single return point, variable `$r`, Yoda comparisons, shorter `if` branch above longer `else` branch, single quotes by default, alphabetical ordering, no unrequested comments).  
Derived from `mage2pro/core` (`765` `.php` files).  

## File Framing, Namespaces, and Imports

1. Start line 1 with `<?php`, omit the closing `?>` tag in pure PHP files, and omit `declare(strict_types=1);` unless the target codebase explicitly requires it.  
1. Use UTF-8 encoding, LF line endings, zero trailing newline/blank line at EOF, and tab indentation (`\t`).  
1. Place `namespace ...;` directly below `<?php` and `use ...;` imports directly below `namespace` without blank lines.  
1. Keep `use` imports sorted alphabetically (case-insensitive).  
1. Always assign short uppercase aliases for imported classes and interfaces (for example, `use Throwable as Th;`, `use Magento\Framework\UrlInterface as U;`, `use Magento\Sales\Model\Order as O;`), alias an extended parent class as `_P` (`use Magento\Framework\View\Element\AbstractBlock as _P;`), and in Magento `Plugin/` classes alias the intercepted target class as `Sb` (`use <InterceptedClass> as Sb;`) and declare the subject parameter typed as `Sb $sb` on every `before*`/`around*`/`after*` plugin method that accepts a subject parameter, with `around*` typing its second parameter as `\Closure` / `F $f` (`use \Closure as F;`) (keeping optional-module untyped parameter guards strictly in `__construct()`).  
<!-- 2027-01-01 "Document block-opening PHPDoc var idiom and authored var preservation": https://github.com/dmitry-ai/harness/issues/1653 -->  
1. Explicitly document the type of local and template variables when not obvious from syntax using trailing `/** @var Type $var */` PHPDoc on the assignment line (`$store = df_store(); /** @var S $store */`, `$rc = $this->createMock(RC::class); /** @var RC&MockObject $rc */`) whenever the combined line fits within IntelliJ IDEA's `130` visual columns (counting `\t` as `4`; place `/** @var ... */` on the preceding line only when the combined line exceeds `130` columns), or using the canonical `mage2pro` block-opening/forward `{/** @var Type $r */` declaration immediately after a function/method/closure `{` (`function df_json_decode($s, bool $throw = true, bool $assoc = true) {/** @var mixed|bool|null $r */`, supported natively by `Mage2ProPhpDocNodeVisitor`); in production PHP pair Magento `*Interface` aliases with their concrete implementation class (`/** @var IMetadata|Metadata $meta */`, `/** @var IAdapter|Mysql $conn */`, `/** @var ICache|Cache $c */`, `/** @var IState|State $state */`) unless the assignment calls a registered `df_*()` DI facade returning a concrete type, and never delete existing authored `@var` annotations (`MagentoPhpDocStyleCheck`).  

## Classes, Visibility, and Members

1. Declare concrete classes as `final class` by default unless designed for inheritance (`abstract class` or extensible `class`); keep Magento `Plugin/` classes stateless whenever possible, using `mage2pro/core` `df_*()` facades instead of DI `__construct()` properties (`mage2pro/Programming/PHP.md#II/A.1.8`).  
<!-- 2026-12-31 "Sync references/code-formatting/programming/php.md with canonical mage2pro PHP conventions": https://github.com/dmitry-ai/harness/issues/1458 -->  
<!-- 2027-01-01 "Document Magento 2 final vs @final vs NoninterceptableInterface matrix": https://github.com/dmitry-ai/harness/issues/1655 -->  
1. Magento 2 `Interceptor` and `Proxy`/`ProxyDeferred` generators subclass the target class (whereas `*Factory` classes compose `ObjectManagerInterface::create()` and never subclass), so apply the verified `final` / `@final` / `NoninterceptableInterface` decision matrix (enforced by `magento.codegen_final` and `Mage2ProCodegenFinalRule`):  
   - **Non-final + `@final` docblock:** whenever a concrete leaf class (or any ancestor/interface in its hierarchy) is targeted by a `di.xml` `<plugin>` or `*\\Proxy`/`*\\ProxyDeferred` (including Magento Blocks, Controllers, Models, Repositories, Observers, Plugins, Console Commands, Setup/Patch classes, and Config/Form elements), omit the PHP `final` keyword (and keep `__construct()` and intercepted/proxied methods non-final and `public`), annotating the class with the exact PHPDoc line `/** @final Unable to use the PHP «final» keyword here because of the M2 code generation. */` (`mage2pro/Programming/PHP.md#II/A.2.2`).  
   - **`final class`:** use `final class` only for concrete leaf classes proven free of Magento `Interceptor`/`Proxy` subclassing (such as pure value objects, helpers, or internal classes never targeted by `<plugin>` or `*\\Proxy`), never combining `@final` with `final class`.  
   - **`NoninterceptableInterface`:** marks a class as non-interceptable by Magento 2 plugins; agents are strictly prohibited from autonomously adding `Magento\Framework\ObjectManager\NoninterceptableInterface` to silence `final` errors unless explicitly instructed by the user (since it breaks third-party module plugins on that class).  
1. Place the opening `{` on the same line as the `class`, `interface`, or `trait` header.  
1. Omit the redundant `public` keyword on public methods and class constants (`function file():string`, `const KEY = 'value';`); always write `protected` and `private` explicitly.  
1. Prefer `private` properties over `protected` or `public`, placing property declarations and class constants at the bottom of the class body after methods (`II/A.2.7`), prefixing private instance properties with a single leading underscore (`private $_camelCase;`, `II/A.2.8`), and naming non-public `static` properties in `UPPER_SNAKE_CASE` without a leading underscore (`private static $P__E = 'element';`, `II/A.2.9`).  
<!-- 2026-12-29 "Codify non-static-before-static class member ordering in Coding Standards": https://github.com/dmitry-ai/harness/issues/1239 -->  
1. Order class methods strictly with all non-static (instance) methods (including `__construct`) before all `static` methods (`code1.member_static_order`, `mage2pro/Programming/PHP.md#II/A.2.6`), ordered public/implicit -> `protected` -> `private` and alphabetically within each visibility tier; place non-static properties before `static` properties, and order standalone functions in a file alphabetically.  
1. Expose uniform single-letter static entry points when appropriate: `::s()` for cached singletons, `::i()` for factory instantiation, and `::p()` for primary payload processing (`II/A.2.10`).  
1. In multi-member PHP classes (`mage2pro` *lex specialis* `II/A.1.3`), separate consecutive class members (constants, properties, methods) with exactly one blank line while keeping zero blank lines inside method bodies and zero trailing newline at EOF.  

## Functions, Return Types, Closures, and Casts

1. Place the opening `{` on the same line as every function or method signature.  
1. Write return type declarations with no space after the colon (`function file():string`, `function line():int`, `function isPHTML():bool`, `function run():void`).  
1. Keep single-statement functions and methods on a single compact line (`function line():int {return (int)$this['line'];}`), and close single-call multi-line bodies with compact `);}` or `;}` (`II/A.3.3`).  
1. Write closures with no space after `function` and no space after `use` (`function(string $k, array $v):array use($ctx) { ... }`).  
1. Write type casts with no space between the cast and the operand (`(int)$this['line']`, `(string)$v`).  
1. Apply `#[\ReturnTypeWillChange]` directly above `\ArrayAccess::offsetGet()` overrides that preserve PHP `7`/`8` compatibility (`II/A.5.6`).  

## Arrays, Strings, Operators, and Comments

1. Always use short array syntax `[...]` instead of `array(...)`, and unpack tuple return values with symmetric array destructuring `[$a, $b] = ...` instead of `list(...)` (`II/A.4.2`).  
1. Surround `=>` and string concatenation `.` with single spaces (`'key' => $value`, `$a . $b`).  
1. In multi-line arrays and argument lists, use a leading comma `,` at the start of each continuation line instead of trailing commas.  
1. Use single quotes (`'...'`) by default; use double quotes (`"..."`) only for variable interpolation (`"{$libDir}/{$c}"`, `"$s1 ($s2)"`) or escape sequences (`"\n"`).  
1. Use strict comparisons (`===`, `!==`) with constants on the left (`null === $r`, `false === $pos`, `0 === count($a)`), including Yoda comparisons inside SQL predicates and query-builder calls (`->where('0 = images.disabled')`, `->where('? = images.value', $filepath)`, `join*`, `df_db_quote_into`, `delete`, `update`; enforced by `code1.yoda`), concise ternary (`? :`) and Elvis (`?:`) expressions, single return point with `$r`, and `}\nelse {` with the shorter branch first.  
1. Keep single-statement `try`, `catch`, and `finally` blocks compact on single lines when clear (`try {$r = run();}\ncatch (Th $th) {$r = $fallback;}`).  
1. When a single-line comment is explicitly required (such as an [EXEC-5](../../../rules/08-execution-and-tools.md#exec-5) GitHub Issue URL) or already present, use `#` rather than `//`.  

## PHPDoc Cross-Reference Annotations (PHP)

Follow `Ⰿ/≻/♙/Coding Conventions/mage2pro/General.md` (`5.4`) and `Programming/PHP.md` (`5.5`) together with [CODE-3](../../../rules/11-code-formatting.md#code-3); verify with `harness.py xref-check <repo> --lang php` and normalize local PHPDoc blocks with `harness.py xref-sync <repo> --lang php`.  

1. Every new or modified PHP function and method (exempting `@test` unit-test entry points) must carry a complete `@used-by` list ordered in four canonical `mage2pro` tiers: (1) `self::...`, (2) bare procedural functions `df_*()`, (3) `\FQN` / `Class::method()`, and (4) non-PHP paths or external callers.  
   Never write bare module-relative non-PHP paths (`Catalog/etc/di.xml`, `view/frontend/...`) in `@used-by`: cite full Magento-root paths (`vendor/<org>/<pkg>/...`, `app/code/...`, `app/design/...`) or GitHub `blob` URLs with an exact `#L<n>` line anchor (`https://github.com/<org>/<repo>/blob/<tag>/<path>#L<n>`).  
   For Magento `Plugin/` methods (`before*`/`around*`/`after*`), link the intercepted target method via `@see \Intercepted\Class::method()` instead of `@used-by ...di.xml`.  
1. Every overriding method must carry the full triad: `@override` (or PHP 8.3+ `#[\Override]`), `@see` referencing the exact overridden parent method, and `@used-by` naming its caller or framework dispatcher (for example `@used-by \PHPUnit\Framework\TestCase::runBare()` on `setUp()` / `tearDown()`), enforced unconditionally even on legacy-ratcheted files.  
1. Place dated issue URLs and five-element [Forensic Proof Blocks](../issue-comments.md#forensic-proof-block) chronologically inside existing `/** ... */` blocks (`code3.block_comment_continuity`), wrapping dated issue comments to `106` visual columns (`1-line` -> `2-line` -> `3-line`, `code3.issue_comment_wrap`), and omit adding any issue or explanatory comment when the only change in a file is removing cross-reference annotations (`code3.xref_removal_no_comment`).  
1. Document associative array shapes in PHPDoc using `array(K => V)` notation and append `[optional]` to `@param` tags whose parameters have default values (`II/A.5.4`).  

## Unit Testing Standards (mage2pro)

1. Name test classes after the tested entity without a redundant `*Test` suffix (for example `Df\Payment\Test\Method`, not `MethodTest`), inheriting `\Df\Core\TestCase` (direct or aliased as `_P`).  
<!-- 2026-12-29 "Codify dual @test and #[Test] markers for mage2pro PHPUnit tests in Coding Standards": https://github.com/dmitry-ai/harness/issues/1245 -->  
1. Name test methods with short zero-padded numbers (`t00():void {}`, `t01():void`, `t02():void`, matching `^t\d{2,}$`) paired with both an explicit `@test` PHPDoc tag and the PHPUnit `#[Test]` attribute (`use PHPUnit\Framework\Attributes\Test;`, per `mage2pro/Programming/PHP.md#II/A.6.2`); never use verbose `testSomethingWhenY()` method names.  
   Motivation for keeping both markers simultaneously: shared `mage2pro/*` packages deploy from a single `master` branch into Magento installations whose root `composer.json` pins different major PHPUnit versions (`^12.0` on `m-latest` / `Magento 2.4-develop`, `^9.5` on `Magento 2.4.7` stores, and older `6.x`/`4.x` historically), and `PhpUnitDurationGate` runs tests via the active store's `vendor/bin/phpunit`.  
   PHPUnit `12` removed `@test` PHPDoc discovery (failing with `No tests found` unless `#[Test]` is present, while silently ignoring `@test` alongside `#[Test]`), whereas PHPUnit `9` lacks `PHPUnit\Framework\Attributes\Test` and discovers `t00()`/`t01()`.. methods exclusively via `@test` (PHP `7.x` parses `#[Test]` as a `#` comment, preserving `"php": ">=7.1.0"`, and Harness validators `PhpTestHygieneCheck` / `Syncer` also require `@test`).  
1. Call static PHPUnit helpers strictly via `self::` (`self::createStub`, `self::createConfiguredStub`, `self::assertSame`, `self::assertNull`, `self::assertTrue`, `self::once`), never dynamically via `$this->`.  
1. Preserve mock/stub interfaces in trailing `@var` annotations via PHPStan/IDEA intersection types (`/** @var OP&Stub $op */`, `/** @var IAdapter&MockObject $conn */`); never overwrite `Stub`/`MockObject` with bare `/** @var OP $op */`.  
1. Never call deprecated `ReflectionProperty::setAccessible()`, never write `source-grep` tests reading `.php` files as strings, and never scan live `var/log/mage2.pro` with `glob()`.  
1. Override `protected function setUp():void {}` (with `@override`, `@see \Df\Core\TestCase::setUp()`, and `@used-by \PHPUnit\Framework\TestCase::runBare()`) in pure stub/mock unit tests that do not call `df_om()`, `ObjectManager`, or DB APIs so every test method finishes in `<= 0.100s` (`harness.py magento-phpunit-check`) with zero PHP `dfediuk` inspection warnings (`harness.py magento-idea-inspect`).  

## Illustrative Example

This example illustrates formatting only and is not part of any target program; never copy it into answers or target files.  

```php
<?php
namespace Df\Example;
use Df\Core\O as _P;
use Throwable as Th;
final class Frame extends _P {
	function file():string {return !($r = (string)$this['file']) ? $r : df_path_rel($r);}
	function format(string $prefix, array $extra = []):string {
		$items = [
			'file' => $this->file()
			,'line' => $this->line()
		] + $extra;
		try {$r = $this->render($prefix, $items);}
		catch (Th $th) {$r = '';}
		return $r;
	}
	function line():int {return (int)$this['line'];}
	private function render(string $prefix, array $items):string {
		if (!$items) {
			$r = $prefix;
		}
		else {
			$parts = array_map(
				function(string $k, $v) use($prefix):string {return "{$prefix}:{$k}=" . (string)$v;}
				,array_keys($items)
				,$items
			);
			$r = implode(' ', $parts);
		}
		return $r;
	}
}
```
