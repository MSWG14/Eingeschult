# EINGESCHULT ONLINE – erster Prototyp

Eine eigene, von Quiz-/Klassenstufen-Spielshows inspirierte Browser-App. Sie ist kein offizieller Nachbau und enthält keine Originalfragen oder Originalgrafiken.

## Lokal starten (Windows)

1. Python installieren.
2. Im Ordner dieses Projekts ein Terminal öffnen.
3. Ausführen:

   ```bash
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   python app.py
   ```

4. Im Browser `http://127.0.0.1:5000` öffnen.

Lokal können andere Geräte im selben WLAN über deine lokale IP teilnehmen. Für Freunde von zu Hause muss die App öffentlich gehostet werden.

## Online veröffentlichen (Render)

1. Erstelle ein GitHub-Konto und lade den gesamten Projektordner als Repository hoch.
2. Erstelle bei Render einen neuen Web Service und verbinde das Repository.
3. Build Command: `pip install -r requirements.txt`
4. Start Command: `gunicorn --worker-class eventlet -w 1 app:app`
5. Nach dem Deployment bekommst du eine öffentliche `https://...onrender.com`-Adresse. Teile diese mit deinen Freunden.

Die kostenlose Hosting-Stufe kann einschlafen und ist für einen Live-Abend eventuell nicht zuverlässig. Prüfe aktuelle Hosting-Bedingungen vor dem Spielen.

## Was der Prototyp kann

- Moderator-Lobby mit sechsstelliger Kennung
- Spielerbeitritt mit Namen
- gemeinsame Live-Spielerliste
- Moderator kann Fragen und Kategorien freigeben
- Spieler zeichnen/schreiben auf einem Whiteboard und senden die Antwort
- Moderator deckt Antworten auf und vergibt Punkte oder zieht Leben ab
- drei Leben pro Spieler

## Noch nicht enthalten

- Spielstände bleiben bei Neustart nicht erhalten
- keine Benutzerkonten / kein Passwortschutz
- keine automatische Klassen- oder Fragenbibliothek
- noch keine vollständige 13-Klassen-Spielmechanik
- nur ein Moderator pro Lobby; Lobby-Host muss während des Spiels verbunden bleiben

Für einen echten öffentlichen Einsatz sollte die App um Moderatoren-Authentifizierung, Eingabevalidierung, Rate-Limits, Datenschutz-/Löschkonzept und dauerhafte Speicherung ergänzt werden.
