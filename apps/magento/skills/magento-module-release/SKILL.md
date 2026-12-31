---
name: magento-module-release
description: "Verifies semver bumps, Git tags, and GitHub Releases for Git-tracked Magento Composer modules via harness.py magento-module-release-check and github-release."
---
# Magento Composer Module Release Workflow

1. After committing programming changes in a Git-tracked `magento2-module` repository, increment `"version"` in `composer.json` above the latest semver across local tags, `origin`, and (for public `mage2pro/*` packages) Packagist `p2`, keeping both `Y` and `Z` in `0`–`9` by default (`X.Y.9` -> `X.(Y+1).0`, `X.9.9` -> `(X+1).0.0`; leave already-published legacy releases with `Y > 9` or `Z > 9` untouched and roll the next release forward, e.g., `11.6.18` -> `11.7.0`, `0.1.13` -> `0.2.0`, enforced by `magento.composer_version_digits` / `ComposerVersionPolicy`), and commit the version bump on the module's default branch (`main` or `master`).  
2. Do NOT manually run `git tag <X.Y.Z>` or `git push origin refs/tags/<X.Y.Z>` before verification succeeds; publish transactionally (`Verify-Before-Tag-And-Push`) through the single shell-independent facade:  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" github-release create --repo-root "<module-repo>" --project-root "<project>"`  
   This command validates `magento.composer_version_digits`, PHPStan/IDEA verification receipts, clean `HEAD`, and public `mage2pro/*` Packagist `p2` parity (degrading transient CDN errors to non-blocking `warnings`) before pushing unpushed commits, creating and pushing `<X.Y.Z>`, and creating or idempotently reconciling the GitHub Release (recovering from HTTP `422` `already_exists`; pass `--no-create-tag` with optional `--target-commitish <sha>` for existing or historical tags, or `--offline` to skip Packagist queries).  
3. Treat every published semver tag as immutable (`git.tag_immutability`): once `<X.Y.Z>` is pushed to `origin` or indexed by Packagist, never delete, force-move, or re-point it—commit any follow-up fix and publish the next single-digit version `X.Y.(Z+1)`.  
4. Confirm clean release parity on the released module (or omit `--module` to audit all owned modules):  
   `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" magento-module-release-check "<project>" --module <vendor/package>`  