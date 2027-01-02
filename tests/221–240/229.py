# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
from Df.Harness.Hook.PostToolDeltaHook import PostToolDeltaHook
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
import atexit
import check_post_tool_delta
import json
import os
import post_tool_nul_cleanup
import shutil
import stat
import tempfile
import unittest
# 2026-12-31
# "Clean stray Windows nul files in PostToolDeltaHook": https://github.com/dmitry-ai/harness/issues/1556
class T229(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t229_')).resolve()
	_WARM = (FreestyleReadOnlyGuard, IssueFirstPreToolReceipt, PostToolDeltaHook.evaluate({}), check_post_tool_delta.evaluate_post_tool_payload({}))
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Clean stray Windows nul files in PostToolDeltaHook":
	# https://github.com/dmitry-ai/harness/issues/1556
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		cases = (('run_command', {'CommandLine': 'echo hi'}), ('bash', {'command': 'echo hi'}), ('exec_command', {'cmd': 'echo hi'}), ('exec', {'command': 'echo hi'}), ('shell', json.dumps({'command': 'echo hi'})))
		with patch.object(FreestyleReadOnlyGuard, 'is_fast_path_payload', return_value=True):
			for idx, (tool, args) in enumerate(cases):
				d = self._TMP / f't1_{idx}'
				d.mkdir(exist_ok=True)
				keep, nul_p = (d / 'keep.txt', self._make_nul(d))
				keep.write_text('ok', encoding='utf-8')
				try:
					self.assertEqual({}, PostToolDeltaHook.evaluate({'cwd': str(d), 'toolCall': {'args': args, 'id': f'tc-{idx}', 'name': tool}}))
					self.assertFalse(self._exists_raw(nul_p), tool)
					self.assertTrue(keep.is_file(), tool)
				finally:
					self._drop_raw(nul_p)
	# 2026-12-31
	# "Clean stray Windows nul files in PostToolDeltaHook":
	# https://github.com/dmitry-ai/harness/issues/1556
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		base = self._TMP / 't2_base'
		sub = base / 'nested'
		sub.mkdir(parents=True, exist_ok=True)
		drv, rest = (sub.drive.rstrip(':').lower(), sub.as_posix().split(':', 1)[1])
		cyg, uri2 = (f'/cygdrive/{drv}{rest}', f'file://{sub.as_posix()}')
		with patch.object(FreestyleReadOnlyGuard, 'is_fast_path_payload', return_value=True):
			for key, val in (('Cwd', str(sub)), ('DirectoryPath', uri2), ('cwd', cyg), ('workdir', 'nested')):
				nul_b, nul_s = (self._make_nul(base), self._make_nul(sub))
				try:
					PostToolDeltaHook.evaluate({'cwd': base.as_uri(), 'toolCall': {'args': {'CommandLine': 'echo a', key: val}, 'name': 'bash'}})
					self.assertFalse(self._exists_raw(nul_b), key)
					self.assertFalse(self._exists_raw(nul_s), key)
				finally:
					self._drop_raw(nul_b)
					self._drop_raw(nul_s)
	# 2026-12-31
	# "Clean stray Windows nul files in PostToolDeltaHook":
	# https://github.com/dmitry-ai/harness/issues/1556
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		d = self._TMP / 't3_fs'
		turns = d / 'ꘖ/data/turns'
		turns.mkdir(parents=True, exist_ok=True)
		cid = '33333333-3333-4333-8333-000000000229'
		(turns / f'{cid}-active-context.json').write_text(json.dumps({'conversation_id': cid, 'role': 'primary', 'turns_dir': str(turns)}), encoding='utf-8')
		(turns / f'{cid}-freestyle.json').write_text(json.dumps({'conversation_id': cid, 'schema_version': 1, 'status': 'active'}), encoding='utf-8')
		loaded, real_imp = ([], __import__)
		# @used-by :meth:`T229.t3()`
		def _spy(name, *a, **k):
			if name.startswith(('Df', 'agent_tools')):
				loaded.append(name)
			return real_imp(name, *a, **k)
		for pay in ({'conversationId': cid, 'cwd': str(d), 'stepIdx': 2, 'toolCall': {'args': {'command': 'echo x'}, 'id': 'tc-fs', 'name': 'bash'}}, {'cwd': str(d), 'toolCall': {'args': {'CommandLine': 'echo y'}, 'name': 'run_command'}}):
			nul_p = self._make_nul(d)
			try:
				with patch('builtins.__import__', side_effect=_spy), patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': '', 'HARNESS_PATHS_FILE': ''}, clear=False):
					self.assertEqual({}, check_post_tool_delta.evaluate_post_tool_payload(pay))
				self.assertFalse(self._exists_raw(nul_p))
			finally:
				self._drop_raw(nul_p)
		self.assertEqual([], loaded)
	# 2026-12-31
	# "Clean stray Windows nul files in PostToolDeltaHook":
	# https://github.com/dmitry-ai/harness/issues/1556
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		d, rep_st = (self._TMP / 't4_real', os.stat_result((stat.S_IFLNK | 0o777, 0, 0, 1, 0, 0, 0, 0, 0, 0)))
		(sub := d / 'child').mkdir(parents=True, exist_ok=True)
		nul_p, real_lstat = (self._make_nul(sub), os.lstat)
		try:
			with patch('os.lstat', side_effect=lambda p, *a, **k: rep_st if str(p).rstrip('\\/').lower() == str(d).rstrip('\\/').lower() else real_lstat(p, *a, **k)), patch('os.unlink') as m_anc:
				post_tool_nul_cleanup.clean_args_stray_nul({}, {'cwd': str(sub)})
				m_anc.assert_not_called()
			with patch('os.unlink') as m_dot:
				post_tool_nul_cleanup.clean_args_stray_nul({'workdir': '../child'}, {'cwd': str(d)})
				m_dot.assert_not_called()
			with patch.object(FreestyleReadOnlyGuard, 'is_fast_path_payload', return_value=False), patch.object(post_tool_nul_cleanup, 'clean_args_stray_nul', side_effect=RuntimeError('boom')), patch.object(IssueFirstPreToolReceipt, 'record_post_tool_call') as m_rec:
				self.assertTrue({} == PostToolDeltaHook.evaluate({'cwd': str(sub), 'toolCall': {'args': {'CommandLine': 'echo x'}, 'id': 'tc-4', 'name': 'run_command'}}) and 1 == m_rec.call_count)
			with patch('os.name', 'posix'), patch('os.unlink') as m_pos:
				post_tool_nul_cleanup.clean_args_stray_nul({}, {'cwd': str(sub)})
				m_pos.assert_not_called()
		finally:
			self._drop_raw(nul_p)
	# 2027-01-02
	# "Route check_post_tool_delta fast-path turns and pointers to V3 contours":
	# https://github.com/dmitry-ai/harness/issues/1709
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		d = self._TMP / 't5_v3'
		turns, ptr_dir = (d / 'ꘖ/Ⰿ/♕/turns', d / 'ꘖ/♺/active-turns')
		turns.mkdir(parents=True, exist_ok=True)
		ptr_dir.mkdir(parents=True, exist_ok=True)
		(d / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
		(d / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"fs_version":3,"profile":"v3_software","version":1}\n', encoding='utf-8')
		cid = '55555555-5555-4555-8555-000000000229'
		(ptr_dir / f'{cid}.json').write_text(json.dumps({'conversation_id': cid, 'role': 'primary', 'turns_dir': str(turns)}), encoding='utf-8')
		(turns / f'{cid}-freestyle.json').write_text(json.dumps({'conversation_id': cid, 'schema_version': 1, 'status': 'active'}), encoding='utf-8')
		with patch.dict(os.environ, {'HARNESS_EXECUTION_RECEIPTS_DIR': '', 'HARNESS_PATHS_FILE': ''}, clear=False):
			self.assertEqual(turns, check_post_tool_delta._fast_turns_dir(str(d)))
			self.assertFalse(check_post_tool_delta._should_dispatch({'conversationId': cid, 'cwd': str(d), 'stepIdx': 2, 'toolCall': {'args': {'command': 'echo x'}, 'id': 'tc-v3', 'name': 'bash'}}))
			(d / 'ꘖ/Ⰿ/♕/paths.json').write_text('{"fs_version":3,"paths":{"turns_dir":"custom"},"version":1}\n', encoding='utf-8')
			self.assertIsNone(check_post_tool_delta._fast_turns_dir(str(d)))
	# 2026-12-31
	# "Clean stray Windows nul files in PostToolDeltaHook":
	# https://github.com/dmitry-ai/harness/issues/1556
	# @used-by :meth:`T229.t1()`
	# @used-by :meth:`T229.t2()`
	# @used-by :meth:`T229.t3()`
	# @used-by :meth:`T229.t4()`
	@staticmethod
	def _drop_raw(raw_p: str) -> None:
		try:
			os.unlink(raw_p)
		except OSError:
			pass
	# 2026-12-31
	# "Clean stray Windows nul files in PostToolDeltaHook":
	# https://github.com/dmitry-ai/harness/issues/1556
	# @used-by :meth:`T229.t1()`
	# @used-by :meth:`T229.t2()`
	# @used-by :meth:`T229.t3()`
	@staticmethod
	def _exists_raw(raw_p: str) -> bool:
		try:
			os.lstat(raw_p)
			r = True
		except OSError:
			r = False
		return r
	# 2026-12-31
	# "Clean stray Windows nul files in PostToolDeltaHook":
	# https://github.com/dmitry-ai/harness/issues/1556
	# @used-by :meth:`T229.t1()`
	# @used-by :meth:`T229.t2()`
	# @used-by :meth:`T229.t3()`
	# @used-by :meth:`T229.t4()`
	@staticmethod
	def _make_nul(d: Path) -> str:
		raw = f'\\\\?\\{d.resolve()}\\nul' if 'nt' == os.name else str(d.resolve() / 'nul')
		with open(raw, 'wb') as fh:
			fh.write(b'stray')
		return raw
