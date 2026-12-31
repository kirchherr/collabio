# Wartezeit bei Ausfall des Objektspeichers

Stand 31. Dezember 2026, technischer Kandidat `f931fea9`.
Das Profil `interactive` begrenzt die Wartezeit
beim Lesen einer gespeicherten Arbeitsbereichsversion. Es ist für
Standorttests vorgesehen. Die bestehende Installation und die
Voreinstellung `sdk` blieben unverändert.

## Aktivierung und Rückkehr

| Konfiguration | Voreinstellung | Für die Probe |
| --- | --- | --- |
| Compose-Dienst `api` | `SUITE_WORKSPACE_S3_READ_PROFILE=sdk` | `SUITE_WORKSPACE_S3_READ_PROFILE=interactive` |
| Helm ab 0.3.0 | `workspaceS3ReadProfile: sdk` | `workspaceS3ReadProfile: interactive` |

Die Auswahl wird beim Aufbau des PostgreSQL-Repositorys mit
S3-kompatiblem Speicher gelesen. Ein unbekannter Wert verhindert
die Initialisierung. Änderungen erfordern eine neue API-Instanz.
Zur Rückkehr `sdk` wählen oder den Eintrag entfernen und die API
im freigegebenen Wechselverfahren ersetzen. Die Daten bleiben dabei
unverändert. Für die isolierte Probe auf dev001 wurde keine laufende
API ersetzt.

Der [Arbeitsbereich](../../app/suite/platform/workspace_source_objects.py)
erzeugt bei `interactive` einen eigenen Leseclient mit demselben Ziel
und denselben Anmeldedaten. Die Zugriffskontrolle, die exakte
Versionsbindung und der Vergleich von Inhalts-Hash und Länge bleiben
erhalten. Bei einem Fehler gibt es keinen Wechsel auf eine andere
Version, einen anderen Speicher oder den Schreibclient. Schreibvorgänge,
Bucket-Einrichtung, Inventur und die Kontrolle der Aufbewahrungsregeln
verwenden weiterhin die regulären SDK-Einstellungen. Das Profil
ändert keine globalen AWS-Variablen.

## Was die fünf Sekunden umfassen

Ein [Leseaufruf](../../app/suite/storage/s3_compatible_content_store.py)
erhält ein gemeinsames Zeitbudget von fünf Sekunden. Es gilt ab der
Übergabe des Manifest-Abbilds an die Leseausführung. Darin enthalten sind
die optionale Auflösung der wiederhergestellten Version über LIST und
HEAD, die Namensauflösung, GET, Wartezeiten zwischen Versuchen, das
Einlesen des Inhalts und seine Prüfung. Die Datenbankabfrage davor,
weitere Objekte, Übertragung zum Browser und Darstellung liegen außerhalb.
Der Wert ist ein Prüfwert für die Standortabnahme.

Der [Leseclient](../../app/suite/storage/s3_sdk_client.py) verwendet eine
Sekunde für den Verbindungsaufbau und zwei Sekunden für einen blockierten
Socket-Lesevorgang. Pro SDK-Anfrage gibt es im Standardmodus höchstens
zwei reguläre Versuche einschließlich des ersten. Siehe die
[Botocore-Konfiguration](https://docs.aws.amazon.com/botocore/latest/reference/config.html).
Ein Fehler nach Beginn der Inhaltsübertragung beendet den Abruf.
Teildaten werden verworfen. Ein ausdrücklich abweichender Versionswert
in der Antwort wird abgewiesen.

Das [Zeitbudget](../../app/suite/storage/s3_read_budget.py) begrenzt,
wie lange der Aufrufer wartet. Eine bereits laufende Betriebssystem-
oder Netzwerkoperation kann länger dauern. Ein laufender
[Python-Thread lässt sich über ein Future nicht abbrechen](https://docs.python.org/3/library/concurrent.futures.html#concurrent.futures.Future.cancel).
Deshalb belegt jeder laufende Auftrag seinen Platz bis zum tatsächlichen
Ende. Je Prozess teilen sich die Mandanten 16 Plätze. Sind alle belegt,
scheitert der nächste interaktive Abruf sofort mit einem Speicherfehler.
Ein abgelaufener Auftrag darf kein Ergebnis nachliefern. Vor weiteren
SDK-Sendeversuchen und beim Verarbeiten von Datenblöcken wird die
verbleibende Zeit erneut geprüft.

## Ergebnisse auf dev001

In der [Ausgangsprobe](HOSTED_RECOVERY_2026-12-30.md#ausfall-des-objektspeichers)
dauerte eine Fehlerantwort bei gestopptem Quellspeicher einschließlich
Prüfprozess und Metadatenabruf 31,624 bzw. 34,646 Sekunden. In der
ersten neuen Probe dauerten acht gleichzeitige Abrufe zusammen 5,096 s.
Alle acht lieferten den erwarteten Fehler. Der anschließende Kontrollabruf
der geschützten 5-MiB-Version aus dem Ersatzspeicher gelang. Die gesamte
Prüfphase einschließlich dieser Kontrolle und Prozessende dauerte 8,697 s.
Die beiden Messreihen haben damit unterschiedliche Messgrenzen.

Im direkten Vergleich mit 64 KiB großen Leseblöcken endeten die acht
Fehlerfälle nach 5,109 s. Die gesamte Prüfphase dauerte 8,769 s. Beim
gesunden Ersatzspeicher gelangen je Profil 300 Zugriffe auf dieselbe
5-MiB-Version. Der Prüfstand las zuerst mit `sdk`, dann mit `interactive`
jeweils 100-mal pro Parallelitätsstufe. Die Werte enthalten Versionssuche,
Inhaltsprüfung und die Abfrage der Metadaten.

Wegen der höheren Latenz wurde der Vergleich mit 1 MiB großen
Leseblöcken wiederholt. Diese Größe ist im Kandidaten enthalten.
Die Tabelle zeigt p95 in Millisekunden. Die Blockgröße betrifft
ausschließlich das interaktive Profil.

| Gleichzeitige Aufrufer | Lauf 1 · SDK | Lauf 1 · 64 KiB | Lauf 2 · SDK | Lauf 2 · 1 MiB |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 88,12 | 124,09 | 85,49 | 129,31 |
| 4 | 213,33 | 322,09 | 209,21 | 283,64 |
| 8 | 419,48 | 628,71 | 424,62 | 482,35 |

Im zweiten Vergleich gelangen erneut alle 600 Abrufe. Mit acht
gleichzeitigen Aufrufern betrug der Abstand zum SDK 57,73 ms. Bei
einem Aufrufer fiel die interaktive Messung etwas langsamer aus als
mit kleineren Blöcken. Die acht erwarteten Ausfälle wurden innerhalb
von 5,103 s erkannt. Die gesamte Prüfphase dauerte 8,746 s.
Die geschützte Datei und die beiden Office-Versionen waren zuvor nach
7,412 s ohne den ursprünglichen Speicher lesbar.

Der Vergleich zeigt einen Mehraufwand bei gesundem Speicher. Last auf
dem gemeinsam genutzten Host und die feste Reihenfolge können die
Messung beeinflussen. Die Stichproben belegen keine allgemeine
Durchsatzgrenze. Der [Start- und Speichertest](DEV001_OPERATIONS_LOG.md#2026-12-31-workspace-s3-read-limits)
prüfte zusätzlich drei synthetische Objekte aus zwei Mandanten in
beiden Profilen. Die Versionen blieben nach erneutem Aufbau des
Repositorys lesbar. Für beide Profile gelang die Wiederherstellung
in einem getrennten Speicher mit geprüftem Versionsbezug.

### Fehlerfälle im gebauten Runtime-Image

Die [Loopback-Probe](../../tools/hosted_s3_outage.py) nutzt den SDK-Client
gegen einen lokalen HTTP-Server im Container ohne externes Netz. Sie prüft
bei jedem Versuch den Versionsparameter. Die Messwerte stammen aus je
einem Lauf. Die Wartezeit vor einem erneuten Versuch variiert.

| Fall | Anfragen | Dauer in ms | Ergebnis |
| --- | ---: | ---: | --- |
| Dauerhaft HTTP 503 | 2 | 696,99 | Fehler |
| HTTP 503, danach gültige Antwort | 2 | 547,82 | Inhalt korrekt |
| Antwortheader bleiben aus | 2 | 4.160,00 | Fehler |
| Übertragung stockt nach einem Byte | 1 | 2.013,85 | Fehler |
| Verbindung endet vor angekündigter Länge | 1 | 6,23 | Fehler |
| HTTP 403 | 1 | 8,59 | Fehler |
| Ein Byte alle 750 ms | 1 | 5.000,13 | Zeitbudget abgelaufen |

### Wiederholung

Die [Wiederherstellungsprobe](HOSTED_RECOVERY_2026-12-30.md#wiederholung-auf-dev001)
verwendet ab diesem Stand für die gespeicherten Dokumente das interaktive
Profil. Die HTTP-Probe mit synthetischem Modell läuft weiterhin separat.
Die [gezielten Tests](../../tests/test_s3_interactive_reads.py) prüfen
auch den Fall, dass ein überfälliger Abruf den letzten Platz belegt,
und die Rückgabe des Platzes nach seinem Ende.

Für die HTTP-Fehlerprobe im aktuellen Runtime-Image die
[Koordinationsregeln](REMOTE_DEVELOPMENT_HOST.md) und die Sperren aus
`/home/extern/AGENTS.md` einhalten. Vorher den Image-Stand des
Compose-Dienstes prüfen. Den folgenden Aufruf aus dem geprüften
Quellarchiv mit dem zum Kandidaten gehörenden Compose-Override ausführen.

```bash
override=/home/extern/collabio/tmp/s3-20261231-281a1ec3/tuned/review.yml
set -a
source infra/self-hosted/development/versions.env
set +a
docker compose -p collabio -f docker-compose.yml -f "$override" \
  --profile audit-worm-verify run --rm --no-deps -T --entrypoint python \
  audit-worm-verify -W error - --interactive < tools/hosted_s3_outage.py
```

## Vor der Freigabe am Standort

Beide Profile mit dem freigegebenen Datenvolumen und der geplanten
Verteilung auf Mandanten und API-Prozesse vergleichen. Große Dateien
und umfangreiche Versionshistorien können auch bei intaktem Speicher
das gemeinsame Budget überschreiten. DNS, TLS, langsame Verbindungen,
Ausfall einer Speicherzone und Wiederanlauf unter Last getrennt messen.
Insbesondere die Fehlerrate bei belegten Plätzen, die Wiederverfügbarkeit
nach einer Störung und die Laufzeit ganzer Benutzeraktionen festhalten.
Die Grenzwerte für Wartezeit und zulässige Fehlerquote vor dem Wechsel
festlegen. Ein erfolgreiches Entwicklungsergebnis erteilt keine
Standortfreigabe.
