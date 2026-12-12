"""Finite structured CFG/dataflow and conservative test contracts from AST nodes."""
import json
from semantic_index import uid,encoded


def dataflow(index,symbol):
    raw=json.loads(symbol['payload']); file_id=symbol['file_id']
    if raw.get('body_start') is None:return None
    rows=[dict(r) for r in index.db.execute('SELECT * FROM nodes WHERE file_id=? AND start>=? AND end<=? ORDER BY start,end',(file_id,raw['body_start'],raw['body_end']))]
    nodes={r['id']:{**json.loads(r['payload']),'sqlId':r['id']} for r in rows}
    by_local={n['nodeId']:k for k,n in nodes.items()}
    roots=[r['id'] for r in rows if r['kind']=='BlockStmt' and r['start']==raw['body_start'] and r['end']==raw['body_end']]
    if len(roots)!=1:return None
    edges=set();controls={};unknown=set();cfg=set()
    def node_id(local):return by_local.get(local)
    def connect(before,after):
        for a in before:
            for b in after:edges.add((a,b))
    def build(key,parents=()):
        if key is None:return set(),set()
        n=nodes[key];kind=n['kind']
        if kind=='BlockStmt':
            entry=set();previous=set()
            for local in n.get('statements',[]):
                start,finish=build(node_id(local),parents)
                if not entry:entry=start
                connect(previous,start);previous=finish
            return entry,previous
        cfg.add(key);controls[key]=list(parents)
        if kind=='IfStmt':
            yes,yes_exit=build(node_id(n['thenId']),parents+(key,));no,no_exit=build(node_id(n.get('elseId')),parents+(key,))
            connect({key},yes|no)
            return {key},yes_exit|no_exit|({key} if not no or not yes else set())
        if kind=='WhileStmt':
            start,finish=build(node_id(n['bodyId']),parents+(key,));connect({key},start);connect(finish,{key});return {key},{key}
        if kind in {'TryStmt','ThrowStmt','ForStmt','ForEachStmt','DoStmt','SwitchStmt','BreakStmt','ContinueStmt','SynchronizedStmt'}:unknown.add(kind)
        return {key},set() if kind in {'ReturnStmt','ThrowStmt'} else {key}
    build(roots[0])
    defs={};uses={};assertions=set();unknown_effects=[]
    def descendants(key):
        pending=[key];seen=set()
        while pending:
            current=pending.pop()
            if current in seen or current not in nodes:continue
            seen.add(current);yield nodes[current]
            pending.extend(node_id(c) for c in nodes[current].get('children',[]))
    for key in cfg:
        n=nodes[key];items=list(descendants(key))
        if n['kind'] in {'IfStmt','WhileStmt'}:
            items=list(descendants(node_id(n['conditionId'])))
        definitions=set();reads=set()
        for item in items:
            if item.get('defines'):definitions.add(item['nodeId'])
            if item.get('name'):reads.add(item.get('localDeclarationId') or 'MAY_NAME:'+item['name'])
            if item.get('assignmentTarget'):
                targets=[x for x in descendants(item['sqlId']) if x.get('name')==item['assignmentTarget']]
                if targets:definitions.add(targets[0].get('localDeclarationId') or 'MAY_NAME:'+item['assignmentTarget'])
                else:unknown.add('HEAP_OR_ALIAS_WRITE')
            if item.get('updateTarget'):unknown.add('UPDATE_OR_ALIAS_REQUIRES_REVIEW')
            if item.get('unknownSideEffects'):unknown_effects.append(item['nodeId'])
            if item['kind']=='AssertStmt' or item.get('callName','').startswith(('assert','verify')):assertions.add(key)
        defs[key]=definitions;uses[key]=reads
    incoming={k:set() for k in cfg};outgoing={k:set() for k in cfg}
    changed=True
    while changed:
        changed=False
        for key in sorted(cfg):
            before=set().union(*(outgoing[a] for a,b in edges if b==key))
            after={(var,definition) for var,definition in before if var not in defs[key]}|{(var,key) for var in defs[key]}
            if incoming[key]!=before or outgoing[key]!=after:incoming[key]=before;outgoing[key]=after;changed=True
    slice_nodes=set(assertions);pending=list(assertions)
    while pending:
        key=pending.pop()
        needed={d for var,d in incoming[key] if var in uses[key]}|set(controls[key])
        for other in needed-slice_nodes:slice_nodes.add(other);pending.append(other)
    # Unknown edges/effects prevent a claim of complete slicing: preserve full method.
    return {'cfgEdges':sorted([list(x) for x in edges]),'definitions':{k:sorted(v) for k,v in sorted(defs.items())},
            'reachingDefinitions':{k:sorted([list(x) for x in v]) for k,v in sorted(incoming.items())},'assertionSeeds':sorted(assertions),'sliceNodes':sorted(slice_nodes),
            'unknownSideEffects':sorted(set(unknown_effects)),'unknowns':sorted(unknown),'completeness':'PARTIAL','fallback':'FULL_METHOD_PRESERVED',
            'directFieldWritesStatus':'NOT_ESTABLISHED','assertionRecognition':'CANDIDATE_NAME_OR_JAVA_ASSERT'}


def enrich(index):
    with index.db:
        index.db.execute('DELETE FROM tests')
        index.db.execute("DELETE FROM facts WHERE kind IN ('LOCAL_DATAFLOW','TEST_CONTRACT','FRAMEWORK_ADAPTATION_GAPS')")
        symbols=[dict(s) for s in index.db.execute('SELECT * FROM symbols WHERE external=0')]
        file_meta={r['id']:json.loads(r['payload']) for r in index.db.execute('SELECT id,payload FROM files')}
        type_records={}
        for symbol in symbols:
            if symbol['kind']=='type':
                raw=json.loads(symbol['payload']);type_records[(symbol['environment_id'],raw['id'])]=(symbol,raw)
        def bound_annotations(symbol,raw):
            meta=file_meta[symbol['file_id']];imports=meta.get('imports',[]);result=[]
            for annotation in raw.get('annotations',[]):
                if '.' in annotation:result.append(annotation);continue
                explicit=[i['name'] for i in imports if i['name'].endswith('.'+annotation) and not i['static']]
                same=(meta.get('package','')+'.'+annotation).lstrip('.')
                wildcard=[i['name'][:-1]+annotation for i in imports if i['name'].endswith('.*') and not i['static']]
                if explicit:result.extend(explicit)
                elif (symbol['environment_id'],same) in type_records:result.append(same)
                elif len(wildcard)==1:result.extend(wildcard)
            return result
        def expanded_annotations(symbol,raw,seen=None):
            seen=set() if seen is None else seen;result=[]
            for name in bound_annotations(symbol,raw):
                if name in seen:continue
                seen.add(name);result.append(name)
                target=type_records.get((symbol['environment_id'],name))
                if target:result.extend(expanded_annotations(*target,seen))
            return result
        fixtures={}
        declarations={}
        for symbol in symbols:
            raw=json.loads(symbol['payload'])
            bindings=expanded_annotations(symbol,raw)
            annotations=[a.rsplit('.',1)[-1] for a in bindings if a and a.startswith(('org.junit.','org.mockito.'))]
            special=set(annotations)&{'Nested','TestInstance','ParameterizedTest','RepeatedTest','TestFactory','TestTemplate','ExtendWith','Mock','InjectMocks','Spy'}
            if special:
                index.db.execute('INSERT OR REPLACE INTO facts VALUES(?,?,?,?,?,?)',(uid(symbol['id'],'frameworkGaps'),symbol['id'],symbol['node_id'],'FRAMEWORK_ADAPTATION_GAPS','UNKNOWN',encoded({'annotations':sorted(special),'runtimeEffect':'NOT_ESTABLISHED','requires':'discovery or controlled runtime adapter'})))
            owner=raw.get('owner')
            if set(annotations)&{'Before','BeforeEach','BeforeAll','BeforeClass','After','AfterEach','AfterAll','AfterClass'}:
                fixtures.setdefault((symbol['environment_id'],owner),[]).append({'symbolId':symbol['id'],'annotations':annotations,'sourceStart':raw['start']})
            declarations[symbol['id']]=(symbol,raw,annotations,bindings)
        for sid,(symbol,raw,annotations,bindings) in declarations.items():
            if symbol['kind']=='method' and set(annotations)&{'Test','ParameterizedTest','RepeatedTest','TestFactory','TestTemplate'}:
                kind=next(a for a in annotations if a in {'Test','ParameterizedTest','RepeatedTest','TestFactory','TestTemplate'})
                framework='JUnit5' if any(a.startswith('org.junit.jupiter.') for a in bindings) else 'JUnit4'
                index.db.execute('INSERT OR REPLACE INTO tests VALUES(?,?,?,?,?)',(sid,framework,kind,'DECLARATION_ONLY',encoded({'annotations':annotations,'runtimeInstances':'UNKNOWN'})))
                owners=[];current=raw.get('owner');seen=set();pending=[current]
                while pending:
                    owner=pending.pop()
                    if owner in seen:continue
                    seen.add(owner);owners.append(owner)
                    target=type_records.get((symbol['environment_id'],owner))
                    if target:
                        for fact in index.db.execute("SELECT payload FROM facts WHERE symbol_id=? AND kind='TYPE_ANCESTORS'",(target[0]['id'],)):
                            pending.extend(json.loads(fact[0]).get('ancestors',[]))
                        if 'org.junit.jupiter.api.Nested' in expanded_annotations(*target):
                            enclosing=owner.rsplit('.',1)[0]
                            if (symbol['environment_id'],enclosing) in type_records:pending.append(enclosing)
                effective={}
                for owner in reversed(owners):
                    for other,decl,ann,_ in declarations.values():
                        if other['environment_id']==symbol['environment_id'] and decl.get('owner')==owner and other['kind']=='method':
                            signature=decl['id'].rsplit('#',1)[-1]
                            effective[signature]=(other,ann)
                inherited=[{'symbolId':other['id'],'annotations':ann} for other,ann in effective.values() if set(ann)&{'Before','BeforeEach','BeforeAll','BeforeClass','After','AfterEach','AfterAll','AfterClass'}]
                contract={'framework':framework,'kind':kind,'fixtures':inherited,'fixtureHierarchy':owners,
                          'lifecycle':'PER_METHOD_DEFAULT_OR_UNKNOWN_OVERRIDE','unknowns':['inherited, enclosing and interface fixtures require resolved hierarchy review','extensions, composed annotations, parameterized data and Mockito injection need discovery/runtime evidence']}
                index.db.execute('INSERT OR REPLACE INTO facts VALUES(?,?,?,?,?,?)',(uid(sid,'testContract'),sid,symbol['node_id'],'TEST_CONTRACT','MAY',encoded(contract)))
            if symbol['kind'] in {'method','constructor'}:
                flow=dataflow(index,symbol)
                if flow:index.db.execute('INSERT OR REPLACE INTO facts VALUES(?,?,?,?,?,?)',(uid(sid,'dataflow'),sid,symbol['node_id'],'LOCAL_DATAFLOW','MAY',encoded(flow)))
        # The same read-only recognizer feeds D2 delivery. No name-only JUnit3 path.
        from static_test_discovery import discover_junit3
        for test in discover_junit3(index)['tests']:
            sid=test['symbolId'];symbol=next(s for s in symbols if s['id']==sid)
            index.db.execute('INSERT OR REPLACE INTO tests VALUES(?,?,?,?,?)',(sid,'JUnit3','TestCaseMethod','DECLARATION_ONLY',encoded(test)))
            contract={'framework':'JUnit3','kind':'TestCaseMethod','fixtures':test['fixtures'],
                      'fixtureHierarchy':test['hierarchySymbolIds'],'frameworkDiscovery':test,
                      'lifecycle':'PER_METHOD_DEFAULT_OR_UNKNOWN_OVERRIDE',
                      'unknowns':['custom suites and runtime instances not established']}
            index.db.execute('INSERT OR REPLACE INTO facts VALUES(?,?,?,?,?,?)',(uid(sid,'testContract'),sid,symbol['node_id'],'TEST_CONTRACT','RESOLVED',encoded(contract)))
