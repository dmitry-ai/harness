# 2026-11-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
# 2026-11-27 "Reorganize Harness scripts into single-class Mage2Pro modules": https://github.com/dmitry-ai/harness/issues/338
class NativeRole:
	# @used-by :meth:`NativeRole.populate_antigravity()`
	@staticmethod
	def __antigravity_model_line(ag_cfg: dict, role_cfg: dict) -> str:
		ag_parent = 'parent' == (ag_cfg.get('subagents') or {}).get('selection') or role_cfg.get('selection') in ('parent', 'inherit')
		tier = role_cfg.get('tier')
		return '' if ag_parent or not tier else f'model: {tier}\n'
	# @used-by :func:`agent_tools.arch.native_role.codex_role_protocol_path()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_native_role_generates_antigravity_and_codex_paths()`
	@staticmethod
	def codex_protocol_path(canon: Path, role: str) -> str:
		rel = 'agents/arch-protocol.md' if 'ARCH' == role else 'agents/worker.md'
		return (canon / rel).as_posix()
	# @used-by :func:`agent_tools.arch.native_role.populate_antigravity_roles()`
	# @used-by :meth:`test_arch_auditor_tools.ArchAuditorToolsTests.test_native_role_and_canonical_arch_auditor_declare_shell_tools_and_bare_json()`
	# @used-by :meth:`test_df_harness_s11_wave2e_arch.DfHarnessArchWave2eTests.test_native_role_generates_antigravity_and_codex_paths()`
	def populate_antigravity(self, outputs: dict, primary: Path, canon: Path, ag_cfg: dict) -> None:
		ag_roles = ag_cfg.get('roles') or {}
		if 'AF' in ag_roles:
			model_line = NativeRole.__antigravity_model_line(ag_cfg, ag_roles['AF'])
			worker_p = (canon / 'agents/worker.md').as_posix()
			outputs[primary / 'agents/af-worker.md'] = f'---\nname: af-worker\ndescription: "Extracts and verifies Upwork evidence for an assigned question."\n{model_line}subagent: true\nmainAgent: false\n---\nRead the shared worker protocol: {worker_p}  \nEnvironment: Antigravity.  \nFollow the platform protocol and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  \nUse `harness.py extract` and `harness.py evidence-query` on saved captures instead of reading raw HTML/JSON bodies into context, write structured findings to the assigned output path (default `\ua616/KB/Evidence/<question>-extract.json`), and return only that file path plus a compact summary of verified facts, quotes, and gaps.  \n<!-- https://github.com/dmitry-ai/harness/issues/217 -->  \n'
		if 'ARCH' in ag_roles:
			model_line = NativeRole.__antigravity_model_line(ag_cfg, ag_roles['ARCH'])
			proto_p = (canon / 'agents/arch-protocol.md').as_posix()
			# 2026-12-05 "Declare Antigravity arch-auditor tools frontmatter and validate in DoctorAuditor": https://github.com/dmitry-ai/harness/issues/541
			outputs[primary / 'agents/arch-auditor.md'] = f'---\nname: arch-auditor\ndescription: "Audits software design patterns and architecture specifications as an independent read-only falsifier."\n{model_line}tools: [read_file, run_command, manage_task]\nsubagent: true\nmainAgent: false\n---\nRead the shared architecture auditor protocol: {proto_p}  \nEnvironment: Antigravity.  \nFollow the platform protocol and runtime.json; the parent agent selects the model per task complexity, and the requested selection does not prove the actual runtime model.  \nLoad the frozen package exclusively via `harness.py arch-review-input`, check for missing patterns, pattern-washing, and overengineering without modifying files, and return one compact bare JSON verdict directly in your final response (no Markdown code fence, no surrounding prose) without calling `send_message`.  \n<!-- https://github.com/dmitry-ai/harness/issues/361 -->  \n'
