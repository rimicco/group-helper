# group-helper

Portabler Gruppenhelfer für Star Citizen. Ziel ist ein gemeinsames Fenster für freigegebene Telemetrie wie Gesundheit und Sauerstoff unter Windows und Linux. Jeder sendende Mitspieler soll seine eigenen Werte per Helfer teilen können. Zuschauer sollen dem Raum auch ohne laufendes Spiel beitreten können.

## Windows-Desktopclient

1. Unter [Actions → Windows portable](https://github.com/rimicco/group-helper/actions/workflows/windows.yml) den letzten erfolgreichen Lauf öffnen.
2. Das Artefakt **group-helper-windows-x64** herunterladen und entpacken. Für das private Repository ist die Anmeldung bei GitHub erforderlich.
3. **group-helper.exe** starten und **Telemetrieabfrage von Star Citizen aktivieren** anhaken.

Der Desktopclient nutzt den lokalen gRPC-Telemetriestream auf `127.0.0.1:2942`. Der Telemetriebaum enthält 179 Einzelpfade aus dem beigefügten Schema in acht aufklappbaren Gruppen. Aktiviere jedes Feld per Klick auf das Kästchen neben dem Feldnamen oder mit der Leertaste. Gesundheit und Sauerstoff sind mit ihren Rohwerten für Ist und Maximum vorausgewählt. Wiederholte Werte werden als Listen angezeigt. Doppelklick auf einen Wert öffnet die vollständige Anzeige.

Die Haken steuern die lokale Auswertung. Der Spielclient liefert weiter einen gemeinsamen Stream. Aktivierte Felder zeigen ohne frische Werte **Keine aktuellen Daten**. Bei vorhandener übergeordneter Nachricht behandelt die App implizite Protobuf-Standardwerte wie 0 und false nach dem Schema. Die Anzahl und Auswahl der tatsächlich gelieferten Felder hängt vom Spielbuild und der Spielsituation ab.

Das gebündelte Schema stammt aus [SC Telemetry Deck](https://github.com/Sokren/sc-telemetry-deck/blob/main/schema/sc_extrait.desc) (Git-Blob `b0e9407b00cf4b6dfbe858c975fa71afd210c21e`, [MPL 2.0](telemetry-schema.LICENSE)). Ein kompatibles binäres Descriptor-Set kann als `telemetry-schema.desc` neben der EXE oder der Python-Datei abgelegt werden. Senden und Empfangen werden mit dem Gruppendienst freigeschaltet.

Falls der Stream in 4.10.3 LIVE nicht erreichbar ist, den RSI Launcher vollständig beenden, in PowerShell `setx GRPC_CLIENT_SERVER_ENABLED true` ausführen und anschließend Launcher und Spiel neu starten. Die Unterstützung in 5.0 hängt vom jeweiligen Spielbuild ab. Community-Referenzen sind [SC Telemetry Deck](https://github.com/Sokren/sc-telemetry-deck) und die [Beschreibung des Protobuf-Formats](https://gist.github.com/zolij/5191b9c4ca28c6b476bb679dca34e2a9).

### Aus dem Quellcode starten

Mit Python 3.12 und Tkinter im Repository-Ordner ausführen.

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 group_helper.py
```

## Designentscheidungen

- **Raum öffnen** und **Beitreten** sind eigenständige Aktionen.
- **Eigene Telemetrie senden** und **Telemetrie der Gruppe empfangen** lassen sich unabhängig voneinander und im laufenden Raum umschalten. Standardmäßig sind lokale Abfrage und Senden aus. Empfangen ist an.
- **Telemetrieabfrage von Star Citizen aktivieren** steuert die lokale Datenquelle. Mit eingeschalteter Abfrage und ausgeschaltetem Senden bleiben die Werte in der lokalen Vorschau. Bei ausgeschalteter Abfrage gibt es keine sendbaren Werte. Der Gruppenempfang funktioniert unabhängig davon.
- Bei beiden Optionen aus bleibt die Teilnehmerliste sichtbar. Beim Abschalten des Sendens soll der Raum zuvor geteilte Werte entfernen.
- Die Anzeige unterscheidet 0 % Gesundheit, fehlende Einzelwerte, Warten auf Spieldaten, deaktiviertes Teilen und Offline-Status.
- Spielanbindung, Raumverbindung und Desktop-Anzeige werden als getrennte Komponenten entwickelt. Die Desktop-Anzeige soll die Gruppenwerte direkt darstellen.

## Roadmap

1. **Oberfläche erproben.** Alle vier Sende- und Empfangsmodi mit jeweils ein- und ausgeschalteter lokaler Abfrage sowie die Anzeigezustände in der Vorschau testen. Kompakte Ansicht und Zweitmonitoransicht abstimmen.
2. **Spielanbindung prüfen.** Den lokalen gRPC-Telemetriestream in 4.10.3 LIVE und 5.0 PTU je Build prüfen. Verfügbare Felder, fehlende Daten und Wiederverbindung dokumentieren.
3. **Gruppenräume umsetzen.** Freigegebene Werte über einen Raumdienst verteilen. Mit zwei Internetanschlüssen Sendefreigabe, Empfang, Abschalten und Verbindungsverlust prüfen.
4. **Portable Ausgaben testen.** Eigenständige Builds für Windows und Linux bereitstellen und die Spielanbindung unter Wine oder Proton prüfen.
5. **Integration prüfen.** Anbindung an die SC-Steuerzentrale und eine optionale OBS-Ausgabe bewerten.

## Entwicklungsverlauf

- **11.12.2026** · Verbindungsablauf und Standardwerte festgelegt. Klickbare Vorschau mit simulierten Gruppendaten erstellt. Die lokale Telemetrieabfrage als dritten Schalter ergänzt.
- **11.12.2026** · Windows-Desktopclient mit lokalem gRPC-Leser hinzugefügt. gRPC-Integration mit einem lokalen Testserver geprüft. Die bisherigen HTML- und CMD-Dateien dokumentieren den frühen Entwurf.
- **11.12.2026** · Windows-Starter für die lokale Vorschau ergänzt.
- **11.12.2026** · Aufklappbaren Telemetriebaum mit Einzelauswahl und austauschbarem Descriptor-Set ergänzt.
- **11.12.2026** · Größere Kästchen mit mehr Innenabstand und höherem Kontrast für die Feldauswahl ergänzt.
