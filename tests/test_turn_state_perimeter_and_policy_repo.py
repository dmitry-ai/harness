# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# "Enforce turns state perimeter and locked ActiveTurnPointer policy projection":
# https://github.com/dmitry-ai/harness/issues/847
from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import json
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class TurnStatePerimeterAndPolicyRepoTests(unittest.TestCase):
	# @used-by :meth:`TurnStatePerimeterAndPolicyRepoTests.test_03_turn_policy_repository_and_active_pointer_projection_roundtrip()`
	@staticmethod
	def _make_turn_dirs(td: str) -> tuple[Path, Path, Path, Path, str, str]:
		root = Path(td).resolve()
		turns = root / '\ua616/data/turns'
		launcher = root / 'launcher/\ua616/data/turns'
		turns.mkdir(parents=True)
		launcher.mkdir(parents=True)
		tk, cid = ('turnkey123', 'cid-abc')
		st_path = turns / f'{tk}.json'
		st_path.write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
		return (root, turns, launcher, st_path, tk, cid)
	# @used-by :mod:`unittest`
	def test_01_file_tools_and_shell_bypasses_into_turns_dir_are_denied(self) -> None:
		from Df.Harness.Aspect.Checks.TurnStatePerimeterCheck import TurnStatePerimeterCheck
		from Df.Harness.Aspect.Stage import Stage
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Gate.JournalWriteGate import JournalWriteGate
		gate = JournalWriteGate()
		self.assertEqual('file3.turn_state_perimeter', TurnStatePerimeterCheck.ASPECT_ID)
		for tool, raw_p in (
			('write_file', 'C:/proj/\ua616/data/turns/abc.json'),
			('write_file', 'C:/proj/\ua616/data/scratch/../turns/abc.json'),
			('write_file', 'C:/proj/\ua616/data//turns/abc.json'),
			('edit_file', 'C:/proj/_/\ua616/data/turns/cid-active-context.json'),
		):
			err = gate.check(tool, {'Path': raw_p})
			self.assertIsNotNone(err, (tool, raw_p))
			tgt, ctx = StageAdapter.for_pre_tool({'toolCall': {'name': tool, 'args': {'Path': raw_p}}})
			viols = TurnStatePerimeterCheck().evaluate(ctx)
			self.assertEqual(1, len(viols))
			self.assertEqual('file3.turn_state_perimeter', viols[0].aspect_id)
		self.assertIsNone(gate.check('write_file', {'Path': 'C:/proj/\ua616/data/scratch/answer-abc.md'}))
		for cmd in (
			'python -c "open(\'\ua616/data/turns/k.json\', \'w\').write(\'{}\')"',
			'python -c "open(\'\\ua616/data/turns/k.json\', \'w\').write(\'{}\')"',
			'pwsh -Command "Set-Content \'\ua616/data/turns/k.json\' \'{}\'"',
			'mv tmp.json \ua616/data/turns/k.json',
			'mv tmp.json \ua616/data/scratch/../turns/k.json',
			'cp tmp.json \ua616/data/turns/k.json',
			'rm \ua616/data/turns/k.json',
			'echo "{}" > \ua616/data/turns/k.json',
			'find \ua616/data/turns -delete',
			'find \ua616/data/turns -name "*.json" -exec rm -f {} +',
			'git rm -f \ua616/data/turns/k.json',
			'git clean -fd \ua616/data/turns',
			'Get-ChildItem \ua616/data/turns | Remove-Item -Force',
			'ls \ua616/data/turns | ForEach-Object { Remove-Item $_.FullName }',
			'python /tmp/harness.py --evil \ua616/data/turns/k.json',
			'python /tmp/scripts/harness.py --evil \ua616/data/turns/k.json',
			'python evilscripts/harness.py --evil \ua616/data/turns/k.json',
			'> \ua616/data/turns/k.json',
			'>> \ua616/data/turns/k.json',
			'cd \ua616/data && > turns/k.json',
			'cd \ua616/data/turns && > k.json',
			'cd \ua616/data && rm turns/k.json',
			'Set-Location -Path:\ua616/data && rm turns/k.json',
			'(cd \ua616/data && rm turns/k.json)',
			'cat $(rm \ua616/data/turns/k.json)',
			'git status $(rm \ua616/data/turns/k.json)',
			'cat `rm \ua616/data/turns/k.json`',
			'p=\ua616/data/turns/k.json; echo {} > $p',
			'p=\ua616/data/turns/k.json; > $p',
			'a=\\u; b=a616; rm $a$b/data/turns/k.json',
			'a=\\u; b=a616; echo {} > ${a}${b}/data/turns/k.json',
			'$a="\\u"; $b="a616"; Remove-Item "$a$b/data/turns/k.json"',
			'dd if=/dev/null of=\ua616/data/turns/k.json',
			'Set-Content -Path:\ua616/data/turns/k.json {}',
			'git diff --output=\ua616/data/turns/k.json',
			'git -c core.fsmonitor="rm \ua616/data/turns/k.json" status',
			'python scripts/harness.py turn-begin . && rm \ua616/data/turns/k.json',
		):
			self.assertIsNotNone(gate.check('run_command', {'CommandLine': cmd}), cmd)
		self.assertIsNotNone(gate.check('run_command', {'CommandLine': 'rm k.json'}, {'cwd': 'C:/proj/\ua616/data/turns'}))
		for key in ('TargetFile', 'AbsolutePath', 'path'):
			self.assertIsNotNone(gate.check('write_file', {key: 'C:/proj/\ua616/data/turns/k.json'}), key)
	# @used-by :mod:`unittest`
	def test_02_sanctioned_harness_cli_and_readonly_commands_remain_allowed(self) -> None:
		from Df.Harness.Gate.JournalWriteGate import JournalWriteGate
		gate = JournalWriteGate()
		h_cli = (SCRIPTS / 'harness.py').as_posix()
		u_cli = (SCRIPTS / 'upwork_project.py').as_posix()
		for cmd in (
			f'python "{h_cli}" turn-begin "C:/proj" --conversation cid-1 --platform antigravity',
			f'python "{h_cli}" answer-prepare "C:/proj" --response-file "\ua616/data/scratch/answer-k.md" --consume-input',
			f'python "{u_cli}" journal-sync "C:/proj" --conversation cid-1',
			'cat \ua616/data/turns/k.json',
			'ls \ua616/data/turns',
			'git --no-optional-locks status',
		):
			self.assertIsNone(gate.check('run_command', {'CommandLine': cmd}), cmd)
	# @used-by :mod:`unittest`
	def test_03_turn_policy_repository_and_active_pointer_projection_roundtrip(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Policy.ActivePolicyProjection import ActivePolicyProjection
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		with tempfile.TemporaryDirectory() as td:
			root, turns, launcher, st_path, tk, cid = self._make_turn_dirs(td)
			ptr_doc = {'canon_root': str(root), 'conversation_id': cid, 'launcher_turns_dir': str(launcher), 'native_start_step': 0, 'role': 'primary', 'turn_key': tk, 'turns_dir': str(turns)}
			ActiveTurnPointer.write(turns, cid, ptr_doc)
			ActiveTurnPointer.write(launcher, cid, ptr_doc)
			policy_doc = {'compiled_clarifications_count': 1, 'compiled_user_step': 4, 'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}, 'restrictions': {'turn.read_only': ['any']}}, 'policy_sha256': 'sha-pol-1', 'policy_verification_required': False, 'presets': ['lite'], 'schema_version': 1}
			saved = TurnPolicyRepository.write_policy(turns, tk, policy_doc, conversation_id=cid)
			self.assertEqual('sha-pol-1', saved['policy_sha256'])
			loaded = TurnPolicyRepository.read_policy(turns, tk)
			self.assertEqual('sha-pol-1', loaded.policy_sha256)
			self.assertEqual(frozenset({'chat_reply'}), loaded.grants.get('doc4.markdown_table'))
			self.assertEqual(frozenset({'any'}), loaded.restrictions.get('turn.read_only'))
			dig = ActivePolicyProjection.read_digest(turns, cid, tk)
			self.assertIsNotNone(dig)
			self.assertEqual(('sha-pol-1', 4, 1, False), (dig['policy_sha256'], dig['compiled_user_step'], dig['compiled_clarifications_count'], dig['policy_verification_required']))
			l_dig = ActivePolicyProjection.read_digest(launcher, cid, tk)
			self.assertEqual(dig, l_dig)
			ptr_after = ActiveTurnPointer.read(turns, cid)
			st_stat = st_path.stat()
			self.assertEqual([st_stat.st_mtime_ns, st_stat.st_size], ptr_after['state_sig'])
			ActiveTurnPointer.write(turns, cid, {**ptr_doc, 'state_sig': [st_stat.st_mtime_ns, st_stat.st_size]})
			self.assertEqual(dig, ActivePolicyProjection.read_digest(turns, cid, tk))
			st_path.write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open', 'extra': 'drift'}), encoding='utf-8')
			self.assertIsNone(ActivePolicyProjection.read_digest(turns, cid, tk))
			st_drift = st_path.stat()
			ActiveTurnPointer.write(turns, cid, {**ptr_doc, 'state_sig': [st_drift.st_mtime_ns, st_drift.st_size]})
			self.assertIsNone(ActivePolicyProjection.read_digest(turns, cid, tk))
			bad_tk = 'corrupt_tk'
			(turns / f'{bad_tk}.json').write_text('{broken-json', encoding='utf-8')
			with self.assertRaises(ValueError):
				TurnPolicyRepository.write_policy(turns, bad_tk, policy_doc, conversation_id=cid)
			with self.assertRaises(ValueError):
				TurnPolicyRepository.write_policy(turns, '../escape', policy_doc, conversation_id=cid)
	# @used-by :mod:`unittest`
	def test_04_concurrent_policy_commit_and_answer_prepare_preserve_both_fields(self) -> None:
		from Df.Harness.Policy.TurnPolicyRepository import TurnPolicyRepository
		from Df.Harness.lib.storage import dfh_locked, dfh_replace_bytes
		with tempfile.TemporaryDirectory() as td:
			turns = Path(td).resolve() / '\ua616/data/turns'
			turns.mkdir(parents=True)
			tk, cid = ('concurrent_tk', 'cid-race')
			st_path = turns / f'{tk}.json'
			st_path.write_text(json.dumps({'conversation_id': cid, 'key': tk, 'status': 'open'}), encoding='utf-8')
			# @used-by :meth:`TurnStatePerimeterAndPolicyRepoTests.test_04_concurrent_policy_commit_and_answer_prepare_preserve_both_fields()`
			def _write_policies() -> None:
				for idx in range(12):
					TurnPolicyRepository.write_policy(turns, tk, {'effective': {'grants': {'doc4.markdown_table': ['chat_reply']}}, 'policy_sha256': f'sha-{idx}', 'schema_version': 1}, conversation_id=cid)
			# @used-by :meth:`TurnStatePerimeterAndPolicyRepoTests.test_04_concurrent_policy_commit_and_answer_prepare_preserve_both_fields()`
			def _write_prepared() -> None:
				for idx in range(12):
					with dfh_locked(turns / f'turn-{tk}.lock'):
						cur = json.loads(st_path.read_text(encoding='utf-8'))
						cur['prepared'] = {'body_sha256': f'body-{idx}'}
						dfh_replace_bytes(st_path, (json.dumps(cur, indent='\t', sort_keys=True) + '\n').encode('utf-8'))
			with ThreadPoolExecutor(max_workers=2) as pool:
				f1, f2 = (pool.submit(_write_policies), pool.submit(_write_prepared))
				f1.result()
				f2.result()
			final = json.loads(st_path.read_text(encoding='utf-8'))
			self.assertEqual('sha-11', final['aspect_policy']['policy_sha256'])
			self.assertEqual('body-11', final['prepared']['body_sha256'])
	# @used-by :mod:`unittest`
	def test_05_hot_hook_transitive_budgets_remain_clean(self) -> None:
		from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
		rels = [
			'scripts/Df/Harness/Aspect/Checks/TurnStatePerimeterCheck.py',
			'scripts/Df/Harness/Gate/ActiveTurnPointer.py',
			'scripts/Df/Harness/Gate/JournalWriteGate.py',
			'scripts/Df/Harness/Policy/ActivePolicyProjection.py',
			'scripts/Df/Harness/Policy/TurnPolicyRepository.py',
		]
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(WT_ROOT, rels))
if '__main__' == __name__:
	unittest.main()