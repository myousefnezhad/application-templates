"""Versioned text artifacts. SQLite BLOB storage keeps metadata and data atomic."""
import hashlib
import uuid
from pathlib import Path
from storage import connect


class ArtifactStore:
    def __init__(self, path):
        self.db = connect(path)
        self.db.execute('''CREATE TABLE IF NOT EXISTS artifacts (
            id TEXT NOT NULL, version INTEGER NOT NULL, name TEXT NOT NULL,
            mime_type TEXT NOT NULL, content BLOB NOT NULL, sha256 TEXT NOT NULL,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP, PRIMARY KEY(id, version))''')
        self.db.commit()

    def save(self, name, content, artifact_id=None, mime_type='text/plain'):
        if not name.strip() or len(name) > 200:
            raise ValueError('Invalid artifact name')
        data = content.encode('utf-8')
        if len(data) > 65536:
            raise ValueError('Tutorial limit: 64 KiB per artifact')
        # Serialize version allocation and insertion in one transaction.
        with self.db:
            self.db.execute('BEGIN IMMEDIATE')
            if artifact_id is None:
                artifact_id, version = str(uuid.uuid4()), 1
            else:
                row = self.db.execute('SELECT MAX(version) AS v FROM artifacts WHERE id=?',
                                      (artifact_id,)).fetchone()
                if row['v'] is None:
                    raise ValueError('Artifact not found')
                version = row['v'] + 1
            digest = hashlib.sha256(data).hexdigest()
            self.db.execute('''INSERT INTO artifacts(id,version,name,mime_type,content,sha256)
                VALUES (?,?,?,?,?,?)''', (artifact_id, version, name, mime_type, data, digest))
        return {'artifact_id': artifact_id, 'version': version, 'name': name,
                'size': len(data), 'sha256': digest}

    def load(self, artifact_id, version=None):
        row = self.db.execute('''SELECT * FROM artifacts WHERE id=?
            AND (? IS NULL OR version=?) ORDER BY version DESC LIMIT 1''',
            (artifact_id, version, version)).fetchone()
        if row is None:
            raise ValueError('Artifact not found')
        result = dict(row)
        data = result.pop('content')
        if hashlib.sha256(data).hexdigest() != result['sha256']:
            raise ValueError('Artifact checksum mismatch')
        result['artifact_id'] = result.pop('id')
        result['content'] = data.decode('utf-8')
        return result

    def list(self):
        return [dict(r) for r in self.db.execute('''SELECT id AS artifact_id, version,
            name, mime_type, length(content) AS size, created_at FROM artifacts
            ORDER BY rowid DESC LIMIT 50''')]

    def export(self, artifact_id, destination, version=None):
        # Only the human CLI can call export; never expose arbitrary paths to the model.
        item = self.load(artifact_id, version)
        with Path(destination).open('xb') as f:
            f.write(item['content'].encode('utf-8'))
        return str(destination)

    def close(self):
        self.db.close()
