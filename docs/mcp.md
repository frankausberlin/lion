# MCP server

`lion mcp` runs the MCP server over stdio. It exposes read-only metadata about
the shlib tree, the dash register and a diagnosis. It never returns file
contents, export values, diff bodies or masked snippets.

```bash
lion mcp
just mcp-dev   # open the pinned MCP Inspector and run `lion mcp` (requires Node.js and npx)
```

The server uses the current user's home directory. There is no `--home` flag
yet (see [roadmap.md](roadmap.md)); for manual tests point `HOME` at a
throwaway directory.
`diagnose` always uses both built-in detection stages (prefix rules and
context rules); the optional Gitleaks stage of `lion doctor --deep` is not
available over MCP.

## Resources

| URI | Content |
| --- | --- |
| `lion://shlibs` | Non-hidden regular files and file links in `~/.shlib/shlibs` |
| `lion://exports` | Non-hidden regular files and file links in `~/.shlib/exports` |
| `lion://dash/entries` | All direct, non-hidden dash entries |
| `lion://dash/locked` | Dash entries with a lock copy |
| `lion://dash/unlocked` | Lockable dash entries without a lock copy |

Every resource returns `application/json` with the same envelope:

```json
{
  "home": "~",
  "state": "ok",
  "error": null,
  "entries": []
}
```

- `state` is `ok`, `missing` or `error`.
- `missing` means the directory does not exist, including a home without a
  shlib installation.
- `error` covers a symlinked `~/.shlib` root or resource directory, a
  non-directory and a read failure. `error` then contains a value-free path and
  reason; resources never raise for these cases and never produce a traceback.
- `home` is always displayed as `~`.

File entries in `lion://shlibs` and `lion://exports`:

```json
{
  "name": "GITHUB_TOKEN",
  "path": "~/.shlib/exports/GITHUB_TOKEN",
  "mode": "0600",
  "symlink": false,
  "owner_only": true
}
```

`mode` is the four-digit permission of the target; `symlink` marks a direct
link to a regular file. `owner_only` appears only for exports and follows the
same rule as `lion doctor`: `mode & 0o077 == 0`. The file itself is never read.

Dash entries in all three dash resources use one shape:

```json
{
  "name": "gitconfig",
  "path": "~/.shlib/dash/gitconfig",
  "target": "~/dotfiles/gitconfig",
  "kind": "file",
  "locked": true
}
```

`kind` is `file`, `dir`, `broken`, `other` or `not-a-link`. `lion://dash/locked`
returns every entry with a lock copy, including broken and other entries.
`lion://dash/unlocked` returns only entries with `kind == "file"` and no lock
copy, matching the `dash.unlocked` doctor check.

## `diagnose` tool

`diagnose` takes no arguments and calls `collect_diagnosis` unchanged on the
current home. The result is a metadata-only object, without a `{"result": ...}`
wrapper:

```json
{
  "home": "~",
  "exit_code": 1,
  "counts": {
    "findings": 2,
    "fixable": 0,
    "manual": 1,
    "warnings": 1,
    "errors": 0,
    "info": 1
  },
  "status": {
    "installation": "installed",
    "zshrc": "ok",
    "zshrc_detail": null,
    "exports": 1,
    "owner_only_exports": 0,
    "shlibs": 0,
    "original_exists": false,
    "unsorted_exists": false,
    "backups": 0
  },
  "findings": [
    {
      "code": "exports.possible_secret",
      "severity": "warning",
      "summary": "~/.shlib/exports/GITHUB_TOKEN: line 1: possible github-token in 'GITHUB_TOKEN' (confidence 95%, mode 0644)",
      "path": "~/.shlib/exports/GITHUB_TOKEN",
      "line": 1,
      "fixable": false,
      "detail": "rule provider.github_token",
      "hint": "review the value and run `chmod 600 -- ~/.shlib/exports/GITHUB_TOKEN`; doctor never changes secrets"
    }
  ]
}
```

`exit_code` follows `lion doctor`: `0` clean, `1` warnings, `2` errors or an
inconsistent tree. `counts.warnings`, `counts.errors` and `counts.info` count
severities; `fixable` and `manual` use the same classification as the CLI
report. Finding fields contain no value and no masked snippet.

## Metadata rule

MCP resources and tools may expose paths, line numbers, names, kinds, counts
and file modes only. They never expose file contents, values, diffs or masked
snippets. `collect_diagnosis` is reused unchanged; the server does not read
files beyond what that function already does for secret detection, and none of
those contents reach the output. Gitleaks is a detection stage, not a security
boundary.

See [doctor.md](doctor.md) for the finding codes and [roadmap.md](roadmap.md)
for the remaining steps.
