# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from agent_tools.runtime import PRIMARY as PRIMARY_AGENTS_DIR, all_instances, platform_name, platform_settings, role_settings, settings
from copy import deepcopy
from Df.Harness.Upwork.GlobalCustomizationManager import GlobalCustomizationManager
import fnmatch
import hashlib
from pathlib import Path
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class DoctorAuditor:
	# @used-by :func:`agent_tools.upwork_project.doctor()`
	# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_doctor()`
	# @used-by :meth:`test_arch_auditor_tools.ArchAuditorToolsTests.test_doctor_auditor_rejects_missing_or_writable_arch_auditor_tools()`
	# @used-by :meth:`test_arch_auditor_tools.ArchAuditorToolsTests.test_doctor_auditor_validates_read_only_shell_tools_for_arch_auditor()`
	# @used-by :meth:`test_arch_strategist_role_and_envelope.ArchStrategistRoleAndEnvelopeTests.test_02_doctor_auditor_validates_read_only_strategist_on_antigravity_and_opencode()`
	# @used-by :meth:`test_df_harness_s11_wave2a_upwork.DfHarnessS11Wave2aUpworkTests.test_z_upwork_global_custom_and_doctor()`
	# @used-by :meth:`test_opencode_native_profiles.OpenCodeNativeProfilesTests.test_03_doctor_auditor_opencode_validates_v2_read_only_permissions()`
	# @used-by :meth:`test_opencode_native_profiles.OpenCodeNativeProfilesTests.test_04_doctor_auditor_opencode_alias_scoped_bypasses_globs_and_unclosed_fm()`
	# @used-by :meth:`test_policy_verifier_role_and_envelope.PolicyVerifierRoleAndEnvelopeTests.test_02_doctor_auditor_validates_read_only_policy_verifier_on_antigravity_and_opencode()`
	def __init__(self, primary=None, *, git_ignore_path=None, settings_fn=None, platform_settings_fn=None, check_global_fn=None) -> None:
		self.__primary, self.__git_ignore_path = (primary, git_ignore_path)
		self.__settings_fn = settings if None is settings_fn else settings_fn
		self.__platform_settings_fn = platform_settings if None is platform_settings_fn else platform_settings_fn
		self.__check_global_fn = check_global_fn
	# 2026-12-05 "Declare Antigravity arch-auditor tools frontmatter and validate in DoctorAuditor": https://github.com/dmitry-ai/harness/issues/541
	# 2026-12-12 "Generate OpenCode native profile agents and global hook runner installation": https://github.com/dmitry-ai/harness/issues/693
	# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
	# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
	# @used-by :meth:`DoctorAuditor.audit()`
	@staticmethod
	def __check_arch_auditor_role(primary: Path, active: str, roles_cfg: dict, plat_cfg: dict | None=None, doc_cfg: dict | None=None, *, role_key: str='ARCH', default_agent: str='arch-auditor') -> dict:
		from Df.Harness.lib.runtime_instances import dfh_platform_adapter_name
		agent = str((roles_cfg.get(role_key) or {}).get('agent') or default_agent).strip() or default_agent
		checkers = {'antigravity': lambda: DoctorAuditor.__check_ag_arch_auditor(primary, agent=agent, require_exclude_default=role_key in ('POLICY', 'STRATEGIST')), 'opencode': lambda: DoctorAuditor.__check_opencode_arch_auditor(primary, roles_cfg, role_key=role_key, default_agent=default_agent)}
		adapter = dfh_platform_adapter_name(active, plat_cfg, config=doc_cfg or None)
		checker = checkers.get(adapter) if role_key in roles_cfg else None
		return checker() if None is not checker else {'checked': False, 'issues': [], 'tools': [], 'valid': True}
	# @used-by :meth:`DoctorAuditor.__check_arch_auditor_role()`
	@staticmethod
	def __check_ag_arch_auditor(primary: Path, *, agent: str='arch-auditor', require_exclude_default: bool=False) -> dict:
		target = primary / f'agents/{agent}.md'
		issues: list[str] = []
		tools: list[str] = []
		if not target.is_file():
			issues.append(f'Missing Antigravity agents/{agent}.md')
		else:
			raw = target.read_text(encoding='utf-8')
			tools = DoctorAuditor.__parse_frontmatter_tools(raw)
			issues.extend((f'Antigravity {agent}.md frontmatter tools must include {req}' for req in ('read_file', 'run_command') if req not in tools))
			issues.extend((f'Read-only {agent}.md frontmatter tools must not include {bad}' for bad in ('edit_file', 'write_file') if bad in tools))
			parts = raw.split('---', 2)
			fm = parts[1] if 3 == len(parts) and raw.lstrip().startswith('---') else ''
			if require_exclude_default and 'excludeDefaultComponents: true' not in fm:
				issues.append(f'Antigravity {agent}.md frontmatter must declare excludeDefaultComponents: true')
		return {'checked': True, 'issues': issues, 'tools': tools, 'valid': not issues}
	# 2026-12-12 "Generate OpenCode native profile agents and global hook runner installation": https://github.com/dmitry-ai/harness/issues/693
	# @used-by :meth:`DoctorAuditor.__check_arch_auditor_role()`
	@staticmethod
	def __check_opencode_arch_auditor(primary: Path, roles_cfg: dict, *, role_key: str='ARCH', default_agent: str='arch-auditor') -> dict:
		agent = str((roles_cfg.get(role_key) or {}).get('agent') or default_agent).strip() or default_agent
		target = primary / f'platforms/opencode/agents/{agent}.md'
		issues: list[str] = []
		mode, legacy, perms = ('', [], {})
		if not target.is_file():
			issues.append(f'Missing OpenCode platforms/opencode/agents/{agent}.md')
		else:
			closed, mode, legacy, rules = DoctorAuditor.__parse_opencode_frontmatter(target.read_text(encoding='utf-8'))
			perms = DoctorAuditor.__eval_opencode_permissions(rules)
			if not closed:
				issues.append(f'OpenCode {agent}.md frontmatter must be delimited by opening and closing ---')
			if 'subagent' != mode:
				issues.append(f'OpenCode {agent}.md frontmatter mode must be subagent (got {mode!r})')
			issues.extend((f'OpenCode {agent}.md must not use deprecated V1 frontmatter key {key}' for key in legacy))
			issues.extend((f'OpenCode read-only {agent}.md must deny {act}' for act in ('edit', 'subagent') if 'deny' != perms.get(act)))
			issues.extend((f'OpenCode read-only {agent}.md must allow {act}' for act in ('read', 'shell') if 'allow' != perms.get(act)))
		return {'checked': True, 'issues': issues, 'mode': mode, 'permissions': perms, 'valid': not issues}
	# @used-by :meth:`DoctorAuditor.__eval_opencode_permissions()`
	@staticmethod
	def __eval_one_oc_action(act: str, rules: list[dict[str, str]], required: str) -> str:
		broad, leak = ('', False)
		for rule in rules:
			r_act, r_res, r_eff = (str(rule.get('action') or ''), str(rule.get('resource') or ''), str(rule.get('effect') or ''))
			if r_act and fnmatch.fnmatchcase(act, r_act):
				if r_res in ('*', '**'):
					broad, leak = (r_eff, False)
				elif r_eff != required:
					leak = True
		return '' if leak else broad
	# @used-by :meth:`DoctorAuditor.__check_opencode_arch_auditor()`
	@staticmethod
	def __eval_opencode_permissions(rules: list[dict[str, str]]) -> dict[str, str]:
		reqs = (('edit', 'deny'), ('subagent', 'deny'), ('read', 'allow'), ('shell', 'allow'))
		return {act: DoctorAuditor.__eval_one_oc_action(act, rules, req) for act, req in reqs}
	# @used-by :meth:`DoctorAuditor.__parse_oc_fm_line()`
	@staticmethod
	def __parse_oc_fm_top_key(s: str, state: dict, legacy_keys: set[str]) -> None:
		key, val = (s.split(':', 1)[0].strip(), s.split(':', 1)[1].strip().strip('\'"'))
		state['cur'], state['in_perms'] = (None, 'permissions' == key)
		if 'mode' == key:
			state['mode'] = val
		elif key in legacy_keys:
			state['legacy'].append(key)
	# @used-by :meth:`DoctorAuditor.__parse_oc_fm_line()`
	@staticmethod
	def __parse_oc_perm_line(s: str, state: dict) -> None:
		if s.startswith('- '):
			cur: dict[str, str] = {}
			state['cur'] = cur
			state['rules'].append(cur)
			DoctorAuditor.__apply_perm_kv(cur, s[2:].strip())
		elif None is not state['cur'] and ':' in s:
			DoctorAuditor.__apply_perm_kv(state['cur'], s)
	# @used-by :meth:`DoctorAuditor.__parse_opencode_frontmatter()`
	@staticmethod
	def __parse_oc_fm_line(raw: str, state: dict, legacy_keys: set[str]) -> None:
		s = raw.strip()
		if s and (not s.startswith('#')):
			if not raw.startswith((' ', '\t')) and ':' in s:
				DoctorAuditor.__parse_oc_fm_top_key(s, state, legacy_keys)
			elif state['in_perms']:
				DoctorAuditor.__parse_oc_perm_line(s, state)
	# @used-by :meth:`DoctorAuditor.__check_opencode_arch_auditor()`
	@staticmethod
	def __parse_opencode_frontmatter(text: str) -> tuple[bool, str, list[str], list[dict[str, str]]]:
		legacy_keys = {'disable', 'maxSteps', 'permission', 'prompt', 'temperature', 'tools', 'top_p'}
		lines = text.splitlines()
		state: dict = {'closed': False, 'cur': None, 'in_perms': False, 'legacy': [], 'mode': '', 'rules': []}
		if lines and '---' == lines[0].strip():
			for raw in lines[1:]:
				if '---' == raw.strip():
					state['closed'] = True
					break
				DoctorAuditor.__parse_oc_fm_line(raw, state, legacy_keys)
		return (state['closed'], state['mode'], state['legacy'], state['rules'])
	# @used-by :meth:`DoctorAuditor.__parse_oc_perm_line()`
	@staticmethod
	def __apply_perm_kv(cur: dict[str, str], line: str) -> None:
		if ':' in line:
			k, v = line.split(':', 1)
			cur[k.strip()] = v.strip().strip('\'"')
	# 2026-12-05 "Declare Antigravity arch-auditor tools frontmatter and validate in DoctorAuditor": https://github.com/dmitry-ai/harness/issues/541
	# @used-by :meth:`DoctorAuditor.__check_ag_arch_auditor()`
	@staticmethod
	def __parse_frontmatter_tools(text: str) -> list[str]:
		lines = text.splitlines()
		r: list[str] = []
		if lines and '---' == lines[0].strip():
			for line in lines[1:]:
				s = line.strip()
				if '---' == s:
					break
				if s.startswith('tools:'):
					raw = s.split(':', 1)[1].strip().strip('[]')
					r = [tok.strip().strip('\'"') for tok in raw.split(',') if tok.strip().strip('\'"')]
					break
		return r
	# @used-by :meth:`DoctorAuditor.audit()`
	@staticmethod
	def __paths_map(primary: Path, files: list[Path]) -> dict:
		return {'rules': [str(p.resolve()) for p in files], 'reference': str((primary / 'scripts/README-agent-tools.md').resolve()), 'analysis_contract': str((primary / 'scripts/agent_tools/analysis.py').resolve()), 'workflow_reference': str((primary / 'skills/upwork-init/references/workflow.md').resolve()), 'examples': str((primary / 'skills/upwork-init/references').resolve()), 'example_files': [str(p.resolve()) for p in sorted((primary / 'skills/upwork-init/references').glob('*.json'))]}
	# @used-by :meth:`DoctorAuditor.audit()`
	def __resolve_platform_cfg(self, primary: Path) -> tuple[dict, str, dict]:
		cfg_file = primary / 'runtime.json'
		doc_cfg = self.__settings_fn(cfg_file) if cfg_file.is_file() else ({} if primary.resolve() != PRIMARY_AGENTS_DIR.resolve() else self.__settings_fn())
		active = platform_name(config=doc_cfg) if doc_cfg else platform_name()
		plat_cfg = deepcopy(doc_cfg['platforms'][active]) if doc_cfg else self.__platform_settings_fn(active)
		return (doc_cfg, active, plat_cfg)
	# @used-by :meth:`DoctorAuditor.audit()`
	@staticmethod
	def __tool_version(primary: Path) -> str:
		version_files = sorted((p for p in primary.rglob('*') if p.is_file() and (p.suffix in ('.py', '.md', '.json') or p.name in ('.py', '.md')) and ('__pycache__' not in p.parts)))
		return hashlib.sha256(b''.join((p.relative_to(primary).as_posix().encode() + hashlib.sha256(p.read_bytes()).digest() for p in version_files))).hexdigest()
	# @used-by :func:`agent_tools.upwork_project.doctor()`
	# @used-by :meth:`Df.Harness.Upwork.CliRunner.CliRunner.__run_doctor()`
	# @used-by :meth:`test_arch_auditor_tools.ArchAuditorToolsTests.test_doctor_auditor_rejects_missing_or_writable_arch_auditor_tools()`
	# @used-by :meth:`test_arch_auditor_tools.ArchAuditorToolsTests.test_doctor_auditor_validates_read_only_shell_tools_for_arch_auditor()`
	# @used-by :meth:`test_arch_strategist_role_and_envelope.ArchStrategistRoleAndEnvelopeTests.test_02_doctor_auditor_validates_read_only_strategist_on_antigravity_and_opencode()`
	# @used-by :meth:`test_df_harness_s11_wave2a_upwork.DfHarnessS11Wave2aUpworkTests.test_z_upwork_global_custom_and_doctor()`
	# @used-by :meth:`test_opencode_native_profiles.OpenCodeNativeProfilesTests.test_03_doctor_auditor_opencode_validates_v2_read_only_permissions()`
	# @used-by :meth:`test_opencode_native_profiles.OpenCodeNativeProfilesTests.test_04_doctor_auditor_opencode_alias_scoped_bypasses_globs_and_unclosed_fm()`
	# @used-by :meth:`test_policy_verifier_role_and_envelope.PolicyVerifierRoleAndEnvelopeTests.test_02_doctor_auditor_validates_read_only_policy_verifier_on_antigravity_and_opencode()`
	def audit(self) -> dict:
		from agent_tools.operations import COMMANDS
		from agent_tools.path_registry import load_registry, paths_report
		from agent_tools.rules_manifest import resolve_rules_primary, validate_shared_rules_for_doctor
		primary = resolve_rules_primary(self.__primary, PRIMARY_AGENTS_DIR)
		files, sizes, rule_meta = validate_shared_rules_for_doctor(primary)
		doc_cfg, active, plat_cfg = self.__resolve_platform_cfg(primary)
		roles_cfg, env_inv = (plat_cfg.get('roles') or {}, all_instances(config=doc_cfg or None, check_exists=True))
		glob = GlobalCustomizationManager.check_global(primary=primary, git_ignore_path=self.__git_ignore_path) if None is self.__check_global_fn else self.__check_global_fn(primary=primary, git_ignore_path=self.__git_ignore_path)
		p_rep = paths_report(check=True, registry=load_registry((primary / 'paths.json') if (primary / 'paths.json').is_file() else None, primary=primary))
		# 2026-12-05 "Declare Antigravity arch-auditor tools frontmatter and validate in DoctorAuditor": https://github.com/dmitry-ai/harness/issues/541
		# 2026-12-22 "Register cross-platform arch-strategist role and PivotPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/823
		arch_rep = DoctorAuditor.__check_arch_auditor_role(primary, active, roles_cfg, plat_cfg, doc_cfg)
		# 2026-12-23 "Register cross-platform POLICY role and PolicyPromptEnvelopeSpecification": https://github.com/dmitry-ai/harness/issues/848
		pol_rep = DoctorAuditor.__check_arch_auditor_role(primary, active, roles_cfg, plat_cfg, doc_cfg, role_key='POLICY', default_agent='policy-verifier')
		strat_rep = DoctorAuditor.__check_arch_auditor_role(primary, active, roles_cfg, plat_cfg, doc_cfg, role_key='STRATEGIST', default_agent='arch-strategist')
		r = {'tool_version': self.__tool_version(primary), 'rules': len(files), 'rule_bytes': sum(sizes.values()), 'per_file_bytes': sizes, **rule_meta, 'skills': sorted((p.parent.name for p in (primary / 'skills').glob('*/SKILL.md'))), 'resolved_role_defaults': {role: role_settings(active, role) for role in ('AA', 'AF') if role in roles_cfg}, 'subagent_policy': plat_cfg.get('subagents', {'selection': 'configured_roles'}), 'surface': plat_cfg.get('surface'), 'delegation': plat_cfg.get('delegation'), 'actual_session_models_verified': False, 'environments': env_inv['environments'], 'enabled_environments': env_inv['enabled_environments'], 'instances': env_inv['instances'], 'available_handoff_targets': env_inv['available_handoff_targets'], 'paths': self.__paths_map(primary, files), 'workflow_commands': list(COMMANDS), 'internal_knowledge': 'ꘖ/KB', 'context_purpose': 'complete external export for Gemini DeepThink or another external agent', 'global_customizations': glob, 'git_ignore': glob.get('git_ignore'), 'paths_registry': {'file': p_rep['registry_file'], 'valid': p_rep['valid'], 'overlays': len(p_rep['discovered_overlays']), 'issues': p_rep['issues']}, 'arch_auditor': arch_rep, 'arch_strategist': strat_rep, 'policy_verifier': pol_rep, 'valid': glob['valid'] and p_rep['valid'] and arch_rep['valid'] and pol_rep['valid'] and strat_rep['valid']}
		return r
