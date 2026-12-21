"""Local launcher for KPK Feedback."""
import os
from pathlib import Path
import webbrowser
from werkzeug.serving import make_server
from app import create_app, staff_password

if __name__ == "__main__":
    base = Path(__file__).resolve().parent
    port = int(os.getenv("KPK_PORT", "5051"))
    app = create_app(base / "tickets.sqlite", staff_password())
    with make_server("127.0.0.1", port, app) as server:
        url = f"http://127.0.0.1:{port}/"
        print(url, "Keep this window open. Ctrl+C to stop.")
        if not os.getenv("KPK_NO_BROWSER"):
            webbrowser.open(url)
        server.serve_forever()
