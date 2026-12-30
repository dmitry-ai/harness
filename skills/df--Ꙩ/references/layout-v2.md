<!-- 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029 -->  
# V2 (`Ꙩ`) Filesystem Layout Standard

The `Ꙩ` (`V2`) filesystem standard unifies agent metadata, user journals, human documentation, deliverables, and multi-instance IntelliJ IDEA workspaces under a deterministic symbol-addressed directory tree.  

## Canonical Top-Level Directory Topology

Every `Ꙩ` project root organizes files into six distinct top-level zones:  
- `Ⰿ/` (`U+2C0F`, materials): primary project materials split by direction into `Ⰿ/≻/` (outgoing/owned deliverables and authored assets) and `Ⰿ/≺/` (incoming materials, logs, and external drops).  
- `Ⰿ/≻/♕/⛯/` (`♕` `U+2655`, `⛯` `U+26EF`): primary owned technical deliverables, subdivided by domain when multiple stacks coexist:  
  - `Ⰿ/≻/♕/⛯/𝐖/` (`U+1D416`, websites): web application codebases, either direct (`Ⰿ/≻/♕/⛯/𝐖/2/latest/⛯` for canonical stacks such as `C:/work/m`) or dated per-domain (`Ⰿ/≻/♕/⛯/𝐖/<domain>/<YYYY-MM-DD>/⛯` for client snapshots).  
  - `Ⰿ/≻/♕/⛯/𝐒/` (`U+1D412`, servers): server configuration repositories (`Ⰿ/≻/♕/⛯/𝐒/<host>` or `Ⰿ/≻/♕/⛯/𝐒/<provider>/<id>`).  
  - `Ⰿ/≻/♕/⛯/` directly (or `Ⰿ/≻/♕/⛯/𝐏/⛯` / `Ⰿ/≻/♕/⛯/𝐄`): standalone software repository (`v2_software` profile, e.g. `harness`, `vm`, `Antigravity/Addons`, `IntelliJ IDEA`, `Chrome`).  
- `ꘖ/` (`U+A616`, agent workspace): machine-owned Harness state and structured configuration:  
  - `ꘖ/paths.json`: local path overlay (`R+`) declaring `fs_version: 2`, `journal_version: 3`, `profile` (`v2`, `v2_software`, `v2_upwork`), `paths` overrides (`website_deliverables_dir`, `apache_vhost_conf`, `nginx_vhost_conf`), `code_repos`, `similar_projects`, and `linked_roots`.  
  - `ꘖ/project.json`: project metadata and enabled application plugins (for example `"apps": ["magento"]`).  
  - `ꘖ/environments.json`: declared local, staging, and production endpoints (including `environments.local.url` used to derive `PhpServers` in IntelliJ IDEA).  
  - `ꘖ/apps/<app>/config.json`: stack-specific declarative configuration (for example `ꘖ/apps/magento/config.json` with `owned_modules`).  
  - `ꘖ/KB/`: agent knowledge base and primary `Evidence/` captures.  
  - `ꘖ/data/`: ephemeral turns, locks, worktrees, receipts, and `scratch/` (always gitignored in root Git repositories).  
- `ꙮ/` (`U+A66E`, Journal): verbatim request/response log in `O-ꙮ` (`journal_version: 3`) 20-entry buckets `ꙮ/≻/1–20/<N>.md` (requests) and `ꙮ/≺/1–20/<N>.md` (responses).  
- `🕮/` (`U+1F56E`, documentation): human-authored documentation, plans, `Project.md`, optional read-only manual journal `🕮/ꙮM/{≻,≺}` (20-entry buckets `1–20`, `21–40`, … with strict `≻` request / `≺` response polarity; `MANUAL_JOURNAL_DIR_NAME` in `paths.json`), and optional frozen legacy archive `🕮/ꙮL` (deprecated names `ꙮ - Manual`, `ꙮ - Legacy`, `🕮/ꙮ - Manual`, `🕮/ꙮ - Legacy`, and `🕮/Legacy/ꙮ` are forbidden).  
- `.agents/`: local agent rules and context configuration (`.agents/context.json`, `.agents/rules/90-project.md` project passport, and optional `.agents/rules.json`).  
- `.idea/`: shared `.idea/.properties`, shared root module `.idea/_.iml`, and parallel multi-instance directories `.idea/<slug>--1` through `.idea/<slug>--12`.  

## Automated Validation by `V2LayoutAuditor`

`V2LayoutAuditor` (`scripts/Df/Harness/Idea/V2LayoutAuditor.py`) runs automatically during `harness.py idea-audit` and `idea-apply`:  
1. Validates `ꘖ/paths.json` (`fs_version == 2` and `journal_version == 3` when present; warns if missing).  
1. Enforces required `Ꙩ` directories (`ꙮ/≻`, `ꙮ/≺`, `🕮`, `Ⰿ`) as errors on V2 projects and warnings on partially migrated workspaces.  
1. Checks `.agents/context.json`, `.agents/rules/90-project.md`, and (when `.git` exists at root) `.gitignore` covering `ꘖ/data`.  
<!-- 2026-12-30 "Document unified manual journal topology, coordinate grammar, and journal-read CLI": https://github.com/dmitry-ai/harness/issues/1422 -->  
1. Validates manual journal topology against `paths.json` (`MANUAL_JOURNAL_DIR_NAME = "ꙮM"`): flags forbidden legacy directories (`ꙮ - Manual`, `ꙮ - Legacy`, `🕮/ꙮ - Manual`, `🕮/ꙮ - Legacy`, `🕮/Legacy/ꙮ`) and deprecated or nonexistent `🕮/ꙮ*` references in `.agents/rules/*.md` (errors on V2 projects, warnings on non-V2 workspaces).  
1. Delegates stack-specific V2 layout checks to every active profile's `audit_v2_layout(ctx)` hook (such as `MagentoProfile` verifying `apps`, `owned_modules`, `environments.local.url`, and Apache/Nginx vhosts).  

## Reference Migrated Projects from `BP.md`

Use these migrated projects from `C:/work/research/provision/code/_my/context/BP.md` as empirical layout examples (inspect read-only; never modify them unless explicitly instructed):  
- Direct Magento 2 workspace: `C:/work/m` (`Ⰿ/≻/♕/⛯/𝐖/2/latest/⛯`, prefix `ML`, `mage2pro` vendor ecosystem).  
- Dated Magento 2 client workspaces: `C:/work/clients/nationalglasspartitions.co.uk` (`Ⰿ/≻/♕/⛯/𝐖/nationalglasspartitions.co.uk/2026-05-01/⛯` plus server repo `Ⰿ/≻/♕/⛯/𝐒/Nexcess/19432193`, prefix `NGP`), `C:/work/clients/smokeday.com` (`Ⰿ/≻/♕/⛯/𝐖/smokeday.com/2026-10-26/⛯`), and `C:/work/clients/innomuebles.com` (`Ⰿ/≻/♕/⛯/𝐖/innomuebles.com/2025-09-03/⛯`).  
- Multi-server fleet workspace: `C:/work/p/df-servers` (`Ⰿ/≻/♕/⛯/𝐒/5.9.188.84`, prefix `𝐒`).  
- Standalone software V2 workspaces: `C:/work/research/provision/code/AI/harness` (`Ⰿ/≻/♕/⛯`), `C:/work/git/dmitrii-fediuk/code/vm` (`Ⰿ/≻/♕/⛯`), `C:/work/research/provision/code/AI/products/Google/Antigravity/Addons` (`Ⰿ/≻/♕/⛯`), `C:/work/research/provision/code/Software/IntelliJ IDEA` (`Ⰿ/≻/♕/⛯/𝐏/⛯`), and `C:/work/research/provision/code/Software/Google/Chrome` (`Ⰿ/≻/♕/⛯/𝐄`).  
- Root provision workspace: `C:/work/research/provision/code` (prefix `P.H` across Harness instances).  
