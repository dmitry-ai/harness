---
trigger: model_decision
description: "Read before editing Magento store code, owned Composer modules, Windows adaptations, or root .gitignore (MAGENTO-1..MAGENTO-2)"
---
# Magento Code Boundaries

## MAGENTO-1
Place store customizations in owned Magento Composer modules declared in `ꘖ/apps/magento/config.json` (`dedicated` and `shared` scopes are both freely editable).  
Direct edits to Magento core (`app/code/Magento/`, `bin/`, `lib/`, `phpserver/`, `pub/*.php`, `setup/`), third-party `vendor/*`, patch files (`patches/*.patch`, `composer.json` `extra.patches`), or unauthorized `!/vendor/...` `.gitignore` additions are blocked by default (`magento.foreign_vendor_patch`, `DEFAULT_ENFORCED`, waivable by explicit user grant under `SCOPE-1`) except for the `6` canonical Windows adaptations (`pub/get.php`, `ClassesScanner.php`, `Gd2.php`, `PluginListGenerator.php`, `Validator.php`, `Asset/Image.php`) matching `WinAdaptationCatalog` with [mage2.pro/t/6229](https://mage2.pro/t/6229) as the authoritative Source of Truth.  
Keep all code cross-platform between Windows and Linux (`/` normalization via `str_replace('\\', '/', ...)`, gating Windows-only logic on `'WIN' === strtoupper(substr(PHP_OS, 0, 3))`).  

## MAGENTO-2
Root `.gitignore` (`*`, `!*/`, flat `!/<path>` entries) is the canonical registry of modified core and non-owned `vendor/` files (`magento.vendor_patch_hygiene`, `DEFAULT_ENFORCED`, waivable by explicit user grant under `SCOPE-1`).  
Diff patch artifacts (`patches/**`, `*.patch`, `*.diff`) are blocked by default; audit `.gitignore` parity and `MAGENTO-2` hygiene against clean Magento references via `harness.py magento-sync reconcile-gitignore` (strictly read-only; never auto-writes `.gitignore`).  
Every core or non-owned `vendor/` `!/<path>` block in `.gitignore` MUST carry a canonical `# YYYY-MM-DD <Author>` header with an `https://` reference URL (plus a Magento removal version `>= 2.x` for security patches), remain canonically sorted without bare or path-mismatched entries, and be tracked via the mandatory two-step clean-baseline protocol (`harness.py magento-sync stage-core-baseline` stages Commit 1 clean Magento reference blobs and validated `.gitignore` into the Git index without modifying working-tree patch files; Commit 2 commits the annotated patch hunks with `YYYY-MM-DD`, author/origin, `https://` URL, and removal version `>= 2.x` for security patches, followed by daily `repo-tag` tagging).  
After programming changes in a Git-tracked `magento2-module` repository, bump semver `"version"` in `composer.json`, push commit and tag `<X.Y.Z>`, and publish the GitHub Release via `harness.py github-release create` (checked by `magento.module_release`, `DEFAULT_ENFORCED`, waivable under `SCOPE-1`).  