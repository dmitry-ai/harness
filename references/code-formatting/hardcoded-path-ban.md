<!-- 2027-01-02 "Enforce polyglot hardcoded path and URL literal ban": https://github.com/dmitry-ai/harness/issues/1718 -->  
# Universal Hardcoded Path and URL Literal Ban

All executable code across every repository and language routed through `CodeStylePreToolGate`, `CodeStyleStagedGate`, and `StagedGates` (`.py`, `.php`, `.phtml`, `.js`, `.mjs`, `.cjs`, `.jsx`, `.ts`, `.tsx`, `.java`) MUST compose filesystem paths and URLs through typed constants and canonical composition functions rather than raw string literals ([CODE-1](../../rules/11-code-formatting.md#code-1), enforced by `code1.hardcoded_path_literal`).  

## Prohibited Patterns

1. Multi-segment filesystem path string literals (`>= 2` segments) with embedded `/` or `\` separators (such as `'ꘖ/data/turns'`, `'app/etc/env.php'`, `'vendor/mage2pro/core'`, or Windows drive paths `'C:/work/m'`).  
1. Hardcoded URL string literals (`http://`, `https://`, `ws://`, `wss://`, `file://`).  
1. Single-segment Harness or project directory/filename literals placed directly inside filesystem or path-joining contexts (such as `root / 'environments.json'`, `os.path.join(root, 'ꘖ')`, `path.join(root, 'ꘖ')`, `df_cc_path($r, 'vendor')`, or `Paths.get(r, "config.json")`).  

## Canonical Per-Language Alternatives

1. Python: define single segment names in `PathNameContract` or `MagentoPathNameContract` (`StrEnum`), compose paths via `df_cc_path_p` / `Layout.*` / `MagentoPathLayout.*`, and compose URLs via `Urls.*`.  
1. PHP: reuse `mage2pro/core` slash-free path and URL helpers (`df_cc_path`, `df_path_n`, `df_trim_ds`, `df_url_bp`) with class constants for individual segment names; bare `'/'` remains permitted per `code2.php_directory_separator`.  
1. JavaScript and TypeScript: declare single segment names as module constants and compose paths via `path.join` / `URL`.  
1. Java: declare single segment names as `static final String` constants and compose paths via `Path.of` / `Paths.get` and URLs via `URI`.  

## Safe Exemptions

1. Bare single-character `'/'` or `'\\'` separators (zero collision with `code2.php_directory_separator`).  
1. Non-filesystem dict/JSON keys, error prose containing spaces, raw regex literals, XPath queries, MIME types, date/time format strings, CLI flags, JS/TS module `import`/`export`/`require`/AMD `define` specifiers, and PHP Magento `Vendor_Module::template` specifiers.  
1. Canonical path/URL foundation modules (`Df.Core.lib.fs.path.ds.*`, `Df.Core.lib.url.*`, `PathNameContract`, `Layout`, `Urls`, `MagentoPathNameContract`, `MagentoPathLayout`), V3 migration/audit modules, unit test fixtures, and upstream Magento core files.  

## Legacy Ratcheting

Pre-existing legacy files are protected by lazy `ViolationRatchet` baseline diffing (`baseline_text` and `git_head_resolver`) so existing modules migrate incrementally without blocking unrelated edits, while every newly introduced hardcoded path or URL literal is blocked immediately at `PRE_TOOL` and `GIT_STAGED`.  