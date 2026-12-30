---
trigger: always_on
description: "Write boundaries, unified journal, scratch hygiene, and FILE-6 anti-scattering banner"
---
# Files
## FILE-1
Edit only target files and required dependencies in scope; preserve authored text, samples, comments, and third-party edits.  
Re-read current on-disk files before writing; reconcile concurrent edits rather than overwriting stale copies.  
## FILE-2
Before the first edit to an existing client `draft.md` in a turn, snapshot its exact bytes via `snapshot_draft.py` per [upwork-init](../skills/upwork-init/SKILL.md#post-analysis-proposal-work) and [workflow.md](../references/client-text/workflow.md#scope-of-the-current-instruction).  
## FILE-3
Journal: user-specified dir, else `ꙮ/{≻,≺}` (manual `🕮/ꙮM/{≻,≺}`, archive `🕮/ꙮL`) in 20-entry folders `1–20`, `21–40`, … (`≻/<range>/<N>.md` request; `≺/<range>/<N>.md` response, default).  
Resolve `[<PROJ>.]ꙮ[M][.<side>][.<N>[.<sec>]]` via `journal-read`/`journal-resolve` (`--map <PROJ>=<PATH>`); never add static aliases.  
Primary-agent replies run `answer-prepare` per [turn-completion.md](../references/turn-completion.md#answer-preparation) (read for answers and UTF-8 scratch files).  
New journal responses prepend a tab-indented JSON metadata header on disk while chat stays clean; `body_sha256` matches chat bytes, published without post-editing.  
Reconcile native delivery synchronously on the next foreground call; never start background verifiers, polling loops, or timers.  
## FILE-4
Reserve steps across both folders without overwriting occupied pairs; keep state and locks in `ꘖ/data`, binding recovery tokens to journal, number, and hashes.  
## FILE-5
Keep agent files inside `ꘖ` (exceptions: journal, requested context export, root `source/` attachments, and Upwork project cards/Red Flags per [upwork-init](../skills/upwork-init/SKILL.md)).  
Executable code lives only in the shared toolkit; never create one-off `.py` scripts in projects.  
Write non-ASCII input to UTF-8-no-BOM files in `ꘖ/data/scratch/` with `--consume-input` (never pipe raw Cyrillic/`ꘖ`/`ꙮ` via PowerShell; use Cygwin `bash.exe` or `pwsh.exe` per [EXEC-1](08-execution-and-tools.md#exec-1)); delete only verified temp files, never `git clean` or mass rollback.  
## FILE-6
Do not scatter project, workspace, agent, or tool files outside the project root across the user's computer.  
Any recommendation, candidate solution method (`M-*`), or option proposing to create, move, or store working directories, worktrees, caches, temp files, logs, databases, scripts, state, or artifacts outside the project root (such as `%LOCALAPPDATA%`, `%APPDATA%`, `%TEMP%`, `%TMP%`, `/tmp`, `/var/tmp`, `%ProgramData%`, `%USERPROFILE%`, `$HOME`, `~/`, `$XDG_*`, `Desktop`, `Documents`, or `../`) MUST begin immediately after its heading with this exact uppercase warning banner (enforced in `analysis-check`, `answer-check`, and `answer-prepare`):  

```text
***************************************************************
Я, ПИДОРАС, ПРЕДЛАГАЮ РАСКИДЫВАТЬ КАКАШКИ ПО ТВОЕМУ КОМПЬЮТЕРУ.
***************************************************************
```

Updating a third-party application's own required native config (such as `$HOME/.gitconfig` or declared profiles via `install-global`) is distinct from scattering project files.  
