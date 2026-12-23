# Telemetrie Helfer

Star-Citizen-Gruppenhelfer mit thematischen Spiel-Overlays, einem Gefechtslagebild und einem separaten Technikmonitor. Jeder Teilnehmer entscheidet selbst, welche seiner Daten er mit dem Raum teilt. Zuschauer benötigen keinen laufenden Spielclient.

Aktuelle Version: **1.0.1**. Die Wahl einer eigenen Projektlizenz steht noch aus. Bestehende Fremdlizenzen bleiben erhalten. Die Vorbereitung und Prüfung der Veröffentlichung sind in [docs/PUBLISHING.md](docs/PUBLISHING.md) dokumentiert.

## Windows starten

1. Unter [Releases](https://github.com/rimicco/group-helper/releases) die aktuelle **telemetrie-helfer-windows-x64.zip** herunterladen.
2. Den vollständigen Ordner entpacken und **Telemetrie Helfer.exe** starten. Die Prüfsumme steht in **SHA256SUMS.txt**.
3. **Telemetrie einrichten …** öffnen. Eigene Daten werden erst mit **Telemetrie starten** gelesen; **Telemetrie stoppen** beendet den Abruf.
4. Wer nur Gruppenwerte ansehen möchte, kann direkt im Tab **Gruppenraum** beitreten.

Die Anwendung ist weiterhin **nicht Authenticode-signiert**. Windows kann deshalb **Unbekannter Herausgeber** und eine SmartScreen-Warnung anzeigen. Prüfsummen und Virenprüfung ersetzen keine Codesignierung. Der Vergleich der früheren Vorschauen 5 und 6 sowie die noch erforderliche verifizierte Signieridentität sind in [docs/SMARTSCREEN.md](docs/SMARTSCREEN.md) dokumentiert.

## Star Citizen einrichten

Im Spiel **Options → Comms, FOIP, VR & Head Tracking** öffnen:

| Einstellung | Wert |
| --- | --- |
| Game Telemetry | Yes: erforderlich für eigene Daten |
| Game Telemetry Debug Info | Yes: für Sitzungs-, Leistungs-, Netzwerk- und Serverdaten |
| Game Telemetry Actions | Für diesen ausschließlich lesenden Helfer nicht erforderlich |

Die **Game Telemetry Passphrase** aus demselben Menü in den Helfer übernehmen. Nach **Regenerate** muss die neue Passphrase im Helfer hinterlegt und der Abruf neu gestartet werden. Ein ungültiger Schlüssel wird nicht in einer Wiederholungsschleife ausprobiert.

Die Verbindung geht direkt an den lokalen gRPC-Dienst, standardmäßig **127.0.0.1:2942**. Ein vom Spiel in `Game.log` protokollierter abweichender Loopback-Port wird berücksichtigt. Die Einrichtung ändert keine Spiel- oder Windows-Registrierungseinstellungen automatisch.

## Passphrase und Screenshot

- Manuell eingeben oder Text einfügen.
- Optional **Screenshot einfügen (Strg+V)** oder **Bilddatei auswählen** verwenden. Das erkannte Ergebnis vor **Übernehmen** prüfen und bei Bedarf korrigieren.
- Windows verwendet seine lokale OCR-Funktion und benötigt ein installiertes OCR-Sprachpaket. Linux verwendet optional ein lokal installiertes **Tesseract**. Es gibt keinen Upload zu einem OCR-Dienst.
- Bilder werden ausschließlich in einem temporären Verzeichnis verarbeitet und auch bei Erkennungsfehlern entfernt. Eine vom Nutzer ausgewählte ursprüngliche Bilddatei bleibt unverändert.
- **Nur für diese Sitzung** verlangt nach jedem Programmstart eine erneute Eingabe. **Auf diesem PC geschützt merken** nutzt den Betriebssystem-Passwortspeicher (Windows Credential Locker, macOS Keychain oder unterstützter Linux-Desktop-Schlüsselbund).
- Ohne sicheren Schlüsselbund bleibt die Sitzungseingabe möglich. Es gibt keinen Klartext-Dateispeicher als Ersatz.
- Gespeicherte Passphrasen können im Einrichtungsdialog geändert oder gelöscht werden. Sie gehören niemals zum Raumprotokoll.

## Themen und Felder

Der gemeinsame deutsche Katalog umfasst derzeit **179 Schema-Pfade**. Die Auswahl ist für lokale Auswertung, Freigabe und Ansichten getrennt. Ganze Themen sowie einzelne Felder können gewählt werden. Im Tab **Telemetriefelder** sind beim Programmstart alle Felder ausgewählt; sie lassen sich für die laufende Sitzung abwählen. Der Abruf beginnt weiterhin erst mit **Telemetrie starten**.

| Thema | Beispiele |
| --- | --- |
| Spieler und Vitalwerte | Gesundheit, Blutsauerstoff, Versorgung, Herzfrequenz, Crewrolle |
| Umgebung | Temperatur, Gravitation, Druck, Strahlung |
| Aufenthaltsort und Rechtslage | Ortshierarchie, Jurisdiktion, CrimeStat |
| Missionen und Aufträge | Verfolgter Auftrag, Zieltext, Fortschritt, Zeitlimit |
| Schiff und Systeme | Fahrzeugname, Zustand, Stromversorgung, Türen |
| Fluginstrumente und Treibstoff | Geschwindigkeit, Höhe, Treibstoff, Boost |
| Flugassistenz und Cockpitanzeigen | G-Safe, IFCS, HUD-Optionen |
| Quantum-Reise | Ziel, Zustand, Restzeit und Reststrecke |
| Schilde und Warnungen | Schildstand, Schildflächen, Warnanzeigen |
| Waffen und Gegenmaßnahmen | Waffengruppe, Feuerbereitschaft, Decoy/Noise |
| Spielereignisse | Spawn, Tod, Kampfunfähigkeit, Sitzwechsel |
| Sitzung, Leistung und Netzwerk | FPS, Framezeiten, VRAM, Verbindung, Server und Shard |

Force Feedback ist im Schema definiert, wird laut offizieller Dokumentation derzeit nicht geliefert und ist deshalb kein reguläres Overlay-/Freigabethema. Verfügbarkeit hängt vom Spielbuild, Fahrzeug und der Situation ab. Die Feldzahl beschreibt Definitionen und garantiert keine 179 Live-Werte. Die vollständige Zuordnung steht in [docs/FIELDS.md](docs/FIELDS.md).

## Gruppenraum und Datenfreigabe

1. Gastgeber: **Raum erstellen**. Nach erfolgreicher HTTPS-Prüfung den Code mit Präfix **NET.** kopieren. Eine separate Schaltfläche für lokale Räume gibt es nicht mehr.
2. Mitspieler: Anzeigename und Raumcode eintragen und **Beitreten** wählen.
3. Im Tab **Datenfreigabe** eigene Themen oder Felder mit den großen grünen Auswahlkästchen freigeben. Ohne gespeicherte Auswahl sind alle dort angebotenen Felder einschließlich HP und Lebensstatus ausgewählt. Eine bereits gespeicherte Auswahl bleibt erhalten, auch wenn sie leer ist. Ein grüner Querstrich kennzeichnet eine teilweise gewählte Themengruppe.
4. Mit **Daten teilen** die ausgewählte Freigabe starten; mit **Teilen pausieren** vollständig pausieren, ohne die Feldauswahl zu verändern.
5. Den Empfang unabhängig davon mit **Gruppendaten empfangen** beziehungsweise **Empfang pausieren** steuern. Lokaler Abruf, Senden und Empfangen bleiben getrennte Funktionen.

Beide Bereiche haben eine eigene Statusanzeige. Beim Teilen werden fehlende Raumverbindung, fehlende Feldauswahl, gestoppter lokaler Abruf und fehlende Messwerte unterschieden. **Daten werden geteilt** erscheint erst nach der Raumbestätigung. Beim Empfang werden Bereitschaft, Pause, wartende Daten und tatsächlich Daten liefernde Spieler angezeigt. Nullwerte gelten als vorhandene Daten. Bei schmalen Fenstern stehen die beiden Bereiche untereinander.

Verzögert Cloudflare die Bereitstellung der Raumadresse, wartet **Raum erstellen** ohne feste Zeitgrenze mit demselben Tunnel weiter. Die Anzeige nennt den Wartestatus und die bisherige Wartezeit. Sobald der Raum erreichbar ist, wird der Raumcode automatisch freigegeben. Mit **Raumaufbau abbrechen** kannst du den Versuch jederzeit beenden; dabei werden Tunnel und Raum geschlossen. Nach erfolgreichem Aufbau heißt derselbe Knopf wieder **Raum verlassen**. Ein tatsächlich beendeter Tunnelprozess wird weiterhin als Fehler gemeldet.

Der Sender filtert Werte vor der Übertragung, der Raumdienst prüft die Freigabe erneut. Bei einer Abwahl ersetzt der nächste Synchronisationszyklus den alten Datensatz; zurückgezogene Angaben bleiben nicht im Raumzustand. Die Aktualisierung erfolgt lokal etwa alle 0,4 s, bei entfernten Gästen etwa alle 0,65 s. Nicht freigegebene Felder werden nicht ausgeliefert. Der frei gewählte Raum-Anzeigename und die Teilnehmerliste bleiben für Raumteilnehmer sichtbar. Der separate Ingame-Spielerhandle ist ein freigebbares Telemetriefeld.

Der Einstiegshinweis lautet **Raum erstellen oder einem Raum beitreten.** Die Oberfläche erklärt: Beim Erstellen wird ein verschlüsselter **Cloudflare Quick Tunnel** aufgebaut; beim Beitreten wird die Verbindung über den bestehenden Tunnel hergestellt. HTTPS schützt den Transport zum Cloudflare-Endpunkt; dies ist keine Ende-zu-Ende-Verschlüsselung zwischen den Teilnehmern. Raumcodes nur mit eingeladenen Teilnehmern teilen. Beim Beenden des Gastgeberfensters endet der Raum. Der bisherige DNS-Ausweichweg und die Einladungsprüfung bleiben erhalten.

## Spiel-Overlays

Im Tab **Overlays** eine thematische Vorlage oder ein benutzerdefiniertes Profil hinzufügen. Pro Feld oder Thema sind **Kompakt**, **Aufgeklappt** und **Aus** verfügbar. Beschriftung, Rahmen, Deckkraft und Position sind weiterhin konfigurierbar und werden pro Benutzer gespeichert.

Thematische Vorlagen wählen jetzt sämtliche passenden Felder zunächst als **Kompakt** aus. Die Feldauswahl einer Vorlage zeigt ausschließlich ihr Thema; **Umgebung** enthält beispielsweise Temperatur, atembare Atmosphäre, Strahlung, Gravitation und Druck, aber keine HP-/Lebensstatuszeile. Für eine eigene Mischung unterschiedlicher Themen **Benutzerdefiniert** verwenden. Bei bestehenden thematischen Profilen erfolgt einmalig eine Bereinigung und Aktivierung der passenden Inhalte. Titel, Position, Deckkraft, HUD-Abgleich und gelöschte Profile bleiben erhalten; spätere Abwahlen werden gespeichert. Benutzerdefinierte Profile werden nicht umgestellt. Overlay-Fenster werden weiterhin über **Einblenden** geöffnet.

- Zum Löschen ein Overlay in der linken Liste markieren und **Overlay entfernen** oder die Entf-Taste verwenden. Auch das Standard-Gruppenoverlay lässt sich entfernen. Das Fenster wird geschlossen und das Profil dauerhaft gelöscht; es erscheint nach einem Neustart nicht von selbst wieder. Über **+ Overlay** oder **Gruppenoverlay einblenden** lässt es sich ausdrücklich neu anlegen.
- Eigene Werte und freigegebene Daten anderer Spieler werden pro Teilnehmer thematisch zugeordnet.
- Fehlende Felder und leere Themen werden ohne Platzhalter ausgelassen. Ein vollständig leeres Overlay wird vorübergehend unsichtbar und kehrt zurück, sobald Daten vorliegen.
- **0**, **0 %** und **false/Nein** bleiben gültige Werte. Fehlende HP erzeugen keinen leeren Gesundheitsbalken.
- **Eigene, bereits im Spiel-HUD sichtbare Werte ausblenden** verhindert Doppelanzeigen. Unter **Sichtbare eigene HUD-Werte festlegen** die tatsächliche eigene HUD-Auswahl anpassen. Es gibt keine automatische Bilderkennung des Spiel-HUDs.
- Technische Informationen werden im separaten Technikmonitor dargestellt und nicht in die Spiel-Overlays gemischt.
- Für die Anzeige über Star Citizen Fenstermodus oder randloses Vollbild verwenden. Klickdurchleitung ist unter Windows vorgesehen; Verschieben und Details sind interaktiv.

## Zweiter Monitor

- **Ansicht für zweiten Monitor** öffnet die **Strategieübersicht**: frei anordenbare Sci-Fi-Kacheln mit Vital-, Schiffs-, Flug-, Quantum- und Missionsinformationen aus dem Raum.
- **Anordnung bearbeiten** einschalten, zum Verschieben die Kachel-Kopfzeile ziehen und zum Vergrößern oder Verkleinern **Größe ziehen** unten rechts verwenden. Optionales **Raster**, **Anordnung zurücksetzen** sowie **Details / Kompakt** stehen bereit. Position, Größe und Detailzustand werden lokal gespeichert; die normale Ansicht schützt vor versehentlichem Verschieben. Große Anordnungen sind horizontal und vertikal scrollbar.
- **Flotte & Spieler**, **Schiffsmeldungen** und **Spieler** wechseln die Darstellung. Gelieferte Crewrolle und Sitzplatz stehen direkt im Kachelkopf. Schildbalken, aktive Warnungen und passende Flugdaten ergänzen die Werte.
- Strategiekacheln und die Tabelle im verbundenen Gruppenraum verwenden ausschließlich empfangene Raumdaten, auch für den eigenen Spieler. Der Raum liefert dem Sender seit dieser Version seinen bereits gefilterten Datensatz zurück. Bei pausiertem Empfang oder Teilen werden die entsprechenden Werte entfernt. Ohne Raum bleiben die Strategiekacheln leer; lokale Werte sind im Kontrollreiter und Technikfenster nutzbar.
- Das geladene Schema liefert keine eindeutige Schiffsinstanz-ID. Deshalb ist eine Schiffskachel ausdrücklich eine **Fahrzeugmeldung eines Spielers**. Gleich benannte Fahrzeuge werden nicht zu einer vermeintlich gemeinsamen Besatzung zusammengeführt. Ungeteilte Sitzplätze, Rollen oder Standorte werden weder ergänzt noch erraten. Für die eigenen Raumdaten im Strategieboard benötigt auch der Gastgeber diese Version; ältere Gastgeber geben dem Sender seine Daten noch nicht zurück.
- **Technikfenster** öffnet ein unabhängiges Fenster für Sitzung, PC-/GPU-Leistung, VRAM, Netzwerk, Serverleistung und Shard.
- In jedem Fenster steuert **Themen und Felder wählen** die persönliche Anzeige, unabhängig von der Freigabe durch den Sender. Änderungen dieser Auswahl werden gespeichert.
- Der zusätzliche Reiter **Kontrollansicht · alle Felder** listet pro Spieler Thema, Feldname, aktuellen Wert und Datenstatus. Suche nach Spieler/Thema/Feld und **Nur vorhandene Werte** erleichtern die Kontrolle; ein Doppelklick zeigt den vollständigen Wert und Schema-Pfad.
- Im Gefechtslagebild umfasst die Kontrollansicht alle **179 Schema-Pfade plus abgeleitete HP und Lebensstatus**; auch technische und derzeit nicht gelieferte Force-Feedback-Felder sind dort zur Diagnose erkennbar. Solange dieser Reiter aktiv ist, werden alle eigenen Felder des gestarteten Telemetriestreams lokal ausgewertet. Das startet weder den Abruf noch eine Datenfreigabe. Die normale Kartenansicht und das separate Technikfenster behalten ihre thematische Trennung.
- Bei anderen Spielern erscheinen ausschließlich empfangene Freigaben. **Nicht empfangen** kann fehlend oder nicht freigegeben bedeuten. **0** und **Nein** zählen als vorhandene Werte. Im Technikfenster beschränkt sich dessen Kontrollansicht auf technische Felder.
- Beide Fenster lassen sich unabhängig verschieben und schließen. Das Technikfenster ist auch ohne Gruppenraum für eigene Daten nutzbar.

Der Gruppenraum zeigt **Teilnehmer, Datenstatus, Aufenthaltsort, Fahrzeug, Rolle/Sitz, HP, Zustand und Feldanzahl**. Ohne Raum zeigt die Tabelle die ausdrücklich als lokale Diagnose gekennzeichneten eigenen Werte. HP ohne Lebensereignis wird als **Lebensstatus unbekannt** eingeordnet; daraus wird kein Lebenszustand geraten.

Die Anzeigen werden gebündelt bis zu viermal pro Sekunde aktualisiert. Kacheln, Wertzeilen und Balkenelemente bleiben bei Wertänderungen bestehen; nur geänderte Inhalte werden angepasst. Feste Wertzeilen und Kachelgrößen sowie erhaltene Auswahl und Scrollposition vermindern das bisherige Flackern. Nur neue oder entfallende Teilnehmer/Felder verändern die Struktur.

## Telemetrietest

Der Testbericht öffnet sich in einem scrollbaren, kopierbaren Fenster. Er trennt Datentransport, Frame-Folge, aktuellen Verbindungsstatus und tatsächlich im Testzeitraum gelieferte Themen/Felder. Ein empfangener Stream gilt auch dann als empfangen, wenn HP oder Sauerstoff in diesen fünf Sekunden fehlen. Wiederholte Frame-Nummern werden gesondert ausgewiesen. Game.log-Dienststartangaben erscheinen nur bei fehlendem Stream als Diagnosehilfe; die alte Windows-Umgebungsvariable wird nicht mehr als Erfolgsnachweis ausgegeben. Die Verfügbarkeit von Leistungs- und Netzwerkdaten hängt weiterhin von **Game Telemetry Debug Info** im Spiel ab.

## Aktualität und Versionsprüfung

Einmal pro Programmstart prüft der Helfer im Hintergrund GitHub-Releases. Ein Fund zeigt eine Schaltfläche für Versionshinweise und Download. Es wird nichts automatisch installiert. Stabile und Preview-Versionen werden numerisch verglichen; der Preview-Kanal ist optional und wird beim nächsten Start berücksichtigt.

Die Versionsprüfung benötigt anonym erreichbare GitHub-Releases. Bei einem öffentlichen Repository funktioniert sie ohne Anmeldung; bei privaten oder nicht erreichbaren Release-Metadaten zeigt sie einen entsprechenden Status und blockiert die Anwendung nicht. Es wird kein GitHub-Zugangstoken im Programm hinterlegt. Der Release-Workflow unterstützt die Veröffentlichung aus **main** unabhängig von der Repository-Sichtbarkeit; Tests, Prüfsummen und ClamAV bleiben vorgeschaltet.

Normale Messwerte werden nach drei Sekunden ohne frisches Frame ungültig. Wiederholte Frame-Sequenznummern frischen Werte nicht auf. Missionsdetails werden dagegen pro Auftragsrevision behalten, solange der aktuelle Stream denselben verfolgten Auftrag meldet. Bei Revision, Wegfall oder Kontextwechsel werden alte Details entfernt.

## Entwicklung und Prüfungen

Python 3.12 mit Tkinter:

```powershell
py -3.12 -m pip install -r requirements.txt
py -3.12 group_helper.py
py -3.12 -m unittest discover -s tests -v
```

Desktop-Tests benötigen eine interaktive Windows-Sitzung oder unter Linux einen X-Display. Ein Testserver ersetzt das Spiel für die automatisierten Prüfungen; ein erfolgreicher Test ist kein Live-Nachweis für jeden Star-Citizen-Build. Windows-Paketierung und Windows-Fenster werden zusätzlich in GitHub Actions geprüft.

Umsetzung, Prüfumfang und Grenzen: [docs/IMPLEMENTATION-0.2.md](docs/IMPLEMENTATION-0.2.md).

## Quellen und Fremdkomponenten

- [Offizielle Telemetrie-Dokumentation](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/telemetry/) und [API-Referenz](https://developers.robertsspaceindustries.com/sc/sdk/5.0.0/api/).
- Das bisher eingebundene Schema stammt aus [SC Telemetry Deck](https://github.com/Sokren/sc-telemetry-deck/blob/main/schema/sc_extrait.desc), Git-Blob `b0e9407b00cf4b6dfbe858c975fa71afd210c21e`, unter [MPL 2.0](telemetry-schema.LICENSE). Ein passendes `telemetry-schema.desc` neben der Anwendung kann es ersetzen.
- Cloudflared wird mit Versionsprüfung, Prüfsumme und eigenem Lizenztext ausgeliefert. Die Lizenzwahl für eigenen Projektcode erfolgt später.
- `SC-Gruppenraum.html` und der alte CMD-Vorschau-Starter dokumentieren den frühen Entwurf; sie sind nicht die aktuelle Desktop-Oberfläche.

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


- **19.12.2026** · Entwicklung 0.2: geführte Passphrase-Einrichtung, lokale Screenshot-OCR, sicherer Sitzungsspeicher, thematischer Feldkatalog und granulare Raumfreigabe. Datenabhängige Overlays, eigener HUD-Abgleich, Gefechtslagebild, separater Technikmonitor, Revisionscache für Aufträge und einmalige Versionsprüfung ergänzt. Sichtbarkeit und Projektlizenz bleiben unverändert.

- **19.12.2026** · Vorschau 0.2.0-preview.2: Sende- und Empfangshaken durch unabhängige Start-/Pause-Buttons mit eigenen Statusanzeigen ersetzt. Veraltete Einschränkung auf HP/Status aus der Bedienoberfläche entfernt.

- **19.12.2026** · Vorschau 0.2.0-preview.3: Start-/Pause-Beschriftungen ohne schriftabhängige Symbole, damit die Bedienung auf Windows und Linux zuverlässig lesbar ist.

- **19.12.2026** · Vorschau 0.2.0-preview.4: **Raum erstellen**, vereinfachter Einstieg und sichtbarer Hinweis auf den verschlüsselten Cloudflare-Tunnel. Overlays einschließlich Standardprofil dauerhaft entfernbar. Große grüne Auswahlkästchen für die Datenfreigabe und durchsuchbare Kontrollansicht aller Telemetriefelder im zweiten Monitor ergänzt.

- **19.12.2026** · Vorschau 0.2.0-preview.5: Alle Telemetriefelder beim Start ausgewählt; ohne gespeicherte Freigabeauswahl auch sämtliche angebotenen Freigaben vorausgewählt. Gespeicherte Abwahlen bleiben erhalten. Abruf und Übertragung starten weiterhin über die jeweiligen Buttons.

- **20.12.2026** · Vorschau 0.2.0-preview.6: Thematisch bereinigte, aktivierte Overlay-Vorlagen; erweiterte Raumtabelle und aussagekräftiger Testbericht. Frei anordenbare Strategiekacheln mit gespeicherter Größe/Position, ausschließlich aus geteilten Raumdaten. Wertzeilen und Balken werden ohne periodischen Neuaufbau aktualisiert.

- **20.12.2026** · **1.0.0**: Reguläre Version ohne Preview-Zusatz. Anwendungsanzeige, Windows-Datei-/Produktversion und Release-Tag sind abgestimmt. Das GitHub-Release wird als reguläres aktuelles Release veröffentlicht; der Versionsvergleich erkennt das Upgrade von den bisherigen Vorschauen.
- **23.12.2026** · **1.0.1**: Cloudflare-Raumaufbau wartet bei verzögerter Raumadresse und vorübergehend fehlender Erreichbarkeit ohne feste Zeitgrenze. Wartestatus mit Zeitangabe, automatisches Fortsetzen mit demselben Tunnel und **Raumaufbau abbrechen** ergänzt. Abbruch schließt Tunnel und lokalen Raum.
