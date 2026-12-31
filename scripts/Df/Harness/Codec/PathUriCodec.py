# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Core.Codec.FileUriCodec import FileUriCodec
import os
import re
_LOCAL_FILE_SCHEME_RE = re.compile(r'file:///+(?=[A-Za-z]:/)', re.IGNORECASE)
_STEP_OUTPUT_URI_RE = re.compile(r'file:///+([A-Za-z]:/[^\s"\'<>`]+?/\.system_generated/steps/\d+/output\.txt)')
# 2026-12-08 "Introduce PathUriCodec and migrate primary Harness path/URI consumers": https://github.com/dmitry-ai/harness/issues/623
class PathUriCodec:
	CYGDRIVE_RE = re.compile(r'^/(?:cygdrive|mnt)/([a-zA-Z])(?:/(.*))?$')
	# @used-by :func:`Df.Harness.lib.completion_child_trace._collect_following_outputs()`
	# @used-by :meth:`Df.Harness.Platform.Antigravity.TurnScanner.TurnScanner.__record_step_output_reads()`
	@staticmethod
	def iter_step_output_paths(text: str) -> list[str]:
		return [m.group(1).replace('\\', '/') for m in _STEP_OUTPUT_URI_RE.finditer(text or '')]
	# @used-by :func:`Df.Harness.lib.uri.dfh_local_uri_to_path()`
	# @used-by :meth:`Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.__resolve_exec_cwd()`
	# @used-by :meth:`Df.Harness.Meta.Blocks.Blocks.__uri_matches_target()`
	# @used-by :meth:`Df.Harness.Tdd.Enforcement.Enforcement.__normalize_cwd()`
	@staticmethod
	def local_uri_to_path(value: Any, *, require_absolute: bool=False) -> Path:
		raw = os.fspath(value) if isinstance(value, os.PathLike) else value
		if (not isinstance(raw, str)) or (not raw):
			raise ValueError('Missing workspace path')
		if 'file:' == raw[:5].casefold():
			raw = FileUriCodec.decode_file_uri(raw)
		raw = FileUriCodec.strip_win_extended_prefix(raw)
		if require_absolute and (not Path(raw).is_absolute()):
			raise ValueError('Workspace path must be absolute')
		return Path(FileUriCodec.strip_win_extended_prefix(str(Path(raw).resolve())))
	# @used-by :meth:`Df.Harness.App.AppAspectPreToolGate.AppAspectPreToolGate.__decode_path()`
	# @used-by :meth:`Df.Harness.Git.HostPathNormalizer.HostPathNormalizer.normalize()`
	# @used-by :meth:`Df.Harness.Git.MainCheckoutMutationSpecification.MainCheckoutMutationSpecification.normalize_host_path_str()`
	# @used-by :meth:`Df.Harness.Policy.DenialPolicyRefresher.DenialPolicyRefresher.__decode_root()`
	@staticmethod
	def normalize_host_path(value: str | Path) -> Path:
		raw = str(value).strip('\r\n')
		m = PathUriCodec.CYGDRIVE_RE.match(raw.replace('\\', '/'))
		if None is m:
			r = Path(raw)
		else:
			drive = m.group(1).upper()
			rest = m.group(2) or ''
			r = Path(f'{drive}:/{rest}')
		return r
	# @used-by :func:`Df.Harness.lib.journal.dfh_strip_local_file_scheme()`
	# @used-by :func:`Df.Harness.lib.journal_core.dfh_strip_local_file_scheme()`
	@staticmethod
	def strip_local_file_scheme(text: str) -> str:
		return _LOCAL_FILE_SCHEME_RE.sub('', text or '').rstrip('\r\n ')
