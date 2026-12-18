# Go-live-Review der Suite vom 15. Dezember 2026

Ausgangspunkt ist `5291c4a3` auf `kirchherr/kb-write-unit-of-work`. Die technischen Änderungen
liegen in `2010609e`, `153420e4`, `963ab247` und `c5023966`. Der Review konzentriert
sich auf den Weg von einer Anfrage zum Modell, die Freigabe der gebauten Images und die
Abnahme am Zielstandort. Die [zwölf v1-Kriterien](PRODUCTION_V1.md#acceptance-criteria)
bleiben der Maßstab für die Produktionsentscheidung. P0 blockiert die Freigabe, P1 gehört
vor die Nutzung mit echten Daten, P2 kann nach der ersten Abnahme folgen.

## Aktueller Befund zu `cc84c359`

**Keine Produktionsfreigabe.** Der [Lizenzkatalog](IMAGE_LICENSE_REVIEW_2026-12-15.md)
ordnet die 183 verbliebenen Paketmeldungen den geprüften Images zu. Der Decoder
enthält nur noch eine Python-Installation, 106 Komponenten und 36 Lizenzbefunde.
Die statische Vorschau umfasst 213 statt 361 Komponenten. Die optionalen
Medienmodule und ihre Abhängigkeiten über GTK, Qt und GStreamer entfallen.
Alle fünf Vergleichsdokumente ergaben identische Rasterbilder. Ohne Liberation
Sans Narrow änderte sich der Umbruch. Die Schrift bleibt separat versioniert.
Die drei Paket-Scans zeigen keine kritischen Lizenzbefunde. Die Freigabe des
geänderten LibreOffice-Pakets, passende Quellen und die Rechte an Schriften und
eingebetteten Inhalten bleiben offen.

Der getaggte Workflow prüft die gespeicherten Archive und ordnet Meldungen und
Stücklisten vor dem Registry-Zugriff den getesteten Images zu. Die manuelle Promotion
prüft die Umgebung vor und nach der Freigabe. Die öffentliche GitHub-API bestätigt
weiterhin null Umgebungen. Der Hauptbranch verlangt beide Prüfungen. Die tatsächlichen
Bypass-Rechte müssen durch die Administration nachgewiesen werden.
[Prüfprotokoll](DEV001_OPERATIONS_LOG.md#2026-12-15-headless-office-and-font-review)

## Vorheriger Befund zu `6072d0c6`

**Die Produktionsfreigabe bleibt gesperrt.** Im neu gebauten Decoder auf dev001 sind
beide kritischen Lizenzbefunde entfallen. Die Prüfung umfasst 192 Komponenten, davon
41 Rust-Pakete. Lizenzhinweise der Stufen HIGH (46) und UNKNOWN (23) bleiben zur Prüfung.
Der Scanner entscheidet weder über die Rechte an den Schriften noch über die Zulässigkeit
einer konkreten Distribution. Für alle drei geprüften Images liegen die Schwachstellen
unter HIGH. [Messwerte und Prüfumfang](DEV001_OPERATIONS_LOG.md#2026-12-15-eps-and-inotify)

Beim Knotenstart fehlt UID 0 auf dev001 die Kapazität für zusätzliche Inotify-Instanzen.
Die neue Vorprüfung bricht in diesem Fall vor dem Start ab. Die Hostadministration muss
die Nutzung prüfen und bei Bedarf das gemeinsame Limit anpassen. Bis zur erfolgreichen
[Wiederholungsprüfung](SELF_HOSTED_PROVIDER_DEVELOPMENT.md#inotify-capacity-before-starting-nodes)
bleibt die Erstbereitstellung offen. Die drei bestehenden Knoten laufen weiter.

## Decoder-Alternativen

Die Auswahlkriterien sind der Import bestehender EPS-Dateien, die Transparenz unbemalter
Flächen, die Isolation ausführbarer Eingaben und eine prüfbare Stückliste. Nur PSCat und
der bisherige Ghostscript-Decoder wurden als ausführbare Varianten auf dev001 geprüft.

| Variante | Bewertung | Entscheidung |
| --- | --- | --- |
| [Ghostscript](https://ghostscript.com/faq/) | Der bisherige Decoder bestand die Bildtests. Die ausgelieferten Alpine-Pakete Ghostscript und jbig2dec lösten zwei kritische Lizenzbefunde aus. Der Hersteller bietet auch kommerzielle Lizenzen an. | Eine abweichende Distribution erfordert eine verifizierte Lizenzgrundlage und ein neu geprüftes Image. Keine Ausnahme für die bisherigen Pakete. |
| [Pillow EPS](https://pillow.readthedocs.io/en/stable/handbook/image-file-formats.html#eps) | Pillow kann bestimmte eingebettete Rasterdaten direkt lesen. Für allgemeine EPS-Grafiken zieht es Ghostscript heran. | Pillow bleibt für PNG und JPEG. Der Wechsel der Python-Schnittstelle allein löst das Problem nicht. |
| [CairoSVG](https://cairosvg.org/documentation/) oder Vorabkonvertierung | CairoSVG deckt SVG ab. Eine verpflichtende Vorabkonvertierung würde Autoren den direkten EPS-Import nehmen. | SVG bleibt unverändert. Kein externer Konvertierungsdienst erhält Dokumentinhalte. |
| [PSCat](https://github.com/PSCatLabs/pscat) 0.8.0 | Eigenständiger Rust-Interpreter mit PNG-Ausgabe. Im geprüften Quellpaket stehen MIT oder Apache-2.0 für den Code sowie zusätzliche Bedingungen für Schriften und weitere Inhalte, darunter OFL-1.1, LPPL-1.3c und CC-BY-4.0. | Technischer Kandidat im isolierten Decoder. Der Build erfasst die Abhängigkeiten im Binärprogramm und legt Lizenztexte bei. [Entscheidung und Grenzen](../../ARCHITECTURE_DECISIONS/ADR-0132-native-office-vector-image-import.md#amendment-on-2026-12-15) |

Der Vergleich belegt keine vollständige PostScript-Kompatibilität. Vor der Auslieferung
soll das Office-Team repräsentative EPS-Dateien mit verwendeten Schriften, Kurven,
Beschnitt und Farbräumen visuell abnehmen. Lizenzverantwortliche prüfen die mitgelieferten
Hinweise und den konkreten Vertriebsweg. Der bisherige Stand des getaggten Release-Workflows
umfasst weiterhin nur Runtime und Vorschau.

## Frühere Folgeprüfung zu `c5023966`

**Die Produktionsfreigabe bleibt gesperrt.** Der [technische Stand](https://github.com/kirchherr/collabio/actions/runs/49518034485)
trennt die Werkzeuge vom privilegierten K3s-Knoten. Alle 4.149 Tests auf dev001 bestanden.
Der Quellscan enthält keine hohen oder kritischen Befunde. Beim Decoder blockieren zwei
kritische Lizenzbefunde den Pflichtcheck. Die beiden P1-Umbauten sind im
Code umgesetzt. Für den Produktivbetrieb fehlen weiterhin die Lastmessung am echten
Dienst und die Entscheidung zu den Decoder-Lizenzen.

## Ergebnis des ersten Durchlaufs zu `153420e4`

Auf dev001 bestanden 4.142 Tests für den
Anwendungscode. Im [GitHub-Lauf zum Paketupdate](https://github.com/kirchherr/collabio/actions/runs/49490774253)
war `quality` grün. Im Job `supply-chain` scheiterte der Repository-Scan. Der Runtime-Scan,
die Lizenzprüfung, die CycloneDX-Erzeugung sowie Export und Upload der Nachweise liefen
erfolgreich weiter. Die damalige Prüfung auf dev001 wies DS-0002 aus.
[Prüfprotokoll](DEV001_OPERATIONS_LOG.md#2026-12-15-gateway-and-release-review)

## Offene Entscheidungen und Umbauten

| Priorität | Befund und Auswirkung | Verantwortlich und prüfbarer Abschluss |
| --- | --- | --- |
| P0 | Die bisherige Veröffentlichung umfasst Runtime und Vorschau. Medienbibliotheken, Quellmaterialien, Schriften und Ausnahmen erfordern eine Bewertung für den Vertriebsweg. | Produkt, Paketpflege und Lizenzverantwortliche bearbeiten die [Einzelfälle](IMAGE_LICENSE_REVIEW_2026-12-15.md). Vor einer Decoder-Auslieferung Bildqualität abnehmen und dessen Digest, SBOM, Lizenzprüfung und Herkunftsnachweis in den Freigabeprozess aufnehmen. |
| P0 | GitHub meldete am 15. Dezember fünf aktive Regeln auf `main`, darunter beide Pflichtchecks, und null Deployment-Umgebungen. Die öffentliche Antwort belegt die Bypass-Liste nicht. | Administration benennt unabhängige Reviewer, richtet geschützte Umgebungen für Staging und Produktion ein und verifiziert Branch-Regeln, Selbstfreigabe und Bypass-Rechte. Ein abgelehnter und ein genehmigter Probelauf müssen nachvollziehbar sein. [GitHub](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) · [Repository-Regeln](../REPOSITORY_GOVERNANCE.md) |
| P0 | Die synthetische Wiederherstellung und der leere geschützte Bestand in `tenant-demo` liefern keinen Standortnachweis. Frist und Legal Hold gelten je Objektversion. | Betrieb prüft den vollständigen autorisierten Mandantenbestand, WAL, Offsite-Restore, KMS und kontrollierten Wechsel des Primärsystems. Change, Security und Betrieb signieren dasselbe Paket unabhängig. [Object Lock](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-lock.html) · [Betriebsverfahren](BACKUP_FAILOVER.md#historical-record-protection) |
| P0 | Die echte Modellbereitstellung und der zugelassene Datenbestand fehlen. Eine Modellliste vor dem Aufruf garantiert keine unveränderliche Zuordnung während der Verarbeitung. | KI-Betrieb fixiert die Modellartefakte, beschränkt Änderungen am Dienst und liefert URL, Protokoll, TLS-Vertrauen, beide Digests, Mandant und freigegebene Versionen. Abnahme mit Indexierung, exakten Zitaten, Rechteentzug, Neustart und Lastmessung. [RAG-Profil](../RAG_SECURITY_MODEL.md#persistent-query-endpoint) |
| P0 | Externer Pentest, Nachtest und Freigabe der standortspezifischen Verfahren stehen aus. | Security und Prozesseigner binden Bericht, Befundentscheidungen, Nachtest, GoBD-Prozessprobe und signiertes Auditpaket an dieselbe Version. [Abnahme](PRODUCTION_V1.md#acceptance-criteria) · [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final) |
| P2 | Im Ausgangsstand registriert `app/main.py` 276 Routen direkt. `product_cockpit.py` umfasst über 2 MB. Änderungen an einzelnen Funktionen erfordern die Prüfung sehr großer Dateien. | Weitere Router entlang von Fachgrenzen auslagern, zuerst Knowledge Base. Im Cockpit lesende Darstellung und Freigabeentscheidungen getrennt testen. Pro Schritt OpenAPI-Pfade, Berechtigungsfehler und Audit-Ereignisse vergleichen. [FastAPI](https://fastapi.tiangolo.com/tutorial/bigger-applications/) |

## Nachweise zu den drei Folgeaufträgen

| Priorität | Umsetzung | Verbleibende Abnahme |
| --- | --- | --- |
| P0 | Der [Storage-Exporter](../../infra/self-hosted/development/storage-export.compose.yml) läuft ohne Root und ohne Netz. Zwei frische Builds ergaben dasselbe SHA-256-Archiv. Das unveränderte K3s-Image prüft die eingebundenen Werkzeuge vor der Nutzung. Die abgelaufene Ausnahme wurde entfernt. | Der Probelauf auf dev001 scheiterte beim Initialisieren von Inotify. Betrieb prüft vor der nächsten Knotenbereitstellung die Hostkapazität und weist die Antwort von udev sowie drei bereite Knoten nach. Die bestehende Installation bleibt unverändert. |
| P1 | [Direkte Inferenz](../../app/suite/platform/inference_api.py) berücksichtigt die gespeicherten Klassen. Direkte Anfragen und RAG teilen sich die PostgreSQL-Rechteprüfung. Modellaufrufe und Embeddings haben ein Zeitbudget und ein [Parallelitätslimit je Mandant und Prozess](../../app/suite/llm_gateway/limits.py). | Vor Betrieb mit Echtdaten die Standardwerte von vier Aufrufen und 30 Sekunden am freigegebenen Endpoint vermessen. Mehrere Worker vervielfachen die Kapazität. |
| P1 | Die [CI](../../.github/workflows/ci.yml) prüft drei Images einzeln. Jeder Lauf bindet Sicherheitsbericht, Lizenzbericht und SBOM an die Konfiguration des getesteten Archivs. Der Pflichtcheck verlangt den Erfolg aller drei Läufe. | Die Freigabe des Decoders bleibt eine eigenständige P0-Entscheidung. Die CI veröffentlicht keine Images. |

## Umgesetzte Änderungen des ersten Durchlaufs

| Befund im Ausgangsstand | Änderung und Nachweis |
| --- | --- |
| Die generische API akzeptierte Vorlagen mit Quellenpflicht ohne serverseitige Quellenauswahl. Eine leere Menge bestand die Teilmengenprüfung der Datenklassen. | Eigener Router für Inferenz und RAG. Direkte Anfragen mit RAG-Zweck oder quellenpflichtiger Vorlage erfordern den Fachablauf. Die Policy lehnt leere Klassen ab. Validierungsfehler geben den Eingabetext nicht zurück. [Router](../../app/suite/platform/inference_api.py) · [API-Tests](../../tests/test_api.py) |
| Normale Ollama-Inferenz nutzte einen anderen Pfad als dauerhaftes RAG. Beide HTTP-Adapter luden vollständige Antworten in den Speicher und konnten beliebige Werte in Text umwandeln. | Gemeinsames Transportmodul mit 2 MiB Grenze, direkter Verbindung und Prüfung der Antwortstruktur. Genau ein passender Ollama-Digest vor dem Versand. Die RAG-Autorisierung folgt der Modellprüfung. [Tests](../../tests/test_model_transport.py) · [OWASP API10](https://api-security.owasp.org/editions/2023/en/0xaa-unsafe-consumption-of-apis/) · [Ollama](https://docs.ollama.com/api/tags) |
| Bei identischen Eingaben zog die Neuerzeugung vier neue Laufzeitabhängigkeiten und eine neue Ruff-Version. | Gemeinsamer UTC-Stichtag für alle drei uv-Auflösungen. Zwei Durchläufe auf dev001 ergaben identische Dateien. Updates erfolgen als überprüfbare Änderung des Stichtags. [uv](https://docs.astral.sh/uv/concepts/resolution/#reproducible-resolutions) |
| Der Build-Cache enthielt noch Kerberos 1.22.3-r0. Der frische GitHub-Build konnte diese exakte Bindung nicht mehr auflösen. | `krb5-libs` ist für Alpine 3.24 auf 1.22.4-r0 aktualisiert. Der Betriebsnachweis umfasst einen Build ohne Schicht-Cache. [Alpine-Paket](https://pkgs.alpinelinux.org/package/v3.24/main/x86_64/krb5-libs) |
| Ein früher Scanfehler übersprang die übrigen Nachweise. Die CI lud bisher den kompletten Bericht hoch. | Unabhängige Folgeschritte sammeln trotz Befund weitere Ergebnisse. Scannerfehler bleiben wirksam. Der Export übernimmt festgelegte Metadatenfelder und prüft das Vorhandensein der Berichte. [Export](../../tools/scan_evidence.py) · [GitHub-Statusbedingungen](https://docs.github.com/en/actions/reference/workflows-and-actions/expressions#status-check-functions) |
| Der Release-Workflow prüfte den Quellbaum nicht erneut und ermittelte das Signaturziel durch Auflösen eines veränderlichen Tags und Auswahl des ersten Repository-Digests. | Vor der Veröffentlichung prüft Trivy den Quellbaum. Der Publisher liest den Digest aus dem Push, lädt genau diesen Digest, vergleicht die Image-ID mit dem geprüften lokalen Build und verlangt einen identischen zweiten Push-Beleg. [Publisher](../../tools/publish_release_image.py) · [Docker](https://docs.docker.com/reference/cli/docker/image/pull/) · [GitHub-Attestierungen](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations) |
