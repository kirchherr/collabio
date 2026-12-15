# Lizenzprüfung für den Go-live am 15. Dezember 2026

**Entscheidung für den technischen Stand `a303008c`**

Die Paketbefunde sind untersucht und zugeordnet. Die Freigabe zur Weitergabe bleibt
offen. Weder die Scanergebnisse noch dieser Katalog ersetzen die Entscheidung für
den konkreten Vertriebsweg. Der Release-Workflow veröffentlicht nur Runtime und
Vorschau. Für den Decoder besteht weiterhin kein Veröffentlichungsauftrag.

## Umfang und Ergebnis

[Einzelregister der Paketbefunde](IMAGE_LICENSE_REGISTER_2026-12-15.tsv) ·
[Verifikation auf dev001](DEV001_OPERATIONS_LOG.md#2026-12-15-image-licenses-and-release-controls) ·
[Prüfverfahren](SUPPLY_CHAIN.md#image-license-review)

| Image | Komponenten der Stückliste | Pakete mit Befund | HIGH | UNKNOWN | CRITICAL |
| --- | ---: | ---: | ---: | ---: | ---: |
| Runtime | 74 | 26 | 21 | 9 | 0 |
| Vorschau | 361 | 171 | 174 | 53 | 0 |
| Office-Decoder | 106 | 30 | 22 | 14 | 0 |
| **Summe je Image** | **541** | **227** | **217** | **76** | **0** |

Über alle Images ergeben sich 173 verschiedene Paket-URLs und 142 Quellpaketnamen.
Die 217 HIGH-Meldungen entfallen auf 99 GPL- und 118 LGPL-Bezeichnungen.
Gegenüber `6072d0c6` sank der Paketbefundbestand von 326 auf 293. Der Decoder
enthält 106 statt 192 Komponenten. Seine Paketmeldungen gingen von 69 auf 36
zurück. Die übrigen beiden Images haben dieselben Anzahlen wie zuvor.
Alle 293 Zeilen ließen sich einem installierten Paket und seiner Version in
der jeweiligen CycloneDX-Stückliste zuordnen. Das Register hat den SHA-256-Wert
`33f8845f8ef45a7385b88660d5b8afc4e7cd4021f0c35b5e4ba8e0e3bd6c0666`.

Eine Zeile im Register entspricht einem Befund in einem Image. Die Zahl der Zeilen
ist größer als die Zahl der betroffenen Pakete. Trivy zählt einzelne Lizenznamen in
kombinierten Angaben und dasselbe Paket in mehreren Images separat. Die Spalten
`declaration` und `scanner_label` zeigen beide Sichtweisen. `revision` bezeichnet bei
Alpine die Paketierungsrevision. Die Versionsnummer des eigentlichen Pakets steht
daneben. Die vollständigen Softwarestücklisten und die Hashes liegen im privaten
Nachweisarchiv. Das Register enthält keine Lizenzentscheidungen und keine Rohberichte.

## Zusätzliche Prüfung der Lizenztexte

Der separate Trivy-Lauf mit `--license-full` auf denselben Image-Archiven bestätigte
alle 293 Paketbefunde und ergab [45 dateibezogene Hinweise](IMAGE_LICENSE_FILES_2026-12-15.tsv).
Davon waren 7 HIGH, 38 UNKNOWN und keiner CRITICAL. Die Dateihinweise können dieselben
Lizenztexte betreffen wie Paketmeldungen. Sie sind keine 45 weiteren Pakete.

| Image | Dateihinweise | Einordnung |
| --- | ---: | --- |
| Runtime | 8 | Zwei LGPL-Texte für Psycopg und sechs historische Hinweise in Python und typing_extensions. |
| Vorschau | 18 | Hinzu kommen acht Einträge in der Sammellizenz von Pillow sowie die GnuPG-Hilfe und ein Qt-Wayland-Lizenztext. |
| Decoder | 19 | Drei historische Python-Hinweise, acht in Pillow, sechs GUST-Texte, eine OFL-Datei und der LGPL-Text von CairoSVG. |

Die acht Pillow-Treffer enthalten unter anderem IJG, PNG, libtiff und
`LicenseRef-iccjpeg`. Für die Weitergabe die enthaltenen Bibliotheken und ihre
Hinweise anhand des jeweiligen Wheels prüfen. Ein Treffer im Sammeltext allein
belegt keine Nutzung einer konkreten Bibliothek. Für die beiden zusätzlichen HIGH-
Hinweise der Vorschau die Dateien im Quellpaket von GnuPG und Qt zuordnen. Das
zusätzliche Register hat den SHA-256-Wert
`34dae705216328618375234dacf89d982c2b38f880a3d4385e910f0b341f6ea0`.

## Technische Änderungen

Der vorherige Decoder enthielt den Python-Stack der API und zusätzlich Alpine-Python
mit einer zweiten Pillow-Installation. Die neue Docker-Stufe übernimmt nur die
aktualisierte Python-Basis, das native Cairo, den EPS-Renderer und neun per Hash
fixierte Python-Abhängigkeiten. Die nicht benötigten Datenbank-, API- und
Cloud-Clients sowie `py3-pillow`, `custom:PIL` und `libimagequant` entfallen.
Ein Zwischenstand mit CairoSVG 2.9.0 bestand den Bildtest, erhielt im Python-Scan
aber den Befund [CVE-2026-107378](https://nvd.nist.gov/vuln/detail/CVE-2026-107378).
Der geprüfte Kandidat verwendet 2.9.1. Die Schwellenwerte wurden nicht gelockert.

## Prioritäten und Zuständigkeiten

| Priorität | Gruppe und Befund | Prüfschritt vor Weitergabe |
| --- | --- | --- |
| P0 | Die Vorschau enthält `fdk-aac`, `libdvdcss`, `faac`, `faad2-libs` und weitere Medienkomponenten. | Produkt und Lizenzverantwortliche bewerten Zielmärkte und Vertriebsform. Für FDK-AAC Lizenztext und Patentrechte getrennt prüfen. Für libdvdcss die Zulässigkeit im Zielmarkt klären. Bei fehlender Freigabe einen neu gebauten schlankeren Renderer mit vollständiger Funktionsprüfung verwenden. [FDK-AAC](https://spdx.org/licenses/FDK-AAC.html) · [VideoLAN](https://docs.videolan.me/vlc-user/en/support/faq/legalconcerns.html) |
| P0 | `aom-libs` nennt BSD-2-Clause und `custom`. `libmodplug` nennt nur `custom`. `libxkbcommon` und seine X11-Variante enthalten einen herstellerspezifischen LicenseRef. | Paketpflege beschafft die zu den Revisionen passenden Originaltexte und Patches. Die Public-Domain-Angabe im [aktuellen ModPlug-Repository](https://github.com/Konstanty/libmodplug/blob/master/COPYING) ist ein Anhaltspunkt. Die ausgelieferte Version separat prüfen. |
| P0 | GPL- und LGPL-Befunde betreffen unter anderem BusyBox, APK, GNU-Bibliotheken, Poppler, Psycopg und CairoSVG. Bei Qt erscheinen mehrere Lizenzen und eine Ausnahme pro Paket. | Release Engineering dokumentiert je Paket die gewählte Variante, Verlinkung, mitgelieferte Hinweise und die Bereitstellung passender Quellen einschließlich Änderungen. Bei Bibliotheken Austauschbarkeit und Ausnahmen prüfen. Den Umfang mit der Lizenzstelle festlegen. [GPLv2](https://spdx.org/licenses/GPL-2.0-only.html) · [LGPLv3](https://spdx.org/licenses/LGPL-3.0-only.html) · [Qt](https://www.qt.io/development/open-source-lgpl-obligations) |
| P0 | Im Decoder sind Schriften, Grafiken und Zeichentabellen eingebettet. Sie erscheinen nicht vollständig als eigene Paketzeilen. | Die im folgenden Abschnitt genannten Materialien anhand der tatsächlichen Datei- und Versionsstände bewerten. Freigabe der Bildqualität separat einholen. |
| P1 | Weitere UNKNOWN-Meldungen betreffen Schreibweisen, zusammengesetzte Angaben und Datendateien. | Paketpflege ordnet die Originaltexte zu und legt Herkunft, Namensnennung und erforderliche Beilagen ab. Abweichungen vor Auslieferung eskalieren. |

Die installierte Alpine-Paketdatenbank bestätigt die Abhängigkeit
`libreoffice-common → gtk4.0 → gst-plugins-bad → fdk-aac`. Der Pfad zu `libdvdcss`
führt ab `gst-plugins-bad` über `libdvdread`. Ein erzwungenes Entfernen würde diese
Abhängigkeiten brechen. Die Dokumentvorschau erfordert daher eine Entscheidung über
das gesamte ausgelieferte Image, auch wenn ein Codec im Normalbetrieb ungenutzt bleibt.

## UNKNOWN im Detail

| Meldungen | Trivy-Bezeichnungen | Prüfergebnis und verbleibende Arbeit |
| ---: | --- | --- |
| 19 | X-11, XFree-86-1.1, bzip-2-1.0.6 | Alpine verwendet X11, XFree86-1.1 und bzip2-1.0.6. Bei hwdata-pci bleibt die Alternative zur GPL sichtbar. Originalangaben weiterführen. |
| 17 | Public, Domain, Public-Domain, Beerware, blessing | Drei Paare Public und Domain stammen aus ungetrennten Public-Domain-Angaben für encodings und libmd. Begleitbedingungen für libmd, xz, Zeitzonendaten und SQLite getrennt prüfen. |
| 13 | MIT-0, MIT-CMU, PSF-2.0, Python Software Foundation License | Die Wheel-Metadaten belegen MIT-0 für cffi und MIT-CMU für Pillow. defusedxml nennt PSFL. Die PSF-2.0-Angaben von Python und typing_extensions separat beibehalten. |
| 8 | HPND, HPND-sell-variant, MIT-open-group, LicenseRef-digital-equipment-corporation | Zwei libxkbcommon-Pakete mit einer kombinierten Deklaration. Den vollständigen Text einschließlich des herstellerspezifischen Anteils beschaffen. |
| 7 | curl, ICU, IJG, libtiff, OLDAP-2.8, TU-Berlin-2.0 | Versionsbezogene Hinweise für curl, ICU, libjpeg-turbo, TIFF, LDAP und GSM beilegen. Bei JPEG auch die weiteren Bedingungen der Deklaration beachten. |
| 6 | Qt-GPL-exception-1.0 | Je Qt-Modul den Geltungsbereich der Ausnahme und die konkrete Lizenzwahl prüfen. Keine pauschale Ausnahme für die Vorschau. |
| 3 | Bitstream-Vera, OFL-1.1 | Namensrechte und Hinweise der Schriften DejaVu und Liberation in der Vorschau prüfen. |
| 3 | custom, FDK-AAC | AOM, ModPlug und FDK-AAC bleiben die oben genannten Einzelfälle. |

Die [Trivy-Klassifikation](https://trivy.dev/docs/latest/guide/scanner/license/)
liefert Hinweise für die Prüfung. UNKNOWN bedeutet keine pauschale Ablehnung oder
Freigabe. Die [SPDX-Liste](https://spdx.org/licenses/) hilft bei der Identifikation.
Eine Schreibweise im Scanner ändert den Originaltext nicht.

## Eingebettete Bestandteile von PSCat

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
