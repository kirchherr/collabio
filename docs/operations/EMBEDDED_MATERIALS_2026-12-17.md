# Eingebettete Bibliotheken, Schriften und Alpine-Dateien

Stand 17. Dezember 2026. Dieser Bericht ergänzt den
[Wheel-Vergleich](NATIVE_WHEEL_REVIEW_2026-12-17.md) für dieselben drei
Images. Die Produkt-Images bleiben unverändert. Die Nachweise dienen der
internen Prüfung. Eine Auslieferung an Kunden bleibt offen.

## Welche Bibliotheken die Wheels mitbringen

Die Offline-Prüfung liest die SHA-256-gebundenen ELF-Dateien mit
`readelf --wide --dynamic`. Das Feld `needed` zeigt direkte dynamische
Abhängigkeiten. Statisch eingebundene Teile sind dort oft unsichtbar.
Ein Compilervermerk oder eine Zeichenfolge im Binärprogramm belegt weder
einen bestimmten Quellbaum noch einen Aufruf im Betrieb.

| Gruppe | Nachweis | Verbleibende Prüfung |
| --- | --- | --- |
| Pillow 13.0.0 | 21 private Bibliotheken der Vorschau und des Decoders haben Quellkandidaten. Alle 22 Texte aus `wheels/dependency_licenses` finden sich nach Entfernen äußerer Leerzeichen im LICENSE des Wheels. | Vollständigkeit je Binärdatei prüfen. Auch Hinweise zu libbsd, libmd und libXdmcp aus den separat gesicherten Quellarchiven einbeziehen. |
| AVIF | `libavif-2048687b.so.16.4.2` enthält die Kennungen `AOMedia Project AV1 Encoder 3.14.1`, `1.5.3-0-gb546257` und `libyuv`. Kandidaten sind AOM 3.14.1, dav1d 1.5.3 und libyuv ab Revision `644251f2` des gesicherten Stands. | Konkrete Buildoptionen, Patches und Patenttexte prüfen. Die Entfernung des Alpine-Pakets für AOM belegt keine vollständige Entfernung des Codecs. |
| Cryptography 51.0.1 | Der OpenSSL-4.1.1-Quellhash stimmt mit der Herstellerstückliste überein. Alle sieben lokalen Rust-Einträge stimmen mit Namen, Workspace-Mitgliedschaft und geerbter Version im Python-Quellarchiv überein. | Build des Wheels und verwendete Features nachvollziehen. Das getrennte System-OpenSSL bleibt davon unberührt. |
| libgcc_s | Drei Dateien mit verschiedenen SHA-256-Werten. Cryptography enthält die Kennung Alpine GCC 14.2.0, Watchfiles und Pydantic Core nennen GNU GCC 12.4.0. Die letzten beiden haben denselben Dateinamen. | Beide GCC-Quellarchive samt `COPYING3` und `COPYING.RUNTIME` liegen vor. Distributionspatches, Toolchain und Anwendbarkeit der [GCC-Ausnahme](https://gcc.gnu.org/onlinedocs/libstdc%2B%2B/manual/license.html) je Datei klären. |
| PyYAML und CFFI | Der PyYAML-Binärstand enthält 0.2.6. Die Buildvorgaben nennen [libyaml 0.2.6](https://github.com/yaml/pyyaml/blob/6.0.5/.github/workflows/ci.yaml) und [libffi 3.4.6](https://github.com/python-cffi/cffi/blob/v2.1.1/.github/workflows/ci.yaml). Beide Archive sind gesichert. | Für libffi stammt die Versionszuordnung aus dem Buildrezept. Die tatsächlich verwendeten Bibliotheken und Optionen durch Nachbau verifizieren. |
| uvloop und httptools | Sechs separate Hinweisdateien zu libuv, http-parser und llhttp sind den Dateien im Quellpaket zugeordnet. | Tatsächlich einkompilierte Teile und Änderungen prüfen. |

Die [Pillow-Buildanweisungen](https://github.com/python-pillow/Pillow/blob/293218ad059d994baf1777d882911bed6a49704a/.github/workflows/wheels-dependencies.sh)
trennen den AOM-Encoder vom dav1d-Decoder. Für libyuv ist die konkrete
Revision ein Kandidat aus dem Buildumfeld. Die [Quellliste](../../tools/materials-20261217.json)
bindet ergänzende Archive, Buildvorgaben und Vergleichsdateien an ihre Hashes.
Die Sammlung umfasst auch potenziell ungenutzte Bestandteile.

## Schriften der Vorschau

Alle 38 installierten Dateien stimmten im vorigen Vergleich bytegenau mit
den Binärarchiven überein. Für den neuen Vergleich exportierte FontForge
20251009 die 38 zugeordneten SFD-Entwürfe direkt. Die Probe übernimmt
ausgewählte Exportoptionen und bei Mono die Kennzeichnung fester Breite.
Sie führt keine fremden Buildskripte aus.

| Messung | Ergebnis |
| --- | --- |
| Bytegleiche Nachbauten | 0 von 38 |
| Identische Unicode-Abdeckung laut bester cmap | 38 von 38 |
| Identische horizontale Vorschübe in em | 34 von 38 |
| Identische geprüfte Konturdaten | 10 von 38, darunter alle vier Narrow-Schnitte |

Bei Liberation Mono weichen in allen vier Schnitten jeweils 213 Vorschübe
ab, darunter kombinierende Zeichen ab U+0300. Der private Bericht enthält
die einzelnen Codepoints. Der Konturvergleich erfasst Einheiten pro em,
Koordinaten, Reihenfolge, Konturenden und Kurvenpunktmerkmale. Hinting,
Kerning, Zeichenersetzung und Rasterung sind damit nicht geprüft. Eine
andere Punktreihenfolge kann trotz gleicher Darstellung zu einer Abweichung
führen. Die Vergleichsdateien bleiben intern. Keine davon wurde installiert.
Der [Narrow-Lizenzkonflikt und die Layoutproben](IMAGE_LICENSE_REVIEW_2026-12-15.md)
bleiben relevant.

## Schriften aus PSCat 0.8.0

Der Vergleich erfasst die 36 TTF- und OTF-Dateien im Quellpaket.
Für die Zuordnung zum Programm gilt ergänzend die
[Prüfung des Decoders](IMAGE_LICENSE_REVIEW_2026-12-15.md).

| Bestand | Bytegleiche Referenz | Bearbeitbare Quellen und Hinweise |
| --- | --- | --- |
| 12 Liberation | Originaldateien der Vorschau | Die SFD-Zuordnung verweist auf denselben Hash wie beim Nachbau der Vorschau. |
| 21 TeX Gyre | [CTAN](https://ctan.org/pkg/tex-gyre), Verzeichnis `opentype/` | Acht Paare aus SFD und FEA für Adventor und Pagella. Für Bonum, Chorus, Heros Condensed und Schola fehlen 13 entsprechende Paare im Archiv. GUST-FONT-LICENSE gesichert. |
| 2 URW | [Core-35-Spiegel](https://github.com/twardoch/urw-core35-fonts/tree/f26e9ba646428548c7600668f073848bbcefd78f), StandardSymbolsPS und D050000L | Die Hashes stützen die Zuordnung in `PROVENANCE.md`. PSCat wählt OFL 1.1. Die dort beschriebenen Grenzen der Rechtekette und den Archivstand vor Weitergabe prüfen. |
| 1 Twemoji Mozilla | Release 0.7.0 | Generator und Grafikarchiv 14.0.1 separat gesichert. Der [Mozilla-Hinweis](https://github.com/mozilla/twemoji-colr/blob/c0460fdb2654dee584e75c4913bfa9fd2f873338/LICENSE.md) unterscheidet Apache-2.0 für Code und CC BY 4.0 für Grafiken. Namensnennung und Änderungen beim Export prüfen. |

## Fünf Alpine-Quellen ohne obersten Lizenztext

Die sieben installierten Paketzeilen stimmen in allen drei Images mit den
fünf Rezepten und deren Lizenzdeklarationen überein. Die folgenden Aussagen
gelten für die benannten Dateien. Der ursprüngliche Scannerbefund bleibt
erhalten. Paketzuständige werden nicht als Rechteinhaber eingetragen.

| Quelle und installierte Version | Deklaration | Dateinachweis und offene Punkte |
| --- | --- | --- |
| alpine-base, installiert als alpine-release 3.24.4-r0 | MIT | `/etc/alpine-release` entspricht der Versionszeile aus dem Rezept. Nur dieses Unterpaket ist hier erfasst. |
| alpine-baselayout und -data 3.7.2-r1 | GPL-2.0-only | `/etc/services` und `/etc/protocols` stimmen mit den Alpine-Eingaben und [Debian netbase 6.4](https://deb.debian.org/debian/pool/main/n/netbase/netbase_6.4.dsc) überein. Der gesicherte Debian-Hinweis nennt Peter Tobias, Anthony Towns und Marco d’Itri sowie GPL-2. Der Quellhash stimmt mit der dsc-Datei überein. Ihre Signatur wurde nicht verifiziert. Die [IANA-Regeln für Registerdaten](https://www.iana.org/help/licensing-terms) lassen sich nicht pauschal auf die Debian-Zusammenstellung übertragen. Weitere Konfigurationsdateien einzeln prüfen. |
| alpine-keys 2.6-r0 | MIT | Die drei aktiven öffentlichen RSA-Schlüssel stimmen mit den Rezeptdateien überein. Weitere Architekturen sind nicht Teil dieser Stichprobe. |
| ca-certificates und -bundle 20261020-r0 | MPL-2.0 AND MIT | Alle 118 installierten DER-Hashes sind in den 169 verschiedenen Zertifikaten aus `certdata.txt` enthalten. Dort steht [MPL 2.0](https://www.mozilla.org/en-US/MPL/2.0/). `c_rehash.c` nennt Timo Teräs und MIT. Das Hilfsskript `mk-ca-bundle.pl` trägt die SPDX-Kennung curl. Buildwerkzeuge getrennt vom Lieferumfang behandeln. Die Prüfung trifft keine Aussage über die Vertrauenswürdigkeit einzelner Zertifikate. |
| krb5-conf 1.0-r2 | MIT | `/etc/krb5.conf` stimmt mit dem im Rezept erzeugten Text überein. Dafür ist die Herkunft aus dem Alpine-Rezept belegt. |

Für alpine-base, alpine-keys und krb5-conf fehlt in den geprüften Eingaben
ein eigenständiger, belastbar zugeordneter Urhebervermerk. Vor Weitergabe
bei Alpine klären, welche Angaben mit dem [MIT-Text](https://spdx.org/licenses/MIT.html)
beizulegen sind. Keine Namen aus den Maintainer-Feldern ergänzen.
Bei geändertem Image den [Abgleich](DISTRIBUTION_READINESS.md) neu durchführen.
