# Wolfau Termine für iCloud und Google Kalender

Das Python-Skript erstellt aus dem Jahreskalender der Marktgemeinde Wolfau
eine `.ics`-Datei mit Ganztagsterminen, Uhrzeiten und Beschreibungen in den
Notizen.

## Jahresdateien und Download-Links

Die Datei für 2027 liegt im Repository unter
[`wolfau-termine-2027.ics`](wolfau-termine-2027.ics). Nach der Veröffentlichung
des Releases ist sie auch direkt hier abrufbar:

<https://github.com/schiller1987/WolfauTermineToIcloud/releases/download/calendar-2027/wolfau-termine-2027.ics>

Für weitere Jahre kann in GitHub unter **Actions → Publish calendar release**
der Workflow mit dem gewünschten vierstelligen Jahr gestartet werden. Der
Workflow erstellt das Release und hängt die passende ICS-Datei an. Der
Download-Link folgt immer diesem Muster:

`https://github.com/schiller1987/WolfauTermineToIcloud/releases/download/calendar-JAHR/wolfau-termine-JAHR.ics`

Alternativ kann ein Release durch Pushen eines Tags im Format
`calendar-JAHR` ausgelöst werden.
