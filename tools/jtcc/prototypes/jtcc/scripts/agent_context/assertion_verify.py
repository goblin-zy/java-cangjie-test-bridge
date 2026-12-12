"""Independent D2 checker. Does not import discovery, registry or interpreter."""
import json
from pathlib import Path
from semantic_index import uid
import jtcc as core
from agent_context.evidence_view import EvidenceView
from agent_context.expression_facts import hashfile


def expected_semantics(target,library):
    """Independent finite specification, using compiler parameter metadata."""
    if library and library['coordinate']=='org.junit.jupiter:junit-jupiter-api' and target.get('owner')=='org.junit.jupiter.api.Assertions':
        if target.get('kind')!='METHOD' or target.get('returnType')!='void':return None
        p=target.get('erasedParameters',[]);message=bool(p and p[-1]=='java.lang.String');args=p[:-1] if message else p;name=target.get('name');c=None;roles={'actual':0}
        if name in ['assertNull','assertNotNull'] and args==['java.lang.Object']:c={'kind':'IS_NULL' if name=='assertNull' else 'NOT_NULL'}
        elif name in ['assertTrue','assertFalse'] and args==['boolean']:c={'kind':'BOOLEAN_EQUALS','expectedBoolean':name=='assertTrue'}
        elif name in ['assertSame','assertNotSame'] and args==['java.lang.Object','java.lang.Object']:roles={'expected':0,'actual':1};c={'kind':'REFERENCE_SAME' if name=='assertSame' else 'REFERENCE_DIFFERENT'}
        elif name=='assertEquals' and len(args)==2 and args[0]==args[1]:
            roles={'expected':0,'actual':1}
            if args[0] in ['boolean','byte','char','short','int','long']:c={'kind':'PRIMITIVE_EQUALS','valueType':args[0]}
            elif args[0]=='java.lang.Object':c={'kind':'OBJECT_EQUALS','direction':'EXPECTED_TO_ACTUAL','expectedNullPolicy':'ACTUAL_MUST_BE_NULL','nonNullPolicy':'EXPECTED_EQUALS_ACTUAL'}
        descriptors={'boolean':'Z','byte':'B','char':'C','short':'S','int':'I','long':'J','java.lang.Object':'Ljava/lang/Object;','java.lang.String':'Ljava/lang/String;'}
        if c is None or any(v not in descriptors for v in p):return None
        desc='('+''.join(descriptors[v] for v in p)+')V'
        if target.get('elementKey')!='org.junit.jupiter.api.Assertions#'+name+desc or target.get('declaredSignature')!='org.junit.jupiter.api.Assertions.'+name+'('+','.join(p)+')':return None
        if message:roles['message']=len(p)-1
        return roles,c
    if not library or target.get('owner') not in {'junit.framework.TestCase','junit.framework.Assert','org.junit.Assert'}:return None
    if target.get('kind')!='METHOD' or target.get('returnType')!='void':return None
    name=target.get('name');params=target.get('erasedParameters',[])
    widths={'assertNotNull':1,'assertNull':1,'assertTrue':1,'assertFalse':1,'assertSame':2,'assertNotSame':2,'assertEquals':2}
    if name not in widths:return None
    offset=1 if len(params)==widths[name]+1 and params[0]=='java.lang.String' else 0
    values=params[offset:]
    if len(values)!=widths[name]:return None
    roles={'actual':offset};comparison=None
    if name in {'assertNotNull','assertNull'} and values==['java.lang.Object']:comparison={'kind':{'assertNotNull':'NOT_NULL','assertNull':'IS_NULL'}[name]}
    elif name in {'assertTrue','assertFalse'} and values==['boolean']:comparison={'kind':'BOOLEAN_EQUALS','expectedBoolean':name=='assertTrue'}
    elif name in {'assertSame','assertNotSame'} and values==['java.lang.Object','java.lang.Object']:
        roles={'expected':offset,'actual':offset+1};comparison={'kind':'REFERENCE_SAME' if name=='assertSame' else 'REFERENCE_DIFFERENT'}
    elif name=='assertEquals' and len(values)==2 and values[0]==values[1]:
        roles={'expected':offset,'actual':offset+1}
        if values[0] in {'boolean','byte','char','short','int','long'}:comparison={'kind':'PRIMITIVE_EQUALS','valueType':values[0]}
        elif values[0] in {'java.lang.Object','java.lang.String'}:comparison={'kind':'OBJECT_EQUALS','direction':'EXPECTED_TO_ACTUAL','expectedNullPolicy':'ACTUAL_MUST_BE_NULL','nonNullPolicy':'EXPECTED_EQUALS_ACTUAL'}
    if comparison is None:return None
    if offset:roles['message']=0
    return roles,comparison


def check_discovery(view,discovery,files=None):
    db=view.db;seen=set()
    if discovery['sourceSnapshotId']!=view.manifest['snapshot']:raise ValueError('DISCOVERY_SNAPSHOT_MISMATCH')
    if discovery['schemaVersion']=='jtcc-test-discovery-v2':
        from agent_context.jupiter_verify import check_jupiter
        check_jupiter(view,discovery,files or view.manifest['scopeLock']['translationFiles'])
        discovery={**discovery,'tests':[t for t in discovery['tests'] if t['framework']=='JUnit3']}
    for test in discovery['tests']:
        symbol=view.symbols.get(test['symbolId']);cls=view.symbols.get(test['classId'])
        if not symbol or not cls:raise ValueError('TEST_DECLARATION_MISSING')
        if cls['kind']!='type' or 'abstract' in cls['detail'].get('modifiers',[]):raise ValueError('TEST_CLASS_INELIGIBLE')
        raw=symbol['detail'];mods=raw.get('modifiers',[])
        if symbol['kind']!='method' or not raw['name'].startswith('test') or raw.get('parameters') or raw.get('return_type')!='void' or 'public' not in mods or 'static' in mods:raise ValueError('TEST_SIGNATURE_INVALID')
        if test['name']!=raw['name'] or test['className']!=cls['detail']['id'] or test['classId']!=test['hierarchySymbolIds'][0]:raise ValueError('TEST_MEMBERSHIP_INVALID')
        if test['framework']!='JUnit3' or test['status']!='STATIC_DECLARATION_CONFIRMED' or test['runtimeInstances']!='NOT_ESTABLISHED' or test['suiteExecution']!='NOT_PERFORMED':raise ValueError('TEST_STATUS_OVERCLAIM')
        if test['selectionFile']!=view.files[cls['file_id']]['path'] or test['declarationFile']!=view.files[symbol['file_id']]['path'] or test['environmentId']!=cls['environment_id'] or test['declaredEnvironmentId']!=symbol['environment_id']:raise ValueError('TEST_SOURCE_ENVIRONMENT_MISMATCH')
        if test['testId']!=uid(view.manifest['snapshot'],cls['id'],symbol['id'],'JUnit3') or test['testId'] in seen:raise ValueError('TEST_ID_INVALID_OR_DUPLICATED')
        seen.add(test['testId'])
        hierarchy=[view.symbols.get(i) for i in test['hierarchySymbolIds']]
        if not all(hierarchy) or raw['owner'] not in {s['detail']['id'] for s in hierarchy}:raise ValueError('TEST_HIERARCHY_INVALID')
        if len({s['id'] for s in hierarchy})!=len(hierarchy):raise ValueError('TEST_HIERARCHY_CYCLE')
        if test['inherited']!=(raw['owner']!=cls['detail']['id']):raise ValueError('TEST_INHERITED_FLAG_INVALID')
        if len(test['typeEdgeIds'])!=len(hierarchy):raise ValueError('TEST_HIERARCHY_PROOF_MISSING')
        for i,(owner,identifier) in enumerate(zip(hierarchy,test['typeEdgeIds'])):
            row=db.execute('SELECT * FROM type_edges WHERE id=?',(identifier,)).fetchone()
            if not row or row['file_id']!=owner['file_id']:raise ValueError('TEST_TYPE_EDGE_INVALID')
            edge=json.loads(row['payload']);target=edge.get('target') or {};loc=edge['location']
            if edge['status']!='COMPILER_BOUND' or not owner['detail']['start']<=loc['start']<owner['detail']['header_end']:raise ValueError('TEST_TYPE_EDGE_UNCONFIRMED')
            if i+1<len(hierarchy):
                if target.get('origin',{}).get('kind')!='SOURCE' or target.get('owner')!=hierarchy[i+1]['detail']['id']:raise ValueError('TEST_INHERITANCE_LINK_INVALID')
            else:
                library=view.libraries.identity(target,owner['environment_id'])
                if target.get('owner')!='junit.framework.TestCase' or library!=test['library']:raise ValueError('TEST_FRAMEWORK_IDENTITY_INVALID')


def verify_assertions(index,bundle,golden=None):
    root=Path(bundle).resolve();manifest=core.read(root/'manifest.json')
    if manifest['contentId']!=core.digest({k:v for k,v in manifest.items() if k!='contentId'}):raise ValueError('D2_MANIFEST_ID_MISMATCH')
    for name,expected in manifest['artifacts'].items():
        path=core.safe(root,name)
        if hashfile(path)!=expected:raise ValueError('D2_ARTIFACT_HASH_MISMATCH: '+name)
    discovery=core.read(root/'test-discovery.json');facts=core.read(root/'assertion-facts.json')
    core.validate(facts,'assertion-facts.schema.json')
    with EvidenceView(index) as view:
        if manifest['sourceSnapshotId']!=view.manifest['snapshot'] or facts['sourceSnapshotId']!=view.manifest['snapshot']:raise ValueError('D2_SNAPSHOT_MISMATCH')
        revision=view.material.overlay['evidenceRevision'] if view.material.overlay else None
        if manifest['compilerEvidenceRevision']!=revision or facts['compilerEvidenceRevision']!=revision:raise ValueError('D2_COMPILER_REVISION_MISMATCH')
        if manifest['inputDatabaseSha256']!=view.databaseHash:raise ValueError('D2_INPUT_INDEX_MISMATCH')
        check_discovery(view,discovery,manifest['files'])
        files=manifest['files'];data=view.expressions(files)
        by_node={e['nodeId']:e for e in data['expressions'].values()};events={e['exprId']:e for e in data['events'].values()}
        tests={t['testId']:t for t in discovery['tests']};expected={};uninterpreted={};fluent_expected={}
        for test in tests.values():
            for expr in data['expressions'].values():
                if expr['memberId']!=test['symbolId'] or expr['kind']!='MethodCallExpr':continue
                bound=[b for b in expr['bindings'] if b.get('merged') and b['merged'].get('trusted') and b['merged'].get('role')=='METHOD_CALL']
                binding=bound[0] if len(bound)==1 else None
                target=(binding['merged'].get('compilerTarget') or {}) if binding else {}
                library=view.libraries.identity(target,expr['anchor']['environmentId']) if binding else None
                if library and library['coordinate']=='org.assertj:assertj-core' or ({target.get('name')}|{b.get('sourceName') for b in expr['bindings']}) & {'isEqualTo','isNull','isNotNull','isThrownBy','isNotEqualTo','isInstanceOf'}:
                    from agent_context.fluent_verify import expected_fluent
                    specified=expected_fluent(view,test,expr,data)
                    if specified:
                        fluent_expected[(test['testId'],expr['exprId'])]=specified;continue
                    diagnostic_names={target.get('name')}|{b.get('sourceName') for b in expr['bindings']}
                    if diagnostic_names & {'isEqualTo','isNull','isNotNull','isThrownBy','isNotEqualTo','isInstanceOf'}:
                        uninterpreted[(test['testId'],expr['exprId'])]={'testId':test['testId'],'exprId':expr['exprId'],'source':expr['source'],'anchor':expr['anchor'],
                            'status':'UNSUPPORTED_FLUENT_TERMINAL' if library else 'UNCONFIRMED_FLUENT_FRAMEWORK','bindings':expr['bindings']}
                        continue
                    if library and library['coordinate']=='org.assertj:assertj-core':continue
                semantics=expected_semantics(target,library)
                if semantics:expected[(test['testId'],expr['exprId'])]=(expr,events[expr['exprId']],binding,library,semantics)
                elif target.get('name','').startswith('assert') or any((b.get('sourceName') or '').startswith('assert') for b in expr['bindings']):
                    uninterpreted[(test['testId'],expr['exprId'])]={'testId':test['testId'],'exprId':expr['exprId'],'source':expr['source'],'anchor':expr['anchor'],
                       'status':'UNTRUSTED_BINDING' if not binding else 'UNSUPPORTED_SIGNATURE' if library else 'NOT_RECOGNIZED_FRAMEWORK','bindings':expr['bindings']}
        observed_uninterpreted={(c['testId'],c['exprId']):c for c in facts['uninterpretedCandidates']}
        if len(observed_uninterpreted)!=len(facts['uninterpretedCandidates']) or observed_uninterpreted!=uninterpreted:raise ValueError('UNINTERPRETED_CANDIDATE_COVERAGE_FAILED')
        if facts['schemaVersion']=='jtcc-assertion-facts-v2':
            coverage=[{'testId':a['testId'],'exprId':a['exprId'],'status':'INTERPRETED'} for a in facts['assertions']]+[
                {'testId':c['testId'],'exprId':c['exprId'],'status':'UNSUPPORTED'} for c in facts['uninterpretedCandidates']]
            if facts.get('terminalCoverage')!=coverage or facts.get('discoveryCoverage')!=discovery['coverageLedger']:raise ValueError('ASSERTION_TERMINAL_COVERAGE_LEDGER_MISMATCH')
        actual={}
        for assertion in facts['assertions']:
            key=(assertion['testId'],assertion['exprId'])
            if key in actual:raise ValueError('ASSERTION_OCCURRENCE_DUPLICATED')
            actual[key]=assertion
        if actual.keys()!=expected.keys()|fluent_expected.keys():raise ValueError('ASSERTION_OCCURRENCE_COVERAGE_FAILED')
        for key,specified in fluent_expected.items():
            if actual[key]!=specified:raise ValueError('FLUENT_ASSERTION_ROLE_CHAIN_EFFECT_OR_DEFERRED_LINK_MISMATCH')
        def argument(node):
            e=by_node[node];return {'exprId':e['exprId'],'nodeId':node,'source':e['source'],'anchor':e['anchor']}
        for key,(expr,event,binding,library,(roles,comparison)) in expected.items():
            a=actual[key];test=tests[key[0]]
            if a['testName']!=test['name'] or a['assertionId']!=uid(test['testId'],event['eventId'],'assertion'):raise ValueError('ASSERTION_IDENTITY_INVALID')
            for field in ['eventId','regionId','executionMode','orderWithinRegion']:
                if a[field]!=event[field]:raise ValueError('ASSERTION_EVENT_RELATION_MISMATCH: '+field)
            if a['anchor']!=expr['anchor'] or a['source']!=expr['source'] or a['binding']!=binding or a['library']!=library:raise ValueError('ASSERTION_EVIDENCE_MISMATCH')
            nodes=expr['links']['argumentIds']
            if a['arguments']!=[argument(n) for n in nodes] or a['roles']!={name:argument(nodes[i]) for name,i in roles.items()}:raise ValueError('ASSERTION_ARGUMENT_ROLE_MISMATCH')
            if a['comparison']!=comparison or a['rule']['parameterRoles']!=roles or a['rule']['comparison']!=comparison:raise ValueError('ASSERTION_COMPARISON_MISMATCH')
            target=binding['merged']['compilerTarget'];descriptor=target['elementKey'].split('#',1)[1][len(target['name']):]
            expected_rule={'ruleId':'junit-p0-v1:'+library['version']+':'+target['elementKey'],'ruleVersion':'junit-p0-v1',
                           'parameterRoles':roles,'comparison':comparison,'descriptor':descriptor}
            if target['owner']=='org.junit.jupiter.api.Assertions':expected_rule.update(ruleId='jupiter-basic-v1:'+library['version']+':'+target['elementKey'],ruleVersion='jupiter-basic-v1')
            if a['rule']!=expected_rule:raise ValueError('ASSERTION_RULE_PROVENANCE_MISMATCH')
            if a['status']!='STATIC_BOUND' or a['executionStatus']!='NOT_EXECUTED':raise ValueError('ASSERTION_STATUS_OVERCLAIM')
            observation='NONE'
            if comparison['kind']=='OBJECT_EQUALS' and by_node[nodes[roles['expected']]]['kind']=='ClassExpr':
                actual_expr=by_node[nodes[roles['actual']]]
                if any(b.get('merged',{}).get('trusted') and (b['merged'].get('compilerTarget') or {}).get('owner')=='java.lang.Object' and (b['merged'].get('compilerTarget') or {}).get('name')=='getClass' and (b['merged'].get('compilerTarget') or {}).get('erasedParameters')==[] for b in actual_expr['bindings'] if b.get('merged')):observation='EXACT_RUNTIME_CLASS'
            if a['observation']!=observation:raise ValueError('ASSERTION_OBSERVATION_MISMATCH')
        preview=['# D2 assertion preview','','Static bound calls; Java tests were not executed. No input/value propagation.','']
        for test in discovery['tests']:
            preview.extend(['## '+test['className']+'#'+test['name'],''])
            for a in sorted((a for a in facts['assertions'] if a['testId']==test['testId']),key=lambda a:a['anchor']['span']['start']):
                preview.append('- `'+a['source']+'` — '+a['comparison']['kind']+('; '+a['observation'] if a['observation']!='NONE' else ''))
            preview.append('')
        if (root/'assertions.preview.md').read_text(encoding='utf-8')!='\n'.join(preview)+'\n':raise ValueError('ASSERTION_PREVIEW_MISMATCH')
        if golden:
            gold=core.read(golden)
            for path,sha in gold['sourceHashes'].items():
                if view.manifest['sourceHashes'].get(path)!=sha:raise ValueError('GOLDEN_SOURCE_MISMATCH')
            actual_tests={(t['className'],t['name']) for t in tests.values()}
            gold_tests={(t['className'],t['name']) for t in gold['tests']}
            if actual_tests!=gold_tests:raise ValueError('GOLDEN_TEST_DISCOVERY_MISMATCH')
            for item in gold['tests']:
                test=next(t for t in tests.values() if t['className']==item['className'] and t['name']==item['name'])
                observed=sorted([a for a in facts['assertions'] if a['testId']==test['testId']],key=lambda a:a['anchor']['span']['start'])
                rows=[{'source':a['source'],'signature':a['binding']['merged']['compilerTarget']['declaredSignature'],
                       'roles':{k:v['source'] for k,v in a['roles'].items()},'comparison':a['comparison']['kind'],'observation':a['observation']} for a in observed]
                if rows!=item['assertions']:raise ValueError('GOLDEN_ASSERTION_RELATION_MISMATCH: '+item['name'])
        if hashfile(view.root/'index/semantic.db')!=view.databaseHash:raise ValueError('D2_INPUT_CHANGED_DURING_VERIFICATION')
        return {'status':'PASS' if golden else 'PASS_STRUCTURAL_ONLY','tests':len(tests),'assertions':len(actual),
                'assertionOccurrenceCoverage':'COMPLETE_WITHIN_REPORTED_TEST_DECLARATIONS',
                'testDiscoveryCoverage':'INDEPENDENT_GOLDEN_MATCH' if golden else 'NOT_ESTABLISHED_WITHOUT_GOLDEN',
                'inputUnchanged':True,'executionStatus':'NOT_EXECUTED'}
