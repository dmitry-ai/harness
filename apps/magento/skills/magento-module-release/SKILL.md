---
name: magento-module-release
description: "Verifies semver bumps, Git tags, and GitHub Releases for Git-tracked Magento Composer modules via harness.py magento-module-release-check and github-release."
---
# Magento Composer Module Release Workflow

1. After committing and pushing programming changes in a Git-tracked `magento2-module` repository, increment `"version"` in `composer.json` above the latest ancestor semver tag (`X.Y.Z`), keeping both `Y` and `Z` in `0`–`9` by default (`X.Y.9` -> `X.(Y+1).0`, `X.9.9` -> `(X+1).0.0`; leave already-published legacy releases with `Y > 9` or `Z > 9` untouched and roll the next release forward, e.g., `11.6.18` -> `11.7.0`, `0.1.13` -> `0.2.0`, enforced by `magento.composer_version_digits` / `ComposerVersionPolicy`).  
2. Commit and push the version bump to the module's default branch (`main` or `master`), create an annotated or lightweight semver tag `git tag <X.Y.Z>`, and push `git push origin refs/tags/<X.Y.Z>`.  
3. Publish the GitHub Release through the shell-independent facade:  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" github-release create --repo-root "<module-repo>" --project-root "<project>"`  
4. Confirm clean release parity across all owned modules:  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-module-release-check "<project>"`  