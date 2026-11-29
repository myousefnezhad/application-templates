"""Long-term memory: facts shared across this local user's sessions."""
import uuid
from storage import connect


class MemoryStore:
    def __init__(self, path):
        self.db = connect(path)
        self.db.execute('''CREATE TABLE IF NOT EXISTS memories (
            id TEXT PRIMARY KEY, content TEXT NOT NULL,
            kind TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP)''')
        self.db.commit()

    def save(self, content, kind='semantic'):
        if not content.strip() or len(content) > 4000:
            raise ValueError('Memory must contain 1–4000 characters')
        mid = str(uuid.uuid4())
        with self.db:
            self.db.execute('INSERT INTO memories(id,content,kind) VALUES (?,?,?)',
                            (mid, content, kind))
        return {'memory_id': mid, 'status': 'saved'}

    def search(self, query='', limit=5):
        # Simple case-insensitive substring search; empty query lists recent facts.
        rows = self.db.execute('''SELECT * FROM memories
            WHERE instr(lower(content), lower(?)) > 0 OR ? = ''
            ORDER BY rowid DESC LIMIT ?''', (query, query, limit))
        return [dict(r) for r in rows]

    def delete(self, memory_id):
        with self.db:
            cur = self.db.execute('DELETE FROM memories WHERE id=?', (memory_id,))
        return {'deleted': cur.rowcount == 1}

    def close(self):
        self.db.close()
