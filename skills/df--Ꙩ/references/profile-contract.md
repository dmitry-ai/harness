<!-- 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029 -->  
# Profile Extension Contract (`BaseProfile` and `ProfileRegistry`)

`Df.Harness.Idea` follows an open-closed `Strategy` + `Registry` architecture so upcoming commercial and personal stacks — including `Discourse`, `Shopify`, WordPress, and custom services — plug in cleanly without editing `WorkspaceGenerator`, `WorkspaceAuditor`, `V2LayoutAuditor`, `InstanceXmlBuilder`, or `WorkspaceXmlBuilder`.  

## Implementing a New `BaseProfile` Subclass

Create a single-class module `scripts/Df/Harness/Idea/Profile/<Stack>Profile.py` subclassing `BaseProfile` (`scripts/Df/Harness/Idea/Profile/BaseProfile.py`) and set its class attributes:  
- `profile_id`: unique lowercase slug (for example `'discourse'`, `'shopify'`).  
- `display_name`: concise human-readable stack label.  
- `doc_ref`: relative documentation path under `skills/df--Ꙩ/references/` (for example `'profiles/discourse.md'`).  
- `priority`: deterministic integer ordering (`MagentoProfile = 20`, `ServerProfile = 50`, `GenericProfile = 100`; lower runs first and takes precedence for `slot1_suffix`).  
- `slot1_suffix`: Slot 1 title suffix after `<PREFIX>` (defaults to `'⛯'`; Magento overrides with `'⛯ 𝐌'`).  

Override only the lifecycle hooks needed by the new stack:  
1. `detect(self, ctx: ProjectContext) -> bool` (mandatory `@abstractmethod`): return `True` when canonical markers for the stack exist in `ctx`.  
1. `macros(self, ctx: ProjectContext) -> dict[str, str]`: return `.idea/.properties` entries (for example `df.d` for Discourse or `df.sh` for Shopify).  
1. `root_excludes(self, ctx: ProjectContext) -> list[str]`: return project-relative paths to exclude from `.idea/_.iml`.  
1. `module_specs(self, ctx: ProjectContext) -> list[dict[str, Any]]`: return module definitions (`name`, `macro`, `excludes`, `sources`) rendered by `InstanceXmlBuilder.render_module_iml` with all `31` canonical `<excludePattern>` rules automatically applied.  
1. `vcs_roots(self, ctx: ProjectContext) -> list[str]`: return `$macro$` VCS directory roots for `.idea/vcs.xml`.  
1. `instance_files(self, ctx: ProjectContext, index: int, macros: dict[str, str]) -> dict[str, str]`: return extra instance-relative XML or config files (such as Ruby/Node/Liquid IDE descriptors).  
1. `customize_workspace(self, ctx: ProjectContext, root_el: ET.Element, index: int) -> None`: mutate per-instance `workspace.xml` components cleanly while preserving unrelated user UI state.  
1. `audit_v2_layout(self, ctx: ProjectContext) -> tuple[list[str], list[str]]`: return `(errors, warnings)` invoked by `V2LayoutAuditor.audit`.  
1. `audit_project(self, ctx: ProjectContext, macros: dict[str, str]) -> tuple[list[str], list[str]]`: return project-wide macro and topology diagnostics invoked by `WorkspaceAuditor`.  
1. `audit_instance(self, ctx: ProjectContext, inst_dir: Path, index: int, macros: dict[str, str]) -> tuple[list[str], list[str]]`: return per-instance XML and runtime diagnostics invoked by `WorkspaceAuditor`.  

## Registration and Documentation Checklist

1. Register the new profile inside `ProfileRegistry.default()` (`scripts/Df/Harness/Idea/ProfileRegistry.py`) so `ProjectDetector`, `WorkspaceGenerator`, and `WorkspaceAuditor` discover it automatically.  
1. Add its stack reference document at `skills/df--Ꙩ/references/profiles/<stack>.md` and link it from [SKILL.md](../SKILL.md).  
1. Add fast hermetic `unittest` coverage (`<= 0.100s` per test, zero subprocesses) proving `detect`, `macros`, `module_specs`, `root_excludes`, `audit_v2_layout`, `audit_project`, and `audit_instance` round-trips.  
