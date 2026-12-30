# Eigenbetrieb und spätere Kundenauslieferung

Stand 30. Dezember 2026. Der erste Einsatz ist auf eigener Infrastruktur geplant.
Die spätere Auslieferung von Images an Kunden ist separat zu bewerten. Dieser
Ablauf erzeugt interne Prüfunterlagen. Er veröffentlicht keine Inhalte und
erteilt keine rechtliche oder betriebliche Freigabe.

## Vorbereitete Rückfragen zur späteren Auslieferung

Beide englischen Entwürfe sind unversandt. Die Kontaktwege wurden am
30. Dezember geprüft. Die Absenderrolle „The Collabio team“ ist ein Vorschlag.
Vor Versand Absender, Wortlaut und Empfänger bestätigen. Keine internen
Berichte, Kundeninformationen, Schlüsseldateien oder Archive beilegen.

| Entwurf | Kontakt und Zweck | Wann die Rückfrage beantwortet ist |
| --- | --- | --- |
| [Alpine](inquiries/alpine.txt) | Öffentliche [Entwicklerliste](https://lists.alpinelinux.org/~alpine/devel) für die vier [Paketfragen](WEBP_AND_FONT_EVIDENCE_2026-12-18.md#alpine-quellen). Auch die Absenderadresse kann im Archiv erscheinen. | Für alpine-release, alpine-keys und krb5-conf liegen zuordenbare Urhebervermerke oder belastbare Verweise vor. Für den aus update-ca.c gebauten Helfer sind Dateilizenz und Urheber geklärt. |
| [GUST](inquiries/gust.txt) | Bogusław Jackowski ist in allen sechs Familien-READMEs des [CTAN-Pakets](https://ctan.org/pkg/tex-gyre) als Kontakt genannt. Die Zustellbarkeit wurde nicht geprüft. | Der Umfang der 21 eingebetteten OTF-Dateien, die 49 Manifestabweichungen, die Quellen der 13 Type-1-Referenzen sowie Hinweise für Pixelausgabe und Weitergabe sind getrennt beantwortet. |

Die genauen Stände stehen im [Schrift- und Paketvergleich](WEBP_AND_FONT_EVIDENCE_2026-12-18.md)
und in den Entwürfen. Eingang und Herkunft einer Antwort im internen
Vorgang dokumentieren. Pro Frage Fundstelle, betroffene Version, nötige
Beilage und verbleibende Unsicherheit erfassen. Im Repository nur auf den
Vorgang verweisen. Die für die jeweilige Betriebs- oder Lieferform zuständige
Person dokumentiert die Entscheidung separat.

## Was wird weitergegeben?

| Nutzung | Aktueller Prüfauftrag | Nachweis |
| --- | --- | --- |
| Eigener Betrieb | Tatsächlich an Browser gelieferte Bestandteile, ausgegebene Dokumente, Schriftteile und Grafiken prüfen. Rechte für Netzwerkzugriff je Komponente berücksichtigen. | Browserlink »Lizenzen des Editors«, `/office/licenses`, Hash des Editor-Bundles und zugehörige Hinweise. |
| Betrieb für Dritte | Zusätzlich Vertragspartner, Betreiber, etwaige Kopien bei Dienstleistern, Mandantengrenzen und Zugriff auf Ausgaben dokumentieren. | Freigabe des konkreten Betriebsmodells, der eingesetzten Dienste und der zugänglichen Funktionen. |
| Installation beim Kunden | Je Produktvariante alle ausgelieferten Images, Installer, Begleitsoftware und Daten erfassen. Quellen, Änderungen, Buildanweisungen, Hinweise und Austauschmöglichkeiten prüfen. | Separat zusammengestelltes und geprüftes Lieferpaket mit Empfängerkreis, Versionsstand, Digests, dokumentierter Lizenzwahl und verantwortlicher Person. |

Bei der Prüfung sind einzelne Bedingungen wichtig. Die [MIT-Lizenz](https://spdx.org/licenses/MIT.html)
behandelt die Beibehaltung von Urheber- und Lizenzhinweisen. Für veränderte
AGPL-Programme mit Netzwerkzugriff ist unter anderem [Abschnitt 13](https://spdx.org/licenses/AGPL-3.0-only.html)
zu prüfen. Das ist eine Prüffrage für den tatsächlichen Betrieb einschließlich
separater Dienste. Die Nennung ist kein AGPL-Befund für die drei Images.

Für weitergegebene Binärdateien sind beispielsweise die Regeln zu Quelltext
und Buildskripten in [GPL v2, Abschnitt 3](https://spdx.org/licenses/GPL-2.0-only.html),
die Vorgaben für kombinierte Werke und Austauschbarkeit in
[LGPL v2.1, Abschnitt 6](https://spdx.org/licenses/LGPL-2.1.html) und die
[Hinweise der Mozilla Foundation zur MPL](https://www.mozilla.org/en-US/MPL/2.0/FAQ/)
relevant. Die Beurteilung hängt vom konkreten Werk und der jeweiligen Fassung ab.

## Automatische Prüfungen

Der PR-Lauf prüft Runtime, Vorschau und Decoder einzeln. Der Tag-Lauf prüft
die vorgesehenen Veröffentlichungsziele Runtime und Vorschau. Die Sammlung
erfolgt vor dem Registry-Zugriff über `tools/image_evidence.sh` in den
eingefrorenen Images ohne Netzwerk. Das Hilfsprogramm `tools/image_notices.py`
liest Lizenzdateien der installierten Python-Pakete, die Editor-Hinweise,
die LibreOffice-Änderungsinformationen und die PSCat-Hinweise. Es importiert
keine der untersuchten Bibliotheken. Die Rohdateien verbleiben im privaten
Arbeitsverzeichnis. CI speichert im Feld `distribution` der Lizenzberichte
Hashwerte, Paketnamen, den Nachweis der Editor-Abhängigkeiten und verbleibende
Prüfpunkte. Fehlende Editor-Einträge oder fehlende Pflichtbeilagen brechen
die Prüfung ab.

Für Linux-Wheels werden die installierten Dateien mit den Endungen `.so`,
`.so.*` und `.a` dem jeweiligen Paket zugeordnet. Die Dateihashes müssen
mit der installierten `RECORD`-Liste übereinstimmen. Das gilt auch für die
erfassten Lizenzdateien, die Wheel-Metadaten und die mitgelieferten
Stücklisten. Unbekannte oder mehrfach erfasste native Dateien brechen den
Lauf ab. Der CI-Bericht enthält unter `distribution.native_wheels` den
Hash der privaten Liste und die Anzahlen der Pakete und nativen Dateien.
Die installierte Liste allein ist kein unabhängiger Herkunftsnachweis.

Die Zuordnung der Editor-Komponenten entspricht der Produktionsauswahl im
Frontend-Build. Die Liste kann auch Pakete umfassen, deren Code der Bundler
entfernt hat. Die Prüfung kontrolliert die Paketüberschriften. Inhalt,
Vollständigkeit und anwendbare Varianten der Texte sind separat zu prüfen.

## Interner Nachbau auf dev001

Die Arbeitsstation steuert ausschließlich. Auf dev001 gelten
`/home/extern/AGENTS.md`, Projekt `collabio`, die Vorprüfungen der laufenden
Projekte, Container und Ports sowie `build.lock` vor `docker.lock`. Einen
isolierten Stand des geprüften Commits unterhalb von `/home/extern/collabio`
verwenden. Der gemeinsame Arbeitsbaum kann separat synchronisierte Änderungen
enthalten. Keine produktiven Daten, Docker-Sockets, SSH-Verzeichnisse oder
Zugangsdaten in die Sammler einhängen.

1. Alle drei geprüften Image-IDs und gespeicherten Konfigurationen festhalten.
   Zu jeder ID die Ausgaben von `tools/image_license_inventory.py` und
   `tools/image_notices.py IMAGE_NAME` mit dem Python des jeweiligen Images in
   separaten netzlosen Compose-Läufen erfassen. Als `IMAGE_NAME` jeweils
   `runtime`, `preview-renderer` oder `office-image-decoder` verwenden.
   Die Dateien heißen `<Name>-inventory.json` und `<Name>-notices.json`.
   Die privaten Trivy-Berichte gemäß [Lieferkette](SUPPLY_CHAIN.md) ergänzen.
   Für jedes Image ein Unterverzeichnis mit dem Image-Namen anlegen, dort
   `<Name>.image-id`, `<Name>.config-id` und `collabio-<Name>.cdx.json`
   ablegen und `tools/scan_evidence.py QUELLE ZIEL NAME` im Qualitätscontainer
   ausführen. Die Datei `SHA256SUMS` je Ziel mit dem vertrauenswürdigen
   Prüflauf abgleichen. Nur Rohdaten und Berichte desselben Builds verwenden.
2. Drei private Verzeichnisse mit Modus 0700 für die Nachweise, den Cache
   und die Ausgabe anlegen. Die folgenden Variablen auf absolute Pfade
   unterhalb des isolierten Prüfstands setzen. Die Ausgabe muss neu sein.
   Der Cache darf nur von der prüfenden Person beschreibbar sein. Für den
   ersten Abruf benötigt der Sammler die Git-Historie von Alpine 3.24.
   Das Auschecken oder Ausführen von APKBUILD ist nicht erforderlich.

```bash
export SUITE_RUNTIME_UID="$(id -u)" SUITE_RUNTIME_GID="$(id -g)"
# REVIEW_ROOT bezeichnet ein neues Verzeichnis unter /home/extern/collabio/tmp
export DISTRIBUTION_EVIDENCE="$REVIEW_ROOT/scans"
export DISTRIBUTION_CACHE="$REVIEW_ROOT/cache"
export DISTRIBUTION_OUTPUT="$REVIEW_ROOT/output"
review=(docker compose -p collabio -f docker/distribution.compose.yml)
"${review[@]}" build distribution-fetch
"${review[@]}" run --rm --no-deps -T distribution-fetch git clone --no-checkout --no-tags \
    --single-branch --branch 3.24-stable https://github.com/alpinelinux/aports.git /cache/aports
"${review[@]}" run --rm --no-deps -T distribution-fetch
sha256sum "$DISTRIBUTION_CACHE/materials/inputs.json"
```

3. Vor der Offline-Prüfung die Prüfsumme des Index unabhängig im internen
   Prüfprotokoll sichern und als `INDEX_SHA256` übernehmen. Der netzlose
   Sammler liest nur verzeichnete Dateien, prüft erneut die Digests und
   erstellt `review/` im Ausgabeverzeichnis. Bei einem Fehler eine neue
   Ausgabe verwenden. Ein Teilverzeichnis ohne vollständiges Prüfprotokoll
   ist kein Nachweis.

```bash
"${review[@]}" run --rm --no-deps -T distribution-review "$INDEX_SHA256"
(cd "$DISTRIBUTION_OUTPUT/review" && sha256sum -c SHA256SUMS && sha256sum SHA256SUMS)
```

4. Die bearbeitbaren Schriftquellen und die verschachtelten Texte für NSPR,
   NSS und SQLite als getrennte Ergänzung sammeln. Die festgelegten Git-Tags
   werden gegen die erwarteten Commits geprüft. Die Dateinamen der SFD-Quellen
   werden mit den Namen der installierten TTF-Dateien verglichen. Die TTF-Bytes
   müssen in den verifizierten Binärarchiven enthalten sein. Das Ergebnis
   dokumentiert `rebuilt_fonts_verified: false`, bis ein separater Nachbau
   nachgewiesen ist. Bei mehrfach genutztem Cache zählt nur die im
   geprüften Index enthaltene Revision. Zwei Revisionen desselben
   Quellpakets im Index führen zum Abbruch. Für die Ergänzung ist je
   Durchlauf ein neues Ausgabeverzeichnis erforderlich.

```bash
"${review[@]}" run --rm --no-deps -T distribution-fetch python -B \
    tools/distribution_supplement.py /cache /evidence "$INDEX_SHA256" /cache/supplement
(cd "$DISTRIBUTION_CACHE/supplement" && sha256sum -c SHA256SUMS && sha256sum SHA256SUMS)
```

5. Für die nativen Wheel-Dateien den folgenden Vergleich durchführen.
   Dafür werden die neu erfassten privaten Daten aller drei Images benötigt.
   Ältere Nachweise ohne `native_wheels` bleiben historische Belege.
   Der Abruf wählt das Original-Wheel anhand von Paket, Version und
   Plattformkennung aus und verlangt einen Treffer in den Projekt-Lockfiles.
   Nur Rust-Registry-Pakete mit eindeutiger SHA-256-Angabe aus den geprüften
   Stücklisten werden vom festgelegten Crates-Server geladen. Die Offline-Prüfung
   liest die Archive als Daten, gleicht die Dateien erneut ab und erstellt
   eine eigene Ausgabe unter `wheels/`. Die Prüfsumme des Manifests separat
   sichern und mit dem Ergebnis des Prüflaufs vergleichen.

```bash
"${review[@]}" run --rm --no-deps -T distribution-fetch python -B \
    tools/distribution_wheels.py /evidence /cache/materials/wheels
"${review[@]}" run --rm --no-deps -T --entrypoint python distribution-review -B \
    tools/distribution_wheels.py /evidence /inputs/wheels --offline-output /out/wheels
(cd "$DISTRIBUTION_OUTPUT/wheels" && sha256sum -c SHA256SUMS && sha256sum SHA256SUMS)
```

   `native-wheels.json` verknüpft Images, Wheels, Dateihashes, Rust-Archive
   und Hinweisdateien. `vendor-sboms.json` enthält die unbearbeiteten Angaben
   der Hersteller in zusammengefasster JSON-Form. Einzelne Einträge können
   optional oder nur für den Build erforderlich sein. Der separate
   Detailvergleich ordnet die sieben lokalen Rust-Komponenten dem
   Cryptography-Quellstand zu. Hinweise unter `texts/` sind
   Textkandidaten. Auch eine Autorenliste allein kann einen Treffer ergeben.
   Die Original-Wheels gehören ausschließlich in die interne Prüfung.
   Bei Pillow enthält `removed_from_installation` die sieben im separaten
   Build entfernten Dateien. Den Hash des Original-Wheels, beide
   Dateilisten und `PILLOW-CHANGES.txt` zusammen prüfen. Die ursprüngliche
   Herstellerstückliste erfasst auch die entfernten Dateien. Die
   [aktualisierte Prüfung](PILLOW_AND_FONTS_2026-12-17.md) beschreibt den
   Vergleich der Image-Schichten und die Grenzen der Aussage.

6. Die drei Manifest-Hashes getrennt sichern. Die Prüfung beginnt mit
   `review.json`. `notices.json` ordnet Quelldateien den Originalbytes unter
   `texts/<SHA-256>` zu. Die Browserhinweise stehen zusätzlich in
   `EDITOR_NOTICES.txt`. `sources/` enthält Vorlagen, Patches und Archive,
   `build/` die lokalen Buildanweisungen und Sperrdateien. In `evidence/`
   liegen die zugehörigen Stücklisten, Paketbestände und bereinigten Berichte.
   Die Unterlagen intern aufbewahren. Rohberichte, interne Pfade, ungeprüfte
   Builddateien und kommerzielle Projektbestandteile vor jeder Kundenausgabe
   gesondert bewerten.

## Alpine-WebP und Mono-Konturen nachprüfen

Der [Befund vom 18. Dezember](WEBP_AND_FONT_EVIDENCE_2026-12-18.md) nutzt
die unveränderte Vorschau vom Vortag. Der Offline-Vergleich verlangt
genau das gesicherte Docker-Archiv, den damaligen Schriftbericht und
die zugehörigen Quell- und Exportdateien. Für eine andere Version zuerst
die Eingaben und Abhängigkeiten neu ermitteln. Die Zusatzprüfung
ersetzt keine erneute Erfassung eines geänderten Images.

Im geprüften Quellbaum auf dev001 unter den vorgeschriebenen Sperren
und nach der Projekt-, Container- und Portprüfung ausführen. Die
Vergleichsdateien verbleiben im privaten Projektverzeichnis.

```bash
umask 077
export SUITE_RUNTIME_UID=$(id -u) SUITE_RUNTIME_GID=$(id -g)
base=/home/extern/collabio/tmp/pillow-20261217-98ea5399/release
export MATERIAL_INPUT="$base/out" MATERIAL_EXTRA="$base/out/references"
export MATERIAL_OUTPUT=$(mktemp -d "$base/system-repeat.XXXXXXXX")
mat=(docker compose -p collabio -f docker/materials.compose.yml)
"${mat[@]}" build material-review
"${mat[@]}" run --rm --no-deps -T --entrypoint /usr/bin/python3 \
    -v "$base/results:/previous:ro" -v "$base/scans/preview-renderer.tar:/preview.tar:ro" \
    material-review -B tools/preview_system_review.py
```

In `system-review/review.json` stehen die ELF-Verknüpfungen, Hashes
der drei WebP-Hinweise, fehlende Manifestnamen und abweichende
Konturpunkte. Der Test reagiert auf ungeklärte Mono-Abweichungen mit
einem Fehler. Der Rastervergleich verwendet die FreeType-Version des
ursprünglichen Vorschau-Images. Die Image-ID vor dem Start mit dem
[Betriebsprotokoll](DEV001_OPERATIONS_LOG.md#2026-12-18-alpine-webp-and-fonts)
vergleichen und bei einem Unterschied abbrechen.

```bash
tag=collabio/review-preview:20261217-pillow
test "$(docker image inspect -f '{{.Id}}' "$tag")" = \
    "$(cat "$base/scans/preview-renderer/preview-renderer.image-id")" || exit 1
docker compose -p collabio -f "$base/src/docker-compose.yml" -f "$base/review.yml" \
    run --rm --no-deps -T --user "$SUITE_RUNTIME_UID:$SUITE_RUNTIME_GID" \
    -v "$base/results/test-fonts:/fonts:ro" --entrypoint python \
    preview-conversion-engine-smoke -I - < tools/mono_raster_probe.py \
    > "$MATERIAL_OUTPUT/system-review/rasters.json"
```

Die beiden SHA-256-Werte je Schnitt in `rasters.json` müssen mit
`original_sha256` und `built_sha256` in `$MATERIAL_INPUT/fonts.json`
übereinstimmen. Für den Nachweis der Laufzeitabhängigkeit nur einen
separaten Einmalcontainer verwenden. Das gesicherte Image bleibt
unverändert. Kein Austausch von Bibliotheken in laufenden Containern.

## Vergleich der reduzierten Office-Images

Für den [Stand nach der Reduktion](PILLOW_AND_FONTS_2026-12-17.md) die
aktuellen Ausgaben aus den Schritten 3 bis 5 getrennt von älteren
Beständen unter `review/`, `supplement/` und `wheels/` bereitstellen.
Die drei Manifest-Hashes vor Beginn mit dem
[Betriebsprotokoll](DEV001_OPERATIONS_LOG.md#2026-12-17-pillow-codecs-and-font-sources)
vergleichen. Zum Prüfen aller Schichten das mit der jeweiligen Image-ID
gesicherte Docker-Archiv verwenden. Jede in `manifest.json` referenzierte
Schicht separat als Tar-Daten lesen. Für die Dateien unter
`site-packages/PIL/` und `site-packages/pillow.libs/` die Liste
gegen `REMOVED` aus `tools/pillow_profile.py` und die aktuelle
`native_wheels.pillow.binaries`-Erfassung prüfen. Keine Dateien aus
Schichten ausführen. Ein Vergleich allein mit dem sichtbaren Dateisystem
würde eine spätere Löschung in einer weiteren Schicht übersehen.

Für die Schriftprobe die drei Referenzen aus `references/` des
geprüften Privatarchivs verwenden. Der eingehängte Quellbaum und alle
Eingaben bleiben schreibgeschützt. Im isolierten Checkout auf dev001
gelten die Koordinationsregeln auch für diese Wiederholung.

```bash
umask 077
export SUITE_RUNTIME_UID=$(id -u) SUITE_RUNTIME_GID=$(id -g)
base=/home/extern/collabio/tmp/pillow-20261217-98ea5399/release
export MATERIAL_INPUT="$base/out" MATERIAL_EXTRA="$base/out/references"
export MATERIAL_OUTPUT=$(mktemp -d "$base/font-repeat.XXXXXXXX")
mat=(docker compose -p collabio -f docker/materials.compose.yml)
"${mat[@]}" build material-review
"${mat[@]}" run --rm --no-deps -T --entrypoint /usr/bin/python3 material-review -B - <<'PY'
import json, sys
from pathlib import Path
sys.path.insert(0, "tools")
from distribution_detail import verify, decoder_fonts
from distribution_fonts import rebuild
base, extra, target = Path("/materials"), Path("/extra"), Path("/out")
index = json.loads(Path("tools/materials-20261217.json").read_bytes())
for name in ("tex-gyre.zip", "urw.tar.gz", "twemoji.ttf"):
    verify(extra / name, index[name]["sha256"])
s = json.loads((base / "supplement/supplement.json").read_bytes())
if s["images"] != json.loads((base / "review/review.json").read_bytes())["images"]:
    raise ValueError("Mixed image sets")
fonts = rebuild(base / "review/sources", base / "supplement", s["fonts"], target / "test-fonts")
decoder = decoder_fonts(base / "review/sources", extra, fonts)
if not all(row["identical"] for row in decoder.values()):
    raise ValueError("Changed decoder fonts")
report = dict(images=s["images"], preview=fonts, decoder=decoder, status="review_required")
(target / "fonts.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
PY
```

In `fonts.json` die Werte von `changed_widths` vor und unter
`width_trial` nach dem Gegenversuch getrennt bewerten. Der Vergleich
schreibt den Gegenversuch nur in den Arbeitsspeicher. Die neu erzeugten
TTF-Dateien unter `test-fonts/` sind die unveränderten Exporte.

## Historische Detailprüfung vor der Reduktion von Pillow

Der [Befund](EMBEDDED_MATERIALS_2026-12-17.md) gilt für die drei im
[Betriebsprotokoll](DEV001_OPERATIONS_LOG.md#2026-12-17-embedded-materials)
festgehaltenen Images vor dem Entfernen von AVIF und WebP. Für die
ursprüngliche Fassung der Messung den Werkzeugstand `b00c68b9` verwenden.
Die damaligen drei Manifestwerte und 41 nativen Dateien sind absichtlich
fest vorgegeben. Neuere Nachweise getrennt aufbewahren. Auf dev001 die Koordinationsregeln und
Sperrreihenfolge einhalten. Als Eingabe die bereits geprüften Verzeichnisse
`review/`, `supplement/` und `wheels/` verwenden. Die 26 Ergänzungen
liegen im privaten Archiv unter `detail/sources/`. Vor Wiederverwendung
den Archivhash mit dem Betriebsprotokoll vergleichen. Für eine Wiederholung
im isolierten Quellbaum mit frischem Ausgabeverzeichnis gilt

```bash
umask 077
export SUITE_RUNTIME_UID=$(id -u) SUITE_RUNTIME_GID=$(id -g)
export MATERIAL_INPUT=/home/extern/collabio/tmp/wheels-20261217-4307aa43/alpine/out
base=/home/extern/collabio/tmp/materials-20261217-87b8f264
export MATERIAL_EXTRA="$base/final/results/detail/sources"
export MATERIAL_OUTPUT=$(mktemp -d "$base/repeat.XXXXXXXX")
mat=(docker compose -p collabio -f docker/materials.compose.yml)
"${mat[@]}" build material-review
"${mat[@]}" run --rm --no-deps -T material-review </dev/null
(cd "$MATERIAL_OUTPUT/detail" && sha256sum -c SHA256SUMS && sha256sum SHA256SUMS)
```

Zur erneuten Beschaffung die [Liste](../../tools/materials-20261217.json)
als Datensatz lesen. Die HTTPS-Dateien über den isolierten
`distribution-fetch` beziehen. Die Git-Einträge benennen Repository,
Commit und die Argumente für `git archive` im Tar-Format oder `git show`.
Keine Befehle aus Datenfeldern ausführen. Für die drei JSON-Dateien die
Image-ID jeweils mit `review/evidence/<Name>/<Name>.image-id` vergleichen.
Im unveränderlichen Image über einen eigenen Compose-Einmaldienst mit
`network_mode: none`, `read_only: true`, `cap_drop: [ALL]` und
`no-new-privileges` ohne Host-Mounts das Skript
[`image_alpine_evidence.py`](../../tools/image_alpine_evidence.py) an
`python -I -B -` übergeben. Nur die Standardausgabe als `<Name>.json` sichern.
Die drei Erfassungen sind in diesem Stand bytegleich. Die Bindung an
das jeweilige Image erfolgt bei der Erfassung und über das Eingabemanifest.

Der netzlose Vergleich bindet die drei Manifeste und die Zusatzdateien an
feste SHA-256-Werte. Bei Abweichungen die Quelle neu bewerten und die
Prüfung versionieren. Die Berichte in `detail.json` unterscheiden
Quellkandidaten, Binärvergleiche und Textfunde. Unter `test-fonts/` liegen
nur Prüfdateien. Ein erfolgreicher Programmlauf kann Schriftabweichungen
enthalten. Für eine Wiederholung die Messwerte vergleichen, da neu erzeugte
Dateien von der Buildumgebung abhängen können. Keine Rohdaten in CI
hochladen oder in ein Produkt-Image kopieren.

## Grenzen und Entscheidungen vor Kundenauslieferung

- Die Alpine-Rezepte stammen aus den in der installierten Paketdatenbank
  angegebenen Git-Revisionen. Dateimodi stehen in `git-tree.txt`, Linkziele
  in `.link-target`. Der Sammler prüft SHA-512-Einträge. Das virtuelle
  `.python-rundeps` stammt aus dem Python-Basisimage. Den Interpreter erfasst
  der Sammler über dessen Versions- und SHA-256-Angaben. Das ursprüngliche
  LibreOffice-APK wird für Alpine 3.24 auf x86_64 gesichert. Änderungen von
  Architektur oder Zweig erfordern erneute Prüfung.
- Externe Builddateien können Binärdateien, Testdaten und zusätzliche Pakete
  enthalten. Die Lieferliste muss aus dem tatsächlichen Lieferumfang abgeleitet
  werden. Der Textsuchlauf erfasst nur bestimmte Dateinamen auf den obersten
  zwei Ebenen ausgewählter Tar-Archive. Ein Treffer kann auch nur eine Autorenliste
  sein. Alle Einträge unter `apk_without_top_level_notice` manuell nachverfolgen.
- Die Python-Quellarchive sind mit den Projekt-Lockfiles abgeglichen. Der
  pip-Quellhash ist separat festgelegt. Die lokale Anpassung des
  Psycopg-Laders ist unter `build/tools/bind_system_libpq.py` erfasst.
  Den Originaltext, die Änderung, die Systembibliothek und ihren Quellstand
  zusammen prüfen. Für die erfassten nativen Bibliotheken, insbesondere
  bei Pillow, sind die C- und C++-Quellen, Buildoptionen und
  zugehörigen Hinweise noch einzeln nachzuweisen. Das gilt auch für die gesamte
  Basisimage-Historie und eingebettete Komponenten.
- Die npm-Archive sind veröffentlichte Pakete. Die Rust-Archive erfassen
  den Laufzeitbestand aus PSCat. Bei Bedarf vollständige Entwicklungsquellen,
  Build-Abhängigkeiten und Wiederherstellung der jeweiligen Umgebung ergänzen.
- Lizenztexte zu Schriften, Grafiken und Zeichentabellen sowie den Rechten
  an exportierten Dokumenten anhand der [Schriftprüfung](IMAGE_LICENSE_REVIEW_2026-12-15.md)
  abnehmen. Für Narrow den [Originaltext mit Ausnahmen](PILLOW_AND_FONTS_2026-12-17.md#liberation-sans-narrow)
  verwenden und den konkreten Lieferweg prüfen.
- Vor einer Kundeninstallation alle zusätzlichen Dienste, etwa Datenbank,
  Objektspeicher, Modellserver, Modelle und Hilfscontainer, samt eigenen
  Vertrags- und Lizenzbedingungen prüfen. Im isolierten Zielsystem einen
  Wiederaufbau aus den freizugebenden Quellen und die zugesagte Bereitstellung
  erproben. Verantwortliche Person, Vertriebsform, Zielmarkt, Empfänger,
  Digest und Entscheidung getrennt dokumentieren.
