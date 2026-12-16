# 2026-12-16-1428 – Review-Findings behoben

## Stand

Die Findings aus dem Subagenten-Review über das gesamte Projekt sind behoben.
`just check` ist grün: ruff, Format, basedpyright, Docs-Check, 510 Tests,
Coverage `91.35 %`.

## Änderungen

- Prefix-Overlay: überlange Ziffernfelder werden als wertfreies
  `PrefixProblem` gemeldet statt mit `ValueError` abzubrechen.
- MCP: `~/.shlib` selbst wird auf Symlink/Nicht-Verzeichnis geprüft, Lesefehler
  bei der Verzeichnisprüfung werden ohne Exception beantwortet, relative
  Dash-Ziele werden lexikalisch normalisiert.
- Redaction: `read_key` prüft den Key per Deskriptor (`O_NOFOLLOW`, `fstat`,
  Modus `0600`, Größe, begrenztes Lesen) und übersetzt alle `OSError`;
  `create_key` räumt auch bei Fehlern vor `fdopen` auf und nutzt `fchmod`.
- Ausgabe/Traversal: `display_text` respektiert Pfadgrenzen; `display_path`
  und `display_name` escapen Steuerzeichen; `layout.from_option` fängt
  `RuntimeError` bei `expanduser` und `resolve`.
- shlib: `uninstall` lehnt symlinkte `shlibs/`/`exports/`/`locks/`, Lock-Symlinks
  und -Verzeichnisse (auch mit `--force`), vorbestehendes `secrets.sh` sowie
  Steuerzeichen in Shlib-Namen ab, rollt neu geschriebenes `secrets.sh` bei
  `.zshrc`-Fehler zurück, erhält CRLF/CR-Bytes und gibt die Secret-Notiz erst
  nach erfolgreichem Apply aus. `reference`/`status` lehnen symlinkte
  Lock-Verzeichnisse ab und melden Lock-Symlinks explizit; `it` prüft das Ziel
  auch bei leerem Tail; `atomic_write`-Cleanup verdeckt keine Originalfehler.
- dash/watch/doctor: Pfad-Metadatenfehler (`EACCES`) werden in
  `DashError`/`WatchError`/`WatchDogError` oder Status-/Doctor-Findings
  übersetzt; `watch` prüft `locks/` auch bei fehlendem `dash/`; `doctor`
  behält Status-Issues im `NOT_INSTALLED`-Zweig, formatiert Cleanup-Größen
  einfach geklammert, markiert unzulässige Orphan-Locks als manuell und
  escapet Steuerzeichen in Hints.
- Runner-Doku/Config: Suite-Runner lehnen symlinkte oder nicht-Verzeichnis-
  Suite-Pfade laut ab; `docs/doctor.md`, `docs/mcp.md`, `docs/shlib.md`,
  `docs/dash.md`, READMEs, `.pre-commit-config.yaml` und `AGENTS.md`-AP-
  Reihenfolge angepasst.

## Tests

- 66 neue Tests, u. a. für Symlink-/Modus-/EACCES-Pfade, Rollback,
  CRLF-Erhalt, Steuerzeichen, MCP-Root und -Fehlerzustände, Prefix-Grenzen,
  `atomic_write`, `output`-Helfer, Layout-Fehler und Suite-Runner.
- `just check` grün: 510 Tests, Coverage `91.35 %`.

## Entscheidungen

- `read_key` prüft zusätzlich zum Besitzer-Modus; ein Key mit Gruppen- oder
  Fremdrechten gilt als `redaction.key_invalid`.
- `status` lässt den Fall „Lock fehlt und `.zshrc` unverwaltet“ im
  inconsistency-Zweig weiterhin als `zshrc: ok` stehen; andere unbrauchbare
  Referenzen (Symlink, Nicht-Datei, leer) erscheinen als `inconsistent`.
- Steuerzeichen werden an der Ausgabegrenze escaped statt aus Dateinamen
  verbannt; `uninstall` verbietet sie zusätzlich in geframten Shlib-Namen.
- Der Fix des `--fix`-Hinweises nennt jetzt „reported as orphaned now, removal
  deferred“; das Löschen bleibt wie bisher dem nächsten Lauf vorbehalten.

## ADRs

Keine; ADRs bleiben unverändert.

## Attention Points

„Redaction-Fingerprints sind HMAC- und Key-gebunden“ um falschen Key-Modus als
Fehler ergänzt.

## Offen

- Implementierung von `lion reco` und Rollout der Roadmap-Punkte; die
  Review-Fixes ändern daran nichts.
- `just test-e2e` wurde nicht ausgeführt (keine Docker-Verfügbarkeit nötig für
  diese Änderung); die E2E-Sprache wird unverändert von CI geprüft.
