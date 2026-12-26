---
name: magento-deploy
description: "Stages, verifies locally, and executes zero-downtime or guarded-maintenance Magento deployments via harness.py magento-deploy and magento-verify-local."
---
# Magento Deployment Workflow

1. Commit and push store changes; for any touched Git-tracked `magento2-module`, publish its semver GitHub Release first (see `magento-module-release`).  
2. Verify the local store and record a commit-bound receipt in `ꘖ/data/deploy/receipts/`:  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-verify-local "<project>"`  
3. Stage the explicit `{F+, F-}` payload and inspect the derived `DeployGoalVector` (`HotOverlayPlan` vs `GuardedMaintenancePlan`) in `--dry-run`:  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-deploy run "<project>" --env <target> --payload-dir "<payload>" --dry-run`  
4. Execute the deployment without `--dry-run`, confirming `EdgeCachePurger`, `StorefrontVerifier`, and receipt persistence succeed; on SSH timeout quarantine, verify remote `flock` exit before clearing with `harness.py magento-deploy-lease clear-quarantine "<project>" --env <target> --force --reason "<proof>"`.  