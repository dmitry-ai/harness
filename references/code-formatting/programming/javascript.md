<!-- 2026-11-23 "Migrate general code formatting rules with Bash and ES6 guides": https://github.com/dmitry-ai/harness/issues/154 -->  
# JavaScript (ES6) Formatting Standard

Inherits all general rules from [CODE-1](../../../rules/11-code-formatting.md#code-1) (tab indentation, zero blank lines, single return point, variable `r`, Yoda comparisons, shorter `if` branch above longer `else` branch, single quotes by default, alphabetical function ordering, no unrequested comments).  

## Language Version and Declarations

1. Always use modern ES6+ syntax: `const` by default, `let` only when a variable is reassigned, and never `var`.  
1. Prefer arrow functions (`e => ...`), template literals (`` `${...}` ``) for string interpolation, spread syntax (`[...allItems]`), optional chaining (`?.`), and arrow IIFEs (`(() => { ... })();`).  
1. Terminate statements and function-expression assignments with semicolons (`;`).  

## Functions, Braces, and Expressions

1. Omit parentheses around a single untyped arrow parameter (`e => { ... }`, `b => { ... }`, `mm => { ... }`).  
1. Use concise expression arrow bodies without braces or `return` when returning a single expression (`i => 'Just not interested' === i.textContent.trim()`, `() => p() ? clearInterval(i) : null`).  
1. Place opening `{` on the same line as the controlling statement or arrow; place `else` on a new line after `}` (`}\nelse {`).  
1. Write compact object literals without padding spaces inside braces (`{attributes: true, attributeFilter: ['style']}`).  

## Comparisons, Quotes, and Naming

1. Use strict equality (`===`, `!==`) with constants on the left (`'Enter' === e.key`, `'attributes' === m.type && 'style' === m.attributeName`).  
1. Use single quotes (`'...'`) for static strings and CSS selectors containing double-quoted attributes (`'article[data-test="JobTile"]'`); use template literals (`` `${u.origin}/jobs/~${m[1]}` ``) for interpolation.  
1. Prefer concise contextual names (`e` for event, `mm`/`m` for collection and item, `c` for container, `i` for item or interval handle, `r` for return value when needed).  

<!-- 2026-11-26 "Codify navigable cross-reference standards and override SLOC exemption": https://github.com/dmitry-ai/harness/issues/286 -->  
## JSDoc and Cross-Reference Annotations (JavaScript / ES6 / TypeScript)

Follow official JSDoc (<https://jsdoc.app/>) together with `Ⰿ/≻/♙/Coding Conventions/mage2pro/Programming/JavaScript.md`.  
Writing new JavaScript, ES6, or TypeScript code without JSDoc and navigable cross-reference annotations is prohibited, and every code edit must keep them synchronized via `harness.py xref-sync` and verified via `harness.py xref-check`.  

1. Place official JSDoc tags (`@param`, `@returns`, `@type`, `@private`, `@used-by`, `@uses`, `@see`, `@override`) inside a `/** ... */` block immediately above each named function, arrow-function constant, or class/object method (below any contextual GitHub Issue URL comment), wrapping every JS/TS symbol target in `{@link ...}` so IntelliJ IDEA `2026.3+` (`JSDocInlineTags` / `JSDocTagReferencesHolderImpl`) and TypeScript resolve `Ctrl+Click`, `Find Usages`, and `Rename` without adding runtime imports.  
1. Mark every private function and method explicitly with `@private` (<https://jsdoc.app/tags-private>) AND prefix its identifier with `_` (`_buildCard()`, `_bindEvents()`).  
<!-- 2026-12-29 "Codify non-static-before-static class member ordering in Coding Standards": https://github.com/dmitry-ai/harness/issues/1239 -->  
1. Order public symbols and `_`-prefixed `@private` symbols separately in each scope (module, class, or object literal): inside ES6/TypeScript `class` bodies, place all non-static (instance) methods (including `constructor`) before all `static` methods (`code1.member_static_order`), and within each partition list public functions/methods first alphabetically followed by `@private` (`_`-prefixed / `#private`) functions/methods alphabetically (`NonPyCodeStyleSpecification`).  
1. Every named function and class method without exception must carry a complete, alphabetically sorted `@used-by` list: use `{@link fnName}` or `{@link ClassName#method}` for same-file callers, `{@link import('./file.js').exportedName}` or `{@link import('./file.js').ClassName#method}` for exported cross-file callers, `{@link import('./file.js')} (localCaller)` for unexported cross-file callers, and plain non-JS paths (e.g., `@used-by browser_extension/manifest.json` or `@used-by node:test`) for external/runtime entry points.  
1. Every overriding method on a subclass must carry the complete triad: `@override` in JSDoc (in JavaScript) or the native `override` modifier keyword (in TypeScript), paired with `@see {@link BaseClass#method}` (or `@see {@link import('./base.js').BaseClass#method}`) referencing the exact overridden parent method, and an explicit `@used-by` tag naming its caller or framework/mixin dispatcher (for example `@used-by Df_Payment/mixin::dfFormCssClassesS()`), enforced unconditionally even on legacy-ratcheted files.  
1. Explicitly document direct, non-trivial, or dynamic dependencies invisible to static analysis (`obj[dynamicKey](...)`, `require(dynamicPath)`, `chrome.runtime.sendMessage`, CDP `Runtime.evaluate`, IPC/bridge dispatches) with `@uses {@link ...}` (or plain path/channel identifiers for non-JS targets) so `harness.py xref-sync` propagates reverse `@used-by` edges deterministically.  
1. Append dated issue comments and five-element [Forensic Proof Blocks](../issue-comments.md#forensic-proof-block) chronologically inside existing `/** ... */` JSDoc blocks (`code3.block_comment_continuity`) without inserting splitting `//` lines after `*/`, wrapping dated issue comments to `106` visual columns (`1-line` -> `2-line` -> `3-line`, `code3.issue_comment_wrap`), and omit adding any issue or explanatory comment when the only change in a file is removing cross-reference annotations (`code3.xref_removal_no_comment`).  

## Unit Testing Standards (node:test)

1. Place unit tests inside `Test/` or `tests/` without redundant `.test` filename suffixes when the directory scopes discovery (for example `Core/Test/Js/uniform.mjs`), using short numbered case names (`t01`, `t02`, ... or `t1`, `t2`, ...) with dated issue comments above each `test(...)` call.  
1. Keep every test case compact (`<= 20` SLOC, McCabe `<= 8`, `<= 0.100s` execution time), forbid `source-grep` tests, and preserve true library semantics in test doubles (for example modeling `jQuery.map` single-level array flattening rather than plain `Array.prototype.map`).  

## Illustrative Examples

These examples illustrate formatting only and are not part of any target program; never copy them into answers or target scripts.  

### DOM Event Handlers and Branch Ordering

```javascript
const openArticle = b => {
	const article = b.closest('article[data-test="JobTile"]');
	if (article) {
		const l = article.querySelector('a[data-test="job-tile-title-link UpLink"]');
		if (l) {
			const u = new URL(l.href);
			const m = u.pathname.match(/_~(\d+)(?=\/|$)/);
			window.open(`${u.origin}/jobs/~${m[1]}`, '_blank');
		}
	}
};
const stopEvent = e => {
	e.preventDefault();
	e.stopPropagation();
	e.stopImmediatePropagation();
};
(() => {
	let x = 0, y = 0, article;
	const updateArticle = () => {
		article = document.elementFromPoint(x, y)?.closest('article[data-test="JobTile"]');
	};
	document.addEventListener('mousemove', e => {
		x = e.clientX; y = e.clientY;
		updateArticle();
	}, true);
	document.addEventListener('scroll', updateArticle, true);
	document.addEventListener('keydown', e => {
		if ('Enter' === e.key) {
			stopEvent(e);
			openArticle(article);
		}
	}, true);
})();
document.addEventListener('click', e => {
	const i = e.target;
	const menuItemClass = 'air3-menu-item';
	if (!i.classList.contains(menuItemClass) && e.target.closest('article')) {
		const downBtn = i.closest('button[data-ev-label="dropdown_secondary_toggle"]');
		if (!downBtn) {
			stopEvent(e);
			openArticle(e.target);
		}
		else {
			setTimeout(() => {
				const allItems = document.querySelectorAll('.' + menuItemClass);
				const i = [...allItems].find(i => 'Just not interested' === i.textContent.trim());
				i ? i.click() : null;
			}, 50);
		}
	}
}, true);
```

### Compact Observer and Polling IIFE

```javascript
(() => {
	const p = () => {
		const c = document.querySelector('.conversation-container');
		if (c) {
			const observer = new MutationObserver(mm => {
				mm.forEach(m => {
					if ('attributes' === m.type && 'style' === m.attributeName) {
						c.style.removeProperty('min-height');
					}
				});
			});
			observer.observe(c, {attributes: true, attributeFilter: ['style']});
		}
		return !!c;
	};
	const i = setInterval(() => p() ? clearInterval(i) : null, 50);
})();
```
