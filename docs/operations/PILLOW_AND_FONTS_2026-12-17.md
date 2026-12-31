# Pillow ohne AVIF und WebP und Prüfung der Schriftquellen

Stand 17. Dezember 2026. Dieser Bericht aktualisiert die
[erste Bestandsaufnahme](EMBEDDED_MATERIALS_2026-12-17.md) für die beiden
neu gebauten Office-Images. Die ursprüngliche Runtime und die installierten
Schriften bleiben unverändert. Die Arbeit betrifft die Vorbereitung für
Eigenbetrieb und spätere Auslieferung. Es gab keinen Rollout.

## Auswahl der Bildfunktionen

Der isolierte Decoder öffnet nur PNG und JPEG. SVG und EPS liefern nach
der Rasterung ebenfalls PNG. Die Vorschau erstellt PDF-Seiten aus RGB-Daten.
Keiner dieser Pfade benötigt einen AVIF- oder WebP-Codec von Pillow.

Die separate Build-Stufe `pillow-profile` installiert Pillow 13.0.0 mit
dem gesperrten Paket-Hash. Die [Offline-Prüfung](../../tools/pillow_profile.py)
bindet Dateinamen und SHA-256 aller 29 nativen Dateien an die geprüfte
CPython-3.12-Version für musl auf x86_64. Sie entfernt genau sieben
Dateien und deren Zeilen in `RECORD`, kontrolliert die verbleibenden
22 Dateien und schreibt `PILLOW-CHANGES.txt`. Nur dieses Ergebnis wird
in die Produkt-Images kopiert. Ein anderes Wheel, eine neue Architektur
oder abweichende Bibliotheken erfordern eine neue Prüfung.

| Entfallen je Image | Bedeutung |
| --- | --- |
| `_avif`, `libavif` | Damit entfällt die bisherige private Bibliothek mit den Markern für AOM, dav1d und libyuv. |
| `_webp`, `libwebp`, `libwebpdemux`, `libwebpmux`, `libsharpyuv` | WebP-Unterstützung des Pillow-Wheels einschließlich der privaten Hilfsbibliotheken. |

| Bestand | Vorschau vorher → jetzt | Decoder vorher → jetzt |
| --- | ---: | ---: |
| Native Dateien aller Python-Wheels | 41 → 34 | 30 → 23 |
| Private Bibliotheken von Pillow | 21 → 16 | 21 → 16 |
| Native Pillow-Erweiterungen | 8 → 6 | 8 → 6 |

Die verbleibende Kernbibliothek `_imaging` ist direkt an JPEG,
OpenJPEG, TIFF, XCB und zlib gebunden. Ein Eingriff in diese Dateien
würde einen eigenen Build und einen neuen Vergleich erfordern. Das
Alpine-Paket `libwebp` der Vorschau gehört zu einem separaten
Abhängigkeitspfad. Daher gilt die Aussage über die Entfernung nur für
Pillow. Der Browser, LibreOffice und Ausgaben anderer Programme sind
gesondert zu beurteilen.

Die unveränderten Lizenztexte und die Herstellerstückliste beschreiben
weiterhin das vollständige Original-Wheel. Der private Wheel-Bericht
verzeichnet die Differenz unter `removed_from_installation`. Die
Image-Prüfung verlangt die exakte Restmenge und den Änderungshinweis.
Die älteren, vollständigen Wheels bleiben als interne Referenz erhalten.
Die Schichtprüfung ergab je Image 6.065.375 Byte weniger native
Pillow-Dateien vor Kompression. In keiner der 15 Vorschau- und 13
Decoder-Schichten lag eine der sieben Dateien. In den verbliebenen
Pillow-Bibliotheken fanden sich die drei früheren Codec-Marker nicht.

## Funktionsprüfung

Beide Images melden die Pillow-Funktionen AVIF und WebP als deaktiviert.
Der echte Decoder hat die EXIF-Drehung eines JPEG, volle Deckkraft,
die drei Alpha-Stufen eines PNG, die SVG- und EPS-Proben sowie die
Grenzen für Seiten, Dateizugriffe und Rechenschritte bestanden.
Die Vorschau bestand die RGB-Rekonstruktion mit PDF-Prüfung.
Die fünf Raster-Hashes für drei DOCX-Dateien, eine Tabelle und eine
Präsentation blieben unverändert. Die schmale Ersatzschrift ergibt
weiterhin vier Zeilen. Die Proben decken die geprüften Formate ab.
Vor einer Erweiterung der Formate die Codec-Auswahl erneut prüfen.

## Liberation Sans Narrow

Der Text aus dem Alpine-Binärarchiv und der Text im festgelegten
[Quellstand 1.07.6](https://github.com/liberationfonts/liberation-sans-narrow/blob/1.07.6/License.txt)
sind bytegleich. SHA-256 beider Dateien ist
`c40dd6adebad817defd68c7edad151d9c13d2ac3b4e1790ce2b727b024438b6d`.
Das Alpine-Rezept meldet `GPL-2.0-or-later`. Für die interne Lieferliste
verwenden wir den Originaltext mit GPL v2 und den dort genannten Ausnahmen.
Eine Erlaubnis zur freien Wahl einer späteren GPL-Version wird daraus
nicht abgeleitet. Die regulären Liberation-Schriften haben einen eigenen
Lizenztext.

Für Dokumente beschreibt Abschnitt 1(a) eine Ausnahme zur Einbettung
der Schrift oder unveränderter Teile. Bei geänderten Schriften ist der
Fortbestand dieser Ausnahme zu prüfen. Für physische Produkte nennt
Abschnitt 1(b) Zugang zum Quellcode, Änderung und Neuinstallation auf
demselben Produkt. Abschnitt 2 behandelt die Verwendung der Marken bei
Änderungen. Vor einer Kundenausgabe den tatsächlichen Lieferweg, die
Quellbereitstellung und die PDF-Verarbeitung separat bewerten.

## Liberation Mono

Bei jedem der vier Schnitte geben 213 Unicode-Zuordnungen im SFD eine
Breite von null vor, darunter U+0300. Auch die ausgelieferte TTF-Datei
verwendet hier null. Der direkte Export mit FontForge 20251009 ergab
1.229 Einheiten je Zeichen. Das nachträgliche Setzen des Fixed-Pitch-Flags
allein behebt die Abweichung nicht.

Der [Vergleich](../../tools/distribution_fonts.py) wendet in einer
separaten Kopie im Speicher nur die expliziten Nullbreiten aus dem SFD
an. Die Referenzdatei liefert keine Korrekturwerte. Nach erneutem
Einlesen blieben bei allen vier Schnitten null Breitenabweichungen
und dieselbe Unicode-Abdeckung. Bold und Italic zeigen jeweils sechs
Abweichungen der geprüften Konturdaten. Für Regular und Bold Italic
sind die verglichenen Konturdaten gleich. Das Verfahren belegt weder
einen bytegleichen Nachbau noch die Gleichheit aller Layoutfunktionen.
Die unveränderten Exporte und die zusätzlichen Messungen sind im
privaten Prüfverzeichnis getrennt nachvollziehbar.

## TeX Gyre im EPS-Decoder

Alle 21 OTF-Dateien stimmen mit dem geprüften [CTAN-Paket](https://ctan.org/pkg/tex-gyre)
überein. Acht Schnitte von Adventor und Pagella haben SFD und FEA mit
dem Langnamen. Die anderen 13 Schnitte folgen der älteren TeX-Namensgebung.
Der Vergleich liest den PostScript-Namen aus dem OTF, verlangt genau
einen passenden Type-1-Header und prüft die gleichnamige FEA-Datei im
[Dokumentationsverzeichnis](https://ctan.org/tex-archive/fonts/tex-gyre/doc).

| Familie | Namen der PFB- und FEA-Paare |
| --- | --- |
| Bonum | `qbkr`, `qbkri`, `qbkb`, `qbkbi` |
| Chorus | `qzcmi` |
| Heros Condensed | `qhvcr`, `qhvcri`, `qhvcb`, `qhvcbi` |
| Schola | `qcsr`, `qcsri`, `qcsb`, `qcsbi` |

Damit sind die OpenType-Regeln für alle 21 Schnitte zugeordnet. PFB
enthält ein kompiliertes Type-1-Programm. Die 13 ursprünglichen
Entwurfsdateien und ein reproduzierbarer OTF-Build bleiben offen.
Familienmanifeste, Urheberangaben und GUST Font License samt dem Bezug
auf die [LaTeX Project Public License](https://www.latex-project.org/lppl/lppl-1-3c/)
mit dem jeweiligen Lieferumfang abgleichen.

## Alpine und die Grenzen der Zuordnung

Die drei Prüf-Images haben für sieben Pakete aus fünf Quellen dieselbe
Liste aus 202 Dateieinträgen einschließlich Verweisen. Der Vergleich
erfasst die lokalen Paketlisten und SHA-256 lesbarer, öffentlicher Dateien.
Verweise wurden als solche erfasst. Konten, Netzwerkkonfiguration und
geschützte Dateien blieben von der Inhaltsprüfung ausgenommen.

| Quelle | Ergebnis der erweiterten Prüfung |
| --- | --- |
| alpine-base | Die vier erzeugten Dateien mit Version, Anmeldehinweis, Systeminformationen und Sicherheitsquellen stimmen nach Einsetzen der Versionswerte mit dem [Rezept](https://github.com/alpinelinux/aports/blob/105b835acd9971b9770fb61f5a1ddcc133c180dc/main/alpine-base/APKBUILD) überein. Das fünfte Objekt ist ein Verweis. |
| alpine-keys | Die drei aktiven und die 18 unter `/usr/share/apk/keys` abgelegten öffentlichen Schlüsseldateien sind dem [Quellstand](https://github.com/alpinelinux/aports/tree/b9f23becced4d7b3ccc0fa0f28530243ccd314a0/main/alpine-keys) zugeordnet. 20 weitere Einträge sind Verweise. |
| krb5-conf | Die einzige installierte Datei entspricht dem Text des [Rezepts](https://github.com/alpinelinux/aports/blob/4a46b2cb955e25fd6d6f913794d35bc6d876aea9/main/krb5-conf/APKBUILD). |
| alpine-baselayout und -data | 17 Dateien stimmen mit Eingaben oder erzeugten Rezepttexten überein. Fünf Einträge sind Verweise. Sechs Dateien wurden nur gelistet, darunter die Root-Crontab, Benutzer- und Gruppendateien sowie die vom Container verwalteten Hostdateien. Für die beiden Netbase-Dateien gilt der [Debian-Abgleich](EMBEDDED_MATERIALS_2026-12-17.md). |
| ca-certificates und -bundle | Die Paketliste enthält 118 einzelne Mozilla-Zertifikate sowie das Bündel. Der Hook `certhash` und die Liste geschützter Pfade stimmen mit dem Rezept überein. `c_rehash` und `update-ca-certificates` sind installiert. Das Makefile ordnet sie `c_rehash.c` und `update-ca.c` zu. Das Werkzeug `mk-ca-bundle.pl` ist in keiner der beiden installierten Dateilisten enthalten. |

Die Paketangabe für die Zertifikate lautet `MPL-2.0 AND MIT`.
`c_rehash.c` nennt Timo Teräs und MIT. Für `update-ca.c` fehlt ein
eigener Hinweis im geprüften Quelltext und in der README. Das Makefile
belegt die Zuordnung zum Programm, ein bitgleicher Neuaufbau fehlt.
Die drei MIT-Rezepte für alpine-base, alpine-keys und krb5-conf enthalten
auch in den geprüften Git-Revisionen keinen eigenen Urhebervermerk.
Die Suche umfasste die jeweiligen Paketverzeichnisse und die README
im Hauptverzeichnis. Vor Weitergabe bei Alpine den passenden
[MIT-Hinweis](https://spdx.org/licenses/MIT.html) für diese Dateien und
die Zuordnung von `update-ca.c` bestätigen lassen. Die Namen der
Paketbetreuer liefern dafür keinen ausreichenden Beleg.
