# Alpine-WebP, Schriftvergleich und Herkunft der Lizenzangaben

Stand 18. Dezember 2026. **Die geprüfte Vorschau behält Alpine-WebP.**
Ohne die Bibliothek scheitert bereits die PDF-Erzeugung aus einem
Textdokument. Die [Entfernung aus Pillow](PILLOW_AND_FONTS_2026-12-17.md)
bleibt wirksam. Der [erste Vergleich](DEV001_OPERATIONS_LOG.md#2026-12-18-alpine-webp-and-fonts)
verwendete die Images vom 17. Dezember. Beim anschließenden
[Neubau](DEV001_OPERATIONS_LOG.md#2026-12-18-alpine-busybox-r35) wechselten
nur die drei BusyBox-Pakete von r34 auf r35. Die vier unten genannten
Bibliotheken und die installierten Schriften blieben bytegleich.
Der Ausfalltest und alle 168 Rastervergleiche ergaben dasselbe Ergebnis.

## Wo WebP benötigt wird

Die Paketverwaltung meldet zwei direkte Verbraucher von `libwebp`
1.6.0-r0. Eine simulierte Deinstallation beließ es im Bestand. Die
ELF-Prüfung mit `readelf` im gespeicherten Image ergab folgende Kette.

| Bibliothek | Relevante direkte Abhängigkeiten |
| --- | --- |
| LibreOffice `libvcllo.so` | `libwebp.so.7` und `libtiff.so.6` |
| `libpoppler.so.155.0.0` | `libtiff.so.6` |
| Alpine `libtiff.so.6.3.0` | `libwebp.so.7` |
| Alpine `libwebp.so.7.2.0` | `libsharpyuv.so.0` |

LibreOffice und TIFF importieren unter anderem WebP-Funktionen zum
Dekodieren und Kodieren. Im unveränderten Image funktionierten die
RTF-Konvertierung und der Versionsaufruf von `pdftoppm`. Im zweiten
Einmalcontainer überdeckte eine leere, schreibgeschützte Datei nur
`/usr/lib/libwebp.so.7.2.0`. Beide Prozesse endeten mit Status 127,
der dynamische Lader meldete die fehlenden Symbole. Es entstand kein PDF.
Weder das installierte Paket noch laufende Dienste wurden geändert.

Die gesicherten Quellarchive zeigen die Grenzen einer Umstellung.
TIFF 4.7.2 bietet `--disable-webp` und die CMake-Option `webp=OFF`.
Bei LibreOffice 25.8.7.3 wählt `configure.ac` zwischen der Systembibliothek
und dem mitgelieferten Build. In `vcl/Library_vcl.mk` stehen die Bibliothek
und die Reader- und Writer-Objekte im gemeinsamen VCL-Modul. Das
Umschalten auf die mitgelieferte Variante würde den Codec weiterhin
enthalten. Auch ein alleiniger Neubau von TIFF löst die direkte
LibreOffice-Abhängigkeit nicht.

Ein vollständig WebP-freier Betrieb erfordert hier mindestens eigene
Paketvarianten für TIFF und LibreOffice oder einen anderen Renderer.
Vor einem solchen Wechsel wären Import und Export, die Behandlung
eingebetteter WebP-Inhalte, CDR, die fünf Referenzraster, die
Paketpflege und die Quellbereitstellung erneut zu prüfen. Ein solcher
Neubau wurde in dieser Prüfung nicht durchgeführt.

## Hinweise für WebP

Beide Alpine-Pakete `libwebp` und `libsharpyuv` verweisen auf denselben
[Quellstand](https://github.com/alpinelinux/aports/tree/af8b48fabd19b69b00f5efe192f461896a38cf74/main/libwebp)
und deklarieren BSD-3-Clause. `sharpyuv/sharpyuv.c` verweist auf die
projektweiten Texte. Die interne Sammlung verlangt jetzt die drei
Originaldateien aus demselben Verzeichnis.

- [COPYING](https://github.com/webmproject/libwebp/blob/v1.6.0/COPYING)
  enthält den Urhebervermerk, die Bedingungen und den Haftungsausschluss.
  Diese Angaben für eine binäre Auslieferung in den Begleitunterlagen
  vorsehen.
- [AUTHORS](https://github.com/webmproject/libwebp/blob/v1.6.0/AUTHORS)
  ergänzt die Zuordnung der Beiträge.
- [PATENTS](https://github.com/webmproject/libwebp/blob/v1.6.0/PATENTS)
  beschreibt den Umfang der zusätzlichen Patentlizenz und ihre Grenzen
  bei Änderungen und Patentstreitigkeiten. Für das konkrete Produkt
  gesondert beurteilen.

## Liberation Mono

Die frühere Nullbreitenprobe bleibt getrennt vom tatsächlichen Export.
Nach dem Gegenversuch sind die horizontalen Vorschübe für alle vier
Schnitte gleich. Die verbliebenen Abweichungen betreffen bei Bold und
Italic ausschließlich U+25D0 bis U+25D3 sowie U+25D6 und U+25D7.
In jeder betroffenen Zweipunktkontur bleibt der Startpunkt gleich.
Der zweite Punkt liegt im Original bei (0, 0), im Export auf dem
Startpunkt. Diese einzelnen Konturen schließen keine Fläche ein.
Der Vergleich erfasst die abweichenden Punktindizes weiterhin.

Im originalen Vorschau-Image mit FreeType 2.14.3 stimmten bei diesen
sechs Symbolen alle 168 Vergleiche von Maskengröße, Position und
Graustufenwerten überein. Verglichen wurden Originaldateien und
unveränderte Testexporte in 14 Größen von 8 bis 256 Pixeln.
Damit ist die Abweichung für diese Darstellung eingegrenzt. Andere
Rasterizer, Hinting, vollständige Texte und Byteidentität bleiben außerhalb
dieser Aussage. Keine Testschrift wurde installiert.

## TeX Gyre

Die sechs Familienmanifeste und README-Dateien des [CTAN-Pakets](https://ctan.org/pkg/tex-gyre)
sind im privaten Nachweis enthalten. Alle 21 vom Decoder verwendeten
OTF-Dateien sowie die zugehörigen acht SFD/FEA- und 13 PFB/FEA-Paare
sind über Dateinamen und Hashes zugeordnet. Die vier Schola-Einträge
verwenden im Manifest `texgyreSchola-`, im Archiv `texgyreschola-`.
Nur diese bekannte Schreibweise wird beim Nachschlagen berücksichtigt.

Beim Abgleich aller in den sechs Manifesten erkannten Dateinamen mit
dem Archiv blieben nach Auflösung der vier Schreibweisen 41 TFM- und
acht OTI-Namen ohne Treffer. Auch im [CTAN-Installationsarchiv](https://mirrors.ctan.org/install/fonts/tex-gyre.tds.zip)
fehlten diese 49 Namen. Dessen 900 Dateien stimmten bytegenau mit den
gleichnamigen Dateien des ersten Archivs überein. Das erste Archiv enthält
zusätzlich die allgemeine README. Die im Decoder verwendeten 21 OTF-Dateien
sind davon nicht betroffen. Die 13 PFB-Dateien sind bereits kompilierte
Schriften. Die ursprünglichen bearbeitbaren Entwürfe sind dadurch nicht
nachgewiesen. Vor Weitergabe der eingebetteten Auswahl mit GUST klären,
welche Zusammenstellung nach den Familienmanifesten und der
[LPPL 1.3c, Abschnitte 2 und 3](https://www.latex-project.org/lppl/lppl-1-3c/)
als vollständige oder kompilierte Fassung gilt.

Für die Rückfrage lassen sich die 49 Einträge auf zwei Muster eingrenzen.
Alle fehlenden Metrikdateien beginnen mit `el-`. Die OTI-Dateien sind
in den Manifesten unter `doc/fonts/tex-gyre/` aufgeführt. Keine der sechs
Familien-READMEs nennt `el-*.tfm` oder `.oti`. Das spricht für eine
Abweichung zwischen den Dateilisten und den veröffentlichten Archiven.
Ob GUST die Einträge bewusst entfallen ließ, bleibt offen.

| Familie | Fehlende `el-*.tfm` | Fehlende `*.oti` |
| --- | ---: | ---: |
| Adventor | 8 | 4 |
| Bonum | 0 | 0 |
| Chorus | 1 | 0 |
| Heros | 16 | 0 |
| Pagella | 8 | 4 |
| Schola | 8 | 0 |

## Alpine-Quellen

Die folgenden Ergebnisse ergänzen den [Dateiabgleich](PILLOW_AND_FONTS_2026-12-17.md#alpine-und-die-grenzen-der-zuordnung).
Die Paketgeschichte belegt die Lizenzangaben der Rezepte. Für die
folgenden Dateien fehlen weiterhin eigenständige Urheberangaben.

| Paket | Beleg |
| --- | --- |
| alpine-base | Der [Release-Commit](https://github.com/alpinelinux/aports/commit/7938794a4d7e04420dc0d336e731b4bf0c4d1b61) änderte das Rezept von GPL auf MIT. |
| alpine-keys | Die [Änderung zu MIT](https://github.com/alpinelinux/aports/commit/7f1f035cf4f7bbea5cf7b65f9bbedc311d735596) steht ausdrücklich in der Historie. |
| krb5-conf | Bereits die [erste Paketversion](https://github.com/alpinelinux/aports/commit/14d9538439981ef7fe2cae68c2795f53494257a1) deklarierte MIT für die Konfiguration. |
| ca-certificates | Die [Korrektur des Paketrezepts](https://github.com/alpinelinux/aports/commit/51999ab9304ec11c68c4ea9e99350ac7570e7f21) erklärt die Deklaration `MPL-2.0 AND MIT`. Für `update-ca.c` ist damit die Zuordnung auf Dateiebene noch offen. |

Für den installierten Helfer `update-ca-certificates` ließ sich der
Quellweg bis zum ersten Import zurückverfolgen.

1. Die [ursprüngliche C-Datei](https://github.com/xynopsis/update_ca_cert/blob/895581cb5afb1b9a00975137f161cbbddea24d71/update-ca.c)
   stimmt mit dem [Alpine-Import](https://github.com/alpinelinux/aports/commit/9478886233d1c78f702cd06744cda520919af611)
   überein. Die geprüfte Historie des Ursprungsprojekts bis `9633ebbb`
   enthält nur Makefile und C-Datei. Ein eigener Lizenzhinweis war
   dort nicht auffindbar.
2. Der Stand in `aports` unmittelbar vor `c9d51a786f` ist bytegleich
   mit dem Import `c17d7322` im eigenen Zertifikatsprojekt.
3. Die [Release-Fassung 20261020](https://gitlab.alpinelinux.org/alpine/ca-certificates/-/tree/20261020)
   bei `2058424f` stimmt mit der Datei im gesicherten Alpine-Quellarchiv
   überein. Zwischen den Übergängen gab es Quelländerungen.

Vor einer Kundenausgabe bei Alpine den zugehörigen
[MIT-Vermerk](https://spdx.org/licenses/MIT.html) für die erzeugten
Systemdateien, Schlüssel und Kerberos-Konfiguration sowie die konkrete
Lizenzgrundlage für den C-Helfer anfordern. Die Herkunftsnachweise allein
begründen keine Vertriebsfreigabe. Es wurde keine Anfrage versandt.
