"""V0.3 authoritative translation state; JSON files are rebuildable views."""
import json
from pathlib import Path
import sqlite3


def packed(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True)


class StateStore:
    def __init__(self, root, snapshot):
        self.root = Path(root) / 'translation-state'
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.root / 'state.db', timeout=15)
        self.db.row_factory = sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        self.db.executescript('''
        CREATE TABLE IF NOT EXISTS meta(singleton INTEGER PRIMARY KEY CHECK(singleton=1),snapshot TEXT NOT NULL,revision INTEGER NOT NULL,mapping_version INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS skeletons(file_id TEXT PRIMARY KEY,revision INTEGER NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS mappings(source_id TEXT PRIMARY KEY,file_id TEXT NOT NULL REFERENCES skeletons(file_id),version INTEGER NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS mapping_claims(file_id TEXT NOT NULL REFERENCES skeletons(file_id),source_id TEXT NOT NULL,payload TEXT NOT NULL,PRIMARY KEY(file_id,source_id));
        CREATE TABLE IF NOT EXISTS fragment_results(fragment_id TEXT PRIMARY KEY,file_id TEXT NOT NULL REFERENCES skeletons(file_id),revision INTEGER NOT NULL,mapping_version INTEGER NOT NULL,status TEXT NOT NULL,validation_status TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS mapping_usages(fragment_id TEXT NOT NULL REFERENCES fragment_results(fragment_id) ON DELETE CASCADE,source_id TEXT NOT NULL,PRIMARY KEY(fragment_id,source_id));
        CREATE TABLE IF NOT EXISTS dependencies(fragment_id TEXT NOT NULL,depends_on TEXT NOT NULL,PRIMARY KEY(fragment_id,depends_on));
        CREATE TABLE IF NOT EXISTS handoffs(id TEXT PRIMARY KEY,fragment_id TEXT NOT NULL,payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS validation_runs(id INTEGER PRIMARY KEY,subject TEXT NOT NULL,level TEXT NOT NULL,status TEXT NOT NULL,payload TEXT NOT NULL);
        PRAGMA user_version=3;
        ''')
        self.db.execute('INSERT OR IGNORE INTO meta VALUES(1,?,0,0)', (snapshot,))
        self.db.execute('INSERT OR IGNORE INTO mapping_claims SELECT file_id,source_id,payload FROM mappings')
        self.db.commit()
        if self.meta()['snapshot'] != snapshot:
            raise ValueError('STATE_SNAPSHOT_MISMATCH')

    def close(self):
        self.db.close()

    def meta(self):
        return dict(self.db.execute('SELECT * FROM meta').fetchone())

    def registry(self):
        meta = self.meta()
        return {'snapshot': meta['snapshot'], 'version': meta['mapping_version'], 'revision': meta['revision'],
                'mappings': [json.loads(r[0]) for r in self.db.execute('SELECT payload FROM mappings ORDER BY source_id')],
                'validationEvidence':[dict(r) for r in self.db.execute("SELECT subject,level,status,payload FROM validation_runs WHERE subject LIKE 'mapping:%' ORDER BY id")]}

    def skeleton(self, file_id):
        row = self.db.execute('SELECT payload FROM skeletons WHERE file_id=?', (file_id,)).fetchone()
        if row is None:
            raise ValueError('TARGET_SKELETON_NOT_ACCEPTED: ' + file_id)
        return json.loads(row[0])

    def invalidate(self, sources=(), fragments=()):
        affected = set(fragments)
        for source in sources:
            affected.update(r[0] for r in self.db.execute('SELECT fragment_id FROM mapping_usages WHERE source_id=?', (source,)))
        pending = list(affected)
        while pending:
            for row in self.db.execute('SELECT fragment_id FROM dependencies WHERE depends_on=?', (pending.pop(),)):
                if row[0] not in affected:
                    affected.add(row[0]); pending.append(row[0])
        self.db.executemany("UPDATE fragment_results SET status='STALE', validation_status='STALE' WHERE fragment_id=?", [(fid,) for fid in affected])
        return sorted(affected)

    def accept_skeleton(self, task, result, expected_revision):
        from jtcc import validate
        validate(result, 'skeleton.schema.json')
        actual = [s['fragmentId'] for s in result['slots']]
        if sorted(actual) != sorted(task['fragmentIds']) or len({s['slotId'] for s in result['slots']}) != len(actual):
            raise ValueError('FRAGMENT_SLOT_COVERAGE_MISMATCH')
        for slot in result['slots']:
            if result['targetCode'].count('FRAGMENT_BEGIN:' + slot['slotId'] + ' ') != 1:
                raise ValueError('TARGET_PLACEHOLDER_MISMATCH')
        proposals = result['mappings']
        if any(m['status'] not in {'PROPOSED', 'UNRESOLVED'} for m in proposals):
            raise ValueError('AGENT_CANNOT_CONFIRM_MAPPING')
        if len({m['sourceSymbolId'] for m in proposals}) != len(proposals):
            raise ValueError('DUPLICATE_SOURCE_MAPPING')
        file_id = task['fileId']
        try:
            self.db.execute('BEGIN IMMEDIATE')
            meta = self.meta()
            if expected_revision != meta['revision']:
                raise ValueError('STALE_REVISION')
            if result['snapshot'] != meta['snapshot'] or task['snapshot'] != meta['snapshot']:
                raise ValueError('STALE_SNAPSHOT')
            if task.get('mappingVersion', meta['mapping_version']) != meta['mapping_version']:
                raise ValueError('STALE_MAPPING_VERSION')
            revision = meta['revision'] + 1
            previous = self.db.execute('SELECT payload FROM skeletons WHERE file_id=?', (file_id,)).fetchone()
            self.db.execute('INSERT INTO skeletons VALUES(?,?,?) ON CONFLICT(file_id) DO UPDATE SET revision=excluded.revision,payload=excluded.payload', (file_id, revision, packed(result)))
            changed = []
            old_sources = {r[0] for r in self.db.execute('SELECT source_id FROM mapping_claims WHERE file_id=?', (file_id,))}
            for proposal in proposals:
                source = proposal['sourceSymbolId']
                old = self.db.execute('SELECT file_id,payload FROM mappings WHERE source_id=?', (source,)).fetchone()
                other_claims=self.db.execute('SELECT payload FROM mapping_claims WHERE source_id=? AND file_id<>?',(source,file_id)).fetchall()
                if any(json.loads(claim[0])!=proposal for claim in other_claims):
                    raise ValueError('CROSS_FILE_MAPPING_CONFLICT: ' + source)
                self.db.execute('INSERT OR REPLACE INTO mapping_claims VALUES(?,?,?)',(file_id,source,packed(proposal)))
                if old is None or json.loads(old['payload']) != proposal:
                    changed.append(source)
                    self.db.execute('INSERT INTO mappings VALUES(?,?,?,?) ON CONFLICT(source_id) DO UPDATE SET version=excluded.version,payload=excluded.payload', (source, file_id, meta['mapping_version']+1, packed(proposal)))
                old_sources.discard(source)
            for source in old_sources:
                self.db.execute('DELETE FROM mapping_claims WHERE source_id=? AND file_id=?',(source,file_id))
                remaining=self.db.execute('SELECT file_id FROM mapping_claims WHERE source_id=? ORDER BY file_id LIMIT 1',(source,)).fetchone()
                if remaining:self.db.execute('UPDATE mappings SET file_id=? WHERE source_id=?',(remaining[0],source))
                else:
                    changed.append(source)
                    self.db.execute('DELETE FROM mappings WHERE source_id=?',(source,))
            own = actual if previous is not None and json.loads(previous[0]) != result else []
            stale = self.invalidate(changed, own)
            mapping_version = meta['mapping_version'] + bool(changed)
            self.db.execute('UPDATE meta SET revision=?,mapping_version=?', (revision, mapping_version))
            self.db.commit()
        except Exception:
            self.db.rollback(); raise
        export_status=self.export_after_commit()
        return {'status': 'ACCEPTED_STRUCTURE_ONLY', 'revision': revision, 'mappingVersion': mapping_version, 'invalidated': stale, 'semantic_validation': 'NOT_ESTABLISHED',**export_status}

    def issue(self, task):
        self.db.execute('INSERT OR REPLACE INTO handoffs VALUES(?,?,?)', (task['packetHash'], task['fragmentId'], packed(task)))
        self.db.commit()

    def accept_fragment(self, task, result, expected_revision):
        from jtcc import validate
        validate(result, 'result.schema.json')
        try:
            self.db.execute('BEGIN IMMEDIATE')
            meta = self.meta()
            if expected_revision != meta['revision'] or task['targetRevision'] != meta['revision']:
                raise ValueError('STALE_REVISION')
            known = self.db.execute('SELECT payload FROM handoffs WHERE id=?', (task['packetHash'],)).fetchone()
            if known is None or json.loads(known[0]) != task:
                raise ValueError('UNKNOWN_OR_TAMPERED_HANDOFF')
            if task['status'] == 'BUDGET_OVERFLOW':
                raise ValueError('OVERFLOW_TASK_NOT_DISPATCHABLE')
            if task['snapshot'] != meta['snapshot'] or result['fragmentId'] != task['fragmentId']:
                raise ValueError('FRAGMENT_ID_OR_SNAPSHOT_MISMATCH')
            if result['mappingVersion'] != meta['mapping_version'] or task['mappingVersion'] != meta['mapping_version']:
                raise ValueError('STALE_MAPPING_VERSION')
            available = {m['sourceSymbolId'] for m in self.registry()['mappings']}
            if not set(result['usedMappings']) <= available:
                raise ValueError('UNKNOWN_MAPPING_USAGE')
            if result['status'] == 'OK' and task.get('mappingGaps'):
                raise ValueError('UNRESOLVED_MAPPING_CANNOT_BE_OK')
            if 'FRAGMENT_BEGIN:' in result['targetCode'] or 'SKELETON_PLACEHOLDER' in result['targetCode']:
                raise ValueError('PLACEHOLDER_IN_FRAGMENT_RESULT')
            revision = meta['revision'] + 1
            self.db.execute('INSERT INTO fragment_results VALUES(?,?,?,?,?,?,?) ON CONFLICT(fragment_id) DO UPDATE SET revision=excluded.revision,mapping_version=excluded.mapping_version,status=excluded.status,validation_status=excluded.validation_status,payload=excluded.payload',
                            (result['fragmentId'],task['fileId'],revision,meta['mapping_version'],result['status'],'PROTOCOL_ONLY',packed(result)))
            self.db.execute('DELETE FROM mapping_usages WHERE fragment_id=?', (result['fragmentId'],))
            self.db.executemany('INSERT INTO mapping_usages VALUES(?,?)', [(result['fragmentId'],source) for source in result['usedMappings']])
            self.db.execute('UPDATE meta SET revision=?', (revision,))
            self.db.commit()
        except Exception:
            self.db.rollback(); raise
        export_status=self.export_after_commit()
        return {'status': 'ACCEPTED', 'translationStatus': result['status'], 'validationStatus': 'PROTOCOL_ONLY', 'revision': revision,**export_status}

    def export_after_commit(self):
        try:
            self.export()
            return {'exportStatus':'EXPORTED'}
        except OSError as exc:
            return {'exportStatus':'PENDING_REBUILD','exportError':str(exc)}

    def record_validation(self, subject, level, status, evidence):
        self.db.execute('INSERT INTO validation_runs(subject,level,status,payload) VALUES(?,?,?,?)', (subject,level,status,packed(evidence)))
        self.db.commit()

    def check_mapping_catalog(self,source,catalog_path):
        import hashlib
        path=Path(catalog_path);catalog=json.loads(path.read_text(encoding='utf-8'))
        row=self.db.execute('SELECT payload FROM mappings WHERE source_id=?',(source,)).fetchone()
        if row is None:raise ValueError('UNKNOWN_MAPPING')
        mapping=json.loads(row[0])
        matches=[item for item in catalog['callables'] if item['qualifiedName']==mapping['targetQualifiedName'] and item['signature']==mapping['targetSignature']]
        status='RULE_CHECKED' if len(matches)==1 else 'RULE_REJECTED'
        evidence={'catalogHash':hashlib.sha256(path.read_bytes()).hexdigest(),'mappingHash':hashlib.sha256(packed(mapping).encode()).hexdigest(),'matches':len(matches),'scope':'DECLARATION_MATCH_ONLY','behaviorEquivalent':False}
        self.record_validation('mapping:'+source,'rule',status,evidence)
        return {'status':status,'evidence':evidence}

    def export(self):
        from jtcc import write
        for row in self.db.execute('SELECT file_id,payload FROM skeletons'):
            write(self.root / 'skeletons' / (row['file_id'] + '.json'), json.loads(row['payload']))
        for row in self.db.execute('SELECT fragment_id,status,validation_status,payload FROM fragment_results'):
            write(self.root / 'fragment-results' / (row['fragment_id'] + '.json'), {**json.loads(row['payload']), 'currentStatus':row['status'], 'validationStatus':row['validation_status']})
        write(self.root / 'symbol-mapping.json', self.registry())
