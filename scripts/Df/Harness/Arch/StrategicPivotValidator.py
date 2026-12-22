# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement sterile strategic pivot packaging and atomic worktree rollback": https://github.com/dmitry-ai/harness/issues/826
from __future__ import annotations
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any
import ast
import time
from Df.Harness.Arch.ParadigmInvariantSpecification import ParadigmInvariantSpecification
from Df.Harness.Arch.ScopedBoundaryRulingSpecification import ScopedBoundaryRulingSpecification
from Df.Harness.Arch.SpecValidator import SpecValidator
from Df.Harness.lib.path_template import dfh_is_linked
from agent_tools.research import inside
class StrategicPivotValidator:
	ALLOWED_RULING_CLASSES = frozenset({'arch-1:idiom_exception_invalid', 'arch-1:overengineering', 'arch-1:strawman_alternative', 'arch-1:suboptimal_paradigm', 'other', 'overengineering', 'suboptimal_paradigm'})
	MIN_RATIONALE_CHARS = 20
	MIN_SLOC_CAP = 10
	PIVOT_KINDS = frozenset({'PARADIGM_SHIFT', 'SCOPE_BOUNDARY_ARBITRATION', 'TRUE_NORM_CONFLICT'})
	# @used-by :meth:`StrategicPivotValidator.__check_reuse_primitives()`
	@staticmethod
	def __ast_has_symbol(fp: Path, sym: str) -> bool:
		r = False
		try:
			tree = ast.parse(fp.read_text(encoding='utf-8'))
		except (OSError, SyntaxError, ValueError):
			tree = None
		if None is not tree:
			target = sym.split('.', 1)[-1]
			for node in ast.walk(tree):
				if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in (sym, target):
					r = True
					break
				if isinstance(node, ast.Assign) and any((isinstance(t, ast.Name) and t.id in (sym, target) for t in node.targets)):
					r = True
					break
				if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.target.id in (sym, target):
					r = True
					break
		return r
	# @used-by :meth:`StrategicPivotValidator.validate()`
	@staticmethod
	def __check_paradigm_options(report: Mapping[str, Any], pkg: Mapping[str, Any], pivot_kind: str) -> tuple[list[str], str | None]:
		opts = report.get('paradigm_options')
		errs, sel_classes, seen_classes = ([], [], set())
		if not isinstance(opts, Sequence) or isinstance(opts, (str, bytes)) or 3 > len(opts):
			errs.append('paradigm_options must list >= 3 distinct architectural options')
		else:
			for idx, opt in enumerate(opts):
				err, bcls, is_sel = StrategicPivotValidator.__validate_single_option(idx, opt)
				if err:
					errs.append(err)
				else:
					seen_classes.add(bcls)
					if is_sel:
						sel_classes.append(bcls)
			errs.extend(StrategicPivotValidator.__check_selection_invariants(seen_classes, sel_classes, pkg, pivot_kind))
		return (errs, sel_classes[0] if sel_classes else None)
	# @used-by :meth:`StrategicPivotValidator.__check_paradigm_options()`
	@staticmethod
	def __check_selection_invariants(seen_classes: set[str], sel_classes: list[str], pkg: Mapping[str, Any], pivot_kind: str) -> list[str]:
		errs: list[str] = []
		if 3 > len(seen_classes):
			errs.append(f'paradigm_options must cover >= 3 distinct BOUNDARY_CLASSES (found {len(seen_classes)})')
		if 'TRUE_NORM_CONFLICT' != pivot_kind and 1 != len(sel_classes):
			errs.append(f'paradigm_options must select exactly 1 winning option (found {len(sel_classes)})')
		failed_cls = str(pkg.get('failed_boundary_class') or '').strip()
		if 'PARADIGM_SHIFT' == pivot_kind and failed_cls and sel_classes and sel_classes[0] == failed_cls:
			errs.append(f'PARADIGM_SHIFT cannot repeat failed boundary_class {failed_cls!r}')
		return errs
	# @used-by :meth:`StrategicPivotValidator.validate()`
	@staticmethod
	def __check_reuse_primitives(report: Mapping[str, Any], repo: Path | None) -> list[str]:
		items = report.get('reuse_primitives')
		errs: list[str] = []
		if None is not items and (not isinstance(items, Sequence) or isinstance(items, (str, bytes))):
			errs.append('reuse_primitives must be a JSON list')
		elif items and None is not repo:
			repo_p = Path(repo).resolve()
			for entry in items:
				rel, sym = StrategicPivotValidator.__parse_reuse_entry(entry)
				if (not rel) or (not sym):
					errs.append(f'Invalid reuse_primitives entry: {entry!r}')
					continue
				try:
					fp = inside(repo_p, rel)
				except ValueError:
					errs.append(f'reuse_primitives path escapes target_repo: {rel}')
					continue
				if dfh_is_linked(fp) or (not fp.is_file()) or (not StrategicPivotValidator.__ast_has_symbol(fp, sym)):
					errs.append(f'reuse_primitives symbol {sym!r} not found in {rel}')
		return errs
	# @used-by :meth:`StrategicPivotValidator.validate()`
	@staticmethod
	def __check_ruling(report: Mapping[str, Any], pkg: Mapping[str, Any], pivot_kind: str) -> list[str]:
		ruling = report.get('scoped_boundary_ruling')
		errs: list[str] = []
		if 'SCOPE_BOUNDARY_ARBITRATION' == pivot_kind and (not isinstance(ruling, Mapping)):
			errs.append('SCOPE_BOUNDARY_ARBITRATION requires a non-empty scoped_boundary_ruling object')
		elif None is not ruling:
			cand = {**dict(ruling), 'pivot_id': str(ruling.get('pivot_id') or '').strip() or 'pending'} if isinstance(ruling, Mapping) else ruling
			errs.extend(ScopedBoundaryRulingSpecification.validate_ruling(cand))
			if isinstance(ruling, Mapping):
				errs.extend(StrategicPivotValidator.__check_ruling_scope_and_classes(ruling, pkg))
		return errs
	# @used-by :meth:`StrategicPivotValidator.__check_ruling()`
	@staticmethod
	def __check_ruling_scope_and_classes(ruling: Mapping[str, Any], pkg: Mapping[str, Any]) -> list[str]:
		errs: list[str] = []
		if str(ruling.get('artifact_key') or '').strip() != str(pkg.get('artifact_key') or '').strip():
			errs.append('scoped_boundary_ruling.artifact_key must match pivot package artifact_key')
		disallowed = [str(c).strip() for c in (ruling.get('allowed_violation_classes') or ()) if str(c or '').strip().casefold() not in StrategicPivotValidator.ALLOWED_RULING_CLASSES]
		if disallowed:
			errs.append('scoped_boundary_ruling.allowed_violation_classes contains non-allowlisted class(es): ' + ', '.join(disallowed))
		return errs
	# @used-by :meth:`StrategicPivotValidator.validate()`
	@staticmethod
	def __check_spec_and_caps(report: Mapping[str, Any], pivot_kind: str) -> list[str]:
		errs: list[str] = []
		if 'TRUE_NORM_CONFLICT' != pivot_kind:
			spec_md = str(report.get('updated_spec_markdown') or '')
			sres = SpecValidator().validate(spec_md, require_full_fields=True)
			if not sres['valid']:
				errs.extend((f"updated_spec_markdown {it['code']}: {it['message']}" for it in sres['issues']))
			cap = report.get('target_sloc_cap')
			if int is not type(cap) or StrategicPivotValidator.MIN_SLOC_CAP > cap:
				errs.append(f'target_sloc_cap must be an integer >= {StrategicPivotValidator.MIN_SLOC_CAP}')
			tactics = report.get('banned_tactics')
			if not isinstance(tactics, Sequence) or isinstance(tactics, (str, bytes)) or (not [t for t in tactics if isinstance(t, str) and t.strip()]):
				errs.append('banned_tactics must be a non-empty list of strings')
		banned_cls = report.get('banned_boundary_classes') or ()
		if not isinstance(banned_cls, Sequence) or isinstance(banned_cls, (str, bytes)) or any((str(c).strip() not in ParadigmInvariantSpecification.BOUNDARY_CLASSES for c in banned_cls)):
			errs.append('banned_boundary_classes must contain only canonical BOUNDARY_CLASSES')
		return errs
	# @used-by :meth:`StrategicPivotValidator.__check_reuse_primitives()`
	@staticmethod
	def __parse_reuse_entry(entry: Any) -> tuple[str, str]:
		if isinstance(entry, Mapping):
			r = (str(entry.get('file') or '').strip().replace('\\', '/').lstrip('./'), str(entry.get('symbol') or '').strip())
		elif isinstance(entry, str) and ':' in entry:
			left, right = entry.split(':', 1)
			r = (left.strip().replace('\\', '/').lstrip('./'), right.strip())
		else:
			r = ('', '')
		return r
	# @used-by :meth:`StrategicPivotValidator.validate()`
	@staticmethod
	def __validate_header(report: Mapping[str, Any], pkg_sha: str) -> tuple[list[str], str]:
		errs: list[str] = []
		if 1 != report.get('schema_version'):
			errs.append('StrategicPivotReport.schema_version must equal 1')
		if str(report.get('package_sha256') or '').strip() != str(pkg_sha).strip():
			errs.append('StrategicPivotReport.package_sha256 does not match frozen pivot package')
		if not isinstance(report.get('rollback_required'), bool):
			errs.append('StrategicPivotReport.rollback_required must be a boolean')
		pivot_kind = str(report.get('pivot_kind') or '').strip()
		if pivot_kind not in StrategicPivotValidator.PIVOT_KINDS:
			errs.append(f'Unsupported pivot_kind: {pivot_kind!r}')
		return (errs, pivot_kind)
	# @used-by :meth:`StrategicPivotValidator.__check_paradigm_options()`
	@staticmethod
	def __validate_single_option(idx: int, opt: Any) -> tuple[str | None, str, bool]:
		bcls = str(opt.get('boundary_class') or '').strip() if isinstance(opt, Mapping) else ''
		rat = str(opt.get('rationale') or '').strip() if isinstance(opt, Mapping) else ''
		valid = isinstance(opt, Mapping) and bcls in ParadigmInvariantSpecification.BOUNDARY_CLASSES and StrategicPivotValidator.MIN_RATIONALE_CHARS <= len(rat) and isinstance(opt.get('selected'), bool)
		err = None if valid else f'paradigm_options[{idx}] requires valid boundary_class, bool selected, and rationale >= {StrategicPivotValidator.MIN_RATIONALE_CHARS} chars'
		return (err, bcls, bool(opt.get('selected')) if valid else False)
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.record_pivot()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_02_tier0_validator_checks_boundary_classes_ast_reuse_and_spec_under_50ms()`
	@staticmethod
	def validate(report: Any, *, pkg: Mapping[str, Any], pkg_sha: str, repo: Path | None=None) -> dict[str, Any]:
		t0 = time.perf_counter()
		errs, sel_cls = ([], None)
		if not isinstance(report, Mapping):
			errs.append('StrategicPivotReport must be a JSON object')
		else:
			hdr_errs, pivot_kind = StrategicPivotValidator.__validate_header(report, pkg_sha)
			errs.extend(hdr_errs)
			if pivot_kind in StrategicPivotValidator.PIVOT_KINDS:
				opt_errs, sel_cls = StrategicPivotValidator.__check_paradigm_options(report, pkg, pivot_kind)
				errs.extend(opt_errs)
				errs.extend(StrategicPivotValidator.__check_reuse_primitives(report, repo))
				errs.extend(StrategicPivotValidator.__check_spec_and_caps(report, pivot_kind))
				errs.extend(StrategicPivotValidator.__check_ruling(report, pkg, pivot_kind))
		return {'valid': not errs, 'errors': errs, 'selected_boundary_class': sel_cls, 'elapsed_ms': round((time.perf_counter() - t0) * 1000.0, 2)}
