# Lizenzprüfung für den Go-live am 15. Dezember 2026

**Entscheidung für den technischen Stand `cc84c359`**

Die Paketbefunde sind untersucht und zugeordnet. Die Freigabe zur Weitergabe bleibt
offen. Weder die Scanergebnisse noch dieser Katalog ersetzen die Entscheidung für
den konkreten Vertriebsweg. Der Release-Workflow veröffentlicht nur Runtime und
Vorschau. Für den Decoder besteht weiterhin kein Veröffentlichungsauftrag.

## Umfang und Ergebnis

[Einzelregister der Paketbefunde](IMAGE_LICENSE_REGISTER_2026-12-15.tsv) ·
[Verifikation auf dev001](DEV001_OPERATIONS_LOG.md#2026-12-15-headless-office-and-font-review) ·
[Prüfverfahren](SUPPLY_CHAIN.md#image-license-review)

| Image | Komponenten der Stückliste | Pakete mit Befund | HIGH | UNKNOWN | CRITICAL |
| --- | ---: | ---: | ---: | ---: | ---: |
| Runtime | 74 | 26 | 21 | 9 | 0 |
| Vorschau | 213 | 93 | 86 | 31 | 0 |
| Office-Decoder | 106 | 30 | 22 | 14 | 0 |
| **Summe je Image** | **393** | **149** | **129** | **54** | **0** |

Über alle Images ergeben sich 95 verschiedene Paket-URLs und 76 Quellpaketnamen.
Die 129 HIGH-Meldungen entfallen auf 73 GPL- und 56 LGPL-Bezeichnungen.
Gegenüber `a303008c` sinkt die Zahl der Paketmeldungen von 293 auf 183.
Alle 110 entfallenen Meldungen stammen aus der Vorschau. Die Stücklisten der
Runtime und des Decoders haben unveränderte Komponentenzahlen. Alle 183 Zeilen
ließen sich einem installierten Paket und seiner Version in der jeweiligen
CycloneDX-Stückliste zuordnen. Das Register hat den SHA-256-Wert
`4d23b3bd609ce1ddd5e6cefcb4699fe6b3157b226fe64aea670ac4df49a99b1d`.

Eine Zeile im Register entspricht einem Befund in einem Image. Die Zahl der Zeilen
ist größer als die Zahl der betroffenen Pakete. Trivy zählt einzelne Lizenznamen in
kombinierten Angaben und dasselbe Paket in mehreren Images separat. Die Spalten
`declaration` und `scanner_label` zeigen beide Sichtweisen. `revision` bezeichnet bei
Alpine die Paketierungsrevision. Die Versionsnummer des eigentlichen Pakets steht
daneben. Die vollständigen Softwarestücklisten und die Hashes liegen im privaten
Nachweisarchiv. Das Register enthält keine Lizenzentscheidungen und keine Rohberichte.

## Zusätzliche Prüfung der Lizenztexte

Der separate Trivy-Lauf mit `--license-full` auf denselben Image-Archiven bestätigte
alle 183 Paketbefunde und ergab [44 dateibezogene Hinweise](IMAGE_LICENSE_FILES_2026-12-15.tsv).
Davon waren 6 HIGH, 38 UNKNOWN und keiner CRITICAL. Die Dateihinweise können dieselben
Lizenztexte betreffen wie Paketmeldungen. Sie sind keine 44 weiteren Pakete.

| Image | Dateihinweise | Einordnung |
| --- | ---: | --- |
| Runtime | 8 | Zwei LGPL-Texte für Psycopg und sechs historische Hinweise in Python und typing_extensions. |
| Vorschau | 17 | Hinzu kommen acht Einträge in der Sammellizenz von Pillow und die GnuPG-Hilfe. Der Qt-Wayland-Hinweis entfällt. |
| Decoder | 19 | Drei historische Python-Hinweise, acht in Pillow, sechs GUST-Texte, eine OFL-Datei und der LGPL-Text von CairoSVG. |

Die acht Pillow-Treffer enthalten unter anderem IJG, PNG, libtiff und
`LicenseRef-iccjpeg`. Für die Weitergabe die enthaltenen Bibliotheken und ihre
Hinweise anhand des jeweiligen Wheels prüfen. Ein Treffer im Sammeltext allein
belegt keine Nutzung einer konkreten Bibliothek. Den zusätzlichen HIGH-Hinweis
der Vorschau im GnuPG-Quellpaket prüfen. Das Dateiregister hat den SHA-256-Wert
`91ce614f79ff481f3f7dffa7aa20f39733226d80bb7be920cb1054b1bd009e14`.

## Entfernte Multimedia-Komponenten

Die frühere Vorschau zog über GTK 4 und GStreamer unter anderem FDK-AAC,
FAAC, FAAD2, AOM und ModPlug sowie über libdvdread auch libdvdcss nach.
Die installierte Paketliste des neuen Images enthält keine dieser Komponenten.
Auch Qt 6, GStreamer, GTK 3 und 4, libxkbcommon und die X11-Variante entfallen.
Die Zahl der Alpine-Pakete sinkt von 324 auf 176. Die 36 Python-Pakete bleiben.

Die [Bauanleitung](SUPPLY_CHAIN.md#headless-libreoffice-package) beschreibt die
Änderungen an Alpine LibreOffice 25.8.7.3-r0. Beim Neuverpacken entfallen
`libavmediagst.so`, `libavmediagtk.so`, `libavmediaqt6.so` und
`liblibreofficekitgtk.so` sowie drei Einträge im UNO-Dienstverzeichnis.
Der Vergleich der benötigten Bibliotheken ergibt elf entfallende Abhängigkeiten.
Der Kern `libavmedialo.so` bleibt enthalten. Die Paketverwaltung löst alle
verbleibenden Abhängigkeiten auf. Der bisherige vollständige Payload gelangt
in keine Schicht des Vorschau-Images.

Die Alpine-Signatur und Paketierungsrevision
`689d7588bdeeb05d867cdc7914c08f512f40eab4` wurden geprüft. Das ursprüngliche
x86_64-Paket hat den SHA-256-Wert
`1daca38a7d43281a3bf62068f7466e5cff955f57f7e55f872e80ebfbc8ad93e4`.
Die Stückliste führt `collabio-libreoffice-headless` als eigenes Paket.
Für die Schwachstellenprüfung zusätzlich das Quellpaket `libreoffice` verfolgen.
Die Freigabe erfordert die passenden Quellen, Alpine-Rezeptur und lokalen
Änderungen. Siehe die [MPL-Hinweise von Mozilla](https://www.mozilla.org/en-US/MPL/2.0/FAQ/).

## Schriften der Vorschau

Das frühere Metapaket `ttf-liberation` entfällt. Es hatte zwei getrennte
Schriftpakete mit unterschiedlichen Lizenzangaben installiert. Beide sind jetzt
direkt auf ihre jeweiligen Versionen festgelegt. Die vier Narrow-Schnitte
bleiben absichtlich enthalten.

| Schrift und Paket | Prüfung | Entscheidung |
| --- | --- | --- |
| Liberation Sans, Serif und Mono 2.1.5-r2 | OFL-1.1 laut Paket. Die Testdateien nutzen unter anderem Liberation Sans für Arial und Liberation Serif für das Tabellenblatt. | Behalten. Originaltexte, Namensregeln und Herkunft dokumentieren. |
| DejaVu 2.37-r6 | Bitstream-Vera laut Paket. Die Cambria-Probe verwendet DejaVu Serif. | Behalten. Hinweise zum konkreten Schriftsatz prüfen. |
| Liberation Sans Narrow 1.07.6-r2 | [Alpine](https://pkgs.alpinelinux.org/package/v3.24/main/x86_64/font-liberation-sans-narrow) nennt GPL-2.0-or-later. Der [Upstream-Text](https://github.com/liberationfonts/liberation-sans-narrow/blob/main/License.txt) beschreibt GPL v2 mit Ausnahmen. | Bis zur Klärung separat freigabepflichtig. Vor einer Weitergabe den Text der konkreten Revision, Versionswahl und Quellbereitstellung prüfen. |

Die dokumentierte Ausnahme für unverändert in Dokumente eingebettete Schriftteile
beantwortet die Frage nach der Weitergabe der Schriftdateien im Container nicht.
Eine andere Lizenzangabe für die normalen Liberation-Schriften lässt sich
[laut Upstream](https://github.com/liberationfonts/liberation-sans-narrow)
nicht auf Narrow übertragen.

Die vier TTF-Dateien aus `font-liberation-sans-narrow` geben intern Version
1.07.5 an. Das Alpine-Paket trägt Version 1.07.6-r2 und die Rezeptrevision
`8bac74716d06c84627ab02d101fd9d2bafd0a34c`. Der Namenseintrag zur Lizenz
verweist auf die Liberation-Font-Lizenz. Für die zwölf regulären
Liberation-Dateien nennen die internen Daten Version 2.1.5 und OFL 1.1.

Für die Vergleichsreihe wurden die jeweils angegebenen Dateien über Fontconfig
ausgeblendet. Gemessen wurden nicht leere Textzeilen im PDF und die SHA-256-Werte
der mit 72 dpi gerasterten Seiten. Ein eigener Paketbau ohne Narrow bestätigte
die Abweichung. Die fünf Referenzen sind synthetische Dokumente.

| Verfügbare Dateien | Test | Ergebnis im Vergleich zur bisherigen Vorschau |
| ---: | --- | --- |
| 38 | Vollständiger Schriftsatz, ohne Medienmodule | Alle fünf Rasterbilder identisch. |
| 34 | Ohne Narrow | Arial Narrow wechselt auf DejaVu Serif. Sechs statt vier Textzeilen. Die übrigen vier Bilder sind identisch. |
| 16 | Ohne DejaVu | Cambria wechselt auf Liberation Sans. Fünf statt sechs Textzeilen. Die übrigen vier Bilder sind identisch. |
| 22 | Ohne alle Liberation-Dateien | Beide Arial-Dokumente, die Tabelle und die Präsentation ändern sich. Nur die Cambria-Probe bleibt identisch. |

## Vorherige Decoder-Änderungen

Der vorherige Decoder enthielt den Python-Stack der API und zusätzlich Alpine-Python
mit einer zweiten Pillow-Installation. Die neue Docker-Stufe übernimmt nur die
aktualisierte Python-Basis, das native Cairo, den EPS-Renderer und neun per Hash
fixierte Python-Abhängigkeiten. Die nicht benötigten Datenbank-, API- und
Cloud-Clients sowie `py3-pillow`, `custom:PIL` und `libimagequant` entfallen.
Ein Zwischenstand mit CairoSVG 2.9.0 bestand den Bildtest, erhielt im Python-Scan
aber den Befund [CVE-2026-107378](https://nvd.nist.gov/vuln/detail/CVE-2026-107378).
Der geprüfte Kandidat verwendet 2.9.1. Die Schwellenwerte wurden nicht gelockert.

## Prioritäten und Zuständigkeiten

| Priorität | Gruppe | Prüfschritt vor Weitergabe |
| --- | --- | --- |
| P0 | Angepasstes LibreOffice | Release Engineering archiviert Original, Rezeptur, Änderungen und korrespondierende Quellen. Die statische Vorschau deckt keine Medienwiedergabe ab. Produktabnahme für repräsentative Dokumente einholen. |
| P0 | Vorschau- und Decoder-Schriften, Grafiken und Zeichentabellen | Lizenzstelle prüft die tatsächlichen Dateien, die Hinweise für ausgegebene Dokumente und die Weitergabe im Image getrennt. Bei fehlender Freigabe die betroffene Auslieferung aussetzen. |
| P0 | GPL und LGPL, unter anderem BusyBox, APK, GNU-Bibliotheken, Poppler, Psycopg und CairoSVG | Release Engineering dokumentiert je Paket die gewählte Variante, Verlinkung, mitgelieferte Hinweise und die Bereitstellung passender Quellen einschließlich Änderungen. Austauschbarkeit und Ausnahmen prüfen. [GPLv2](https://spdx.org/licenses/GPL-2.0-only.html) · [LGPLv3](https://spdx.org/licenses/LGPL-3.0-only.html) |
| P1 | Weitere UNKNOWN-Meldungen | Paketpflege ordnet die Originaltexte zu und legt Herkunft, Namensnennung und erforderliche Beilagen ab. Abweichungen vor Auslieferung eskalieren. |

## UNKNOWN im Detail

| Meldungen | Trivy-Bezeichnungen | Prüfergebnis und verbleibende Arbeit |
| ---: | --- | --- |
| 16 | X-11, bzip-2-1.0.6 | Alpine verwendet X11 und bzip2-1.0.6. Originalangaben weiterführen. |
| 17 | Public, Domain, Public-Domain, Beerware, blessing | Drei Paare Public und Domain stammen aus ungetrennten Public-Domain-Angaben für encodings und libmd. Begleitbedingungen für libmd, xz, Zeitzonendaten und SQLite getrennt prüfen. |
| 13 | MIT-0, MIT-CMU, PSF-2.0, Python Software Foundation License | Die Wheel-Metadaten belegen MIT-0 für cffi und MIT-CMU für Pillow. defusedxml nennt PSFL. Die PSF-2.0-Angaben von Python und typing_extensions separat beibehalten. |
| 6 | curl, ICU, IJG, libtiff, OLDAP-2.8 | Versionsbezogene Hinweise für curl, ICU, libjpeg-turbo, TIFF und LDAP beilegen. Bei JPEG auch die weiteren Bedingungen der Deklaration beachten. |
| 2 | Bitstream-Vera, OFL-1.1 | Namensrechte und Hinweise der Schriften DejaVu und Liberation in der Vorschau prüfen. Narrow erscheint separat als HIGH. |

Die [Trivy-Klassifikation](https://trivy.dev/docs/latest/guide/scanner/license/)
liefert Hinweise für die Prüfung. UNKNOWN bedeutet keine pauschale Ablehnung oder
Freigabe. Die [SPDX-Liste](https://spdx.org/licenses/) hilft bei der Identifikation.
Eine Schreibweise im Scanner ändert den Originaltext nicht.

## Eingebettete Bestandteile von PSCat

Das Quellpaket enthält zwölf Liberation-Schnitte, 21 TeX-Gyre-Schnitte, zwei
URW-Symbolschriften und Twemoji. Die Quellen `src/font.rs` und
`src/font/unicode.rs` verwenden `include_bytes!`. Die Build-Optionen für
Fenster, GPU und C-Schnittstelle bieten keine getrennte Schriftauswahl.
Das Löschen der Hinweise würde die eingebetteten Daten im Programm belassen.
Eine Umstellung erfordert eine geprüfte Quelländerung oder einen anderen
EPS-Renderer. Für Helvetica, Palatino-Roman, Symbol und ZapfDingbats lieferte
der isolierte Decoder vier verschiedene, nicht leere Glyphenmasken mit
transparentem Hintergrund. Diese Probe belegt weder die vollständige
Zeichenabdeckung noch die Nutzung jedes Eintrags im Hinweistext.

Das [Schriftverzeichnis](IMAGE_FONT_INVENTORY_2026-12-15.tsv) erfasst
38 TTF-Dateien der Vorschau und alle 36 TTF- und OTF-Dateien des gepinnten
PSCat-Quellpakets. Für jede dieser 36 Dateien wurde die vollständige Bytefolge
in `/usr/local/bin/pscat` nachgewiesen. Die zwölf regulären Liberation-Dateien
sind in beiden Images bytegleich. Die 74 Einträge haben somit 62 unterschiedliche
SHA-256-Werte. Die Quellpfade des Decoders bezeichnen Einträge im Crate-Archiv.
Die SHA-256-Prüfsumme des Verzeichnisses ist
`a2f34f639dbefaeca812ea94ae757cd0aca0d3ad397d16d3c565418b2b48aded`.

Geprüft wurde die Datei `THIRD_PARTY_NOTICES.md` des per SHA-256 fixierten
[PSCat-Pakets](https://crates.io/crates/pscat/0.8.0). Das Image enthält sie unter
`/usr/share/licenses/pscat/` zusammen mit den Hinweisen zu Rust-Abhängigkeiten,
Schriften und Herkunft. Die folgenden Punkte bleiben in der Vertriebsprüfung.

- Die Projektangabe für den Code lautet MIT oder Apache-2.0. Für die verwendeten
  mathematischen Routinen sind eigene Urheberhinweise enthalten.
- Das Paket nennt für Liberation und Courier Prime die OFL. Für zwei URW-Symbolschriften
  dokumentiert es eine Wahl der OFL-1.1 aus mehreren Optionen. Die Herkunft und die
  Hashes anhand von `fonts/base35/URW-symbols/PROVENANCE.md` bestätigen.
- Für sechs TeX-Gyre-Familien liegen GUST-Hinweise vor. Für die unveränderten
  Twemoji-Grafiken sind Namensnennung und [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)
  zu berücksichtigen. Auch die Hinweise für ausgegebene Dokumente prüfen.
- Der Hersteller beschreibt elf ursprünglich aus Ghostscript abgeleitete
  Zeichentabellen und bewertet die Glyphenlisten als Fakten. Diese Bewertung ist
  vor Auslieferung zu bestätigen. Weder ein Ghostscript-Programm noch jbig2dec
  stehen im geprüften Decoder-Paketbestand.

## Abnahme

Für jede Auslieferungsform Versionsstand, Zielmärkte, Empfänger, Paketliste,
Quellenzugang, Lizenztexte, Änderungen, offene Ausnahmen und Freigabe durch die
zuständige Person an denselben Digest binden. Gegenüber dem letzten freigegebenen
Stand auch indirekte Abhängigkeiten und eingebettete Assets vergleichen. Bei
fehlender Grundlage bleibt die Weitergabe ausgesetzt. Es wurde kein Release-Tag gesetzt.
