"""Session: durable, ordered conversation messages, including tool calls."""
import json
import uuid
from storage import connect


class SessionStore:
    def __init__(self, path):
        self.db = connect(path)
        self.db.execute('''CREATE TABLE IF NOT EXISTS sessions (
            id TEXT PRIMARY KEY, messages TEXT NOT NULL,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
        self.db.commit()

    def new(self):
        sid = str(uuid.uuid4())
        self.save(sid, [])
        return sid

    def save(self, sid, messages):
        with self.db:
            self.db.execute('''INSERT INTO sessions(id, messages) VALUES (?, ?)
                ON CONFLICT(id) DO UPDATE SET messages=excluded.messages,
                updated_at=CURRENT_TIMESTAMP''', (sid, json.dumps(messages)))

    def load(self, sid):
        row = self.db.execute('SELECT messages FROM sessions WHERE id=?', (sid,)).fetchone()
        if row is None:
            raise ValueError('Session not found')
        return json.loads(row['messages'])

    def list(self):
        return [dict(r) for r in self.db.execute(
            'SELECT id, updated_at FROM sessions ORDER BY updated_at DESC')]

    def close(self):
        self.db.close()
