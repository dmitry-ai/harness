<!-- 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029 -->  
# Magento 2 Commercial Profile Standard

Magento 2 is the flagship commercial profile (`MagentoProfile`, `profile_id: "magento"`, `priority: 20`, `slot1_suffix: "⛯ 𝐌"`, backed by `scripts/Df/Harness/Idea/MagentoHelper.py`).  
Every Magento 2 `Ꙩ` workspace MUST satisfy all structural, IDE, PHP, Composer, Xdebug, web-server, and `apps/magento` invariants without exception.  

## Supported Magento 2 `Ꙩ` Layouts

`ProjectContext` and `MagentoHelper.find_magento_roots` detect Magento roots under `Ⰿ/≻/♕/⛯/𝐖/` by checking canonical markers (`app/etc/di.xml`, `bin/magento`, `app/etc/env.php`, `app/etc/config.php`):  
- Direct layout (`C:/work/m`): Magento root at `Ⰿ/≻/♕/⛯/𝐖/⛯/2/latest`, macro `df.m=../Ⰿ/≻/♕/⛯/𝐖/⛯/2/latest`.  
- Dated client snapshot layout (`nationalglasspartitions.co.uk`, `smokeday.com`, `innomuebles.com`): Magento root at `Ⰿ/≻/♕/⛯/𝐖/<domain>/<YYYY-MM-DD>/⛯`, macro `df.m=../Ⰿ/≻/♕/⛯/𝐖/<domain>/<YYYY-MM-DD>/⛯`.  
- In `.idea/_.iml`, `MagentoProfile.root_excludes` excludes `Ⰿ/≻/♕/⛯/𝐖` (or a strict ancestor such as `Ⰿ/≻/♕/⛯/𝐖/<domain>`) so the Magento tree is indexed exclusively inside `Magento.iml`.  

## `Magento.iml` Module Configuration

Each instance `.idea/<slug>--<N>/Magento.iml` mounts `<content url="file://$df.m$">` with:  
- Canonical `31` `<excludePattern>` entries from `IdeaModels.EXCLUDE_PATTERNS`.  
- Default excluded generated/media/vendor folders (`MagentoHelper.DEFAULT_EXCLUDES`): `pub/media`, `pub/opt`, `pub/static`, `var`, `vendor/magento/magento2-base`.  
- Source folder entry (`MagentoHelper.DEFAULT_SOURCES`): `var` (`isTestSource="false"`, preserving existing user source/exclude customizations on regeneration).  

## Composer Synchronization Ban (`df.tips/t/2412`)

IntelliJ IDEA's Composer-to-PHP-Include-Path synchronization degrades indexing speed and pollutes PHP resolution across large Magento 2 vendor trees (`df.tips/t/2412`).  
Every instance enforces three strict invariants in `WorkspaceXmlBuilder` and `WorkspaceAuditor`:  
1. `ComposerSettings` in `.idea/workspace.xml` MUST set `synchronizationState="DONT_SYNCHRONIZE"`, `updatePackages="false"`, `loadUpdateAvailability="false"`, `notifyAboutMissingVendor="false"`, and `showQuickActionsPanel="false"`, with `<pharConfigPath>$df.m$/composer.json</pharConfigPath>` and `<executable path="composer11" />`.  
1. `ComposerConfigs` in `.idea/workspace.xml` lists nested `composer.json` files (excluding `.git`, `generated`, `node_modules`, `pub`, `snapshots`, `var`, `vendor`) with `notifyAboutSettingsSync="false"`.  
1. `PhpWorkspaceProjectConfiguration` in `.idea/workspace.xml` MUST NOT contain `<include_path>`, and `.idea/php.xml` MUST NOT contain `PhpIncludePathManager`.  

## PHP, PHPUnit, and JSON Schema Files

`MagentoHelper.instance_files` generates two per-instance configuration files:  
- `.idea/php.xml`: detects PHP language level from `$df.m$/composer.json` `require.php` (handling `7.x` and `8.x` constraints and upper-bound `<` guards, defaulting to `8.3`), disables language-level prompts (`suggestChangeDefaultLanguageLevel="false"`), configures `$df.m$/vendor/bin/phpmd` (`MessDetector`) and `$df.m$/vendor/bin/php-cs-fixer` (`PhpCSFixer`), and wires `PhpUnit` to `$df.m$/dev/tests/unit/phpunit.xml.dist` (falling back to `$df.m$/update/dev/tests/unit/phpunit.xml.dist` when present) plus `$df.m$/vendor/autoload.php`.  
- `.idea/jsonSchemas.xml`: maps `https://getcomposer.org/schema.json` to `file://$df.m$/composer.json` plus `file://$df.m$/vendor/<pkg>/composer.json` for every `owned_modules` entry declared in `ꘖ/apps/magento/config.json` (or `vendor/*/core/composer.json` when `owned_modules` is absent).  

## Xdebug (`PhpDebugGeneral`) and Local Server Mapping (`PhpServers`)

1. `PhpWorkspaceProjectConfiguration` sets `interpreter_name="C:\server\php\php.exe"`.  
1. `PhpDebugGeneral` enables `listening_started="true"` (default `xdebug_debug_port="9500"`) ONLY in instance `--1` (`<PREFIX> ⛯ 𝐌`); `MagentoHelper.audit_instance` rejects `listening_started="true"` on instances `--2`..`--12` to prevent port-binding races across parallel windows.  
1. `PhpServers` is configured in instance `--1` from `ꘖ/environments.json` `environments.local.url` (mapping `local-root="$df.m$"` to `remote-root="<resolved Magento root>"`); `audit_instance` flags stale `remote-root` paths after directory relocations.  

## Web-Server Vhosts and `apps/magento` Integration

1. `ꘖ/project.json` declares `"apps": ["magento"]` so Harness activates `apps/magento` rules (`MAGENTO-1`..`MAGENTO-3`, `magento-deploy`, `magento-verify-local`, and `magento-deploy-lease`).  
1. `ꘖ/apps/magento/config.json` declares `owned_modules` (consumed by both `jsonSchemas.xml` and Magento deployment tooling), and `ꘖ/environments.json` declares `environments.local.url`.  
1. When `ꘖ/paths.json` declares `apache_vhost_conf` or `nginx_vhost_conf`, `MagentoHelper.audit_v2_layout` resolves Apache `DocumentRoot` and Nginx `root` (including `set $MAGE_ROOT ...;` expansion) and fails audit if they do not point to `<Magento root>` or `<Magento root>/pub`.  
1. After relocating a Magento root or editing local vhost configs, also verify server syntax directly with `httpd.exe -t` or `nginx.exe -t` before completing the migration.  
