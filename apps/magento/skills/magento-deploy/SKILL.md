---
name: magento-deploy
description: "Stages, verifies locally, and executes zero-downtime or guarded-maintenance Magento deployments via harness.py magento-deploy and magento-verify-local."
---
# Magento Deployment Workflow

1. Commit and push store changes; for any touched Git-tracked `magento2-module`, publish its semver GitHub Release first (see `magento-module-release`).  
2. Verify the local store and record a commit-bound receipt in `ꘖ/data/deploy/receipts/`:  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-verify-local "<project>"`  
<!-- 2026-12-27 "Forbid cross-environment Magento artifact uploads and reckless Composer updates": https://github.com/dmitry-ai/harness/issues/1018 -->  
<!-- 2026-12-27 "Encapsulate deploy options in Value Objects with per-path env config gating": https://github.com/dmitry-ai/harness/issues/1092 -->  
3. Stage the explicit `{F+, F-}` payload (never nested `composer.lock`, `composer.phar`, `app/etc/env.php`, `env.php` backups, `auth.json`, `.env*`, `vendor/autoload.php`, `vendor/composer/`, `vendor/bin/`, or unregistered third-party `vendor/` files; pass repeatable per-path `--allow-env-path <path>` only after inspecting target diffs for `.htaccess`, `.user.ini`, `php.ini`, `robots.txt`, or `app/etc/config.php`) and inspect the derived `DeployGoalVector` (`HotOverlayPlan` vs `GuardedMaintenancePlan` with targeted remote `composer update <packages...> --no-dev --no-interaction`) in `--dry-run`:  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-deploy run "<project>" --env <target> --payload-dir "<payload>" --dry-run`  
4. Execute the deployment without `--dry-run`, confirming `EdgeCachePurger`, `StorefrontVerifier`, and receipt persistence succeed; on SSH timeout quarantine, verify remote `flock` exit before clearing with `harness.py magento-deploy-lease clear-quarantine "<project>" --env <target> --force --reason "<proof>"`.  