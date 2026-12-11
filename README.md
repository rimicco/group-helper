# Telemetrie Helfer

Portabler Gruppenhelfer für Star Citizen. Der Gruppenraum verteilt HP und Lebensstatus zwischen Helferfenstern auf demselben PC oder über einen temporären HTTPS-Tunnel. Jeder sendende Mitspieler soll seine eigenen Werte per Helfer teilen können. Zuschauer sollen dem Raum auch ohne laufendes Spiel beitreten können.

## Windows-Desktopclient

1. Bei GitHub mit einem Konto anmelden, das Zugriff auf das private Repository hat. Die aktuelle Testversion steht unter [Releases](https://github.com/rimicco/group-helper/releases).
2. Unter **Assets** die **telemetrie-helfer-windows-x64.zip** herunterladen und vollständig entpacken. Die SHA-256-Prüfsumme steht in **SHA256SUMS.txt**.
3. Im entpackten Ordner **Telemetrie Helfer.exe** starten und **Eigene Spieldaten lokal lesen** anhaken.

Der Desktopclient nutzt den lokalen gRPC-Telemetriestream standardmäßig auf `127.0.0.1:2942`. Der Telemetriebaum enthält 179 Einzelpfade aus dem beigefügten Schema in acht aufklappbaren Gruppen. Aktiviere jedes Feld per Klick auf das Kästchen neben dem Feldnamen oder mit der Leertaste. Gesundheit und Sauerstoff sind mit ihren Rohwerten für Ist und Maximum vorausgewählt. Wiederholte Werte werden als Listen angezeigt. Doppelklick auf einen Wert öffnet die vollständige Anzeige.

Die Haken steuern die lokale Auswertung. Der Spielclient liefert weiter einen gemeinsamen Stream. Aktivierte Felder zeigen ohne frische Werte **Keine aktuellen Daten**. Bei vorhandener übergeordneter Nachricht behandelt die App implizite Protobuf-Standardwerte wie 0 und false nach dem Schema. Die Anzahl und Auswahl der tatsächlich gelieferten Felder hängt vom Spielbuild und der Spielsituation ab.

Im Tab **Telemetriefelder** findest du die Rohdaten zum Prüfen. Das gebündelte Schema stammt aus [SC Telemetry Deck](https://github.com/Sokren/sc-telemetry-deck/blob/main/schema/sc_extrait.desc) (Git-Blob `b0e9407b00cf4b6dfbe858c975fa71afd210c21e`, [MPL 2.0](telemetry-schema.LICENSE)). Ein kompatibles binäres Descriptor-Set kann als `telemetry-schema.desc` neben der EXE oder der Python-Datei abgelegt werden.

### Internet-Raum öffnen

1. Auf beiden PCs die aktuelle Windows-ZIP vollständig entpacken und **Telemetrie Helfer.exe** starten. Die mitgelieferte `cloudflared.exe` liegt für den Gastgeber im selben Ordner.
2. Der Gastgeber wählt im Gruppenraum **Internet-Raum öffnen** und wartet auf den Code mit Präfix `NET.`. Der Helfer prüft die HTTPS-Erreichbarkeit, bevor er den Code zeigt.
3. Den Code kopieren und an den Mitspieler weitergeben. Der Mitspieler trägt seinen Anzeigenamen und den Code im Gruppenraum ein und klickt **Beitreten**.
4. Wer seine Daten teilen möchte, aktiviert **Eigene Spieldaten lokal lesen** und **Eigene Telemetrie senden**.

Der Internet-Raum verwendet einen temporären [Cloudflare Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/). Der Raumdienst läuft beim Gastgeber und ist über HTTPS erreichbar. Der Code enthält die Tunnel-Kennung und einen zufälligen Raumschlüssel. Gib ihn nur an die eingeladenen Mitspieler weiter. Mit **Raum verlassen** oder beim Schließen des Gastgeberfensters endet der Internet-Raum. Beim nächsten Öffnen wird ein neuer Code erzeugt. Falls das System-DNS den temporären Tunnelnamen nicht auflösen kann, fragt der Helfer diesen Namen zusätzlich bei Cloudflare über HTTPS ab. Diese DNS-Abfrage enthält als Raumbezug ausschließlich den temporären Tunnelnamen. Beim Beitreten versucht der Helfer die Verbindung nach einem DNS-Fehler erneut. Quick Tunnels sind für Tests gedacht und haben keine Verfügbarkeitsgarantie.

### Gruppenraum auf einem PC testen

Für zwei Instanzen auf demselben PC wählt der Gastgeber **Lokal öffnen**. Der Code aus diesem Modus gilt auf diesem Rechner. Über **Gruppenoverlay einblenden** und **Ansicht für zweiten Monitor** lassen sich beide Gruppenanzeigen öffnen.

Der Sendehaken gibt HP und den vom Spiel gemeldeten Lebensstatus frei. Bei 0 HP ohne eindeutige Meldung steht **Zustand unklar**. Sauerstoff ist in eigenen Overlays und im Selbsttest verfügbar.

### Overlays einrichten

Im Tab **Overlays** über **+ Overlay** eine Vorlage hinzufügen. **Raum, Gruppeninfo Overlay** ist bereits angelegt. Weitere Vorlagen sind **Schiffswerte**, **Umgebung** und **Benutzerdefiniert**.

1. Ein Overlay auswählen, eine optionale **Beschriftung** eingeben, **Rahmen** wählen und die Deckkraft einstellen.
2. Ein Feld auswählen und auf **Kompakt**, **Aufgeklappt** oder **Aus** setzen. Kompakte Werte erscheinen auch im Detailbereich. Ein Doppelklick wechselt den Modus.
3. **Einblenden** wählen. Mit **Overlay verschieben** die gewünschte Stelle anziehen und **Position bestätigen**. Der kleine Pfeil im Overlay klappt die scrollbaren Details auf oder zu. Im eingeklappten Overlay gehen Klicks außerhalb des Pfeils unter Windows an das Fenster darunter.
4. Weitere Overlays auf dieselbe Weise einblenden. Vorlagen, Feldauswahl, Rahmen, Beschriftung, Deckkraft und bestätigte Position werden für das Benutzerkonto gespeichert.

Für die Darstellung über Star Citizen den Fenstermodus oder randloses Vollbild verwenden. Ob Schiffsdaten, Umgebungswerte und Lebensereignisse geliefert werden, hängt vom Spielbuild und der Spielsituation ab.

### Telemetrie testen

Bei laufendem Star Citizen im Helfer auf **Telemetrie testen** klicken. Nach fünf Sekunden zeigt der Bericht, ob der TCP-Port erreichbar war, wie viele gRPC-Frames angekommen sind und welche Werte Gesundheit und Sauerstoff geliefert haben. Hat sich ein Wert während der Messung geändert, steht das im Bericht. Gleichbleibende Werte sind gültige Messwerte. Unter Windows nennt der Bericht zusätzlich den erkannten Kanal des laufenden Spielclients, den Start des Dienstes laut `Game.log` und mögliche lokale Portprobleme.

Der Test verwendet eine bereits laufende Abfrage oder öffnet einen lokalen Stream für die Dauer der Messung. Er prüft Gesundheit und Sauerstoff unabhängig von der Auswahl im Telemetriebaum. Der Zustand der normalen Telemetrieabfrage bleibt erhalten.

Unter Windows erledigt **Eigene Spieldaten lokal lesen** die LIVE-Einrichtung. Falls der lokale Port momentan nicht erreichbar ist, speichert der Helfer `GRPC_CLIENT_SERVER_ENABLED=true` für dein Windows-Konto. Waren Spiel oder RSI Launcher schon geöffnet, schließe beide vollständig, auch den Launcher im Infobereich neben der Uhr, und starte sie neu. Der Helfer versucht die Verbindung automatisch erneut. Der Starthinweis verschwindet, sobald der Stream Daten liefert. Die Verfügbarkeit des lokalen Dienstes auf **5.0 PTU** hängt vom Spielbuild ab. Wenn der Spielstart einen anderen lokalen Port in `Game.log` meldet, übernimmt der Helfer ihn automatisch. Die Portvorgaben des Windows-Benutzerprofils dienen als Ausweichwert. [Community-Dokumentation zur Spieltelemetrie](https://github.com/Sokren/sc-telemetry-deck#1-enable-telemetry-in-star-citizen).

Der Helfer verwendet für den lokalen Endpunkt eine direkte Verbindung ohne HTTP-Proxy.

### Aus dem Quellcode starten

Mit Python 3.12 und Tkinter im Repository-Ordner ausführen.

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 group_helper.py
```

## Designentscheidungen

- **Raum öffnen** und **Beitreten** sind eigenständige Aktionen.
- **Eigene Telemetrie senden** und **Telemetrie der Gruppe empfangen** lassen sich unabhängig voneinander und im laufenden Raum umschalten. Standardmäßig sind lokale Abfrage und Senden aus. Empfangen ist an.
- **Eigene Spieldaten lokal lesen** steuert die Verbindung zum lokalen Spielclient. Die Sende- und Empfangsoptionen steuern die Datenfreigabe im Raum.
- Bei beiden Optionen aus bleibt die Teilnehmerliste sichtbar. Beim Abschalten des Sendens soll der Raum zuvor geteilte Werte entfernen.
- Die Anzeige unterscheidet 0 % Gesundheit, fehlende Einzelwerte, Warten auf Spieldaten, deaktiviertes Teilen und Offline-Status.
- Spielanbindung, Raumverbindung und Desktop-Anzeige werden als getrennte Komponenten entwickelt. Die Desktop-Anzeige soll die Gruppenwerte direkt darstellen.

## Roadmap

1. **Oberfläche erproben.** Alle vier Sende- und Empfangsmodi mit jeweils ein- und ausgeschalteter lokaler Abfrage sowie die Anzeigezustände in der Vorschau testen. Kompakte Ansicht und Zweitmonitoransicht abstimmen.
2. **Spielanbindung prüfen.** Den lokalen gRPC-Telemetriestream in 4.10.3 LIVE und 5.0 PTU je Build prüfen. Verfügbare Felder, fehlende Daten und Wiederverbindung dokumentieren.
3. **Gruppenverbindung erweitern.** Lokal und über einen temporären Internet-Raum testen. Einen dauerhaften Raumdienst bei Bedarf evaluieren.
4. **Portable Ausgaben testen.** Eigenständige Builds für Windows und Linux bereitstellen und die Spielanbindung unter Wine oder Proton prüfen.
5. **Integration prüfen.** Anbindung an die SC-Steuerzentrale und eine optionale OBS-Ausgabe bewerten.

## Entwicklungsverlauf

- **11.12.2026** · Verbindungsablauf und Standardwerte festgelegt. Klickbare Vorschau mit simulierten Gruppendaten erstellt. Die lokale Telemetrieabfrage als dritten Schalter ergänzt.
- **11.12.2026** · Windows-Desktopclient mit lokalem gRPC-Leser hinzugefügt. gRPC-Integration mit einem lokalen Testserver geprüft. Die bisherigen HTML- und CMD-Dateien dokumentieren den frühen Entwurf.
- **11.12.2026** · Windows-Starter für die lokale Vorschau ergänzt.
- **11.12.2026** · Aufklappbaren Telemetriebaum mit Einzelauswahl und austauschbarem Descriptor-Set ergänzt.
- **11.12.2026** · Größere Kästchen mit mehr Innenabstand und höherem Kontrast für die Feldauswahl ergänzt.
- **11.12.2026** · Verbindung direkt über Loopback hergestellt und fehlenden TCP-Listener, fehlende RPC-Methode und offenen Port mit gRPC-Fehler getrennt gemeldet.
- **11.12.2026** · Windows-Verbindungstest auf LIVE bestätigt. Nach Aktivierung der Spieltelemetrie meldete der Helfer **Stream verbunden**. Die Anzeige der einzelnen Felder wurde in diesem Test noch nicht bestätigt.
- **11.12.2026** · Telemetrietest und Aktivierung der Windows-Benutzereinstellung in den Helfer integriert.
- **11.12.2026** · In **Telemetrie Helfer** umbenannt. Lokale Gruppenräume, unabhängige Freigabe und Empfang sowie Kompakt- und Zweitmonitoransicht hinzugefügt. Die erstmalige LIVE-Einrichtung ist bei aktivem Stream ausgeblendet.
- **11.12.2026** · Kompaktansicht rahmenlos und unter Windows transparent gestaltet. Verschieben, Position bestätigen und Ein-/Ausblenden sind im Gruppenraum steuerbar.
- **11.12.2026** · Mehrere konfigurierbare Overlays mit Vorlagen, Rahmen, Beschriftung, Deckkraft und scrollbaren Details ergänzt. Die Raumfreigabe auf HP und Lebensstatus beschränkt.
- **11.12.2026** · Internet-Raum mit temporärem HTTPS-Tunnel, Einladungsprüfung und Verbindungsstatus hinzugefügt. Der Windows-Download liefert die geprüfte Cloudflare-Komponente mit.
- **11.12.2026** · Portables Windows-Ordnerpaket als privater GitHub-Release veröffentlicht. Der Release-Workflow testet den Build, prüft das ZIP mit ClamAV und legt die SHA-256-Prüfsumme bei.
- **11.12.2026** · Alternative DNS-Abfrage für Cloudflare-Tunnelnamen beim Öffnen und Beitreten ergänzt. Der Helfer prüft das HTTPS-Zertifikat gegen den ursprünglichen Tunnelnamen.
- **11.12.2026** · Automatische LIVE-Einrichtung beim Einschalten der lokalen Abfrage unter Windows ergänzt. Der Helfer speichert die Einstellung im Benutzerprofil und zeigt bei fehlendem Stream den Starthinweis an.
- **11.12.2026** · Telemetrietest um Spielkanal, Dienststart und lokale Portprüfung ergänzt. Der Helfer übernimmt den in `Game.log` gemeldeten Loopback-Port.
