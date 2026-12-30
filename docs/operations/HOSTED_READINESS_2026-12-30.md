# Eigenbetrieb am 30. Dezember 2026

**Die Produktivfreigabe bleibt offen.** Die [zwölf Abnahmekriterien](PRODUCTION_V1.md#acceptance-criteria)
gelten auch für den Eigenbetrieb. Die [Entwürfe für Alpine und GUST](DISTRIBUTION_READINESS.md#vorbereitete-rückfragen-zur-späteren-auslieferung)
betreffen vor allem die spätere Image-Weitergabe. Keine Anfrage wurde verschickt.

## Befunde vor dem Neubau

Der Offline-Scan der drei gespeicherten Images mit Daten vom 30. Dezember
meldete in der Vorschau GLib 2.88.4-r0 als CRITICAL für
[CVE-2026-58016](https://access.redhat.com/security/cve/cve-2026-58016).
Der Befund betrifft die Verarbeitung von D-Bus-Introspektionsdaten.
Der Scan belegt die Paketversion. Eine Erreichbarkeit über Dokumentinhalte
wurde nicht untersucht. Die Vorschau verlangt jetzt GLib 2.88.4-r1.

Für krb5-libs 1.22.4-r0 in allen drei Images lautete der Schweregrad
UNKNOWN. Der [CVE-Eintrag](https://www.cve.org/CVERecord?id=CVE-2026-155441)
beschreibt den Administrationsdienst kadmind. Aus dem Bibliotheksfund
lässt sich kein laufender Administrationsdienst ableiten. Die gemeinsame
Basis verwendet jetzt 1.22.5-r0. Die vorherige SQLite-Revision
3.54.1-r1 war im Alpine-Index nicht mehr verfügbar. Der erste Neubau
scheiterte an dieser Festlegung. Die Basis verwendet jetzt 3.54.1-r2.

Der [Neubau d7493ffb](DEV001_OPERATIONS_LOG.md#2026-12-30-hosted-office-and-dependency-checks)
bestand die erneuten Scans ohne hohe oder kritische Sicherheitsbefunde.
In den Images verbleiben Meldungen zu pip und zlib sowie in den Office-Images
zu Pillow. Der Secret-Scanner markiert in Runtime und Vorschau weiterhin
die öffentliche Kennung in `roadmap_dashboard.py`, Zeile 339. Diese
Meldungen für den Freigabestand erneut bewerten. Die Lizenzberichte
weisen separat 127 HIGH und 54 UNKNOWN über die drei Images aus.
Das sind Meldungen je Image, darunter Mehrfachnennungen derselben Pakete.

## Auslieferung an Browser

Bei der laufenden Entwicklungs-API auf Port 8000 und im isolierten
Runtime-Image vom 18. Dezember lieferten alle drei öffentlichen Pfade
Status 200. Der identische Lizenztext allein hätte den unterschiedlichen
Editorstand verdeckt. Das am 30. Dezember neu gebaute Runtime-Image
lieferte in allen drei Fällen die gleichen Bytes wie das geprüfte Image
vom 18. Dezember. Der Lizenztext mit 43 Paketzuordnungen stimmt mit dem
internen Prüfexemplar überein.

| Route | Laufende Entwicklungs-API, SHA-256 | Runtime vom 18. Dezember, SHA-256 |
| --- | --- | --- |
| `/office` | `2585854db7e2ce65aa29c683de46151b31edd39949560305c8c3f1a367ad9d89` | `3cefad2541fa1efad19bfaafaaa0d29d1dd9fbda4952e051c9f3ea928199252e` |
| `/office/editor.js` | `84e1b54d909b2b4bc65e5996d37061740fb0a4b2ce62ac3a7609d84b248e7d21` | `aca80cda66c415325da4dd10c54e55ee1a6beff5dbc35f7a2b1f8d8a35571f19` |
| `/office/licenses` | `496ace8a15a3c03d148ff172b4c0b6ad792895f729af080e01b081400812858c` | `496ace8a15a3c03d148ff172b4c0b6ad792895f729af080e01b081400812858c` |

Der [Runtime-Test](../../tools/runtime_image_smoke.py) läuft bereits in
PR- und Release-Workflows. Er ruft die gepackte Anwendung über ASGI ohne
Netz, Testserver oder Anmeldedaten auf. Er folgt der Versionsangabe im
Modul-Link und vergleicht HTML, JavaScript und Lizenztext mit den
Image-Dateien. Der Lizenzlink muss im HTML vorhanden sein. Er erwartet
404 für die beiden internen Builddateien unter `/office/` und 401 für
den anonymen Zugriff auf `/v1/office/documents`. Der bestehende
[Inventarabgleich](../../tools/scan_evidence.py) kontrolliert zusätzlich
die Paketangaben im Lizenztext.

Beim Standorttest die drei Antworten über den vorgesehenen Ingress mit
dem Eintrag `office_sha256` des freizugebenden Image-Laufs vergleichen.
Den tatsächlich verlinkten JavaScript-Pfad einschließlich Versionsparameter
verwenden. Vor dem Hashen die HTTP-Inhaltskodierung auflösen. Bei
Abweichungen Image-Digest, Routing und Cache prüfen. Erst nach Abgleich
den Lizenzlink im Browser und die Anmeldung mit dem echten IdP prüfen.
Der ASGI-Test erfasst weder Proxy-Verhalten noch JavaScript-Ausführung.

## Was ohne Modellserver und sudo als Nächstes möglich ist

Die [ergänzende Probe auf dev001](HOSTED_RECOVERY_2026-12-30.md) enthält
Lastmessungen, einen logischen Restore, eine Replikübernahme und eine
Wiederherstellung mit separatem Objektspeicher. Die folgenden Aufgaben
beziehen sich auf den tatsächlichen Standort.

| Verantwortlich | Nächster Schritt | Benötigter Nachweis |
| --- | --- | --- |
| Betrieb und Produkt | Zielumgebung, OIDC, Datenbankrollen, Objektspeicher, erlaubte Netze, Lastprofil und Verantwortliche festlegen. Installations-, Upgrade- und Rückkehrprobe im autorisierten Testbereich planen. | Versionierte Konfiguration, freigegebene synthetische Testfälle, Messgrenzen und Verantwortliche. |
| Repository-Administration | Staging und Produktion mit unabhängigen Prüfern, zulässigen Referenzen und Selbstfreigabeschutz einrichten. Regeln und Umgehungsrechte prüfen. | Die [Regelprüfung](../REPOSITORY_GOVERNANCE.md) vom 30. Dezember ergab fünf Regeln auf main und null Deployment-Umgebungen. Abgelehnte und genehmigte Probe protokollieren. |
| Betrieb, Security und Change | Standort-Backup, WAL-Kette, isolierten Restore, KMS-Zugriff, Sperrfristen, Legal Holds und kontrollierten Wechsel der Primärseite proben. | Wiederherstellungszeiten und unabhängige Signaturen für dieselbe [Kontinuitätsakte](PRODUCTION_CONTINUITY_DEPLOYMENT_GATE.md). |
| Security und Prozesseigner | Unabhängigen Test und Nachtest organisieren, GoBD-Prozessprobe und Kontrollzuordnung abnehmen. | Bericht, Entscheidungen zu Befunden, rückverfolgbare Objektversion und signiertes Auditpaket für denselben Release. |
| Produkt und Lizenzverantwortliche | Umfang des tatsächlichen Betriebs einschließlich Browsercode, Exporte, eingebettete Inhalte und Zusatzdienste bewerten. | Dokumentierte Entscheidung für diese Betriebsform. Die spätere Kundeninstallation erfordert eine eigene Prüfung. |

## Technische Abhängigkeiten

- Die laufende Entwicklungs-API auf Port 8000 meldete einen deaktivierten
  Pilotschalter. An den konfigurierten Pfaden waren weder Kontinuitätsbericht
  noch Vertrauensrichtlinie für die Unterzeichner vorhanden. Die
  Umgebungsvariablen für Antwort- und Embedding-Modell-IDs waren leer.
  Es wurden nur fünf Ja-Nein-Werte erfasst. Das ist keine Aussage über
  eine andere Installation oder den Datenbankbestand.
- Die isolierte Inotify-Probe für UID 0 konnte auf dev001 keine der
  drei Instanzen öffnen. Das Limit lag bei 128, das Prozesslimit bei
  1.048.576 offenen Dateien. Erst nach verfügbarer Kapazität die
  [Knotenprobe](SELF_HOSTED_PROVIDER_DEVELOPMENT.md#inotify-capacity-before-starting-nodes)
  mit udev und drei bereiten Knoten wiederholen. Die Messung gilt für
  diesen Entwicklungshost.
- Für Modellbetrieb und persistentes RAG fehlen weiterhin der zugelassene
  Dienst mit URL, Protokoll und TLS-Vertrauen, beide Modellstände mit
  Digests sowie der autorisierte Daten- und Benutzerumfang. Erst dort
  Indexierung, exakte Zitate, Rechteentzug, Neustart und Last prüfen.
  Keine Zugangsdaten in den Handoff aufnehmen.
