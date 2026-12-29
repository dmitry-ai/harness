<!-- 2026-11-23 "Add Python and INI formatting standards derived from reference pipelines": https://github.com/dmitry-ai/harness/issues/156 -->  
# Python Formatting Standard

Inherits all general rules from [CODE-1](../../../rules/11-code-formatting.md#code-1) (tab indentation, zero blank lines, single return point, variable `r`, Yoda comparisons, shorter `if` branch above longer `else` branch, single quotes by default, alphabetical ordering, no unrequested comments).  
Derived from `google-ads-negative-keywords-pipeline/main.py` (primary hand-authored reference) and the Arturo Navarro Python scripts and AI instruction logs (`Code/Current` and `AI/**/req/*.md`), aligned with current Harness Python conventions.  

## Indentation, Blank Lines, and Imports

1. Indent all new Python code with tab characters (`\t`) and never mix tabs and spaces within a file (Python 3 raises `TabError` on mixed indentation); when editing a legacy space-indented file (such as `main.py`), preserve its existing indentation per [CODE-1](../../../rules/11-code-formatting.md#code-1).  
1. Write zero completely blank lines anywhere in new Python files (including between imports, top-level `def` / `class` definitions, and statements), honoring the explicit zero-blank-line requirement from `P.md` and the Arturo Navarro instruction logs.  
1. Group imports with `from ... import ...` statements first (sorted alphabetically), immediately followed by `import ...` statements (sorted alphabetically), without blank lines between groups.  
1. Use UTF-8 encoding and LF line endings.  
1. Write non-ASCII characters and project path symbols literally in UTF-8 (`Ⰿ`, `≻`, `♕`, `⛯`, `𝐖`, `𝐒`, `ꘖ`, `ꙮ`, `🕮`, `«»`, `–`, `—`) rather than `\uXXXX`/`\UXXXXXXXX` escape sequences; reserve escapes strictly for control/invisible characters, regex syntax, or OEM/ASCII Windows shell pipes.  

## Quotes, Comparisons, and Control Flow

1. Use single quotes (`'...'`) for all string literals and f-strings (`f'...'`); use double quotes (`"..."`) only when the string contains an unescaped single quote or avoids awkward escaping.  
1. Place constants, literals, and types on the left in comparisons and identity checks (`None is tz_env`, `None is not x`, `200 != response.status_code`, `200 == response.status_code`, `1 == len(items)`, `0 < len(summaries)`, `dict == type(err)`, `'' != asin`, `'__main__' == __name__`).  
1. Place the shorter branch above the longer branch in `if` / `else` blocks, and prefer concise conditional expressions (`a if cond else b`), comprehensions, and `list(dict.fromkeys(r))` for order-preserving deduplication.  
1. Keep at most one `return` statement per function and name the accumulated result variable `r`, omitting `r` whenever `return <expression>` directly suffices; bare `return` to terminate a generator loop (`yield`) is permissible where Python generator semantics require it.  
<!-- 2026-12-29 "Codify non-static-before-static class member ordering in Coding Standards": https://github.com/dmitry-ai/harness/issues/1239 -->  
1. Keep functions modular rather than monolithic, maintain alphabetical order for top-level constants, functions at the same scope level, methods within a class partition, and non-ordered dict keys, and inside every class place all non-static (instance) methods (including `__init__` and `@property`) before all `@classmethod` and `@staticmethod` methods (`code1.member_static_order`; never interleave instance and static/class methods).  

## Literals, Helpers, I/O, and Identifiers

1. In multi-line dicts and lists of hand-authored scripts, place a leading comma `,` at the start of continuation lines (`'DE': 'A1PA6795UKMFR9'\n\t,'ES': 'A1RKKUPIHCS9HS'`); preserve existing comma style when modifying existing files.  
1. Use concise one-line `lambda` helpers for tiny local transformations (`fp = lambda v: os.path.join(os.path.dirname(__file__), v)`) and nested `def` helpers when logic belongs strictly to one enclosing function.  
1. Always pass `encoding='utf-8'` explicitly on text file I/O (`open(..., encoding='utf-8')`, `Path(...).read_text(encoding='utf-8')`).  
1. When serializing JSON output files, format with `indent='\t'`, `ensure_ascii=False`, and `sort_keys=True` where deterministic alphabetical key ordering is required (see [JSON](../other/json.md)).  
1. Determine local timezones programmatically from the runtime environment rather than hardcoding UTC offsets.  
1. Guard script entry points with `if '__main__' == __name__:`.  
1. Historical note on `main.py` Unicode sigils: the hand-authored `main.py` reference uses personal Unicode identifier prefixes (`ⵗ` for imported callables such as `ⵗenv` / `ⵗchunked` and `ᛡ` for local client or config bindings such as `ᛡmax` / `ᛡopenai`); default to plain ASCII `snake_case` identifiers in general code unless the user requests sigil prefixes or an existing file already uses them.  

<!-- 2026-11-26 "Codify navigable cross-reference standards and override SLOC exemption": https://github.com/dmitry-ai/harness/issues/286 -->  
## Cross-Reference Annotations (`M-1`)

Writing new Python code without navigable cross-reference annotations is prohibited, and every code edit must keep them synchronized via `harness.py xref-sync` and verified via `harness.py xref-check`.  

1. Place `@used-by`, `@uses`, and `@see` in `#` comments immediately above each function, method, class, or inline dynamic call (below any contextual GitHub Issue URL comment and above decorators), using short Sphinx Python-domain roles without the `py:` prefix (`` :func:`...` ``, `` :meth:`...` ``, `` :class:`...` ``, `` :mod:`...` ``, `` :attr:`...` ``, `` :data:`...` ``, `` :const:`...` ``, `` :exc:`...` ``, `` :obj:`...` ``) with trailing `()` for functions and methods so IntelliJ IDEA `2026.3+` (`SphinxCommentReferenceProvider`) resolves `Ctrl+Click`, `Find Usages`, `Rename`, and `Move` natively without requiring imports.  
1. Every function and method without exception must carry a complete, alphabetically sorted `@used-by` list covering every static caller, every `@uses` caller, and any non-Python entry point (for example `# @used-by platforms/antigravity/hooks.json` or `# @used-by :mod:`unittest`` without inventing nonexistent Python symbols).  
<!-- 2026-12-25 "Emit repo-relative nodeids instead of invalid Sphinx roles for numbered tests": https://github.com/dmitry-ai/harness/issues/944 -->  
1. Use Sphinx Python-domain roles exclusively when every `.`-separated component is a valid Python identifier (`str.isidentifier()`, matching IntelliJ IDEA `PySphinxReference.kt` `PyNames.isIdentifier`); for cross-file callers inside non-importable numbered test files (`tests/<A>–<B>/<N>.py`), write the canonical repo-relative pytest nodeid (for example `# @used-by tests/1–20/1.py::T1::t4`), while intra-file references inside the same test file retain valid local Sphinx roles (for example `# @used-by :meth:`T1.t4()``).  
1. Never write `self.` inside `#` cross-reference comments above `def` (the enclosing scope above `def` is the class); write `` # @used-by :meth:`ClassName.method()` `` for same-class callers, `` # @used-by :func:`helper()` `` for same-module callers, and full module paths (`` # @used-by :func:`agent_tools.mod.fn()` ``) for cross-module callers.  
1. Every overriding method on a subclass must carry the native Python `3.12+` `@override` decorator (`from typing import override`, placed below `@classmethod`/`@staticmethod`/`@property` closest to `def`, excluded from `CODE-4` executable SLOC) immediately preceded by `` # @see :meth:`BaseClass.method()` `` referencing the exact overridden ancestor method.  
1. Document direct, non-trivial, or dynamic dependencies invisible to static analysis (`importlib.import_module`, `pkgutil.iter_modules`, `getattr`, reflective dispatch, subprocess script invocations) with `# @uses` using Sphinx roles (or repository paths for non-Python targets) so both agents and `harness.py xref-sync` maintain bidirectional call-graph edges.  
1. Omit adding any dated issue or explanatory comment when the only change in a file is removing cross-reference annotations (`@used-by`, `@uses`, `@see`), enforced by `code3.xref_removal_no_comment` (`Code3XrefRemovalNoCommentCheck`).  

<!-- 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028 -->  
## Decomposition, Size Ratchet, and Parameter Limits

Per [CODE-4](../../../rules/11-code-formatting.md#code-4) and the polyglot specification in [code-decomposition.md](../../rules/code-decomposition.md#parameter-limits-and-exemptions), decompose new and compact Python code (both production and test modules) into small single-purpose functions and modules:  

1. Keep files at most `300` executable SLOC, functions and methods at most `20` executable SLOC and McCabe complexity at most `8`, and never join multiple statements on one line with `;`.  
1. Keep Python functions, methods, and lambdas at most `4` parameters (`PROD_FUNC_PARAMS_LIMIT = 4`, `TEST_FUNC_PARAMS_LIMIT = 4`), excluding receiver parameters (`self`, `cls`, `mcs`) on non-`@staticmethod` methods and counting `*args` and `**kwargs` as `1` parameter each.  
1. Exempt signatures in Python: `@override` methods (`typing.override` / `typing_extensions.override`), `@pytest.mark.parametrize`-injected test arguments (excluded by `argnames`), and explicit `SCOPE-1` grants via `AspectRegistry`; group cohesive parameters into `@dataclass(frozen=True)` Value Objects or Parameter Objects rather than expanding positional lists.  
1. Pre-existing oversized legacy files and functions operate under a one-way ratchet: never increase their executable SLOC, McCabe complexity, or `> 4` parameter count above the `HEAD` baseline, extracting new behavior into compact helpers instead.  
1. Place Python tests in numbered modules `tests/<A>–<B>/<N>.py` (`< 300` SLOC, single `class T<N>(unittest.TestCase):`, date+issue headers on both the class and every `t1`..`tM` method, `<= 20` SLOC, McCabe `<= 8`, `<= 4` params, zero subprocesses, `sleep 0.0s`, `<= 0.100s` per test, zero duration waivers), consolidating into the existing module covering the same `# @used-by` component before opening a new file.  

## Illustrative Example

This example illustrates formatting only and is not part of any target program; never copy it into answers or target files.  

```python
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import os
def load_config():
	cfg_path = Path(os.path.dirname(__file__)) / '.ini'
	return {
		k.strip(): v.strip().strip('\'"') for k, v in (
			line.split('=', 1) for line in cfg_path.read_text(encoding='utf-8').splitlines() if '=' in line
		)
	}
def normalize_items(items):
	r = []
	for item in items:
		if 'attributes' in item:
			item['attributes'] = dict(sorted(item['attributes'].items()))
		r.append(item)
	r.sort(key=lambda x: x.get('sku', ''))
	return r
def save_report(data, error_content):
	os.makedirs('res', exist_ok=True)
	tz_env = os.environ.get('TZ')
	stamp = datetime.now(None if None is tz_env else ZoneInfo(tz_env)).strftime('%Y-%m-%d--%H-%M')
	if None is error_content:
		target, payload = f'res/{stamp}.json', data
	else:
		target, payload = (f'res/{stamp}--error.json', error_content) if dict == type(error_content) else (f'res/{stamp}--error.log', str(error_content))
	with open(target, 'w', encoding='utf-8') as f:
		if dict != type(payload):
			f.write(payload)
		else:
			json.dump(payload, f, ensure_ascii=False, indent='\t', sort_keys=True)
if '__main__' == __name__:
	save_report({'items': normalize_items([])}, None)
```
