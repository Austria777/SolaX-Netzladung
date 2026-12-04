# SolaX Netzladung – Blue Glass

Version 1.0.2, 04.12.2026. Anlauf mit 300 W am Nutzergerät rückgemeldet:
328 W Batterieladung, Modbus Power Control „Enabled Power Control“, Restlaufzeit 13 s.
Start, manuelles Stoppen, Absenken des Ziel-SoC auf den Ist-SoC, Fensterende und Wiederfreigabe von Marstek wurden am 30.11.2026 durch den Nutzer bestätigt. Höhere Leistung und Lastregelung sind noch live zu prüfen.
Weder dein GitHub-Repository noch Home Assistant wurden verändert.

## Verhalten

- Freigabe nach jedem HA-Neustart EIN (`initial: true`), auch wenn sie zuvor manuell ausgeschaltet war. Laden beginnt nur, wenn Zeitfenster, SoC und alle übrigen Bedingungen passen. Bereits reservierte Steuerungen
  werden nach einem Neustart anhand der gespeicherten Sicherung beendet und wiederhergestellt.
- Standard beim ersten Start: 05:00–07:00, Start **streng unter 8 %**, Ziel **ab 10 %**,
  maximal **3000 W**. Einstellungen bleiben nach Neustarts gespeichert.
- Alle fünf Werte sind über die Karte editierbar. Ein Zeitfenster über Mitternacht funktioniert.
  Gleiche Beginn-/Endzeit bedeutet kein Ladefenster. Ziel muss größer als Start sein.
- Innerhalb des Fensters wird auch dann gestartet, wenn der SoC schon vorher unter der
  Schwelle lag. Zwischen Start- und Zielgrenze wird nur ein bereits gestarteter Zyklus fortgesetzt.
- Stoppen bei Zielerreichung, Fensterende oder Freigabe AUS. SoC-/Netzmessfehler sowie
  fremde Steuerbefehle führen zum Abbruch. Nach einer Störung Freigabe AUS/EIN und Ursache prüfen.
- Leistung steigt in 100-W-Schritten je 5-Sekunden-Zyklus bis zum eingestellten Maximum;
  Reduktionen wegen Netzlast werden sofort im nächsten Zyklus angefordert.
- Netzregelziel standardmäßig 5000 W mit 300 W Reserve, zusätzlich zum Remote-Importlimit.
  Dieses Regelziel ist keine garantierte elektrische Leistungsbegrenzung. Lastsprünge,
  Kommunikationsverzögerung und Firmware können Überschreitungen verursachen.
- Tesla-Leistung wird NICHT nochmals von der Netzleistung abgezogen. Sie steckt bereits
  in `sensor.solax_m_measured_power` (+ Einspeisung / − Bezug). Dadurch reduziert auch
  jede andere zusätzliche Hauslast automatisch die SolaX-Ladung. Es gibt keine Eingriffe in EVCC.
- Wenn Haus/Autos alleine zu viel beziehen, geht der Lade-Sollwert auf null. Zur Begrenzung
  dieser Verbraucher selbst wäre zusätzliches Lastmanagement nötig.

## Ausschließlich flüchtige SolaX-Steuerung

Verwendet werden nur `select.solax_m_remotecontrol_*`,
`number.solax_m_remotecontrol_*` und `button.solax_m_remotecontrol_trigger`.
Es werden KEINE Schreibaktionen an `charger_use_mode`, `manual_mode_select_2`,
`battery_charge_max_current` oder anderen normalen SolaX-Konfigurationsregistern ausgeführt.
`Self Use Mode` wird nur gelesen und als bestehender Ausgangsmodus vorausgesetzt.
Eine schon aktive Mode-8-Regelung oder ein fremder Mode-1-Regelmodus sperrt den Start.

Mode 1: **Enabled Battery Control**, positive Leistung = Laden. Ein Befehl gilt 20 s,
Autorepeat wird während der Ladung auf 15 s gesetzt. Die Automation erneuert den Befehl alle 5 s.
Version 1.0.0 setzte hier irrtümlich 0: Im geprüften Integrationscode wird die aktive
Steuerung dann beim folgenden Poll durch eine abgelaufene Wiederholung deaktiviert.
15 s bilden eine kurze, laufend erneuerte Freigabe. Wenn die Automation ausfällt, kann die
Integration bis zum Ablauf der verbleibenden 15 s weiter erneuern; der letzte Gerätebefehl
kann anschließend noch bis zu seiner 20-s-Dauer wirksam sein (konservativ bis ca. 35 s).
Bei ausbleibenden Befehlen soll der Wechselrichter nach Ablauf zum normalen Modus zurückkehren.
Das ist dokumentiertes Verhalten, keine am Gerät bestätigte Abschaltgarantie.
Den tatsächlichen Polling-Takt prüfen: empfohlen 3–5 s und mindestens 5 s kürzer als die 20-s-Dauer.

Beim Stoppen werden Autorepeat und Mode 1 deaktiviert. Nach 22 s werden die gespeicherten
Remote-Einstellungen und die zuvor aktiven Marstek-Funktionen wiederhergestellt.
Ein vorher aktiver „Enabled No Discharge“-Modus wird erneut angestoßen.
Nur der Zustand der Marstek-Freigaben wird wiederhergestellt, keine laufende Notfall-Ladesitzung
mit historischem Verlauf. Marstek entscheidet anschließend anhand seiner aktuellen Bedingungen.

Die Einstellung dieser Helper wird in Home Assistant gespeichert. Die Zusicherung „kein EEPROM“
bezieht sich auf die SolaX-Remote-Control-Register laut Integrationsdokumentation;
die bestehende Marstek-Integration wird über ihre eigenen Schalter bedient.

## Dateien installieren

1. `packages/solax_netzladung.yaml` nach `/config/wew_packages/solax_netzladung.yaml` kopieren.
   Bei dir wird der vorhandene Ordner `wew_packages` verwendet.
2. In `configuration.yaml` in einen vorhandenen `homeassistant:`-Block integrieren:

   ```yaml
   homeassistant:
     packages: !include_dir_named wew_packages
   ```

   Keinen zweiten `homeassistant:`-Block anlegen. Wenn Packages bereits anders eingebunden
   werden, die vorhandene Struktur verwenden und diesen Schritt nicht zusätzlich einfügen.
   Das Package ist KEINE einzelne Automation und darf nicht in deren YAML-Editor.
3. Bestehende Automation **SolaX Enabled No Discharge** im YAML-Editor mit
   `examples/no_discharge_ersetzen.yaml` ersetzen. Die bestehende Automation bearbeiten,
   damit ihre Entitäts-ID und die Marstek-Verweise erhalten bleiben. Keine zweite anlegen.
   Die Sperre wird auch nach den beiden Verzögerungen nochmals geprüft.
4. Die alten **Billig Netzladen EIN/AUS**-Automationen für die Inbetriebnahme deaktivieren.
   Alte separate Marstek-Gesamt-/Nachtlade-YAMLs dürfen nicht zusätzlich zum PV Manager laufen.
5. HA-Konfiguration prüfen und Home Assistant neu starten. Nach ca. 30 s werden beim ersten
   Start die Standardwerte gesetzt. Die Freigabe startet EIN.
6. `www/solax-grid-charge-card-v1.js` nach `/config/www/solax-grid-charge-card-v1.js` kopieren.
7. Unter **Einstellungen → Dashboards → Ressourcen** ein JavaScript-Modul hinzufügen:

   ```text
   /local/solax-grid-charge-card-v1.js?v=1.0.0
   ```

   Falls „Ressourcen“ fehlt: im Benutzerprofil den erweiterten Modus aktivieren.
8. Eine **manuelle Karte** anlegen und den Inhalt aus `dashboard_karte.yaml` einfügen.
9. Seite neu laden. Dein vorhandenes **Blue Glass Dashboard**-Theme bleibt bestehen.
   Die Karte nutzt dessen Farben für Hintergrund, Texte, Rahmen, Regler und Eingabefelder.
   Die Darstellung ist an das Referenzbild angepasst und enthält zusätzlich den Start-SoC-Regler,
   eine Live-SoC-/Netzbezugsanzeige und den echten Regelstatus. Keine weiteren HACS-Karten nötig.

## Vor dem ersten Einschalten prüfen

Die folgenden standardmäßig aus deinem Repository abgeleiteten IDs müssen in deiner Installation
existieren. Fehlende oder nicht verfügbare Entitäten sperren den Start:

```text
switch.marstek_pv_manager_regelung_aktiv
switch.marstek_pv_manager_mindest_soc_nachtladung
switch.marstek_pv_manager_notfall_netzladung
input_boolean.marstek_10_soc_nachtladung
number.marstek_venus_modbus_ladeleistung_einstellen
number.marstek_venus_modbus_entladeleistung_einstellen
sensor.marstek_venus_modbus_ac_leistung
```

Das Package merkt sich PV-, Nacht- und Notfall-Freigabe des Managers. Es schaltet zuerst diese
Funktionen aus, setzt dann beide Leistungssollwerte auf 0 W und wartet auf Rückmeldung sowie
höchstens ±50 W gemessene Marstek-Leistung. Erst anschließend wird SolaX angesteuert.
Keine dieser Marstek-Funktionen während einer SolaX-Netzladung manuell wieder einschalten.
Das wird als Konflikt erkannt und führt zum Abbruch. Den internen Aktiv-/Sicherungshelfer nicht bedienen.

Der Netzsensor muss in W und mit + Einspeisung / − Bezug arbeiten.
Die Vorzeichen des SolaX-Batteriesensors werden NICHT zur Leistungsberechnung verwendet.
Laden wird bei gültigem SoC 0–100 % und frischen Meldungen freigegeben: Netz <90 s, SoC <600 s.
Wenn deine Integration unveränderte Werte nicht erneut meldet, kann diese konservative Prüfung
zu einem Abbruch führen. Nicht ohne Prüfung der Datenaktualisierung lockern.

## Erster kurzer Test (beaufsichtigt)

1. Werte und aktuelle Zustände der Marstek-Freigaben notieren. SolaX ist in `Self Use Mode`,
   Mode 8 `Disabled`. Mode 1 ist `Disabled` oder `Enabled No Discharge`.
2. Vorübergehend ein Fenster einstellen, das die aktuelle Uhrzeit umfasst.
   Startgrenze knapp über den aktuellen SoC, Ziel mindestens 1 Prozentpunkt darüber.
   Zuerst nur **300 W** maximale Leistung einstellen, dann Freigabe EIN.
3. Prüfen: Marstek-Schalter aus; beide Sollwerte 0 W; tatsächliche AC-Leistung nahe 0 W.
   Dann Mode 1 `Enabled Battery Control` und positiver Sollwert. Am Gerät bzw. in der
   SolaX-Batterieleistung prüfen, ob tatsächlich geladen wird.
4. Freigabe AUS: Mode 1 wird deaktiviert; spätestens nach dem Zeitfenster des letzten
   Befehls darf keine von dieser Regelung erzwungene Ladung weiterlaufen. Anschließend
   müssen die vorherigen Remote-/Marstek-Freigaben zurückkehren. PV-Ladung kann weiterlaufen.
5. Ziel während des Tests auf den aktuellen SoC senken: Zyklus muss enden.
   Fensterende testen. Nach Ladebeginn die Startgrenze senken: Zyklus soll bis zum Ziel fortlaufen.
6. Erst nach funktionierendem Start/Stopp Leistung erhöhen. Mit zusätzlicher Haus-/Tesla-Last
   prüfen, ob der Lade-Sollwert sinkt. Nicht zusätzlich dieselbe EV-Leistung subtrahieren.
7. HA-Neustart und Kommunikationsunterbrechung nur in einem geeigneten Testzustand prüfen:
   Freigabe startet EIN, Wiederherstellung wird versucht; anschließend kann bei passenden Bedingungen erneut geladen werden. Bei Modbus-Ausfall kann kein
   erfolgreicher physischer Stop belegt werden; Gerätezustand prüfen.
8. Danach wieder **8 / 10 %, 05:00 / 07:00, max. 3000 W** einstellen.

Bei Abbruch der Steuerung nie die Sicherung leeren, bevor der reale Gerätezustand geklärt ist.
Die Routine behält die Sicherung bei fehlgeschlagenen Serviceaufrufen für einen erneuten Versuch.
Servicebestätigung oder Entitätsrückmeldung allein beweist keinen physisch ausgeführten Befehl.

## Umfang der Prüfung dieser Lieferung

YAML-/Template-Prüfung, 21 simulierte Entscheidungsfälle und DOM-/Bedienprüfungen der Karte.
Die visuelle Desktop-/Mobil-Browserprüfung konnte in dieser Umgebung nicht ausgeführt werden:
kein lauffähiges Chromium; der Browserdownload wird durch die Netzwerkrichtlinie blockiert.
Die responsive Darstellung ist implementiert, aber noch nicht visuell verifiziert.
Kein direkter Zugriff auf deinen laufenden HA. Der Nutzer hat einen Anlauf mit 300 W Sollwert
und 328 W Batterieladung bei laufender Wiederholung bestätigt. Start/Stop, Ziel-Absenkung, Fensterende und Marstek-Wiederfreigabe wurden durch den Nutzer bestätigt. Weitere Last- und Fehlertests stehen aus.
Die Tests und der genaue Bericht liegen im Paket.

## Quellen

- Mode 1 / flüchtige Parameter / Vorzeichen / Laufzeit:
  https://homeassistant-solax-modbus.readthedocs.io/en/stable/solax-mode1-modbus-power-control/
- Marstek-Controller geprüft auf Commit `172969a44017ce3ebaa0130e3241a6ffe87b18cb`:
  https://github.com/Austria777/Marstek-Lade-Entladesteuerung
