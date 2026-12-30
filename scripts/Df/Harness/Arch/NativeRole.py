# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-12-12 "Generate OpenCode native profile agents and global hook runner installation": https://github.com/dmitry-ai/harness/issues/693
import re
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class NativeRole:
	__SAFE_NAME_RE = re.compile(r'^[A-Za-z0-9_-]+$')
	# @used-by :func:`Df.Harness.lib.native_ag_plan._populate_ag_shared_outputs()`
	# @used-by :func:`agent_tools.arch.native_role.populate_antigravity_roles()`
	# @used-by tests/161–180/171.py::T171::t1
	# @used-by tests/41–60/58.py::T58::t6
	# @used-by tests/41–60/58.py::T58::t9
	def populate_antigravity(self, outputs: dict, primary: Path, canon: Path, ag_cfg: dict) -> None:
		ag_roles = ag_cfg.get('roles') or {}
		if 'AF' in ag_roles:
			# 2026-12-28
			# "Inject on-demand rule catalog into Antigravity af-worker manifest in NativeRole":
			# https://github.com/dmitry-ai/harness/issues/1160
			from Df.Harness.Gate.RulesManifest import RulesManifest
			model_line = NativeRole.__antigravity_model_line(ag_cfg, ag_roles['AF'])
			worker_p = (canon / 'agents/worker.md').as_posix()
			af_body = f'---\nname: af-worker\ndescription: "Extracts and verifies Upwork evidence for an assigned question."\n{model_line}subagent: true\nmainAgent: false\n---\nRead the shared worker protocol: {worker_p}  \nEnvironment: Antigravity.  \nFollow the platform protocol and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  \nUse `harness.py extract` and `harness.py evidence-query` on saved captures instead of reading raw HTML/JSON bodies into context, write structured findings to the assigned output path (default `\ua616/KB/Evidence/<question>-extract.json`), and return only that file path plus a compact summary of verified facts, quotes, and gaps.  \n<!-- https://github.com/dmitry-ai/harness/issues/217 -->  \n'
			outputs[primary / 'agents/af-worker.md'] = NativeRole.__inject_role_catalog('AF', af_body, RulesManifest.render_on_demand_catalog(primary, canon), canon)
		if 'ARCH' in ag_roles:
			model_line = NativeRole.__antigravity_model_line(ag_cfg, ag_roles['ARCH'])
			proto_p = (canon / 'agents/arch-protocol.md').as_posix()
			# 2026-12-05 "Declare Antigravity arch-auditor tools frontmatter and validate in DoctorAuditor": https://github.com/dmitry-ai/harness/issues/541
			# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
			# 2026-12-27
			# "Mandate git --no-optional-locks in read-only architecture subagent protocols and manifests":
			# https://github.com/dmitry-ai/harness/issues/1072
			outputs[primary / 'agents/arch-auditor.md'] = f'---\nname: arch-auditor\ndescription: "Audits software design patterns and architecture specifications as an independent read-only falsifier."\n{model_line}tools: [read_file, run_command, manage_task]\nexcludeDefaultComponents: true\nsubagent: true\nmainAgent: false\n---\nRead the shared architecture auditor protocol: {proto_p}  \nEnvironment: Antigravity.  \nFollow the platform protocol and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  \nLoad the frozen package exclusively via `harness.py arch-review-input`, check for missing patterns, pattern-washing, and overengineering without modifying files (passing `--no-optional-locks` to every `git` command per `EXEC-5`), and return one compact bare JSON verdict directly in your final response (no Markdown code fence, no surrounding prose) without calling `send_message`.  \n<!-- https://github.com/dmitry-ai/harness/issues/361 -->  \n'
		# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
		if 'STRATEGIST' in ag_roles:
			model_line = NativeRole.__antigravity_model_line(ag_cfg, ag_roles['STRATEGIST'])
			proto_p = (canon / 'agents/arch-strategist-protocol.md').as_posix()
			# 2026-12-27
			# "Mandate git --no-optional-locks in read-only architecture subagent protocols and manifests":
			# https://github.com/dmitry-ai/harness/issues/1072
			outputs[primary / 'agents/arch-strategist.md'] = f'---\nname: arch-strategist\ndescription: "Performs sterile read-only strategic architectural pivot arbitration and produces a bare JSON StrategicPivotReport."\n{model_line}tools: [read_file, run_command, manage_task]\nexcludeDefaultComponents: true\nsubagent: true\nmainAgent: false\n---\nRead the shared architecture strategist protocol: {proto_p}  \nEnvironment: Antigravity.  \nFollow the platform protocol and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  \nLoad the sterile pivot package exclusively via `harness.py arch-pivot-input`, synthesize orthogonal strategies without modifying files (passing `--no-optional-locks` to every `git` command per `EXEC-5`), and return one compact bare JSON StrategicPivotReport directly in your final response (no Markdown code fence, no surrounding prose) without calling `send_message`.  \n<!-- https://github.com/dmitry-ai/harness/issues/823 -->  \n'
		# 2026-12-30
		# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
		# https://github.com/dmitry-ai/harness/issues/1350
		NativeRole.__populate_ag_isolated(outputs, primary, canon, ag_cfg)
	# 2026-12-30
	# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
	# https://github.com/dmitry-ai/harness/issues/1350
	# @used-by :meth:`NativeRole.__populate_ag_isolated()`
	@staticmethod
	def __ag_isolated_role(role: str, ag_cfg: dict, canon: Path) -> tuple[str, str] | None:
		ag_roles = ag_cfg.get('roles') or {}
		rcfg = ag_roles.get(role)
		if role not in ag_roles or (not isinstance(rcfg, dict)):
			r: tuple[str, str] | None = None
		else:
			agent = str(rcfg.get('agent') or '').strip()
			if 'self' == agent:
				r = None
			elif not agent or (not NativeRole.__SAFE_NAME_RE.fullmatch(agent)):
				raise ValueError(f'Antigravity role {role} requires a distinct safe agent filename: {agent!r}')
			else:
				ml = NativeRole.__antigravity_model_line(ag_cfg, rcfg)
				if 'AA' == role:
					desc, tools, proto, tail = ('Independent read-only falsifier reviewer for Upwork analyses, articles, and proposals.', '[read_file, run_command, manage_task]', (canon / 'agents/worker.md').as_posix(), 'Load the assigned package exclusively via `harness.py review-input`, verify claims strictly read-only without modifying files (passing `--no-optional-locks` to every `git` command per `EXEC-5`), and return one compact JSON verdict directly in your final response without calling `send_message`.')
				else:
					desc, tools, proto, tail = ('Read-only analytical research and codebase inspection oracle operating without default coding rules.', '[read_file, run_command, search_web, manage_task]', (canon / 'agents/freestyle-oracle-protocol.md').as_posix(), 'Inspect the workspace strictly read-only without modifying files (passing `--no-optional-locks` to every `git` command per `EXEC-5`), prefer batched Python inspection scripts over serial file reads, and return a concise evidence-backed analytical report directly in your final response without calling `send_message`.')
				r = (agent, f'---\nname: {agent}\ndescription: "{desc}"\n{ml}tools: {tools}\nexcludeDefaultComponents: true\nsubagent: true\nmainAgent: false\n---\nRead the shared role protocol: {proto}  \nEnvironment: Antigravity.  \nFollow the platform protocol and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  \n{tail}  \n<!-- https://github.com/dmitry-ai/harness/issues/1350 -->  \n')
		return r
	# @used-by :meth:`NativeRole.__ag_isolated_role()`
	# @used-by :meth:`NativeRole.populate_antigravity()`
	@staticmethod
	def __antigravity_model_line(ag_cfg: dict, role_cfg: dict) -> str:
		ag_parent = 'parent' == (ag_cfg.get('subagents') or {}).get('selection') or role_cfg.get('selection') in ('parent', 'inherit')
		tier = role_cfg.get('tier')
		return '' if ag_parent or not tier else f'model: {tier}\n'
	# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
	# 2026-12-28
	# "Inject on-demand rule catalog into Antigravity af-worker manifest in NativeRole":
	# https://github.com/dmitry-ai/harness/issues/1160
	# @used-by :meth:`NativeRole.populate_antigravity()`
	# @used-by :meth:`NativeRole.populate_opencode()`
	@staticmethod
	def __inject_role_catalog(role: str, body: str, catalog: list[str], canon: Path) -> str:
		# 2026-12-30
		# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
		# https://github.com/dmitry-ai/harness/issues/1350
		from Df.Harness.lib.native_links import ISOLATED_ROLES
		if role in ISOLATED_ROLES or role not in ('AF', 'BUILDER'):
			r = body
		else:
			app_line = f"When working inside a workspace declaring active apps in \ua616/project.json, read the matching {(canon / 'apps/<app>/rules/*.md').as_posix()} modules before editing app code or running app deploy/sync commands.  "
			block = '\n'.join([*catalog, app_line]) + '\n'
			marker = '\n<!-- '
			idx = body.rfind(marker)
			r = f'{body[:idx + 1]}{block}{body[idx + 1:]}' if 0 <= idx else f'{body}{block}'
		return r
	# 2026-12-12 "Generate OpenCode native profile agents and global hook runner installation": https://github.com/dmitry-ai/harness/issues/693
	# @used-by :meth:`NativeRole.populate_opencode()`
	@staticmethod
	def __opencode_model_line(oc_cfg: dict, role_cfg: dict) -> str:
		inherit = 'parent' == (oc_cfg.get('subagents') or {}).get('selection') or role_cfg.get('selection') in ('parent', 'inherit')
		model = str(role_cfg.get('model') or '').strip()
		effort = str(role_cfg.get('effort') or '').strip()
		spec = f'{model}#{effort}' if model and effort and '#' not in model else model
		return '' if inherit or not spec else f'model: {spec}\n'
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`NativeRole.__opencode_role_body()`
	@staticmethod
	def __opencode_readonly_body(agent: str, desc: str, model_line: str, proto_line: str, plat_doc: str, tail: str, issue_url: str) -> str:
		return f'---\nname: {agent}\ndescription: "{desc}"\nmode: subagent\n{model_line}permissions:\n  - action: edit\n    resource: "*"\n    effect: deny\n  - action: subagent\n    resource: "*"\n    effect: deny\n  - action: shell\n    resource: "*"\n    effect: allow\n  - action: read\n    resource: "*"\n    effect: allow\n---\n{proto_line}  \nEnvironment: OpenCode.  \nFollow the platform protocol ({plat_doc}) and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  \n{tail}  \n<!-- {issue_url} -->  \n'
	# 2026-12-12 "Generate OpenCode native profile agents and global hook runner installation": https://github.com/dmitry-ai/harness/issues/693
	# @used-by :meth:`NativeRole.populate_opencode()`
	@staticmethod
	def __opencode_role_body(role: str, agent: str, model_line: str, canon: Path) -> str:
		plat_doc = (canon / 'platforms/opencode.md').as_posix()
		if 'ARCH' == role:
			# 2026-12-27
			# "Mandate git --no-optional-locks in read-only architecture subagent protocols and manifests":
			# https://github.com/dmitry-ai/harness/issues/1072
			r = NativeRole.__opencode_readonly_body(agent, 'Audits software design patterns and architecture specifications as an independent read-only falsifier.', model_line, f"Read the shared architecture auditor protocol: {(canon / 'agents/arch-protocol.md').as_posix()}", plat_doc, 'Load the frozen package exclusively via `harness.py arch-review-input <project> --package <package> --reviewer "$env:OPENCODE_SESSION_ID"`, inspect files strictly read-only without modifying files (passing `--no-optional-locks` to every `git` command per `EXEC-5`), and return one compact bare JSON verdict directly in your final response (no Markdown code fence, no surrounding prose).', 'https://github.com/dmitry-ai/harness/issues/693')
		elif 'AF' == role:
			worker = (canon / 'agents/worker.md').as_posix()
			r = f'---\nname: {agent}\ndescription: "Extracts and verifies Upwork evidence for an assigned question."\nmode: subagent\n{model_line}permissions:\n  - action: subagent\n    resource: "*"\n    effect: deny\n---\nRead the shared worker protocol: {worker}  \nEnvironment: OpenCode.  \nFollow the platform protocol ({plat_doc}) and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  \nUse `harness.py extract` and `harness.py evidence-query` on saved captures instead of reading raw HTML/JSON bodies into context, write structured findings to the assigned output path (default `\ua616/KB/Evidence/<question>-extract.json`), and return only that file path plus a compact summary of verified facts, quotes, and gaps.  \n<!-- https://github.com/dmitry-ai/harness/issues/693 -->  \n'
		# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
		elif 'BUILDER' == role:
			worker = (canon / 'agents/worker.md').as_posix()
			r = f'---\nname: {agent}\ndescription: "Implements scoped code and tests inside an assigned isolated linked worktree without nested subagents."\nmode: subagent\n{model_line}permissions:\n  - action: edit\n    resource: "*"\n    effect: allow\n  - action: shell\n    resource: "*"\n    effect: allow\n  - action: read\n    resource: "*"\n    effect: allow\n  - action: subagent\n    resource: "*"\n    effect: deny\n---\nRead the shared worker protocol: {worker}  \nEnvironment: OpenCode.  \nFollow the platform protocol ({plat_doc}) and runtime.json; edit only files inside the assigned isolated linked worktree, run targeted Red-First TDD verification without spawning nested subagents, and return a concise summary of modified paths and test outcomes.  \n<!-- https://github.com/dmitry-ai/harness/issues/820 -->  \n'
		# 2026-12-30
		# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
		# https://github.com/dmitry-ai/harness/issues/1350
		elif 'ORACLE' == role:
			r = NativeRole.__opencode_readonly_body(agent, 'Read-only analytical research and codebase inspection oracle operating without default coding rules.', model_line, f"Read the shared freestyle oracle protocol: {(canon / 'agents/freestyle-oracle-protocol.md').as_posix()}", plat_doc, 'Inspect the workspace strictly read-only without modifying files (passing `--no-optional-locks` to every `git` command per `EXEC-5`), prefer batched Python inspection scripts over serial file reads, and return a concise evidence-backed analytical report directly in your final response.', 'https://github.com/dmitry-ai/harness/issues/1350')
		# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
		elif 'STRATEGIST' == role:
			# 2026-12-27
			# "Mandate git --no-optional-locks in read-only architecture subagent protocols and manifests":
			# https://github.com/dmitry-ai/harness/issues/1072
			r = NativeRole.__opencode_readonly_body(agent, 'Performs sterile read-only strategic architectural pivot arbitration and produces a bare JSON StrategicPivotReport.', model_line, f"Read the shared architecture strategist protocol: {(canon / 'agents/arch-strategist-protocol.md').as_posix()}", plat_doc, 'Load the sterile pivot package exclusively via `harness.py arch-pivot-input <project> --package <package> --reviewer "$env:OPENCODE_SESSION_ID"`, inspect files strictly read-only without modifying files (passing `--no-optional-locks` to every `git` command per `EXEC-5`), and return one compact bare JSON StrategicPivotReport directly in your final response (no Markdown code fence, no surrounding prose).', 'https://github.com/dmitry-ai/harness/issues/823')
		else:
			# 2026-12-30
			# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
			# https://github.com/dmitry-ai/harness/issues/1350
			r = NativeRole.__opencode_readonly_body(agent, 'Independent falsifier reviewer for Upwork analyses, articles, and proposals.', model_line, f"Read the shared worker protocol: {(canon / 'agents/worker.md').as_posix()}", plat_doc, 'Load the assigned package via `harness.py review-input <project> --package <package> --platform opencode`, verify every claim against primary saved evidence strictly read-only without modifying files (passing `--no-optional-locks` to every `git` command per `EXEC-5`), and return the `schema_version: 2` JSON verdict directly in your final response without duplicating it via intermediate messages.', 'https://github.com/dmitry-ai/harness/issues/693')
		return r
	# 2026-12-30
	# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
	# https://github.com/dmitry-ai/harness/issues/1350
	# @used-by :meth:`NativeRole.populate_antigravity()`
	@staticmethod
	def __populate_ag_isolated(outputs: dict, primary: Path, canon: Path, ag_cfg: dict) -> None:
		agents_dir = primary / 'agents'
		seen = {p.name.lower() for p in outputs if p.parent == agents_dir}
		for role in ('AA', 'ORACLE'):
			if (entry := NativeRole.__ag_isolated_role(role, ag_cfg, canon)):
				fname = f'{entry[0]}.md'
				if fname.lower() in seen:
					raise ValueError(f'Antigravity role {role} collides with existing agent filename: {entry[0]!r}')
				seen.add(fname.lower())
				outputs[agents_dir / fname] = entry[1]
	# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# 2026-12-23 "Retire policy-verifier role manifests and pre-tool filters": https://github.com/dmitry-ai/harness/issues/857
	# @used-by :func:`Df.Harness.lib.native_ag_plan._populate_codex_shared_outputs()`
	# @used-by :func:`agent_tools.arch.native_role.codex_role_protocol_path()`
	@staticmethod
	def codex_protocol_path(canon: Path, role: str) -> str:
		# 2026-12-30
		# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
		# https://github.com/dmitry-ai/harness/issues/1350
		rel = {'ARCH': 'agents/arch-protocol.md', 'ORACLE': 'agents/freestyle-oracle-protocol.md', 'STRATEGIST': 'agents/arch-strategist-protocol.md'}.get(role, 'agents/worker.md')
		return (canon / rel).as_posix()
	# 2026-12-12 "Generate OpenCode native profile agents and global hook runner installation": https://github.com/dmitry-ai/harness/issues/693
	# @used-by :func:`Df.Harness.lib.native_opencode_plan.dfh_populate_opencode_shared_outputs()`
	# @used-by tests/161–180/171.py::T171::t2
	# @used-by tests/41–60/58.py::T58::t3
	# @used-by tests/41–60/58.py::T58::t6
	@classmethod
	def populate_opencode(cls, outputs: dict, primary: Path, canon: Path, oc_cfg: dict) -> None:
		# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
		from Df.Harness.Gate.RulesManifest import RulesManifest
		catalog = RulesManifest.render_on_demand_catalog(primary, canon)
		oc_roles = oc_cfg.get('roles') or {}
		seen: set[str] = set()
		# 2026-12-22 "Implement cross-platform code-worker role and quota-gated flat orchestration": https://github.com/dmitry-ai/harness/issues/820
		# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
		# 2026-12-23 "Retire policy-verifier role manifests and pre-tool filters": https://github.com/dmitry-ai/harness/issues/857
		# 2026-12-30
		# "Project isolated read-only ORACLE and upwork-aa manifests across platforms":
		# https://github.com/dmitry-ai/harness/issues/1350
		for role in ('AA', 'AF', 'ARCH', 'BUILDER', 'ORACLE', 'STRATEGIST'):
			if role not in oc_roles:
				continue
			rcfg = oc_roles[role]
			agent = str(rcfg.get('agent') or '').strip()
			if not agent or (not cls.__SAFE_NAME_RE.fullmatch(agent)) or agent.lower() in seen:
				raise ValueError(f'OpenCode role {role} requires a distinct safe agent filename: {agent!r}')
			seen.add(agent.lower())
			model_line = cls.__opencode_model_line(oc_cfg, rcfg)
			# 2026-12-27 "Align cross-platform model_decision and app rule projections": https://github.com/dmitry-ai/harness/issues/1023
			# 2026-12-28
			# "Inject on-demand rule catalog into Antigravity af-worker manifest in NativeRole":
			# https://github.com/dmitry-ai/harness/issues/1160
			outputs[primary / f'platforms/opencode/agents/{agent}.md'] = cls.__inject_role_catalog(role, cls.__opencode_role_body(role, agent, model_line, canon), catalog, canon)
