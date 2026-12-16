# Roadmap

This file records lion's current state and the intended order of work. It is a
plan, not a promise; ADRs remain the maintainer's record of decisions.

## Current state

- `lion shlib` installs, reports, cleans up and flattens a zsh shlib layout.
  See [shlib.md](shlib.md).
- `lion dash`, `lion watch` and `lion watch-dog` manage user-maintained
  configuration links and report drift. See [dash.md](dash.md).
- `lion doctor` and the redaction core diagnose the tree read-only, with a
  narrowly scoped `--fix` and an optional Gitleaks stage. See [doctor.md](doctor.md).
- `lion mcp` exposes five read-only metadata resources and the `diagnose`
  tool. See [mcp.md](mcp.md).

## Next milestone: reco — prompt hint for `reco.sh`

The terminal prompt shows a marker (🚨 reco) while the current directory
contains a `reco.sh`. lion does not change shell configuration silently: it
writes a deterministic, executable `reco.sh` with explanatory comments into
the current directory, and the user reads and runs it.

The planned command group is `lion reco`:

- `lion reco install` detects the shell world(s) and writes `./reco.sh` for the
  prompt support. It does not change shell files itself and never overwrites an
  existing `reco.sh`.
- `lion reco uninstall` writes `./reco.sh` that removes the prompt support lion
  installed. Hand-written or foreign parts are reported, not removed.
- `lion reco status` is read-only: it reports the detected shell worlds, the
  state of the prompt support (installed, missing, drifted, unsupported) and
  whether a `reco.sh` is present in the current directory. It is the fallback
  hint when the prompt cannot show one.

When no supported world is detected, `install` writes nothing and names the
reason; `status` shows the same reason.

The recommendation script re-checks the detected world when it runs, makes
backups and applies the change. On success it replaces itself with a
self-test `reco.sh` that prints one line and deletes itself; the instructions
name the exact commands and tell the user to open a new shell. Colors are used
only on a tty and without `NO_COLOR`. The same environment and lion version
must produce byte-identical script content.

Prompt checks stay shell-only (`-f "$PWD/reco.sh"`): no Python and no network
on each prompt.

Shell worlds:

- bash: managed block in `~/.bashrc`.
- zsh without p10k: managed block in `~/.zshrc`, or a shlib module when a
  loaded shlib tree exists.
- zsh with p10k: the `lionheart_reco` segment (function
  `prompt_lionheart_reco`) plus a managed entry in `~/.p10k.zsh`; the function
  lives in the shlib module or the `.zshrc` block. p10k counts as active when
  the startup chain loads it, including through Antidote; a `.p10k.zsh` file by
  itself is not enough.
- bash and zsh may both be active and are served independently. No shlib tree
  is required.
- Foreign prompt renderers (for example Starship and oh-my-posh) are detected
  and left alone; `status` names the reason. Standard prompt themes (for
  example oh-my-zsh or bash-it) use the standard-prompt path. Existing
  hand-written prompt hints are detected and neither duplicated nor removed.

Managed blocks use unique markers `# >>> lion <name> >>>` and
`# <<< lion <name> <<<`. They are idempotent and must be recognisable by a
later `lion shlib install`.

Not in this milestone: a TUI, fish, Starship/oh-my-posh integration, a reco
runner, and adopting managed blocks into the shlib tree.

## After reco

1. **Managed blocks in `lion shlib install`.** Extract marked
   `# >>> lion <name> >>>` blocks from the original `.zshrc` into
   `~/.shlib/shlibs/00-lion-<name>.sh`, keep the markers in the file for the
   `uninstall` round-trip, and leave `.bashrc` and `.p10k.zsh` blocks where they
   are.
2. **Masked dash content and diff tool.** Show lock/target content and diffs
   only through the redaction core, with no unmasked mode. The prefix list is
   prepared for the same masking, but locks and dash targets are not scanned
   yet.
3. **Optional write actions and `lion mcp --home`.** Add explicit, auditable
   write operations and a home override for the MCP server.
