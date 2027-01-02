# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement turn sidecar cleanup with trace dedup and daemon quota client": https://github.com/dmitry-ai/harness/issues/809
from __future__ import annotations
from pathlib import Path
# 2027-01-02
# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
# https://github.com/dmitry-ai/harness/issues/1683
from Df.Harness.Gc.RecyclableGcService import RecyclableGcService
class TurnSidecarCleaner:
	# @used-by unused
	@classmethod
	def cleanup_turn_sidecars(cls, turns_dir: Path, turn_key: str) -> dict[str, int]:
		# 2027-01-02
		# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
		# https://github.com/dmitry-ai/harness/issues/1683
		return RecyclableGcService.dispose_delivered_turn(turns_dir, turn_key)
	# @used-by :meth:`Df.Harness.Journal.TurnSanitizer.TurnSanitizer.__abandon_turn()`
	@classmethod
	def on_turn_abandoned(cls, turns_dir: Path, cid: str, turn_key: str) -> None:
		# 2027-01-02
		# "Implement RecyclableGcService for V3 recyclable contour retention (Slice S5)":
		# https://github.com/dmitry-ai/harness/issues/1683
		RecyclableGcService.on_turn_abandoned(turns_dir, cid, turn_key)