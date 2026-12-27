---
trigger: model_decision
description: "Read before creating or editing source code, markup, or structured configuration files (CODE-1..CODE-4 formatting, style, and Python size ratchet standards)"
---
# Code Formatting
## CODE-1
Never add unrequested or explanatory comments of your own in code, and never delete or alter existing comments ([FILE-1](01-file-boundaries.md#file-1)).  
Never write completely blank lines in source code or structured markup/config files, and never leave a trailing blank line or trailing newline (`\n`/`\r\n`) at EOF in Magento repositories (`.php`, `.phtml`, `.less`, `.xml`, `.html`, `.json`, `.js`, `.mjs` checked by `NonPyCodeStyleSpecification`); indent new code with tab characters (`\t`, `indent_size = 4`) wherever syntax permits, preserving pre-existing indentation outside edit scope.  
Allow at most one single return point per function or method; name the accumulated return variable `r` (`$r` in PHP) and omit it when `return <expression>` directly suffices.  
Place the constant on the left in comparisons with variables (Yoda comparisons, e.g., `'Enter' === e.key`, `null === $v`, `None is x`, `200 != status`).  
In `if` / `else` branching, place the shorter block (fewer lines) above the longer block, never create an empty branch, and place `else` on a new line after `}` (`}\nelse {`) in brace-delimited languages.  
Use single quotes (`'...'`) for string literals by default, switching to double quotes (`"..."`) only for concrete syntax or interpolation advantages (such as JSON, Bash/PHP variables, escape sequences, or unescaped apostrophes).  
Keep imports, constants, XML/HTML attributes, CLI options, non-ordered maps, and same-scope functions/methods alphabetically ordered.  
Never rewrite an entire user file unnecessarily ([FILE-1](01-file-boundaries.md#file-1)); when presenting edits in chat, provide numbered targeted edits each headed by `#`.  
## CODE-2
Before creating or editing a file in a supported language, markup language, or structured format, read and apply the canonical `mage2pro` Coding Conventions (`Ⰿ/≻/♙/Coding Conventions/mage2pro/readme.md`, `General.md`, `Markup/PHTML.md`, `Markup/LESS.md`, `Programming/PHP.md`, `Programming/JavaScript.md`) together with its specification under `references/code-formatting/`:  
1. Programming languages:  
   - [Bash](../references/code-formatting/programming/bash.md)  
   - [Java](../references/code-formatting/programming/java.md)  
   - [JavaScript (ES6)](../references/code-formatting/programming/javascript.md)  
   - [PHP](../references/code-formatting/programming/php.md)  
   - [Python](../references/code-formatting/programming/python.md)  
1. Markup languages:  
   - [HTML](../references/code-formatting/markup/html.md)  
   - [XML](../references/code-formatting/markup/xml.md)  
1. Other file formats:  
   - [INI](../references/code-formatting/other/ini.md)  
   - [JSON](../references/code-formatting/other/json.md)  
   - [LESS](../references/code-formatting/other/less.md)  
1. Cross-language comments:  
   - [Issue Comments](../references/code-formatting/issue-comments.md)  
Use meaningful hierarchical subdirectories (`view/frontend/templates/partition/style/carousel.phtml`, `web/css/partition/style/_carousel.less`, `web/js/partition/style/carousel.js`) and one unified entity name across templates, LESS partials, CSS root selectors, JS modules, and tests; type PHP/PHTML local variables with `/** @var Type $v */` and short uppercase `use` aliases (`use Magento\Framework\UrlInterface as U;`), and mark JS private methods/functions with `@private`, a leading `_`, and separate alphabetical ordering after public symbols.  
## CODE-3
[CODE-1](#code-1) applies across all code and structured files unless a format guide or language syntax requires an exception (e.g., double quotes in JSON or spaces in YAML).  
Prose Markdown documents (`.md`) follow [DOC-4](04-statement-structure.md#doc-4) rather than zero-blank-line code rules; required GitHub Issue URL references in issue-tracked `code` repositories follow [EXEC-5](08-execution-and-tools.md#exec-5) and [Issue Comments](../references/code-formatting/issue-comments.md) (author header once per file with creation date; date+issue comment in the header of every new class/function/method; on edits to existing functions/methods, right before the modified block inside the body — never dumped into unchanged file/method/class headers; wrap single-line dated issue comments over `100` body / `115` visual chars into three lines per `code3.issue_comment_wrap`; append chronologically inside existing `/** ... */` without splitting `#`/`//` lines per `code3.block_comment_continuity`; document non-obvious framework workarounds, DI/type widenings, or null guards with the five-element [Forensic Proof Block](../references/code-formatting/issue-comments.md#forensic-proof-block)) and are exempt from the no-agent-comments rule in [CODE-1](#code-1).  
Navigable cross-reference annotations (`@used-by`, `@uses`, `@see`, `@override`) are mandatory in Python, PHP, JavaScript/ES6/TypeScript, and Java code per their language guides and are exempt from the no-agent-comments rule in [CODE-1](#code-1): every function/method must carry a complete `@used-by` list without exception (PHP `@test` entry points exempt), every overriding method must carry `@override` (`#[\Override]` / TS `override` / Java `@Override`) plus `@see` referencing the overridden method and explicit `@used-by` naming its caller or framework dispatcher, direct/non-trivial/dynamic dependencies must carry `@uses`, and any code edit must keep cross-references synchronized (`harness.py xref-sync` / `harness.py xref-check`).  
## CODE-4
Decompose new and compact Python code (both production and test modules) into small single-purpose functions and modules: keep files `<= 300` SLOC, Python functions `<= 20` SLOC / McCabe `<= 8` (no `;`), and Python/PHP/JS/TS/Java functions/lambdas `<= 4` params (skip `self`/`cls`/`mcs`/`this`; count `*args`/`**kwargs`/`...`).  
Exempt from the `<= 4` parameter limit: overrides (`@override`/`#[\Override]`/`@inheritdoc`), DI/`record`/`@dataclass` constructors (PHP `__construct`, Java `record`/`@Inject`/`@Autowired`/`@Provides`/`@Bean`, TS param-prop/`@Inject`/`@Injectable`/`@Autowired`), Magento `Plugin` (`before`/`around`/`after`), AMD `define`/`require`/`requirejs`, `pytest.mark.parametrize`, and `SCOPE-1` `AspectRegistry` grants, per [code-decomposition.md](../references/rules/code-decomposition.md#parameter-limits-and-exemptions) and [Python](../references/code-formatting/programming/python.md#decomposition-size-ratchet-and-parameter-limits) when designing signatures.  
Pre-existing oversized legacy files and functions operate under a one-way ratchet (no SLOC/McCabe/`> 4` param growth); extract compact helpers, Value Objects, or Parameter Objects.  
Place tests in numbered modules `tests/<A>–<B>/<N>.py` (`< 300` SLOC, single `class T<N>(unittest.TestCase):`, class+method date+issue headers, `t1`..`tM` `<= 20` SLOC / McCabe `<= 8` / `<= 4` params, zero subprocesses, `sleep 0.0s`, `<= 0.100s`, zero duration waivers), consolidating into the module covering the same `# @used-by` component before opening a new file.  
Apply the same compact numbered test standard across all languages (`<= 20` SLOC, McCabe `<= 8`, `<= 4` params, `<= 0.100s` per test method, zero `source-grep`, zero redundant `*Test` suffixes where test directories scope discovery): PHP `mage2pro/*` tests use `t00()`/`t01()`.. with `@test`, `self::` PHPUnit static calls, `&Stub`/`&MockObject` intersections, and empty `setUp():void {}` on stub-only tests per [PHP](../references/code-formatting/programming/php.md#unit-testing-standards-mage2pro); JS/TS `node:test` uses `t01`/`t1` per [JavaScript (ES6)](../references/code-formatting/programming/javascript.md#unit-testing-standards-nodetest); and new JUnit 5 Java tests use `@Test void t1()`.  
