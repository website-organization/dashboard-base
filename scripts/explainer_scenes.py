scenes = [
    (
        "Ihr persönlicher Website-Bereich.",
        "Nach der Freigabe erhalten Sie den Link und Ihre persönliche Kundenkennung per E-Mail.",
        "Anmelden. Ansehen. Weiterdenken.",
        "Ihre Kundenkennung öffnet nur Ihren eigenen Bereich.",
    ),
    (
        "Eine Idee wird zur Änderung.",
        "Beschreiben Sie Ihren Wunsch. Bilder, MP4-/WebM-Videos und PDFs können Sie direkt anhängen.",
        "Bitte dieses Video auf der Startseite einbauen.",
        "Kontaktfoto.png   ·   Video.mp4   ·   Hinweise.pdf",
    ),
    (
        "Erst sehen. Dann entscheiden.",
        "Die neue Version wird vorbereitet und geprüft. Öffnen Sie Ihre aktuelle Vorschau auf Computer und Smartphone.",
        "Vorschau ansehen ↗",
        "Ihr neuer Stand erscheint automatisch im Kundenbereich.",
    ),
    (
        "Passt? Dann bestätigen.",
        "Nehmen Sie genau den geprüften Stand an. Danach wird die Vorschau geschlossen.",
        "✓ Vorschau akzeptieren und Rechnung anfordern",
        "Bestellung und Rechnung finden Sie ebenfalls im Kundenbereich.",
    ),
    (
        "Aus der Vorschau wird Ihre Website.",
        "Nach Bestellung, Zahlung und Domainprüfung wird genau der angenommene Stand live veröffentlicht.",
        "Angenommen   →   Domain geprüft   →   Sicher online",
        "HTTPS und die ausgelieferte Version werden geprüft.",
    ),
    (
        "Ihre Website wächst mit.",
        "Mit aktivem bezahltem Abonnement können Sie weitere Änderungen beauftragen, prüfen und bestätigen.",
        "Ihre nächste Idee wartet schon.",
        "Beschreiben   →   Vorschau prüfen   →   Annehmen",
    ),
]

styles = """
* { box-sizing: border-box; }
body { margin: 0; width: 1280px; height: 720px; overflow: hidden; background: #f4f6ef; color: #203e35;
font-family: system-ui, sans-serif; }
body::before { content: ''; position: absolute; width: 600px; height: 600px; border-radius: 50%;
background: #dce9db; right: -260px; top: -280px; }
.brand { position: absolute; top: 45px; left: 85px; display: flex; align-items: center; gap: 15px;
font-size: 25px; font-weight: 700; }
.mark { padding: 5px 14px 10px; color: white; background: #203e35; border-radius: 15px; font-size: 38px; }
.scene { position: absolute; inset: 160px 85px 65px; opacity: 0; animation: scene 48s linear infinite;
animation-delay: var(--delay); }
.step { margin: 0 0 18px; color: #547666; font-size: 20px; font-weight: 600; letter-spacing: 3px; }
h1 { font-size: 65px; line-height: 1.08; margin: 0 0 22px; max-width: 1080px; letter-spacing: -2px; }
.description { font-size: 28px; line-height: 1.4; max-width: 1010px; margin: 0 0 28px; }
.action { display: inline-block; background: #fff; border: 1px solid #c9d7c9; border-radius: 18px;
padding: 23px 28px; color: #14604c; font-size: 26px; font-weight: 650; max-width: 1080px; }
.detail { margin: 20px 0 0; font-size: 23px; line-height: 1.4; color: #567166; }
@keyframes scene { 0% { opacity: 0; transform: translateY(10px); }
1.3%, 15.3% { opacity: 1; transform: translateY(0); } 16.66%, 100% { opacity: 0; transform: translateY(-8px); } }
"""
