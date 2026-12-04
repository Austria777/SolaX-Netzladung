> **1.0.2 (04.12.2026):** „Netzladung freigeben“ startet nach jedem HA-Neustart auf **EIN**, auch wenn der Schalter zuvor ausgeschaltet war. Zeitfenster, SoC-Grenzen, Leistungsgrenze und alle Sperren bleiben wirksam. Für die Installation nur `initial: false` bei `solax_netzladung_freigabe` auf `initial: true` ändern; vorhandene Einstellungen bleiben erhalten.

# SolaX Netzladung · Blue Glass

Home-Assistant-Package für eine zeit- und SoC-gesteuerte Netzladung des SolaX-Speichers,
mit eigener Lovelace-Karte im **Blue Glass Dashboard**-Theme.

Aktueller Stand: **1.0.1** · 30.11.2026.

Die SolaX-Steuerung erfolgt ausschließlich über die flüchtigen `remotecontrol_*`-Parameter
der **wills106 SolaX Modbus Integration**. Normale Betriebsart-, Ladestrom- und
EEPROM-Konfigurationsregister werden von diesem Package nicht geschrieben.
Die bestehende Betriebsart `Self Use Mode` wird nur gelesen.

## Einstellbare Werte

| Einstellung | Standard |
|---|---:|
| Freigabe | AUS, auch nach HA-Neustart |
| Ladestart bei SoC | unter 8 % |
| Ziel-SoC | 10 % |
| Beginn / Ende | 05:00–07:00 Uhr |
| Maximale Batterieladeleistung | 3.000 W |
| Netzbezugs-Regelziel | 5.000 W |
| Regelreserve | fest 300 W |

Zeitfenster, Startgrenze, Zielgrenze, Ladeleistung und Netzbezugsgrenze sind in der Karte editierbar.
Die Benutzereinstellungen bleiben über Neustarts gespeichert. Die Freigabe startet danach AUS.
Zeitfenster über Mitternacht werden unterstützt; Start muss unter dem Ziel liegen.

Während einer gestarteten Ladung wird bis zum Ziel weitergeladen, auch wenn der SoC inzwischen
über der Startgrenze liegt. Freigabe AUS, Zielerreichung und Zeitfensterende beenden den Zyklus.

## Netzlast und Marstek

Die Regelung reduziert zuerst die SolaX-Ladung bei steigender Haus-/Tesla-Last.
Der Netzsensor enthält diese Verbraucher bereits; EV-Leistungen werden nicht doppelt abgezogen.
Beispiel: Bei **11 kW Grenze** und **10 kW sonstigem Netzbezug** bleiben wegen der
300-W-Reserve ungefähr **700 W** für die zusätzliche Speicherladung.

Die Grenze ist ein Regelziel, keine garantierte Obergrenze. Geräte und EVCC werden nicht geschaltet.
Sind die übrigen Verbraucher bereits darüber, kann die Speicherladung nur pausieren.

Der vorhandene **Marstek PV Manager** wird während der SolaX-Netzladung kontrolliert pausiert.
Seine PV-, Nacht- und Notfallfreigaben werden gespeichert. Nach bestätigten 0-W-Sollwerten
und kleiner tatsächlicher Marstek-Leistung wird SolaX angesteuert. Beim Beenden werden die
vorherigen Remote-Einstellungen und Marstek-Freigaben wiederhergestellt.

## Dateien

| Datei | Verwendung |
|---|---|
| [packages/solax_netzladung.yaml](packages/solax_netzladung.yaml) | vollständiges HA-Package, Version 1.0.1 |
| [www/solax-grid-charge-card-v1.js](www/solax-grid-charge-card-v1.js) | Dashboard-Karte ohne weitere HACS-Karten |
| [dashboard_karte.yaml](dashboard_karte.yaml) | manuelle Lovelace-Kartenkonfiguration |
| [examples/no_discharge_ersetzen.yaml](examples/no_discharge_ersetzen.yaml) | Sperre für die bestehende No-Discharge-Automation |
| [docs/INSTALLATION.md](docs/INSTALLATION.md) | Installation, Voraussetzungen und Testablauf |
| [docs/PRUEFBERICHT.md](docs/PRUEFBERICHT.md) | geprüfte Funktionen und noch offene Prüfungen |

## Installation bei Austria777

Die Paketdatei gehört nach **`/config/wew_packages/solax_netzladung.yaml`**.
Der bestehende Eintrag bleibt:

```yaml
homeassistant:
  packages: !include_dir_named wew_packages
```

Keine zweite Package-Version danebenlegen. Vor einem Austausch die Netzladung ausschalten
und die Rückgabe an Marstek abwarten. Danach Konfiguration prüfen und HA neu starten.
Die vollständige Anleitung steht in [docs/INSTALLATION.md](docs/INSTALLATION.md).

**Kein HACS-Installationspaket:** Dieses Repository enthält ein YAML-Package und eine
separat installierte Lovelace-Karte, keine eigene HA-Integration.

## Stand der Gerätetests

Am 30.11.2026 durch Nutzer-Rückmeldungen geprüft:

- Start und Neustart mit der korrigierten Version;
- bei 300 W Sollwert wurden etwa 305–328 W Batterieladung gemeldet;
- manuelles Beenden und Rückkehr zu `Modbus Power Control: Disabled`;
- Beenden nach Absenken des Ziels auf den aktuellen SoC;
- automatisches Beenden am Zeitfensterende;
- anschließende Wiederfreigabe der vorher aktiven Marstek-Regelung.

Höhere Ladeleistung, Lastsprünge durch Tesla/Hausverbrauch sowie reale Kommunikationsausfälle
sind noch nicht praktisch geprüft. Der Zieltest erfolgte durch Absenken des Zielwerts,
nicht durch einen separat protokollierten natürlichen SoC-Anstieg bis 10 %.

## Versionshinweis

**1.0.1:** Während der Ladung wird `remotecontrol_autorepeat_duration` auf **15 s** gesetzt;
der Trigger wird alle 5 s erneuert. In 1.0.0 war hier 0 eingestellt, wodurch der geprüfte
Integrationscode die Steuerung beim nächsten Poll wieder deaktivierte. Der Stopppfad setzt
Autorepeat weiterhin auf 0 und deaktiviert den Remote-Modus ausdrücklich.

Nach Ausfall der Regelautomation kann der letzte Befehl konservativ noch bis etwa 35 s
wirken (verbleibende Wiederholung plus Gerätebefehlsdauer). Kein Ersatz für einen Hardware-Stopp.

## Entwicklung

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -p 'test_*.py' -v
npm install
npm test
```

21 YAML-/Template-Simulationstests sowie DOM-/Bedientests der Karte.
Diese Tests ersetzen keinen Gerätetest und keine HA-Konfigurationsprüfung.

## Referenzen

- [wills106 SolaX Modbus Integration](https://github.com/wills106/homeassistant-solax-modbus)
- [Mode-1-Remote-Control-Dokumentation](https://homeassistant-solax-modbus.readthedocs.io/en/stable/solax-mode1-modbus-power-control/)
- [Marstek PV Manager](https://github.com/Austria777/Marstek-Lade-Entladesteuerung)
