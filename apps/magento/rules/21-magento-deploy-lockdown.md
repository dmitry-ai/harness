---
trigger: model_decision
description: "Read before running Magento deployments, cache/static builds, Composer updates, or remote server commands (MAGENTO-3)"
---
# Magento Deploy Lockdown

## MAGENTO-3
Execute remote deployments, cache/static builds, Composer updates, and snapshot pulls through `harness.py magento-deploy` and `harness.py magento-sync` (`magento.deploy_lockdown`, `DEFAULT_ENFORCED`, waivable by explicit user grant under `SCOPE-1`).  
Raw `ssh`/`scp` writes, `rm -rf pub/static/*`, `setup:static-content:deploy`, `setup:di:compile`, `setup:upgrade`, `maintenance:enable`/`disable`, and `composer` mutations outside the orchestrator are blocked by default.  
Never create backup files or archives (`*.bak`, `*.orig`, `_backup*`, `*.tar*`, `*.zip`) on remote servers or copy `generated/` between environments; progress via `ꘖ/environments.json` receipts (`requires_receipt_from`) and `harness.py magento-verify-local`, using opt-in CLI override flags only when explicitly instructed by the user.  