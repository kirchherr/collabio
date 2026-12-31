# Native Bibliotheken der Python-Pakete

Stand 17. Dezember 2026. Der Treiberwechsel ist in `db4d4370`, die
Paketaktualisierung in `f8db3621` und die gezielte Auswahl der
Quellrevision in `59fbc068` enthalten.
Das [Betriebsprotokoll](DEV001_OPERATIONS_LOG.md#2026-12-17-native-wheels-and-system-libpq)
enthält Image-Identitäten, Messwerte und Archivprüfsummen.
Für den Eigenbetrieb zählt, welche Bibliotheken ein
Prozess tatsächlich lädt. Für die spätere Auslieferung müssen zusätzlich
die enthaltenen Dateien, Hinweise, Änderungen und Quellen belegt werden.
Die [Anleitung](DISTRIBUTION_READINESS.md) beschreibt den Nachbau.

## Entscheidung für den PostgreSQL-Client

Der isolierte Import auf dev001 ergab drei unterschiedliche Ergebnisse.
Die Werte stammen aus dem geladenen Prozess, der Versionsabfrage von libpq
und der Versionsfunktion der jeweils geladenen libcrypto. Die Probe öffnete
keine Datenbankverbindung.

| Psycopg-Variante | libpq | System-OpenSSL | Weitere über Psycopg geladene OpenSSL-Version |
| --- | --- | --- | --- |
| 3.3.4 mit Binärpaket | 18.0 | 3.5.10 | 3.5.5 |
| 3.3.10 mit Binärpaket | 18.7 | 3.5.10 | 3.5.7 |
| 3.3.10 in Python mit Alpine-libpq | 18.7 | 3.5.10 | keine |

Für Runtime und Vorschau verwenden wir die dritte Variante. Die beiden
älteren Kopien fallen in Versionsbereiche, für die das OpenSSL-Projekt
[spätere Korrekturen](https://openssl-library.org/news/vulnerabilities-3.5/)
dokumentiert. Der Versionsvergleich allein belegt keine ausnutzbare
Schwachstelle im Datenbankzugriff. Die getrennte, statisch eingebundene
OpenSSL-Version 4.1.1 von Cryptography ist weiterhin vorhanden.

Die [Psycopg-Dokumentation](https://www.psycopg.org/psycopg3/docs/basic/install.html)
beschreibt die Python-Variante mit lokal installiertem Client. Im geprüften
Alpine-Image fand die automatische Suche die Bibliothek nicht. Der
[Build-Schritt](../../tools/bind_system_libpq.py) ersetzt die Suche in
`psycopg/pq/misc.py` durch den festgelegten Systempfad. Die Änderung ist
datiert und separat im Image dokumentiert. Das Projekt prüft die ursprüngliche
Datei und aktualisiert den zugehörigen Eintrag im installierten Paketverzeichnis.
Bei einer neuen Version ist die Anpassung erneut zu prüfen.

| Datei | SHA-256 |
| --- | --- |
| Originalmodul aus Psycopg 3.3.10 | `80c2adbfd6dca2c4e28c2a00744f883e740dd70140173f40a54e722ef42db054` |
| Installiertes Modul in beiden Images | `6881ff542475d00dc1279db62b0395dcced3e2e301ff9be51cf7624a15c76dc2` |

Die Wiederholung der Änderung auf der Datei aus dem Quellarchiv ergab
denselben SHA-256-Wert wie im installierten Paket. Dieser Nachweis gilt
für die geänderte Datei. Ein vollständiger Neuaufbau aller Bibliotheken
steht aus.

## Dateiabgleich

Die Zählung umfasst Python-Erweiterungen und Bibliotheken unterhalb von
`site-packages`. Die rechte Spalte zählt nur die Untermenge aus den
privaten Bibliotheksverzeichnissen der Wheels. Die beiden Zahlen je Feld
bezeichnen den [vorherigen Stand](DISTRIBUTION_REVIEW_2026-12-16.md)
und das Ergebnis nach dem Wechsel.

| Image | Native Wheels | Native Dateien | Davon in `.libs/` |
| --- | ---: | ---: | ---: |
| Runtime | 9 → 8 | 26 → 12 | 15 → 3 |
| Vorschau | 10 → 9 | 55 → 41 | 36 → 24 |
| Decoder | 2 → 2 | 30 → 30 | 21 → 21 |

Je betroffenem Image entfallen zwei Python-Erweiterungen und zwölf private
Bibliotheken. Die drei verbleibenden privaten Dateien in der Runtime stammen
aus Cryptography, Pydantic Core und Watchfiles. In der Vorschau kommen 21
von Pillow hinzu. Die Systembibliotheken werden über die separate
Alpine-Paketliste erfasst. Der Neuaufbau der Vorschau zog zusätzlich
`cups-libs` von 2.4.19-r1 auf 2.4.21-r0. Die Bildprüfsummen von drei DOCX-,
einer XLSX- und einer PPTX-Probe blieben gleich.

Neun verschiedene Original-Wheels stimmten mit den Lockfiles überein.
Für alle 41 verschiedenen nativen Dateien, die erfassten Lizenzdateien und
die zugehörigen Metadaten stimmt der Vergleich der installierten Dateien
mit den Originalarchiven. Sieben mitgelieferte Stücklisten wurden gesichert.
Die Komponentenlisten von Watchfiles, Pydantic Core und Cryptography
enthielten 26, 87 und 33 Einträge mit Prüfsummen für Rust-Registry-Pakete.
Nach Zusammenfassung gleicher Versionen blieben 141 Quellarchive. Für jedes
stimmte SHA-256 und es gab mindestens eine mögliche Hinweisdatei.

## Internes Prüfarchiv

Auf dev001 liegt das Archiv unter
`/home/extern/collabio/tmp/wheels-20261217-4307aa43/alpine/internal-review.tar`.
Es enthält die Verzeichnisse `review/`, `supplement/` und `wheels/` mit
1.358, sieben und 231 geprüften Einträgen. Der Vergleich des Archivs
mit den Originaldateien war erfolgreich. Der SHA-256-Wert ist
`58781c51dd284bec9f3c108e54b31b1bb56eb69252cb62cdeefec24c6a99bf23`.
Die Unterlagen sind ausschließlich für die interne Prüfung bestimmt.

## Was offen bleibt

- Vor Auslieferung die Änderung an Psycopg mit dem Originalquellstand,
  den Lizenztexten und der Möglichkeit zum Austausch der Bibliothek prüfen.
  Die Paketdeklarationen für Psycopg und libpq lauten `LGPL-3.0-only`
  und `PostgreSQL`. Diese Prüfung erteilt keine Vertriebsfreigabe.
- Für Pillow und die anderen Erweiterungen zusätzliche C- und C++-Quellen,
  Buildoptionen und lokale Rust-Quellen zuordnen. Eine optionale Komponente
  in der Herstellerliste belegt keine Nutzung im jeweiligen Prozess.
- Die Eignung des Python-Treibers für die Last am Zielstandort mit
  repräsentativen Daten, Abfragen und Verbindungszahlen bestätigen.
  Die [v1-Abnahmekriterien](PRODUCTION_V1.md#acceptance-criteria) bleiben offen.
- Die fünf offenen Alpine-Zuordnungen aus dem vorherigen Bericht, die
  Schriftquellen, eingebetteten Inhalte, Betreiberverträge und die tatsächliche
  Zusammensetzung einer Kundenauslieferung bleiben separat zu prüfen.
