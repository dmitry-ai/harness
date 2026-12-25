# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from agent_tools.runtime import instance_entry, platform_homes, platform_settings, settings, using
from pathlib import Path
import argparse
import os
import sqlite3
import sys
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
# 2026-12-06 "Implement lazy initialization across Harness hooks and CLI startup": https://github.com/dmitry-ai/harness/issues/556
class CliRunner:
	__BUILTIN_COMMANDS = frozenset({'browser-anchor', 'build-native', 'cleanup', 'cleanup-report', 'configure', 'doctor', 'init', 'inspect', 'install-global', 'instances', 'intake-drain', 'journal-upgrade', 'paths', 'policy-instructions', 'register'})
	# @used-by :func:`agent_tools.upwork_project.run()`
	# @used-by :func:`test_upwork_intake_and_blocked_report_e2e._run_init_with_real_incoming()`
	# @used-by :meth:`CliRunner.main()`
	# @used-by :meth:`test_df_harness_s11_wave2a_upwork.DfHarnessS11Wave2aUpworkTests.test_z_upwork_cli_runner_dispatch_coverage()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_06_cli_facades_and_domain_ops_profile_forwarding()`
	def __init__(self, args, *, doctor_fn=None, configure_fn=None, check_cfg_fn=None, init_fn=None, extract_fn=None, instances_fn=None, register_fn=None, platform_settings_fn=None, incoming_fn=None, commit_capture_fn=None, drain_incoming_fn=None) -> None:
		self.__args = args
		self.__doctor_fn = doctor_fn
		self.__configure_fn = configure_fn
		self.__check_cfg_fn = check_cfg_fn
		self.__init_fn, self.__extract_fn, self.__instances_fn, self.__register_fn = (init_fn, extract_fn, instances_fn, register_fn)
		self.__platform_settings_fn = platform_settings if None is platform_settings_fn else platform_settings_fn
		self.__incoming_fn, self.__commit_capture_fn, self.__drain_incoming_fn = (incoming_fn, commit_capture_fn, drain_incoming_fn)
	# @used-by :meth:`CliRunner.__build_parser()`
	@classmethod
	def __add_all_subparsers(cls, sub, cfg: dict, d_root: Path, platforms_map: dict) -> None:
		from agent_tools.cli_common import add_arg_specs
		from agent_tools.cli_registry import add_registered_parsers
		from agent_tools.operations import add_parsers
		all_profiles = tuple(dict.fromkeys((h for p_name in platforms_map for h in platform_homes(p_name, config=cfg, include_disabled=True))))
		for cmd_name, (help_text, specs) in cls.__subcommand_specs(d_root, all_profiles, platforms_map).items():
			add_arg_specs(sub.add_parser(cmd_name, help=help_text), specs)
		add_registered_parsers(sub)
		add_parsers(sub)
	# @used-by :meth:`CliRunner.__build_parser()`
	@classmethod
	def __add_targeted_subparser(cls, sub, target_cmd: str, cfg: dict, d_root: Path, platforms_map: dict) -> bool:
		from Df.Harness.lib.cli_operation_defs import COMMANDS as OP_COMMANDS, dfh_add_operation_parsers
		from Df.Harness.lib.completion_cli_defs import dfh_add_completion_parser_arguments
		from agent_tools.cli_common import add_arg_specs
		r = False
		if target_cmd in OP_COMMANDS:
			dfh_add_operation_parsers(sub, add_completion_fn=dfh_add_completion_parser_arguments, settings_fn=lambda: cfg, target_cmd=target_cmd)
			r = True
		else:
			all_profiles = tuple(dict.fromkeys((h for p_name in platforms_map for h in platform_homes(p_name, config=cfg, include_disabled=True)))) if 'install-global' == target_cmd else ()
			builtin = cls.__subcommand_specs(d_root, all_profiles, platforms_map)
			if target_cmd in builtin:
				help_text, specs = builtin[target_cmd]
				add_arg_specs(sub.add_parser(target_cmd, help=help_text), specs)
				r = True
			else:
				from agent_tools.cli_registry import add_registered_parsers
				r = bool(add_registered_parsers(sub, target_cmd=target_cmd))
		return r
	# @used-by :meth:`CliRunner.main()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_05_cli_commands_registration_and_protocol_parity()`
	# @used-by :meth:`test_explicit_chrome_profile.ExplicitChromeProfileTests.test_06_browser_anchor_cli_accepts_chrome_profile_flag()`
	# @used-by :meth:`test_multiprofile_harness_installer.MultiProfileHarnessInstallerTests.test_04_browser_anchor_cli_parses_and_forwards_bind_anchor_tab()`
	@classmethod
	def __build_parser(cls, cfg: dict, daily_root: Path | None, description, *, target_cmd: str | None=None) -> argparse.ArgumentParser:
		from agent_tools.cli_common import add_arg_specs
		platforms_map = cfg['platforms']
		codex_profiles = tuple(platform_homes('codex', config=cfg, include_disabled=True)) if 'codex' in platforms_map else ()
		d_root = Path(cfg['workspace_root']).resolve() / cfg['daily_root'] if None is daily_root else daily_root
		parser = argparse.ArgumentParser(description=description)
		sub = parser.add_subparsers(dest='command', required=True)
		if None is target_cmd or (not cls.__add_targeted_subparser(sub, target_cmd, cfg, d_root, platforms_map)):
			cls.__add_all_subparsers(sub, cfg, d_root, platforms_map)
		for child in sub.choices.values():
			add_arg_specs(child, (('--platform', {'choices': tuple(platforms_map)}), ('--codex-profile', {'choices': codex_profiles}), ('--instance', {'help': 'Optional target instance ID from runtime.json'})))
		return parser
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __cmd_init(self) -> dict:
		from Df.Harness.Project.Intake.CaptureCommitter import CaptureCommitter
		from Df.Harness.Upwork.ProjectInitializer import ProjectInitializer
		from agent_tools.cli_common import read_input_json
		from agent_tools.path_registry import store_path
		a = self.__args
		data = self.__load_init_capture(read_input_json, a.from_json)
		site_h = read_input_json(a.site_hypothesis, encoding='utf-8') if a.site_hypothesis else None
		kw = {'date_str': a.date, 'daily_root': a.daily_root, 'extracted_data': data, 'site_hypothesis': site_h, 'register_native': False if a.no_register else None, 'launcher_root': a.launcher_root if getattr(a, 'launcher_root', None) else Path.cwd(), 'conversation_id': getattr(a, 'conversation', None), 'topic': getattr(a, 'topic', None)}
		r = ProjectInitializer(a.url, a.domain, **kw).initialize() if None is self.__init_fn else self.__init_fn(a.url, a.domain, **kw)
		incoming = store_path('incoming_dir') if None is self.__incoming_fn else self.__incoming_fn()
		capture = Path(os.path.abspath(a.from_json)).parent
		if 'source.json' == a.from_json.name and capture.parent == Path(os.path.abspath(incoming)):
			r['intake'] = CaptureCommitter(capture, incoming_root=incoming, daily_root=a.daily_root, apply=True).commit() if None is self.__commit_capture_fn else self.__commit_capture_fn(capture, incoming_root=incoming, daily_root=a.daily_root, apply=True)
		return r
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __cmd_inspect(self) -> dict:
		from Df.Harness.Project.OnceFileWriter import OnceFileWriter
		from Df.Harness.Upwork.JobExtractor import JobExtractor
		from agent_tools.storage import create_bytes
		a = self.__args
		if a.output.exists():
			raise FileExistsError('Capture exists; reuse it with init --from-json')
		a.output.parent.mkdir(parents=True, exist_ok=True)
		port = a.cdp_port or self.__platform_settings_fn().get('browser', {}).get('cdp_port', 9222)
		# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
		kw = {'cdp_port': port, 'tab_id': a.tab_id, 'session_id': getattr(a, 'session_id', None), 'chrome_profile': getattr(a, 'chrome_profile', None), 'profile_directory': getattr(a, 'profile_directory', None), 'browser_context_id': getattr(a, 'browser_context_id', None), 'attachments_dir': a.output.parent / 'attachments'}
		captured = JobExtractor(a.url, **kw).extract() if None is self.__extract_fn else self.__extract_fn(a.url, **kw)
		create_bytes(a.output, OnceFileWriter.json_bytes(captured))
		return {'capture': str(a.output), 'job_id': captured['job_id'], 'coverage': captured['coverage']}
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __cmd_journal_upgrade(self) -> dict:
		from agent_tools.journal import ensure_project_journal_upgraded, upgrade_journal
		from agent_tools.path_registry import project_paths, resolve_project_root
		a = self.__args
		proj_root = resolve_project_root(a.project)
		if getattr(a, 'journal', None):
			j_target = a.journal if a.journal.is_absolute() else (proj_root / a.journal)
			r = upgrade_journal(j_target, project_root=proj_root, dry_run=bool(getattr(a, 'dry_run', False)))
		elif getattr(a, 'dry_run', False):
			pp_u = project_paths(proj_root, exact_root=True)
			r = upgrade_journal(pp_u.journal_dir if pp_u.journal_glob else pp_u.journal_root_dir, project_root=pp_u.root, dry_run=True)
		else:
			r = ensure_project_journal_upgraded(proj_root)
		return r
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __cmd_register(self) -> dict:
		from Df.Harness.Project.Registry import Registry
		a = self.__args
		if not a.project.is_dir():
			raise FileNotFoundError(a.project)
		if a.target:
			r = Registry(a.project, a.domain).register(platform=a.target, single=True) if None is self.__register_fn else self.__register_fn(a.project, a.domain, platform=a.target)
		else:
			r = Registry(a.project, a.domain).register(single=False)
		return r
	# @used-by :meth:`CliRunner.__execute()`
	def __cmd_validate_analysis(self, dump_json) -> int:
		from Df.Harness.Analysis.EvidenceAuditor import EvidenceAuditor
		from Df.Harness.Analysis.Validator import Validator
		from agent_tools.cli_common import read_input_json
		a = self.__args
		value = read_input_json(a.input)
		issues = Validator(value).issues()
		if a.evidence and isinstance(value, dict):
			from agent_tools.operations import analysis_root
			issues.extend(EvidenceAuditor(analysis_root(a.input), value).issues())
		for issue in issues:
			if not issue.get('file'):
				issue['file'] = str(a.input.resolve())
		result: dict = {'valid': not issues, 'issues': issues, 'evidence_checked': a.evidence, 'semantic_truth_verified': False}
		return self.__emit_validation_result(a, value, result, dump_json)
	# @used-by :meth:`CliRunner.__execute()`
	def __dispatch_builtin(self) -> dict:
		a = self.__args
		handlers = {'doctor': self.__run_doctor, 'paths': self.__run_paths, 'journal-upgrade': self.__cmd_journal_upgrade, 'instances': self.__run_instances, 'build-native': self.__run_build_native, 'policy-instructions': self.__run_policy_instructions, 'install-global': self.__run_install_global, 'configure': self.__run_configure, 'register': self.__cmd_register, 'inspect': self.__cmd_inspect, 'browser-anchor': self.__run_browser_anchor, 'init': self.__cmd_init, 'intake-drain': self.__run_intake_drain, 'cleanup': self.__run_cleanup, 'cleanup-report': self.__run_cleanup_report}
		if a.command not in handlers:
			raise ValueError(f'Unknown command: {a.command}')
		return handlers[a.command]()
	# @used-by :meth:`CliRunner.__cmd_validate_analysis()`
	@staticmethod
	def __emit_validation_result(a, value, result: dict, dump_json) -> int:
		if result['issues']:
			if 'json' != a.format:
				print('\n'.join((f"{x['code']} {x.get('claim_id', '')} {x['field']}: {x['message']}" for x in result['issues'])))
			else:
				dump_json(result)
			r = 1
		else:
			if a.render:
				from Df.Harness.Analysis.Publisher import Publisher
				result['publication'] = Publisher(a.input, a.render).publish()
			if a.render and 'conflict' == result['publication']['status']:
				dump_json(result)
				r = 2
			else:
				result['claims'] = sum((len(value[key]) for key in ('identity', 'concerns', 'misconceptions', 'causes', 'methods')))
				dump_json(result)
				r = 0
		return r
	# @used-by :meth:`CliRunner.run()`
	def __execute(self, dump_json, result_exit_code, commands, execute_fn) -> int:
		a = self.__args
		if a.command in commands:
			result = execute_fn(a)
			dump_json(result)
			r = result_exit_code(result, extra_failures=(False is result.get('content_available_for_all'), bool(result.get('error')), bool(result.get('extraction_error')), True is result.get('browser_check_required'), 'conflict' == (result.get('publication') or {}).get('status')))
		elif 'validate-analysis' == a.command:
			r = self.__cmd_validate_analysis(dump_json)
		elif a.command in self.__BUILTIN_COMMANDS:
			result = self.__dispatch_builtin()
			dump_json(result)
			r = result_exit_code(result, extra_failures=(False is (result.get('registration') or {}).get('complete'), 'retained' == (result.get('intake') or {}).get('status')))
		else:
			from agent_tools.cli_registry import dispatch_registered
			reg_hit, reg_rc = dispatch_registered(a, dump_json, result_exit_code)
			if not reg_hit:
				raise ValueError(f'Unknown command: {a.command}')
			r = reg_rc
		return r
	# @used-by :meth:`CliRunner.__cmd_init()`
	@staticmethod
	def __load_init_capture(read_input_json, from_json: Path) -> dict:
		data = read_input_json(from_json)
		if not isinstance(data, dict):
			raise ValueError('Capture must be a JSON object')
		for asset in data.get('saved_attachments') or []:
			if not Path(asset['path']).resolve().is_relative_to(from_json.parent.resolve()):
				raise ValueError('Attachment must belong to the capture directory')
		return data
	# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
	# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_browser_anchor(self) -> dict:
		from agent_tools.text_browser import browser_anchor_status
		return browser_anchor_status(session_id=self.__args.session_id, chrome_profile=getattr(self.__args, 'chrome_profile', None), init_sentinel_tab=self.__args.init_sentinel_tab, bind_anchor_tab=getattr(self.__args, 'bind_anchor_tab', None))
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_build_native(self) -> dict:
		from agent_tools.configuration import build_native
		return build_native(self.__args.root, check=self.__args.check)
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_cleanup(self) -> dict:
		from agent_tools.cleanup import cleanup_projects
		return cleanup_projects(apply=self.__args.apply, daily_root=self.__args.daily_root)
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_cleanup_report(self) -> dict:
		from agent_tools.cleanup_audit import run_cleanup_report_cli
		return run_cleanup_report_cli(self.__args)
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_configure(self) -> dict:
		a = self.__args
		if a.check:
			if None is self.__check_cfg_fn:
				from Df.Harness.Upwork.ConfigurationChecker import ConfigurationChecker
				r = ConfigurationChecker(a.project).check()
			else:
				r = self.__check_cfg_fn(a.project)
		elif None is self.__configure_fn:
			from Df.Harness.Upwork.ProjectConfigurator import ProjectConfigurator
			r = {'configuration': str(ProjectConfigurator(a.project).configure())}
		else:
			r = {'configuration': str(self.__configure_fn(a.project))}
		return r
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_doctor(self) -> dict:
		if None is not self.__doctor_fn:
			r = self.__doctor_fn()
		else:
			from Df.Harness.Upwork.DoctorAuditor import DoctorAuditor
			r = DoctorAuditor().audit()
		return r
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_install_global(self) -> dict:
		from agent_tools.native_profiles import install_native_profiles
		from agent_tools.runtime import settings
		# 2026-12-10 "Open authenticated tabs from a verified Default tab without M-2A": https://github.com/dmitry-ai/harness/issues/669
		from Df.Harness.Text.Browser.AnchorExtensionJunction import AnchorExtensionJunction
		r = install_native_profiles(self.__args.target_profile, check=self.__args.check)
		cfg = settings()
		junction = AnchorExtensionJunction.from_config(cfg)
		# 2026-12-14 "Relocate Chrome extensions to dmitrii-fediuk/Chrome and retire AI/harness/code junctions": https://github.com/dmitry-ai/harness/issues/739
		if None is not junction:
			r['browser_extension_junction'] = junction.ensure(check=bool(self.__args.check))
		return r
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_instances(self) -> dict:
		from Df.Harness.Upwork.InstancesReporter import InstancesReporter
		a = self.__args
		kw = {'platform': a.platform, 'instance': getattr(a, 'instance', None), 'conversation': getattr(a, 'conversation', None), 'include_disabled': not getattr(a, 'only_enabled', False), 'check_exists': not getattr(a, 'no_exists_check', False)}
		return InstancesReporter(**kw).report() if None is self.__instances_fn else self.__instances_fn(**kw)
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_intake_drain(self) -> dict:
		from Df.Harness.Project.Intake.CaptureCommitter import CaptureCommitter
		from agent_tools.path_registry import store_path
		incoming = store_path('incoming_dir') if None is self.__incoming_fn else self.__incoming_fn()
		return CaptureCommitter.drain_incoming(self.__args.capture, incoming_root=incoming, daily_root=self.__args.daily_root, apply=self.__args.apply) if None is self.__drain_incoming_fn else self.__drain_incoming_fn(self.__args.capture, incoming_root=incoming, daily_root=self.__args.daily_root, apply=self.__args.apply)
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_paths(self) -> dict:
		from agent_tools.path_registry import paths_report
		a = self.__args
		return paths_report(getattr(a, 'project', None), expand=getattr(a, 'expand', None), check=bool(getattr(a, 'check', False)))
	# @used-by :meth:`CliRunner.__dispatch_builtin()`
	def __run_policy_instructions(self) -> dict:
		from agent_tools.configuration import global_codex_instructions
		return global_codex_instructions()
	# @used-by :meth:`CliRunner.__add_all_subparsers()`
	# @used-by :meth:`CliRunner.__add_targeted_subparser()`
	@staticmethod
	def __subcommand_specs(daily_root: Path, all_profiles: tuple[str, ...], platforms_map: dict) -> dict:
		return {
			# 2026-12-05 "Propagate explicit Chrome profile selectors across collectors, Upwork extract, and provenance": https://github.com/dmitry-ai/harness/issues/545
			'inspect': ('Capture the selected tab once, including attachments', (('url', {}), ('--output', {'required': True, 'type': Path}), ('--tab-id', {}), ('--session-id', {'help': 'Authorized runtime text.browser.sessions entry (default: primary session)'}), ('--chrome-profile', {'help': 'Optional explicit Chrome profile name (e.g. Default or Profile 4)'}), ('--profile-directory', {'help': 'Optional explicit Chrome profile directory name'}), ('--browser-context-id', {'help': 'Optional explicit Chrome browserContextId'}), ('--cdp-port', {'type': int}))),
			# 2026-12-05 "Implement explicit Chrome profile resolution and context-isolated GuardedCdp": https://github.com/dmitry-ai/harness/issues/544
			# 2026-12-24 "Install Harness extension with persisted profileDirectory across all Chrome profiles": https://github.com/dmitry-ai/harness/issues/901
			'browser-anchor': ('Verify primary or named Chrome profile M-2A/M-2B isolation, bind a Harness anchor profileDirectory, or initialize a profile sentinel on an explicit tab', (('--session-id', {}), ('--chrome-profile', {'help': 'Optional explicit Chrome profile name (e.g. Default or Profile 4)'}), ('--init-sentinel-tab', {'help': 'Explicit profile tab_id on which to set the isolated profile sentinel cookie'}), ('--bind-anchor-tab', {'help': 'Explicit profile tab_id or offscreen target_id on which to bind Harness extension profileDirectory'}))),
			'init': ('Initialize from an existing capture without browser requests', (('url', {}), ('--from-json', {'required': True, 'type': Path}), ('--domain', {'help': 'Verified target domain hostname without scheme or www.'}), ('--topic', {'help': 'Provisional human-readable topic title when no domain is yet verified'}), ('--date', {}), ('--site-hypothesis', {'type': Path, 'help': 'Four-part identity hypothesis with evidence and expert probability'}), ('--daily-root', {'type': Path, 'default': daily_root}), ('--no-register', {'action': 'store_true'}), ('--launcher-root', {'type': Path, 'help': 'Optional launcher workspace root whose open /upwork-init turn should be handed off to the created daily project (default: current working directory)'}), ('--conversation', {'help': 'Optional native conversation UUID to narrow launcher turn handoff'}))),
			'intake-drain': ('Verify and commit managed staging evidence; dry-run unless --apply', (('capture', {'nargs': '?', 'type': Path, 'help': 'One immediate capture directory; default: all managed incoming'}), ('--daily-root', {'type': Path, 'default': daily_root}), ('--apply', {'action': 'store_true', 'help': 'Drain only after durable evidence and receipt verification'}))),
			'cleanup': ('Remove empty native Upwork projects older than 72 hours; keep the entire daily archive', (('--apply', {'action': 'store_true', 'help': 'Apply cleanup; default is a read-only preview'}), ('--daily-root', {'type': Path, 'default': daily_root}))),
			'cleanup-report': ('Save the cleanup report with a Harness JSON metadata header and optional sidecar manifest link', (('--answer', {'default': '-', 'help': 'Legacy answer body path or - for stdin'}), ('--answer-file', {'type': Path, 'help': 'UTF-8 scratch file containing the cleanup report body (preferred per FILE-5)'}), ('--consume-input', {'action': 'store_true', 'help': 'Delete verified scratch input file after read-back confirmation'}), ('--manifest', {'type': Path, 'help': 'Optional sidecar JSON manifest path produced by cleanup --apply'}), ('--project', {'type': Path, 'help': 'Optional project root for metadata and scratch path validation'}))),
			'configure': ('Create missing native manifests; preserve existing configuration', (('project', {'type': Path}), ('--check', {'action': 'store_true', 'help': 'Check the project Codex projection without writing'}))),
			'register': ('Ensure the same project and folder in configured active platforms', (('project', {'type': Path}), ('--domain', {}), ('--target', {'choices': tuple(platforms_map), 'help': 'Repair one platform only; default: active targets'}))),
			'validate-analysis': ('Check all five analysis stages and their evidence graph', (('input', {'type': Path}), ('--render', {'type': Path}), ('--format', {'choices': ('text', 'json'), 'default': 'text'}), ('--evidence', {'action': 'store_true', 'help': 'Verify saved sources and quotes without network requests'}))),
			'doctor': ('Check discovery inputs, always_on rules, size and model settings', ()),
			'paths': ('Inspect global path registry R, project overlay R+, and template variable expansion', (('project', {'nargs': '?', 'type': Path, 'help': 'Optional project root or child path'}), ('--expand', {'help': 'Optional path template string to expand'}), ('--check', {'action': 'store_true', 'help': 'Validate registry R and discovered project overlays R+'}))),
			'journal-upgrade': ('Upgrade project journal structure to versioned 20-entry range buckets', (('project', {'type': Path}), ('--journal', {'type': Path, 'help': 'Optional explicit journal directory'}), ('--dry-run', {'action': 'store_true', 'help': 'Preview planned file moves without modifying disk'}))),
			'instances': ('Inspect configured environments, instances, enabled status, and system paths for handoff/audit', (('--conversation', {'help': 'Locate the instance owning this conversation UUID'}), ('--only-enabled', {'action': 'store_true', 'help': 'Show only enabled instances'}), ('--no-exists-check', {'action': 'store_true', 'help': 'Skip checking whether each system path currently exists on disk'}))),
			'install-global': ('Connect selected Antigravity/Codex profiles to shared native Harness sources', (('--target-profile', {'action': 'append', 'choices': all_profiles, 'help': 'Profile to configure; repeat for a pilot, default: enabled profiles'}), ('--check', {'action': 'store_true', 'help': 'Verify shared sources, inherited manifests, directory links and role paths without writing'}))),
			'build-native': ('Generate/check native projections from canonical policy and runtime', (('--root', {'type': Path}), ('--check', {'action': 'store_true'}))),
			'policy-instructions': ('Read only the current profile global developer_instructions key', ()),
		}
	# @used-by :func:`agent_tools.upwork_project.main()`
	# @used-by :func:`test_lite_override_store_and_cli._run_cli_main()`
	# @used-by :func:`test_upwork_intake_and_blocked_report_e2e._run_init_with_real_incoming()`
	# @used-by :meth:`test_antigravity_child_parent_binding_549.AntigravityChildParentBindingTests.test_04_r1_fixes_cli_symmetry_upwork_workspace_guard_and_null_payload_ancestor()`
	# @used-by :meth:`test_df_harness_s11_wave2d_hook_cov.DfHarnessS11Wave2dHookCovTests.test_turn_begin_message_answer_prepare_cmd_executes_first_try()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_06_cli_facades_and_domain_ops_profile_forwarding()`
	# @used-by :meth:`test_turn_begin_ux_and_receipt_repo.TurnBeginUxAndReceiptRepoTests.test_begin_result_and_pre_invocation_emit_conversation_id_and_runnable_command()`
	# @used-by :meth:`test_turn_begin_ux_and_receipt_repo.TurnBeginUxAndReceiptRepoTests.test_cli_turn_resolution_codex_context_and_multiturn_binding()`
	@classmethod
	def main(cls, argv=None, *, settings_fn=None, daily_root: Path | None=None, run_fn=None, description=None) -> int:
		cfg = (settings if None is settings_fn else settings_fn)()
		raw_argv = list(sys.argv[1:] if None is argv else argv)
		target_cmd = raw_argv[0] if raw_argv and (not str(raw_argv[0]).startswith('-')) else None
		args = cls.__build_parser(cfg, daily_root, description, target_cmd=target_cmd).parse_args(raw_argv)
		eff_platform = instance_entry(args.instance, include_disabled=True)['platform'] if None is args.platform and getattr(args, 'instance', None) and 'instances' != args.command else args.platform
		with using(eff_platform, args.codex_profile, getattr(args, 'instance', None)):
			r = cls(args).run() if None is run_fn else run_fn(args)
		return r
	# @used-by :func:`agent_tools.upwork_project.run()`
	# @used-by :func:`test_upwork_intake_and_blocked_report_e2e._run_init_with_real_incoming()`
	# @used-by :meth:`CliRunner.main()`
	# @used-by :meth:`test_df_harness_s11_wave2a_upwork.DfHarnessS11Wave2aUpworkTests.test_z_upwork_cli_runner_dispatch_coverage()`
	# @used-by :meth:`test_explicit_profile_collectors_and_upwork.ExplicitProfileCollectorsTests.test_06_cli_facades_and_domain_ops_profile_forwarding()`
	def run(self) -> int:
		from agent_tools.cli_common import dump_json, operation_error_payload, result_exit_code
		from agent_tools.operations import COMMANDS, execute
		a = self.__args
		try:
			r = self.__execute(dump_json, result_exit_code, COMMANDS, execute)
		except (OSError, ValueError, KeyError, TypeError, RuntimeError, sqlite3.Error) as exc:
			if a.command in COMMANDS or 'json' == getattr(a, 'format', None):
				dump_json(operation_error_payload(exc))
			else:
				print(f'ERROR: {type(exc).__name__}: {exc}', file=sys.stderr)
			r = 2 if 'LabelError' == type(exc).__name__ else 1
		return r