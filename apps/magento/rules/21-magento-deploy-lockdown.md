---
trigger: model_decision
description: "Read before running Magento deployments, cache/static builds, Composer updates, or remote server commands (MAGENTO-3)"
---
# Magento Deploy Lockdown

## MAGENTO-3
Execute remote deployments, cache/static builds, Composer updates, and snapshot pulls through `harness.py magento-deploy` and `harness.py magento-sync` (`magento.deploy_lockdown`, `DEFAULT_ENFORCED`, waivable by explicit user grant under `SCOPE-1`).  
Raw `ssh`/`scp`/`rsync`/`sftp`/`ftp`/`lftp`/`rclone` writes, `rm -rf pub/static/*`, `setup:static-content:deploy`, `setup:di:compile`, `setup:upgrade`, `maintenance:enable`/`disable`, and `composer` mutations outside the orchestrator are blocked by default.  
Never copy or upload `composer.lock` (at any depth), `composer.phar`, `app/etc/env.php` or `env.php` backups (`app/etc/env.*`, `env.php.*`, `env.php~`, `env.*.php`), `auth.json`, `.env*`, `vendor/autoload.php`, `vendor/composer/`, `vendor/bin/`, `generated/`, `pub/static/`, `var/`, or unregistered third-party `vendor/` files across environments (neither `local -> remote` nor `staging -> production`); resolve Composer dependencies natively on each target environment via targeted `composer update <packages...> --no-dev --no-interaction` (or `--lock`), never bare `composer update` or `composer require --update-with-dependencies`.  
Environment-sensitive host/web-server/crawler/store configs (`.htaccess`, `pub/.htaccess`, `.user.ini`, `pub/.user.ini`, `php.ini`, `robots.txt`, `pub/robots.txt`, `app/etc/config.php`) are blocked on remote deploys by default (`ENV_SENSITIVE_FILE_BLOCKED`); inspect the exact target diff first and pass repeatable per-path `--allow-env-path <path>` (replacing removed `--allow-env-config`) only with explicit intent.  
Never create backup files or archives (`*.bak`, `*.orig`, `_backup*`, `*.tar*`, `*.zip`) on remote servers; progress via `ꘖ/environments.json` receipts (`requires_receipt_from`) and `harness.py magento-verify-local`, using opt-in CLI override flags only when explicitly instructed by the user.  