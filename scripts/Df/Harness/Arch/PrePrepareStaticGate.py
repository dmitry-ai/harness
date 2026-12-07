# 2026-12-07 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-07 "Add Tier-0 static preflight and transitive impact manifest to arch-prepare": https://github.com/dmitry-ai/harness/issues/571
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from typing import Any
import ast
import re
from Df.Harness.Arch.ImpactManifestBuilder import ImpactManifestBuilder
from Df.Harness.Arch.SpecValidator import SpecValidator
class PrePrepareStaticGate:
	__EMPTY_MANIFEST: dict[str, Any] = {'targets': [], 'direct_consumers': [], 'transitive_consumers': [], 'dependency_order': [], 'cycle_nodes': [], 'unmentioned_direct_consumers': [], 'breaking_symbol_changes': [], 'omitted_breaking_consumers': []}
	__PY_TOKEN_RE = re.compile(r'`([^`\r\n]+\.py)`')
	# @used-by :meth:`PrePrepareStaticGate.__filter_python_modules()`
	@staticmethod
	def __check_python_file(repo_p: Path, rel: str) -> tuple[str | None, bool]:
		fpath = repo_p / rel
		err: str | None = None
		syntax_err = False
		if rel.endswith('.py') and fpath.is_file():
			try:
				tree = ast.parse(fpath.read_text(encoding='utf-8', errors='replace'), filename=rel)
			except SyntaxError as exc:
				syntax_err = True
				err = f'AST_SYNTAX_ERROR: {rel}:{exc.lineno or 0} {exc.msg}'
			else:
				if PrePrepareStaticGate.__requires_single_class(rel):
					classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
					stem = Path(rel).stem
					if [stem] != classes:
						err = f'SINGLE_CLASS_MODULE_VIOLATION: {rel} must define exactly one top-level class named {stem}, found {classes}'
		return (err, syntax_err)
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __effective_targets(repo: Path | None, target_rels: Sequence[str], spec_text: str | None) -> list[str]:
		found = {str(x).strip().replace('\\', '/').lstrip('./') for x in target_rels if str(x).strip()}
		if (not found) and None is not repo and spec_text:
			repo_p = Path(repo).resolve()
			for raw in PrePrepareStaticGate.__PY_TOKEN_RE.findall(spec_text):
				rel = raw.strip().replace('\\', '/').lstrip('./')
				if rel and (not rel.startswith(('tests/', '\ua616/', '\ua66e/'))) and (repo_p / rel).is_file():
					found.add(rel)
		return sorted(found)
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __filter_impact_consumers(repo: Path | None, targets: list[str], spec_text: str | None, has_syntax_err: bool) -> tuple[list[str], dict[str, Any]]:
		if has_syntax_err or None is repo or (not targets):
			r: tuple[list[str], dict[str, Any]] = ([], {k: list(v) for k, v in PrePrepareStaticGate.__EMPTY_MANIFEST.items()})
		else:
			manifest = ImpactManifestBuilder(repo).build(targets, spec_text=spec_text)
			omitted = manifest.get('omitted_breaking_consumers') or []
			if omitted:
				syms = ', '.join(sorted({f"{c['file']}:{c['symbol']}" for c in manifest.get('breaking_symbol_changes') or ()}))
				cons = ', '.join(omitted)
				errs = [f'OMITTED_BREAKING_CONSUMER: Breaking export change(s) ({syms}) omit direct production consumer(s) from files/spec: {cons}']
			else:
				errs = []
			r = (errs, manifest)
		return r
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __filter_python_modules(repo: Path | None, targets: list[str]) -> tuple[list[str], bool]:
		errs: list[str] = []
		has_syntax = False
		if None is not repo:
			repo_p = Path(repo).resolve()
			for rel in targets:
				err, syn = PrePrepareStaticGate.__check_python_file(repo_p, rel)
				if None is not err:
					errs.append(err)
				if syn:
					has_syntax = True
		return (errs, has_syntax)
	# @used-by :meth:`PrePrepareStaticGate.check()`
	@staticmethod
	def __filter_spec(kind: str, spec_text: str | None, spec_validation: dict[str, Any] | None) -> list[str]:
		errs: list[str] = []
		if 'design' == kind or ('code_diff' == kind and None is not spec_text):
			res = spec_validation if None is not spec_validation else SpecValidator().validate(spec_text or '', require_full_fields=True)
			if (not res.get('valid')) or (not res.get('participants')):
				details = '; '.join((f"{it['code']}: {it['message']}" for it in res.get('issues') or ())) or 'empty declared_participants'
				errs.append(f'SPEC_FIELDS_INCOMPLETE: {details}')
		return errs
	# @used-by :meth:`PrePrepareStaticGate.__check_python_file()`
	@staticmethod
	def __requires_single_class(rel: str) -> bool:
		parts = Path(rel).parts
		return rel.startswith(('scripts/Df/Harness/', 'Df/Harness/')) and 'lib' not in parts and '__init__.py' != Path(rel).name
	# @used-by :meth:`PrePrepareStaticGate.validate()`
	@staticmethod
	def check(kind: str, *, spec_text: str | None=None, repo: Path | None=None, target_rels: Sequence[str]=(), spec_validation: dict[str, Any] | None=None) -> dict[str, Any]:
		violations = PrePrepareStaticGate.__filter_spec(kind, spec_text, spec_validation)
		targets = PrePrepareStaticGate.__effective_targets(repo, target_rels, spec_text)
		mod_errs, has_syntax = PrePrepareStaticGate.__filter_python_modules(repo, targets)
		violations.extend(mod_errs)
		imp_errs, manifest = PrePrepareStaticGate.__filter_impact_consumers(repo, targets, spec_text, has_syntax)
		violations.extend(imp_errs)
		return {'valid': not violations, 'violations': violations, 'impact_manifest': manifest}
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	@staticmethod
	def validate(kind: str, *, spec_text: str | None=None, repo: Path | None=None, target_rels: Sequence[str]=(), spec_validation: dict[str, Any] | None=None) -> dict[str, Any]:
		res = PrePrepareStaticGate.check(kind, spec_text=spec_text, repo=repo, target_rels=target_rels, spec_validation=spec_validation)
		if not res['valid']:
			raise ValueError('PRE-PREPARE-STATIC-GATE: ' + '; '.join(res['violations']))
		return res['impact_manifest']
