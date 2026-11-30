# Schnellstart (Deutsch)

```sh
./start.sh
```

öffnet das Menü. Beim ersten Start fragt das Skript, ob es die Python-Umgebung im Projektordner
anlegen darf (`.venv/`, ca. 350 MB, nichts systemweit).

Typischer Ablauf:

1. **2 – Systemcheck**: zeigt, welche Tests auf diesem Gerät möglich sind und warum andere nicht.
2. **3 – Schnelltest** oder **4 – Vollständige Evaluation**: Der Plan wird angezeigt und muss
   bestätigt werden. Tests mit erhöhter Systemauswirkung (Klasse 2) und geführte Tests (Klasse 3)
   werden einzeln nachgefragt, Voreinstellung ist „nein“.
3. Während der Messung zeigt eine Zeile pro Test Fortschritt, Zeit, Temperatur und Leistung.
   `Strg+C` bricht sauber ab; fertige Ergebnisse bleiben erhalten (**6 – Fortsetzen**).
4. **10 – Bericht erstellen**: „privat“ (vollständig, bleibt unter `reports/private/`) oder
   „datenschutzgeprüfter Export“ (`reports/public/`, noch **keine** Veröffentlichungsfreigabe).
   Es entstehen Markdown, HTML und PDF; der HTML-Bericht öffnet sich im Browser.
5. **11 – Lokale Übersicht**: Seite mit allen Geräten, Evaluationen und Berichten.

Die Freigabe zur Veröffentlichung ist bewusst kein Menüpunkt:

```sh
./start.sh privacy set-state <Evaluation> approved_for_publication
```

Nichts wird hochgeladen, gepusht oder versendet. Ausführlich (englisch): [usage.md](usage.md).
