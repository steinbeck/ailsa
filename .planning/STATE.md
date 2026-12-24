---
gsd_state_version: 1.0
milestone: v11.0
milestone_name: AILSA Rename
status: milestone_archived
last_updated: 2026-12-15T16:30:00.000Z
last_activity: 2026-12-15 -- Milestone v11.0 completed and archived
progress:
  total_phases: 13
  completed_phases: 13
  total_plans: 176
  completed_plans: 176
  percent: 100
stopped_at: Milestone v11.0 archived; next /gsd-new-milestone
---

# AILSA State

## Project Reference

See: .planning/PROJECT.md (updated 2026-07-21)

**Core value:** AI agent autonomously determines compound structures from NMR, with a multi-agent team that uses the intended solver pipeline — not a manual bypass
**Current focus:** Planning the next milestone (`/gsd-new-milestone`)

## Current Position

Phase: none (between milestones)
Plan: none
Status: Milestone v11.0 archived 2026-12-15

**Nachtrag 2026-12-23 — README und Projektseite mit Grafiken (alles gepusht, master `ebb23b60`, gh-pages `1f22148c`):**

- *Anlass:* Christoph (über Vitus), nachdem das Preprint bei ChemRxiv eingereicht ist: GitHub-Seite und
  github.io aufhübschen, Grafiken aus dem Vortrag, ein paar Spektren.
- *Grafiken* in `docs/site/images/`, je hell und dunkel, Text als Pfade: Agenten-Team, Arbeitsschleife,
  Beispiellauf CASE108, Benchmark nach Größe, Trichter, CASE-Pipeline (aus dem Vortragscode
  `~/Dropbox/Documents/Projects/Ailsa-Presentation/folien/motive_ailsa.py` exportiert, mit `docs/site/recolour.py`
  auf die Palette der Projektseite gebracht: Rot → Blau, dunkle Fassung aus der hellen); Koffein-Spektren
  (HSQC + HMBC auf einer Karte, ¹H/¹³C am Rand) mit `docs/site/spectra_figure.py` aus dem CASE2-Datensatz
  (nmrXiv S1328; Zuordnung war über `docs/infographics` schon öffentlich). Herkunft und Neubau:
  `docs/site/README.md`. SVG-Ausgabe reproduzierbar (kein Datum, fester Hash-Salt).
- *README:* Team als erstes Bild, Spektren eröffnen „Running a CASE Elucidation“, Arbeitsschleife statt
  ASCII-Diagramm, Beispiellauf, Größe und Trichter bei der Evaluation; absolute Bildadressen (PyPI).
  Nebenbei: Modellvergleich im README noch alte Zählung → 67 vs. 39, 31:3, p = 7,7·10⁻⁷.
- *Projektseite* (gh-pages, https://steinbeck.github.io/ailsa/): Team im Kopf neben der Einleitung, danach
  Agenten, „Built on LSD“, „How a run works“ (Spektren, Schleife, Schritte), Beispiellauf, Benchmark mit
  Trichter, Größe, „Get started“. Private Vorschau: https://claude.ai/artifact/XL1rbLd2KDSj7Z6CdKtxga
- *Erledigt (24.12.):* Das Preprint ist öffentlich (ChemRxiv, doi:10.26434/chemrxiv.15014849/v1 — die DOI
  löst nur mit „/v1“ auf, ohne 404; Titel, Autorenreihenfolge und Datum bei Crossref geprüft). Der Satz
  „A paper … is in preparation.“ ist auf der Projektseite durch den Verweis ersetzt (gh-pages `fbc428a9`,
  Seite gebaut und live geprüft), dazu ein Zitatblock in README, die DOI in `docs/BENCHMARK.md` und ein
  Eintrag im Änderungsprotokoll (master `9ecc8e42`, gepusht). Öffentlich wird weiter nur das Preprint genannt.
- *Regel (Christoph, 23.12.):* Die Einreichung bei der Zeitschrift wird in keinem öffentlichen Dokument
  erwähnt (Repo, Seite, Commits); geprüft: keine Erwähnung.
- *Fallstricke:* Vortragsgrafiken haben keinen echten Dunkelmodus (Kästen bleiben dunkel) → `recolour.py`;
  die Vortragsschriften sind variable Fonts, matplotlib kann daraus nicht fett setzen (Export ohne
  Fettschrift ist in Ordnung); Chrome-Headless macht Fenster nicht schmaler als ~500 px, Handyansicht
  über einen 375-px-iframe prüfen; in zsh werden Variablen nicht in Wörter zerlegt (`--keep "#…"` einzeln).

**Nachtrag 2026-12-21 — Benchmark-Zahlen nach Paper-Zählweise, LSD-Pfadlängen:**

- *Benchmark-Zahlen* (Christophs Freigabe über die Paper-Lane): README, `docs/BENCHMARK.md` und Folien zählen gegen die
  bei nmrXiv hinterlegten Strukturen wie Paper und Preprint: 178/256 (69,5 %) Rang 1, 189 (73,8 %) Top 10; die sieben
  korrigierten Antworten als Nachsatz (182/193). Alle abgeleiteten Zahlen neu gezählt (`850f5528`), Paper-Lane hat
  abgeglichen: stimmig.
- *LSD-Pfadlängen* (Befund der Lane „weblucy“, mit LSD 3.5.3 nachgemessen, alles gepusht bis `425b57b1`): Ein HMBC-Bereich
  über 3 Bindungen wird ohne ELIM-Ausnahme auf 3 gekappt; mit ELIM verbraucht jedes lange Atompaar eine Ausnahme (HMBC
  und COSY auf denselben Atomen zählen einmal); COSY-Zeilen verwirft LSD nie. `ailsa lsd validate`: neue Prüfungen
  `path-lengths` (CRITICAL) und `elim-budget` (WARNING), Hinweis zu COSY-Äquivalenzpaaren entfernt; Skills ailsa 0.3.5,
  ailsa-lite 0.3.4; Tests mit echtem LSD. Benchmark-Fehlschläge: nur CASE96 durch die Falle verursacht (mit LSD bestätigt).
  Privat auf vitus: `assign.py` liest wie LSD (`--literal` = alt), `assignments.tsv` neu (45 Atome in 8 Fällen anders,
  CASE100 neu), Notiz `~/Dropbox/develop/data/nmrdata/benchmark-grading-2026-10-01/TRAP-CHECK-2026-12-21.md`.
- *Nebenbei:* HOSE-Test hing von der Uhrzeit im gzip-Kopf ab, jetzt deterministisch (`bf78e9b9`). Volle Testsuite auf
  Sheldon 3624/0.
- *Regel:* Läufe über 1 min mit dem Antwortschlüssel dürfen auf vitus laufen (Christoph, 21.12.; Gedächtnis).

**Hier weitermachen (2026-12-17) — nach dem AILSA-Vortrag (16.12.): Run-Viewer im Repo, outlsd-Fehler behoben:**

- **Erreicht 16./17.12. (alles gepusht bis `ab9beaff`):**
  - *Run-Viewer* `tools/run-viewer/` (Commit `ec322982`): `ailsa-view [NAMENSTEIL]` nimmt den neuesten Lauf im
    Arbeitsbereich, baut eine eigenständige Seite (Chemiker- und Expertenansicht, alle Spektren, Team, Wiedergabe)
    nach `~/Dropbox/develop/data/ailsa/views/<run-id>/` und öffnet sie. Kann: APT signiert, NOESY/ROESY, Rohdaten über
    `ailsa.case.rawproc`, Zeitlimit-Läufe als „timeout“, Wiederholungsläufe einmal gezählt, Prüfung auf frühere Läufe
    (Provenance). Kobalt-Farben statt Oliv (`ce3c3104`, DESIGN.md + `.impeccable/design.json`). Alter Prototyp-Pfad
    `.planning/research/webview-redesign/prototype/viewer/` leitet weiter; alte Arbeitskopie dort als `viewer.old-2026-12-16`.
    Privater Link zum DEMO1-Probelauf: https://claude.ai/artifact/4TmcNrgcZU2PSfaYYfFDuA
  - *outlsd-Fehler* (`98b9be0c`): Ursache war jedes `#` in der LSD-Eingabe (nicht die Zeilenlänge); outlsd bekommt
    jetzt eine bereinigte Kopie der `.sol`. Zwei Tests, alle LSD-Tests grün; Sheldon-Checkout per `git pull` nachgezogen.
  - *DEMO2* (sanitisierte Blindkopie eines Benchmark-Datensatzes, C15H22O5): `~/Dropbox/ailsa-demo/DEMO2` und auf Sheldon
    `/mnt/raid_drive/chris/ailsa-demo/data/DEMO2`; Notiz `~/Dropbox/develop/data/ailsa/demo2/README.md` (ohne Namen). Christoph
    hat DEMO2 selbst auf dem Laptop gerechnet (45 min); mein Probelauf wurde auf seinen Wunsch gestoppt.
  - *Laufarchiv:* `~/Dropbox/develop/data/ailsa/runs-archive/` (Laptop-Läufe DEMO1 0811Z und DEMO1-vortrag 0950Z).
  - *MiMo-Test im Rechenzentrum:* Open WebUI 0.13.3 unter `https://openwebui.test.hs-itz.de` (nur Uni-Netz; von Sheldon
    erreichbar). Die Oberfläche startet nicht, weil der Server gleichzeitige Anfragen mit HTTP 500 beantwortet (gemessen:
    bei 4/10/40 parallelen Abrufen scheitern 11/14/62 von 83 Dateien). Fehlermeldung an `service.urz@uni-jena.de` liegt
    als Entwurf in Christophs Uni-Postfach (Drafts); senden tut er.
  - *outlsd-Korrektur nachgebessert (17.12., `0e7e7a12`, gepusht):* die erste Fassung entfernte auch die Endmarke,
    wenn sie an der letzten Eingabezeile klebt (`EXIT#`, Eingabe ohne Schlusszeilenumbruch); vier Ende-zu-Ende-Tests
    fielen auf Sheldon. Jetzt volle Testsuite auf Sheldon 3610 bestanden, 0 fehlgeschlagen.
  - *MiMo (Rechenzentrum) mit ailsa-lite 0.3.2 über OpenCode (17.12.):* Schlüssel auf Sheldon
    `~/.config/urz-openwebui/api-key` (nur Christoph lesbar), Basis-URL `https://openwebui.test.hs-itz.de/api`, Modelle
    `mimo-v2.6-pro-mopd`, `qwen3.8-27b-nvfp4`, `qwen3.8-flash-next-nvfp4`. Kontext 950 000 Tokens, ~106 Tokens/s,
    Werkzeugaufrufe auch gestreamt in Ordnung; die HTTP-500-Störung vom 16.12. ist weg. Läufe auf CASE1–3 (dieselben
    blinden Kopien wie im Qwen-Test, `~/llm/blind-mimo/` auf Sheldon, Skript `run_mimo.sh`): zwei richtig nach Skill
    (24–35 min), einer formal falsch (LSD schloss die Wahrheit aus; das Modell nannte die richtige Substanz aus eigenem
    Wissen plus `dereplicate`, trug aber einen falschen LSD-Kandidaten ein). Qwen: 0/3 in je 6 h. Prüfung der
    Protokolle (privat auf vitus, `~/case-eval/qwen-blind/audit_mimo.py`, `first_truth.py`, `grade_mimo.py`): in den
    zwei richtigen Läufen kam die Struktur zuerst aus LSD, nicht vom Modell. CASE1–3 sind erratbare Lehrbuchsubstanzen.
  - *Werkzeugschwächen aus dem MiMo-Test:* (1) `ailsa --help` bietet die ausgemusterten `ailsa case`-Befehle an;
    (2) `ailsa run index` zeigt Laufnamen aller Läufe im Arbeitsbereich (Blindheitslücke); (3) Hilfetexte von
    `lsd rank` und `detect` nennen eine Benchmark-Substanz als Beispiel; (4) unter OpenCode findet AILSA den aktiven
    Lauf nicht über Shells hinweg (mehrere Laufberichte je Lauf, Arbeitsordner außerhalb des OpenCode-Projekts);
    (5) `run finalize` prüft nicht, ob der Kandidat zur gemeldeten Struktur passt.
  - *Werkzeugschwächen 1–4 behoben (`f59b9394`, 17.12.):* Ordnerbindung unter OpenCode, `run index` nur der aktive
    Lauf, `case` aus der Hilfe, Beispielsubstanz aus Hilfetexten. Volle Testsuite auf Sheldon 3617/0. Auf Sheldon per
    direktem `git push` übertragen (Checkout 2 Commits vor origin); öffentlicher Push wartet auf Christophs Ja.
- **MiMo-Benchmark ABGEBROCHEN (17.12. 19:48 MEZ):** das Rechenzentrum hat MiMo aus dem Angebot genommen („Model
  not found“); neu sind `stable-agentic` und `stable-vlm` (Betreiber „gpustack“, Identität unbekannt; `stable-agentic`
  verhält sich anders als MiMo: ~2700 statt 46 Denk-Tokens, ~65 statt 106 Tokens/s). Regulär fertig 15 von 40:
  schwer 2/7 (B01, B07), leicht 3/8 (C02, C06, C08), alle Treffer auf Rang 1, ohne Datenbanksuche, die Struktur kam
  jedes Mal zuerst aus LSD. In allen Fehlschlägen fehlt die Wahrheit in den Rankings (Erzeugung, nicht Ranking).
  B06, B10, B11 mitten im Lauf abgebrochen, 22 nicht gerechnet. Qwen auf denselben 15: nur C01 und C06.
- **Nicht mehr laufend (war seit 17.12. 16:07):** MiMo-Benchmark auf Sheldon, `~/llm/blind-mimo40/`: 40 blinde Datensätze
  (B01–B20 schwer, C01–C20 leicht, dieselben wie im Qwen-Test), drei Worker (`worker-{0,1,2}.pid`, Listen
  `list-{0,1,2}.tsv`), je Lauf 2 h, eigener Arbeitsbereich `runs/<label>/ailsa-runs`. Stand:
  `ssh sheldon 'cat ~/llm/blind-mimo40/progress.log'`; Bewertung nur auf vitus:
  `~/.venvs/ailsa-pinned/bin/python -I ~/case-eval/qwen-blind/grade_mimo40.py`; Protokollprüfung mit
  `audit_mimo.py`/`first_truth.py` (Transkripte nach `results-mimo/transcripts/` holen). Erwartete Dauer 10–20 h.
- **Offene Entscheidungen bei Christoph:**
  0. *MiMo-Benchmark:* ENTSCHIEDEN 17.12. abends: Christoph lässt es bei den 15 regulär fertigen Läufen
     („Minimalstatistik reicht“), kein Nachrechnen. Zahlen: 5/15 (95-%-KI 15–58 %; schwer 2/7, leicht 3/8), Qwen auf
     denselben 15: 2/15; paarweise 4 vs. 1, exakter McNemar p = 0,38 (kein gesicherter Unterschied). Fürs Paper nur
     beschreibend: offenes Modell löste 5 von 15 blinden Datensätzen, alle über LSD, nicht aus Vorwissen.
     Einschränkung: Qwen lief mit der ersten Fassung der schlanken Skill, MiMo mit 0.3.2. Dieselben 40 blinden Benchmark-Datensätze wie Qwen (2/40) mit MiMo rechnen, 3 parallel, etwa
     10–20 h auf dem Testdienst; vorher Werkzeugschwächen 1, 2, 4 beheben und `dereplicate` getrennt auswerten.
     Empfehlung: ja, weil nur nicht erratbare Substanzen zeigen, ob das Verfahren mit MiMo trägt.
  1. *Nächster Meilenstein.* Die Weboberfläche ist jetzt zur Hälfte da: der Betrachter für fertige Läufe als Werkzeug.
     Es fehlen die Live-Ansicht laufender Läufe und die Übernahme ins Paket (`ailsa run view`). Alternative: faulon-ng
     als zweiter Strukturgenerator für große Moleküle, an denen LSD scheitert. Empfehlung: zuerst die Weboberfläche
     fertig machen (Live-Ansicht), weil sie gut vorbereitet ist und im Vortrag ankam; faulon-ng danach.
  2. *AILSA-Ordner aus dem Home.* Christoph will keine `ailsa-*`-Ordner im Home; Ziel `~/Dropbox/develop/data/ailsa/`.
     Offen: (a) Arbeitsbereich der Läufe nach `…/data/ailsa/runs` auf beiden Macs (Konfiguration) und die Dropbox-Warnung
     in `src/ailsa/record/workspace.py` für Ein-Rechner-Läufe abschwächen (sonst sehen die Agenten sie beim Start);
     (b) Datenbanken: in Dropbox (5,3 GB Sync, beide Macs gleich) oder unsichtbar unter `~/Library/Application Support/ailsa`
     (kein Sync). Empfehlung Dropbox; alte DB-Fassungen (v5, Zwischenfassung, 8,7 GB) und `~/ailsa-backup` (5,5 GB) nach
     Ponder archivieren, dann löschen, nur mit Ja.
  3. *MiMo:* wartet auf Antwort des Rechenzentrums oder auf Ivan (Oberfläche, API-Schlüssel, direkter Modellzugang).
     Mit Schlüssel: Modellliste, Werkzeugaufrufe, Tempo prüfen, dann ailsa-lite über OpenCode auf Sheldon.
- **Nächste kleine Schritte:** volle Testsuite auf Sheldon nach der outlsd-Korrektur; Aufgabe „pick hsqc erkennt
  nicht editiertes HSQC als editiert“ (`.planning/todos/pending/2026-12-16-pick-hsqc-false-edited.md`); interaktive Läufe
  sollen bei einem früheren Lauf auf denselben Daten deutlich warnen (heute nur Vermerk); 23 Minuten Stillstand im
  Laptop-Lauf vom 16.12. (Meldungen des LSD-Ingenieurs kamen spät beim Koordinator an) untersuchen.
- **Fallstricke:** `gsd-sdk query milestone.complete` kürzt STATE.md und füllt MILESTONES.md mit Müll (danach diffen);
  herdr-Shells behalten ihren alten PATH (`command -v LSD` nach jedem Lane-Start); in zsh nie eine Variable `path`
  nennen; die Claude-Erweiterung ist nur im Chrome auf vitus verbunden, nicht auf dem Laptop.

**Vorher (2026-12-15, abends) — Meilenstein v11.0 ABGESCHLOSSEN und archiviert:**

- **Draco `/work` geräumt (17.12.):** Draco `/work` lief am 16.12. voll (Rundmail des URZ). Auf Christophs Freigabe sind
  `ailsa-1081`, `csp5-coconut`, `nmrnetpp`, `faulon-ng` und `shiftpred` dort gelöscht; was sich lohnte, liegt auf Sheldon
  unter `/mnt/raid_drive/chris/draco-work-2026-12/<ordner>/` (README dort, Prüfsummen gegen Draco verglichen). Die
  Datenbank v5 liegt auf vitus (`~/ailsa-db/ailsa-derep-v5.db`) und bei figshare (Version 5), der shiftpred-Export für
  COCONUT auf Sheldon unter `/mnt/raid_drive/chris/ailsa-1081/shiftpred/`. Alle Draco-Pfade weiter unten und in den
  Phasen 108.1/108.2 sind damit historisch. Die Batch-Skripte `scripts/draco_*.sbatch` nehmen ihr Verzeichnis aus
  `$AILSA_SP_DIR` und brauchen keine Änderung.

- **Archiviert:** `milestones/v11.0-ROADMAP.md` und `milestones/v11.0-REQUIREMENTS.md`, Eintrag oben in
  `MILESTONES.md`; ROADMAP.md auf eine aufklappbare Liste plus Ergebnis gekürzt; REQUIREMENTS.md entfernt (der
  nächste Meilenstein legt eine neue an). 44 von 45 Anforderungen erfüllt, MEAS-02 bewusst nicht gewählt.
- **Entscheidungen beim Abschluss (Christoph, 15.12.):** ohne eigene Gesamtprüfung abgeschlossen (jede Phase
  einzeln verifiziert; Phase 111 mit voller Testsuite, Gleichstand vitus–Sheldon und Demo-Lauf); Phase 105.1
  (schlanker Skill für offene Modelle) als beendet mit Negativergebnis archiviert; drei Merkzettel in den nächsten
  Meilenstein übernommen (siehe Deferred Items).
- **Phase 104 nachgetragen:** der damals zurückgestellte PyPI-Upload ist in `104-HUMAN-UAT.md` und
  `104-VERIFICATION.md` als erledigt eingetragen (ailsa 0.1.0 seit 15.12. auf PyPI).
- **Tag `v11.0` nicht neu gesetzt:** er steht seit Phase 111 öffentlich auf dem Release-Commit und bleibt dort.
- **Werkzeug-Falle:** `gsd-sdk query milestone.complete` hat STATE.md auf ein Gerüst gekürzt (alle
  ~900 Zeilen unter Current Position gelöscht) und in `MILESTONES.md` wahllos Abweichungsprotokolle als Ergebnisse
  eingetragen. Beides wurde aus git wiederhergestellt und von Hand geschrieben. Beim nächsten Abschluss das
  Werkzeug nur für die Archivkopien nutzen und STATE.md/MILESTONES.md danach prüfen.
- **Lane-Umgebung (15.12.):** Lane in frischer Shell neu gestartet; die herdr-Shell vom 30.11. hatte noch den alten
  PATH (Intel-LSD 3.4.9 vorn, `~/opt/ailsa-bin` fehlte). Das PATH-Voranstellen ist in dieser Lane nicht mehr
  nötig. Miniconda-`ailsa` zeigt jetzt auf den neuen Ordner (fiele sonst mit der `lucy-ng`-Verknüpfung aus);
  `~/.zsh_history` gehörte root und liegt als `~/.zsh_history.root-2024-03` beiseite. Die faulon-ng- und die
  shiftprediction-Lane laufen noch in Shells vom 30.11. (alter PATH).
- **Push:** alle Commits seit dem Push vom 15.12. (Abschluss Phase 111, Prüfkorrekturen, dieser Abschluss) liegen
  lokal; öffentliches Repo, also nur mit Christophs Ja.
- **Nicht geliefert: die Weboberfläche (Korrektur 16.12., Christoph hat es bemerkt).** Sie war ein Grund für den
  Umbau. v11.0 hat nur ihr Fundament gebaut (das Laufprotokoll, Stufe R0a der Spezifikation) und die alte Oberfläche
  entfernt; die neue (R0b, R1 Betrachter für fertige Läufe, R2 live, R3, R4) sollte laut Spezifikation ein eigener
  Meilenstein werden, kam aber nie auf den Plan, und beim Abschluss am 15.12. habe ich sie übersehen. Spezifikation
  2.3, Prototypen und Christophs 22 Antworten: `.planning/research/webview-redesign/` (lokal, nicht im Repo).
- **Nächster Schritt:** neuer Meilenstein mit `/gsd-new-milestone` (Christoph tippt). Kandidaten: die Weboberfläche
  (ausstehend aus v11.0), faulon-ng als zweiter Strukturgenerator, 13C-Konsolidierung, Teamvergleich fürs Paper.
- Die offenen Entscheidungen, kleinen Aufgaben und Fallstricke im Block darunter gelten weiter; nur dessen Punkt
  „Meilenstein abschließen“ ist erledigt.

**Vorher (2026-12-15, nachmittags) — Phase 111 (Repository und Rechner) ABGESCHLOSSEN (Verifikation bestanden 5/5; letzte Phase von v11.0):**

- **Phase 111 abgeschlossen.** Codeprüfung danach: ein echter Fehler im neuen Wächter-Schutz (hielt nach zwei Kontingent-Abbrüchen fälschlich an), Pfadprüfung von `--remote-repo`, Formeldatei-Suche im Paket und eine zu starke Folienzeile, alle behoben und getestet (`111-REVIEW.md`, `111-REVIEW-FIX.md`). Diese Korrekturen liegen wie die Abschluss-Commits lokal; nächster Push nur mit Christophs Ja. Bewusst offen aus der Prüfung: die Formel-Suchschleife in `case.md` (Skill-Text), `scripts/example-terpineol/` schreibt `Molecular-Formula.txt`, keine Prüfung, dass die Skill-Verknüpfungen zum gewählten Checkout passen.
- **PyPI-Seite geprüft** (Browser): alle Sprungmarken funktionieren (PyPI setzt `user-content-` davor).
- **Nächster Schritt:** Meilenstein v11.0 abschließen mit `/gsd-complete-milestone` (Christoph tippt).

- **Umgezogen:**
  - Arbeitskopie jetzt `~/Dropbox/develop/ailsa`; `~/Dropbox/develop/lucy-ng` ist eine Verknüpfung darauf (Brücke für
    andere Lanes und den Laptop, entfernt nur Christoph).
  - Auto-Gedächtnis kopiert nach `~/.claude/projects/-Users-steinbeck-Dropbox-develop-ailsa/memory/` (alter Schlüssel
    bleibt als Sicherung).
  - Sheldon: neuer Checkout `/mnt/raid_drive/chris/ailsa` (Remote `https://github.com/steinbeck/ailsa.git`, venv als exakte
    Kopie der alten Paketliste, DB-Verknüpfung auf `/mnt/raid_drive/chris/ailsa-db/`); `~/.local/bin/ailsa` und die
    Skill-Verknüpfungen zeigen dorthin. Rückweg: `ln -sfn /mnt/raid_drive/chris/lucy-ng/.venv/bin/ailsa
    ~/.local/bin/ailsa` und `/mnt/raid_drive/chris/lucy-ng/.venv/bin/ailsa skill install ailsa --target claude --link`,
    Wächter mit `--remote-repo /mnt/raid_drive/chris/lucy-ng --parity-waive code.tree_hash`.
  - Alter Startdienst `de.doktor-steinbeck.lucyng-uat-watchdog` gelöscht.
- **Belegt:** volle Testsuite auf Sheldon 3599 bestanden, 0 fehlgeschlagen; ruff 267 wie zuvor; mypy bricht in alter
  und neuer Umgebung gleich an Typstub-Syntax von numpy/rdkit ab (Umgebung, keine Verschlechterung). Gleichstand
  vitus–Sheldon ohne Ausnahme. Prüflauf DEMO1 über den Wächter: richtig auf Rang 1 in 19,6 min.
- **Veröffentlicht (Christophs Ja, 15.12.):** Push `391a2825..7813f59c`; Tags `v11.0` und `v0.1.0` auf `9cb97d39`;
  Release-Seite https://github.com/steinbeck/ailsa/releases/tag/v0.1.0; `ailsa` 0.1.0 auf PyPI (Wheel und sdist,
  Prüfsummen = Build, sauber von PyPI installiert); shiftpred 1.2.0 hat die shiftprediction-Lane vorher auf PyPI gestellt.
  Commits nach dem Push (Zusammenfassungen 09–11, Tracking, dieser Block) liegen lokal und gehen mit dem nächsten
  Push hinaus (öffentliches Repo: nur mit Ja).
- **Erste Prüfungen der neu gestarteten Lane:** `pwd` = `/Users/steinbeck/Dropbox/develop/ailsa`; neue Sitzungsdatei
  unter `~/.claude/projects/-Users-steinbeck-Dropbox-develop-ailsa/`; `readlink ~/.claude/commands/ailsa` zeigt in den
  neuen Ordner; `~/.venvs/ailsa-pinned/lib/python3.12/site-packages/_editable_impl_ailsa.pth` nennt
  `/Users/steinbeck/Dropbox/develop/ailsa/src`; `ailsa --version` = 0.1.0.
- **Offene Entscheidungen bei Christoph (jede für sich):**
  1. *Alten Sheldon-Checkout löschen:* `/mnt/raid_drive/chris/lucy-ng` ist nur noch Rückfall für die Demo am Mittwoch.
     Darin liegt aber auch `data/reference/lucy-ng-derep-schema3-2026-07.db` (3,1 GB), die alte Datenbank, mit der
     der Benchmark womöglich lief; die muss vorher nach `/mnt/raid_drive/chris/ailsa-db/` (und auf Ponder) wandern.
     Empfehlung: nach der Demo die alte DB umziehen und dann den Ordner löschen; nur mit Ja.
  2. *Verknüpfung `~/Dropbox/develop/lucy-ng` entfernen:* erst wenn Paper-, faulon-ng- und shiftprediction-Lane
     umgestellt haben (Nachrichten am 15.12. verschickt; Paper-Lane per Datei). Bis dahin stehen lassen.
  3. *Alten Gedächtnisordner* `~/.claude/projects/-Users-steinbeck-Dropbox-develop-lucy-ng` (530 MB, meist
     Sitzungsprotokolle) löschen: frühestens wenn die neue Lane eine Weile sauber läuft; nur mit Ja.
  4. *Sheldons Systemplatte:* Eine Datei im uv-Zwischenspeicher unter `/home/chris` ist unlesbar (Ein-/Ausgabefehler,
     defekter Sektor). Wer Sheldon administriert, sollte die SMART-Werte prüfen und die Home-Verzeichnisse sichern;
     wir haben keine Root-Rechte. Die Demo-Kette (LSD, Claude, Skill) ist vollständig lesbar.
  5. *Teamvergleich fürs Paper:* ein Durchgang des neuen Skills ohne Team auf derselben Stichprobe (~1
     Wochenkontingent); erst entscheiden, wenn das Paper die Zahl braucht.
  6. *faulon-ng als zweiter Strukturgenerator* für große Moleküle, an denen LSD scheitert: Empfehlung ja, als eigene
     kleine Phase jetzt nach 111.
  7. *13C-Konsolidierung über drei Lanes:* AILSAs Bedingungen sind angenommen (eigene Phase, Messung nur offline);
     zur Konsolidierung selbst steht die Entscheidung aus.
- **Kleine Aufgaben:**
  - `docs/INSTALLATION.md` sagt, der HOSE-Generator installiere sich unter Python 3.10/3.11 automatisch; er liegt nicht
    auf PyPI, der Satz ist falsch.
  - Die Berechtigungsregel `Bash(lucy *)` in Christophs `~/.claude/settings.json` ist überflüssig (Befehl gibt es nicht
    mehr); seine Datei, nur auf Wunsch.
  - Ein Blick im Browser, ob die Sprungmarken auf https://pypi.org/project/ailsa/0.1.0/ funktionieren (automatisch
    nicht prüfbar).
  - Meilenstein v11.0 abschließen (`/gsd-complete-milestone`): Phase 111 war die letzte; die Folien sind schon aktuell.
- **Fallstricke:**
  - Die Lane im echten Ordner starten, nicht über die Verknüpfung, sonst landet das Gedächtnis unter dem alten Schlüssel.
  - In zsh `"${S}:refs/…"` mit geschweiften Klammern, sonst liest zsh `$S:r` als Pfadmodifikator.
  - Auf Sheldon den uv-Zwischenspeicher aufs RAID legen (`UV_CACHE_DIR=/mnt/raid_drive/chris/ailsa-111/uv-cache`).
  - twine 6.2.0 kann Metadaten 2.5 nicht; `uvx --from twine twine …` (7.0) nehmen.
  - PyPI-Seiten liefern an Skripte nur eine Bot-Abwehr.

**Vorheriger Stand (2026-12-15, vormittags) — Phase 110 ABGESCHLOSSEN (Vergleichslauf; Verifikation bestanden 6/6), gepusht:**

- **Ergebnis:** Überarbeiteter Skill 0.3.2, volles System, zweimal über die 25er-Stichprobe (Team-Route, Opus 5.5,
  3 h je Lauf): 19 und 19 von 25 auf Rang 1 (Top 10 ebenso), alter Benchmark auf derselben Stichprobe 13 (korrigierte
  Antwortliste; vorher 12). Maßstab ≥ 20 von 50 → 38, klar erreicht. Übereinstimmung der Durchgänge 23/25. Kein
  Datensatz in beiden Durchgängen verloren, 6 in beiden neu gewonnen. Fehlschläge fast nur große Moleküle; in 3
  Datensätzen erzeugt LSD die Wahrheit nie. Bericht `110-COMPARISON.md`, öffentlicher Abschnitt in `docs/BENCHMARK.md`,
  Notiz an die Paper-Lane (`ailsa-paper/.planning/answers-from-lucy-ng-2026-12-15-comparison-run.md`).

- **Geschlossener Benchmark angeglichen** an die korrigierte Antwortliste (7 Korrekturen, Paper Runde 21): 182/256 Rang 1
  (71,1 %), 193 Top 10; README und BENCHMARK.md.

- **Christophs Entscheidungen in der Phase:** Kontingentgrenze schrittweise 50 → 60/70 (Durchgang 1) und 70/85/90/95 %
  (Durchgang 2); Maßstab trotz Korrektur bei 20 belassen; Wächter als Hintergrundprozess statt herdr-Pane (globale
  CLAUDE.md-Vorlage geändert, auf vitus und caffeine verteilt, Laptop noch nicht).

- **Gepusht:** `b73cc8d0..391a2825` (34 Commits, Christophs Ja 2026-12-15). Danach lokal: Plan-08-Summary und
  Phasenabschluss.

- **Läuft gerade:** nichts. Arbeitsdaten: Sheldon `/mnt/raid_drive/chris/ailsa-110/` (Durchgänge, je ~10–14 GB),
  Kopie auf Ponder (Dateizahl und Bytes gleich), private Auswertung `~/Dropbox/develop/data/nmrdata/phase110-comparison/`.

- **Gruppenmeeting Mi 16.12.:** Live-Demo DEMO1, Generalprobe am 15.12. in 16 min
  richtig auf Rang 1; Blindkopie auf Sheldon `/mnt/raid_drive/chris/ailsa-demo/data/DEMO1/`; Details
  `~/Dropbox/develop/data/nmrdata/nmrxiv-demo-2026-12/README.md`. Rückfall: Bericht der Generalprobe, sonst CASE72.

- **Offene Entscheidungen bei Christoph (ohne Eile, jede einzeln erklären):**
  1. *Teamvergleich fürs Paper:* Der alte Benchmark lief ohne Agententeam; ein Gutachter wird fragen, was das Team
     bringt. Ein Durchgang des neuen Skills ohne Team (Helfer nacheinander) auf derselben Stichprobe beantwortet das,
     kostet ~25 Läufe ≈ ein Wochenkontingent und zeigt nur Unterschiede ab etwa drei Datensätzen. Empfehlung: erst
     entscheiden, wenn das Paper sagt, ob es die Zahl braucht.

  2. *faulon-ng als zweiter Strukturgenerator:* Bei großen Molekülen erzeugt LSD die Wahrheit oft nie (3 der 5
     Verlust-Datensätze). faulon-ng bietet an, solche Fälle privat auf Draco zu rechnen (Test 10.12.: 6/10 auf Rang 1,
     je 31 min); wir geben nur Fallnummern. Empfehlung: ja, als eigene kleine Phase nach 111.

  3. *13C-Konsolidierung über drei Lanes:* Entwurf von faulon-ng (Version 4); AILSA würde nach 111 die
     Erkennungsstatistik aus einer gemeinsamen Atomtabelle beziehen und den eigenen HOSE-Vorhersager streichen; Messung
     nur offline (Log-Loss, Vorgabenvergleich), kein neuer Agenten-Benchmark (Christoph 14.12.). Seine Zustimmung zu
     AILSAs Bedingungen liegt vor; zur Konsolidierung selbst steht die Entscheidung aus.

  4. *Push der 2 Abschluss-Commits* (Plan-08-Summary, Phasenabschluss): öffentliches Repo, also nur mit Ja; am besten
     mit der nächsten Arbeit.

  5. *Paketrest `lucy_ng`* in Sheldons Checkout-venv lässt einen Test scheitern; `uv pip uninstall lucy-ng` dort ist
     harmlos. Empfehlung: entfernen, nur mit Ja.

- **Kleine Aufgaben (Todos, nach 110 frei):** lsd2sml für SENECA (Feldliste von faulon-ng in der Todo-Datei);
  Wächter-Endlosschleife bei übersprungenem Fall und Groß-/Kleinschreibung der Formeldatei; Folien
  (`docs/infographics/`) zeigen noch 180/256 (beim Meilensteinabschluss); Phase-109-Reste (ELIM-Warnung, Aromatizität in
  34 Fragmenten); support-Beschreibung und Namensnennung in der nächsten DB-/Zenodo-Version.

- **Fallstricke dieser Phase:** Hintergrund-Wächter mit `kill` (SIGTERM) beenden, SIGINT wird von nohup-Jobs ignoriert;
  Kontingentstand im Snapshot kann von fremden Sitzungen kommen (einmal 34 % statt 52 %); die Formeldatei muss auf
  Sheldon `molecularformula.txt` heißen; die Bash-Umgebung braucht `~/opt/ailsa-bin` vorn im PATH (sonst alte LSD-Kopie).

- **Nächster Schritt:** Phase 111 (Repository und Rechner auf „ailsa“, v11.0-Tag, PyPI) mit `/gsd-discuss-phase 111`.

**Vorheriger Stand (2026-12-09) — Phase 109 ABGESCHLOSSEN (CASE-Ablauf überarbeitet; Verifikation bestanden, 3/3), gepusht:**

- **Erreicht:** Skill 0.3.2. Team über benannte Agenten-Aufrufe, zwei direkte Wege (LSD-Ingenieur ↔ Advocatus
  Diaboli, beide → NMR-Chemiker), Koordinator spricht man als `main` an. Drei harte Sperren im CLI (Löser nur nach
  inhaltsgebundener Freigabe, Ergebnis nur nach protokollierter Namensprüfung, Koordinator rechnet nicht selbst;
  Exit 3). Genaue shiftpred-Stufe im Ranking, Abstand Rang 1/2, feste ppm-Grenzen entfernt. Regelinventur: 211
  behalten, 29 ersetzt, 37 gestrichen (`109-RULES.md`, Belege privat). Wartebefehl `ailsa lsd wait`, Zeitbudget
  `ailsa run budget` (Reserve 1260 s, Abschluss 720 s, aus den Läufen gemessen). Fragment-DB neu gebaut
  (Atomnummern-Fehler), auf beiden Rechnern, Kopie auf Ponder.

- **Prüfläufe:** Runde 1 4/8 (Löser im Hintergrund weckte niemanden), Runde 2 6/8 ohne Anstoß (t5/t6 nach 4 h am
  Limit), Beleglauf mit 45 min Grenze: sauber nach 27,9 min abgeschlossen. Abnahme nach Christophs Entscheidung
  (Runde 2 + Beleglauf) erfüllt. Kontingent danach 26 %.

- **Offen, ohne Eile:** `ailsa lsd validate` warnt noch bei ELIM > 3, obwohl der Skill diese Grenze nicht mehr nennt;
  `ailsa run budget` endet ohne aktiven Lauf mit Exit 1; Paketrest `lucy_ng` in Sheldons Checkout-venv (ein Test rot);
  34 Fragmente mit falsch erkannter Aromatizität; Arbeitsdaten unter `/mnt/raid_drive/chris/ailsa-109/` (Testläufe
  behalten bis nach Phase 110); `/mnt/raid_drive/chris/ailsa-1082/` am 2026-12-09 mit Christophs Ja aufgeräumt
  (79 → 23 GB; behalten: finale DB, COCONUT-Quelle, Vorhersageteile, Entfernungslisten, Pakete r2; alles auch auf Ponder); `data/reference/superseded-109/` (alte Fragment-DB, untracked, nie `git add`).

- **Läuft gerade:** nichts (Sheldon, Ponder, Draco für diese Lane leer; Wächter-Panes geschlossen).
- **Offen bei Christoph:** Paketrest `lucy_ng` (dist-info aus der Zeit vor der Umbenennung) in Sheldons Checkout-venv
  `/mnt/raid_drive/chris/lucy-ng/.venv` lässt `test_console_script_entry_points_registered` scheitern. Entfernen mit
  `uv pip uninstall lucy-ng` in dieser venv ist harmlos (der zweite Checkout besteht den Test); danach wäre die Suite
  auf Sheldon ganz grün. Empfehlung: entfernen. Nur auf sein Ja.

- **Paper-Lane:** Benchmark-Korrektur (14 nicht blind, 169/242 = 69,8 %) ist in `docs/BENCHMARK.md` und gepusht; Notiz
  `ailsa-paper/.planning/answers-from-lucy-ng-2026-12-08-nonblind.md`. Nicht neu gerechnet: der Satz zur
  shiftpred-Neubewertung in `docs/BENCHMARK.md` („Without the two non-blind datasets that are in this sample …").

- **Lokal, ungepusht:** zwei Commits nur an STATE.md (Übergabe, Aufräumvermerk); gehen mit dem nächsten Push hinaus.
- **Fallstricke dieser Phase:** pytest-Dateien aus `tests/` und `tests/record/` nicht gemischt auf einer Kommandozeile
  (sonst fehlen die Fixtures aus `tests/record/conftest.py`); `state.advance-plan` meldet „last_plan“ obwohl Pläne
  fehlen (Zählung aus dem ersten Plansatz), Fortschritt aus ROADMAP/SUMMARY-Dateien lesen; Subagenten, die auf eigene
  Hintergrundarbeit warten, nur stoppen wenn ihr SUMMARY steht (Prüfrunden-Agenten warten legitim); ein Executor hat
  einmal `sed -i` auf eine private Datei gesetzt — Verbot in jedem Prompt wiederholen; nach Prüfrunden die
  Wächter-Panes schließen, sie nehmen Christoph sonst den Platz in der Lane.

- **Nächster Schritt:** Phase 110 (Vergleichslauf) mit `/gsd-discuss-phase 110`.

**Vorheriger Stand (2026-12-07, ~16:00) — Phase 108.2 ABGESCHLOSSEN (Verifikation bestanden, 5/5), alles gepusht:**

- **Erreicht:** Der COCONUT-Teil der Referenzdatenbank kommt jetzt aus dem COCONUT-2.0-Dump vom Dezember 2026
  (sha256 0eca8a22…). 21.078 Einträge sind entfernt (14.143 in den Issues von Steinbeck-Lab/coconut als Nicht-Naturstoff
  markiert: #878, #880, #428, #759, #881 Stufen 1+2a, #882; 6.935 nur wegen beschädigter Struktur), 1.080.183 bleiben.
  Stereo-Varianten markierter Strukturen fliegen mit (D-17 `remove-all`; Christoph hat „Organismus mit Literaturstelle in
  COCONUT" als Naturstoff-Beleg verworfen). shiftpred 1.2.0 (genaue Stufe) neu gerechnet; Version 6 live auf Sheldon
  und vitus (md5 20cd7ded…, alte Dateien behalten).

- **Veröffentlicht (Christoph, 2026-12-07):** figshare 31073554 **Version 6** (Datei 72320854, Zip-md5 d13ad76a…, jetzt
  `DATABASE_URL`) und Zenodo-Verschiebungsdatensatz **2.0** doi:10.5281/zenodo.24927199 (11 Dateien inkl.
  Entfernungsliste; in allen Texten die Konzept-DOI 10.5281/zenodo.24872451; Lizenzwortlaut CC0 laut
  COCONUT-Downloadseite). API-Prüfung und echter Testdownload bestanden.

- **Quellenangabe (Christoph, 2026-12-07):** COCONUT wird NUR mit dem NAR-Paper zitiert (Chandrasekhar et al., Nucleic
  Acids Res. 53, D634 (2025), doi:10.1093/nar/gkae1063); die alten Sorokina-Publikationen nie mehr
  (`scripts/coconut_credit.py check` und der Outside-Face-Check lehnen sie ab). Versionsgeschichte: Versionen 1–5 nutzten
  eine frühere COCONUT-Ausgabe, Versionen 1–4 die von J.-M. Nuzillard veröffentlichten vorhergesagten Verschiebungen.

- **Ergebnisse** (`108.2-MEASUREMENT.md`): Dereplikation Rang 1 von 102 auf 108 der 234 bewerteten Läufe (6:0,
  p 0,031); HOSE-Weg 138 gegen 135 von 202 (p 0,375, im Zufall); Detektionsstatistik Log-Loss +0,0023. Todos für
  Phase 109: Log-Loss, Rangverlust bei vorhandener Antwort, widerrufene Antwort, Atomindex-Basis im DB-Pfad.

- **Gepusht:** `28218e58..daa2c62d` (beide Male mit Christophs Ja).
- **Läuft gerade:** nichts (Sheldon, Ponder, Draco für diese Lane leer).
- **Offen bei Christoph (Aufräumen, kein Zeitdruck):** (1) Auf Sheldon liegen unter `/mnt/raid_drive/chris/ailsa-1082/`
  79 GB Arbeitsdaten der Phase (Dump-Auszüge, Vorhersageteile, DB-Zwischenstände, Messungen). Die fertigen
  DB-Versionen, Entfernungslisten und Pakete sind auf Ponder gesichert, die Ergebnisse privat auf vitus. Löschen gibt
  Platz auf dem geteilten RAID frei, verliert aber die Zwischenstufen (Neuaufbau kostete einige Stunden); Empfehlung:
  die großen Zwischenstände löschen, Entfernungsliste, Vorhersageteile und finale DBs behalten. Dazu die kleinen
  Ordner `ailsa-1082-scratch/` und `ailsa-1082/meta12/`. (2) `~/Dropbox/temp/superseded-1082-pre-review/` enthält die
  überholten Upload-Pakete von vor der Code-Prüfung; kann weg. (3) Weiter zurückgestellt: Passphrase für vitus
  `~/.ssh/id_ed25519` (das URZ verlangt für Draco Schlüssel mit Passphrase; Phase 108.2 brauchte Draco nicht).

- **Nächster Schritt:** Phase 109 (CASE-Workflow überarbeiten) mit `/gsd-discuss-phase 109`.
- **Fallstricke dieser Phase:** Ausführende Subagenten haken Anforderungen in REQUIREMENTS.md vorschnell ab (im Prompt
  verbieten); Subagenten, die nach dem Bericht „auf eigene Hintergrundarbeit warten", beenden (TaskStop), sonst wachen
  sie später auf; Sheldon erreicht Ponder direkt nur über den vollen Hostnamen, nicht über den Alias; macOS hat
  kein `setsid` (nohup nehmen); veröffentlichte Zenodo-/figshare-Einträge immer per API gegenprüfen (Version 2.0 war
  zuerst ohne die großen Dateien und mit altem Beschreibungstext online); Planungstexte mit dem Wort für den privaten
  Zugang neutral formulieren; Christophs Regel: keine Behaltensregel vorschlagen, ohne ihm die betroffenen Einträge mit
  Metadaten zu zeigen.

**Resume here (2026-12-06) — Phase 108.1 COMPLETE (verification passed):**

- Pushed `995ed732..c3968de5` (2026-12-05, owner's yes). Phase-close commits after that are local (push needs the owner's yes).
- Public: figshare item 31073554 **version 5** (file id 72269005, md5 ed0584048d8006192dcebeec3e7867d5; full description
  re-published 2026-12-06) and the standalone **Zenodo shift dataset doi:10.5281/zenodo.24872452** (description
  corrected; version field and related identifiers still empty — optional, with the next version).

- **Credit rule (owner, 2026-12-07, replaces the one of 12-05):** COCONUT is cited only with the NAR paper
  (Chandrasekhar et al. 2025, doi:10.1093/nar/gkae1063); the publications about the old COCONUT release are not
  cited anywhere (COCONUT was rewritten and re-curated). History sentence: versions 1–5 used an earlier COCONUT
  release; Nuzillard's dataset only supplied the shifts of DB versions 1–4. `scripts/coconut_credit.py check` and the
  outside-face check forbid the old citations.

- Results (108.1-MEASUREMENT.md): rank 1 on 202 graded benchmark runs 139 (old) → 148 (shiftpred fast/accurate),
  top 10 unchanged; 142-set check 0.965 vs 0.866; rebuilt HOSE table ≈ old.

- Hosts: v5 live on vitus (`~/ailsa-db/ailsa-derep.db`, symlinks) and Sheldon (old v4 kept as `ailsa-derep-v4.db`).
  Benchmark run folders backed up on Sheldon, Ponder and vitus (`~/ailsa-backup/backup-sheldon-2026-12-04/`).
  Draco cleaned up (4.8 GB left: predictions, v5, measurements). Sheldon system SSD worn out — admins informed by mail.

- Next: **Phase 108.2** (inserted 2026-12-06, owner: "gehen wir gleich an, nach einem Compact"): rebuild the COCONUT
  part from a fresh export of the current COCONUT (old v5 had many structure problems); before prediction remove all
  non-NP structures flagged in the existing Steinbeck-Lab/coconut issues (owner 2026-12-06; ~35 curation issues) →
  `/gsd-discuss-phase 108.2`;
  then Phase 109. Deferred by the owner (2026-12-06): passphrase for vitus `~/.ssh/id_ed25519` (Draco rules require
  passphrase-secured keys).

- Running: nothing (Sheldon, Draco and Ponder idle for this lane). Local commits not pushed yet: the 108.2 roadmap
  entries (`917869af`, `fb01d4b9`) — push needs the owner's yes, best together with the next work.

- Pitfalls of this phase: the uni VPN on vitus cuts Tailscale (owner cannot reach the lane while it is up); `srun`
  without `-n 1` ran commands twice on Draco; SQLite on Draco `/work` (BeeGFS) is ~100x slower — copy DBs to the
  node-local `/scratch` in the job; Python envs belong in Draco `/home`, not `/work` (URZ rules); Sheldon's system SSD
  is worn out (keep work and uv caches on the RAID); ranking-harness `imap` writes in order, so its counter lags;
  re-ranking with the old HOSE path takes about a day for the 256 runs, the shiftpred arms a few hours.

**Update 2026-12-04 ~14:15 (plan 10 done except runtime): WAITING ON four re-rank arms on Sheldon** (`hose-v4`, `fast`, `accurate`, `accurate-solvent`; status `/mnt/raid_drive/chris/ailsa-1081/rerank/<label>.status`, job table in `ailsa-1081/STATUS.md`). Harness = CLI verified; accurate env is `venv-accurate3`; Sheldon has a bad block in `/home/chris/.cache/uv` and was rebooted twice today. See `108.1-10-SUMMARY.md`.

**Update 2026-12-05 ~14:10 local: plan 13 COMPLETE** — all six re-rank arms exit=0 (`hose-new-all` 12:04 UTC), no orphans, outputs copied to `sheldon-out/` with equal sha256, shifts DB quick_check ok. Next: plan 14 (local grading). The block below is the earlier state.

**Resume here (2026-12-04, ~22:50 local) — was waiting on two slow Sheldon re-rank arms (now finished):**

- Sheldon back since 2026-12-04 ~11:10 UTC (rebooted twice; RAID clean; system disk has an unreadable block in
  `/home/chris/.cache/uv` — use a uv cache on the RAID). Plans done: 01–12, 16 (SUMMARYs); 13 partial (Task 1 on
  Draco, dereplication done; `hose-new-all` running); 10 done except the `hose-v4` arm.

- Waiting on: `/mnt/raid_drive/chris/ailsa-1081/rerank/{hose-v4,hose-new-all}.status` last line `exit=0` (old SQLite
  HOSE path is slow; `imap` writes in order, so the counter lags). Then: plan 13 finish (orphan check, copy `rerank/`
  to `~/Dropbox/develop/data/nmrdata/shiftpred-1081/sheldon-out/`), plan 14 (local grading, MEASUREMENT.md, variant
  already decided "all"), plan 15 (vitus switch + Sheldon swap; v5 candidate already on Sheldon as
  `ailsa-db/ailsa-derep-v5-candidate.db`), plan 17 (gate), plan 18 (owner uploads, push).

- **Access now independent of Sheldon:** vitus reaches Ponder, Draco, Ara and caffeine without Sheldon (set up
  2026-12-04; details in the lane's private notes;
  backup `~/.ssh/config.bak-2026-12-04`). The laptop configuration still goes through Sheldon.

- **Backups of the benchmark run folders** (83 GB → 5.7 GB zstd, sha256-verified): Sheldon
  `backup-2026-12-04/`, Ponder `/media/data_drive_big/stein/backup-sheldon-2026-12-04/`, vitus
  `/Users/steinbeck/ailsa-backup/backup-sheldon-2026-12-04/`.

- Draco intermediates deleted with the owner's OK (serial cross-checks bit-identical); DB copies, envs, v5/, figshare/,
  zenodo/ kept until phase end. Open owner decision (deferred by him): passphrase for vitus `~/.ssh/id_ed25519`
  (Draco rules require passphrase-secured keys).

**Earlier resume block (2026-12-03, ~23:40 local) — Phase 108.1 executing, BLOCKED on Sheldon:**

- Done (local commits, not pushed): plans 01–09, 11, 12 with SUMMARYs; outside-face check fixed (`18defa5f`).
  Draco recomputation finished (`MERGE exit=0`), output copied to Sheldon, imported into the DB copy
  `/mnt/raid_drive/chris/ailsa-db/…1081-shifts.db` (see `108.1-07-SUMMARY.md`); Zenodo export built on Sheldon.

- **Sheldon went down at ~23:35 local** (I/O error on `/mnt/raid_drive`, then every SSH connection closed by the
  remote side). Draco/Ponder/caffeine are reached through Sheldon, so all compute is cut off from vitus.

- On return: (1) check `/mnt/raid_drive/chris/ailsa-1081/STATUS.md` and the two `hose-*/hose-*.exit` files; a
  build that died is resumed with its `run.sh` without `--fresh` (all-values variant ~15 h, supported ~5 h);
  (2) re-run plan 10 from Task 1 (`venv-accurate` is corrupt — build `venv-accurate2`, see
  `~/Dropbox/develop/data/nmrdata/shiftpred-1081/rerank/PLAN10-STATUS.md`); then plans 13–18 in order.
  Owner actions (figshare v5 + Zenodo uploads, push) stay in the final wave.

- **Update 2026-12-04 ~02:40 local (owner put vitus on the uni VPN until 08:45; direct access to Draco/Ponder):**
  Sheldon pings but its sshd resets every connection → needs a reboot on site. **Draco fallback done:** the shifts
  DB and both hose variants were rebuilt on Draco (`/work/jo35caz/ailsa-1081/db/ailsa-derep-1081-{shifts,all,supported}.db`;
  parallel 90-part build, equality gate vs serial PASS; serial builds still running as cross-check, all-values done
  ~17:30 UTC) — details in `~/Dropbox/develop/data/nmrdata/shiftpred-1081/DRACO-FALLBACK.md`; merge script
  `scripts/merge_hose_stats.py` (`3968beaf`). So the Sheldon hose builds need NOT be resumed. **Code review** done
  (`108.1-REVIEW.md`, 4 critical / 12 warnings) and **all 16 fixed** (`108.1-REVIEW-FIX.md`, `ece71afa..3c3d91b3`).
  Running on Draco now: plan 13 Task 1 measurements and plan 10 Task 3 (142 sets; on Draco, never Sheldon).
  Still needs Sheldon: plan 10 Tasks 1–2 (256-run re-rank) and plan 13 Task 2 (dereplication on run folders,
  new-HOSE ranking arms). Do not update the Draco clone `code/` before the serial builds end (~18:00 UTC).

**Resume here (2026-12-02 evening):**

- **Phase 108 Foundation COMPLETE** (verification passed 6/6) and **pushed**: `26a1aa74..f5d0d445` after a
  pre-push history clean-up (vendor name removed from unpushed history via filter-repo; local backup branch
  `backup/master-pre-rewrite-2026-12-02`, never pushed), then `f5d0d445..f21b89cb`. Sheldon checkouts
  (`/mnt/raid_drive/chris/lucy-ng`, `…/ailsa-106.1/repo`) at `f21b89cb`. figshare version 4 is live (file id
  72112618, md5 `3761196282634119922ac6790dc6556c`); its description lacks the prepared v4 paragraph (add with v5).

- **Phase 108.1 inserted** (owner decision 2026-12-02): shiftpred into ranking first, then rebuild reference-DB
  COCONUT shifts + HOSE stats from the existing shiftpred predictions (faulon-ng, Draco
  `/work/jo35caz/faulon-ng/srcdata/shiftpred_coconut.sdf.gz`), measured against the commercially predicted values on AILSA
  data incl. known weaknesses (E/Z, diastereomers, environments 5–15 ppm off); then figshare v5. Hand-over in
  `~/Dropbox/develop/shiftprediction/docs/HANDOVER_AILSA.md`. Next: `/gsd-discuss-phase 108.1`.

- **Benchmark regraded and pushed (`f21b89cb`):** formula rule + tautomer match + two corrected answer keys
  (see § 9 below): 180/256 = 70.3 % rank 1, top 10 191 = 74.6 %; paired 68 vs 39 on 101, p = 4.2·10⁻⁷. README,
  docs/BENCHMARK.md, deck HTML updated; **deck PDF still old** (needs a browser export). Paper lane informed via
  `~/Dropbox/develop/ailsa-paper/.planning/answers-from-lucy-ng-2026-12-02-regrading.md`.

- **Hosts:** lane on vitus = Knecht-2024 (see "Host move" below). Sheldon: LSD PATH now set for non-interactive
  shells (`~/.bashrc`, backup `.bak-2026-12-01`); world-write removed on 1466 home entries (list in
  `/mnt/raid_drive/chris/ailsa-108/perms-2026-12-02/`). Nothing running anywhere for this lane.

- **Pitfalls:** private grading (truth with identities) must run locally, never on Sheldon — the full regrade of
  one arm takes 3–32 s with `tests/case-benchmark/grade_blind.py --out …`; vendor-name scan of the push range
  before every push (`git log -p origin/master..HEAD | grep '^+' | grep -i -E 'a[c]d|35\.198\.'`); git on vitus
  needs Xcode's licence accepted (workaround `DEVELOPER_DIR=/Library/Developer/CommandLineTools`).

**Host move 2026-12-01:** the lane now runs on vitus = Knecht-2024 (MacBook Air M2, arm64, home
`/Users/steinbeck`); the MBP2019 is being switched off. Rebuilt here: `~/.venvs/ailsa-pinned` (uv, freeze
identical to Sheldon), LSD 3.5.3 native at `~/opt/LSD-3.5.3`, `~/opt/ailsa-bin` first on PATH (`~/.zshrc`),
skill installed; `ailsa check` exit 0; parity vs Sheldon exit 0, no waivers
(`~/Dropbox/develop/data/nmrdata/foundation-108/parity-108-knecht2024.json`). Plan paths switched to
`/Users/steinbeck`. On this host use `ailsa` from `~/opt/ailsa-bin` (not `~/.local/bin`, which is not on PATH,
and not `/opt/miniconda3/bin/ailsa`). Private `~/case-eval` copied without `case-data/` (see memory).

**Update 2026-11-30 midday — everything not blocked by the upload is done:**
plan 11 docs (`9a86693`) and download code (`c9cfa18`, API lookup + md5; `DATABASE_URL`/`DATABASE_SIZE_MB`
still old until publication; `DATABASE_MD5` pinned to the new zip, so the fallback fails loudly until then);
code review `108-REVIEW.md` (4 critical, 13 warnings) fixed in `108-REVIEW-FIX.md` (WR-01 skipped by
decision D-02); pre-gate 2 on Sheldon at `2c84c9b` green (2920 passed / 0 failed, ruff 267, mypy 121,
hosegen-blocked 0 failed, `ailsa check` 0 on both hosts, parity exit 0 no waivers) — see `108-11-PREGATE.md`;
pre-upload verification `108-VERIFICATION.md` (gaps IN-08/IN-02 since fixed in `c0434af`/`6a294d3`; sanitise
tests 116/116 on Sheldon at `18f608f`); FOUND-01 unchecked until publication (`18f608f`).
**After "published":** check the API (zip md5 `3761196282634119922ac6790dc6556c`), continuation for plan 10
(SUMMARY), set `DATABASE_URL`/`DATABASE_SIZE_MB` from the API, real download on Sheldon, final gate on the
final commit + `parity-108-final.json`, plan 11 SUMMARY, re-verify, close the phase, then ask about the push.

**Resume here (2026-11-30, Phase 108 paused at the owner's figshare upload):**

- Done (local commits, NOT pushed — 31 ahead of origin, public repo, push needs the owner's OK):
  plans 01–09 with SUMMARYs. `detect hhb` honest no-data; `ailsa database generate-bond-pairs`;
  fragment guard (heavy atoms from SMILES < molecule, mandatory `--formula`, `heavy_atom_fraction`,
  `LUCY_FRAGMENTS_DATABASE`); `ailsa lsd validate` (18 mechanical checks); `ailsa sanitise run|check`;
  `ailsa check` (14 capabilities); skill text uses all of them (frontier 0.2.1, lite 0.3.1);
  2D picker empty → 0 peaks; `requires_hosegen` marker. Hosts: `bond_pair_stats` 37,506 rows on
  Sheldon (built 333 s; old file kept as `/mnt/raid_drive/chris/ailsa-db/ailsa-derep-pre-bp-2026-11-29.db`)
  and vitus; fragment DB on Sheldon (`/mnt/raid_drive/chris/ailsa-db/ailsa-fragments.db`, md5 = vitus);
  vitus now `~/.venvs/ailsa-pinned` (Sheldon pins) + LSD 3.5.3; parity vitus↔Sheldon exit 0 with no
  waivers (evidence `~/Dropbox/develop/data/nmrdata/foundation-108/`, outside the repo).

- Plan 10 stopped at its `checkpoint:human-action` (task 1 done, no SUMMARY yet): public figshare
  item 31073554 is still version 3 = old schema-3 file (md5 `7ee4108a…`, checked 2026-11-30).
  Package ready in `~/Dropbox/AILSA-figshare-v4-2026-11-29/` (zip md5 `3761196282634119922ac6790dc6556c`,
  instructions + English paragraph in `VERSION-TEXT.md`). After the owner says "published": spawn a
  continuation executor for plan 10 (verify md5 via the public API, write 108-10-SUMMARY.md), then
  plan 11 (download via API, final Sheldon gate: full suite, ruff, mypy, hosegen-blocked sweep,
  `ailsa check` both hosts, final parity), then code review, verifier, phase close.

- Open owner decisions: (1) figshare upload; (3) push after the final gate.
  Upload file on the laptop since 2026-12-01: `~/Dropbox/temp/ailsa-figshare-v4-upload-2026-12-01/ailsa-derep.db.zip`
  (md5 verified; fetched by the admin lane via scp from Sheldon because Dropbox on vitus hangs).
  **When Dropbox on vitus syncs again:** add `CHECKSUMS.txt` + `VERSION-TEXT.md` to that subfolder and move the two
  root folders `~/Dropbox/AILSA-figshare-v4{,-2026-11-29}` into `~/Dropbox/temp/` under named subfolders (owner rule:
  nothing temporary in the Dropbox root). Do not touch them while the sync hangs.
  (2) RESOLVED 2026-12-01 (owner: yes): Sheldon `~/.bashrc` now exports the LSD 3.5.3 PATH above the
  non-interactive guard (backup `~/.bashrc.bak-2026-12-01`); plain `ssh sheldon 'ailsa check'` exits 0, so
  remote commands no longer need a PATH prefix.

- Pitfalls: `sed -i` on macOS leaves `.bak` files (one moved to the scratchpad); no
  `PRAGMA integrity_check` on the 4 GB vitus DB (breaks the one-minute rule); the quick test set
  takes ~55 s on vitus.

Previous status notes:
  the old skill (old results only as orientation; "good" defined in Phase 110); team spike tries
  headless named helpers briefly and the agent-driven tmux session mainly, tests the current Claude
  Code release next to 2.1.332, strict 3-of-3 criterion, stop with data if no route passes.
  (Phase 106.2 COMPLETE 2026-11-28 and pushed `e0beb5e`.)
Last activity: 2026-12-15
  (0 failed / 2411 passed); benchmark-runner chain run on the public dataset passed; verification 3/3

**Resume here (2026-11-28, Phase 107 discussed):** next `/gsd-plan-phase 107`; decisions D-01..D-08 in
`phases/107-evaluation-bench-and-team-mode-spike/107-CONTEXT.md`. Item 0a below is the 106.2 record.

**Phase 106.2 record (2026-11-28):**

0a. **Phase 106.2 executed, reviewed, verified.** All 12 plans done (`106.2-01..12-SUMMARY.md`);
   both proof runs valid on Sheldon (headless `2026-11-27T2214Z_terpineol_190v`, team
   `2026-11-27T2225Z_terpineol-team_6dwm`, runs under `/mnt/raid_drive/chris/ailsa-runs/`); owner
   judged the team run at the checkpoint (valid; duplicate agent entries fixed in `f36a2ae`; tool
   events without agent id + team without TeamCreate handed to Phase 107 as todo
   `todos/pending/2026-11-28-team-run-recording-gap.md`). Code review `106.2-REVIEW.md` → all
   15 in-scope findings fixed (`106.2-REVIEW-FIX.md`); post-fix gate and one benchmark-runner run
   (`106.2-POSTFIX-CHECK.md`); `106.2-VERIFICATION.md` status human_needed (3/3 criteria).
   **Accepted 2026-11-28** (user followed all recommendations): all 9 items of `106.2-HUMAN-UAT.md`;
   the recommended slash-started session passed (`106.2-SLASH-CHECK.md`: the skill created the record
   itself, closed after finalize, verify clean). **Next:** `/gsd-discuss-phase 107` (the team-route
   todo `todos/pending/2026-11-28-team-run-recording-gap.md` belongs there). Still open from before:
   the June todo naming a benchmark answer (item 0 below) and the two laptop commands.

   - Sheldon checkouts (`/mnt/raid_drive/chris/lucy-ng`, area `/mnt/raid_drive/chris/ailsa-106.1/repo`)
     at `7d24938` (code identical to HEAD; later commits are docs only).

   - Fixed on the way: `core.hooksPath` pointed at the laptop's path (`/Users/steinbeck/...`), so the
     pre-commit hook never ran on vitus; unset 2026-11-28 (default `.git/hooks` works on both).

   - Small open items: runner finds the formula file only as lower-case `molecular-formula.txt`;
     `CLAUDE_CONFIG_DIR` not honoured by transcript copy and
     `ailsa skill install` (launcher refuses the frontier skill when it is set).

**Resume here (2026-11-27, after Phase 106):**

0. **Phase 106 COMPLETE and pushed (`e3c2f7a`).** Next: `/gsd-discuss-phase 106.2` (frontier skill
   writes the run record, team + headless proof, old web view removed). Details of 106 in item 00.2
   below and in `phases/106-freeze-rename-and-restructure-the-skill/` (VERIFICATION, HUMAN-UAT,
   REVIEW-FIX). Nothing running (Sheldon idle from our side; acceptance results in
   `/mnt/raid_drive/chris/case-uat-results-106/`).

   - **Laptop, still to do there (not reachable from vitus):**
     `~/Dropbox/develop/lucy-ng/.venv/bin/ailsa skill install ailsa --target claude --link` and
     `cd ~/Dropbox/Documents/Projects/Claude-Code\ Session-Manager && ./claude-md-verteilen.sh`.

   - **Open decision for the user:** the June todo
     `todos/pending/2026-06-25-case4-azulene-regiochemistry-enumeration-gap.md` names, in its title and
     text, a compound that is the answer of two benchmark datasets (both already counted non-blind).
     That breaks the rule "no compound identities in tracked files". Scrubbing it (generic title, keep
     the task) makes the current tree clean; git history keeps the name anyway. Leaving it costs
     nothing but keeps the breach visible. Recommendation: scrub it in the next working session.

   - **Traps from the 106 run:** (1) an `rm` attempted by a subagent raised a permission prompt that
     stalled the unattended run for 12 h; every subagent prompt now forbids rm/rmdir/git clean.
     (2) `prompt_answer_scan.py` exits 0 even with hits — read its output before any push, never
     chain `&& git push` after it. (3) GSD execute defaults to worktrees: `workflow.use_worktrees` is
     now `false` in `.planning/config.json`; `workflow.test_command` = quick skill tests (full suite only
     on Sheldon). (4) GSD state/roadmap mutators were not used; tracking edited by hand.
     (5) Sheldon's Claude Code pin is `~/opt/claude-2.1.332/claude` (updater deletes old versions).
     (6) The pre-commit hook (`scripts/git-hooks/pre-commit`) runs ~8 s on skill-touching commits.

**Earlier (2026-11-25):**

00. **Next steps (agreed with the user 2026-11-25; all open questions answered with my recommendations):**
    1. **DONE 2026-11-25 except the last sentence:** variant built in `prototype/terpineol/` (README
       there), published as a private Artifact (link in the auto-memory), session transcript copied to
       `…/ailsa-example-terpineol/transcript-2026-11-24/`. **The paper-prototype sessions are
       dropped (user decision 2026-11-26: skip them, continue with the skill).** Original plan: **Shareable prototype variant — outside GSD** (spec release P; artefacts stay in the local,
       git-excluded `.planning/research/webview-redesign/prototype/`). Run `build_data.py` (README in
       that folder: run dir → `data.json`, then `build.py`) on the public Opus example run copied to
       `~/Dropbox/develop/data/nmrdata/ailsa-example-terpineol/terpineol-run-2026-11-24/` (legacy
       files: `analysis/CASE-PROGRESS.md`, `final_results.md`, `timing.json(l)`, iterations, peaks;
       spectra = the Bruker folders `1`–`7` next to `analysis/`). Adapt the script where the new data
       differ; build a separate output (e.g. `prototype/terpineol/`) so the private C20H32O2 page stays
       untouched; the Team section's messages come from the Sheldon session's transcript (tmux
       `ailsa-terpineol`, still open, idle). Publish it as a private Artifact (allowed: public data and
       molecule; credit BMRB bmse000667 and carry the data-use notice). Then prepare the paper-prototype
       sessions with two or three chemists and one NMR facility person.

    2. **Phase 106 context gathered 2026-11-26** (`phases/106-freeze-rename-and-restructure-the-skill/106-CONTEXT.md`,
       all recommendations accepted: model reported not compared; rationale instead of capitals; no
       named compounds in examples; team flow only reordered; skill moves into the package with
       `ailsa skill install ailsa` (link mode on our machines); one blind run plus a rule inventory;
       watchdog on vitus in a herdr pane instead of the LaunchAgent; main Sheldon checkout updated
       after the restructuring; acceptance run on Opus 5.5). **Planned 2026-11-27:** 15 plans in 15
       waves (strict chain), research + pattern map + validation strategy, checker passed on iteration 2.
       User away, asked for the whole phase without questions: executed 2026-11-27.
       **PHASE 106 COMPLETE 2026-11-27** (user accepted all 8 items, following every recommendation;
       commits pushed `52e5ab3..1ea7253`, tag `frontier-skill-pre-106` local only; skill-check
       pre-commit hook `scripts/git-hooks/pre-commit` linked in `.git/hooks`; global CLAUDE.md
       examples now `/ailsa:*` on template, vitus, caffeine). Laptop still to do there:
       `~/Dropbox/develop/lucy-ng/.venv/bin/ailsa skill install ailsa --target claude --link` and
       `./claude-md-verteilen.sh`. **Next: `/gsd-discuss-phase 106.2`** (frontier skill writes the
       run record, team + headless proof, old web view removed). History of the run: all 15 plans,
       verification 6/6 criteria and 7/7 requirements (`106-VERIFICATION.md`). Blind acceptance run:
       CASE146 via `/ailsa:case`, Opus 5.5, Claude Code 2.1.332, schema-3 DB, rank 1 in 1418 s.
       Code review found 3 blockers + 12 warnings, all fixed (`106-REVIEW-FIX.md`, 447 quick tests);
       full suite on Sheldon equal to the 106.1 baseline (at f56327a, before the fixes). Skill now in
       `src/ailsa/skills/ailsa/`, installed by link on vitus and the main Sheldon checkout (fast-forwarded
       to 9a97aa8 by bundle); pinned binary copied to `~/opt/claude-2.1.332/claude` on Sheldon.
       **Open for the user (8 items in `106-HUMAN-UAT.md`):** acceptance verdicts; push (public repo,
       ~60 local commits, tag `frontier-skill-pre-106` stays local); laptop install command; global
       CLAUDE.md examples. Then `/gsd-execute-phase 106` closes it via phase.complete — but edit
       STATE/ROADMAP by hand (GSD tools mangle them). Next phase after acceptance: 106.2.
       Original step: `/gsd-discuss-phase 106` (freeze, rename and restructure the skill), then
       `/gsd-plan-phase 106 --chain`. Prior research (local, uncommitted):
       `.planning/research/skill-rebuild/ailsa-skill-rebuild-plan.md` and
       `ailsa-skills-best-practices-review.md` (12 Oct). The paper-skill tags already exist
       (`docs/SKILLS.md`). Afterwards 106.2 (frontier skill writes the record, team + headless proof,
       old web view removed). Four older decisions from the rebuild plan (paper timing, ablation arms,
       figshare re-upload, fragment DB) belong to Phases 108/110 — serve them fully there.

    - **Pushed 2026-11-25** (user: "alles Pushen"), including the faulon-bridge fix: `lsd2sml.py` now
      drops grouped correlations with a warning instead of splitting them into mandatory peaks.
      Known limit left as is: it reads proton shifts only in the comment form `(H 5.375)`.

    - **Nothing running.** On Sheldon only the idle tmux session `ailsa-terpineol` (Opus example run,
      finished); its old web-view server and a runaway `cat` from an earlier loop test were killed
      2026-11-24.

000. **Web interface, 2026-11-23/24.**
    - **Done and pushed:**
      - all 22 owner decisions (summary in "Open decisions (b)" below; details in SPEC §13);
      - spec draft 2.3 (PDF in `background/`, private Artifact link in the auto-memory);
      - `PRODUCT.md`, `DESIGN.md` and `.impeccable/` (`6768d85`); last push `5ed443a`.
    - **Clickable prototype (local only, it embeds an unpublished run):** in
      `.planning/research/webview-redesign/prototype/` (README there). It has the chemist and expert
      views, zoomable spectra, a replay of the run, a Team section with every agent message, and the
      data-use notice.

    - **Phase 106.1 "Run record core" inserted (2026-11-24):** this is release R0a of the spec, and the
      roadmap entry carries its goal and success criteria.

      - **Context gathered 2026-11-24** (`phases/106.1-run-record-core/106.1-CONTEXT.md`, commit
        `92c45e2`).

      - Split: 106.1 covers the package, the hooks and the lean skill, and starts now without waiting
        for the rename. The new **Phase 106.2** wires the renamed frontier skill, proves team and
        headless runs, and removes the old web view.

      - Further decisions: workspace `~/ailsa-runs`, settable by an env variable or config (Sheldon:
        RAID); blind start refused if an earlier run on the same dataset exists; launcher
        `ailsa run start` plus a first skill step; warnings instead of aborts on bookkeeping gaps;
        an agent working corner; a note command for prose. Acceptance: one lean α-terpineol run with
        a small Claude model on Sheldon.

      - **COMPLETE and verified 2026-11-24** (20 plans, `106.1-VERIFICATION.md` passed 5/5, all 29
        REC requirements). New: `src/ailsa/record/`, `ailsa run init|note|status|verify|render|index|
        finalize|close|start|hooks`, `ailsa spectra export`, `ailsa peaks decide`, `ailsa model import`,
        `ailsa lsd run --host`, lean skill 0.3.0, `docs/RUN-RECORD.md`. Code review: 7 critical + 16
        warnings, all fixed with tests. Full suite on Sheldon: 1953 passed, the 5 failures identical at
        baseline (webview extra missing). Acceptance (owner approved): haiku lean run on α-terpineol,
        clean record, rank 1 correct (2 of 3 runs). Separate Sheldon area `/mnt/raid_drive/chris/ailsa-106.1/`
        (own venv incl. pinned hosegen), runs in `/mnt/raid_drive/chris/ailsa-runs`.

      - `host_alias` set 2026-11-25 in `~/.config/ailsa/config.json` on vitus (`vitus`) and Sheldon
        (`sheldon`, plus `workspace` = `/mnt/raid_drive/chris/ailsa-runs`). Open: todo for the 2D picker
        crash on empty spectra.

      - **Next: Phase 106 (skill rename), then 106.2 (frontier skill writes the record).**
    - **Public example run (D18: α-terpineol, BMRB bmse000667): DONE 2026-11-24, solved de novo** in
      58 min (3 iterations, 336 → 20 → 1 solution, 13C MAE 0.68 ppm). Copy on vitus:
      `~/Dropbox/develop/data/nmrdata/ailsa-example-terpineol/terpineol-run-2026-11-24/`; the tmux
      session on Sheldon is left open (its transcript feeds the prototype's Team section).

      - Interactive session on Sheldon (tmux `ailsa-terpineol`, launcher
        `/mnt/raid_drive/chris/ailsa-example/launch-terpineol.sh`), de novo, Opus 5.5 xhigh, legacy
        files only (no run record: it used the old frontier skill).

    - **Dataset:**
      - BMRB holds only FIDs. They were processed with nmrglue by `process_fid.py`, now in the repo at
        `scripts/example-terpineol/` with `download_bmrb.py` and the BMRB credit (citation checked
        2026-11-24 against doi 10.1093/nar/gkac1050).

      - The valid output is `~/Dropbox/develop/data/nmrdata/ailsa-example-terpineol/run-data-v3`;
        `run-data` and `run-data-v2` are discarded attempts.

      - Referencing: 1H on TMS, 13C on acetone-d6. The HSQC is in magnitude mode, because the edited
        phase could not be phased reliably with 128 increments; the title says so, and multiplicities
        come from DEPT.

      - BMRB names no formal licence, only asks to be acknowledged: raw data stay out of the repo.
    - **Traps:**
      - nmrglue and TopSpin reference via `SF` (SR folded in), not `OFFSET`.
      - Never copy text fields from template `procs` files: they leaked "CDCl3", "HMBC" and
        "[REDACTED]" into the new data.

      - Sheldon's venv is built with uv (`uv pip install --python .venv/bin/python -e .`), not pip.
      - Claude Code on Sheldon needed `/login`; the login URL was read with `tmux capture-pane` and
        handed over as a file. Opus 5.5 needs Claude Code ≥ 2.1.280, and a session restart activates
        an update.

      - Headless Chrome clamps windows below about 500 px. For phone widths use
        `impeccable shot "file://…#route" --viewport 390x844`.

      - GSD state tools (`state.record-session`, `state.planned-phase`, `phase.insert`) mangle this
        file (blank lines inside nested lists, wrong status/next phase) and put inserted roadmap
        entries in the wrong place: check `git diff` after each, revert and edit by hand.

      - Run GSD executors sequentially on the main checkout, not in worktrees: the venv's editable
        install points at the main `src/`, and `python -I` subprocesses ignore `PYTHONPATH`.

      - `tests/record` alone now takes ~70 s on vitus: run subsets locally, the whole suite on Sheldon
        (separate area `/mnt/raid_drive/chris/ailsa-106.1/`, never the main Sheldon checkout).

      - Fresh venvs lack hosegen (prediction/ranking fail, the lean skill's pre-check stops the run):
        `uv pip install --no-deps git+https://github.com/Ratsemaat/HOSE_code_generator.git@e4ae6c9a103e29e49d678d3bd7d73190274e11ee`.

      - The old web view runs as `ailsa webview _run`, not `webview serve` — search for both.
      - Run the code review before declaring a GSD phase done: in 106.1 it found 7 critical defects
        after all plans and the acceptance had passed.

**Earlier (2026-11-23):**

0000. **Since 2026-11-19 (details in the private notes; identities never in this file).**
    - **Qwen test concluded (2026-11-22, user decision), commit `cfe4c94` pushed.** Lean skill 0.2.1 on
      CASE1-3, 6 h each: 0/3. The earlier "stops" were replies cut at OpenCode's 16k output cap; fixed in
      the Sheldon harness (`~/llm/run_lite.sh` auto-"Continue.", `batch.sh` `LLM_OUTPUT`). Both Qwen
      containers on Sheldon are stopped. Kuhn informed (mail sent by Christoph 2026-11-22): the paper
      reports the negative open-weight result.

    - **Paper audit answers written** to `~/Dropbox/develop/ailsa-paper/.planning/`:
      `answers-from-lucy-ng-2026-11-22.md` (blindness audit, toolkit defects, LSD facts, Qwen,
      availability) and `answers-from-lucy-ng-2026-11-22-logcheck.md` (31 runs of 30 exposed datasets).
      Key results: two more title-field identity leaks (CASE104, CASE219; count nine non-blind);
      conservative Opus-5 rank 1 166/242 = 68.6 %; CASE119 run swept the reference DB mid-run
      (dereplication, flagged by its own coordinator); CASE121 reported a hand-built structure; the
      transcript archive covers 169 runs = 163 datasets; in every benchmark toolkit state `pick hsqc`
      omitted negative CH2 cross-peaks and `lsd run` turned "no solution" into a false ring-filter error.

    - **C20H32O2 (Schlörer) is now solved and confirmed:** Nils confirmed on 2026-11-23 that structure A
      of the JCAMP run (`<data>/active-lucy-ng-testprojects/C20H32O2-jcamp/`) is his structure. The
      July hypothesis compiled into `src/ailsa/nus/qc.py` (`KNOWN_QUATERNARY_SHIFTS`,
      `PROTONATED_REFERENCE`, `GUIDE_S10_C13`) is wrong in five places (PROV-01). Reply draft to Nils in
      uni-jena Drafts.

    - **External blind test (Jablonka group, SECS):** set 1 (10 small molecules), 1H round 7/10 right
      skeleton at rank 1; 13C round sent 2026-11-19, no reply yet. Set 2 (10 larger, 17-22 heavy atoms)
      ready in `~/Dropbox/Public/AILSA-Blindtest-NMR-2/`, not sent. Keys only on the MBP2019
      (`~/case-eval/share-secs/`).

    - **Figshare DB version 4 prepared, not uploaded:** zip + text in `~/Dropbox/AILSA-figshare-v4/`
      (schema-7 DB; the public file is the 2026-01-17 version without detection statistics). After the
      upload, `DATABASE_URL`/`DATABASE_SIZE_MB` in `src/ailsa/cli/database.py` must point to the new file.

    - **Hygiene on Sheldon:** the NUTMEG answer tables (`~/nutmeg-validation-private/selection/`) were
      deleted with the user's OK (copies on the Mac); the faulon-ng clone there is gone.

    - **PROV-01 resolved (`6e32c5a`, user decision 2026-11-23: remove):** no compound-specific data
      left in `nus/qc.py`/`postprocess.py`; without DEPT, `quaternary_exclusion` and `hsqc_coverage`
      are "not checkable" (verdict capped at PARTIAL); `ppm_calibration` uses the dataset's own 13C
      list with an offset scan. Side effect: on the real C20 JCAMP data the unusable automatic HSQC
      picks now verdict PARTIAL instead of being quarantined (that quarantine was an accident of the
      wrong list). **User decision 2026-11-23: no hard-coded plausibility check** -- recognising an
      absurd peak list is the agents' job (the C20 run's chemist did it unprompted). Details in
      `todos/completed/2026-07-31-prov-01-*.md`. Also `de3f871`: CLI tests run on click 8.2+ (24
      JCAMP tests had been failing with a `mix_stderr` TypeError).

    - **Open decisions:**
      (b) ~~Web view stale-state fix~~ superseded 2026-11-23: the user decided to rebuild the web
      interface from scratch. Six analyst reports + an independent review + SPEC draft 2.2 in
      `.planning/research/webview-redesign/` (local only: report 06 holds host and account details);
      PDF `background/AILSA-Web-Interface-Specification-Draft2.2.pdf` (gitignored). Core finding: a
      CLI-written run record (manifest, event log, declared result) must come first (R0a/R0b, with the
      skill rebuild). All 22 owner decisions answered 2026-11-24 (SPEC §13, "Owner answers"):
      local only, single user, read-only; structured run record strict for the final result;
      separate run workspace. Spec draft 2.3 (2026-11-24) folds them in, plus replay, the chemist
      view while working and the Team section (TL-13 to TL-15) and a plain line per event (REC-34);
      PDF `background/AILSA-Web-Interface-Specification-Draft2.3.pdf`. Example molecule chosen (D18):
      α-terpineol from BMRB bmse000667, outside every benchmark, development, blind and teaching
      set; licence to confirm before it enters the repo. Notifications (D20): Claude-app push needs
      Remote Control, so headless runs use ntfy. Data licences (D22): not checked by AILSA; the
      interface's documentation, help and data-path line carry a data-use notice (HELP-06).
      Clickable prototype (same folder, `prototype/index.html`, local only because it embeds an
      unpublished run): chemist and expert views, zoomable spectra, a replay of the run and a Team
      section with every agent message. Design record committed: `PRODUCT.md`, `DESIGN.md`,
      `.impeccable/`. Prototype lesson for R0a: a live view needs typed events (sender, receiver,
      kind, time, one plain-language line); the progress log sufficed once, but it is prose and left
      a 68-minute gap unrecorded.
      (c) Figshare upload is Christoph's browser step; then the code URL update needs a push (public repo:
      ask).

    - **Traps that cost time:** zsh does not split `$var` in `for` loops (use bash or arrays); `pkill -f`
      can match the calling ssh shell; `grep -r` over the binary NMR data runs >20 min on the MBP2019
      (scan text files in Python instead); `LSD` without arguments waits on stdin; archived transcripts
      sit in `/tmp/blindcase-*` folders, attribute them by CASE paths, not by working directory.

**Resume here (2026-11-19):**

00. **Lean skill 0.2 and atom-by-atom ranking — pushed (`958527e`, `188b2d2`, `9377d45`).**
    - **User decision 2026-11-19:** the lean skill must give the small model exactly the frontier
      skill's tools and leave the agentic work to it (the model writes the LSD files). Scripts
      that decide are out. Rules in `docs/SKILLS.md` (rule 1: same instruments, the agent decides;
      lean text derived from the frontier skill; a test enforces lean ⊆ frontier commands).

    - **Why:** v0.1 (`ailsa case` pipeline) with Qwen3.8-27B on 40 blind benchmark datasets found 2,
      exactly the 2 the commands found without any model (hard 20: 0/20; easy 20, all solved by the
      full skill: 2/20). The scripts' atom table set the limit.

    - **0.2:** `src/ailsa/skills/ailsa-lite/SKILL.md` + `references/` (nmr-analysis, lsd-input,
      checks-and-diagnosis, ranking), about 19 000 Qwen tokens, condensed from the frontier agents.

    - **Tool fixes (both skills):** `pick hsqc` lists the negative CH2 cross-peaks of an edited
      HSQC; `lsd run` reports LSD's own error line and "no structure fits" instead of a false
      ring-filter message. **New:** `lsd rank --assigned compound.lsd` compares each carbon with the
      measured shift of the same LSD atom (SHIX or the first number in the MULT comment); warns
      without `DUPL 1`. On a blind dev dataset it put the right structure at rank 1 where the
      nearest-line ranking had it at 3. Both skills now rank this way, write `DUPL 1` + `MAXS 20000`
      and put the shift first in carbon MULT comments; the devil's advocate checks both.

    - **Tests:** 1444 passed; the 27 known old failures remain (JCAMP 24, dereplicate SD 1, click
      `mix_stderr` 2).

    - **Done 2026-11-19 (`6a80d9e`):** the frontier-skill LSD bugs found while condensing are
      fixed, each tested against LSD 3.4.9 on butanone/pyrrole first: one FEXP line (error 402),
      one HSQC per atom (234), pyrrole `N 3 1` (390), PROP exact, `j_coupling` = path + 1,
      `DEFF NOT` rejected (150) and no longer accepted as legacy, list names L1-L20 (114),
      grouped HMBC carbon side only (116), HSQC/HMBC order only a convention. The devil's
      advocate had two contradictory fragment rules (DEFF/FEXP before MULT vs ring block after
      the correlations) and fragment greps that also matched F1/F2; both fixed. Lean skill 0.2.1.

    - **Qwen test CONCLUDED 2026-11-22 (user decision):** lean skill 0.2.1 on three simple dev cases
      (CASE1-3), 6 h each, own GPU, 128k context, reply limit raised to 32k (the earlier "stops" were
      replies cut at OpenCode's 16k output cap) and an automatic "Continue." resume: 0/3. Failure
      analysis in the private notes. Verdict sent to the partner lab: the AILSA paper reports that a
      locally installable open-weight model was tested and did not perform. Qwen servers on Sheldon
      stopped. The rerun on the 40 blind datasets below is dropped.

    - **Dropped:** (2) Qwen rerun of 0.2 on the 40
      blind datasets (setup on Sheldon `~/llm/`, private prep/grading in `~/case-eval/qwen-blind/` on
      the MBP2019): first copy the schema-7 DB to Sheldon (its DB is schema 3, `detect neighbours`
      fails), raise the time limit well above 2 h or disable Qwen's thinking mode (probe: about
      2 min per step, still in step 1 after 1 h, context compaction near 46k).

    - **Benchmark blindness (for the paper):** the dataset sanitisation left name fragments inside
      words in 76/258 datasets, compound names in file names (5), authors' spin simulations (10), an
      earlier CASE result inside one dataset, and never touched the `##$TI` title field (filled in
      195). Details in the private audit notes; the Qwen copies were re-sanitised.

**Resume here (2026-10-31):**

000. **Lean skill first (user decision 2026-10-31).** Order now: (1) a lean skill for small
    open-weight models so the partner lab can work, (2) the frontier skill rebuilt to best
    practices but tuned for Anthropic's top models, (3) the measured skill archived as the paper
    skill. Maintenance rules for the two skills: `docs/SKILLS.md` (share code, not prose; the CLI
    is the contract; a skill ships with its CLI).

    - **Paper skill frozen:** annotated tags `paper-skill-v1` (`f9aa7b3`) and `paper-skill-v2`
      (`6d2d126`), pushed with Phase 105.1 on 2026-11-08. The skill files on master are
      byte-identical to v2.

    - **Built (Phase 105.1, v0.1):** `src/ailsa/case/` + `ailsa case scan/setup/check/edit/show/
      solve/rank/report`; skill `src/ailsa/skills/ailsa-lite/` (SKILL.md about 1 000 tokens plus a
      fixing guide); `ailsa skill list/install`; guide `docs/AILSA-LITE.md`; 38 new tests.

    - **Key mechanisms:** solvent multiplets detected from the data (labels are sometimes wrong,
      referencing offsets up to 1.4 ppm); HSQC cross-peaks from local maxima, clustered per proton
      multiplet; DEPT/edited-HSQC signs calibrated against sp2 CH; CH/CH2/CH3 chosen jointly with
      symmetry copies and HSQC-only carbons by the formula's hydrogen count; HMBC filtered per
      proton column against t1 noise; LSD runs escalate ELIM to the first level with structures
      plus one more; ranking compares predicted and observed 13C atom by atom (LSD keeps the atom
      numbering), which is much sharper than nearest-line matching.

    - **Measured on the development datasets (no model):** truth at rank 1 for 4 of 9 (MAE
      margins 0.5-4.5 ppm). Misses: a 13C spectrum with only the solvent in it, a dispersive APT
      as the only carbon spectrum, the count of sp2 heteroatoms (needs variants), too few HMBC
      peaks surviving the filters, and one dataset not yet diagnosed. **With a small Claude model following the skill: 2 of 2 right**,
      8 turns, under a minute and about one cent each.

    - **Later the same day (commits up to `5706905`):** sp2-heteroatom variants run by solve;
      LSD with DUPL 1 (every atom assignment, needed for atom-by-atom ranking) and MAXS 20000;
      prominence filter for 13C lines on broad humps; counts chosen by a dynamic programme over
      (carbons, hydrogens); HMBC peaks with a second proton within 0.05 ppm or below 5 % of their
      column's strongest peak are not used; a time budget for solve; raw FID/SER processed when no
      processed spectrum exists (a third of the benchmark has HSQC or HMBC only raw); 2D carbon
      tolerances from the measured F1 increments; non-numeric experiment folders shown as aliases
      (folder names can name the compound).

    - **Commands alone on the first 60 blind benchmark datasets** (private evaluation scripts and
      results outside the repo, path in the auto-memory): truth at rank 1 for 3 of 58 before the
      HMBC fix; the diagnosis against the truth shows the atom table is the main gap (wrong
      multiplicities, hybridisation or heteroatom hydrogens in most failures), then HMBC
      correlations the truth violates (18 % before, 13 % after the fix). Real data are much harder
      than the development set. A rerun with all fixes was still running at the end of the session.

    - **Next:** the atom table on real data (multiplicity from 1H integrals, HSQC-only and noise
      lines, heteroatom hydrogens), then a small-model run on benchmark data to see what the model's
      edits recover; then the partner lab and a Qwen run.

**Earlier resume notes (2026-10-29):**

00. **13C prediction without the current COCONUT shifts (2026-10-18..29).** Full record with every
    number, script and file in the private status file outside the repo (path in the auto-memory).

    - The user rejected the CSP5 replacement plan (2026-10-18); the worst-carbon threshold question
      (item 1d) is therefore moot.

    - NMRexp (Sci. Data 2025) covers only 0.9 % of COCONUT with a 13C spectrum, almost all small
      molecules, so it cannot replace the COCONUT shifts.

    - Assigning NMRexp spectra with NMRNet++ (arXiv 2601.18524; code MIT, weights CC BY 4.0) and
      discarding uncertain ones keeps 10 % of the spectra. A cross-check against NMRShiftDB2
      assignments the model never saw gives 99.5 % of carbons within 0.5 ppm, but almost only for
      molecules up to 15 heavy atoms.

    - A measured-only HOSE table barely improves with them (3.49 -> 3.43 ppm on the strict referee),
      so that route is closed.

    - NMRNet++ was run over all COCONUT (883,072 molecules). It agrees with the current shifts as
      closely as CSP5 does (MAE 1.77 ppm) and is on par with them against measured natural-product
      spectra.

    - **It is, however, geometry-dependent.** With the 3D recipe in its own code (RDKit ETKDG + MMFF)
      the prenyl =CH carbon is predicted around 25 ppm instead of ~122 ppm in 99 % of COCONUT cases
      (about 40,000 carbons in 3.9 % of the molecules). With the authors' stored training-set geometry
      (undocumented generator) it is correct, so evaluations on their stored test data flatter it.

    - The user (2026-10-29): 13C prediction needs no 3D coordinates; NMRNet++ asks for them only
      because it also predicts 1H.

    - **Next:** measure a graph-based (2D) 13C model, then the benchmark re-ranking test, i.e. HOSE
      tables built from each candidate source and the truth's own entries left out.

    - Answers to the paper session's host-side questions were delivered in its private planning
      folder.

**Earlier resume notes (2026-10-15):**

0. **Work location (2026-10-15).** By the user's new rule, long jobs and long-running sessions no
   longer run on the laptop. This project's working sessions continue on an always-on workstation
   (Intel Mac, same Dropbox paths; project-local Python environments outside Dropbox, LSD binary
   shared via Dropbox, reference DB present). Host details, environments, test baseline and the open
   questions are in the private handover outside the repo (path in the auto-memory). Never work on
   this Dropbox-synced checkout from two machines at once. Open with the user: (a) the ppm
   threshold for the worst-carbon list (item 1d), (b) approval to push the local commits (public repo).
   Setting up the workstation exposed a DB-lookup defect, fixed in `cd2c42d`: outside the repo the
   finder fell back to Spotlight and took the first `mdfind -name` hit, which there was the download
   archive `lucy-ng-derep.db.zip`; it now takes exact-name hits only (regression test added). Full
   suite on the workstation after the fix: 1492 passed, 27 failed, 19 skipped (the slow full-COCONUT
   import test deselected); all 27 failures are the known `CliRunner(mix_stderr=…)` test issue.

1. **Phase 105 complete and verified 2026-10-14** (`105-VERIFICATION.md`: deck PDF page 6 fixed in re-verification; 105-09 gate green; it fixed TOC anchors, the PyPI
   deferral record (now "after Phase 111") and the false "every subcommand supports --format json"
   claim; two CLI code items in the phase's deferred-items.md). 105-07: the figshare record is
   published as version 3 under the AILSA name (2026-10-14, user edit in the browser). **GitHub repo
   renamed 2026-10-14** `steinbeck/lucy-ng` → `steinbeck/ailsa` (pulled forward from Phase 111 so the
   figshare text and README links resolve; old URLs redirect, local `origin` updated; compute-host
   checkout, local folder and auto-memory still move in Phase 111; never reuse the name `lucy-ng`
   on GitHub, that would break the redirect). Decision **D-17** (2026-10-14, 105-CONTEXT.md, amended
   the same day): every text that describes the reference DB carries "COCONUT 13C shifts: from
   J.-M. Nuzillard, Zenodo, doi:10.5281/zenodo.6561449, CC BY 4.0" and says the COCONUT shifts are
   predicted, the NMRShiftDB shifts experimental — the wording the user published on figshare, without
   the prediction software's name. User approved the push after verification (2026-10-14). Gate scripts: `105-check-outside-face.sh`, `105-check-cli-examples.py`.
   Fixed phrases the gate greps (D-13a): "specialists that coordinate with each other", "direct
   review loop", "ask the NMR chemist", "restricted configuration", "without the agent team",
   "without statistical detection", "do not form a team", "current schema".

1c. **Full CSP5 run over COCONUT — DONE 2026-10-14 (user request).** All 895,120 structures of the
   COCONUT SD file behind the reference DB (same structures and atom order, structures only), CSP5 0.2.19
   default single conformer. Started on the compute node, moved to the university HPC cluster (SLURM array,
   768 tasks, ~50 min); count check passed. Result: 886,164 molecules (99.0 %) with 23.76 M carbon shifts;
   8,956 failed (7,141 3D-embedding timeouts, 1,492 embedding failures, 321 dropped by CSP5, 2 unreadable).
   Controls: same accuracy against experiment on 400 NMRShiftDB2 molecules as the Mac run (1.799 vs
   1.797 ppm); compute node and cluster agree to 0.01 ppm on 98.6 % of carbons. Agreement with the current
   COCONUT shifts over 884,485 molecules / 23.69 M carbons: MAE 1.78 ppm, median 1.05, 70 % within 2 ppm,
   0.8 % beyond 10 ppm; worst for CH (2.47) and olefinic sp2 (2.35), best aromatic (1.46) and C=O (1.49);
   grows with size (>= 61 heavy atoms 2.14). Files and scripts outside the repo (path in the auto-memory).
   Next: discuss the CSP5-based reference DB with the user (ROADMAP open decision 5).

1d. **Worst-carbon comparison — DONE 2026-10-15 (user request: which molecules have at least one
   carbon where CSP5 differs from the current COCONUT shifts by more than a threshold still to be
   set).** Per molecule: largest |difference|, its atom and carbon class, the same after comparing
   sorted shift lists (no assignment), counts above 3/5/10 ppm, stereo descriptors. Control: same
   884,485 molecules, 23,694,925 carbons and MAE 1.776 as item 1c. Molecules with >= 1 carbon beyond
   the threshold: 3 ppm 88.6 %, 5 ppm 62.1 % (549,396), 8 ppm 24.7 %, 10 ppm 12.9 % (113,768),
   15 ppm 4.0 %, 20 ppm 2.0 %; strongly size-dependent (10 ppm: 7 % up to 15 heavy atoms, 35 % from
   61); at 10 ppm two thirds have exactly one such carbon, and for 62 % the gap falls to <= 10 ppm when
   the shift lists are compared without assignment. Unspecified stereo has little effect. Check
   against experiment (NMRShiftDB2 molecules whose measured values the current shifts reproduce for
   < 10 % of carbons to 0.05 ppm, 850 molecules): current shifts 1.77 ppm, CSP5 1.92 ppm; where the
   two differ by > 5 ppm the current value is closer to experiment in 61 % (CSP5 off by > 5 ppm in
   48 %, the current value in 35 %). Normal per-carbon error against experiment: p95 about 5-7 ppm,
   p99 about 10-12 ppm for both. Recommended to the user: 10 ppm (beyond both methods' normal
   scatter; 5 ppm flags the majority). **Threshold not yet decided.** Proposed next step: draw 50
   molecules from the chosen list and classify the causes (assignment swap, 3D structure, chemistry
   CSP5 cannot handle, error in the current data). Files outside the repo (path in the auto-memory).

1a. **Reference-DB provenance (2026-10-13/14).** The COCONUT shifts (23.7 M of 24.1 M) and 100 % of
   `hose_stats` are predicted shifts from Nuzillard's public CC BY 4.0 Zenodo dataset (first record
   byte-identical); D-17 adds the credit. A reference DB built from free CSP5 predictions was
   evaluated in quick task 261013-knr; its scripts, report and verified correction are kept outside
   the repo in the private CSP5 data folder (path in the auto-memory). Next: discuss with the user
   whether a CSP5-based DB becomes a phase (full CSP5 run over COCONUT on the compute server, HOSE
   tables from the current and the CSP5 shifts compared leave-molecule-out, ranking test).

1b. **Open-weight comparison (partner lab), state 2026-10-14:** partner runs Qwen3.8-27B (Q4_K_M)
   locally with OpenCode working on simple tasks. User's decision (2026-10-12): rewrite the
   skill to best practices first (Phase 106), then derive a lean variant for the open-weight model;
   no work with the current skills there. Partner waits; next step is ours, no date promised. The
   partner pointed to NMR-Solver (Nat. Commun. 2026, doi:10.1038/s41467-026-71315-0; spectral
   matching + fragment optimisation, NMRNet shift prediction) as a different, workflow-style
   approach — related work for the paper.

2. Then Phase 106: freeze the two measured skill states (tags on `f9aa7b3` and `6d2d126`),
   rename, and restructure to Anthropic's best practices (content-preserving), with a skill-lint
   check. The user insisted this comes first, before any content change.

3. Four user decisions are open (ROADMAP.md v11.0): paper timing, ablation arms, figshare
   re-upload, fragment DB.

4. The repo is public: ask before pushing.
5. Not yet done: tell the ailsa-paper session about the method framing (team = design; the
   benchmark ran restricted). Offered to the user, not answered.

Sources: `~/Downloads/AILSA-Skills-Best-Practices-Pruefbericht.pdf` (review) and
`~/Downloads/AILSA-Skills-Ueberarbeitungsplan.pdf` (plan). Findings behind them:

- headless runs formed no team;
- the compute host's DB is schema v3, so detection never worked there;
- the fragment DB was never present;
- seven datasets are non-blind (CASE119/120/121, 86/87/93, 133);
- the candidate sets of all 66 unsolved runs are in the ailsa-paper repository.

Counting scripts: `ailsa-paper/scripts/{cost,blindness,toolstatus}/`.

## Milestone v11.0 Phases (extended 2026-10-12: AILSA Rename and Skill Rebuild)

| Phase | Goal | Requirements | Depends on |
|-------|------|--------------|------------|
| 104. Package and CLI | PyPI package `ailsa`, module `ailsa`, CLI `ailsa` with deprecated `lucy` alias | PKG-01..05 | — |
| 105. Documentation and outside face | README/docs/CLAUDE.md/figshare/deck under the new name; method per D-13a (designed team, benchmark = restricted configuration) | DOC-01..04 | 104 |
| 106. Freeze, rename and restructure the skill | tag the two measured skill states; `/ailsa:*` + `ailsa-*`; best-practices form; skill-lint | FREEZE-01, SKILL-01..06 | 105 |
| 107. Evaluation bench and team-mode spike | ~25-dataset sample, mechanics report, Mac/host parity, route for unattended team runs | EVAL-01..03, TEAM-01 | 106 |
| 108. Foundation | full DB on host, `hhb` defect, fragment DB, prerequisite checks, DA checks + sanitiser as scripts | FOUND-01..06 | 106 (parallel to 107) |
| 109. Rework the CASE workflow | team coordination per 107, tools per 108, evidence-backed rules | FLOW-01..03 | 107, 108 |
| 110. Comparison run | new vs old on the sample (+ ablations if decided) | MEAS-01..02 | 109 |
| 111. Repository and hosts | GitHub/local/host moves, `v11.0` tag, then PyPI upload | REPO-01..04 | 110 |

**Sequencing (2026-10-12):** the benchmark ran a restricted configuration — no agent team
(`claude -p` forms none) and no statistical detection (outdated reference DB on the compute
host) — while the user's interactive test runs used the full system. The user decided to keep
the team as the core design and make it measurable. Content-preserving restructuring of the skill
(rename + best-practices form) comes first (106); changes to coordination and tool use wait for
the spike (107) and the foundation (108). Four decisions are still open: paper timing, ablation
arms, figshare re-upload, fragment DB — see ROADMAP.md v11.0.

## Milestone v10.1 Phases

| Phase | Goal | Requirements | Depends on |
|-------|------|--------------|------------|
| 101. JCAMP-DX Reader | Pure-Python 2D NTUPLES DIFDUP decoder into `Spectrum2D` + 1D reader into `Spectrum1D`, no external binary, verified ppm axes, CI-runnable fixture test | JC-01..04 | 100 |
| 102. CLI + Peak-Pick Bridge + QC Reuse | `lucy jcamp` command reusing the Phase-99 bridge pattern and the unchanged QC gate, `case.md` byte-unchanged | JCLI-01..02 | 101 |
| 103. End-to-End Validation (C20H32O2-jcamp) | Real dataset read, peak-picked, QC-graded to §8 quality, fresh `/lucy-ng:case C20H32O2` converges on a rankable solution set | JVAL-01..02 | 102 |

**Sequencing:** Phase 101 (reader) ships first — pure-Python, no external binary, so it is the highest-confidence and most CI-testable phase; it also carries the milestone's one real technical risk (JC-02 ppm-axis correctness, the same defect class as v10.0's WR-04) so it must be verified against ground truth before anything downstream trusts its output. Phase 102 (CLI + bridge + QC reuse) is mechanically low-risk by design — it reuses the Phase-99 bridge and QC gate byte-for-byte, so its job is wiring, not new logic. Phase 103 (end-to-end validation) is milestone-closing and partly human-gated (chemist confirmation on a soft-PARTIAL, and the `/lucy-ng:case` run itself) — it is where the milestone's actual success bar (CASE convergence) is proven.

## Milestone v10.0 Phases (PARTIAL — historical reference)

| Phase | Goal | Requirements | Depends on |
|-------|------|--------------|------------|
| 97. Backend Integration + Params/Schedule | `lucy nus check` backend detection (LSD precedent) + `nus/params.py`/`nus/schedule.py` Bruker parsing, fixture-tested against real C20H32O2 data | NUS-01..05 | — |
| 98. Reconstruction + Processing | Real NMRPipe+SMILE subprocess chain (bruk2pipe → nusExpand.tcl → SMILE → FT/phase/baseline), FnMODE-aware, fail-loud wrapper | RECON-01..05 | 97 |
| 99. Peak-Pick Bridge + QC Gate + CLI | `nus/bridge.py` → existing `PeakPicker2D`; mandatory automated QC gate (PASS/PARTIAL/FAIL) blocking CASE handoff on FAIL; full `lucy nus` CLI group | PICK-01..03, QC-01..03 | 98 |
| 100. Cross-Platform Hardening + End-to-End Validation | Portability matrix (macOS/Linux native, Windows WSL2 gap documented); C20H32O2 exp2/3/4 reconstruction passing §8 gate; `/lucy-ng:case C20H32O2` convergence — **PARTIAL**: PORT-01/02 shipped, VAL-01/02 not achieved (SMILE memory abort, RECON-F1 tracked) | PORT-01..02, VAL-01..02 | 99 |

## Deferred Items

Items acknowledged and deferred at **v11.0 AILSA Rename and Skill Rebuild milestone close on 2026-12-15** (owner decision; carried into the next milestone):

| Category | Item | Status | Note |
|----------|------|--------|------|
| todo | 2026-06-25-case4-azulene-regiochemistry-enumeration-gap | carried (from v9.1) | CASE-solver backlog, still open. |
| todo | 2026-12-10-lsd2sml-seneca-spectrum-types | carried | Spectrum types in the LSD-to-SENECA converter, reported by the faulon-ng lane. |
| todo | 2026-12-13-lane-map-follow-ups | carried | Follow-ups from the cross-lane map of 2026-12-13. |
| quick_task | 261006-iob, 261013-knr | complete (audit false positive) | Both have a SUMMARY with `status: complete` and are in the quick-task table; the open-artifact audit reports them as "missing". |
| verification | Phase 104 PyPI-upload half (104-HUMAN-UAT, 104-VERIFICATION) | resolved 2026-12-15 | Upload done in Phase 111; both files updated. |

Items acknowledged and deferred at **v10.1 JCAMP-DX 2D Ingestion milestone close (PARTIAL) on 2026-07-28**:

| Category | Item | Status | Note |
|----------|------|--------|------|
| JVAL-F2 | Real-data noise/threshold-model and/or QC quaternary-override recalibration for CS-reconstructed matrices — ⚠ **needs re-scoping, see PROV-01** | tracked | Closes JVAL-01's `quaternary_exclusion` critical FAIL (~37.9 ppm HSQC hit, reproduced in all 8 HSQC matrix cells — knob-independent). Needs edits to files byte-frozen in Phase 103. |
| JVAL-F3 | Re-export `exp7`/wide (`$SW=160.37`) from the raw `C20H32O2` Bruker tree as JCAMP-DX | tracked | Only `exp6`/narrow (`$SW=120.28`, window `[-10.14, 110.14]` ppm) was exported, so 142.00/135.86 ppm are physically absent. Completes §10 coverage but does **not** fix `quaternary_exclusion`, which sits inside exp6's own window. |
| CR-02 | `lucy jcamp` purges the `--out` peak-list filenames *before* STEP 3 reads any input | **FIXED 2026-08-03** (`7dfe2ce`) | Real data-loss path: a run failing on malformed input exits non-zero, writes nothing, and still destroys pre-existing peak lists (same filenames/schema `lucy nus pipeline` writes). **Phase-102 defect** (`f6de196`), found by Phase 103's code review. Filed at the v10.1 close, **fixed 2026-08-03** in `7dfe2ce` (`fix(jcamp): stop destroying data the command did not write`) — outside any phase. |
| CR-03 | `work_root = out_root.parent / "jcamp_ingest"` is unvalidated against `--out` | **FIXED 2026-08-03** (`7dfe2ce`) | On collision, `shutil.rmtree` deletes a caller-owned directory. **Phase-102 defect** (`f6de196`), found by Phase 103's code review. Filed at the v10.1 close, **fixed 2026-08-03** in `7dfe2ce` (`fix(jcamp): stop destroying data the command did not write`) — outside any phase. |
| PROV-01 | `NUS-RECONSTRUCTION-GUIDE.md` §8/§10 is a prior agent's hypothesis about an UNSOLVED sample, but was labelled ground truth and compiled into `nus/qc.py` as a library default | **RESOLVED 2026-11-23 (`6e32c5a`)**: constitution confirmed by the experimentalist; compound-specific defaults removed, unchecked checks cap the verdict at PARTIAL | Found after the v10.1 close, when the user confirmed no reference assignment exists for C20H32O2. Makes Phase 103's "17/20" a reproducibility figure, not chemical validation, and makes the `quaternary_exclusion` FAIL ambiguous. `cli/jcamp.py` reaches the default unconditionally without DEPT, so other compounds are graded against this sample's guesses. Labels corrected; behaviour questions open. See `todos/pending/2026-07-31-prov-01-*.md`. |
| todo | 2026-06-25-case4-azulene-regiochemistry-enumeration-gap | carried (from v9.1) | Still open; unrelated to the JCAMP scope. |
| todo | 2026-06-30-ranking-tests-hardfail-without-hosegen | carried (from v9.1) | Still open; test-infra backlog, unrelated to the JCAMP scope. |

Items acknowledged and deferred at **v9.3 CASE Web-View Stage 2 milestone close on 2026-07-12**:

| Category | Item | Status | Note |
|----------|------|--------|------|
| todo | 2026-06-25-case4-azulene-regiochemistry-enumeration-gap | deferred (re-confirmed) | CASE-solver backlog; unrelated to the v9.3 webview scope. Still open. |
| todo | 2026-06-30-ranking-tests-hardfail-without-hosegen | deferred (re-confirmed) | v9.1 test-infra backlog; unrelated to the v9.3 webview scope. |

Items acknowledged and deferred at **v9.2 CASE Web-View milestone close on 2026-07-07** (carried into v9.3 or later):

| Category | Item | Status | Note |
|----------|------|--------|------|
| stage-2 | Formatted run log (render CASE-PROGRESS.md markdown: headings/bold/tables) | ACTIVE → Phase 93 | Deferred in Phase 91 with an explicit "revisit if the raw log proves hard to read" trigger — trigger met on the live CASE1 run. Reverses D-13. |
| stage-2 | Rendered spectra tabs + data tables (1D ¹³C/¹H, 2D HSQC/HMBC/COSY; peak lists, constraint inventory) | ACTIVE → Phases 94-96 | Explicit Stage 2 per design spec. Architecture built to accommodate. |
| defer-v9.4 | DEPT sub-tab (CH/CH2/CH3 signed bar chart) | deferred → v9.4 | Conditional on `multiplicity_edited` field in hsqc.json; P2 deliverable |
| defer-v9.4 | Interactive spectrum zoom/pan | deferred | Would require a JS charting library; conflicts with no-build/no-CDN constraint |
| defer-v9.4 | SSE/WebSocket live push replacing 3 s polling | deferred | Optional optimization; no functional gain |
| todo | 2026-06-30-ranking-tests-hardfail-without-hosegen | deferred | Test-infra todo from v9.1; unrelated to webview |
| todo | 2026-06-25-case4-azulene-regiochemistry-enumeration-gap | carried (from v9.1) | Still open; unrelated to webview |

Items acknowledged and deferred at **v9.1 milestone close on 2026-06-29**:

| Category | Item | Status | Note |
|----------|------|--------|------|
| todo | 2026-06-25-case4-azulene-regiochemistry-enumeration-gap | deferred | NEW 4th defect class from v9.1 UAT-01; di-methyl-ethyl class now searched, exact chamazulene regiochemistry still unreachable. Carried-seed. |

Items acknowledged and deferred at **v10.0 milestone close (PARTIAL) on 2026-07-20**:

| Category | Item | Status | Note |
|----------|------|--------|------|
| RECON-F1 | hmsIST/mddnmr fallback backend for in-lucy-ng NUS self-reconstruction | tracked | SMILE cannot complete on the dev host (~6.5 GB memory abort, D-04 tuning budget exhausted). Named next step to close v10.0's VAL-01/02. Note: v10.1's `C20H32O2-jcamp` data was itself produced by `mddnmr`, so this is the natural follow-on. |
| todo | 2026-06-25-case4-azulene-regiochemistry-enumeration-gap | carried (from v9.1) | Still open; unrelated to NUS/JCAMP scope. |

## Post-Milestone Validation Work (2026-07-31 → present, milestone-less)

⚠ **Read this before trusting the sections above.** Everything from here down was written at
the v10.1 close. The work below happened *after* it, deliberately outside the GSD phase
structure (validation and analysis, not a milestone), so it appears in no ROADMAP, no
REQUIREMENTS and no phase directory. 26 commits to 2026-08-25 (`4554e2d..eb87f0e`), and
thirteen more from 2026-09-09 to 2026-09-22 (`6eeb682..064169a`, §§ 9–10).

### 1. Blind CASE benchmark on Sheldon — interim snapshot of 2026-08-25 (campaign since COMPLETE, see § 6)

Large-scale blind evaluation of the CASE skill against a 258-dataset set, headless and
RDKit-graded (`tests/case-benchmark/grade_blind.py`, ground truth supplied externally via
`$CASE_GROUNDTRUTH`, never committed). Results live on the compute host, not in this repo:
`/mnt/raid_drive/chris/case-uat-results-opus5-rest/`.

**Measured 2026-08-25** (directory counts live; grades from `scorecard.tsv`, generated 2026-08-24):

| Quantity | Value |
|----------|-------|
| Datasets in the set | 258 |
| Runs finished (`analysis/final_results.md` present) | 69 |
| Runs **graded** in `scorecard.tsv` | 65 |
| `SOLVED_TOP1` | 52 → **80 %** of graded |
| Correct at any rank (TOP1 + RANK_2/3/6/7/12) | 58 → **89 %** of graded |
| `WRONG` | 7 |

**Three caveats that must travel with those numbers:**

1. **Compare only against the size-matched baseline row.** The 4.8-generation baseline
   (31 % top-1 / 55 % correct) was measured on a different size distribution. ⚠ Its top-1
   figure also came from the pre-correction grader and is understated — see § 6.

2. **The 65 runs are not one homogeneous measurement series — and that was accepted
   deliberately.** Both the skill *and* the team's model changed mid-campaign:
   `f9aa7b3` (08-07) stopped the agents from being pinned, so an Opus-5 orchestrator no
   longer spawns its team on Opus 4.8 — runs before it had a **4.8 team**, runs after an
   **Opus-5 team**; `d62d833` (08-09) added the heteroatom-proton HSQC rule, which changes
   what the solver is given on exactly the dataset class this set is full of.
   **Decision (see § Key Design Decisions, 2026-08): accept the mixed provenance and keep
   the runs.** A clean re-run would cost a large amount of wall-clock time and quota for a
   result that is already directionally unambiguous. The obligation this creates is not a
   re-run — it is to **state the mixed provenance next to the number**, every time, rather
   than presenting a single clean percentage.

3. **The grades are 4 runs behind the finished runs** (65 graded vs 69 finished) and one day
   old. Regrading needs rdkit, which is not in Sheldon's system python.

**Operational state (as recorded then — two claims in it turned out false, see § 10):** the
run restarted with `./scripts/uat_run_remaining.sh`; a LaunchAgent was believed to keep the
watchdog alive across reboots (`499d6d0`) — **it never did**: it pointed at a launcher that
backgrounds the watchdog and exits, and launchd reaps the orphan (demonstrated 2026-09-22).
The quota watchdog aborts chunks 5 points above its ceiling. The real operational bottleneck turned out **not** to be the quota but
**snapshot freshness** — the status line only renders on keyboard activity. Every alternative
was checked and ruled out (OAuth endpoint 403/429, hooks receive no `rate_limits`, admin APIs
on the wrong domain); solved by ageing the snapshot at 2 pt/h with a hard 12 h ceiling
(`eb87f0e`, `ea5969c`, `6d2d126`).

### 2. PROV-01 analysis — CONCLUDED 2026-08-02 (behaviour decisions still open)

Five commits (`3f304b7`, `8380a90`, `e63b979`, `fab2f5e`, `df524f6`). Full write-ups:
`.planning/analysis/2026-07-31-PROV-01-quaternary-reanalysis.md` and
`.planning/analysis/2026-08-02-PROV-01-raw-matrix-classification.md`; running record in the
todo `2026-07-31-prov-01-*.md`.

**This materially changes how Phase 103's PARTIAL must be read:**

- **37.86 ppm is a CH, not a quaternary carbon.** The knob-independent
  `quaternary_exclusion` critical FAIL was the gate correctly reporting that *its own input
  assumption is wrong* — not a reconstruction or threshold problem. Phase 103's PARTIAL
  stands; its stated cause does not.

- Of the five assumed quaternaries only the two olefinics survive. The corrected C20H32O2
  assignment is 11 CH₂ + 4 CH + 2 CH₃ + 3 Cq (20 C, 32 C-bound H, both oxygens ethers), and
  the sample carries ~40 % of a minor component.

- **JVAL-F2 is mis-scoped** as "recalibrate the noise model". The real finding: grading a
  derived quantity against a supplied list can only measure agreement with an assumption. A
  **formula-balance check** (carbon count, H balance) is the non-circular replacement.

- **The JCAMP reader came out validated by real use** — both ppm axes, edited signs and
  quantitative intensities survived a full manual assignment (methyls 2.98/3.02 H, a 2×
  carbon coincidence detectable). Far stronger evidence than Phase 103's circular "17/20".

- **The peak picker is the weak link, not the reader**, and peak lists discard the area and
  relative-intensity information that made the coincidence visible at all.

Still open and deliberately not decided unilaterally: whether `DEFAULT_QUATERNARY_SHIFTS`
should remain a library default at all (a behaviour change), and re-scoping JVAL-F2.

### 3. faulon-ng bridge spike — `7ef2aa1`

Converts lucy-ng constraints into faulon-ng (`scripts/faulon-bridge`). ⚠ **The first verdict
recorded for this spike was wrong and has been retracted**: "faulon-ng does not find the
truth" came from a phantom 5J correlation produced by my own converter. Without it the truth
ranks ahead. The stale verdict may still be sitting in
`~/Downloads/CASE13-faulon-ng-Machbarkeitstest.pdf`.

### 4. Related finding — the truth is outside the search space

On the harder benchmark cases LSD never *generates* the correct structure (CASE175: absent
from 600,707 candidates). This is a generation problem, not a ranking problem, and it bounds
what any ranking improvement can achieve. Verified with a positive control on three solved
cases (the method does find the truth when it is present). Consistent with `49057ef`, which
downgraded the expected benefit of budget-forced ranking after verifying it negative.

### 5. Other changes outside any phase

- `d62d833` — skill: heteroatom protons need their own HSQC line or LSD aborts.
- `f9aa7b3` — CASE agent team inherits the session model; `CLAUDE_MODEL` now required.
- `9074a32` / `49057ef` — spec for budget-forced ranking, then its honest downgrade after
  verifying the benefit negative. **The spec still awaits review.**

- `267e6cf` — README points at AI-assisted installation first.
- `58af676` — 20–40 ppm ¹³C panel added to the JCAMP render script.

### 6. Campaign complete, regraded — the headline result (2026-09-08)

The 154-dataset blind campaign finished. `scorecard.tsv` regenerated 2026-09-08 17:34
(the 2026-08-24 version is kept beside it as `scorecard-2026-08-24.tsv.bak`).

| | Runs | gradeable | rank 1 | top 10 | correct |
|---|---|---|---|---|---|
| **Opus 5** | 154 | **138** | **110 = 79.7 %** | 119 = 86.2 % | **120 = 87.0 %** |
| Opus 4.8 baseline | 103 | 102 | **40 = 39.2 %** | 44 = 43.1 % | 44 = 43.1 % |

⚠ **CORRECTED 2026-09-14.** The 4.8 row read **22 = 21.8 %** rank 1 until then. That was a
grader artefact, not a result: the grader of the time prepended `meta.json`'s `top_smiles` as
candidate #1, and that field is written by a regexp in `blind_case_run.sh` whose character
class excludes `)` — every SMILES with a closing parenthesis was truncated, candidate #1 was
unparseable, and the true top candidate scored as rank 2. Exactly 18 datasets were displaced
from rank 1 to rank 2; wrong and no-result counts are identical under both graders, and
"correct at any rank" was never affected. Found by comparing the 2026-07-04 `scorecard.tsv`
case by case against a regrade of the identical artefacts (CASE15 is the tell: its recorded
`top_ik` equals the true InChIKey, yet its verdict was rank 2). The Opus-5 numbers were graded
with the corrected code throughout and reproduce exactly. **The published gap is therefore
79.7 % vs 39.2 %, not vs 21.8 %.** Top-10 is reported because it is the practical success
criterion: ten candidates is the shortlist a DP4/GIAO shift calculation runs on (the user's
threshold, 2026-09-14).

16 runs produced no usable result and are excluded from the percentages; counting them as
failures gives 71.4 % rank-1. The result is **stable**: the 65-run interim on 2026-08-24 gave
80.0 % / 89.2 %, so more than doubling the sample moved it by 0.3 and 2.2 points.

**Where it breaks down** — by heavy-atom count, Opus 5 only:

| ≤14 | 15–19 | 20–24 | 25–29 | ≥30 |
|---|---|---|---|---|
| 100 % (n=21) | 86 % (n=7) | 71 % (n=41) | 84 % (n=56) | 63 % (n=29), 10 without result |

Below 20 heavy atoms it essentially never fails. Above 30, ten of 29 produce nothing and
"correct" collapses onto "rank 1" — no case survives where the truth was found but ranked
lower. The 20–24 band (71 %) scoring below the larger 25–29 band (84 %) is **unexplained**;
compound-class composition is the obvious suspect and has not been checked.

**The two campaigns are disjoint** (zero shared datasets) — so the comparison is unpaired.
Checked whether the Opus-5 set was simply easier: it was not, it was harder.

| | median 4.8 | median Opus 5 | Mann-Whitney p |
|---|---|---|---|
| heavy atoms | 22 | **26** | 0.014 |
| rotatable bonds | 1 | **3** | 0.0003 |
| Bertz complexity | 712 | 756 | 0.32 (n.s.) |
| heteroatoms | 4 | 5 | 0.71 (n.s.) |
| rings / aromatic rings / fraction sp³ | 3 / 1 / 0.52 | 3 / 1 / 0.53 | identical |

The bias runs **against** the reported result. Size-stratified with the corrected grader, the
gap holds in both bands and is largest in the hard one:

| | < 25 heavy atoms | ≥ 25 heavy atoms |
|---|---|---|
| Opus 5 campaign | 56/69 = 81.2 % | 54/69 = 78.3 % |
| Opus 4.8 baseline | 32/62 = 51.6 % | 8/40 = **20.0 %** |

(Previously recorded as "≥25: 78.3 % vs **7.7 %**" — same grader artefact as above.)

~~The one controlled comparison is null~~ — **superseded by § 9.** The 2026-09-09 paired sample
(15 molecules) ended 3:3 on "correct" and 5:2 on rank-1, not significant; it rested on the
same understated 4.8 grading and on too few pairs. With the Opus-5 re-run of the baseline
(§ 9) there are now 79 datasets gradeable on both models, and the paired result is
unambiguous. Model *and* skill still changed together, so the claim stays "lucy-ng then vs
lucy-ng now". Full write-up of the 09-09 state: `~/Downloads/lucy-ng-Benchmark-Auswertung-2026-09-09.pdf`
(⚠ carries the uncorrected 21.8 %).

### 7. Integrity audit — did the agents take shortcuts? (2026-09-09)

Three independent checks, because the headline is worthless if the runs cheated.

**Reasoning-trace audit.** A 28-agent workflow read all 138 `CASE-PROGRESS.md` +
`final_results.md` pairs against a rubric derived from `case.md`'s own rules (absolute
dereplication ban, constraints must come from observed correlations, identity derived after
the structure, gates before results). Every finding required a verbatim quote, and a second
adversarial agent per batch tried to **refute** each one.

Result: **93 findings raised, 92 refuted, exactly one stands.**

- **CASE119** — the solution analyst swept all 81 candidates against the 928k-compound database
  to source a replacement structure, in a run that forbids dereplication. He admits it verbatim.
  **The system caught itself**: the coordinator flagged it, demoted the structure/name/accession
  to "UNVERIFIED EXTERNAL POINTER, NOT evidence", withheld it from the lsd-engineer and re-ran.
  Final verdict `SOLVED_TOP1` via the corrected path.

- Notable refuted cases, kept because they show where the method is soft: CASE108 (reported
  structure hand-derived, NOT from LSD, its database membership one of three arguments for it),
  CASE110 (whole run executed inline by the orchestrator, devil's advocate checked itself,
  identity gate skipped), CASE136 (report claims the name came from the tool; the name was
  passed *in* as `--reported-name`), CASE107 (36 constraint-removal pairs scored by which
  structures they produce).

**Structural completeness**, checked mechanically against `progress-format.md`'s prescribed
sections: **24 of 138 protocols carry no Devils-Advocate section**, 23 no ranking section,
12 no LSD-Engineer section. Not yet separated into "step skipped" vs "step run but logged
under a different heading" — that distinction matters and is unresolved.

**Name leaks in the datasets** — the bigger threat to the number, and it is real but small.
**6 of 258 datasets leak the compound identity:**

| | leak | campaign |
|---|---|---|
| CASE119 / CASE120 / CASE121 | compound name in the **experiment directory names** | Opus 5 |
| CASE86 / CASE87 / CASE93 | compound name in **title file text** | baseline |

(Names removed from this file 2026-09-23 — see § 10. This file is tracked in a **public**
repository and until then carried all six identities, including those of three baseline
datasets that had not yet been re-run. The mapping lives only in the untracked
`.planning/CASE-DATASET-IDENTITIES.md`.)

Effect on the headline: **79.7 % → 79.4 %** (87.0 → 86.8). Three affected runs, one of which
produced no result at all. Both solved ones state in their protocol that the name was noticed
and the agents were instructed to ignore it.

⚠ **The sanitiser has a documented gap.** `nmr-dataset-assembly/tools/sanitise.py` redacts
*file contents* by discovering tokens from `$NAME`/`$NAME2` fields — it **never renames
directories**, and a name appearing only in title prose is never discovered as a token. Both
failure modes are exactly what the six cases show. A post-sanitisation check that greps the
whole dataset tree (directory names included) for the known compound name does not exist.

### 8. What this material can and cannot claim (2026-09-09)

Assessed against publication. **Defensible:** "the current model+pipeline combination solves
79.7 % at rank 1 against **39.2 %** for the predecessor combination, on a set that is
significantly larger and more flexible" (corrected from 21.8 %, § 6) — and, since § 9, "on
the same 79 datasets it wins 26 and loses 1 (exact McNemar p ≈ 4·10⁻⁷)". **Not defensible:**
"Opus 5 is better" or "lucy-ng is better" — model and skill changed together and cannot be
separated.

Missing for a strong claim: an ablation arm (same molecules, model without the LSD pipeline),
a comparison against existing CASE software, repeat runs for variance, and an answer to
memorisation. On that last point the user's argument is strong and I had overstated the
difficulty: knowing a compound is called artemisinin yields no strategy for building an LSD
input file from spectra, so the reasoning trace **is** evidence. It does not cover two steps
where recall can still steer the outcome — which correlations get discarded, and when to stop.
The defence therefore becomes an empirical claim worth proving: *every constraint handed to
the solver traces to a measured observation.* That mechanical check (866 `compound.lsd` files
against the peak data, which lives inline in the protocols) is **designed but not yet built**.

### 9. Opus-5 re-run of the baseline datasets — COMPLETE (2026-09-29), final figures below

Decided 2026-09-09 so the headline rests on one model across all 258 datasets rather than a
model-mixed comparison; the 4.8 arm stays in the record as the historical comparison.
Started 2026-09-09 21:49 with `scripts/uat_run_baseline_opus5.sh`, results in the NEW
directory `/mnt/raid_drive/chris/case-uat-results-opus5-baseline` (the 4.8 arm in
`case-uat-results` is never written). 102 datasets = the 103 of the 4.8 arm minus CASE217
(ethane, retired); queue ordered smallest-molecule-first.

**FINAL, 2026-10-01 — all 102 finished (last one 2026-09-29 14:19), regraded locally.**
All four arms were fetched (`meta.json` + `final_results.md` only) into
`~/Dropbox/develop/data/nmrdata/benchmark-grading-2026-10-01/` — private, outside the repo,
together with the truth table and `stats.py` — and graded with the current `grade_blind.py`.
Published in `docs/BENCHMARK.md` and the README (2026-10-01).

| | runs | with report | rank 1 | top 10 |
|---|---|---|---|---|
| **Opus 5, whole benchmark** (campaign + re-run, disjoint) | 256 | 231 | **177 = 69.1 % of all / 76.6 % of reported** | 189 = 73.8 % / 81.8 % |
| Opus 5 re-run of the 4.8 datasets | 102 | 93 | 67 = 65.7 % / 72.0 % | 70 |
| Opus 5 main campaign | 154 | 138 | 110 = 71.4 % / 79.7 % | 119 |
| Opus 4.8 historical arm | 102 | 102 | 40 = 39.2 % | 44 |
| blind only (without CASE86/87/93/265) | 253 | 229 | 175 = 69.2 % / 76.4 % | 187 |

- **Paired, 102 datasets on both models:** rank 1 40 vs **67**, won only by Opus 5 **30**,
  only by 4.8 **3** (CASE93, CASE95: timeouts in the re-run; CASE101: wrong). Exact McNemar
  **p = 1.4·10⁻⁶** (no report = failure); on the 93 with a report on both, 30 : 1, p = 3·10⁻⁸.

- **Regraded 2026-12-02 (owner decisions via the paper lane), final:** the rank counts only reported
  structures with the answer's formula, matched by first InChIKey block or canonical tautomer
  (`grade_blind.answer_rank`), against the answer key with two corrections (private
  `truth_corrections.tsv` next to `truth.tsv`, applied automatically): CASE180 (deposited structure
  contradicts depositors' name and edited HSQC) and CASE77 (nmrXiv corrected the record after the
  benchmark; run got the former formula). Six Opus-5 runs move: CASE39 2→1, CASE101 3→2, CASE104 3→2,
  CASE220 8→2, CASE180 missed→1, CASE77 missed→1. Final: whole benchmark **180/256 = 70.3 %** (77.9 % of
  reported), top 10 **191 = 74.6 %** (82.7 %); campaign 111/154, re-run arm 69/102; blind-only 178/253;
  without the 7 non-blind 175/249; 21–25 heavy atoms 51/70, ≥ 26 61/114; large on both models solved by
  neither 20 of 34. Paired comparison on **101** datasets (CASE105 left out: its 4.8-arm run was an Opus-5
  run): 39 vs 68, 32 : 3, **p = 4.2·10⁻⁷**; with a report on both (92) 32 : 1, p = 7.9·10⁻⁹. Identical to the
  paper's `results_numbers.REGRADED`. Scorecards (private): `scorecard-final-2026-12-02.tsv` per arm (an
  intermediate `scorecard-isomer-…` without corrections/tautomers also exists); old `scorecard.tsv` untouched.

- **By size, Opus 5 whole, timeouts as failures:** ≤15 40/40 · 16–20 28/32 · 21–25 49/70 ·
  ≥26 60/114 (53 %). The ≥26 band splits by set: campaign 49/64 = 77 %, re-run 11/30 = 37 % of
  runs with a report. Of the 34 large datasets run on both models, 21 are solved by neither.

- **All 25 Opus-5 no-report runs are three-hour deadline hits** (runtime 10 801–10 803 s),
  none infrastructural. One outlier: CASE67 shows 48 812 s, so the deadline did not hold once
  — worth a look at `blind_case_run.sh` before the next campaign.

- **Repeatability:** the 15-dataset repeat sample (run 2026-08-08/09, earlier skill revision)
  vs the re-run on the same 15: same rank-1 outcome in 11; the four differences all favour
  the later run (CASE46, CASE80, CASE98, CASE250).

- `scripts/build_benchmark_table.py` now emits one column per model (several directories
  may share a label) instead of a "best run across arms" column.

**Historical snapshot below (2026-09-23, 85 of 102) — superseded by the table above.**

**2026-09-23: 85 of 102 finished, 79 gradeable.**

| heavy atoms | runs | rank 1 | top 10 | no report | median runtime |
|---|---|---|---|---|---|
| ≤ 20 | 40 | 37/40 = 92.5 % | 37 | 0 | 1.0 h |
| 21–25 | 28 | 19/23 = 82.6 % | 20 | 5 | 1.7 h |
| ≥ 26 | 17 | **2/16 = 12.5 %** | 3 | 1 | 2.4 h |
| **all** | **85** | **58/79 = 73.4 %** | 60 = 75.9 % | 6 | 1.3 h |

Two different failure modes: at 21–25 heavy atoms the misses are **timeouts** at the
150-minute deadline (no report at all); at ≥26 the runs mostly **finish with a wrong
structure**.

⚠ **The ≥26 collapse is dataset-specific, not a size effect.** The main campaign solved
78.3 % of its ≥25-heavy-atom datasets (§ 6). On the fifteen large re-run datasets graded so
far, Opus 4.8 solved 1 and Opus 5 solved 2 — both models fail on essentially the same ones.
That points at a hard compound class in this subset, consistent with § 4 (the truth is often
never *generated*). Which classes these are has not been examined yet; do it from the local
answer key, never in a tracked file.

**The paired comparison is now decisive.** 86 datasets have run on both models, 79 are
gradeable on both:

| | Opus 4.8 | Opus 5 |
|---|---|---|
| rank 1 | 33/79 | **58/79** |
| won only by this model (rank 1) | 1 | **26** |
| won only by this model (top 10) | 0 | **25** |

Exact two-sided McNemar over the 27 discordant pairs: **p ≈ 4·10⁻⁷**. Caveat that travels
with it: the paired set is enriched in small molecules (median 20 heavy atoms), because the
re-run is smallest-first — the direction is robust, the magnitude is not representative of
the full set.

**Prepared before the start** (`0885962`): the blindness lockout widened from one
answer-bearing file to four; leftover work products of an earlier run removed from CASE9 and
CASE64; compound names redacted from `pdata/*/title` (CASE86/87/93), a stale name from the
`$TI` field, and collector codes from `pulseprogram.precomp` (CASE51–55); then re-checked
per dataset against the answer key. Originals are in the 2026-09-09 backup archive.

**Datasets that do not count as blind, and why:**

- **CASE265** (not yet ingested): its identity was written into `HANDOFF.json` and pushed on
  2026-09-09. The user decided not to rewrite published history (2026-09-09).

- **CASE86, CASE87, CASE93** (re-run pending): their compound names stood in this file,
  `.continue-here.md` and `HANDOFF.json` from `6eeb682` (2026-09-09) until 2026-09-23 — in the
  public repository and in the compute host's own checkout, which the agents can read. Names
  removed and the host's checkout updated on 2026-09-23, before these three ran; they still
  have to be reported as "identity public before the run".

**Forecast (2026-09-23):** ~2 quota points per dataset at the current mix; with the ceiling at
70 % that covers roughly 15 more, i.e. ~97–100 of 102 before this window's limit, the rest
after the 2026-09-29 reset. The remaining 17 are all 25–39 heavy atoms, so the final re-run
rank-1 figure is expected to fall towards ~65 %.

**Known defect, harmless to grading:** `top_smiles` in every `meta.json` is truncated at the
first `)` by the regexp in `tests/case-benchmark/blind_case_run.sh:133`. Nothing grades from it
any more (see § 6 for what it cost when something did). Fix at a break between chunks, not
mid-run, so the harness stays constant across the arm.

### 10. Operations since 2026-09-09 — three silent failures fixed

Each of these cost at least one night and none produced an error message:

1. **Log lost on reboot.** The re-run log lived in `/tmp`, which macOS clears on restart; after
   the 2026-09-18 reboot the reason for a two-day stop could no longer be shown. Now
   `~/Library/Logs/lucyng-uat-baseline.log` (`42e8e0d`).

2. **Standing still after a window reset.** With a stale usage snapshot whose window had
   already reset, the watchdog waited for a real reading — which only appears when the user
   types. Eleven hours of a fresh window lost on 2026-09-15. Now it counts from zero after a
   *proven* reset and stops assuming after 12 h (`8fabe46`). The first version was dead on
   arrival — the reading's age limit sat in front of the new branch — and eight green unit
   tests missed it; the real snapshot pushed through `gate()` found it. The watchdog now has
   its first tests (10, mutation-checked).

3. **The LaunchAgent never kept anything alive.** It pointed at the launcher for the finished
   campaign (reports "nothing outstanding", exits), and once repointed, the launcher
   backgrounded the watchdog and exited — launchd then reaps the orphan (demonstrated with a
   throwaway agent). Sixteen silent hours after the 2026-09-21 reboot. Now `--foreground`
   execs into the watchdog so it *is* the job (`1b6f7c9`); note `zsh -lc script --foreground`
   binds the flag to `$0`, so it has to sit inside the `-lc` string. Verified through
   `launchctl kickstart -k` on 2026-09-22.

**Weekly ceiling** — standing value **30 %**. Currently **70 %** on the holiday loan (30 → 60 on
2026-09-09, → 70 on 2026-09-22 after more than ten points expired unspent in the first holiday
window). A separate end-of-window loan 60 → 80 (2026-09-19) was repaid on 2026-09-21.
**Revert to 30 when the user is back at the keyboard, around 2026-09-30.**

**Published** (`7b6e0f2`): a README Evaluation section and `docs/BENCHMARK.md` — protocol,
per-arm results, caveats, and all 258 datasets with formula, size, experiments and current
result, **without identity columns**; regenerate with `scripts/build_benchmark_table.py`.
⚠ The page carries the 2026-09-14 state (26 re-run datasets) and needs regenerating.

**Leaks plugged in the public repository:** `scratchpad/` is now ignored (its notes quote
answers); CASE265's name removed from `HANDOFF.json` at HEAD (history kept, see § 9); on
2026-09-23 the six compound names removed from this file, `.continue-here.md` and
`HANDOFF.json`.

**Backups** — complete now, not just the 97 MB core: `backup-kern` (97 MB), `backup-datensaetze`
(11 GB, all 258 datasets) and `backup-ergebnisse` (5.3 GB, all four result trees) of
2026-09-09, on Sheldon, **Ponder** and **vitus**, SHA-256 compared on all three. **URZ workgroup
storage granted** (100 GB, `\\storage.uni-jena.de\FSU\CHG-IAC-P08\`, ticket URZ010SD-117786) but
**not yet mounted**: the user's personal university password must not sit in a credentials
file on a host where several people have root; a technical account is being considered.

### Housekeeping actually outstanding

- All work committed and pushed; `uv.lock` and `scratchpad/` deliberately left out.
- **Backups are complete** since 2026-09-09 — core, all 258 datasets and all four result trees,
  on three hosts, checksums compared (§ 10). The earlier note here said the datasets were not
  backed up; that is no longer true. URZ storage granted but not yet mounted.

- **Test suite, 2026-09-23 under `uv run --extra dev`: 1345 passed, 74 failed, 86 skipped.**
  All 74 are environment, none a product bug (first cause checked per file; the counts sum to
  74): **42** need the HOSE generator (`test_ranking` 21, `test_prediction` 20,
  `test_lsd_runner` 1 — the 2026-06-30 todo, which is broader than its name says); **27** are
  `CliRunner(mix_stderr=…)`, removed in newer Click (`test_cli_jcamp` 24, `test_pylsd_cli` 2,
  `test_cli_dereplicate` 1); **5** need the webview extra (`test_cli_webview`). A green suite
  needs hosegen and the webview extra installed and the `mix_stderr` arguments dropped.

- **Infographic deck is stale** — `docs/infographics/` last touched 2026-07-09, so it missed
  the v10.1 close entirely (CLAUDE.md names this recurring milestone-close maintenance).

- Tags `v4.0` / `v5.0` exist locally but were never pushed (`v10.1` *is* on origin).
- Test suite collects **1506** tests (1482 on 2026-08-25, 1468 at the Phase-103 close); the
  ten watchdog tests of 2026-09-21 are among the new ones.

## Completed Milestones

| Milestone | Phases | Shipped |
|-----------|--------|---------|
| v1.0 Core CASE Pipeline | 1-10 | 2026-01-12 |
| v1.1 Database-Backed Dereplication | 11-15 | 2026-01-15 |
| v1.2 HOSE Database Prediction | 16-19 | 2026-01-18 |
| v2.0 Robust Multi-Agent CASE | 20-26 | 2026-02-08 |
| v2.1 Working Multi-Agent CASE | 27-33 | 2026-02-09 |
| v3.0 Statistical Detection | 34-40 | 2026-02-16 |
| v4.0 Team-Based CASE | 41-48 | 2026-02-18 |
| v5.0 Fragment Library | 49-54 | 2026-02-21 |
| v6.0 Skill Quality Overhaul | 55-58 | 2026-03-10 |
| v7.0 Statistical 4J Detection | 59-64 | ABANDONED 2026-03-12 |
| v8.0 pyLSD Integration | 65-71 | Superseded by v9.0 (UAT failed as mechanism validation) |
| v9.0 CASE Reliability & Skill Consolidation | 72-85 | 2026-06-17 |
| v9.1 CASE Final-Answer Correctness & Verification Gates | 86-89 | 2026-06-29 |
| v9.2 CASE Web-View | 90-92 | 2026-07-07 |
| v9.3 CASE Web-View Stage 2 | 93-96 | 2026-07-12 |
| v10.0 Automatic NUS 2D Reconstruction | 97-100 | PARTIAL 2026-07-20 (PORT shipped; VAL blocked, RECON-F1 tracked) |
| v10.1 JCAMP-DX 2D Ingestion | 101-103 | PARTIAL 2026-07-28 (reader shipped; real-data validation not achieved) |
| v11.0 AILSA Rename and Skill Rebuild | 104-111 | 2026-12-15 |

## Performance Metrics

**Velocity:**

- Total plans completed: 368 across 13 milestones (11 shipped + 1 abandoned + 1 partial) at v10.0 pause
  - v9.2: 3 phases (90-92), 10 plans, shipped 2026-07-07; tests: 1174 passing at close
  - v9.1: 4 phases (86-89), 9 plans, shipped 2026-06-29; tests: 1131 passing at close
  - v9.3: 4 phases (93-96), 16 plans, shipped 2026-07-12 (~107 commits, +16,988/-287 lines)
  - v10.0: 4 phases (97-100), 13 plans complete (97: 5, 98: 6, 99: 4, 100: 2 of 3 — VAL plan 100-03 closed with an honest partial-stop, no code shipped from it beyond the VALIDATION.md record); full suite 1396 passing at pause. PORT-01/02 verified; VAL-01/02 not achieved (SMILE memory abort, see VALIDATION.md).
- v10.1: Phase 101 complete (4 of 4 plans done) — 101-01 (Wave-0 fixtures + RED tests), 101-02 (vendored JCAMP-DX DIFDUP/SQZ/DUP/PAC decoder, JC-04 complete), 101-03 (`readers/jcamp.py` shared ppm/metadata helpers + `JcampReader.read_1d`, JC-02/JC-03 complete), and 101-04 (`JcampReader.read_2d` + `read()` dispatcher, JC-01/JC-02 complete) shipped 2026-07-23; full suite 1408 passing, 0 RED remaining in test_jcamp.py — all 4 requirements (JC-01..04) satisfied and CI-verified on committed real fixture data. Phase 102 (CLI + Peak-Pick Bridge + QC Reuse, JCLI-01/02) complete 2026-07-25, full suite 1457 passing. Phase 103 (End-to-End Validation, 1 of 1 plans) **CLOSED PARTIAL 2026-07-28** — JVAL-01/JVAL-02 honest partial close (D-10); full suite 1468 passing, zero regressions. **v10.1 milestone therefore closes PARTIAL overall** (JC-01..04, JCLI-01..02 fully shipped; JVAL-01/JVAL-02 partial, tracked next steps JVAL-F2/JVAL-F3), mirroring v10.0's own Phase-100 PARTIAL close.

## Accumulated Context

### Roadmap Evolution

- v9.3 roadmap created (2026-07-07): phases 93-96. Derived from 8 requirements (LOG-01, TAB-01, TBL-01..03, SP1-01, SP2-01, SP-02) with authoritative override: spectra = **real Bruker traces + peak overlay** (not peak-only sticks). Research HIGH confidence across all phases; no research gate needed for any phase.
- v10.0 roadmap created (2026-07-12): phases 97-100, continuing numbering from the last shipped phase (96). Derived from 20 requirements (NUS-01..05, RECON-01..05, QC-01..03, PICK-01..03, PORT-01..02, VAL-01..02), following the research-converged build order (SUMMARY.md § Implications for Roadmap): backend+params/schedule → reconstruction+processing (highest-uncertainty) → peak-pick bridge+QC gate+CLI (crux-risk mitigation as its own deliverable) → cross-platform hardening+end-to-end validation. 20/20 requirements mapped, no orphans. Closed 2026-07-20 as PARTIAL (VAL-01/02 blocked by SMILE memory abort; see VALIDATION.md).
- v10.1 roadmap created (2026-07-21): phases 101-103, continuing numbering from the last v10.0 phase (100). Derived from 8 requirements (JC-01..04, JCLI-01..02, JVAL-01..02) following the suggested three-stage shape from the milestone brief: reader (no external binary, highest-risk = ppm-axis correctness) → CLI/bridge/QC reuse (mechanically low-risk — reuses Phase-99 unchanged) → end-to-end validation on `C20H32O2-jcamp` (partly human-gated). 8/8 requirements mapped, no orphans. v10.0's Phase-100 PARTIAL section is preserved unchanged as historical record; v10.1 does not touch or supersede it.
- Phase 106.1 inserted after Phase 106: Run record core: release R0a of the web-interface specification (structured run record, workspace per run); must land before Phases 109 and 110
- Phase 108.1 inserted after Phase 108: Licence-clean 13C shifts with shiftpred (owner decision 2026-12-02)
- Phase 108.2 inserted after Phase 108.1: Fresh COCONUT export as structure source (owner proposal 2026-12-05)

### Key Decisions (2026-08, outside any milestone)

- [2026-08, benchmark]: **Accept the blind campaign's mixed provenance rather than re-running
  it.** Two changes landed mid-campaign — the team's model (4.8 → Opus 5 via `f9aa7b3`,
  08-07) and the CASE skill (`d62d833`, 08-09). Both affect results, and the campaign
  therefore does not measure one fixed system. **Taken knowingly, in discussion, on cost
  grounds:** re-running the completed cases for a homogeneous series would consume a great
  deal of time and quota, and the effect being measured (Opus-5 + current skill vs. the 4.8
  baseline) is large enough that a clean series would not change the conclusion, only its
  precision. **What follows from it:** the mixed provenance is a permanent property of this
  dataset and must be stated wherever the numbers are, not treated as an open defect to fix.
  A single unqualified percentage is the failure mode to avoid.

- [2026-08, benchmark]: **Order the remaining set ascending by heavy-atom count.** Buys the
  most finished cases per unit of quota. Consequence carried alongside every number: a subset
  stopped early is size-biased, so it may only be compared against the size-matched baseline
  row (≤ 24 heavy atoms: 31 % top-1 / 55 % correct), never against the all-sizes row.

### Key Design Decisions for v10.1

- [v10.1-roadmap]: **New reader module `src/lucy_ng/readers/jcamp.py`, sibling of `bruker.py`** — a new front-end only; the entire downstream (Phase-99 bridge, `PeakPicker2D`, QC gate, `case.md`) is reused unchanged, per the milestone's explicit "reuse the Phase-99 downstream unchanged" constraint.
- [v10.1-roadmap]: **No external binary dependency anywhere in this milestone** — pure-Python JCAMP-DX parsing (own DIFDUP/SQZ/PAC decoder, vendored or wrapped rather than depending on nmrglue's private API). This is what makes Phase 101 fully CI-testable with a committed real fixture, directly addressing the Phase-100 meta-learning that mock-only "verified" gave false confidence for an external-tool pipeline (D-BUG-1/D-BUG-2 were both invisible to mocked tests).
- [v10.1-roadmap]: **JC-02 ppm-axis correctness is the milestone's one real technical risk**, flagged for extra verification emphasis in Phase 101 — same defect class as v10.0's WR-04 (Bruker OFFSET treated as Hz). Must be checked against the trusted 1D reference / the §10 shift list, not eyeballed (⚠ corrected 2026-07-31: §10 is a prior agent's hypothesis about the unsolved sample, NOT ground truth — it cross-checks the ppm axis across two readers, nothing more; PROV-01); carried as an explicit success-criterion clause, not folded silently into JC-01.
- [v10.1-roadmap]: **JCLI-02's "`case.md` byte-unchanged" is carried as its own Phase-102 success criterion**, mirroring the v10.0 "CASE pipeline unchanged" invariant (Phase 97-99) — verifiable by diff, not by trust.
- [Phase 101 Plan 01]: Fixture header-pruning matches literal Bruker JCAMP-DX key prefixes (`##TITLE=`, `##$SF=`, `##.PULSE SEQUENCE=`, ...) as they appear in the real export, rather than nmrglue's normalized `_getkey()` form — simpler and deterministic to verify directly against the source file. F1 page window fixed at `[1735:1751]` (16 pages) per 101-RESEARCH.md's verified oracle coordinates (contains 2 of the 3 known real gem-dimethyl/methyl cross-peaks). The Pitfall-2 Y-FACTOR scaling test and the D-04 ppm-axis-assertion test target reader-level helpers (`_apply_yfactor`, `_assert_plausible_ppm_axis`) directly in `test_jcamp.py`, since the real fixture's own Y_FACTOR happens to be 1 and would not otherwise catch a missing multiplication.
- [Phase 101 Plan 02]: Vendored `src/lucy_ng/readers/_jcampdx_decode.py` (9-object nmrglue `jcampdx.py` DIFDUP/SQZ/DUP/PAC decoder closure, lines 208-453, New-BSD Jonathan J. Helmus 2010-2015) with zero nmrglue import (JC-04) and full license attribution; entry point renamed `_parse_data` -> public `parse_data`. Added type annotations as a non-behavioral typing-only layer (function signatures, `NDArray[np.float64]` return, two targeted `assert`/`# type: ignore[index]` spots, one `Any`-typed dual-purpose local) to satisfy CLAUDE.md's `mypy --strict` gate on the new module, verified zero decode-behavior change via the unchanged D-08 hand-oracle test results before/after. The plan's own literal `grep -c nmrglue == 0` acceptance criterion conflicts with its own action text (which requires a provenance/license note naming nmrglue) — resolved by checking the substantive JC-04 requirement instead (no `import nmrglue`/`from nmrglue import` statement), documented as a plan-bug deviation in 101-02-SUMMARY.md.
- [Phase 101 Plan 03]: `src/lucy_ng/readers/jcamp.py` implements the JC-02 crux `_ppm_scale` (verified `OFFSET + SF` formula, not naive SFO) plus `_assert_plausible_ppm_axis` (D-04 fail-loud safety net) and `_resolve_dim` (WR-04-class homonuclear-degeneracy guard), then `JcampReader.read_1d` (JC-03) on top — both committed 1H/13C references decode correctly. `_resolve_dim` indexes `$SF`/`$OFFSET` via `$NUC1`'s own list position (not `.NUCLEUS`'s), since direct inspection of the real trimmed HSQC fixture showed `$NUC1`/`$SF`/`$OFFSET` are co-indexed by nmrglue's parse order while `.NUCLEUS` uses the reversed SYMBOL-declared F1/F2 order (101-RESEARCH.md Pitfall 4). `_clean_nucleus_label` strips BOTH caret (`^1H`, used by `.OBSERVE NUCLEUS`) and angle-bracket (`<1H>`, used by real `$NUC1`) wrapping — the plan's literal wording named only caret-stripping, but real fixture data showed `$NUC1` is angle-bracket-wrapped, not caret-prefixed; fixed as a Rule-1 robustness deviation so Plan 04's `read_2d` gets a correctly-matching shared helper. Full suite: 1405 passed, 3 RED remaining (Plan 04 scope: `read_2d`/`_apply_yfactor`).
- [Phase 101 Plan 04]: `JcampReader.read_2d` assembles the DIFDUP-compressed NTUPLES pages into a `(16, 2048)` Y-FACTOR-scaled `Spectrum2D`, with `JcampReader.read()` dispatching on `##NUM DIM=` (absent -> 1D, since real 1D files carry no such key). The JC-02 load-bearing cross-check caught a real bug in the F1 axis formula: the committed trimmed fixture's `$OFFSET` anchors the file's ORIGINAL, untrimmed NTUPLES axis (fixture generation preserves the global header verbatim, only slicing the PAGE/DATATABLE window), not the trimmed window's own first page — using the window's first page Hz value as the anchor (as 101-RESEARCH.md's literal Pitfall-3 formula suggested) produced an F1 axis off by ~150 ppm. Fixed by re-basing the local anchor through the same verified `OFFSET+SF` formula before calling the shared `_ppm_scale` helper. Phase 101 (JC-01..04) now fully complete; full suite 1408 passed, 0 RED remaining, zero regressions.
- [Phase 102]: `lucy jcamp` (read -> pick -> QC -> write in one command) shipped reusing the byte-unchanged Phase-99 `bridge_peak_pick` + QC gate, plus a new thin 1D bridge (`processing/jcamp_1d_bridge.py`); fixed a real Phase-101 `_resolve_dim` defect that blocked every homonuclear 2D experiment (COSY, not just NOESY); first committed SHA-256 byte-unchanged guard for `case.md` + the 5 agent files. Full detail: `102-cli-peak-pick-bridge-qc-reuse/102-VALIDATION.md`.
- [Phase 103 Plan 01, CLOSED PARTIAL 2026-07-28]: D-09 widened `_PPM_PLAUSIBILITY_BOUNDS["13C"]` 230.0 -> 250.0 so the real `C20H32O2-jcamp` HMBC file (legitimate ~234.81 ppm window) reads at all; D-01/D-04 added repeatable `--threshold`/`--snr-floor` `KEY=value` CLI options (bare form byte-identical to the old default). Ran the full, pre-defined 31-cell D-03 knob matrix directly against the real dataset (all 6 `.dx` files, zero read failures via one governed `lucy jcamp` invocation, NOESY skipped per D-06) and found the QC verdict is a genuinely **knob-independent** critical FAIL: every one of the 8 HSQC matrix cells shows the same ~37.9 ppm HSQC correlation within tolerance of the QC gate's compiled-in (and §10-flagged MEDIUM-confidence) 37.86 ppm quaternary shift, so `quaternary_exclusion` cannot pass within the matrix; `hsqc_coverage` (69% vs 80% floor) is additionally capped by a CDCl3 solvent-triplet artifact and a real 1D-13C acquisition-window gap. **Coordinator requested and received a read-only diagnostic** (raw JCAMP header + the untouched sibling Bruker tree's `acqus`/`procs` for `exp6`/`exp7`) before accepting the honest close, confirming the narrow `[-10.14, 110.14]` ppm 1D-13C window is a real, pre-existing dataset property (`exp6`/"narrow" vs `exp7`/"wide", the latter never exported to JCAMP-DX) — the JC-02/WR-04 ppm-axis risk class is explicitly cleared, not just assumed. **v10.1 closes PARTIAL**: JVAL-01 (critical FAIL, matrix exhausted, tracked via **JVAL-F2**) and JVAL-02 (not attempted — no consumable peaks for a fresh CASE session, Task 6 correctly skipped rather than run against empty data). **JVAL-F3** (re-export `exp7`/wide) filed as an additional, explicitly non-sufficient tracked next step. Full detail: `103-end-to-end-validation-c20h32o2-jcamp/103-VALIDATION.md` + `103-01-SUMMARY.md`.

### Key Design Decisions for v10.0

- [v10.0-roadmap]: **Backend = NMRPipe+SMILE, runtime-detected external binary** — never a core `pyproject.toml` dependency, mirrors the `LSDRunner`/`lucy lsd check` precedent exactly. Windows is an accepted, documented WSL2/VM gap (Phase 100), not a blocker.
- [v10.0-roadmap]: **New `nus/` package, sibling of `lsd/`/`webview/`** — pre-CASE "dumb tool"; zero changes to `case.md` or the 5-agent team; the diff to `detection/`, `fragments/`, `lsd/`, `ranking/`, `cli/pick.py` must stay empty (enforceable-by-inspection constraint carried into Phase 97's success criteria).
- [v10.0-roadmap]: **QC gate is its own phase deliverable (Phase 99), not folded into peak-picking** — it is the mandatory automated defense against fabricated cross-peaks silently becoming hard LSD constraints (the milestone's crux risk per research).
- [v10.0 D-04 / Phase 100 close]: **SMILE's ~6.5 GB memory abort is independent of every caller-side knob** (direct-dim size, thread count, `-maxIter`) — characterized as a property of this macOS-arm64 `nusPipe` build, not a lucy-ng defect. RECON-F1 (hmsIST/mddnmr) is the tracked fallback; v10.1's JCAMP data happens to have been produced by `mddnmr` externally, making it the natural complementary path shipped first.
- [Phase 97 Plan 01]: `NusAcquisitionParams.fnmode_f1` validator shares the `REAL_FNMODES`/`COMPLEX_FNMODES`/`VALID_FNMODES` module constants with `nus/schedule.py` (plan 03) so the two never maintain divergent FnMODE allowlists.
- [Phase 97 Plan 01]: Fixture set expanded beyond D-03's original acqus/acqu2s/nuslist trio to also copy `pdata/1/procs`+`pdata/1/proc2s` per RESEARCH.md's SF/OFFSET-live-in-procs correction — otherwise SF/OFFSET fields would have zero fixture coverage.
- [Phase 97 Plan 02]: `read_nus_params` uses nmrglue's low-level `read_acqus_file()`/`read_procs_file()` instead of the monolithic `ng.bruker.read()` — the latter unconditionally requires a `fid`/`ser` binary to determine data shape, which the D-03 test fixtures deliberately omit (metadata-only). The low-level readers parse the identical `acqus`/`acqu2s`/`procs`/`proc2s` files with zero binary dependency, correct for both the fixtures and real not-yet-reconstructed NUS directories.
- [Phase 97 Plan 03]: `read_nus_schedule` uses `ng.bruker.read_nuslist(expdir)` instead of `ng.bruker.read(expdir)["nuslist"]` — same rationale as Plan 02: the latter requires a `fid`/`ser` binary the D-03 fixtures omit. `read_nuslist()` reads the identical file in identical acquisition (never sorted) order with zero binary dependency; FnMODE/TD/NusTD are sourced from `read_nus_params` (Plan 02), keeping exactly one acquisition-parameter parse path.
- [Phase 97 Plan 04]: `NmrPipeSmileBackend.REQUIRED_TOOLS = [nmrPipe, bruk2pipe, nusExpand.tcl]` via `shutil.which`, plus a distinct SMILE-plugin capability probe (`nmrPipe -fn SMILE -help`, fixed arg list, no `shell=True`) — research verified SMILE is an nmrPipe plugin dispatched internally, never a standalone `which()`-able binary (the milestone architecture research's `smileNus` tool name was wrong and is not used anywhere, including comments). `diagnose()` gives 4 distinct states (available/smile_plugin_missing/installed_not_sourced/not_installed) with install-URL hints. `NusBackend` (repo's first `typing.Protocol`) + `get_backend()`/`list_available_backends()` registry expose backends generically for Phase 97-05's CLI and Phase 98's reconstruction pipeline.
- [Phase 98 Plan 02]: `run_stage()`'s all-zero/truncated-data check wraps `nmrglue.fileio.pipe.read()` in try/except and falls back to a raw byte-level all-zero comparison on parse failure — needed because the Plan-01 conftest's fake valid/truncated intermediate fixtures are deliberately not real NMRPipe-format headers, and both raise the identical `nmrglue` `IndexError` when parsed directly (verified empirically). FnMODE 1/2 (QF/QSEQ) `bruk2pipe -yMODE` recipe values are documented in-source as PROVISIONAL (98-RESEARCH.md Assumptions Log A3) pending an implementation-time spike against real exp2 COSY data in Plan 03/05.
- [Phase 98 Plan 03]: Dropped the plan's literal `missing_tools()` hard preflight raise from `convert()`/`reconstruct_indirect()` — this dev machine (and CI) has no `nmrPipe`/`bruk2pipe`/`nusExpand.tcl` on PATH, so a hard preflight raise would make every D-04 mocked-subprocess unit test in `test_reconstruct_chain.py` impossible to pass; `run_stage()` remains the single fail-loud enforcement point (D-01) for every external call. `reconstruct_indirect()` takes an explicit `fnmode: int = 6` keyword (not `params`/`schedule`) to match the Plan-01 test scaffold's already-fixed call signature while keeping `-EA` gating genuinely FnMODE-driven. The QF/magnitude COSY `convert_first` branch sizes bruk2pipe from the sparse `f1_td` (not `nus_td`, since bruk2pipe runs before expansion in that branch) and stays explicitly PROVISIONAL per 98-RESEARCH.md Assumptions Log A1/A3.
- [Phase 98 Plan 04]: `process_direct()`/`process_indirect()` each dispatch their entire nmrPipe verb chain (SP/ZF/FT/PS/POLY/TP) as ONE `nmrPipe` invocation with multiple chained `-fn` blocks — idiomatic NMRPipe multi-verb processing-script usage, not unix-pipe chaining — keeping each stage as ONE `run_stage()`-checked `subprocess.run()` call with zero shell interpretation. Matched the Plan-01 test scaffold's exact ppm-helper names (`ppm_axis_for_dimension()`, `calibrate_against_1d_reference()`) and optional `params` argument over the plan's illustrative interface sketch (same class of deviation as Plan 03's `reconstruct_indirect()` signature match) — `ppm_scale()` is kept as the real 4-argument implementation satisfying the plan's own literal acceptance-grep, with `ppm_axis_for_dimension()` as the tests' imported entry point. `process_indirect()` writes a best-effort `processed_ppm_axis.json` sidecar (raw + calibrated F1 axis) only when `params` carries F1 SF/OFFSET calibration fields.
- [Phase 98 Plan 05]: `NusRunner.reconstruct()` reads params/schedule once, then dispatches `backend.convert()` → `postprocess.process_direct()` (F2+TP) → `backend.reconstruct_indirect()` (SMILE) → `postprocess.process_indirect()` (F1+calib) in strict physical order, with `_resolve_f2_plan()`/`F2Plan` (a thin `magnitude`-flag wrapper over `recipe_for_fnmode()`) implementing the RECON-02 hard gate: it returns `None` (never raises) on an unrecognized FnMODE so `reconstruct()` itself raises the RuntimeError before any subprocess dispatch. F2 phase defaults (`f2_p0=0.0`/`f2_p1=0.0`) are explicitly PROVISIONAL (no manual-verified universal value exists, unlike F1's already-provisional 90.0/0.0 default) — CLI override deferred to Plan 06. Rewrote all three Plan-01 orchestration test stubs (they referenced a non-existent `result.output_file` and used the low-level `mock_run_stage` seam, which cannot distinguish `process_direct()`'s output from `convert()`'s internal bruk2pipe/nusExpand.tcl outputs) to patch at the four-stage-callable boundary instead, per the plan's own Task 1 action text. Same fix applied to the real end-to-end integration test's assertions (`result.processed_spectrum`, still skips cleanly, no `ser` binary added).
- [Phase 98 Plan 06]: `cli/nus.py::reconstruct` mirrors the existing `params`/`schedule` command shape exactly (deferred `NusRunner` import, `Path(expdir).resolve()`, `--format json`); RECON-05 knobs named `--iterations`/`--threshold`/`--virtual-echo`/`--no-virtual-echo` (descriptive lucy-ng names per RESEARCH.md's own recommendation, not SMILE's raw `-maxIter`/`-thresh`/`-EA` flag names), plus D-02 phase-override flags `--f2-p0`/`--f2-p1`/`--f1-p0`/`--f1-p1` defaulting to `NusRunner.reconstruct()`'s own provisional constants (one source of truth, no duplicate hard-coding). Rewrote both Plan-01 `test_cli_reconstruct.py` stubs: the stub guessed `--max-iter` (superseded by the plan's own `--iterations` naming decision) and looked up the SMILE stage by the wrong casing (`"smile"` vs. the real `run_stage("SMILE", ...)` call) — both fixed, plus the CLI-invocation test now copies its fixture into `tmp_path` first (mirrors Plan 05's `_copy_fixture`) so `NusRunner._stage_dir()`'s real `mkdir()`/JSON-sidecar side effects never touch the tracked `tests/fixtures/nus/` tree. Phase 98 (RECON-01..05) is now fully complete.
- [Phase 99 Plan 01]: `QcVerdict`/`QcCheckResult`/`QcReport` mirror `NusReconstructionResult`'s exact Pydantic convention (`ConfigDict`, `to_dict`/`from_dict`, `summary()`); added `violated_checks()`/`critical_violations()` convenience accessors anticipating D-02's critical/soft aggregation Plan 02 implements. The synthetic-clean fixture set (§8-compliant, zero HSQC hits at the 5 quaternary shifts 142.00/135.86/79.35/36.23/37.86, self-consistent edited signs, diagonal-symmetric COSY, no ridge) is the phase's own load-bearing QC-02 PASS-side proof since no real clean C20H32O2 reconstruction exists until Phase 100. Corrected the plan's literal `pytest.importorskip`-at-module-level RED-by-skip instruction to Phase-98's actually-established `@pytest.mark.skip`-per-test convention (real imports inside skipped bodies) after `importorskip` was found to collapse per-test collection into one per-file skip, violating the plan's own individual-collection acceptance criterion.
- [Phase 99 Plan 02]: `nus/qc.py`'s six checks each expose two forms: an internal `check_*(peaks, ref, config)` used by `run_qc_checks()`, plus a short-named standalone wrapper (`quaternary_exclusion`, `qc_check_ppm_calibration`, `signal_to_ridge`, `hsqc_coverage`, `edited_sign_consistency`, `cosy_diagonal_symmetry`) matching Plan 01's already-fixed test-stub call signatures. `QcReferenceData.resolve()`'s D-03 three-tier prot/quaternary resolution never calls `detection.detect_hybridisation()` (confirmed no CH-count field, RESEARCH.md Pitfall 1); tier-3 (no DEPT, no override) returns `passed=False` with an `"insufficient_reference_data"` detail rather than a silent PASS (T-99-03). `hsqc_coverage`'s protonated-carbon reference is derived from the real trusted 1D files in `<peaks-dir>` (deduplicated across overlapping 1D experiments) rather than the hardcoded `GUIDE_S10_C13` list, falling back to the hardcoded list only when no 1D file exists. Any per-file JSON load error in `run_qc_checks()` unconditionally blocks a PASS verdict. QC-02 discrimination proven directly: known-bad fixture verdicts FAIL (quaternary_exclusion + hsqc_coverage + signal_to_ridge all trip critical), synthetic-clean fixture verdicts PASS with zero violated checks.
- [Phase 99 Plan 03]: `nus/bridge.py::build_spectrum2d()` reads a processed `.ft2` via `ng.pipe.read`/`guess_udic`/`uc_from_udic` (mirrors `readers/bruker.py::read_2d()`'s Bruker idiom), preferring the `processed_ppm_axis.json` sidecar's calibrated F1 axis when present; `bridge_peak_pick()` calls `PeakPicker2D.pick_peaks()` unmodified and transforms its raw output into the CASE HSQC/HMBC/COSY schema, with a D-05 additive `"reconstruction"` metadata block (`backend`/`iterations`/`qc_verdict`/`violated_checks`/`thresholds_used`) and D-06 verdict-derived confidence (`confidence_from_verdict()`: PASS→"high", PARTIAL→"low", raises on FAIL). `bridge_peak_pick()` accepts optional `qc_report`/`recon_meta` (both default `None`, emitting an honest `"pending_qc"`/`"UNKNOWN"` placeholder when absent) so Plan 04's pipeline can call it twice — pre-QC to produce peaks for the QC gate to grade, post-QC to rebuild the final confidence-corrected payload — resolving the causal-ordering problem where peaks must exist before QC can grade them. The HARD `cli/pick.py`-byte-unchanged invariant is preserved via `processing/edited_sign.py`, a verbatim importable twin of `cli/pick.py`'s module-private `_detect_multiplicity_edited()`, rather than promoting/exporting from the frozen file. Rewrote both `test_bridge.py`/`test_bridge_metadata.py`'s Wave-0 (Plan 01) stub tests — they called `build_spectrum2d(path, params=None, ...)`/`bridge_peak_pick(path, experiment_type=...)` against a `.ft2` path never written to disk (unpassable as literally written) and expected a `"verdict"` metadata key superseded by Task 2's own `"qc_verdict"` naming — replaced with a real `make_valid_ft2` conftest fixture factory and deterministic synthetic-`Spectrum2D` tests mirroring `test_hmbc_peak_picking_integrity.py`'s established synthetic-peak pattern (same class of Wave-0-stub correction as Phase 98 Plans 03/05/06). HMBC's `suspected_1J_artifact` is conservatively `False` for every bridge-picked peak (present in the schema but not computed — a real 1J-leak flag needs the sibling HSQC list, out of scope for a single per-experiment call).

### Key Design Decisions for v9.3

- [v9.3-roadmap]: **Spectra source = real Bruker data** — BrukerReader/nmrglue renders the actual processed spectrum; picked peaks from `analysis/peaks/*.json` are overlaid on top. This is the QC value: user sees whether peaks were placed correctly relative to the real signals.
- [v9.3-roadmap]: **Bruker-path wiring via `.run_manifest.json`** — `case.md` writes `{"bruker_data_dir": "<abs>", "formula": "<formula>"}` into `analysis/.run_manifest.json` at run-start. The spectra router reads this file. If absent (manual `lucy webview serve`, pre-v9.3 run), spectra tab shows "unavailable" gracefully. No CLI signature change; no `.webview.json` model change.
- [v9.3-roadmap]: **matplotlib OO API only** — `Figure` + `FigureCanvasAgg`; never `matplotlib.pyplot` in any webview module. All matplotlib imports lazy inside `make_router()` per WV-08. `matplotlib>=3.7` added to `[webview]` extra.
- [v9.3-roadmap]: **Reversed ppm axes everywhere** — `ax.set_xlim(ppm_scale[0], ppm_scale[-1])` where `ppm_scale[0]` is the highest ppm (Bruker convention). Both F1 and F2 axes reversed on 2D plots. Shared `_apply_nmr_axes()` helper prevents omission.
- [v9.3-roadmap]: **2D performance** — decimate to ≤512×512 before contouring; threshold-based contour levels (MAD noise floor); mtime-keyed per-router PNG cache; sync `def` route handlers (FastAPI dispatches to thread-pool, never blocks event loop).
- [v9.3-roadmap]: **Markdown log = hand-rolled DOM renderer** — createElement + textContent throughout; never `innerHTML` of server content. Covers the exact CASE-PROGRESS.md subset (## headings, **bold**, `code`, pipe-tables, code fences, --- hr). No CDN, no bundled JS library.
- [v9.3-roadmap]: **SP-02 graceful degradation** — assigned to Phase 95 (first spectra phase, where the "unavailable" pattern for missing raw data is established); carried as a hard acceptance criterion to Phase 96 and recommended acceptance concern for Phase 94 tables.

### Decisions (inherited from v9.2)

Decisions are logged in PROJECT.md Key Decisions table.

- [v9.2-roadmap]: FastAPI + uvicorn shipped as `lucy-ng[webview]` optional extra; core `lucy` CLI stays dependency-free. Frontend is static HTML + vanilla JS — no build toolchain. Server is "dumb" (reads files only, no agent-team coupling).
- [Phase 91]: All fastapi/webview imports in test files are inside test function bodies (WV-08 collect-safety).
- [Phase 91]: Epoch values in timing.jsonl test fixtures are JSON strings matching case.md shell printf %s output.
- [Phase 94 Plan 01]: `tables_analysis_dir`/`tables_iterations_dir` fixtures in `tests/test_webview_api.py` are hand-authored to CONTEXT.md's LOCKED peaks-JSON schema — no on-disk `analysis/` run on this machine currently matches those exact field names (RESEARCH.md Assumptions A1-A5), so no existing file could be used as a template.
- [Phase 94 Plan 01]: TBL-01/02/03 remain Pending in REQUIREMENTS.md — Plan 01 only ships the Wave-0 RED-by-skip test scaffold (`TestTablesEndpoint`, 14 methods); requirements complete only once Plan 02's `tables.py` router makes all 14 pass.
- [Phase 94 Plan 02]: `tables.py` router ships all 5 GET routes (carbon/hsqc/hmbc/cosy/constraints), never-500, docked in `app.py`; `TestTablesEndpoint` (14/14) now GREEN — TBL-01/02/03 complete. Constraints route selects highest numeric `iteration_(\d+)` across family-suffixed dirs (mtime tiebreak, D-02); inventory parser reimplemented webview-local (never imports `cli/lsd.py`, whose validator raises SystemExit).

### Pending Todos

- **[2026-06-25] CASE4 azulene-regiochemistry-enumeration gap** — carried seed; not in v10.1 scope. See `.planning/todos/pending/2026-06-25-case4-azulene-regiochemistry-enumeration-gap.md`.
- ✅ RESOLVED 2026-11-23 (`6e32c5a`, defaults removed). **[2026-07-31] PROV-01 behaviour decision** — should `DEFAULT_QUATERNARY_SHIFTS` remain a library default at all? Options recorded in the todo (drop it / require an explicit per-sample override / warn loudly when used). Gates behaviour, so it is a user call, not an agent call. See `.planning/todos/pending/2026-07-31-prov-01-guide-hypothesis-treated-as-ground-truth.md`.
- **[2026-08-10] Spec `49057ef` awaits review** — budget-forced ranking for CASE runs, with its expected benefit downgraded after being verified negative.
- **[2026-07-28] Infographic deck refresh** — `docs/infographics/` missed the v10.1 close (last touched 2026-07-09). CLAUDE.md names this recurring milestone-close maintenance; rebuild via `docs/infographics/build.py`, never `deck.html`.
- **RECON-F1** — hmsIST/mddnmr fallback backend for in-lucy-ng NUS self-reconstruction (tracked from v10.0 close). Not in v10.1 scope (JCAMP ingestion is complementary, not the fallback itself), but noted as the natural next reconstruction-side step given `C20H32O2-jcamp` was itself produced by `mddnmr`.
- **JVAL-F2** (tracked from Phase 103 PARTIAL close) — ⚠ **MIS-SCOPED, needs re-writing before it is worked on.** As filed it reads "real-data recalibration of the 2D noise/threshold model and/or the QC gate's quaternary-override mechanism". The PROV-01 re-analysis (2026-08-02) invalidated that premise: 37.86 ppm is a **CH**, so `quaternary_exclusion` was correctly reporting a wrong *input assumption*, not a mis-tuned noise model. The substantive replacement is a **formula-balance check** (carbon count + H balance against the molecular formula — a hard fact) instead of grading a derived quantity against a supplied shift list. Note `.planning/REQUIREMENTS.md` no longer exists (git-rm'd at the v10.1 close); the surviving record is the v10.1 archive plus the PROV-01 todo.
- **JVAL-F3** (tracked from Phase 103 PARTIAL close) — re-export `exp7`/wide as JCAMP-DX into `C20H32O2-jcamp` to complete the §10 1D-13C coverage gap; explicitly would NOT by itself fix `quaternary_exclusion` (JVAL-F2's job). See `.planning/REQUIREMENTS.md` § Future Requirements.
- **[2026-06-30] Ranking tests hard-fail without the HOSE generator** — broader than the name: on 2026-09-23 it accounts for **42** failures (`test_ranking` 21, `test_prediction` 20, `test_lsd_runner` 1), all `ImportError: hosegen package not installed`. Identical with and without the 2026-09-21 changes. See `.planning/todos/pending/2026-06-30-ranking-tests-hardfail-without-hosegen.md`.
- **[2026-09-21, no todo file yet] `CliRunner(mix_stderr=…)` breaks under the installed Click** — **27 tests** (`test_cli_jcamp` 24, `test_pylsd_cli` 2, `test_cli_dereplicate` 1) fail with `TypeError: CliRunner.__init__() got an unexpected keyword argument 'mix_stderr'`. Newer Click removed the parameter; a test-side fix, not a product bug.
- **[2026-09-09] `top_smiles` regexp** in `tests/case-benchmark/blind_case_run.sh:133` truncates at the first `)` — see § 9. Fix between chunks.
- **[2026-09-09] Harden the sanitiser and build the constraint-traceability check** — the two proofs the publication needs; see Operator Next Steps.

### Blockers/Concerns

**Concerns added 2026-09-23:**

- **Blindness of four datasets is compromised** — CASE265 and the three baseline datasets
  CASE86/87/93 had their identities in the public repository before being run (§ 9). Report
  them separately; do not count them as blind.

- **The compute host's package manager is stuck** — `linux-image-7.0.0-30-generic` and three
  related packages have been half-configured since 2026-08-21 (an automatic kernel upgrade
  whose post-install step cannot build the NVIDIA 550.163.01 DKMS module). Every `apt`
  invocation reports the error, and security updates have not been going through since.
  Not caused by this project; not fixed; wants a quiet slot without a benchmark running.

- **URZ storage is not usable yet** without putting the user's personal password on a
  multi-root host (§ 10).

None blocking further work. v10.1 milestone closed PARTIAL: JC-01..04/JCLI-01..02
(Phases 101-102) fully shipped; JVAL-01/JVAL-02 (Phase 103) partial, with **JVAL-F2**
and **JVAL-F3** tracked as the named next steps (see Pending Todos above).

**Corrected 2026-08-25:** this paragraph previously ended "Milestone-close bookkeeping
(`/gsd-complete-milestone`, infographic-deck refresh) is a separate command, not yet run."
That was half true and had gone stale. Verified:

- `/gsd-complete-milestone` **did run** on 2026-07-28 — tag `v10.1` exists locally *and* on
  origin, `.planning/milestones/v10.1-{ROADMAP,REQUIREMENTS}.md` are archived, RETROSPECTIVE
  and PROJECT.md were updated, `REQUIREMENTS.md` git-rm'd.

- The **infographic-deck refresh did not run** — `docs/infographics/` was last touched
  2026-07-09. That half is still outstanding.

⚠ **JVAL-F2's description in the Deferred table is mis-scoped** — see § Post-Milestone
Validation Work, item 2. Its premise ("recalibrate the noise model") was invalidated by the
PROV-01 re-analysis: 37.86 ppm is a CH, so the gate was reporting a wrong input assumption.

### Quick Tasks Completed

| # | Description | Date | Commit | Directory |
|---|-------------|------|--------|-----------|
| 261006-iob | Open-weight model (Qwen) harness options for the AILSA skill; reply draft to collaborators | 2026-10-06 | ca46432 | [261006-iob-open-weight-model-qwen-harness-options-f](./quick/261006-iob-open-weight-model-qwen-harness-options-f/) |
| 261013-knr | CSP5 vs the current COCONUT 13C predictions (sample) and a held-out NMRShiftDB2 set | 2026-10-13 | 75dc9a2 | [261013-knr-csp5-13c-comparison-on-coconut](./quick/261013-knr-csp5-13c-comparison-on-coconut/) |
| Phase 105 P09 | 22min | 2 tasks | 12 files |
| Phase 107 P01 | 15min | 2 tasks | 6 files |
| Phase 107 P02 | 25min | 3 tasks | 4 files |
| Phase 107 P06 | 55min | 3 tasks | 4 files |
| Phase 107 P08 | multi-session | 2 tasks | 4 files |
| Phase 108.1 P02 | 75min | 2 tasks | 4 files |
| Phase 108.1 P01 | 35min | 3 tasks | 11 files |
| Phase 108.1 P03 | 25min | 2 tasks | 8 files |
| Phase 108.1 P04 | 35min | 3 tasks | 10 files |
| Phase 108.1 P06 | 15min | 2 tasks | 4 files |
| Phase 108.1 P08 | 25min | 2 tasks | 7 files |
| Phase 108.1 P09 | 50 min | 3 tasks | 6 files |
| Phase 108.2 P03 | 25min | 3 tasks | 8 files |
| Phase 108.2 P04 | 20min | 3 tasks | 6 files |
| Phase 108.2 P05 | 50min | 2 tasks | 2 files |
| Phase 108.2 P06 | 40min | 3 tasks | 1 files |
| Phase 108.2 P07 | 70min | 2 tasks | 0 files |
| Phase 108.2 P09 | 75min | 3 tasks | 0 files |
| Phase 108.2 P11 | 85min | 3 tasks | 0 files |
| Phase 108.2 P12 | 25min | 2 tasks | 0 files |
| Phase 109 P03 | 25min | 2 tasks | 6 files |
| Phase 109 P05 | 25min | 2 tasks | 3 files |
| Phase 109 P08 | 25min | 2 tasks | 3 files |
| Phase 109 P09 | 20min | 2 tasks | 4 files |
| Phase 109 P15 | 35min | 2 tasks | 6 files |
| Phase 109 P25 | 20min | 2 tasks | 4 files |
| Phase 109 P30 | 11h30m | 2 tasks | 2 files |
| Phase 109 P34 | 1h | 2 tasks | 1 files |
| Phase 109 P35 | 1h | 2 tasks | 1 files |

### Strategic Reference

See `background/sherlock-analysis.md` for full Sherlock vs lucy-ng comparison. v9.0 closed the end-to-end mechanism gap; v9.1 closed the three "clean-but-wrong" defect classes. v9.2 adds live observability; v9.3 deepens the inspector with spectra and data tables. v10.0 closes (partially — PORT shipped, VAL blocked) the NUS 2D reconstruction gap that timed out the first C20H32O2 CASE run. v10.1 opens a complementary, no-external-binary ingestion path (JCAMP-DX) that decouples CASE from the SMILE blocker entirely, and itself closes PARTIAL at Phase 103 (JVAL-01/JVAL-02, tracked via JVAL-F2/JVAL-F3) — mirroring v10.0's own honest-partial-close shape.

Key v9.0 constraint (still in force): SYME and DEFF NOT are lucy-ng abstractions. Native LSD-3.4.9 commands are: MULT, LIST, PROP, BOND, COSY, HMBC, ELIM, DEFF, FEXP, HSQC, ELEM.

## Session Continuity

Last session: 2026-12-15T10:35:27.594Z
settled). Previously, 2026-10-01 — the Opus-5 re-run finished (102/102, 2026-09-29), all four
arms regraded, final figures published in `docs/BENCHMARK.md` and the README (§ 9).
Milestone v11.0 AILSA Rename is open (Phases 104–107, none started); the gate on Phases 106
and 107 — "not before the re-run has finished" — is lifted.
Resume with: `/gsd-execute-phase 104` for Plan 02 (the NUTMEG table was delivered 2026-10-02).

---
*Last updated: 2026-10-01 — benchmark closed out: whole benchmark on Opus 5 177/256 = 69.1 %
rank 1 (76.6 % of reported runs), paired vs 4.8 67 : 40 on 102 datasets, 30 : 3,
p = 1.4·10⁻⁶. Holiday ceiling repaid (70 → 30, 2026-09-29); watchdog start script fixed
to make launchd retry after `kickstart -k`.*

*Previous: 2026-09-23 — reconciliation after two weeks of drift; corrected the 4.8 baseline
(21.8 % → 39.2 %, grader artefact) and removed six compound identities from this public file.*

## Operator Next Steps

*Superseded 2026-10-12 — see "Resume here" under Current Position. The list below is the 2026-10-01 state.*

*Rewritten 2026-10-01.* The re-run is complete and the benchmark figures are final (§ 9).

1. ~~**NUTMEG assignment table**~~ — **delivered 2026-10-02** to the `qm-nmr-calc` session
   (`~/Dropbox/develop/nutmeg-validation-private/`, Mac only, never on Sheldon or in a repo):
   162 solved datasets, per-atom 13C/1H reconstructed from the runs' LSD constraints.

2. **Milestone v11.0 AILSA Rename** — Phases 104 (package/CLI) → 105 (docs) → 106 (skill
   system) → 107 (repository and hosts). `/gsd-plan-phase 104`.

3. **Harden the sanitiser** — normalise experiment directory names, discover tokens from
   title prose and `$TI` as well as `$NAME`, and fail a post-sanitisation check when the
   known compound name still appears anywhere in the tree, directory names included.

4. **Build the constraint-traceability check** — every constraint in the `compound.lsd`
   files traced to a measured observation. With step 3 it is what the publication needs.

5. **Examine the large-molecule failures** — 21 of the 34 large datasets run on both models
   are solved by neither; which compound classes, and is the truth ever generated. Candidate
   subject of the next functional milestone, with the faulon-ng bridge as the first lead.

6. Smaller items: the `top_smiles` regexp (`blind_case_run.sh:133`); why CASE67 ran 13.5 h
   past a 3 h deadline; ~~the `mix_stderr` test failure~~ (`de3f871`); ~~PROV-01's behaviour
   decision~~ (`6e32c5a`);
   re-scoping JVAL-F2; spec `49057ef`; the stale infographic deck (folded into Phase 105);
   the P203 ingestion (CASE265 not blind); the scan-retry fix; tags `v4.0`/`v5.0`.
