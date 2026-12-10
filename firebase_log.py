"""Optional: log every sent reel to Firebase Firestore (free Spark plan). No secret set -> silently does nothing.
Needs secret FIREBASE_SERVICE_ACCOUNT = full service-account JSON. Collection: 'reels'."""
import json, os
from datetime import datetime, timezone
import requests


def log(subject, q, seconds):
    raw = os.getenv("FIREBASE_SERVICE_ACCOUNT", "").strip()
    if not raw:
        return
    from google.oauth2 import service_account
    from google.auth.transport.requests import Request
    info = json.loads(raw)
    creds = service_account.Credentials.from_service_account_info(info, scopes=["https://www.googleapis.com/auth/datastore"])
    creds.refresh(Request())
    doc = {"fields": {
        "subject": {"stringValue": subject},
        "chapter": {"stringValue": q["chapter"]},
        "class": {"stringValue": str(q["class"])},
        "question_id": {"stringValue": q["id"]},
        "question": {"stringValue": q["q"]},
        "answer": {"stringValue": "ABCD"[q["a"]]},
        "seconds": {"doubleValue": round(seconds, 1)},
        "sent_at": {"timestampValue": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")},
    }}
    url = f"https://firestore.googleapis.com/v1/projects/{info['project_id']}/databases/(default)/documents/reels"
    r = requests.post(url, headers={"Authorization": f"Bearer {creds.token}"}, json=doc, timeout=30)
    r.raise_for_status()
