# Last, Wiederherstellung und Ausfälle im Eigenbetrieb

Stand 30. Dezember 2026, Prüfwerkzeuge aus `89b12c5a`. Das
[Betriebsprotokoll](DEV001_OPERATIONS_LOG.md#2026-12-30-hosted-load-and-recovery)
ordnet die Messungen den einzelnen Git-Ständen zu.
Die Probe auf dev001 verwendet ausschließlich
synthetische Daten. Sie prüft drei unterschiedliche Wiederanlaufwege auf
einem einzigen Entwicklungshost. Die [Standortfreigabe](PRODUCTION_V1.md#acceptance-criteria)
bleibt offen.

## Aufbau und Last

Der geteilte Rechner hat acht logische CPUs und rund 62 GiB RAM. Die
Testdienste hatten jeweils
ein Limit von zwei CPUs und 1.536 MiB RAM. Alle Datenverzeichnisse der
Testdatenbanken und Objektspeicher lagen in tmpfs. Das interne Netz hatte
keine veröffentlichten Ports. Diese Konfiguration misst weder die
Latenz eines dauerhaften Datenträgers noch die des Zielnetzes.

Die erste Messreihe nutzte sieben Dienste. Der erweiterte
[Prüfaufbau](../../docker/hosted-drill.compose.yml) enthält zusätzlich
einen leeren Datenbankknoten für den kontrollierten Rückweg.

Der [HTTP-Test](../../tests/rag_workload.py) verwendet einen signierten
Aufrufer, PostgreSQL 18.4 mit pgvector, versionierten MinIO-Speicher
und ein lokales HTTP-Modell mit deterministischen Antworten. Ein
freigegebenes Dokument liefert zwei Abschnitte. Jede Suchanfrage prüft
die autorisierte Fundstelle. Jede RAG-Antwort muss dieselbe Objekt-,
Versions- und Abschnittsreferenz enthalten. Die Messung läuft nach
einem Aufwärmaufruf pro HTTP- oder Suchprofil. Vor der ersten Messung im
Ersatzspeicher wird die geschützte Version einmal gelesen. Jedes Profil umfasst
100 erfolgreiche Aufrufe. Die Tabelle zeigt Millisekunden und die
entsprechenden Rangwerte der sortierten Einzelmessungen.

| Profil | Parallel | p50 | p95 | p99 |
| --- | ---: | ---: | ---: | ---: |
| Modulabfrage über HTTP | 4 | 72,04 | 89,85 | 92,93 |
| Suche bis zum berechtigten Lesen | 4 | 314,72 | 364,60 | 373,97 |
| RAG über HTTP mit Testmodell | 4 | 614,80 | 675,00 | 711,31 |
| Geschützte 5-MiB-Version aus dem Ersatzspeicher | 1 | 71,66 | 100,29 | 115,76 |
| Geschützte 5-MiB-Version aus dem Ersatzspeicher | 4 | 165,43 | 202,16 | 227,16 |
| Geschützte 5-MiB-Version aus dem Ersatzspeicher | 8 | 355,99 | 425,12 | 469,05 |

Die Modulabfrage und Suche liegen in diesem Aufbau unter den
[Roadmap-Richtwerten](../ROADMAP.md#phase-9-security-hardening-performance-und-audit-readiness)
von 300 und 700 ms für p95. Die Auditkette mit 416 Ereignissen wurde
direkt nach den HTTP-Proben in 72,28 ms geprüft. Das vollständige
RAG-Szenario prüft danach unter anderem Rechteentzug und Modellwechsel.
Die abschließende Kette ist deshalb länger.

Alle 600 Messaufrufe der ersten Reihe waren erfolgreich. Die letzten drei Profile messen
den serverseitigen Zugriff mit Versionsauflösung, Datenbankabfrage,
Inhaltsvergleich und Kontrolle der Schutzmerkmale im Manifest. Der
separate Restore-Test prüft die Einstellungen am Speicher. Bei doppelt so vielen
gleichzeitigen Aufrufern von vier auf acht stieg p95 von 202 auf 425 ms.
Der Browserstart, die Übertragung zum Arbeitsplatz und das Rendern fehlen
bei dieser Messung. Das Zwei-Sekunden-Ziel für das Öffnen im Browser
bleibt separat zu prüfen.

## Gleichzeitige Audit-Schreibvorgänge

Die separate [Auditprobe](../../tests/hosted_audit_load.py) schrieb über
acht parallele Aufrufer 2.000 Ereignisse mit eindeutigen Nummern in das
PostgreSQL-Testsystem. Je 1.000 Ereignisse gehörten zu einem der zwei
synthetischen Mandanten. Der erste Lauf dauerte 13,056 s. Pro Aufruf
lagen p50 bei 50,05 ms, p95 bei 77,47 ms und p99 bei 97,07 ms.

Die beiden vollständigen Mandantenketten ließen sich in 133,61 und
97,73 ms laden und verifizieren. Die Nummern waren vollständig und
dem jeweils richtigen Mandanten zugeordnet. Die Kontrolle erkannte
in beiden Kopien das Entfernen des 501. Eintrags. Die Datenbank blieb
dabei unverändert. Eine repräsentative Tagespartition mit realem
Ereignisvolumen steht noch aus. Die Wiederholung benötigte 11,299 s bei
63,77 ms p95 für das Schreiben. Die Kettenprüfungen dauerten 98,30 und
105,43 ms und erkannten erneut beide Lücken.

## Drei Wege zur Wiederherstellung

| Prüfpunkt | Ergebnis | Messgrenze |
| --- | ---: | --- |
| Physische Basissicherung | 0,323 s | `pg_basebackup` und `pg_verifybackup` vor der geschützten Version |
| Logische Kopie | 7,076 s | Dump erstellen, Prüfsumme, Einspielen in leere Instanz, Schema-, Daten- und Rechteprüfung |
| Replik als neuer Primärknoten | 1,766 s | Ab Stoppanforderung bis zum Ende des Recovery-Modus |
| Lese- und Schreibprobe erfolgreich | 5,276 s | Ab derselben Stoppanforderung bis zur bestätigten Version v3 |
| Wiederherstellung zum benannten Zeitpunkt | 0,437 s | Ab Kopie der geprüften Basissicherung bis zur pausierten WAL-Wiedergabe |
| Exakte Objektversionen kopiert | 3,544 s | Ab demselben Wiederherstellungsbeginn einschließlich Prüfung der Speicherregeln |
| Wiederhergestellte Inhalte unabhängig gelesen | 7,581 s | Einschließlich Stopp des ursprünglichen Objektspeichers, Audit-, Office- und Zugriffsprüfungen |

Die Zeiten innerhalb eines Wegs sind kumulativ. Die [Testhilfe](../../tests/hosted_recovery.py)
prüft die Inhalte und Schutzregeln über die Repository- und Office-Dienste.

1. **Logische Kopie.** Der Restore erfolgte in einer eigenen PostgreSQL-Instanz
   mit separatem Datenverzeichnis. Die bestehenden Kontrollen prüften 90
   Migrationen, 97 Tabellen und 586 Zeilen einschließlich Rollen, Richtlinien
   und Schreibschutz. Die geschützte Version v2 war aktuell. Die Auditkette
   mit 452 Ereignissen war gültig und ihr Endhash stimmte überein. Dieser
   Weg nutzte den ursprünglichen Objektspeicher.
2. **Wechsel auf die Replik.** Erst nach der Wiedergabe bis zur bestätigten
   WAL-Position von v2 wurde der alte Testprimärknoten kontrolliert gestoppt.
   Containerstatus und fehlende Erreichbarkeit wurden vor der Promotion
   geprüft. Die Replik lieferte v1 und v2 und speicherte anschließend v3.
   Die Auditkette blieb identisch. Im vorbereiteten Versuch ging keine
   bestätigte Version verloren. Daraus folgt kein allgemeines RPO bei
   einem ungeplanten Ausfall oder Netzverlust.
3. **Rückkehr zu v1.** Fünf archivierte WAL-Segmente wurden per SHA-256
   abgeglichen. Die Prüfung wies eine absichtlich veränderte Sicherungskopie
   ab. Die intakte Sicherung lief bis zum benannten Punkt vor v2. Der
   Ersatzspeicher verweigerte zunächst den Zugriff auf das fehlende Objekt.
   Danach wurden genau drei Versionen für zwei synthetische Mandanten
   übertragen. Nach Stopp des Quellspeichers waren die beiden nativen
   Office-Versionen und der Schreibbeleg lesbar. Ein Konto ohne Freigabe
   erhielt keinen Zugriff. Die geschützte Datei entsprach bytegenau v1,
   v2 und v3 fehlten wie vorgesehen. Die neue Speicherversion hatte Legal
   Hold und COMPLIANCE bis 27. Dezember 2036. Die Manifestfrist endete am
   9. Juni 2036. Auch der mandantenfremde Abruf scheiterte.

Der letzte Weg ist ein isolierter Lesetest im pausierten Zustand.
Die MinIO-Kopie wurde aus der noch verfügbaren Quelle erzeugt. Es gab
keinen Abruf aus einem externen Backup und keinen KMS-Schlüsselwechsel.
Für die Office-Prüfung wurde ein temporärer Auditlogger verwendet. Der
Vergleich der persistenten Auditkette bezieht sich auf den RAG-Testmandanten.

## Verzögerte Replik und kontrollierte Rückschaltung

Im zweiten Durchlauf gelang die erste Übernahme einschließlich Prüfung
von v3 nach 4,768 s. Der alte Testprimärknoten blieb gestoppt. Eine
frische Kopie vom neuen Primärknoten erreichte nach 0,528 s den
Streaming-Zustand. Die Probe hielt die WAL-Wiedergabe dieser Kopie an,
schrieb v4 auf dem aktiven Knoten und wartete auf den Empfang der
bestätigten WAL-Position.

**Trotz vollständigem Empfang war nur v3 sichtbar.** Die Bedingung für
die Übernahme blieb falsch. Erst 0,295 s nach dem Fortsetzen hatte die
Replik die erforderliche Position eingespielt und lieferte v4. Die Probe
stoppte den schreibenden PostgreSQL-Prozess und prüfte dessen Ausfall
und die Wiedergabeposition erneut. Nach 1,089 s war die neue Datenbank
schreibbar. Nach insgesamt 4,428 s ab Stoppanforderung waren v1 bis v4,
die Auditkette, die Office-Versionen und der neue Schreibvorgang v5 geprüft.

Für den Standort folgt daraus eine konkrete Kontrolle. Vor einem geplanten
Wechsel Schreibzugriffe anhalten, die letzte erforderliche WAL-Position
festhalten, ihre Wiedergabe nachweisen und den bisherigen Schreibknoten
zuverlässig sperren. PostgreSQL dokumentiert die
[Empfangs- und Wiedergabepositionen](https://www.postgresql.org/docs/18/functions-admin.html)
und das [Risiko zweier aktiver Primärknoten](https://www.postgresql.org/docs/18/warm-standby-failover.html).
Der Test hatte nur einen kontrollierten Schreiber.
Die Rückschaltung verwendete einen frisch aufgebauten Ersatzknoten.
Eine Rückkehr auf die ursprüngliche Hardware oder das Zusammenführen
abweichender Datenstände war nicht Teil der Probe.

Auch in diesem Durchlauf waren alle 600 Aufrufe erfolgreich. Die
p95-Werte in derselben Reihenfolge wie in der Tabelle lagen bei 87,74,
375,09, 680,87, 88,36, 202,98 und 426,74 ms. Die logische Kopie dauerte
7,202 s. Beim separaten Restore war die geschützte Version mit beiden
Office-Ständen nach 7,414 s unabhängig lesbar. Insgesamt vergingen
97,566 s ab Beginn der Basissicherung einschließlich Rückweg und Leselast.

## Ausfall des Objektspeichers

Die [Folgeprobe vom 31. Dezember](WORKSPACE_S3_READS_2026-12-31.md)
prüft ein optionales Leseprofil mit begrenzter Wartezeit. Für die
ursprüngliche Abfolge mit einem einzelnen Abruf und den folgenden
Messgrenzen den Stand `89b12c5a` verwenden.

Nach dem Stopp des ursprünglichen MinIO-Dienstes lieferte die Datenbank
weiterhin die Metadaten von v3. Der Inhaltsabruf scheiterte nach **31,624 s**
mit einem Speicherfehler. Diese Messung umfasst den Start des Prüfprozesses
und die Metadatenprüfung. Sie läuft nach der erfolgreichen Wiederherstellung.
Der zweite Durchlauf mit v5 benötigte **34,646 s** bis zur Fehlerantwort.
Der Wert ist weder die Wiederanlaufzeit noch eine garantierte Obergrenze.

Eine getrennte Probe mit dem S3-Client des Laufzeitimages simulierte
auf der Loopback-Schnittstelle HTTP 503. Eine Variante antwortete immer
mit 503, die andere lieferte ab dem zweiten Aufruf die erwarteten Bytes.
Die Tabelle nennt pro Fall die Versuche und die verstrichene Zeit im
ersten Durchlauf. Jede Kombination wurde einzeln gemessen. Die Wartezeit
zwischen den Versuchen schwankt.

| Clientprofil | Dauerhafter Ausfall | Fehler nur beim ersten Aufruf |
| --- | --- | --- |
| Unverändertes Image | 5 Versuche, Fehler nach 7.929,97 ms | 2 Versuche, Erfolg nach 726,47 ms |
| Standard, maximal 1 Versuch | 1 Versuch, Fehler nach 7,38 ms | 1 Versuch, Fehler nach 5,92 ms |
| Standard, maximal 2 Versuche | 2 Versuche, Fehler nach 336,39 ms | 2 Versuche, Erfolg nach 483,41 ms |

Die Umgebungsvariable `AWS_MAX_ATTEMPTS` zählt laut
[Boto3-Dokumentation](https://docs.aws.amazon.com/boto3/latest/guide/retries.html)
den ersten Versuch mit. Diese Probe misst eine erreichbare Gegenstelle
mit Fehlerantwort. Beim abgeschalteten MinIO fehlt bereits die Gegenstelle.
Die Wiederholung mit dem finalen Testskript ergab dieselbe Anzahl von
Versuchen und dieselben Ergebnisse. Beim dauerhaften HTTP 503 wartete
der unveränderte Client diesmal 6.441,12 ms.

Für den Zielbetrieb müssen die Verantwortlichen die zulässige Wartezeit
bis zur Fehlermeldung festlegen. Dazu Verbindung, Namensauflösung,
Lesezeit und Wiederholungen zusammen unter paralleler Last messen.
Ein einzelner Versuch verhinderte hier die Erholung nach dem ersten Fehler.
Für produktive Aufrufe wurde keine Einstellung geändert.

## Grenzen der Standortabnahme

Der erste vorbereitete Prüfaufbau brauchte ab Beginn der Basissicherung
80,134 Sekunden einschließlich Ausfällen, Negativproben und der 300
abschließenden Lesezugriffe. Der Aufbau von Testdiensten, die erste
HTTP-Last und die Vorbereitung der Streaming-Replik liegen davor.
Das Standortteam muss Wiederbeschaffung und Entschlüsselung einer externen
Sicherung, reale Datenträger, vollständige WAL-Abdeckung, unabhängige
Schlüsselverwaltung und den Wechsel über den Anwendungseinstieg mitmessen.
Die [Zielwerte](../ROADMAP.md#phase-9-security-hardening-performance-und-audit-readiness)
sind weniger als 30 Minuten für die Wiederherstellung eines kleinen
Mandanten, höchstens 15 Minuten Datenverlust und höchstens vier Stunden
bis zum Wiederanlauf. Die Zeiten hier erfassen nur einzelne Schritte.
Erst am Standort RPO und RTO für die jeweiligen Schutzklassen bewerten.

Offen sind ebenso die Sperrung eines unerreichbaren Primärknotens bei
Netztrennung, ein echter Hostverlust, die Rückschaltung über den
Anwendungseinstieg, automatische Fehlererkennung, das Lastprofil der
Zielnutzer und die Tagespartition
des Audits. Die [bestehende Kollaborationsprobe](../../tests/test_office_collaboration_load_proof.py)
prüft 50 Editoren innerhalb des Testmodells. Sie misst keinen produktiven
WebSocket-Transport. Der Maildienst und ein freigegebener Modellserver
sind nicht Teil dieses Aufbaus. Die Tests erteilen keine Freigabe für
Realdaten, automatischen Failover oder produktiven Verkehr.

## Wiederholung auf dev001

1. Zuerst `/home/extern/AGENTS.md` lesen. Im Projekt
   `/home/extern/collabio` einen neuen privaten Unterordner in `tmp/`
   mit einem überprüften Git-Archiv unter `src/` verwenden. Die
   Arbeitskopie mit separat synchronisierten Änderungen bleibt erhalten.
2. PostgreSQL und MinIO mit den im Compose-Manifest angegebenen Digests
   sowie das zu den Abhängigkeiten passende geprüfte Entwicklungsimage
   müssen lokal auf dev001 verfügbar sein. Keine produktiven Zugangsdaten,
   Netzwerke oder Verzeichnisse eintragen. Im geprüften Stand ist der
   Aufruf aus dem jeweiligen `src/` wie folgt möglich.

```bash
export DRILL_IMAGE=sha256:d40189e7c4967e26104d235c933abae98babbfa70b4e1f91c9f3565a38967f77
bash tools/hosted_drill.sh
```

3. Der [Ablauf](../../tools/hosted_drill.sh) übernimmt die Sperren selbst.
   Er prüft Projekte, Container, Ports, Mounts und das isolierte Netz.
   Bei vorhandenen Testnamen oder fehlenden Images abbrechen und die
   Ursache klären. Die Bereinigung erfordert die passenden Eigentümerlabels.
4. Im ausgegebenen privaten Verzeichnis den Rückgabecode des Laufs, die
   Abschlussmarke `synthetic_rehearsal_complete=true` in `rehearsal.log`,
   die API-Gesundheit und `sha256sum -c SHA256SUMS` prüfen. Auch abgebrochene
   Läufe können eine Prüfsummenliste haben. Den Manifesthash getrennt
   aufbewahren. Rohprotokolle verbleiben auf dem Prüfhost.

### Zusätzliche Einzelproben

Für diese Aufrufe die Koordinationssperren selbst halten, zuerst
`build.lock`, dann `docker.lock`. Vor jedem Start Projekte, Container
und Ports prüfen. Ein eigener frischer `postgres-test` mit tmpfs muss
bereit sein. Bei vorhandenen fremden Instanzen abbrechen. Die
[Auditprobe](../../tests/hosted_audit_load.py) schreibt ausschließlich
synthetische Ereignisse in die Testdatenbank. Die
[Speicherprobe](../../tools/hosted_s3_outage.py) nutzt den vorhandenen
Runtime-Container mit deaktiviertem Netz und einem lokalen HTTP-Server.
Die Aufrufe verwenden die geprüfte Compose-Ergänzung aus
`tmp/continuity-20261230-32004cc1/verified/review.yml` auf dev001.
Vorher die Image-IDs mit dem Betriebsprotokoll vergleichen und aus dem
frischen Archiv unter `src/` arbeiten.

```bash
override=/home/extern/collabio/tmp/continuity-20261230-32004cc1/verified/review.yml
set -a
source infra/self-hosted/development/versions.env
set +a
compose=(docker compose -p collabio -f docker-compose.yml -f "$override")
"${compose[@]}" run --rm --no-deps -T quality \
  pytest -o addopts="" -qs tests/hosted_audit_load.py
"${compose[@]}" --profile audit-worm-verify run --rm --no-deps -T \
  --entrypoint python audit-worm-verify -W error - < tools/hosted_s3_outage.py
```

Die Speicherprobe zweimal mit `-e AWS_RETRY_MODE=standard` und zuerst
`-e AWS_MAX_ATTEMPTS=1`, dann `-e AWS_MAX_ATTEMPTS=2` vor dem Dienstnamen
wiederholen. Zum Abschluss nur die eigens gestarteten Testdienste nach
Eigentümerprüfung entfernen und die Gesundheit der Entwicklungs-API prüfen.
