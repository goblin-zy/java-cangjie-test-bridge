"""V0.3 normalized SQLite contract and streamed Java entity importer."""
import hashlib
import json
from pathlib import Path
import sqlite3


def encoded(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=True)


def sql_text(value):
    """SQLite TEXT has no lone surrogates. Full original remains in JSON payload."""
    return value.encode('utf-8',errors='backslashreplace').decode('utf-8') if isinstance(value,str) else value


def uid(*values):
    return hashlib.sha256(encoded(values).encode()).hexdigest()[:32]


SCHEMA='''
PRAGMA foreign_keys=ON;
CREATE TABLE snapshots(id TEXT PRIMARY KEY,schema_version TEXT NOT NULL,manifest TEXT NOT NULL);
CREATE TABLE environments(id TEXT PRIMARY KEY,snapshot_id TEXT REFERENCES snapshots(id),module_id TEXT,source_set TEXT,release INTEGER,payload TEXT NOT NULL);
CREATE TABLE files(id TEXT PRIMARY KEY,environment_id TEXT REFERENCES environments(id),path TEXT NOT NULL,source_hash TEXT NOT NULL,status TEXT,payload TEXT,UNIQUE(environment_id,path));
CREATE INDEX files_path ON files(path);
CREATE TABLE nodes(id TEXT PRIMARY KEY,file_id TEXT REFERENCES files(id),parent_id TEXT REFERENCES nodes(id) DEFERRABLE INITIALLY DEFERRED,kind TEXT,start INTEGER,end INTEGER,payload TEXT NOT NULL);
CREATE INDEX nodes_file_span ON nodes(file_id,start,end);
CREATE INDEX nodes_parent ON nodes(parent_id);
CREATE TABLE symbols(id TEXT PRIMARY KEY,environment_id TEXT REFERENCES environments(id),file_id TEXT REFERENCES files(id),node_id TEXT REFERENCES nodes(id) DEFERRABLE INITIALLY DEFERRED,declaration_owner TEXT,declared_signature TEXT,resolved_signature TEXT,kind TEXT,external INTEGER NOT NULL DEFAULT 0,payload TEXT NOT NULL,UNIQUE(environment_id,node_id,kind));
CREATE TABLE refs(id TEXT PRIMARY KEY,file_id TEXT REFERENCES files(id),source_node_id TEXT REFERENCES nodes(id) DEFERRABLE INITIALLY DEFERRED,source_symbol_id TEXT REFERENCES symbols(id),target_symbol_id TEXT REFERENCES symbols(id),kind TEXT,resolution TEXT,evidence TEXT,unresolved_reason TEXT,payload TEXT NOT NULL);
CREATE INDEX symbols_node ON symbols(node_id);
CREATE INDEX symbols_file ON symbols(file_id);
CREATE INDEX symbols_environment ON symbols(environment_id);
CREATE INDEX refs_node ON refs(source_node_id);
CREATE INDEX refs_file ON refs(file_id);
CREATE INDEX refs_source ON refs(source_symbol_id);
CREATE INDEX refs_target ON refs(target_symbol_id);
CREATE TABLE facts(id TEXT PRIMARY KEY,symbol_id TEXT REFERENCES symbols(id),node_id TEXT REFERENCES nodes(id),kind TEXT,evidence TEXT,payload TEXT NOT NULL);
CREATE INDEX facts_symbol ON facts(symbol_id);
CREATE INDEX facts_node ON facts(node_id);
CREATE TABLE tests(symbol_id TEXT PRIMARY KEY REFERENCES symbols(id),framework TEXT,kind TEXT,instance_status TEXT,payload TEXT NOT NULL);
CREATE TABLE fragments(id TEXT PRIMARY KEY,owner_symbol_id TEXT REFERENCES symbols(id),file_id TEXT REFERENCES files(id),start INTEGER,end INTEGER,source_hash TEXT,payload TEXT NOT NULL);
CREATE TABLE diagnostics(id TEXT PRIMARY KEY,environment_id TEXT REFERENCES environments(id),file_id TEXT REFERENCES files(id),kind TEXT,severity TEXT,reason TEXT,payload TEXT NOT NULL);
PRAGMA user_version=3;
'''


class SemanticIndex:
    def __init__(self, root, create=False, read_only=False):
        self.root=Path(root);path=self.root/'index/semantic.db'
        if read_only:
            if create:raise ValueError('READ_ONLY_INDEX_CANNOT_CREATE')
            if not path.is_file():raise ValueError('INDEX_NOT_FOUND')
            self.db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
            self.db.execute('PRAGMA query_only=ON')
        else:
            path.parent.mkdir(parents=True,exist_ok=True)
            self.db=sqlite3.connect(path)
        self.db.row_factory=sqlite3.Row
        self.db.execute('PRAGMA foreign_keys=ON')
        if create:self.db.executescript(SCHEMA)
        elif self.db.execute('PRAGMA user_version').fetchone()[0]!=3:raise ValueError('NOT_V03_INDEX')

    def close(self):self.db.close()

    def diagnostic(self, kind, reason, environment=None, file_id=None, severity='WARNING', **extra):
        payload={'kind':kind,'reason':reason,'environmentId':environment,'fileId':file_id,'severity':severity,**extra}
        self.db.execute('INSERT OR IGNORE INTO diagnostics VALUES(?,?,?,?,?,?,?)',(uid(payload),environment,file_id,kind,severity,sql_text(str(reason)),encoded(payload)))

    def import_stream(self, path, env, source, batch_size=1000):
        source=Path(source).resolve(); eid=env['environmentId']
        count=0
        pending_nodes=[]
        def flush_nodes():
            if pending_nodes:
                self.db.executemany('INSERT INTO nodes VALUES(?,?,?,?,?,?,?)',pending_nodes)
                pending_nodes.clear()
        # Each row is consumed immediately. Foreign keys are deferred for parent/decl ordering.
        with self.db, Path(path).open(encoding='utf-8') as stream:
            for line in stream:
                row=json.loads(line); value=row['payload']; entity=row['entity']
                if entity!='ast_nodes':flush_nodes()
                rel=Path(row['file']).resolve().relative_to(source).as_posix()
                fid=uid(eid,rel)
                nid=lambda local:uid(fid,local) if local is not None else None
                if entity=='file':
                    previous=json.loads(self.db.execute('SELECT payload FROM files WHERE id=?',(fid,)).fetchone()[0])
                    decision=previous.get('encodingDecision',{})
                    if value.get('decodedHash') and value['decodedHash']!=decision.get('decodedHash',value['decodedHash']):raise ValueError('CROSS_RUNTIME_DECODE_MISMATCH: '+rel)
                    value={**previous,**value}
                    self.db.execute('UPDATE files SET status=?,payload=? WHERE id=?',(value['status'],encoded(value),fid))
                    for issue in value.get('issues',[]):self.diagnostic(value.get('reasonCode','JAVA_PARSE'),issue,eid,fid,byteOffset=value.get('byteOffset'))
                    for issue in value.get('positionIssues',[]):
                        implicit=issue['reasonCode']=='IMPLICIT_NODE_NO_SOURCE_RANGE'
                        self.diagnostic('IMPLICIT_SOURCE_POSITION' if implicit else 'POSITION_UNTRUSTED',issue,eid,fid,severity='INFO' if implicit else 'ERROR')
                elif entity=='syntax':
                    previous=json.loads(self.db.execute('SELECT payload FROM files WHERE id=?',(fid,)).fetchone()[0])
                    value={**previous,**value}
                    self.db.execute('UPDATE files SET payload=? WHERE id=?',(encoded(value),fid))
                elif entity=='ast_nodes':
                    loc=value['location']
                    pending_nodes.append((nid(value['nodeId']),fid,nid(value.get('parentId')),value['kind'],loc['start'],loc['end'],encoded(value)))
                    if len(pending_nodes)>=batch_size:flush_nodes()
                elif entity in {'syntax_members','syntax_types'}:
                    sid=uid(eid,fid,value['nodeId'],value['kind'])
                    self.db.execute('INSERT INTO symbols VALUES(?,?,?,?,?,?,?,?,?,?)',(sid,eid,fid,nid(value['nodeId']),sql_text(value.get('owner')),sql_text(value['id']),None,value['kind'],0,encoded(value)))
                elif entity=='declarations':
                    loc=value['location']
                    self.db.execute('UPDATE symbols SET resolved_signature=? WHERE file_id=? AND node_id=?',(sql_text(value.get('signature')),fid,nid(value.get('nodeId'))))
                    # Older Java declaration rows do not carry nodeId: exact declaration match.
                    if not value.get('nodeId'):
                        for s in self.db.execute('SELECT id,payload FROM symbols WHERE file_id=?',(fid,)).fetchall():
                            item=json.loads(s['payload'])
                            if item['start']==loc['start'] and item['kind']==value['kind']:self.db.execute('UPDATE symbols SET resolved_signature=? WHERE id=?',(sql_text(value.get('signature')),s['id']))
                elif entity=='references':
                    source_hash=self.db.execute('SELECT source_hash FROM files WHERE id=?',(fid,)).fetchone()[0]
                    loc=value.get('location',{})
                    value['sourceAnchor']=hashlib.sha256(encoded([source_hash,rel,loc.get('start'),loc.get('end'),value['kind'],value.get('nodeId')]).encode()).hexdigest()
                    refid=uid(fid,value.get('nodeId'),value['kind'])
                    self.db.execute('INSERT INTO refs VALUES(?,?,?,?,?,?,?,?,?,?)',(refid,fid,nid(value.get('nodeId')),None,None,value['kind'],value['resolution'],'UNKNOWN',sql_text(value.get('reason')),encoded(value)))
                elif entity=='types' and value.get('location'):
                    for symbol in self.db.execute("SELECT s.id,s.node_id FROM symbols s JOIN nodes n ON s.node_id=n.id WHERE s.file_id=? AND n.start=? AND s.kind='type'",(fid,value['location']['start'])).fetchall():
                        self.db.execute('INSERT INTO facts VALUES(?,?,?,?,?,?)',(uid(symbol['id'],'ancestors'),symbol['id'],symbol['node_id'],'TYPE_ANCESTORS','RESOLVED' if 'ancestors' in value else 'UNKNOWN',encoded(value)))
                count+=1
            flush_nodes()
        return count

    def bind(self):
        envs={r['id']:json.loads(r['payload']) for r in self.db.execute('SELECT * FROM environments')}
        files={r['id']:dict(r) for r in self.db.execute('SELECT * FROM files')}
        symbol_by_node={r['node_id']:r['id'] for r in self.db.execute('SELECT id,node_id FROM symbols WHERE external=0')}
        parents={r['id']:r['parent_id'] for r in self.db.execute('SELECT id,parent_id FROM nodes')}
        for node in parents:
            current=node;seen=set()
            while current is not None:
                if current in seen:raise ValueError('AST_PARENT_CYCLE: '+node)
                seen.add(current);current=parents.get(current)
        source_root=(self.root/'source').resolve()
        types=[dict(r) for r in self.db.execute("SELECT environment_id,declared_signature FROM symbols WHERE kind='type'")]
        duplicates={}
        for eid,env in envs.items():
            visible={}
            for item in types:
                other=envs[item['environment_id']]
                if other['moduleId']==env['moduleId'] and (other['sourceSet']=='main' or other['sourceSet']==env['sourceSet']) or other['moduleId'] in env['visibleModules'] and other['sourceSet']=='main':
                    visible.setdefault(item['declared_signature'],0);visible[item['declared_signature']]+=1
            duplicates[eid]={name for name,count in visible.items() if count>1}
            for name in duplicates[eid]:self.diagnostic('DUPLICATE_VISIBLE_TYPE',name,eid,severity='ERROR')
        with self.db:
            for row in self.db.execute('SELECT * FROM refs').fetchall():
                raw=json.loads(row['payload']); file=files[row['file_id']]; env=envs[file['environment_id']]
                current=row['source_node_id'];source_symbol=None
                while current is not None:
                    if current in symbol_by_node:source_symbol=symbol_by_node[current];break
                    current=parents.get(current)
                target=None;status=raw['resolution'];reason=raw.get('reason');evidence='UNKNOWN'
                location=raw.get('target_location')
                if location:
                    try: target_file=Path(location['file']).resolve().relative_to(source_root).as_posix()
                    except ValueError: target_file=None
                    candidates=[]
                    if target_file:
                        for candidate in self.db.execute('SELECT s.id,s.environment_id,s.kind,n.start,s.payload FROM symbols s JOIN nodes n ON s.node_id=n.id JOIN files f ON s.file_id=f.id WHERE f.path=? AND n.start=?',(target_file,location['start'])):
                            other=envs[candidate['environment_id']]
                            allowed=other['moduleId']==env['moduleId'] and (other['sourceSet']=='main' or other['sourceSet']==env['sourceSet']) or other['moduleId'] in env['visibleModules'] and other['sourceSet']=='main'
                            matching=candidate['kind'] in ({'field'} if raw['kind'] in {'identifier','member_select'} else {'method','constructor'})
                            if allowed and matching:candidates.append(candidate['id'])
                    if len(candidates)==1:target=candidates[0];status='RESOLVED';evidence='RESOLVED'
                    elif len(candidates)>1:status='AMBIGUOUS';reason='MULTIPLE_VISIBLE_DECLARATIONS'
                    else:status='UNRESOLVED';reason='DECLARATION_NOT_VISIBLE'
                elif raw.get('target_signature') and status=='resolved_static':
                    target=uid('external',env['environmentId'],raw['target_signature'])
                    self.db.execute('INSERT OR IGNORE INTO symbols VALUES(?,?,?,?,?,?,?,?,?,?)',(target,env['environmentId'],None,None,sql_text(raw.get('target_owner')),sql_text(raw['target_signature']),sql_text(raw['target_signature']),'external',1,encoded(raw)))
                    status='RESOLVED_EXTERNAL';evidence='RESOLVED'
                    if raw.get('target_owner','').startswith(('java.','javax.')) and env['platformApiStatus']!='COMPILE_VALIDATED':
                        status='RESOLVED_EXTERNAL_UNVALIDATED_PLATFORM';evidence='MAY';reason='HOST_JDK_BINDING_NOT_VALIDATED_FOR_RELEASE'
                elif status=='local_or_parameter':status='LOCAL_OR_PARAMETER';evidence='RESOLVED'
                if raw.get('target_owner') in duplicates[env['environmentId']]:
                    target=None;status='AMBIGUOUS';evidence='UNKNOWN';reason='DUPLICATE_VISIBLE_TYPE'
                if evidence=='UNKNOWN':self.diagnostic('UNRESOLVED_REFERENCE',reason or status,file['environment_id'],row['file_id'],refId=row['id'])
                elif evidence=='MAY':self.diagnostic('UNVALIDATED_PLATFORM_REFERENCE',reason,file['environment_id'],row['file_id'],refId=row['id'])
                self.db.execute('UPDATE refs SET source_symbol_id=?,target_symbol_id=?,resolution=?,evidence=?,unresolved_reason=? WHERE id=?',(source_symbol,target,status,evidence,sql_text(reason),row['id']))

    def get_symbol(self, symbol):
        row=self.db.execute('SELECT * FROM symbols WHERE id=?',(symbol,)).fetchone()
        if row is None:raise ValueError('UNKNOWN_SYMBOL')
        return dict(row)

    def get_references(self, symbol):return [dict(r) for r in self.db.execute('SELECT * FROM refs WHERE source_symbol_id=? ORDER BY id',(symbol,))]
    def get_dependencies(self, symbol):return [dict(r) for r in self.db.execute('SELECT DISTINCT s.* FROM refs r JOIN symbols s ON r.target_symbol_id=s.id WHERE r.source_symbol_id=? ORDER BY s.id',(symbol,))]
    def get_fragment_symbols(self, fragment):
        return [dict(r) for r in self.db.execute('SELECT DISTINCT s.* FROM fragments f JOIN nodes n ON n.file_id=f.file_id AND n.start>=f.start AND n.end<=f.end JOIN refs r ON r.source_node_id=n.id JOIN symbols s ON r.target_symbol_id=s.id WHERE f.id=? ORDER BY s.id',(fragment,))]
    def get_test_fixtures(self,symbol):return [json.loads(r[0]) for r in self.db.execute("SELECT payload FROM facts WHERE symbol_id=? AND kind='TEST_CONTRACT'",(symbol,))]
    def get_unresolved_refs(self,file_id=None):return [dict(r) for r in self.db.execute("SELECT * FROM refs WHERE evidence IN ('UNKNOWN','MAY')"+(' AND file_id=?' if file_id else '')+' ORDER BY id',(file_id,) if file_id else ())]
    def get_active_reference_gaps(self,file_id=None):
        if not self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='merged_bindings'").fetchone():return self.get_unresolved_refs(file_id)
        query='SELECT r.*,m.payload AS merged FROM refs r JOIN merged_bindings m ON r.id=m.reference_id WHERE m.trusted=0'+(' AND r.file_id=?' if file_id else '')+' ORDER BY r.id'
        result=[]
        for row in self.db.execute(query,(file_id,) if file_id else ()):
            merged=json.loads(row['merged']);result.append({**dict(row),'parserUnresolvedReason':row['unresolved_reason'],'unresolved_reason':merged['reason'],'mergedStatus':merged['status']})
        return result
    def get_fact_evidence(self,fact):
        row=self.db.execute('SELECT * FROM facts WHERE id=?',(fact,)).fetchone()
        return dict(row) if row else None

    def get_reference_evidence(self,reference):
        available=self.db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='reference_evidence'").fetchone()
        if not available:return {'status':'UNAVAILABLE','reason':'COMPILER_EVIDENCE_NOT_GENERATED'}
        rows=self.db.execute('SELECT r.* FROM refs r WHERE r.id=? OR json_extract(r.payload,\'$.sourceAnchor\')=? ORDER BY r.id',(reference,reference)).fetchall()
        if not rows:raise ValueError('UNKNOWN_REFERENCE_OR_ANCHOR')
        return [{'reference':{**dict(row),'payload':json.loads(row['payload'])},
                 'observations':[{**dict(r),'payload':json.loads(r['payload'])} for r in self.db.execute('SELECT backend,status,observation_id,payload FROM reference_evidence WHERE reference_id=? ORDER BY backend,id',(row['id'],))],
                 'merged':json.loads(self.db.execute('SELECT payload FROM merged_bindings WHERE reference_id=?',(row['id'],)).fetchone()[0])} for row in rows]

    def text(self,file_id,start,end):
        row=self.db.execute('SELECT path,source_hash,payload FROM files WHERE id=?',(file_id,)).fetchone()
        raw=(self.root/'source'/row['path']).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=row['source_hash']:raise ValueError('SOURCE_HASH_MISMATCH')
        from source_text import SourceText
        payload=json.loads(row['payload']);decision=payload.get('encodingDecision',{})
        if payload.get('positionTrusted') is False:raise ValueError('POSITION_UNTRUSTED')
        return SourceText.decode(raw,override=decision.get('encoding')).slice_text(start,end)

    def check(self):
        if self.db.execute('PRAGMA foreign_key_check').fetchall():raise ValueError('SQL_FOREIGN_KEY_FAILURE')
        if self.db.execute('PRAGMA integrity_check').fetchone()[0]!='ok':raise ValueError('SQL_INTEGRITY_FAILURE')
