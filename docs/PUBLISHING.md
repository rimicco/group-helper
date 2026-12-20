# Veröffentlichung des Repositorys

Stand: 20.12.2026. Auftrag: `rimicco/group-helper` öffentlich stellen. Die Wahl einer Projektlizenz und eine Codesignierungsförderung sind separate Schritte.

Status: technisch vorbereitet; die Sichtbarkeit muss auf GitHub noch geändert und anschließend geprüft werden.

## Vorabprüfung

Geprüfter Ausgangsstand: `097d30c80031e2bd2f6b75715b9cf9a8e6c83df3`.

- Ein Branch `main`, 57 erreichbare Commits und neun Tags; sämtliche Tags gehören zur geprüften Historie.
- 166 unterschiedliche historische Dateiinhalte, insgesamt rund 1,53 Millionen Zeichen.
- Keine Treffer für die geprüften Anbieter-Zugangstoken oder PEM-/OpenSSH-Privatschlüssel. Die gefundenen Passwort-/Secret-Literale sind wiederholte Testplatzhalter. Dies ist eine Prüfung auf Hinweise, keine Garantie für die Abwesenheit sämtlicher sensibler Inhalte.
- Keine Issues oder Pull Requests vorhanden.
- Neun bestehende Vorschau-Releases mit jeweils ZIP und Prüfsummenmanifest.
- 41 Actions-Läufe mit 65 Jobs: Die 61 vorhandenen Job-Protokolle wurden auf entsprechende Schlüssel-/Tokenmuster geprüft, ohne Treffer. Vier übersprungene Jobs haben keine Protokolle.
- Die vorhandenen Autorenangaben der Git-Historie bleiben erhalten und werden bei einer öffentlichen Historie ebenfalls sichtbar. Es erfolgt kein Umschreiben der bestehenden Commits oder Tags.

Die Veröffentlichung betrifft auch die bisherigen Releases und die Actions-Historie. Die dafür relevanten GitHub-Hinweise wurden geprüft: [Sichtbarkeit ändern](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/managing-repository-settings/setting-repository-visibility).

## Weitere Versionen und Aktualitätsprüfung

Der bisher auf private Repositories beschränkte Release-Workflow ist für beide Sichtbarkeiten angepasst. Er veröffentlicht weiterhin nur aus `main`, prüft den Versionstag und führt vor dem Bereitstellen Tests, Paketprüfung, SHA-256-Prüfung und ClamAV aus. Bereits bestehende Release-Tags werden nicht überschrieben. Ab Version 1.0.0 werden reguläre Releases ohne Preview-Zusatz erstellt.

Die bereits ausgelieferte Anwendung fragt öffentliche GitHub-Releases anonym ab. Für die reine Sichtbarkeitsänderung ist keine neue EXE nötig. Nach der Umstellung sollen die Release-API und der Download ohne Repository-Anmeldung erreichbar sein.

Die EXE bleibt unsigniert. Das Öffentlichstellen allein behebt weder die fehlende Codesignierung noch garantiert es eine Änderung von SmartScreen. Siehe [SMARTSCREEN.md](SMARTSCREEN.md).

## Nach der Umstellung

Die tatsächliche Sichtbarkeit und der anonyme Release-Abruf werden geprüft. Eine eigene Projektlizenz wird durch diese Änderung nicht ausgewählt oder hinzugefügt.
