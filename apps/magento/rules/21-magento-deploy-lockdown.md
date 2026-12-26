---
trigger: always_on
description: "Magento zero-downtime deployment lockdown, environment receipt DAG, and remote server hygiene"
---
# Magento Deploy Lockdown

## MAGENTO-3
Execute all remote deployments, cache/static builds, Composer updates, and snapshot pulls exclusively through `harness.py magento-deploy` and `harness.py magento-sync` (`magento.deploy_lockdown`, `HARD_INVARIANT`).  
Raw `ssh`/`scp` writes, `rm -rf pub/static/*`, `setup:static-content:deploy`, `setup:di:compile`, `setup:upgrade`, `maintenance:enable`/`disable`, or `composer` mutations outside the orchestrator are blocked.  
Never create backup files or archives (`*.bak`, `*.orig`, `_backup*`, `*.tar*`, `*.zip`) on remote servers and never copy `generated/` directories between environments; use local Git and `ꘖ/environments.json` receipt DAG progression (`requires_receipt_from`) with `harness.py magento-verify-local` before remote rollout.  