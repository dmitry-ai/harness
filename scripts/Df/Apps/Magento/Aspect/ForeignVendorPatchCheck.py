# 2026-12-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Apps.Magento.Aspect.MagentoCommentDiffSpecification import MagentoCommentDiffSpecification
from Df.Apps.Magento.Common.ComposerModuleLocator import ComposerModuleLocator
from Df.Apps.Magento.Common.MagentoProjectConfig import MagentoProjectConfig
from Df.Apps.Magento.Common.VendorPathClassifier import VendorPathClassifier
# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
from Df.Apps.Magento.Common.WinAdaptationCatalog import WinAdaptationCatalog
from Df.Core.Git.GitBatchBlobReader import GitBatchBlobReader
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
	__GI_LITERAL_RE = re.compile(r'!/[^\s"\'`;&|]+')
	__GIT_VAL_FLAGS = frozenset({'-C', '-c', '--config-env', '--exec-path', '--git-dir', '--namespace', '--super-prefix', '--work-tree'})
	__PATCH_VAL_FLAGS = frozenset({'-B', '-D', '-F', '-V', '-Y', '-d', '-g', '-i', '-o', '-p', '-r', '-z', '--directory', '--fuzz', '--input', '--output', '--prefix', '--reject-file', '--strip', '--suffix', '--version-control'})
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__parse_git_rm()`
	# @used-by :meth:`ForeignVendorPatchCheck.__step_patch_flag()`
	@staticmethod
	def __attached_val(tok: str, short_flag: str, long_prefix: str) -> str:
		# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
		return tok[len(long_prefix):] if tok.startswith(long_prefix) else (tok[len(short_flag):] if tok.startswith(short_flag) and len(short_flag) < len(tok) else '')
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__check_store_target()`
	def __check_gitignore_additions(self, store: Path, cfg: MagentoProjectConfig, raw_text: str, baseline_text: str | None, *, git_head_fallback: bool=False) -> tuple[Violation, ...]:
		base_map, clf, r = (self.__parse_gitignore_inversions(self.__read_gitignore_baseline(store, baseline_text, git_head_fallback)), VendorPathClassifier(cfg), ())
		for low, rel in sorted(self.__parse_gitignore_inversions(raw_text).items()):
			if low not in base_map:
				try:
					if VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION == clf.classify(rel)['classification']:
						r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-1: Unauthorized .gitignore whitelist addition '!/{rel}' for Magento core/third-party vendor file is blocked by default; obtain explicit user GRANT."),)
						break
				except ValueError as exc:
					r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'MAGENTO-1: Unsafe .gitignore whitelist entry rejected ({exc})'),)
					break
		return r
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`ForeignVendorPatchCheck.__check_store_target()`
	def __check_governed_target(self, store: Path, rel: str, raw_val: str | bytes, ctx_info: dict) -> tuple[Violation, ...]:
		clf = None if ctx_info['is_shell'] else VendorPathClassifier.for_store(ctx_info['cfg'], store, project_root=ctx_info['proj'], local_versions_root=ctx_info['m2v'])
		res = None if None is clf else (clf.classify_bytes(rel, raw_val) if isinstance(raw_val, bytes) else clf.classify(rel, candidate_text=raw_val))
		ok = None is not res and (VendorPathClassifier.CORE_OR_VENDOR_MODIFICATION != res['classification'] or (isinstance(raw_val, str) and self.__is_comment_only_whitelisted(store, rel, raw_val, ctx_info)))
		return () if ok else (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"MAGENTO-1: Direct modification of Magento core/third-party vendor or patch file '{rel}' is blocked by default; place changes in an owned module or obtain explicit user GRANT."),)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_shell()`
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_staged()`
	# @used-by :meth:`ForeignVendorPatchCheck.evaluate()`
	def __check_store_target(self, proj: Path, target: Path, raw_val: str | bytes, *, opts: dict | None=None) -> tuple[Violation, ...]:
		opt, cfg = (opts or {}, MagentoProjectConfig.load(proj))
		found_store, m2v = self.__find_store_and_m2v(proj, target, cfg)
		store, r = (opt['store'] if None is not opt.get('store') else found_store, ())
		if None is not store and target.is_relative_to(store):
			rel = target.relative_to(store).as_posix()
			# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
			if '.gitignore' == rel.lower():
				r = self.__check_gitignore_additions(store, cfg, raw_val if isinstance(raw_val, str) else '', opt.get('baseline'), git_head_fallback=bool(opt.get('git_head')))
			else:
				# 2026-12-28
				# "Permit verified Magento clean-core restoration across boundary guards":
				# https://github.com/dmitry-ai/harness/issues/1147
				try:
					pre = VendorPathClassifier(cfg).classify(rel, candidate_text=raw_val if 'composer.json' == rel.lower() and isinstance(raw_val, str) else None)
					if pre['classification'] not in (VendorPathClassifier.OUR_MODULE, VendorPathClassifier.STORE_CUSTOM):
						r = self.__check_governed_target(store, rel, raw_val, {'baseline': opt.get('baseline'), 'cfg': cfg, 'git_head': bool(opt.get('git_head')), 'is_shell': bool(opt.get('is_shell')), 'm2v': m2v, 'proj': proj})
				except ValueError as exc:
					r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'MAGENTO-1: Unsafe store path rejected ({exc})'),)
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
		gi_lits.extend(cls.__GI_LITERAL_RE.findall(cmd) if any(('.gitignore' == p.name.lower() for p in targets)) else ())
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
			if any((None is not (p := ShellWriteTargetInspector.dynamic_probe_path(tok, cwd=cur_cwd or rr)) and self.__is_magento_dynamic_target(p, rr) for tok, cur_cwd in dyn_pairs)):
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message='MAGENTO-1: Unresolved dynamic shell write target is blocked in Magento projects; pass literal paths or use write_file/edit_file.'),)
			else:
				gi_text = '\n'.join(gi_lits)
				r = next((err for tgt in targets if None is not (proj := self.__find_project_root(tgt, rr)) and (err := self.__check_store_target(proj, tgt, gi_text if '.gitignore' == tgt.name.lower() else '', opts={'is_shell': True}))), ())
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.evaluate()`
	def __evaluate_staged(self, ctx: StageContext) -> tuple[Violation, ...]:
		r: tuple[Violation, ...] = ()
		repo = Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None
		if None is not repo and ctx.target.path and (not ComposerModuleLocator.is_magento_composer_module(repo)) and ((repo / 'app/etc').is_dir() or (repo / 'composer.lock').is_file() or (repo / 'vendor').is_dir()):
			try:
				rel = WinAdaptationCatalog.normalize_path(ctx.target.path)
			except ValueError as exc:
				r = (Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'MAGENTO-1: Unsafe staged path rejected ({exc})'),)
			else:
				target = (repo / rel).resolve()
				# 2026-12-28
				# "Permit verified Magento clean-core restoration across boundary guards":
				# https://github.com/dmitry-ai/harness/issues/1147
				if None is not (proj := self.__find_project_root(target, repo)):
					raw_t, raw_b = (ctx.raw_text(), ctx.extra.get('raw_bytes'))
					if (not isinstance(raw_b, bytes)) and (Path(rel).suffix.lower() in VendorPathClassifier.BINARY_SUFFIXES or '\x00' in raw_t or '\ufffd' in raw_t) and (repo / '.git').exists():
						raw_b = GitBatchBlobReader.read_batch_bytes(repo, (f':{rel}',)).get(f':{rel}')
					r = self.__check_store_target(proj, target, raw_b if isinstance(raw_b, bytes) else raw_t, opts={'baseline': ctx.baseline_text(), 'git_head': True, 'store': repo})
		return r
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__collect_shell_targets()`
	@classmethod
	def __extra_inv_targets(cls, inv, cur_cwd: Path | None) -> list[Path]:
		base, exe, args = (cur_cwd if None is not cur_cwd else Path.cwd().resolve(), str(inv.executable or '').lower(), inv.args)
		if 'git' == exe:
			tgt_base, raw_paths = cls.__parse_git_rm(args, base)
		elif 'patch' == exe:
			tgt_base, raw_paths = cls.__parse_patch(args, base)
		elif exe in ('del', 'erase', 'remove-item', 'rm') or ('perl' == exe and cls.__has_short_flag(args, 'i')):
			tgt_base, raw_paths = (base, [a for a in args if a and (not a.startswith('-'))])
		elif 'sed' == exe and (cls.__has_short_flag(args, 'i') or any(('--in-place' == a or a.startswith('--in-place=') for a in args))):
			tgt_base, raw_paths = (base, cls.__sed_targets(args))
		else:
			tgt_base, raw_paths = (base, [])
		return [cls.__join_host_path(tgt_base, rp) for rp in raw_paths if rp]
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
		s1, m1 = cls.__read_registry_paths(project_root, v_key)
		s2, m2 = cls.__read_raw_paths_json(project_root, v_key) if None is s1 or (not m1) else (None, '')
		store, m2v_eff = (s1 or s2, (m1 or m2) or str(os.environ.get(v_key) or '').strip())
		eff_store = store if None is not store and target.is_relative_to(store) else next((anc for anc in (target.parent, *target.parents) if ((anc / 'app/etc').is_dir() or (anc / 'composer.lock').is_file()) and (not ComposerModuleLocator.is_magento_composer_module(anc))), None)
		return (eff_store, Path(m2v_eff).resolve() if m2v_eff and '${' not in m2v_eff else None)
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`ForeignVendorPatchCheck.__parse_git_rm()`
	@staticmethod
	def __git_rm_paths(rest: list[str]) -> list[str]:
		cached, paths, end_opts = (False, [], False)
		for tok in rest:
			if end_opts or (not tok.startswith('-')):
				paths.append(tok)
			elif '--' == tok or tok in ('--cached', '--no-cached'):
				end_opts, cached = (end_opts or '--' == tok, '--cached' == tok if '--' != tok else cached)
		return [] if cached else paths
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__resolve_owner_project()`
	# @used-by :meth:`ForeignVendorPatchCheck.__walk_magento_project()`
	@staticmethod
	def __has_magento_config(root: Path) -> bool:
		return (root / '\ua616/apps/magento/config.json').is_file() or (root / '_/\ua616/apps/magento/config.json').is_file()
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_inv_targets()`
	@staticmethod
	def __has_short_flag(args: tuple[str, ...], letter: str) -> bool:
		return any((a.startswith(f'-{letter}') or (a.startswith('-') and (not a.startswith('--')) and letter in a) for a in args))
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__collect_shell_targets()`
	@staticmethod
	def __inline_subcommand(inv) -> str:
		return next((str(inv.args[i + 1] or '').strip() for i, a in enumerate(inv.args[:-1]) if a.lower() in ('-c', '-command', '-lc', '/c')), '') if str(inv.executable or '').lower() in ('bash', 'cmd', 'powershell', 'pwsh', 'sh') else ''
	# 2026-12-28
	# "Permit verified Magento clean-core restoration across boundary guards":
	# https://github.com/dmitry-ai/harness/issues/1147
	# @used-by :meth:`ForeignVendorPatchCheck.__check_governed_target()`
	def __is_comment_only_whitelisted(self, store: Path, rel: str, raw_text: str, ctx_info: dict) -> bool:
		in_gi = rel.lower() in self.__parse_gitignore_inversions(self.__read_gitignore_baseline(store, None, ctx_info['git_head']))
		base = ctx_info['baseline'] if None is not ctx_info['baseline'] else ((Enforcement.git_head_text(store, rel) if ctx_info['git_head'] and (store / '.git').exists() else ((store / rel).read_text(encoding='utf-8', errors='replace') if (store / rel).is_file() else None)) if in_gi else None)
		return in_gi and None is not base and MagentoCommentDiffSpecification.is_comment_only(rel, base, raw_text)
	# 2026-12-27 "Harden shell write-target parsing and PreToolUse Issue-First gating": https://github.com/dmitry-ai/harness/issues/1017
	# @used-by :meth:`ForeignVendorPatchCheck.__evaluate_shell()`
	def __is_magento_dynamic_target(self, p: Path, rr: Path | None) -> bool:
		proj = self.__walk_magento_project(p) or self.__resolve_owner_project(p) or (self.__find_project_root(p, rr) if None is not rr and p.is_relative_to(rr) else None)
		base = max((b for b in (proj, rr) if None is not b and p.is_relative_to(b)), key=lambda b: len(b.parts), default=None)
		rel = p.relative_to(base).parts if None is not base else ()
		meta = rel[1:] if 1 < len(rel) and '_' == rel[0] and rel[1] in ('\ua616', '\ua66e') else rel
		return None is not proj and (not (meta and meta[0] in ('\ua616', '\ua66e', '.git') and ('\ua616', 'data', 'worktrees') != meta[:3]))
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
			cur = cls.__join_host_path(cur, c_dir) if c_dir else ((next(it, ''), cur)[1] if tok in cls.__GIT_VAL_FLAGS else cur)
		return (cur, cls.__git_rm_paths(rest) if 'rm' == sub else [])
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__check_gitignore_additions()`
	# @used-by :meth:`ForeignVendorPatchCheck.__is_comment_only_whitelisted()`
	@staticmethod
	def __parse_gitignore_inversions(text: str | None) -> dict[str, str]:
		return {b.lower(): b for ln in str(text or '').splitlines() if (s := ln.strip()).startswith('!/') and (b := s[2:].replace('\\', '/')) and (not b.endswith('/')) and (not b.startswith((' ', '\t', '/')))}
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_inv_targets()`
	@classmethod
	def __parse_patch(cls, args: tuple[str, ...], base: Path) -> tuple[Path, list[str]]:
		cur, pos, outs, it = (base, [], [], iter(args))
		for tok in it:
			cur = cls.__step_patch_flag(tok, it, cur, outs) if tok.startswith('-') else (pos.append(tok) or cur)
		return (cur, [*outs, *pos[:1]] if (outs or pos) else ['patches/.stdin.patch'])
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__check_gitignore_additions()`
	# @used-by :meth:`ForeignVendorPatchCheck.__is_comment_only_whitelisted()`
	@staticmethod
	def __read_gitignore_baseline(store: Path, baseline_text: str | None, git_head_fallback: bool) -> str:
		return baseline_text if None is not baseline_text else ((Enforcement.git_head_text(store, '.gitignore') or '') if git_head_fallback and (store / '.git').exists() else ((store / '.gitignore').read_text(encoding='utf-8', errors='replace') if (store / '.gitignore').is_file() else ''))
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_store_and_m2v()`
	@staticmethod
	def __read_raw_paths_json(project_root: Path, v_key: str) -> tuple[Path | None, str]:
		pjson = next((p for p in (project_root / '\ua616/paths.json', project_root / '_/\ua616/paths.json') if p.is_file()), None)
		try:
			doc = json.loads(pjson.read_text(encoding='utf-8-sig')) if None is not pjson else {}
			raw = str(doc.get('paths', {}).get('client_code_dir') or doc.get('variables', {}).get('MAGENTO_CODE_DIR', '')).strip()
			r: tuple[Path | None, str] = (Path(raw).resolve() if raw and '${' not in raw else None, str(doc.get('variables', {}).get(v_key, '')).strip())
		except (AttributeError, OSError, ValueError):
			r = (None, '')
		return r
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_store_and_m2v()`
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
	# @used-by :meth:`ForeignVendorPatchCheck.__extra_inv_targets()`
	@staticmethod
	def __sed_targets(args: tuple[str, ...]) -> list[str]:
		has_script, files, it = (False, [], iter(args))
		for tok in it:
			if tok in ('-e', '-f', '--expression', '--file') or tok.startswith(('-e', '-f', '--expression=', '--file=')):
				has_script = True
				next(it, '') if tok in ('-e', '-f', '--expression', '--file') else None
			elif tok and (not tok.startswith('-')):
				files.append(tok)
		return files if has_script else files[1:]
	# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
	# @used-by :meth:`ForeignVendorPatchCheck.__parse_patch()`
	@classmethod
	def __step_patch_flag(cls, tok: str, it, cur: Path, outs: list[str]) -> Path:
		d_dir = next(it, '') if tok in ('-d', '--directory') else cls.__attached_val(tok, '-d', '--directory=')
		o_val = '' if d_dir else (next(it, '') if tok in ('-o', '--output') else cls.__attached_val(tok, '-o', '--output='))
		outs.append(o_val) if o_val else (next(it, '') if (not d_dir) and tok in cls.__PATCH_VAL_FLAGS else None)
		return cls.__join_host_path(cur, d_dir) if d_dir else cur
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by :meth:`ForeignVendorPatchCheck.__find_project_root()`
	# @used-by :meth:`ForeignVendorPatchCheck.__is_magento_dynamic_target()`
	@classmethod
	def __walk_magento_project(cls, base: Path) -> Path | None:
		return next((anc for anc in (base, *base.parents) if cls.__has_magento_config(anc)), None)
	# 2026-12-26 "Implement Magento structural analyzers and AspectCore boundary checks": https://github.com/dmitry-ai/harness/issues/958
	# @used-by tests/121–140/125.py::T125::t13
	# @used-by tests/121–140/125.py::T125::t3
	# @used-by tests/121–140/125.py::T125::t4
	# @used-by tests/121–140/125.py::T125::t5
	# @used-by tests/1–20/14.py::T14::t14
	# @used-by tests/1–20/14.py::T14::t6
	# @used-by tests/41–60/41.py::T41::t10
	# @used-by tests/41–60/41.py::T41::t3
	# @used-by tests/41–60/41.py::T41::t9
	# @used-by tests/61–80/62.py::T62::t10
	# @used-by tests/61–80/62.py::T62::t19
	# @used-by tests/61–80/62.py::T62::t5
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		tool, r = (str(ctx.target.tool_name or ''), ())
		# 2026-12-26 "Harden cross-platform AppAspectPreToolGate and workspace rules-audit": https://github.com/dmitry-ai/harness/issues/989
		if Stage.GIT_STAGED == ctx.stage:
			r = self.__evaluate_staged(ctx)
		elif Stage.PRE_TOOL == ctx.stage and tool in ('bash', 'exec_command', 'run_command', 'shell'):
			r = self.__evaluate_shell(ctx)
		elif Stage.PRE_TOOL == ctx.stage and tool in ('apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file') and ctx.target.path:
			target, rr = (Path(ctx.target.path).resolve(), Path(ctx.target.repo_root).resolve() if ctx.target.repo_root else None)
			if None is not (proj := self.__find_project_root(target, rr)):
				r = self.__check_store_target(proj, target, ctx.raw_text(), opts={'baseline': ctx.baseline_text()})
		return r