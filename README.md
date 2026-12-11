# group-helper

Portabler Gruppenhelfer für Star Citizen. Ziel ist ein gemeinsames Fenster für freigegebene Telemetrie wie Gesundheit und Sauerstoff unter Windows und Linux. Jeder sendende Mitspieler soll seine eigenen Werte per Helfer teilen können. Zuschauer sollen dem Raum auch ohne laufendes Spiel beitreten können.

## Aktueller Stand

Die [HTML-Vorschau](SC-Gruppenraum.html) herunterladen und lokal im Browser öffnen. Mit `DEMO42` beitreten oder über **Raum öffnen** einen Demo-Code erzeugen. Die Vorschau simuliert die Verbindung und die Spieldaten im aktuellen Fenster. Die JavaScript-Syntax wurde geprüft. Ein vollständiger Browsertest steht aus.

## Start unter Windows

1. Das Repository über **Code → Download ZIP** herunterladen und vollständig entpacken.
2. `Start-Group-Helper.cmd` im entpackten Ordner doppelklicken. Der Starter öffnet die Vorschau nach Möglichkeit in einem eigenen Microsoft-Edge-Fenster. Falls Edge nicht gefunden wird oder der Startaufruf fehlschlägt, verwendet er den Standardbrowser.
3. Mit `DEMO42` beitreten oder **Raum öffnen** wählen.

Die HTML-Datei muss im selben Ordner wie der Starter liegen. Die Vorschau benötigt keine zusätzliche Installation und keine Administratorrechte. Der Start auf einem Windows-System steht noch zur Prüfung aus.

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
- **11.12.2026** · Windows-Starter für die lokale Vorschau ergänzt.
