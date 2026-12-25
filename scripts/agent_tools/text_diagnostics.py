# 2026-10-20 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-11-27 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
from Df.Harness.Text.DiagnosticsScanner import DiagnosticsScanner as SourceDiagnosticsScanner
from .runtime import PRIMARY
# @used-by unused
def diagnose_sources(root, *, platform=None, profile=None, config=None, primary=PRIMARY):
	return SourceDiagnosticsScanner(root, platform=platform, profile=profile, config=config, primary=primary).run()
