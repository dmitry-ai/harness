---
name: magento-sync
description: "Audits remote Magento drift, inspects remote layouts, pulls confined allowlisted/delta server snapshots with canonical Windows adaptations, and reconciles root .gitignore against clean core references via harness.py magento-sync."
---
# Magento Clean-Core Sync and Snapshot Workflow

<!-- 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012 -->  
1. Check root `.gitignore` parity against clean Magento reference versions (`M2_VERSIONS_ROOT` -> `${M2_VERSIONS_ROOT}/.git-cache/magento2.git` -> Composer archive cache -> `monorepo_head` core allowlist for Git monorepo checkouts; fails closed with `CLEAN_REFERENCE_MISSING:<ver>` when absent):  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-sync reconcile-gitignore "<project>" --check`  
2. Reconcile missing `!/<path>` inversions and prune stale clean-core entries in place (preserving authored comments and third-party entries):  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-sync reconcile-gitignore "<project>"`  
3. Audit remote version and file-hash drift over confined SSH:  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-sync audit-drift "<project>" --env <target>`  
4. Run read-only remote preflight inspection before pulling any snapshot (classifies unexpected top-level directories, server junk/dumps, large files, and excluded secrets):  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-sync inspect-remote "<project>" --env <target>`  
<!-- 2026-12-27 "Switch magento-sync pull-snapshot to strict in-place reconciliation": https://github.com/dmitry-ai/harness/issues/1000 -->  
<!-- 2026-12-27 "Fix WinAdaptationCatalog monorepo path mapping and Magento 2.4 Image asset normalization": https://github.com/dmitry-ai/harness/issues/1012 -->  
5. Pull a confined allowlisted/delta remote snapshot strictly in place into the configured local `magento_store` (never creating dated sibling directories), staging the binary streaming `tar.gz` under `<project>/ꘖ/data/staging/`, pruning stale files strictly inside synced allowlist subtrees while preserving root `.git`, nested `vendor/*/*/.git`, local `app/etc/env.php`, `auth.json`, `.env`, `.idea`, `var`, `generated`, `pub/media`, and `pub/static`, applying the `6` `WinAdaptationCatalog` transformations per [mage2.pro/t/6229](https://mage2.pro/t/6229) (authoritative Source of Truth), and reconciling `.gitignore` (supports `--dry-run` for remote manifest and core-version verification without disk writes, plus explicit overrides `--mode full`, `--allow-anomalies`, `--force`, `--include-path <rel>`, `--max-file-bytes 0`, `--max-total-bytes 0`, `--max-files 0`):  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-sync pull-snapshot "<project>" --env <target> --mode delta`  
<!-- 2026-12-27 "Detect orphan open turn issues and support commitless GitHub releases": https://github.com/dmitry-ai/harness/issues/1040 -->  
6. Publish or update a commitless GitHub Release for an owned Magento module whose clean local `HEAD` already matches its pushed tag (without creating a dummy issue or dummy commit; pass `--issue <N>` and `--close-issue` when closing an existing release-only issue):  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" github-release create --repo-root "<module-repo>" [--tag <ver>] [--issue <N> --close-issue]`  