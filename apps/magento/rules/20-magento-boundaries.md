---
trigger: always_on
description: "Magento module ownership boundaries, canonical Windows adaptations, and root .gitignore registry hygiene"
---
# Magento Code Boundaries

## MAGENTO-1
Place store customizations in owned Magento Composer modules declared in `ꘖ/apps/magento/config.json` (`dedicated` or `shared` scopes are both freely editable).  
Direct edits to Magento core (`bin/`, `lib/`, `phpserver/`, `pub/*.php`, `setup/`), third-party `vendor/*`, or patch files (`patches/*.patch`, `composer.json` `extra.patches`) are blocked by default (`magento.foreign_vendor_patch`, `DEFAULT_ENFORCED`, waivable by explicit user grant) except for the `6` canonical cross-platform Windows adaptation files (`pub/get.php`, `ClassesScanner.php`, `Gd2.php`, `PluginListGenerator.php`, `Validator.php`, `Asset/Image.php`) matching `WinAdaptationCatalog`.  
Keep all code 100% cross-platform between Windows and Linux (`/` normalization via `str_replace('\\', '/', ...)`, gating Windows-only logic on `'WIN' === strtoupper(substr(PHP_OS, 0, 3))`).  

## MAGENTO-2
Root `.gitignore` (`*`, `!*/`, flat `!/<path>` entries) is the sole canonical registry of modified core and non-owned `vendor/` files (`magento.vendor_patch_hygiene`, `HARD_INVARIANT`).  
Diff patch artifacts (`patches/**`, `*.patch`, `*.diff`) are prohibited; reconcile `.gitignore` against clean Magento references via `harness.py magento-sync reconcile-gitignore`.  
After programming changes in any Git-tracked `magento2-module` repository, bump semver `"version"` in `composer.json`, push commit and tag `<X.Y.Z>`, and publish the GitHub Release via `harness.py github-release create` (verified by `harness.py magento-module-release-check`).  