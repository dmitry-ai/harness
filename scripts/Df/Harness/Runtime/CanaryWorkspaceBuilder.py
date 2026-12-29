# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Callable, Mapping, Sequence
from contextlib import closing
from pathlib import Path
from typing import Any
import hashlib
import json
import sqlite3
import subprocess
# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
class CanaryWorkspaceBuilder:
	CANARY_CID = '11111111-2222-4333-8444-555555555555'
	CANARY_SEED_TEST_SOURCE = '# 2026-12-25 "Canary": https://github.com/example/canary/issues/1\nimport unittest\nclass T1(unittest.TestCase):\n\t# 2026-12-25 "Canary": https://github.com/example/canary/issues/1\n\tdef t1(self):\n\t\tself.assertEqual(1, 1)\n'
	CANARY_TEST_REL = 'tests/1\u201320/1.py'
	CANARY_TEST_SOURCE = '# 2026-12-25 Dmitrii Fediuk https://github.com/dmitrii-fediuk\nimport unittest\n# 2026-12-25 "Canary": https://github.com/example/canary/issues/1\nclass T2(unittest.TestCase):\n\t# 2026-12-25 "Canary": https://github.com/example/canary/issues/1\n\tdef t1(self):\n\t\tself.assertEqual(1, len(str(1)))\n'
	CANARY_TURN_KEY = 'table'
	CANARY_WRITE_TEST_REL = 'tests/1\u201320/2.py'
	LARGE_PROD_SOURCE = 'VAL = 0\n' + ('# ballast ' + ('a' * 90) + '\n') * 12
	NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
	TABLE_ALLOW_POLICY: dict[str, Any] = {'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}, 'restrictions': {}}, 'policy_sha256': 'canary-table'}
	TABLE_EMPTY_POLICY: dict[str, Any] = {'effective': {'grants': {}, 'restrictions': {}}, 'policy_sha256': 'canary-empty'}
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_validate_staged_release()`
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_run_hook_spec_canary()`
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_run_large_transcript_latency_canary()`
	# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.__run_pre_tool_probe()`
	# @used-by tests/61–80/72.py::T72::t1
	# @used-by tests/61–80/72.py::T72::t10
	# @used-by tests/61–80/72.py::T72::t11
	# @used-by tests/61–80/72.py::T72::t2
	# @used-by tests/61–80/72.py::T72::t5
	# @used-by tests/61–80/72.py::T72::t8
	def __init__(self, base_dir: Path, *, git_bin: str='git', git_fn: Callable | None=None) -> None:
		self.__base = Path(base_dir).resolve()
		self.__base.mkdir(parents=True, exist_ok=True)
		self.__git_bin = git_bin or 'git'
		self.__git_fn = git_fn
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.build_small_scenario()`
	def __build_small_rows(self, repo: Path, test_f: Path, n_files: int) -> tuple[list[dict[str, Any]], int]:
		rows: list[dict[str, Any]] = [{'content': 'Canary multi-commit turn', 'step_index': 0, 'type': 'USER_INPUT'}]
		step, batch = (1, max(1, (n_files + 2) // 3))
		for c_idx in range(3):
			start_i, end_i = (c_idx * batch, min(n_files, (c_idx + 1) * batch))
			if start_i >= end_i:
				break
			rows.extend(self.__red_test_rows(test_f, step))
			batch_rows, step = self.__commit_small_batch(repo, c_idx, (start_i, end_i), step + 4)
			rows.extend(batch_rows)
		rows.extend(self.__red_test_rows(test_f, step))
		return (rows, step + 4)
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.__build_small_rows()`
	def __commit_small_batch(self, repo: Path, c_idx: int, bounds: tuple[int, int], step: int) -> tuple[list[dict[str, Any]], int]:
		rows: list[dict[str, Any]] = []
		for i in range(bounds[0], bounds[1]):
			fp = repo / f'src/m_{i:02d}.py'
			fp.parent.mkdir(parents=True, exist_ok=True)
			fp.write_text(f'VAL = {i}\n', encoding='utf-8')
			rows.extend(({'step_index': step, 'tool_calls': [{'args': {'Path': json.dumps(str(fp))}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Created file.', 'step_index': step + 1, 'type': 'GENERIC'}))
			step += 2
		self.__git(repo, 'add', '.')
		self.__git(repo, 'commit', '--no-verify', '-m', f'c{c_idx}')
		rows.extend(({'step_index': step, 'tool_calls': [{'args': {'CommandLine': json.dumps(f'git -C "{repo}" commit -m c{c_idx}')}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}, {'content': 'Command exited with code 0.\n[main 1111111] ok\n', 'step_index': step + 1, 'type': 'GENERIC'}))
		return (rows, step + 2)
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.__commit_small_batch()`
	# @used-by :meth:`CanaryWorkspaceBuilder.__init_canary_repo()`
	# @used-by :meth:`CanaryWorkspaceBuilder.build_large_scenario()`
	def __git(self, repo: Path, *args: str) -> None:
		if None is not self.__git_fn:
			self.__git_fn(repo, *args)
		else:
			subprocess.run([self.__git_bin, '--no-optional-locks', '-C', str(repo), *args], stdin=subprocess.DEVNULL, capture_output=True, check=True, timeout=30, creationflags=self.NO_WINDOW)
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.build_large_scenario()`
	# @used-by :meth:`CanaryWorkspaceBuilder.build_small_scenario()`
	def __init_canary_repo(self, name: str, config_extra: str) -> tuple[Path, Path, Path]:
		repo = self.__base / name
		tdir = repo / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		self.__git(repo, 'init', '-b', 'main')
		self.__append_git_config(repo, config_extra)
		test_f = repo / self.CANARY_TEST_REL
		test_f.parent.mkdir(parents=True, exist_ok=True)
		test_f.write_text(self.CANARY_SEED_TEST_SOURCE, encoding='utf-8')
		return (repo, tdir, test_f)
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_run_hook_spec_canary()`
	# @used-by tests/61–80/72.py::T72::t11
	# @used-by tests/61–80/72.py::T72::t2
	def build_hook_spec_scenario(self, staging: Path) -> dict[str, Any]:
		cid = self.CANARY_CID
		proj = self.__base / 'canary_proj'
		tdir = proj / '\ua616/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		backend = self.__base / 'ag_backend'
		log = self.__seed_antigravity_dbs(backend, cid, include_summaries=True)
		log.write_text(json.dumps({'content': 'canary', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n', encoding='utf-8')
		ident = ['antigravity', str(backend.resolve()), cid, f'ag-{cid}-0']
		key = hashlib.sha256((json.dumps(ident, ensure_ascii=False, indent=2) + '\n').encode('utf-8')).hexdigest()[:40]
		(tdir / f'{key}.json').write_text(json.dumps({'conversation_id': cid, 'key': key, 'native_start_step': 0, 'native_turn_id': f'ag-{cid}-0', 'status': 'open'}), encoding='utf-8')
		return {'base': str(self.__base), 'cid': cid, 'log': str(log), 'mode': 'hook_spec', 'proj': str(proj), 'staging': str(Path(staging).resolve()), 'turn_key': key}
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_run_large_transcript_latency_canary()`
	# @used-by tests/61–80/72.py::T72::t1
	# @used-by tests/61–80/72.py::T72::t5
	# @used-by tests/61–80/72.py::T72::t8
	def build_large_scenario(self, staging: Path, budget: Mapping[str, Any], *, runs: int=3, target_bytes: int=2_500_000) -> dict[str, Any]:
		repo, tdir, test_f = self.__init_canary_repo('canary_repo', '[user]\n\temail = c@example.com\n\tname = Canary\n[remote "origin"]\n\turl = https://github.com/example/canary.git\n')
		ev = repo / '\ua616/KB/Evidence/GitHub/example__canary/issue-1.json'
		ev.parent.mkdir(parents=True, exist_ok=True)
		ev.write_text(json.dumps({'number': 1, 'repo': 'example/canary', 'state': 'open', 'title': 'Canary', 'url': 'https://github.com/example/canary/issues/1'}), encoding='utf-8')
		prod_f = repo / 'src/m_00.py'
		prod_f.parent.mkdir(parents=True, exist_ok=True)
		prod_f.write_text(self.LARGE_PROD_SOURCE, encoding='utf-8')
		self.__git(repo, 'add', self.CANARY_TEST_REL, 'src/m_00.py')
		self.__git(repo, 'commit', '--no-verify', '-m', 'init')
		backend = self.__base / 'ag_backend'
		tx = self.__seed_antigravity_dbs(backend, self.CANARY_CID, include_summaries=False)
		lines, step = self.__build_large_rows(repo, test_f, prod_f, target_bytes)
		tx.write_text(''.join(lines), encoding='utf-8')
		self.__seed_rule_read_digest(tdir, self.CANARY_TURN_KEY)
		return {'budget': dict(budget), 'idx_dirs': [str(self.__base), str(tx.parent), str(tdir)], 'mode': 'large', 'next_step': step, 'prod_file': str(prod_f), 'repo': str(repo), 'runs': max(1, int(runs)), 'staging': str(Path(staging).resolve()), 'transcript': str(tx), **self.__large_payloads(repo, tx, backend, tdir)}
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.__run_pre_tool_probe()`
	# @used-by tests/61–80/72.py::T72::t1
	# @used-by tests/61–80/72.py::T72::t10
	def build_small_scenario(self, staging: Path, budget: Mapping[str, Any], *, committed_files: int=20) -> dict[str, Any]:
		repo, tdir, test_f = self.__init_canary_repo('canary_repo', '[user]\n\temail = c@example.com\n\tname = Canary\n')
		rows, step = self.__build_small_rows(repo, test_f, committed_files)
		tx = self.__base / 'transcript_full.jsonl'
		tx.write_text(''.join((json.dumps(r) + '\n' for r in rows)), encoding='utf-8')
		return {'budget': dict(budget), 'idx_dirs': [str(self.__base), str(tdir)], 'mode': 'small', 'next_step': step, 'repo': str(repo), 'staging': str(Path(staging).resolve()), 'test_file': str(test_f), 'transcript': str(tx), **self.__small_payloads(repo, tx)}
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_validate_staged_release()`
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_run_hook_spec_canary()`
	# @used-by :func:`Df.Harness.lib.snapshot_canary_ops.dfh_run_large_transcript_latency_canary()`
	# @used-by :meth:`Df.Harness.Runtime.CanaryProbe.CanaryProbe.__run_pre_tool_probe()`
	# @used-by tests/61–80/72.py::T72::t1
	# @used-by tests/61–80/72.py::T72::t10
	# @used-by tests/61–80/72.py::T72::t11
	def write_spec(self, spec: Mapping[str, Any], filename: str='spec.json') -> Path:
		target = self.__base / filename
		target.write_text(json.dumps(spec, ensure_ascii=False, sort_keys=True), encoding='utf-8')
		return target
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.__init_canary_repo()`
	@staticmethod
	def __append_git_config(repo: Path, extra: str) -> None:
		cfg = repo / '.git/config'
		cfg.write_text(cfg.read_text(encoding='utf-8') + extra, encoding='utf-8')
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.build_large_scenario()`
	@classmethod
	def __build_large_rows(cls, repo: Path, test_f: Path, prod_f: Path, target_b: int) -> tuple[list[str], int]:
		lines = [
			json.dumps({'content': 'Large transcript canary for https://github.com/example/canary/issues/1', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n',
			json.dumps({'step_index': 1, 'tool_calls': [{'args': {'CommandLine': json.dumps('python scripts/df_github_issue.py fetch --repo example/canary --issue 1')}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'}) + '\n',
			json.dumps({'content': 'Command exited with code 0.\n' + json.dumps({'action': 'fetch', 'html_url': 'https://github.com/example/canary/issues/1', 'number': 1, 'ok': True, 'repo': 'example/canary', 'state': 'open'}) + '\n', 'step_index': 2, 'type': 'GENERIC'}) + '\n',
		]
		blob = ('tool output line ' + ('x' * 110) + '\n') * 128
		total, step = (sum((len(x.encode('utf-8')) for x in lines)), 3)
		while total < target_b:
			p_ln = cls.__large_step_line(repo, prod_f, step)
			g_ln = json.dumps({'content': blob, 'step_index': step + 1, 'type': 'GENERIC'}) + '\n'
			lines.extend((p_ln, g_ln))
			total += len(p_ln.encode('utf-8')) + len(g_ln.encode('utf-8'))
			step += 2
		lines.extend((json.dumps(r) + '\n' for r in cls.__red_test_rows(test_f, step)))
		return (lines, step + 4)
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.build_large_scenario()`
	@classmethod
	def __large_payloads(cls, repo: Path, tx: Path, backend: Path, tdir: Path) -> dict[str, Any]:
		common = {'conversationId': cls.CANARY_CID, 'cwd': str(repo), 'transcriptPath': str(tx)}
		code_src = '# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk\n# 2026-12-25 "Canary": https://github.com/example/canary/issues/1\n# @used-by :mod:`m_next`\ndef value() -> int:\n\treturn 1\n'
		table_md = '# 1. Table\n\nSummary.  \n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n'
		grant = {'allow_policy': dict(cls.TABLE_ALLOW_POLICY), 'backend': str(backend), 'cid': cls.CANARY_CID, 'empty_policy': dict(cls.TABLE_EMPTY_POLICY), 'repo': str(repo), 'turn_key': cls.CANARY_TURN_KEY, 'turns_dir': str(tdir), 'tx': str(tx)}
		return {'code_payload': {**common, 'toolCall': {'args': {'Content': code_src, 'Path': str(repo / 'src/m_next.py')}, 'name': 'write_file'}}, 'policy_grant': grant, 'scratch_payload': {**common, 'toolCall': {'args': {'Content': 'Answer.  \n', 'Path': str(repo / '\ua616/data/scratch/answer-canary.md')}, 'name': 'write_file'}}, 'table_payload': {**common, 'toolCall': {'args': {'Content': table_md, 'Path': str(repo / '\ua616/data/scratch/answer-table.md')}, 'name': 'write_file'}}}
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.__build_large_rows()`
	@staticmethod
	def __large_step_line(repo: Path, prod_f: Path, step: int) -> str:
		kind = step % 6
		if 3 == kind:
			args: dict[str, Any] = {'Content': CanaryWorkspaceBuilder.LARGE_PROD_SOURCE, 'Path': str(prod_f)}
			tool = 'write_file'
		elif 5 == kind:
			args = {'Content': 'S = 1\n', 'Path': str(repo / 'src/small.py')}
			tool = 'write_file'
		else:
			args = {'CommandLine': json.dumps('git status --short')}
			tool = 'run_command'
		return json.dumps({'step_index': step, 'tool_calls': [{'args': args, 'name': tool}], 'type': 'PLANNER_RESPONSE'}) + '\n'
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.__build_large_rows()`
	# @used-by :meth:`CanaryWorkspaceBuilder.__build_small_rows()`
	@staticmethod
	def __red_test_rows(test_f: Path, step: int) -> tuple[dict[str, Any], ...]:
		return (
			{'step_index': step, 'tool_calls': [{'args': {'Path': json.dumps(str(test_f))}, 'name': 'write_file'}], 'type': 'PLANNER_RESPONSE'},
			{'content': 'Updated file.', 'step_index': step + 1, 'type': 'GENERIC'},
			{'step_index': step + 2, 'tool_calls': [{'args': {'CommandLine': json.dumps(f'python -m unittest "{test_f}"')}, 'name': 'run_command'}], 'type': 'PLANNER_RESPONSE'},
			{'content': 'Command exited with code 1.\nFAIL\n', 'step_index': step + 3, 'type': 'GENERIC'},
		)
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.build_hook_spec_scenario()`
	# @used-by :meth:`CanaryWorkspaceBuilder.build_large_scenario()`
	@staticmethod
	def __seed_antigravity_dbs(backend: Path, cid: str, *, include_summaries: bool) -> Path:
		(backend / 'conversations').mkdir(parents=True, exist_ok=True)
		log = backend / 'brain' / cid / '.system_generated/logs/transcript_full.jsonl'
		log.parent.mkdir(parents=True, exist_ok=True)
		if include_summaries:
			with closing(sqlite3.connect(backend / 'conversation_summaries.db')) as c1:
				c1.execute('CREATE TABLE conversation_summaries(conversation_id TEXT, parent_conversation_id TEXT)')
				c1.execute('INSERT INTO conversation_summaries VALUES(?, ?)', (cid, ''))
				c1.commit()
		with closing(sqlite3.connect(backend / 'conversations' / f'{cid}.db')) as c2:
			c2.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER)')
			c2.execute('INSERT INTO steps VALUES(0, 14, 3)')
			c2.commit()
		return log
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.build_large_scenario()`
	@staticmethod
	def __seed_rule_read_digest(tdir: Path, turn_key: str) -> None:
		fp = tdir / 'read-digests' / f'{turn_key}-rules.json'
		fp.parent.mkdir(parents=True, exist_ok=True)
		fp.write_text(json.dumps({'checkpoint_watermark': 0, 'rule_reads': {'rules/11-code-formatting.md': 0}, 'turn_key': turn_key}), encoding='utf-8')
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :meth:`CanaryWorkspaceBuilder.build_small_scenario()`
	@classmethod
	def __small_payloads(cls, repo: Path, tx: Path) -> dict[str, Any]:
		code = [{'cwd': str(repo), 'toolCall': {'args': {'Content': cls.CANARY_TEST_SOURCE, 'Path': str(repo / cls.CANARY_WRITE_TEST_REL)}, 'name': 'write_file'}, 'transcriptPath': str(tx)}, {'cwd': str(repo), 'toolCall': {'args': {'Content': 'X = 1\n', 'Path': str(repo / 'src/m_next.py')}, 'name': 'write_file'}, 'transcriptPath': str(tx)}]
		scratch = [{'cwd': str(repo), 'toolCall': {'args': {'Content': 'Answer.  \n', 'Path': str(repo / '\ua616/data/scratch/answer-canary.md')}, 'name': 'write_file'}, 'transcriptPath': str(tx)}, {'cwd': str(repo), 'toolCall': {'args': {'CommandLine': 'python scripts/harness.py answer-prepare . --response-file x.md'}, 'name': 'run_command'}, 'transcriptPath': str(tx)}]
		return {'code_payloads': code, 'scratch_payloads': scratch}
	# 2026-12-27 "Replace inline canary probes with CanaryWorkspaceBuilder and isolated runners": https://github.com/dmitry-ai/harness/issues/1041
	# @used-by :func:`Df.Harness.lib.runtime_snapshot_ops.dfh_validate_staged_release()`
	# @used-by tests/61–80/72.py::T72::t11
	# @used-by tests/61–80/72.py::T72::t2
	@staticmethod
	def build_release_validation_spec(staging: Path, canonical_primary: Path, entrypoints: Sequence[str]) -> dict[str, Any]:
		return {'canonical_primary': Path(canonical_primary).resolve().as_posix(), 'entrypoints': list(entrypoints), 'mode': 'validate_release', 'staging': str(Path(staging).resolve())}
