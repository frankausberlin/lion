# 2026-11-07-0041 – MCP-Ressourcen und `diagnose`

## Stand

`lion mcp` liefert statt der Demo-Tools nun fünf rein lesende
Metadatenressourcen (`shlibs`, `exports`, `dash/entries`, `dash/locked`,
`dash/unlocked`) und das argumentlose Tool `diagnose`, das
`collect_diagnosis` unverändert wiederverwendet. Alle Ergebnisse bleiben
metadata-only.

## Änderungen

- `shlib/files.py`: `file_entries(directory)` liefert sichtbare reguläre
  Dateien und Datei-Symlinks sortiert nach Namen; `iterdir()`-Fehler bleiben
  `OSError`.
- `doctor/checks.py`: privates `_file_entries` entfernt, alle vier Aufrufer
  nutzen den gemeinsamen Helfer.
- `server.py`: Demo-Tools `add`/`greeting` entfernt; `TypedDict`s für
  Finding-, Counts-, Status-, Datei-, Dash- und Ressourcen-Payloads; gemeinsame
  JSON-Hülle `{home, state, error, entries}`; `diagnose` liefert den Report
  ohne `{"result": ...}`-Wrapper.
- Fehlende Verzeichnisse liefern `state="missing"`, Symlink/Nicht-Verzeichnis
  und Lesefehler `state="error"` mit wertfreiem Pfad und Grund statt einer
  Exception.
- Tests: `tests/test_mcp.py` ersetzt die Demo-Tests durch Ressourcen-,
  Fehler-, Filter- und Diagnose-Fälle; `tests/doctor/test_mcp_invariant.py`
  prüft den `ghp_…`-Rohwert in `structured_content`, `content` und `repr`;
  `tests/shlib/test_files.py` deckt den neuen Helfer ab.
- Doku: neu `docs/mcp.md`; README, `docs/doctor.md` und `docs/roadmap.md`
  beschreiben Schritt 2 als implementiert.

## Tests

- `just check` grün: ruff, Format, basedpyright strict, Docs-Check und 444
  Tests, Coverage `93.26 %`.
- `just audit`: keine bekannten Schwachstellen.
- Kein `just test-e2e`; die In-Memory-MCP-Tests decken den Pfad ab.
- Manuell: In-Memory-Client listet genau fünf URIs und liefert für ein
  Wegwerf-Home die erwartete JSON-Hülle und den `diagnose`-Report.

## Entscheidungen

- Ressourcen geben `json.dumps(..., indent=2, sort_keys=True,
  ensure_ascii=False)` als `str` mit `application/json` zurück; das SDK erlaubt
  bei Ressourcen nur `str`/`bytes`.
- `home` ist in jeder Hülle `~`; Pfade werden über `display_path` abgekürzt.
- `dash/unlocked` filtert `kind == "file"` und `locked == false`, passend zu
  `dash.unlocked` in `doctor`; `dash/locked` enthält jeden gelockten Eintrag.
- Datei-Modi werden vom Ziel gelesen (`stat`), sodass `owner_only` auch bei
  Symlinks auf Exporte stimmt.
- `diagnose` hat kein `--deep`; Gitleaks bleibt ein CLI-Schritt.

## ADRs

Keine inhaltlichen Änderungen und keine neuen ADRs.

## Attention Points

„MCP liefert nur Metadaten“ auf die Gegenwart gebracht: Ressourcen und
`diagnose` existieren jetzt; keine neuen Einträge.

## Offen

`lion mcp --home` bleibt Roadmap-Schritt 4, der maskierte Dash-/Diff-Pfad
Schritt 3. Der MCP-Stdio-Pfad und der Inspector bleiben manuell geprüft.
