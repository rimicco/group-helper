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

## Ergänzung 0.2.0-preview.4 · Räume, Overlays und Kontrollansicht

Grundlage: `2011d938ff54e19b3b1dd49a8ef6d30ad928872d`. Freigegebener Änderungsumfang vom 19.12.2026:

| Anforderung | Umsetzung | Prüfung |
| --- | --- | --- |
| Raum erstellen, lokaler Button entfällt | Eine Erstellen-Schaltfläche verwendet immer den Internetmodus. Der lokale Testmodus bleibt ausschließlich für Entwicklungstests erreichbar. | Desktoptest prüft Beschriftung, entfernten Button und Internetargument. |
| Korrigierter Einstiegshinweis | Exakt: „Raum erstellen oder einem Raum beitreten.“ | Desktoptest prüft den vollständigen Text. |
| Cloudflare-Verbindung erklären | Dauerhafter Hinweis sowie Status während Erstellung, Beitritt und Verbindung. Ein Gast verbindet sich über den vorhandenen Tunnel. | Desktoptest für Erstellen-Status; bestehende HTTPS-, Tunnel- und Einladungsprüfungen. |
| Overlay entfernen | Sichtbarer Button direkt unter der Liste und Entf-Taste; auch das Standardprofil löschbar. Geplante Speicheraufträge und offene Fenster werden entfernt. Eine Löschmarkierung verhindert die automatische Wiederherstellung des Standardprofils. | Löschen des letzten Profils, offenes Fenster, ausstehender Speicherauftrag, Neustart und ausdrückliches Neuanlegen. |
| Größere grüne Freigabekästchen | Gemeinsame DPI-skalierte Checkbox-Bilder wie bei Telemetriefeldern; größere Zeilen, grüne Auswahl, Querstrich bei Teilauswahl; Gruppen- und Tastaturbedienung. | Echte Tk-Bilder und Zeilenhöhe sowie Einzel-/Gruppenauswahl geprüft; visuell mit Testdaten kontrolliert. |
| Kontrollansicht im zweiten Monitor | Zusätzlicher Reiter mit Spieler, Thema, Feld, Wert und Datenstatus. Suchfilter, nur vorhandene Werte, Scrollleisten und vollständiger Wert per Doppelklick. | Null/False, fehlende Fremdwerte, Suche, tatsächliche lokale Feldauswertung und Rückkehr zur Kartenansicht. |

Die normale Kontrollansicht enthält 179 Schema-Pfade und zwei abgeleitete Felder für HP und Lebensstatus. Sie fordert während ihrer Anzeige alle eigenen Felder aus dem bereits gestarteten Stream an; sie aktiviert keine Verbindung und erweitert keine Freigabemaske. Andere Teilnehmer liefern weiter ausschließlich freigegebene Werte. Fehlende Fremdwerte heißen deshalb „Nicht empfangen“ und werden nicht als sicher gesperrt oder sicher vom Spiel fehlend ausgegeben. Ein Oberflächentext wie „Teilt keine Telemetrie“ wird nicht als gemessener Lebensstatus behandelt. Die Kontrollansicht im Technikfenster bleibt auf technische Felder begrenzt.

Listenwerte werden bis zu viermal pro Sekunde aktualisiert. Unveränderte Zeilen bleiben bestehen; Such- und Reiterwechsel aktualisieren sofort. Damit bleiben Auswahl und Scrollposition bei eintreffenden Daten nutzbar. Die Kartenansicht wird auch bei verborgenem Reiter weiter bereinigt, wenn Daten wegfallen.

Verschlüsselung bezeichnet den HTTPS-Transport zum Cloudflare-Endpunkt und den Cloudflare-Tunnel, nicht eine Ende-zu-Ende-Verschlüsselung der Raumteilnehmer. Transport, Einladungsprüfung, Freigabeprotokoll und DNS-Ausweichweg werden durch die Beschriftungsänderung nicht verändert.

Prüfumfang vor Veröffentlichung: **31 Tests**, lokal mit X-Display **26 bestanden**, fünf Windows-Prüfungen plattformbedingt übersprungen. Visuelle Kontrolle der Raumseite, grünen Datenfreigabe und Kontrollansicht mit ausdrücklich simulierten Daten; Python-Kompilierung und `git diff --check`. Der Windows-Workflow führt alle 31 Tests sowie Paketierung, Prüfsummenprüfung und ClamAV-Prüfung aus. Der externe Tunnel-Smoke-Test ist weiterhin separat und nicht blockierend; ein automatisierter Spiel-Live-Test ist nicht möglich.

## Ergänzung 0.2.0-preview.5 · Alle Felder vorausgewählt

Im Tab **Telemetriefelder** sind beim Start alle 179 Schema-Pfade einschließlich ihrer Themenkästchen ausgewählt. Im Tab **Datenfreigabe** sind ohne gespeicherte Auswahl alle angebotenen Felder vorausgewählt, einschließlich der abgeleiteten HP-/Statusfelder. Die bislang nicht angebotenen Force-Feedback-Felder bleiben außerhalb der Freigabeauswahl; das Spiel liefert sie laut Dokumentation derzeit nicht.

Eine ausdrücklich gespeicherte Freigabeauswahl hat Vorrang, auch eine vollständig leere Auswahl. Bereits abgewählte Informationen werden durch das Update nicht erneut freigegeben. Der lokale Abruf und das Senden starten weiterhin ausschließlich über **Telemetrie starten** und **Daten teilen**.

Die Desktopprüfung deckt die vollständige Anfangsauswahl, die Themenkästchen sowie gespeicherte leere und eingeschränkte Freigaben ab. Sie prüft außerdem, dass vorausgewählte Felder weder Abruf noch Teilen automatisch einschalten. Die Testsuite umfasst jetzt **32 Tests**; lokal mit X-Display bestehen 27, fünf Windows-Prüfungen werden plattformbedingt übersprungen. Die geplante Versionsprüfung wird beim Schließen ebenfalls abgebrochen, damit auch ein sofortiges Beenden keine späteren Fenster-Callbacks hinterlässt.

## Ergänzung 0.2.0-preview.6 · Strategiekacheln und ruhige Aktualisierung

Stand: 20.12.2026. Grundlage: `3284dd47292c79ca97b1541b0da06029eabc1db7`. Freigegebener Umfang:

| Anforderung | Umsetzung | Nachweis |
| --- | --- | --- |
| Overlay-Inhalte aktivieren | Jede thematische Vorlage erhält alle passenden Schema-Felder in Kompakt; Anzeige weiterhin nur bei vorhandenen Werten. | Vollständige Themenmenge, gültige Nullwerte und spätere Abwahl geprüft. |
| Keine fremden HP-Zeilen | Themenvorlagen enthalten nur ihr Thema; einmalige Migration alter Profile. Gruppen-/Vitalvorlagen und ausdrücklich benutzerdefinierte Profile bleiben für HP geeignet. | Umgebung mit alten HP-/Statusfeldern bereinigt; Benutzerdefiniert unverändert. |
| Aktuelle Raumübersicht | Acht Spalten mit Datenstatus, Kontext, HP/Zustand und Feldanzahl. Während einer Verbindung ausschließlich Raumdaten, auch beim eigenen Eintrag. | Bestehender Raumtest und Sichtbarkeitsprüfung; visuelle Kontrolle mit simulierten Daten. |
| Aussagekräftiger Telemetrietest | Empfangene Frames, neue/wiederholte Folgen, aktueller Verbindungsstatus und gelieferte Felder pro Thema. Scrollbarer Bericht mit Kopierfunktion. | Laufender Stream ohne Vitalwerte bleibt erfolgreich; False als geliefertes Feld; Wiederholungen und alte Diagnosezeilen geprüft. |
| Frei anordenbare Strategie | Dunkle Kacheln, Bearbeitungsmodus, Ziehen/Größenänderung, optionales Raster, lokale Speicherung, Reset und Detailumschaltung. | Gesperrte Bearbeitung, Bewegung, Größenänderung und Wiederöffnung mit gleicher Geometrie geprüft. |
| Ausschließlich geteilte Raumdaten | Getrennter Argumentpfad für Raumdaten und lokale Diagnose. Der Raumserver gibt dem Sender nur dessen bereits erlaubten Datensatz zurück. | Unfreigegebene lokale Werte erzeugen keine Strategiekachel; Freigabemaske und Widerruf auch für den Sender geprüft. |
| Ruhige Anzeige | Vorhandene Kacheln, Textzeilen und Canvas-Balken bleiben erhalten. Geänderte Werte werden gebündelt aktualisiert; konstante Zeilenhöhen und Kachelgeometrie. | Viele aufeinanderfolgende Werte ändern weder Widget-/Canvas-IDs noch Position, Größe, Auswahl oder Scrollposition. |

Die Vorlagenmigration setzt passende Felder einmalig auf Kompakt und entfernt themenfremde automatische Inhalte. Titel, Deckkraft, Rahmen, Position, eigene HUD-Unterdrückung und Löschmarkierung werden erhalten. Ab Version 6 wird eine spätere Abwahl ausdrücklich gespeichert, sodass sie beim nächsten Start nicht erneut aktiviert wird. Für individuelle Themenmischungen bleibt Benutzerdefiniert erhalten.

Rollen und Sitzplätze werden aus `actor.state.crew_role` beziehungsweise `actor.state.seat_name` dargestellt. Fahrzeugnamen stammen aus `vehicle.state.name`, Höhen aus den getrennten Instrumentenwerten über Grund und Meeresspiegel. Keiner dieser Werte beweist eine gemeinsame Schiffsinstanz. Das geladene 179-Pfade-Schema enthält keine eindeutige Fahrzeuginstanz-ID. Fahrzeugkacheln bleiben deshalb je meldendem Spieler getrennt; es gibt keine erfundene Zuordnung, Kapazität, freie Sitzplätze oder manuelle Zusatzdatenquelle. Gleiche Modellnamen werden nicht zusammengefasst. Eigene Raumdaten setzen den neuen Gastgeber voraus; die sonstige Raumübertragung bleibt kompatibel.

Die lokale Kontrollansicht und der separate Technikmonitor dürfen eigene lokale Werte zeigen. Diese werden nicht als Rückkanal in die Strategiekacheln übernommen. Freigabepause, Empfangspause, veraltete Verbindung und fehlende Messwerte werden getrennt dargestellt. Bereits empfangene Werte werden bei Entzug aus den sichtbaren Zeilen und den hinterlegten Texten gelöscht. Gespeichert wird das Layout, kein Messwerteverlauf. Layout-Schlüssel verwenden die Raum-Anzeigenamen einschließlich laufender Nummer bei gleichen Namen, ausschließlich für die lokale Anordnung und niemals zur Schiffszuordnung.

Die verschiedenen Fenster lesen beim Speichern den neuesten Präferenzstand ein und verändern nur ihren Schlüssel. So kann das Speichern eines Layouts keine zwischenzeitlich geänderte Freigabemaske überschreiben. Diese Wechselwirkung ist eigens getestet.

Lokale Prüfung mit X-Display: **38 Tests**, davon **33 erfolgreich**, fünf Windows-Prüfungen plattformbedingt übersprungen. Dazu visuelle Kontrolle der Raumtabelle, Umgebungsfeldauswahl, Strategiekacheln und Testausgabe mit ausdrücklich simulierten Daten; Python-Kompilierung und `git diff --check`. Native Windows-Prüfungen, externe Tunneltests, Paketierung, Prüfsummen und ClamAV folgen im bestehenden privaten Release-Workflow. Ein Spiel-Live-Test und ein hardwareübergreifender Nachweis vollständiger Flackerfreiheit können hier nicht erbracht werden.

## Version 1.0.0 · Regulärer Release

Auf Nutzerwunsch entfällt der Preview-Zusatz. Die Anwendung meldet `1.0.0`, das Release verwendet `v1.0.0` und wird ohne Pre-release-Markierung als aktuelles Release erstellt. Historische Vorschau-Tags bleiben erhalten. Die optionale Auswahl von Testversionen in der Aktualitätsprüfung bleibt verfügbar; für neue Einstellungen einer regulären Version ist sie standardmäßig aus.

Die Windows-EXE erhält Produktversion `1.0.0` und Dateiversion `1.0.0.0`. Der Build prüft die Übereinstimmung von Release-Tag, Anwendungsversion und den tatsächlichen EXE-Metadaten. Diese Versionsressource ist keine Herausgebersignatur. Codesignierung und Lizenzwahl bleiben separate, offene Schritte.

Die vorhandene Versionsprüfung deckt zusätzlich das Upgrade von `0.2.0-preview.6` nach `v1.0.0`, den regulären Kanal ohne Vorschauen, den bereits aktuellen Stand und das Auslassen späterer Testversionen ab. Funktionstests, externe Tunneltests, Paketprüfung, Prüfsummen und ClamAV bleiben im Release-Ablauf enthalten.

## Version 1.0.1 · Abbrechbarer Cloudflare-Raumaufbau

Der bisherige Abbruch nach 30 Sekunden ohne Tunneladresse beziehungsweise 60 Sekunden ohne erfolgreiche öffentliche Erreichbarkeitsprüfung entfällt. Solange der Tunnelprozess läuft, werden ausstehende DNS-Einträge und vorübergehende HTTPS-Fehler im Abstand von zwei Sekunden erneut geprüft. Derselbe Tunnel und dieselbe zugewiesene Adresse bleiben währenddessen erhalten. Die bestehende alternative DNS-Abfrage sowie Hostnamen- und HTTPS-Zertifikatsprüfungen bleiben aktiv. Eine fehlende Komponente, ein beendeter Tunnelprozess oder eine abgelehnte Raumanfrage bleiben tatsächliche Fehler.

Der Hintergrundlauf veröffentlicht den Wartestatus samt verstrichener Wartezeit bereits vor Ausgabe des Raumcodes. Die Oberfläche zeigt ihn an und bietet bis zur Verbindung **Raumaufbau abbrechen**, danach **Raum verlassen**. Ein manueller Abbruch setzt das Stoppsignal; die Hintergrundroutine schließt die Prüfverbindung, den Tunnelprozess und den lokalen Raum. Abbruch vor Zuweisung einer Tunneladresse und während der DNS-Wartezeit wird ohne Fehlermeldung behandelt. Das Schließen des Helfers beendet den Aufbau ebenfalls.

Regressionstests simulieren minutenlange Verzögerungen vor der Adresszuweisung und bei DNS/HTTPS, erfolgreiches Fortsetzen mit demselben Tunnel, manuellen Abbruch in beiden Wartephasen einschließlich Ressourcenfreigabe sowie das tatsächliche Ende des Tunnelprozesses. Der Desktoptest prüft Wartestatus, Abbruchknopf, erneuten Aufbau und die anschließende Freigabe des Raumcodes. Die separate Wartefrist für den Beitritt als Gast bleibt bestehen.
