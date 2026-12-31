# Prüfergebnis für Eigenbetrieb und Kundenauslieferung

Stand 16. Dezember 2026 zum technischen Commit `9cf7317b` auf
`kirchherr/kb-write-unit-of-work`. Die Anleitung zum Nachbau steht in
[Eigenbetrieb und spätere Kundenauslieferung](DISTRIBUTION_READINESS.md).
Das [Betriebsprotokoll](DEV001_OPERATIONS_LOG.md#2026-12-16-distribution-review)
ordnet die technischen Nachweise den Images zu.

## Entscheidung zum Umfang

Der vorgesehene erste Einsatz ist der Betrieb auf eigener Infrastruktur.
Eine spätere Installation bei Kunden wird separat vorbereitet. Die internen
Unterlagen enthalten auch Builddateien, Testdaten und unveröffentlichte
Materialien. Für die Kundenausgabe ist eine eigene Auswahl erforderlich.

| Priorität | Was jetzt zu tun ist | Zuständig |
| --- | --- | --- |
| Vor Eigenbetrieb | Paketliste des tatsächlich betriebenen Stacks, Betreiberverträge, Browserhinweise und Rechte an exportierten Dokumenten einschließlich eingebetteter Inhalte prüfen. | Betrieb, Produkt und Lizenzverantwortliche |
| Vor Eigenbetrieb | Die übrigen [v1-Kriterien](PRODUCTION_V1.md#acceptance-criteria) am vorgesehenen Standort belegen. | Betrieb und Abnahmeverantwortliche |
| Vor Kundenauslieferung | Installationsumfang einschließlich Fremddiensten, Modellen, Images, Basis-Layern und Installern einfrieren. Für die konkrete Variante Rechte und Vertriebsbedingungen bestätigen. | Produkt und Lizenzverantwortliche |
| Vor Kundenauslieferung | Korrespondierende Quellen, vollständige Texte, Änderungsnachweise und Buildanleitung prüfen. Insbesondere native Wheel-Bibliotheken und eingebettete Decoder-Inhalte ergänzen. | Release Engineering |
| Vor Kundenauslieferung | Wiederaufbau aus dem Lieferpaket erproben, gegebenenfalls Austausch von Bibliotheken testen und Bereitstellung für den Empfänger nachweisen. | Release Engineering und Abnahmeverantwortliche |

## Nachweis für den Browser

Die Office-Seitenleiste öffnet `/office/licenses` in einem neuen Tab und
trennt das Fenster vom Editor. Desktop- und Mobil-Chromium haben die echte
Route im isolierten API-Container erreicht. Der Text enthält Überschriften für
alle 43 produktiven, nicht optionalen Einträge des Editor-Lockfiles. Der
SHA-256-Wert des erfassten Textes lautet
`496ace8a15a3c03d148ff172b4c0b6ad792895f729af080e01b081400812858c`.
Für das Testsystem wurden keine Dokument- oder Benutzerdaten benötigt.

## Bestand für die interne Prüfung

| Image | CycloneDX-Komponenten | Erfasste Hinweis- und Metadatendateien | HIGH / UNKNOWN der Paketprüfung |
| --- | ---: | ---: | ---: |
| Runtime | 74 | 47 | 21 / 9 |
| Vorschau | 213 | 48 | 86 / 31 |
| Office-Decoder | 106 | 108 | 22 / 14 |

Alle erfassten Python-Distributionen hatten mindestens eine passende Datei.
Eine solche Datei kann nur eine Autorenliste enthalten. Die Vollständigkeit des Textes bleibt daher im Einzelfall zu prüfen. Bei den Lizenzmeldungen gab es keinen CRITICAL-
Treffer. Bei den Schwachstellen gab es weder HIGH noch CRITICAL. Die
[Lizenzprüfung vom Vortag](IMAGE_LICENSE_REVIEW_2026-12-15.md) bleibt die
Ausgangsbewertung für diese Pakete.

Der Eingangsindex enthält 308 geprüfte Einträge für externe Builddateien.
Dazu gehören 180 Dateien für 140 Alpine-Quellpakete, das unveränderte
LibreOffice-APK, der Python-Interpreter, 42 Zuordnungen zu Python-Quellen,
41 Rust-Archive und 43 npm-Pakete. Psycopg und psycopg-binary nutzen
denselben Python-Quellstand. Die einzelnen Alpine-Rezepte, Patches und
lokalen Änderungen sind zusätzlich erfasst. Das private Hauptverzeichnis
enthält 1.332 Dateien im Manifest, darunter 334 verschiedene, anhand des
Dateiinhalts zusammengefasste Texte und Metadatendateien.

Auf dev001 liegt das vollständige interne Prüfarchiv unter
`/home/extern/collabio/tmp/distribution-20261216-21874504/internal-review.tar`.
Der SHA-256-Wert ist
`e81d30e986d9a0ff1b76115bcb8b3494a7d79eee5241403c5243e14af92d2f38`.
Beide Teilmanifeste und der Vergleich gegen die Originaldateien waren erfolgreich.
Das Archiv enthält keine Freigabe zur Weitergabe.

## Acht Fälle ohne Treffer auf der obersten Archivebene

| Quellpaket | Befund und Nachverfolgung |
| --- | --- |
| NSPR | Der Text liegt in `nspr-4.38.2/nspr/LICENSE`. Im Zusatzpaket gesichert. |
| NSS | Die projektweite Datei liegt in `nss-3.133/nss/COPYING`. Auch separate Texte in Teilbäumen prüfen. |
| SQLite | `sqlite-src-3540100/LICENSE.md` stammt aus dem zusätzlichen ZIP. Begleitlizenzen der Buildwerkzeuge separat zuordnen. |
| alpine-base | Das Alpine-Rezept erzeugt Release- und Systeminformationen direkt. MIT-Angabe, Herkunft und erforderliche Beilage klären. |
| alpine-baselayout | Rezept, lokale Konfiguration und die Dateien `services-6.4` und `protocols-6.4` sind vorhanden. GPL-Angabe und Herkunft der IANA-Daten prüfen. |
| alpine-keys | Die im Rezept enthaltenen öffentlichen Verifikationsschlüssel sind erfasst. Den anwendbaren MIT-Hinweis und die Zuordnung zum Paket prüfen. |
| ca-certificates | `certdata.txt` und `c_rehash.c` enthalten Urheberhinweise. `c_rehash.c` nennt MIT, `mk-ca-bundle.pl` enthält eine SPDX-Angabe. Die Weitergabe je Datei beurteilen. |
| krb5-conf | Das Paket erzeugt die Konfiguration aus dem Rezept. Herkunft und MIT-Hinweis für die tatsächlich weitergegebene Konfiguration prüfen. |

## Schriften

Alle 38 installierten TTF-Dateien der Vorschau sind bytegleich mit den
entsprechenden Dateien aus den festgelegten Alpine-Archiven. Die zusätzliche
LGC-Variante von DejaVu ist eine Builddatei. Keine ihrer 21 TTF-Dateien
findet sich mit demselben Hash in dieser Vorschau. Die separat gesicherten
Git-Archive enthalten folgende bearbeitbare FontForge-Dateien.

| Quelle | Commit | SFD-Dateien |
| --- | --- | ---: |
| [Liberation Sans Narrow 1.07.6](https://github.com/liberationfonts/liberation-sans-narrow/tree/5462920fee502b688604472e65af49af951bdd56) | `5462920fee502b688604472e65af49af951bdd56` | 4 |
| [Liberation 2.1.5](https://github.com/liberationfonts/liberation-fonts/tree/4b0192046158094654e865245832c66d2104219e) | `4b0192046158094654e865245832c66d2104219e` | 12 |
| [DejaVu 2.37](https://github.com/dejavu-fonts/dejavu-fonts/tree/0eda8a319c08835009849583cd090bb5b141ce25) | `0eda8a319c08835009849583cd090bb5b141ce25` | 22 |

Der Abgleich verknüpft die Dateinamen mit den Quellen. Einen reproduzierbaren
Neuaufbau der TTF-Dateien belegt er nicht. Im Originalarchiv von Narrow
liegen `License.txt`, `COPYING` und `AUTHORS`. Die Lizenzdatei nennt GPL v2
mit Ausnahmen, Alpine deklariert GPL-2.0-or-later. Die intern angegebene
Schriftversion 1.07.5 weicht vom Paket 1.07.6-r2 ab. Vor Weitergabe sind
Versionswahl, Bedingungen und das konkrete Nutzerrecht getrennt zu bestätigen.
Für die 36 eingebetteten Schriftdateien des Decoders weiterhin die
[separate Bestandsliste](IMAGE_FONT_INVENTORY_2026-12-15.tsv) und die
PSCat-Hinweise verwenden.
