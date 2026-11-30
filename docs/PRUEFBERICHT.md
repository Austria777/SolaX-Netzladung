# Prüfbericht · Version 1.0.1 · 30.11.2026

## Automatisierte Prüfungen

- 21 Tests führen die tatsächlichen YAML-Aktionen in einem HA-Zustands-/Service-Simulator aus.
- Geprüft sind SoC-Grenzen, Zeitfenster inklusive Mitternacht, Wiederherstellung,
  pausierter Marstek vor dem SolaX-Trigger, gesperrte fremde Steuermodi,
  fehlende/veraltete Werte, Leistungsreduktion bei höherem Netzbezug und positive
  15-s-Wiederholung während der Ladung mit ausdrücklichem 0-s-Stopp.
- Sämtliche Jinja-Templates sind kompilierbar; JavaScript-Syntaxprüfung bestanden.
- DOM-Tests prüfen Freigabe, alle Slider, beide Zeitfelder, Ziel-Batterieanzeige,
  fehlende Helper, Servicefehler und ausschließlich Helper-Schreibaktionen aus der Karte.
- Der Autorepeat-0-Fehler wurde anhand der Originalmethoden von Button und
  Wiederholungsverwaltung im geprüften SolaX-Integrationscode reproduziert.

## Rückmeldungen vom installierten Gerät

Der Nutzer hat mit Version 1.0.1 bestätigt:

| Prüfung | Ergebnis |
|---|---|
| Ladestart bei gültigen Bedingungen | erfolgreich |
| korrigierter Start nach HA-Neustart | erfolgreich |
| 300 W Sollwert | etwa 305–328 W gemessene Batterieladung |
| manuelles Beenden | erfolgreich, Modbus Power Control wieder Disabled |
| Zielwert auf Ist-SoC abgesenkt | Ladung beendet |
| Zeitfenster abgelaufen | Ladung beendet |
| Marstek-Wiederfreigabe | zuvor aktive Regelung wieder ON |
| frühere Remote-Werte | u. a. 10.200 s Autorepeat / 16.500 W Importlimit wiederhergestellt |

Der zuletzt genannte gespeicherte Autorepeat-Wert allein aktiviert keine Ladung;
die verbleibende Wiederholungszeit war nach dem Stopp 0.

## Noch offen

- Keine praktisch bestätigte Lastregelung bei Tesla-/Hauslastsprüngen oder 3 kW Ladeleistung.
- Kein separat protokollierter natürlicher SoC-Anstieg bis zur 10-%-Abschaltung.
- Kommunikationsausfälle, Neustart während eines laufenden Zyklus und physische
  Befehlsdauer wurden nicht vollständig am Gerät geprüft.
- Kein direkter Zugriff auf den laufenden HA. Nutzer-Rückmeldungen und Screenshots
  belegen die oben aufgeführten Einzeltests, keine allgemeine Hardwaregarantie.
- Die lokale visuelle Browserprüfung war mangels Browserbinärdatei und wegen
  blockiertem Browserdownload nicht möglich. Der Nutzer hat die Darstellung im
  realen HA-Dashboard mit Screenshots bestätigt; das ist kein vollständiger Mobiltest.

Netzbezugsgrenzen bleiben Regelziele. Die bestehende Marstek-Integration und ihre
konfigurierten Entitäts-IDs sind Voraussetzung für die gegenseitige Sperre.
