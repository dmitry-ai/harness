# 2026-12-29 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Gate.NonPyCodeStyleSpecification import NonPyCodeStyleSpecification
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
import re
# 2026-12-29
# "Delegate Magento clean-core and upstream-patch TDD exemptions via AppRegistry and index-only staged checks":
# https://github.com/dmitry-ai/harness/issues/1228
class MagentoDiffClassifier:
	__DATA_PATCH_RE = re.compile(r'\bimplements\b[^{]*\bDataPatchInterface\b')
	__WIN_ADAPTATION_NAMES = frozenset({'classesscanner.php', 'gd2.php', 'get.php', 'image.php', 'pluginlistgenerator.php', 'validator.php'})
	# 2026-12-29
	# "Enforce semantic unit-test quality gate and exempt one-shot Magento DataPatches":
	# https://github.com/dmitry-ai/harness/issues/1235
	# @used-by :meth:`MagentoDiffClassifier.classify()`
	@classmethod
	def __is_one_shot_data_patch(cls, rel: str, content: str) -> bool:
		low = rel.lower()
		return '/setup/patch/data/' in f'/{low}' and low.endswith('.php') and (not CodeClassifier.is_test_file(rel)) and bool(cls.__DATA_PATCH_RE.search(content))
	# 2026-12-29
	# "Delegate Magento clean-core and upstream-patch TDD exemptions via AppRegistry and index-only staged checks":
	# https://github.com/dmitry-ai/harness/issues/1228
	# @used-by :meth:`MagentoDiffClassifier.classify()`
	@staticmethod
	def __load(symbol: str):
		try:
			r = AppRegistry.load_symbol('magento', symbol)
		except (AttributeError, ImportError, KeyError, OSError, ValueError):
			r = None
		return r
	# 2026-12-29
	# "Delegate Magento clean-core and upstream-patch TDD exemptions via AppRegistry and index-only staged checks":
	# https://github.com/dmitry-ai/harness/issues/1228
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.__classify_modified_text()`
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.classify_git_range()`
	# @used-by :meth:`Df.Harness.Tdd.DiffExecutability.DiffExecutability.classify_text_diff()`
	# @used-by tests/121–140/129.py::T129::t10
	# @used-by tests/121–140/129.py::T129::t8
	@classmethod
	def classify(cls, path: str | Path, diff: tuple[str | None, str | None], repo_root: Path | None, project_root: Path | None=None) -> str | None:
		r: str | None = None
		if None is not diff[1] and None is not repo_root:
			p, root = (Path(path), Path(repo_root).resolve())
			rel = p.resolve().relative_to(root).as_posix() if p.is_absolute() and p.resolve().is_relative_to(root) else p.as_posix()
			if cls.__is_one_shot_data_patch(rel, diff[1]):
				r = 'one_shot_data_patch'
			elif p.name.lower() in cls.__WIN_ADAPTATION_NAMES and None is not (cat := cls.__load('win_adaptation_catalog')) and cat.matches_store_adaptation(repo_root, path, diff, project_root=project_root):
				r = 'canonical_win_adaptation'
			elif NonPyCodeStyleSpecification.is_upstream_magento_core_path(root, rel) and None is not (spec := cls.__load('core_patch_spec')):
				r = spec.classify_store_diff(root, rel, diff, project_root=project_root)
		return r
