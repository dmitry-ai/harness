---
name: df--Ꙩ
description: "Canonical V2 (Ꙩ) project layout, multi-instance IntelliJ IDEA workspace generation/auditing/renaming, commercial Magento 2 standards, and BaseProfile extensibility; use for /df--Ꙩ and when migrating, configuring, auditing, or renaming Ꙩ projects."
---
<!-- 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029 -->  
# V2 (`Ꙩ`) Project Layout and Multi-Instance IntelliJ IDEA Standard

This skill is the canonical operational reference for migrating projects to the `Ꙩ` (`V2`) filesystem standard, configuring `12`-window IntelliJ IDEA workspaces via `harness.py idea-*`, enforcing commercial Magento 2 quality standards, and extending `Df.Harness.Idea` with new stack profiles.  
Its executable engine lives in `scripts/Df/Harness/Idea/` (`IdeaCli`, `WorkspaceGenerator`, `WorkspaceAuditor`, `ProjectDetector`, `V2LayoutAuditor`, `JvmMacroVerifier`, `ProfileRegistry`, and `Profile/*`).  

## Modular Reference Map

1. [V2 (`Ꙩ`) Filesystem Layout](references/layout-v2.md): canonical directory topology (`Ⰿ/{≻,≺}/♕/⛯/{𝐖,𝐒}`, `ꘖ/`, `ꙮ/{≻,≺}`, `🕮/`, `.agents/`, `.gitignore`), `V2LayoutAuditor`, and reference migrated projects from `BP.md`.  
1. [Multi-Instance IntelliJ IDEA Standard](references/intellij-idea.md): `12`-instance architecture, `.idea/.properties`, `_.iml`, all `31` canonical `<excludePattern>` rules, `<No SDK>` `misc.xml`, §4 `.idea/.name` naming convention, §5–§6 prefix protocol, `overrideFileTypes.xml`, and live JVM verification.  
1. [Magento 2 Commercial Profile](references/profiles/magento.md): flagship commercial Magento standard covering direct and dated layouts, `df.m`, `Magento.iml`, `df.tips/t/2412`, `php.xml`, `jsonSchemas.xml`, `--1`-only `PhpDebugGeneral`, `PhpServers`, Apache/Nginx vhost alignment, and `apps/magento` integration.  
1. [Generic and Server Profiles](references/profiles/generic.md): `GenericProfile` (`df.c`) for standalone software repositories and `ServerProfile` (`df.s`, `df.s.<host>`, `flattenModules="true"`, `vcs.xml`) for server fleets.  
1. [Profile Extension Contract](references/profile-contract.md): `BaseProfile` and `ProfileRegistry` open-closed contract for adding `Discourse`, `Shopify`, and future technology stacks without editing core engine modules.  

## Automated CLI Entry Points

Execute all `Ꙩ` IntelliJ IDEA inspection, generation, renaming, and verification tasks through the shared `harness.py` CLI (`scripts/Df/Harness/Idea/IdeaCli.py`):  
- Detect active profiles, macros, module specs, existing instances, and any existing `.idea/.name` prefix:  
  `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" idea-detect <project> [--profile <id>] [--format json|text]`  
- Audit `Ꙩ` layout, `.idea/.properties`, `_.iml` content/excludes, all `31` `<excludePattern>` entries, `<No SDK>`, `df.idea`, `workspace.xml` uniqueness, profile invariants, titles, and optional live JVM macro expansion:  
  `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" idea-audit <project> [--profile <id>] [--jvm-check] [--strict-names] [--format json|text]`  
- Preview, generate/update, or rename `.idea/.name` display titles across all `12` instances:  
  `python "C:/work/research/provision/code/AI/harness/Ⰿ/≻/♕/⛯/scripts/harness.py" idea-apply <project> [--instances 12] [--title-prefix <PREFIX> | --auto-title-prefix] [--rename-only] [--name-prefix <slug>] [--profile <id>] [--icon <path>] [--dry-run] [--jvm-check] [--format json|text]`  

## Standard Workflow for Migrating or Configuring a `Ꙩ` Project

1. Inspect the workspace and verify the `Ꙩ` directory topology per [layout-v2.md](references/layout-v2.md) (`ꘖ/paths.json` with `fs_version: 2` and `journal_version: 3`, `ꙮ/{≻,≺}`, `🕮/`, `Ⰿ/{≻,≺}/♕/⛯/`, `.agents/context.json`, `.agents/rules/90-project.md`, and `.gitignore`).  
1. Run `harness.py idea-detect <project> --format json` to confirm detected profiles (`magento`, `server`, `generic`), macros (`df.m`, `df.s`, `df.c`), existing `<slug>--<N>` instances, and whether a standardized title prefix already exists.  
1. Resolve the mandatory display-name prefix for `.idea/.name` (`§5`–`§6`):  
   - Use the exact short prefix supplied by the user (for example `NGP`, `ML`, `𝐒`, `P.H`).  
   - If the user did not supply a prefix and did not authorize autonomous execution, stop and ask the user via `ask_question` before running `idea-apply`.  
   - Only when the user explicitly instructed autonomous execution without questions, pass `--auto-title-prefix` so `IdeaModels.derive_auto_prefix` derives a concise prefix deterministically.  
1. Preview planned file writes without touching disk using `harness.py idea-apply <project> --title-prefix <PREFIX> --dry-run --format json` (or add `--rename-only` when updating only `.idea/.name` on an existing multi-instance workspace).  
1. Verify whether `idea64.exe` is open before modifying `.idea/` XML files; never kill or force-close IntelliJ IDEA windows, and report the warning if `idea64.exe` is running so the user can reopen affected windows after writes complete.  
1. Execute `harness.py idea-apply <project> --title-prefix <PREFIX> [--rename-only] [--jvm-check] --format json` to write files and run post-apply verification.  
1. Run `harness.py idea-audit <project> --jvm-check --strict-names --format json` and confirm `"valid": true`, `"errors": []`, and `"jvm": {"verified": true}` whenever IntelliJ IDEA (`jps-model.jar`) and `df-idea.jar` are installed on the machine.  
1. For commercial Magento 2 projects, also complete the Magento verification checklist in [profiles/magento.md](references/profiles/magento.md) (including Apache/Nginx vhost syntax checks, `apps/magento/config.json`, `environments.json`, and `df.tips/t/2412` compliance).  

## Non-Negotiable Quality Invariants

- Never mutate unrelated client or personal workspaces during a migration or audit; run read-only `idea-audit` on reference workspaces only.  
- Never duplicate code trees with raw `../../Ⰿ/` paths inside `.iml` files; bind every external root through `.idea/.properties` macros verified by `df.idea`.  
- Never write `$MODULE_DIR$/..` in `.idea/_.iml`; IntelliJ IDEA's `PathMacroUtil.getModuleDir` already resolves `.idea/_.iml` to the project root.  
- Never leave `project-jdk-name`, `project-jdk-type`, or `default="true"` in `misc.xml`; every `Ꙩ` instance uses `<No SDK>`.  
- Never omit any of the `31` canonical `<excludePattern>` rules from `.idea/_.iml` or module `.iml` files.  
- In Magento 2 workspaces, never enable Composer settings synchronization (`synchronizationState="DONT_SYNCHRONIZE"`, `updatePackages="false"`), never emit `PhpIncludePathManager` or `<include_path>` (`df.tips/t/2412`), and never enable `PhpDebugGeneral` `listening_started="true"` outside instance `--1`.  
