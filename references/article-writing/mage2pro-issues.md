# `mage2.pro/c/issues` Article Writing Reference

This reference operationalizes [ARTICLE-1](../../rules/13-article-writing.md#article-1)..[ARTICLE-3](../../rules/13-article-writing.md#article-3) and mirrors the corpus-derived acts in `Ⰿ/≻/♙/Writing Standards/mage2pro/`.  

## 1. Canonical Post Structures

1. **Patch / Adaptation Q&A (`How to adapt ...?`, `How to fix ...?`, `How did I fix ...?`):**  
   - **Post #1:** Minimal context only — empty body when the title is self-contained, or bare GitHub issue/commit Onebox URL(s), or a single line linking the parent index topic.  
   - **Post #2 (Accepted Answer):** Minimal solution using `Replace` + bare `github.com/magento/magento2/blob/...` URL + `with` + bare tagged fix blob URL (or a compact `mage2pro`-formatted fenced code block when no public tagged file exists), or `## The solution` + bare tagged `github.com/mage2pro/...` blob URLs.  
   - **Post #3+ (optional):** `See also:` with canonical `https://mage2.pro/t/<id>` sibling links, or separate `# The call stack` replies.  
1. **Declarative Core Bug Report (`` `Class::method()` ... ``):**  
   - **Post #1:** Bare `github.com/magento/magento2` blob and commit Onebox URL(s) proving the regression, optionally followed by the `github.com/mage2pro/core/issues/<N>` link.  
   - **Post #2 (optional Accepted Answer):** `## The solution` linking the fix topic or tagged `mage2pro/core` commit/blob URLs.  

## 2. Exact Prohibited Anti-Patterns (Enforced by `Mage2ProArticleLinter`)

1. **Solution embedded in Post #1 of a Q&A topic:** putting `Replace ... with` or `## The solution` inside Post #1 of a `How to ...?` / `How did I ...?` topic instead of Post #2 (Accepted Answer).  
1. **Multi-sentence single-line wall of text:** packing two or more sentences onto one physical line without `  \n` line breaks.  
1. **Bold lead-in label before colon:** starting a paragraph or list item with `**Why ...:**` or `**Note:**`.  
1. **Backticked commit SHA:** writing `` `660051604d9` `` instead of a clickable `https://github.com/<owner>/<repo>/commit/<sha>` URL.  
1. **Backticked version numbers or HTTP status codes:** writing `` `2.4.8-p3` ``, `` `2.4-develop` ``, or `` `404` `` instead of `**2.4.8**` / plain text.  
1. **Redundant `(Composer path: ...)` parenthetical** or `>= 3` parenthetical asides in a single paragraph.  
1. **Italics for quoted titles:** writing `*Detach image cache generation from encryption key*` instead of guillemets `«Detach image cache generation from encryption key»`.  
1. **Trailing colon on headings:** writing `## For other Magento versions:` instead of `## For other Magento versions`.  
1. **Non-canonical internal links:** writing `https://mage2.pro/t/topic/<id>` instead of `https://mage2.pro/t/<id>`.  
1. **Non-`mage2pro` embedded code:** 4-space indentation, double quotes without interpolation (`"%s"`), blank lines inside code blocks, or copied upstream docblock comments inside fenced `php` / `xml` / `js` blocks.  

## 3. Pre-Publish Verification Workflow

1. Write the draft post body to a UTF-8 file without BOM under `ꘖ/data/scratch/`.  
1. Run `python <scripts>/harness.py discourse-article lint --body-file <path> [--title "<title>"] [--post-number 1|2] [--genre issues|analytical]` and fix every reported violation until `"valid": true`.  
1. Publish or update via `harness.py discourse-article create-topic|edit-post|reply|accept-answer` (never bypassing `GuardedCdp` or exposing CSRF tokens/cookies per [EXEC-3](../../rules/08-execution-and-tools.md#exec-3) and [EXEC-6](../../rules/08-execution-and-tools.md#exec-6)).  
1. Verify live read-back via `harness.py collect-http` on `/raw/<topic_id>` and `/t/<topic_id>.json`.  