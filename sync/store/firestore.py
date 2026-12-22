"""Firestore access through the database-only key in Keychain."""
import json

import keychain
from google.cloud import firestore
from google.oauth2 import service_account

TIMEOUT = 60


class Firestore:
    def __init__(self):
        info = json.loads(keychain.load("firestore-key"))
        self.db = firestore.Client(project=info["project_id"],
                                   credentials=service_account.Credentials.from_service_account_info(info))

    def _collection(self, owner, name):
        # firestore.rules: parents/* is for the two parents; internal/* is closed to everyone.
        root, document = {"parents": ("parents", "inbox"), "internal": ("internal", "sync")}.get(owner, ("students", owner))
        return self.db.collection(root).document(document).collection(name)

    def collection(self, student, name) -> dict:
        return {d.id: d.to_dict() for d in self._collection(student, name).stream(timeout=TIMEOUT)}

    def get(self, student, name, key):
        return self._collection(student, name).document(key).get(timeout=TIMEOUT).to_dict()

    def write(self, student, name, docs: dict) -> None:
        items = list(docs.items())
        for start in range(0, len(items), 400):
            batch = self.db.batch()
            for key, value in items[start:start + 400]:
                batch.set(self._collection(student, name).document(key), value)
            batch.commit(timeout=TIMEOUT)


    def publish(self, key: str, doc: dict) -> None:
        """A kid link's copy (see share.py). Readable only by someone who knows the key."""
        self.db.collection("shared").document(key).set(doc, timeout=TIMEOUT)


class Preview:
    """Reads the real database but keeps every write in memory."""

    def __init__(self, real):
        self.real, self.docs = real, {}

    def collection(self, student, name):
        return self.real.collection(student, name) | {k[2]: v for k, v in self.docs.items() if k[:2] == (student, name)}

    def get(self, student, name, key):
        return self.docs.get((student, name, key)) or self.real.get(student, name, key)

    def write(self, student, name, docs):
        self.docs |= {(student, name, k): v for k, v in docs.items()}

    def publish(self, key, doc):
        self.docs[("shared", "", key)] = doc
