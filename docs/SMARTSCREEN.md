# Windows SmartScreen und Herausgebersignatur

Stand: 20.12.2026. Anlass: Vorschau 6 zeigt „Der Computer wurde durch Windows geschützt“ und „Unbekannter Herausgeber“.

## Prüfung der veröffentlichten Dateien

Der [Windows-Audit](https://github.com/rimicco/group-helper/actions/runs/50566155304) hat die unveränderten Release-ZIPs von Vorschau 5 und 6 heruntergeladen, ihre SHA-256-Prüfsummen mit den jeweiligen veröffentlichten Manifesten verglichen und die enthaltenen Dateien mit `Get-AuthenticodeSignature` geprüft. Die Programme wurden dabei nicht gestartet. Beide ZIP-Prüfsummen stimmen.

| Release | Datei | Authenticode | Herausgeber |
| --- | --- | --- | --- |
| v0.2.0-preview.5 | Telemetrie Helfer.exe | NotSigned | keiner |
| v0.2.0-preview.6 | Telemetrie Helfer.exe | NotSigned | keiner |
| beide | cloudflared.exe | Valid | Cloudflare, Inc. |

EXE-Prüfsummen:

```text
preview.5  304f9f4e63809541effe7a2b252ccd9ff62e749664b77ea11701a4b262bc261b
preview.6  28c42a58fd522172c4b54ac60db77d776bc784713e89abe8e1240b719d64e8fd
```

Die Cloudflare-Datei ist in beiden Versionen identisch und hat die bereits im Build geprüfte SHA-256-Summe `d0e5ea55d46d0d28e5b55029f5a960b08751594634eb75e43652aeeb0082bcba`.

Auch Paketierungsart und Werkzeugversionen sind gleich: PyInstaller **6.22.3**, Python **3.12.10**, `--onedir --windowed`. Ein Authenticode-Signierschritt war in keiner der beiden Release-Pipelines vorhanden. Die geprüften Dateien stammen aus den privaten GitHub-Releases; sie sind nicht mit einem früher eventuell verwendeten Actions-Artefakt oder einer lokalen Kopie gleichzusetzen.

## Einordnung

Die fehlende Authenticode-Signatur erklärt die fehlende verifizierte Herausgeberidentität. Microsoft bewertet bei SmartScreen zusätzlich die Reputation der konkreten Datei. Bei unsignierten Updates beginnt diese für jeden neuen Datei-Hash erneut. Daher kann die neue EXE eine Warnung auslösen, obwohl die vorige lokal ohne sichtbare Warnung lief. Ob zuvor ein anderer Downloadweg oder eine bereits bestätigte Datei verwendet wurde, ist anhand des Screenshots und der Release-Dateien nicht feststellbar. Microsofts interne Reputationsentscheidung für den konkreten PC ist hier nicht einsehbar.

SHA-256-Prüfsummen und ClamAV-Prüfung sind separate Kontrollen und ersetzen keine Herausgebersignatur oder SmartScreen-Reputation. Auch eine Firmenbezeichnung als EXE-Metadatum ist keine geprüfte Signatur.

Quelle: [Microsoft: SmartScreen reputation for Windows app developers](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/smartscreen-reputation).

## Tatsächliche Behebung und offener Schritt

Eine verifizierte Herausgebersignatur erfordert eine vertrauenswürdige Codesignierungsidentität. Sobald diese bereitsteht, muss der Release-Ablauf die endgültige eigene EXE mit Zeitstempel signieren, anschließend den Status **Valid** und den erwarteten Herausgeber prüfen und erst danach das ZIP samt Prüfsummen erstellen. Signierschlüssel gehören in den gesicherten Signierdienst, nicht in das Repository.

Eine gültige Signatur beseitigt die fehlende signierte Herausgeberidentität. Eine sofortige Aufhebung jeder SmartScreen-Warnung ist damit nicht garantiert: Reputation bleibt eine zusätzliche Microsoft-Bewertung. Auch EV-Zertifikate verleihen laut Microsoft keine sofortige Warnungsfreiheit mehr.

Der Eigentümer hat bestätigt, dass bisher kein Zertifikat oder Signierdienst vorhanden ist. Die eigentliche Signierung ist deshalb **noch offen**; die bestehenden Downloads wurden nicht ersetzt und bleiben unsigniert. Es wurde keine neue, vermeintlich warnungsfreie Programmversion veröffentlicht.

Für die Auswahl relevant:

- Reguläre Codesignierungszertifikate sind auch für Privatentwickler erhältlich, beispielsweise [Certum Standard](https://www.certum.eu/en/code-signing-certificates/); Identitätsprüfung und ein geeigneter sicherer Signierzugang sind erforderlich.
- Microsoft Artifact Signing ist für Public-Trust-Privatpersonen derzeit auf USA/Kanada beschränkt; eine deutsche Privatperson sollte daher nicht ohne vorherige Prüfung dafür eingeplant werden. Siehe [Microsoft: Voraussetzungen](https://learn.microsoft.com/en-us/azure/artifact-signing/quickstart#prerequisites).
- Für ein öffentliches Open-Source-Projekt kann [SignPath Foundation](https://signpath.org/terms) eine kostenlose Möglichkeit sein. Die dortigen OSS-, Lizenz- und Projektanforderungen müssen gesondert erfüllt werden. Eine öffentliche Repository-Sichtbarkeit allein ersetzt diese Prüfung nicht. Die Wahl einer eigenen Projektlizenz bleibt eine separate Entscheidung; eine kostenpflichtige Signierung ist nicht vorgesehen.

Weitere Grundlage: [Microsoft: Code signing options](https://learn.microsoft.com/en-us/windows/apps/package-and-deploy/code-signing-options).

Der Audit ist über [Published Windows signature audit](../.github/workflows/windows-release-audit.yml) erneut ausführbar. Das JSON-Artefakt enthält Hashes und Signaturbefunde. Ein erfolgreicher Audit-Lauf bedeutet, dass die Diagnose funktioniert hat; er bedeutet nicht, dass die Anwendung signiert ist.
