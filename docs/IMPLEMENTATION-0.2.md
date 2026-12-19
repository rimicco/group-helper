# Umsetzung 0.2.0-preview.1

Stand: 19.12.2026. Grundlage: GitHub-Stand `472779e184cb5048d96c01326849210f9277d9c7`.

## Auftragsumfang und Nachweis

| Anforderung | Umsetzung | Prüfung |
| --- | --- | --- |
| Klare Startbuttons | Einrichtung, Start, Stopp; Raumzugang ohne lokalen Abruf | Desktop-Integrationstest |
| Spielmenü und Passphrase | Geführte Einrichtung, Bearer-Metadaten an den lokalen gRPC-Dienst | Metadatenprüfung und Einrichtungstest |
| Optionale Screenshotübernahme | Zwischenablage/Datei, lokale OCR, prüfbarer Kandidat, temporäre Bilder | Erkennung und Dateibereinigung automatisiert geprüft |
| Optional merken | Betriebssystem-Schlüsselbund; Sitzung ohne Speicherung; Löschen/Ändern | Schlüsselbundadapter mit Test-Backend; kein Klartext-Fallback |
| Deutsche Themen und Felder | Gemeinsamer Katalog für 179 Pfade, Gruppen-/Einzelauswahl | Vollständigkeitsprüfung für sämtliche Pfade |
| Granulare Freigabe | Feldmaske vor dem Senden und im Raumdienst; vollständiger Ersatz des vorherigen Datensatzes | Sperre nicht freigegebener Felder, Widerruf, unbekannte Felder |
| Kompakte Overlays je Spieler | Nur vorhandene Werte; leere Overlays temporär unsichtbar; Details aufklappbar | Mehrspieler-/Nullwertprüfung und echter Tk-Fenstertest |
| Eigene HUD-Werte auslassen | Einstellbare Liste bereits sichtbarer Werte je Overlay | Eigene Werte ausgeblendet, fremde Werte erhalten |
| Gefechtslagebild | Responsive Sci-Fi-Karten, persönliche Themen-/Feldauswahl | Desktop-Integration und visuelle Kontrolle mit simulierten Testdaten |
| Separater Technikmonitor | Eigenes Fenster, ausschließlich Sitzungs-/Leistungs-/Netzwerkdaten | Getrennte Fenster und disjunkte Feldkataloge geprüft |
| Missionsdetails behalten | Revisionsbezogener Cache; Ende/Revision/Kontextwechsel invalidieren | Lange unveränderte Revision und Wegfall geprüft |
| Einmalige Versionsprüfung | Asynchron, stabile/Preview-Versionen numerisch, Link auf Release, keine Installation | Versionsvergleich, Fehlerfall, genau ein Startabruf |
| GitHub-Dokumentation | README, dieses Dokument, vollständige Feldzuordnung | Links und Quellpfade im Repository |

## Kompatibilität und Datenfreigabe

Die bisherige HP-/Status-Übertragung bleibt für ältere Clients kompatibel. Neue Clients senden die Feldmaske ausdrücklich mit. Für weitere Daten benötigen Sender und Empfänger diese Version. Das Legacy-Testprotokoll ohne Maske überträgt weiterhin nur HP/Status; unbekannte zusätzliche Werte werden nicht freigegeben.

Die Freigabe kann bereits übermittelte und von anderen Personen zuvor gespeicherte Informationen nicht nachträglich zurückholen. Sie beendet die weitere Übertragung und entfernt den Wert beim nächsten Sync aus dem aktuellen Raumzustand und den Anzeigen. Der Raum-Anzeigename bleibt sichtbare Teilnehmerinformation.

## Konkrete Grenzen

- Ein Live-Test gegen einen laufenden Star-Citizen-Client konnte in dieser Entwicklungsumgebung nicht stattfinden. Die Authentifizierungsanbindung folgt der offiziellen API-Dokumentation. Lieferumfang und Einheiten sind weiterhin je Spielbuild zu prüfen.
- Die Windows-spezifischen Fensterfunktionen und Paketierung werden im Windows-Workflow geprüft. Die lokale Desktopprüfung verwendet einen X-Display; sie ersetzt keine Prüfung über dem laufenden Spiel.
- Windows-OCR benötigt das lokale Windows-OCR-Sprachpaket. Linux benötigt optional Tesseract. OCR ist fehlertolerante Texteingabe: der Nutzer muss den Kandidaten vor Übernahme kontrollieren.
- Die HUD-Sichtbarkeit wird nicht automatisch aus dem Spielbild ermittelt. Die markierte eigene HUD-Auswahl ist die Grundlage für die Unterdrückung doppelter Angaben.
- Das private GitHub-Repository liefert dem anonymen Versionsabruf keine öffentlichen Release-Metadaten. Die Prüfung meldet dies und blockiert die Anwendung nicht. Zugangstoken werden nicht im Client hinterlegt.
- Force Feedback wird laut offizieller Dokumentation derzeit nicht geliefert. Es bleibt im Rohkatalog kenntlich, ohne reguläres Overlay oder Freigabeangebot.
- Automatisches Installieren von Updates, öffentliche Umstellung und Projektlizenz sind nicht Teil dieses Auftrags.

## Prüfungen

`python -m unittest discover -s tests -v`

Lokal mit X-Display: 25 Tests, 20 erfolgreich, fünf Windows-spezifische Tests plattformbedingt übersprungen. Die Tests verwenden kontrollierte Messwerte und lokale Testserver; sie enthalten keine echten Nutzer-Passphrasen.

Zusätzlich: echte lokale Tesseract-Erkennung eines Testbildes, Python-Kompilierung, `git diff --check`, visuelle Kontrolle des Gefechtslagebilds. Der private Windows-Release führt dieselben Tests unter Windows aus und verpackt die OCR-Datei, Schlüsselbund-Backends und Fremdlizenzen. Der vorhandene Prüfsummen- und ClamAV-Schritt bleibt erhalten. Der externe Tunnel-Smoke-Test ist weiterhin sichtbar und darf bei einer nicht verfügbaren externen Verbindung fehlschlagen, ohne lokale Tests als fehlgeschlagen auszugeben.

## Windows-Nachweis auf GitHub

- [Windows portable](https://github.com/rimicco/group-helper/actions/runs/50515716451): erfolgreich. Alle 25 Tests bestanden, einschließlich nativer Windows-OCR, Windows-Schlüsselbund und echter Fenster. Der normale externe HTTPS-Raumtest mit Beitritt, HP/Status und Sende-/Empfangsfreigabe ist ebenfalls erfolgreich.
- [Private Windows-Vorschau](https://github.com/rimicco/group-helper/actions/runs/50515716475): Paketierung erfolgreich. Der zusätzliche externe Smoke-Test mit künstlichem DNS-Ausfall scheiterte beim Gastbeitritt mit einem Verbindungsfehler. Dieser vorhandene `continue-on-error`-Test wurde nicht verdeckt oder abgeschaltet. Der reguläre Verbindungsweg war im parallelen Windows-Lauf erfolgreich; der DNS-Ausweichweg ist damit nicht durchgängig extern bestätigt.
- Zusätzliche reale lokale HTTP-Raumprüfung: Geschwindigkeit und Treibstoff mit Nullwerten übertragen, nicht freigegebenen Kontostand ausgelassen, einzelnes Feld widerrufen und Senden vollständig abgeschaltet; die Empfängerzustände wurden entsprechend entfernt.

## Quellen

- [Offizielle Telemetrie-Dokumentation](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/telemetry/)
- [Offizielle API-Referenz](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/api/)
- [Microsoft: lokale Windows-OCR](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine)
- [Keyring: Betriebssystem-Passwortspeicher](https://keyring.readthedocs.io/en/stable/)
- [GitHub: Releases](https://docs.github.com/en/rest/releases/releases)

## Ergänzung 0.2.0-preview.2 · Senden und Empfangen

Die bisherigen Sende-/Empfangshaken im Gruppenraum sind durch zwei unabhängige Bereiche mit Start-/Pause-Buttons ersetzt. Datenfreigabe bestimmt weiterhin den Inhalt; die Buttons steuern die jeweilige Übertragung. Die Auswahl wird beim Pausieren nicht verändert.

| Bereich | Buttons | Status |
| --- | --- | --- |
| Eigene Freigabe | Daten teilen / Teilen pausieren | Pause, fehlende Verbindung, fehlende Feldauswahl, gestoppter Abruf, fehlende Werte, ausstehende Bestätigung, aktive Freigabe mit Feldzahl |
| Gruppenempfang | Gruppendaten empfangen / Empfang pausieren | Pause, fehlende Verbindung, keine weiteren Teilnehmer, niemand teilt, noch keine Werte, Daten liefernde Spieler |

Aktives Teilen wird erst angezeigt, wenn der Raum das Senden bestätigt und tatsächlich ausgewählte Messwerte vorhanden sind. Nullwerte und ausgeschaltete Systeme zählen als Daten. Der Empfang hängt nicht davon ab, ob eigene Daten geteilt werden. Bei schmalen Fenstern wechseln die beiden Bereiche untereinander.

Prüfumfang: unabhängige Buttonbedienung, eingeschalteter Empfang bei pausiertem Senden, Zustandswechsel und adaptive Anordnung im Desktoptest; vorhandene/fehlende Werte, ausstehende Raumbestätigung und Filterung eigener bzw. nicht sendender Teilnehmer in den Statustests. Die bisherigen Sicherheits-, OCR-, Raum- und Fensterprüfungen bleiben erhalten.

### Ergänzung 0.2.0-preview.3

Die Start-/Pause-Buttons verwenden reine Textbeschriftungen. Dadurch entfällt eine bei der visuellen Linux-Prüfung beobachtete fehlerhafte Darstellung der vorangestellten Play-Symbole. Verhalten, Freigaben und Statusanzeigen entsprechen Vorschau 2. Die Testsuite umfasst jetzt 27 Prüfungen. Lokal mit X-Display: 22 bestanden, fünf Windows-Prüfungen plattformbedingt übersprungen.
