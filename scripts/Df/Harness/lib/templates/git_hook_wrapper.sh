# 2026-12-30 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-30
# "Extract runtime watchdog and launcher templates into native modules":
# https://github.com/dmitry-ai/harness/issues/1384
# __HARNESS_TEMPLATE_BODY__
PATH="$PATH:/usr/bin:/bin"
HOOK_DIR="$(CDPATH= cd -- "${0%/*}" && pwd)"
LAUNCHER="$HOOK_DIR/harness_git_hook_launcher.py"
if command -v cygpath >/dev/null 2>&1; then
	LAUNCHER="$(cygpath -w "$LAUNCHER")"
fi
__PYTHON_CMD_PREFIX__ "$LAUNCHER" --hook __HOOK_NAME__ "$@"
