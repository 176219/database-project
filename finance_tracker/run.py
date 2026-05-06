from database import initialize_db
from app import app

if __name__ == "__main__":
    initialize_db()
    print("\n╔══════════════════════════════════════════╗")
    print("║     FinTrack — Personal Finance DB       ║")
    print("║     Running at http://127.0.0.1:5000     ║")
    print("╚══════════════════════════════════════════╝\n")
    app.run(debug=True, port=5000)
