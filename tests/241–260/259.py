# 2027-01-02 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Issue.IssueFirstPostToolReceipt import IssueFirstPostToolReceipt
from Df.Harness.Journal.LivenessProbe import LivenessProbe
from Df.Harness.Journal.TurnSanitizer import TurnSanitizer
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
import importlib.util
import json
import os
import tempfile
import unittest
# 2027-01-02
# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
# https://github.com/dmitry-ai/harness/issues/1684
class T259(unittest.TestCase):
	# 2027-01-02
	# "Remove rogue TTLs from TurnSanitizer and delegate cleanup to RecyclableGcService (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1684
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t1(self) -> None:
		self.assertFalse(hasattr(TurnSanitizer, 'CHILD_SIDECAR_MAX_AGE_SECONDS'))
		now_ts = 1_800_000_000.0
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p1'
			tdir, jdir = (root / 'ꘖ/Ⰿ/♕/turns', root / 'ꙮ')
			for d in (tdir, jdir / '≻/1–20', jdir / '≺/1–20', root / 'ꘖ/♺/turns/tk-new'):
				d.mkdir(parents=True, exist_ok=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			(tdir / 'tk-new.json').write_text(json.dumps({'conversation_id': 'c-dead', 'key': 'tk-new', 'platform': 'antigravity', 'started_at': '2027-01-02T00:00:00+00:00', 'status': 'open', 'updated_at': '2027-01-02T00:00:00+00:00'}), encoding='utf-8')
			ActiveTurnPointer.write(tdir, 'c-dead', {'conversation_id': 'c-dead', 'role': 'primary', 'turn_key': 'tk-new'})
			c_child = ActiveTurnPointer.write(tdir, 'c-child', {'conversation_id': 'c-child', 'platform': 'antigravity', 'role': 'child'})
			os.utime(c_child, (now_ts - 5.0, now_ts - 5.0))
			with patch.object(LivenessProbe, 'classify_platform_liveness', return_value=LivenessProbe.STATE_MISSING_OR_KILLED):
				rep = TurnSanitizer(root, min_age_hours=24.0, apply=True, now_ts=now_ts).run()
			self.assertEqual(['tk-new'], rep['abandoned_turns'])
			self.assertTrue((root / 'ꘖ/♺/turns/tk-new').is_dir() and (not c_child.exists()) and None is ActiveTurnPointer.read(tdir, 'c-dead'))
	# 2027-01-02
	# "Delete retired TurnSidecarCleaner module and warm-import references (Slice S5)":
	# https://github.com/dmitry-ai/harness/issues/1685
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t2(self) -> None:
		self.assertIsNone(importlib.util.find_spec('Df.Harness.Completion.TurnSidecarCleaner'))
	# 2027-01-02
	# "Remove STALE_SECONDS TTL from IssueFirstPostToolReceipt and route V3 snapshots (Slice S6)":
	# https://github.com/dmitry-ai/harness/issues/1686
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t3(self) -> None:
		self.assertFalse(hasattr(IssueFirstPostToolReceipt, 'STALE_SECONDS'))
		with tempfile.TemporaryDirectory() as tmp:
			root = Path(tmp).resolve() / 'p2'
			tdir, snap_dir = (root / 'ꘖ/Ⰿ/♕/turns', root / 'ꘖ/♺/turns/tk-snap/posttool-snapshots')
			tdir.mkdir(parents=True, exist_ok=True)
			snap_dir.mkdir(parents=True, exist_ok=True)
			(root / 'ꘖ/Ⰿ/♕/.v3-layout.json').write_text('{"version":3}\n', encoding='utf-8')
			old_f = snap_dir / 'keep-old.json'
			old_f.write_text('{}\n', encoding='utf-8')
			os.utime(old_f, (1000.0, 1000.0))
			ctx = {'actor_cid': 'c-1', 'exec_cwd': root, 'platform': 'antigravity', 'primary_cid': 'c-1', 'turn_key': 'tk-snap', 'turns_dir': tdir}
			pay = {'cwd': str(root), 'tool_call_id': 'tc-1'}
			snap_p = IssueFirstPostToolReceipt.capture_pre_call_snapshot({'CommandLine': 'echo hi'}, pay, ctx)
			self.assertTrue(None is not snap_p and snap_dir == snap_p.parent and snap_p.is_file() and old_f.is_file())
			with patch.object(ExecutionReceiptRepository, 'record', return_value={'ok': True}):
				IssueFirstPostToolReceipt.record_post_tool_delta({'CommandLine': 'echo hi'}, pay, ctx)
			self.assertFalse(snap_p.exists())