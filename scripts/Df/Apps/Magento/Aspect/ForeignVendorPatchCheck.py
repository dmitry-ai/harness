# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Common.CleanCoreReferenceProvider import CleanCoreReferenceProvider
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Command.CommandParser import CommandParser
# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
from Df.Harness.Command.ShellWriteTargetInspector import ShellWriteTargetInspector
from Df.Harness.Tdd.Enforcement import Enforcement
from agent_tools.shell_audit import normalize_host_path
import json
import os
import re
# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
class ForeignVendorPatchCheck:
	ASPECT_ID = 'magento.foreign_vendor_patch'
	RULE_REF = 'MAGENTO-1'
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	__DELETE_EXES = frozenset({'del', 'erase', 'remove-item', 'rm'})
	__GI_LITERAL_RE = re.compile(r'!/[^\s"\'`;&|]+')
	__GIT_VAL_FLAGS = frozenset({'-C', '-c', '--config-env', '--exec-path', '--git-dir', '--namespace', '--super-prefix', '--work-tree'})
	__INLINE_SHELL_EXES = frozenset({'bash', 'cmd', 'powershell', 'pwsh', 'sh'})
	__INLINE_SHELL_FLAGS = frozenset({'-c', '-command', '-lc', '/c'})
	__PATCH_VAL_FLAGS = frozenset({'-B', '-D', '-F', '-V', '-Y', '-d', '-g', '-i', '-o', '-p', '-r', '-z', '--directory', '--fuzz', '--input', '--output', '--prefix', '--reject-file', '--strip', '--suffix', '--version-control'})
	__SHELL_TOOLS = frozenset({'bash', 'exec_command', 'run_command', 'shell'})
	__WRITE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__parse_git_rm()`
	# @used-by :meth:`ForeignVendorPatchCheck.__step_patch_flag()`
	@staticmethod
	def __attached_val(tok: str, short_flag: str, long_prefix: str) -> str:
		# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
		return tok[len(long_prefix):] if tok.startswith(long_prefix) else (tok[len(short_flag):] if tok.startswith(short_flag) and len(short_flag) < len(tok) else '')
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_shell()`
	def __check_dynamic_targets(self, dyn_pairs: list[tuple[str, Path | None]], rr: Path | None) -> tuple[Violation, ...]:
		hit = any((None is not (p := ShellWriteTargetInspector.dynamic_probe_path(tok, cwd=cur_cwd or rr)) and self.__is_magento_dynamic_target(p, rr) for tok, cur_cwd in dyn_pairs))
		return (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message='MAGENTO-1: Unresolved dynamic shell write target is blocked in Magento projects; pass literal paths or use write_file/edit_file.'),) if hit else ()
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__check_store_target()`
	def __check_gitignore_additions(self, store: Path, cfg: MagentoProjectConfig, raw_text: str, baseline_text: str | None, *, git_head_fallback: bool=False) -> tuple[Violation, ...]:
		base_map = self.__parse_gitignore_inversions(self.__read_gitignore_baseline(store, baseline_text, git_head_fallback))
		clf, r = (VendorPathClassifier(cfg), ())
		for low, rel in sorted(self.__parse_gitignore_inversions(raw_text).items()):
			if low in base_map:
				continue
			try:
				cls_name = clf.classify(rel)['classification']
			except ValueError as exc:
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'MAGENTO-1: Unsafe .gitignore whitelist entry rejected ({exc})'),)
				break
			if VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION == cls_name:
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-1: Unauthorized .gitignore whitelist addition '!/{rel}' for Magento core/third-party vendor file is blocked by default; obtain explicit user GRANT."),)
				break
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_shell()`
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_staged()`
	# @used-by :meth:`ForeignVendorPatchCheck.evaluate()`
	def __check_store_target(self, proj: Path, target: Path, raw_text: str, *, baseline_text: str | None=None, store_override: Path | None=None, git_head_fallback: bool=False) -> tuple[Violation, ...]:
		cfg = MagentoProjectConfig.load(proj)
		found_store, m2v = self.__find_store_and_m2v(proj, target, cfg)
		store = store_override if None is not store_override else found_store
		r: tuple[Violation, ...] = ()
		if None is not store and target.is_relative_to(store):
			rel = target.relative_to(store).as_posix()
			# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
			if '.gitignore' == rel.lower():
				r = self.__check_gitignore_additions(store, cfg, raw_text, baseline_text, git_head_fallback=git_head_fallback)
			else:
				prov = CleanCoreReferenceProvider(store, config=cfg, local_versions_root=m2v)
				clf = VendorPathClassifier(cfg, reference_provider=prov)
				try:
					res = clf.classify(rel, candidate_text=raw_text)
				except ValueError as exc:
					r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'MAGENTO-1: Unsafe store path rejected ({exc})'),)
				else:
					if VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION == res['classification']:
						r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-1: Direct modification of Magento core/third-party vendor or patch file '{rel}' is blocked by default; place changes in an owned module or obtain explicit user GRANT."),)
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_shell()`
	@classmethod
	def __collect_shell_targets(cls, cmd: str, base_cwd: Path | None, depth: int=0) -> tuple[list[Path], list[str], list[tuple[str, Path | None]]]:
		targets, gi_lits, dyn_pairs, cur_cwd = ([], [], [], base_cwd)
		for inv in CommandParser.parse_all(cmd):
			if None is not (next_cwd := cls.__resolve_cd_cwd(cur_cwd, inv)):
				cur_cwd = next_cwd
				continue
			if (inline := cls.__inline_subcommand(inv) if 2 > depth else ''):
				sub_t, sub_g, sub_d = cls.__collect_shell_targets(inline, cur_cwd, depth + 1)
				targets.extend(sub_t)
				gi_lits.extend(sub_g)
				dyn_pairs.extend(sub_d)
			# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
			targets.extend(ShellWriteTargetInspector.concrete_targets_for_invocation(inv, cwd=cur_cwd))
			dyn_pairs.extend(((tok, cur_cwd) for tok in ShellWriteTargetInspector.unresolved_targets_for_invocation(inv)))
			targets.extend(cls.__extra_inv_targets(inv, cur_cwd))
		if any(('.gitignore' == p.name.lower() for p in targets)):
			gi_lits.extend(cls.__GI_LITERAL_RE.findall(cmd))
		return (targets, gi_lits, dyn_pairs)
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.evaluate()`
	def __evaluate_shell(self, ctx: StageContext) -> tuple[Violation, ...]:
		cmd = str(ctx.tool_args.get('CommandLine') or ctx.tool_args.get('command') or ctx.tool_args.get('cmd') or '').strip()
		r: tuple[Violation, ...] = ()
		if cmd:
			base_cwd, rr = self.__resolve_shell_cwd(ctx)
			# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
			targets, gi_lits, dyn_pairs = self.__collect_shell_targets(cmd, base_cwd)
			r = self.__check_dynamic_targets(dyn_pairs, rr)
			gi_text = '\n'.join(gi_lits) if not r else ''
			for tgt in (() if r else targets):
				proj = self.__find_project_root(tgt, rr)
				if None is not proj and (err := self.__check_store_target(proj, tgt, gi_text if '.gitignore' == tgt.name.lower() else '')):
					r = err
					break
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.evaluate()`
	def __evaluate_staged(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		if ctx.target.repo_root and ctx.target.path and self.__is_store_repo((repo := Path(ctx.target.repo_root).resolve())):
			try:
				rel = WinAdaptationCatalog.normalize_path(ctx.target.path)
			except ValueError as exc:
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'MAGENTO-1: Unsafe staged path rejected ({exc})'),)
			else:
				target = (repo / rel).resolve()
				proj = self.__find_project_root(target, repo)
				r = self.__check_store_target(proj, target, ctx.raw_text(), baseline_text=ctx.baseline_text(), store_override=repo, git_head_fallback=True) if None is not proj else ()
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__collect_shell_targets()`
	@classmethod
	def __extra_inv_targets(cls, inv, cur_cwd: Path | None) -> list[Path]:
		base = cur_cwd if None is not cur_cwd else Path.cwd().resolve()
		exe = str(inv.executable or '').lower()
		if 'git' == exe:
			tgt_base, raw_paths = cls.__parse_git_rm(inv.args, base)
		elif 'patch' == exe:
			tgt_base, raw_paths = cls.__parse_patch(inv.args, base)
		else:
			tgt_base, raw_paths = (base, cls.__extra_raw_paths(exe, inv.args))
		return [cls.__join_host_path(tgt_base, rp) for rp in raw_paths if rp]
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_inv_targets()`
	@classmethod
	def __extra_raw_paths(cls, exe: str, args: tuple[str, ...]) -> list[str]:
		r: list[str] = []
		if exe in cls.__DELETE_EXES or ('perl' == exe and cls.__has_short_flag(args, 'i')):
			r = cls.__pos_args(args)
		elif 'sed' == exe and cls.__is_sed_inplace(args):
			r = cls.__sed_targets(args)
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_store_and_m2v()`
	@staticmethod
	def __find_enclosing_store(target: Path) -> Path | None:
		return next((anc for anc in (target.parent, *target.parents) if ((anc / 'app/etc').is_dir() or (anc / 'composer.lock').is_file()) and (not ComposerModuleLocator.is_magento_composer_module(anc))), None)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_shell()`
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_staged()`
	# @used-by :meth:`ForeignVendorPatchCheck.__is_magento_dynamic_target()`
	# @used-by :meth:`ForeignVendorPatchCheck.evaluate()`
	@classmethod
	def __find_project_root(cls, target: Path, repo_root: Path | None) -> Path | None:
		return next((p for b in (repo_root, target.parent) if None is not b and None is not (p := cls.__walk_magento_project(b) or cls.__resolve_owner_project(b))), None)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__check_store_target()`
	@classmethod
	def __find_store_and_m2v(cls, project_root: Path, target: Path, cfg: MagentoProjectConfig) -> tuple[Path | None, Path | None]:
		v_key = str(cfg.reference_policy.get('local_versions_root_var') or 'M2_VERSIONS_ROOT').strip()
		store, m2v_raw = cls.__read_paths_overlay(project_root, v_key)
		m2v_eff = m2v_raw or str(os.environ.get(v_key) or '').strip()
		eff_store = store if None is not store and target.is_relative_to(store) else cls.__find_enclosing_store(target)
		return (eff_store, Path(m2v_eff).resolve() if m2v_eff and '${' not in m2v_eff else None)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__resolve_owner_project()`
	# @used-by :meth:`ForeignVendorPatchCheck.__walk_magento_project()`
	@staticmethod
	def __has_magento_config(root: Path) -> bool:
		return (root / '\ua616/apps/magento/config.json').is_file() or (root / '_/\ua616/apps/magento/config.json').is_file()
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_raw_paths()`
	# @used-by :meth:`ForeignVendorPatchCheck.__is_sed_inplace()`
	@staticmethod
	def __has_short_flag(args: tuple[str, ...], letter: str) -> bool:
		return any((a.startswith(f'-{letter}') or (a.startswith('-') and (not a.startswith('--')) and letter in a) for a in args))
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__collect_shell_targets()`
	@classmethod
	def __inline_subcommand(cls, inv) -> str:
		return next((str(inv.args[i + 1] or '').strip() for i, a in enumerate(inv.args[:-1]) if a.lower() in cls.__INLINE_SHELL_FLAGS), '') if str(inv.executable or '').lower() in cls.__INLINE_SHELL_EXES else ''
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ForeignVendorPatchCheck.__check_dynamic_targets()`
	def __is_magento_dynamic_target(self, p: Path, rr: Path | None) -> bool:
		proj = self.__walk_magento_project(p) or self.__resolve_owner_project(p) or (self.__find_project_root(p, rr) if None is not rr and p.is_relative_to(rr) else None)
		base = max((b for b in (proj, rr) if None is not b and p.is_relative_to(b)), key=lambda b: len(b.parts), default=None)
		rel = p.relative_to(base).parts if None is not base else ()
		meta = rel[1:] if 1 < len(rel) and '_' == rel[0] and rel[1] in ('\ua616', '\ua66e') else rel
		return None is not proj and (not (meta and meta[0] in ('\ua616', '\ua66e', '.git') and ('\ua616', 'data', 'worktrees') != meta[:3]))
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_raw_paths()`
	@classmethod
	def __is_sed_inplace(cls, args: tuple[str, ...]) -> bool:
		return cls.__has_short_flag(args, 'i') or any(('--in-place' == a or a.startswith('--in-place=') for a in args))
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_staged()`
	@staticmethod
	def __is_store_repo(repo_root: Path) -> bool:
		return (not ComposerModuleLocator.is_magento_composer_module(repo_root)) and ((repo_root / 'app/etc').is_dir() or (repo_root / 'composer.lock').is_file() or (repo_root / 'vendor').is_dir())
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_inv_targets()`
	# @used-by :meth:`ForeignVendorPatchCheck.__parse_git_rm()`
	# @used-by :meth:`ForeignVendorPatchCheck.__resolve_cd_cwd()`
	# @used-by :meth:`ForeignVendorPatchCheck.__resolve_shell_cwd()`
	# @used-by :meth:`ForeignVendorPatchCheck.__step_patch_flag()`
	@staticmethod
	def __join_host_path(base: Path, raw: str) -> Path:
		cand = normalize_host_path(raw) if raw else None
		return base if None is cand else (cand.resolve() if cand.is_absolute() else (base / cand).resolve())
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_inv_targets()`
	@classmethod
	def __parse_git_rm(cls, args: tuple[str, ...], base: Path) -> tuple[Path, list[str]]:
		cur, sub, rest, it = (base, '', [], iter(args))
		for tok in it:
			if not tok.startswith('-'):
				sub, rest = (tok.lower(), list(it))
				break
			c_dir = next(it, '') if '-C' == tok else cls.__attached_val(tok, '-C', '--work-tree=')
			if c_dir:
				cur = cls.__join_host_path(cur, c_dir)
			elif tok in cls.__GIT_VAL_FLAGS:
				next(it, '')
		return (cur, cls.__pos_args(rest) if 'rm' == sub else [])
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__check_gitignore_additions()`
	@staticmethod
	def __parse_gitignore_inversions(text: str | None) -> dict[str, str]:
		out: dict[str, str] = {}
		for s in (ln.strip() for ln in str(text or '').splitlines()):
			body = s[2:].replace('\\', '/') if s.startswith('!/') else ''
			if body and (not body.endswith('/')) and (not body.startswith((' ', '\t', '/'))):
				out.setdefault(body.lower(), body)
		return out
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_inv_targets()`
	@classmethod
	def __parse_patch(cls, args: tuple[str, ...], base: Path) -> tuple[Path, list[str]]:
		cur, pos, outs, it = (base, [], [], iter(args))
		for tok in it:
			if not tok.startswith('-'):
				pos.append(tok)
			else:
				cur = cls.__step_patch_flag(tok, it, cur, outs)
		return (cur, [*outs, *pos[:1]] if (outs or pos) else ['patches/.stdin.patch'])
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_raw_paths()`
	# @used-by :meth:`ForeignVendorPatchCheck.__parse_git_rm()`
	@staticmethod
	def __pos_args(args: tuple[str, ...] | list[str]) -> list[str]:
		return [a for a in args if a and (not a.startswith('-'))]
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__check_gitignore_additions()`
	@staticmethod
	def __read_gitignore_baseline(store: Path, baseline_text: str | None, git_head_fallback: bool) -> str:
		if None is not baseline_text:
			r = baseline_text
		elif git_head_fallback and (store / '.git').exists():
			r = Enforcement.git_head_text(store, '.gitignore') or ''
		else:
			r = (store / '.gitignore').read_text(encoding='utf-8', errors='replace') if (store / '.gitignore').is_file() else ''
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_store_and_m2v()`
	@classmethod
	def __read_paths_overlay(cls, project_root: Path, v_key: str) -> tuple[Path | None, str]:
		s1, m1 = cls.__read_registry_paths(project_root, v_key)
		s2, m2 = cls.__read_raw_paths_json(project_root, v_key) if None is s1 or (not m1) else (None, '')
		return (s1 or s2, m1 or m2)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__read_paths_overlay()`
	@staticmethod
	def __read_raw_paths_json(project_root: Path, v_key: str) -> tuple[Path | None, str]:
		pjson = next((p for p in (project_root / '\ua616/paths.json', project_root / '_/\ua616/paths.json') if p.is_file()), None)
		r: tuple[Path | None, str] = (None, '')
		if None is not pjson:
			try:
				doc = json.loads(pjson.read_text(encoding='utf-8-sig'))
				p_map, v_map = (doc.get('paths', {}), doc.get('variables', {}))
				raw = str(p_map.get('client_code_dir') or v_map.get('MAGENTO_CODE_DIR', '')).strip()
				r = (Path(raw).resolve() if raw and '${' not in raw else None, str(v_map.get(v_key, '')).strip())
			except (AttributeError, OSError, ValueError):
				pass
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__read_paths_overlay()`
	@staticmethod
	def __read_registry_paths(project_root: Path, v_key: str) -> tuple[Path | None, str]:
		from agent_tools.path_registry import project_paths
		try:
			pp = project_paths(project_root)
			raw = pp.paths_str.get('client_code_dir') or pp.var('MAGENTO_CODE_DIR') or ''
			r: tuple[Path | None, str] = (Path(raw).resolve() if raw and '${' not in raw else None, str(pp.var(v_key) or '').strip())
		except (OSError, ValueError):
			r = (None, '')
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__collect_shell_targets()`
	@classmethod
	def __resolve_cd_cwd(cls, cur_cwd: Path | None, inv) -> Path | None:
		raw = next((a for a in inv.args if a and (not a.startswith('-'))), '') if str(inv.executable or '').lower() in ('cd', 'pushd', 'set-location') else ''
		return cls.__join_host_path(cur_cwd if None is not cur_cwd else Path.cwd().resolve(), raw) if raw else None
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_project_root()`
	# @used-by :meth:`ForeignVendorPatchCheck.__is_magento_dynamic_target()`
	@classmethod
	def __resolve_owner_project(cls, base: Path) -> Path | None:
		from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
		owner = RepoOwnerResolver.resolve_repo_owner(base, allow_registry_scan=False, standalone_fallback=False)
		return owner if None is not owner and cls.__has_magento_config(owner) else None
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_shell()`
	@classmethod
	def __resolve_shell_cwd(cls, ctx: StageContext) -> tuple[Path | None, Path | None]:
		rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
		raw_cwd = next((str(ctx.tool_args.get(k) or '').strip() for k in ('Cwd', 'DirectoryPath', 'workdir') if str(ctx.tool_args.get(k) or '').strip()), '')
		base_cwd = cls.__join_host_path(rr if None is not rr else Path.cwd().resolve(), raw_cwd) if raw_cwd else rr
		return (base_cwd, rr or base_cwd)
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_raw_paths()`
	@staticmethod
	def __sed_targets(args: tuple[str, ...]) -> list[str]:
		has_script, files, it = (False, [], iter(args))
		for tok in it:
			if tok in ('-e', '-f', '--expression', '--file'):
				has_script = True
				next(it, '')
			elif tok.startswith(('-e', '-f', '--expression=', '--file=')):
				has_script = True
			elif tok and (not tok.startswith('-')):
				files.append(tok)
		return files if has_script else files[1:]
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__parse_patch()`
	@classmethod
	def __step_patch_flag(cls, tok: str, it, cur: Path, outs: list[str]) -> Path:
		d_dir = next(it, '') if tok in ('-d', '--directory') else cls.__attached_val(tok, '-d', '--directory=')
		if d_dir:
			r = cls.__join_host_path(cur, d_dir)
		else:
			r = cur
			o_val = next(it, '') if tok in ('-o', '--output') else cls.__attached_val(tok, '-o', '--output=')
			if o_val:
				outs.append(o_val)
			elif tok in cls.__PATCH_VAL_FLAGS:
				next(it, '')
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_project_root()`
	# @used-by :meth:`ForeignVendorPatchCheck.__is_magento_dynamic_target()`
	@classmethod
	def __walk_magento_project(cls, base: Path) -> Path | None:
		return next((anc for anc in (base, *base.parents) if cls.__has_magento_config(anc)), None)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by tests/1–20/14.py::T14::t14
	# @used-by tests/1–20/14.py::T14::t6
	# @used-by tests/41–60/41.py::T41::t10
	# @used-by tests/41–60/41.py::T41::t3
	# @used-by tests/41–60/41.py::T41::t9
	# @used-by tests/61–80/62.py::T62::t10
	# @used-by tests/61–80/62.py::T62::t19
	# @used-by tests/61–80/62.py::T62::t5
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		tool = str(ctx.target.tool_name or '')
		r: tuple[Violation, ...] = ()
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		if Stage.GIT_STAGED == ctx.stage:
			r = self.__evaluate_staged(ctx)
		elif Stage.PRE_TOOL == ctx.stage and tool in self.__SHELL_TOOLS:
			r = self.__evaluate_shell(ctx)
		elif Stage.PRE_TOOL == ctx.stage and tool in self.__WRITE_TOOLS and ctx.target.path:
			target = Path(ctx.target.path).resolve()
			rr = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
			proj = self.__find_project_root(target, rr)
			if None is not proj:
				r = self.__check_store_target(proj, target, ctx.raw_text(), baseline_text=ctx.baseline_text())
		return r