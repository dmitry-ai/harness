# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Add RecoveryExemptionPolicy and migrate StallCircuitGate to ActiveTurnPointer": https://github.com/dmitry-ai/harness/issues/639
from __future__ import annotations
from contextlib import closing
from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import tempfile
import unittest
WT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = WT_ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
CID = '63900000-1111-4222-8333-444444444441'
# @used-by :meth:`RecoveryExemptionPolicyTests.test_04_stall_circuit_gate_uses_active_turn_pointer_with_zero_heavy_or_budget_imports()`
def _seed_pointer_stall_env(base: Path, turn_key: str) -> dict:
	proj = base / 'proj'
	tdir = proj / '\ua616/data/turns'
	tdir.mkdir(parents=True)
	backend = base / 'ag_backend'
	(backend / 'conversations').mkdir(parents=True)
	log_file = backend / 'brain' / CID / '.system_generated/logs/transcript_full.jsonl'
	log_file.parent.mkdir(parents=True)
	log_file.write_text(json.dumps({'step_index': 0, 'type': 'USER_INPUT', 'content': 'Work'}) + '\n', encoding='utf-8')
	with closing(sqlite3.connect(backend / 'conversations' / f'{CID}.db')) as conn:
		conn.execute('CREATE TABLE steps(idx INTEGER, step_type INTEGER, status INTEGER)')
		conn.execute('INSERT INTO steps VALUES(0, 14, 3)')
		conn.commit()
	(tdir / f'{turn_key}.json').write_text(json.dumps({'conversation_id': CID, 'key': turn_key, 'native_start_step': 0, 'status': 'open'}), encoding='utf-8')
	return {'backend': backend, 'log_file': log_file, 'proj': proj, 'turns_dir': tdir}
# @used-by :mod:`unittest`
class RecoveryExemptionPolicyTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_recovery_write_allows_continuation_and_any_scratch_md_and_rejects_traversal_and_non_md(self) -> None:
		from Df.Harness.Gate.RecoveryExemptionPolicy import RecoveryExemptionPolicy
		allowed_paths = (
			'\ua616/data/continuation.md',
			'./\ua616/data/continuation.md',
			'C:/work/proj/\ua616/data/continuation.md',
			'C:\\work\\proj\\\ua616\\data\\continuation.md',
			'C:/work/proj/_/\ua616/data/continuation.md',
			'C:/work/v1/.agents/data/continuation.md',
			'\ua616/data/scratch/answer-tk639.md',
			'C:/work/proj/\ua616/data/scratch/blocked-tk639.md',
			'C:/work/proj/_/\ua616/data/scratch/recovery-notes.md',
			'C:/work/v1/.agents/data/scratch/blocked-1.md',
		)
		for p in allowed_paths:
			self.assertTrue(RecoveryExemptionPolicy.is_recovery_write({'Path': p}), p)
			self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('write_file', {'Path': p}), p)
			self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('edit_file', {'TargetFile': p}), p)
		self.assertTrue(RecoveryExemptionPolicy.is_recovery_write({'path': 'C:/work/proj/\ua616/data/scratch/draft.md'}))
		blocked_paths = (
			'',
			'C:/work/proj/app.py',
			'C:/work/proj/\ua616/data/scratch/../../src/app.py',
			'C:/work/proj/\ua616/data/scratch/../continuation.md',
			'C:/work/proj/\ua616/data/scratch/exploit.py',
			'C:/work/proj/\ua616/data/scratch/blocked.json',
			'C:/work/proj/\ua616/data/scratch/.md',
			'C:/work/proj/\ua616/data/scratch/sub/note.md',
			'C:/work/proj/\ua616/data/scratch/note.md/',
			'C:/work/proj/src/data/scratch/note.md',
			'C:/work/proj/docs/data/continuation.md',
		)
		for p in blocked_paths:
			self.assertFalse(RecoveryExemptionPolicy.is_recovery_write({'Path': p}), p)
			self.assertFalse(RecoveryExemptionPolicy.is_recovery_exempt('write_file', {'Path': p}), p)
		self.assertFalse(RecoveryExemptionPolicy.is_recovery_exempt('read_file', {'Path': 'C:/work/proj/\ua616/data/continuation.md'}))
		self.assertFalse(RecoveryExemptionPolicy.is_recovery_exempt('invoke_subagent', None))
	# @used-by :mod:`unittest`
	def test_02_recovery_command_allows_clean_cygwin_and_pwsh_utf8_and_rejects_metachars_and_ps51(self) -> None:
		from Df.Harness.Gate.RecoveryExemptionPolicy import RecoveryExemptionPolicy
		h_py = 'C:/work/research/provision/code/AI/harness/\u2c0f/\u227b/\u2655/\u26ef/scripts/harness.py'
		proj = 'C:/work/research/provision/code/AI/harness'
		allowed_cmds = (
			f'python "{h_py}" answer-prepare "{proj}" --response-file "{proj}/\ua616/data/scratch/answer-tk639.md" --blocked-report --consume-input --conversation {CID} --platform antigravity',
			f'python "{h_py}" answer-prepare "{proj}" --response-file "{proj}/\ua616/data/scratch/blocked-tk639.md" --blocked-report --consume-input',
			'python /cygdrive/c/work/harness/\u2c0f/\u227b/\u2655/\u26ef/scripts/harness.py recover-checkpoint /cygdrive/c/work/harness',
			'python3 -B -I -u "C:/Program Files (x86)/scripts/harness.py" answer-check "C:/work/proj"',
			'python -X lazy_imports=all scripts/harness.py git-read "C:/work/proj" status',
		)
		for cmd in allowed_cmds:
			self.assertTrue(RecoveryExemptionPolicy.is_recovery_command({'CommandLine': cmd}), cmd)
			self.assertTrue(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': cmd}), cmd)
		blocked_cmds = (
			'',
			f'python "{h_py}" arch-prepare "{proj}"',
			f'python "{h_py}" answer-prepare "{proj}" && python evil.py',
			f'python "{h_py}" answer-prepare "{proj}"; python evil.py',
			f'python "{h_py}" answer-check "{proj}" | cat',
			f'python "{h_py}" answer-check "{proj}" > out.txt',
			f'python "{h_py}" answer-check "{proj}" < in.txt',
			f'python "{h_py}" answer-prepare "{proj}"\npython evil.py',
			f'python "{h_py}" answer-prepare "$([char]0xA616)"',
			'python scripts/harness.py git-read "$(evil)"',
			'python scripts/harness.py git-read "`evil`"',
			'python -c"print(1)" harness.py answer-check',
			'python -mpytest harness.py answer-check',
			'python -Wignore harness.py answer-check',
			'python -i harness.py git-read',
			'python harness.py git-read "a"&&evil.exe"b"',
			'python harness.py git-read (python evil.py)',
			'python harness.py git-read "a\\"" && evil ""',
			"python harness.py git-read ' & evil '",
			'python harness.py git-read { python evil.py }',
			'PYTHONPATH=/tmp/evil python scripts/harness.py answer-check .',
		)
		for cmd in blocked_cmds:
			self.assertFalse(RecoveryExemptionPolicy.is_recovery_command({'CommandLine': cmd}), cmd)
			self.assertFalse(RecoveryExemptionPolicy.is_recovery_exempt('run_command', {'CommandLine': cmd}), cmd)
	# @used-by :mod:`unittest`
	def test_03_stall_circuit_state_message_guides_scratch_answer_draft_without_unsolicited_lite(self) -> None:
		from Df.Harness.Gate.StallCircuitState import StallCircuitState
		with tempfile.TemporaryDirectory() as td:
			tdir = Path(td).resolve() / '\ua616/data/turns'
			tdir.mkdir(parents=True)
			st = StallCircuitState(tdir, 'tk639abc', CID)
			for _ in range(StallCircuitState.MAX_CONSECUTIVE_IDENTICAL_DENIALS):
				st.record_denial('EXEC-2-TDD-GATE', 'Missing Red test')
			msg = st.check_allowed()
			self.assertIsNotNone(msg)
			self.assertIn('\ua616/data/continuation.md', msg)
			self.assertIn('\ua616/data/scratch/answer-tk639abc.md', msg)
			self.assertIn('harness.py answer-prepare --blocked-report', msg)
			self.assertNotIn('one-shot lite', msg.lower())
			self.assertNotIn('lite permission', msg.lower())
	# @used-by :mod:`unittest`
	def test_04_stall_circuit_gate_uses_active_turn_pointer_with_zero_heavy_or_budget_imports(self) -> None:
		from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
		from Df.Harness.Gate.StallCircuitState import StallCircuitState
		with tempfile.TemporaryDirectory() as td:
			env = _seed_pointer_stall_env(Path(td).resolve(), 'tk639fast')
			ActiveTurnPointer.write(env['turns_dir'], CID, {'backend': str(env['backend']), 'canon_root': str(env['proj']), 'native_start_step': 0, 'role': 'primary', 'turn_key': 'tk639fast', 'turns_dir': str(env['turns_dir'])})
			st = StallCircuitState(env['turns_dir'], 'tk639fast', CID)
			for _ in range(StallCircuitState.MAX_CONSECUTIVE_IDENTICAL_DENIALS):
				st.record_denial('CODE-STYLE-GATE', 'Repeated style failure')
			probe = (
				'import json, sys\n'
				'sys.path.insert(0, sys.argv[1])\n'
				'from Df.Harness.Gate.StallCircuitGate import StallCircuitGate\n'
				'pay = json.loads(sys.argv[2])\n'
				'proj = sys.argv[3]\n'
				'gate = StallCircuitGate()\n'
				'blocked = gate.check("write_file", {"Path": proj + "/app.py", "Content": "x = 1\\n"}, pay)\n'
				'exempt_w = gate.check("write_file", {"Path": proj + "/\\ua616/data/scratch/blocked-tk639fast.md", "Content": "Draft.  \\n"}, pay)\n'
				'exempt_c = gate.check("run_command", {"CommandLine": "python \\"" + proj + "/\\u2c0f/\\u227b/\\u2655/\\u26ef/scripts/harness.py\\" answer-prepare \\"" + proj + "\\" --blocked-report"}, pay)\n'
				'forbidden = ("Df.Harness.Gate.TurnBudgetPreToolGate", "Df.Harness.Analysis", "Df.Harness.Completion", "Df.Harness.Path", "Df.Harness.Hook.WorkspaceContextFacade")\n'
				'leaked = sorted(m for m in sys.modules if any(m == p or m.startswith(p + ".") for p in forbidden))\n'
				'print(json.dumps({"blocked": blocked, "exempt_w": exempt_w, "exempt_c": exempt_c, "leaked": leaked}, ensure_ascii=False))\n'
			)
			pay_s = json.dumps({'conversationId': CID, 'cwd': str(env['proj']), 'transcriptPath': str(env['log_file'])})
			proc = subprocess.run([sys.executable, '-I', '-c', probe, str(SCRIPTS.resolve()), pay_s, str(env['proj'])], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
			out = json.loads(proc.stdout)
			self.assertIsNotNone(out['blocked'])
			self.assertIn('\ua616/data/scratch/answer-tk639fast.md', out['blocked'])
			self.assertNotIn('one-shot lite', out['blocked'].lower())
			self.assertIsNone(out['exempt_w'])
			self.assertIsNone(out['exempt_c'])
			self.assertEqual([], out['leaked'])
	# @used-by :mod:`unittest`
	def test_05_obsolete_dfh_check_turn_budget_gate_removed_from_markdown_hooks(self) -> None:
		from Df.Harness.lib import hook_markdown_ops
		import check_markdown_slop
		self.assertFalse(hasattr(hook_markdown_ops, 'dfh_check_turn_budget_gate'))
		self.assertFalse(hasattr(check_markdown_slop, '_check_turn_budget_gate'))
		with tempfile.TemporaryDirectory() as td:
			proj = Path(td).resolve()
			(proj / '\ua616/data/turns').mkdir(parents=True)
			(proj / '\ua616/data/turns/t1.json').write_text(json.dumps({'status': 'open', 'budget_check': {'graceful_checkpoint_required': True, 'continuation_saved': False}}), encoding='utf-8')
			self.assertIsNone(hook_markdown_ops.dfh_check_markdown_content('Clean single sentence.  \n', path=proj / 'notes.md'))
			self.assertIsNotNone(hook_markdown_ops.dfh_check_markdown_content('| a | b |\n| --- | --- |\n| 1 | 2 |\n', path=proj / 'notes.md'))
if '__main__' == __name__:
	unittest.main()