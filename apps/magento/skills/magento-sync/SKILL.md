---
name: magento-sync
description: "Audits remote Magento drift, pulls confined server snapshots with canonical Windows adaptations, and reconciles root .gitignore against clean core references via harness.py magento-sync."
---
# Magento Clean-Core Sync and Snapshot Workflow

1. Check root `.gitignore` parity against clean Magento reference versions (`M2_VERSIONS_ROOT` -> `magento/magento2` -> Composer dist):  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-sync reconcile-gitignore "<project>" --check`  
2. Reconcile missing `!/<path>` inversions and prune stale clean-core entries in place (preserving authored comments and third-party entries):  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-sync reconcile-gitignore "<project>"`  
3. Audit remote version and file-hash drift over confined SSH:  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-sync audit-drift "<project>" --env <target>`  
4. Pull a confined remote snapshot, apply the `6` `WinAdaptationCatalog` transformations, and reconcile `.gitignore`:  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-sync pull-snapshot "<project>" --env <target> --snapshot <YYYY-MM-DD>`  