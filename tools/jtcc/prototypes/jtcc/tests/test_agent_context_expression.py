"""D1 relation oracles: no JUnit interpretation or test behavior contracts."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import jtcc as core
import jtcc_v03 as native
from semantic_index import SemanticIndex
from agent_context.expression_facts import read_expressions,export_expressions,validate_relations,hashfile


class ExpressionFacts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory(prefix='jtcc-d1-');cls.root=Path(cls.temp.name)
        project=cls.root/'project';source=project/'src/test/java/evidence/ExpressionProbe.java'
        source.parent.mkdir(parents=True)
        shutil.copyfile(Path(__file__).parent/'fixtures/ExpressionProbe.java',source)
        (source.parent/'Empty.java').write_text('package evidence; class Empty {}',encoding='utf-8')
        cls.index=cls.root/'analysis';native.analyze(project,cls.index,release=17)
        cls.db_before=hashfile(cls.index/'index/semantic.db')
        cls.data=read_expressions(cls.index)
        db=SemanticIndex(cls.index,read_only=True)
        try:cls.names={r['id']:json.loads(r['payload']).get('name') for r in db.db.execute('SELECT id,payload FROM symbols WHERE external=0')}
        finally:db.close()

    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()

    def expr(self,source,method=None):
        matches=[e for e in self.data['expressions'].values() if e['source']==source and (method is None or self.names.get(e['memberId'])==method)]
        self.assertEqual(1,len(matches),(source,method));return matches[0]

    def linked(self,expr,key,index=None):
        target=expr['links'][key]
        if index is not None:target=target[index]
        return next(e for e in self.data['expressions'].values() if e['nodeId']==target)

    def event(self,expr):
        return next(e for e in self.data['events'].values() if e['exprId']==expr['exprId'])

    def test_schema_and_input_database_are_unchanged(self):
        core.validate(self.data,'expression-evidence.schema.json');self.assertEqual(self.db_before,hashfile(self.index/'index/semantic.db'))

    def test_argument_direction_and_explicit_receiver_are_structural(self):
        call=self.expr('p.accept(mark(5), mark(6))','straight')
        self.assertEqual('p',self.linked(call,'receiverId')['source'])
        self.assertEqual(['mark(5)','mark(6)'],[self.linked(call,'argumentIds',i)['source'] for i in range(2)])

    def test_nested_arguments_are_evaluated_before_outer_call_in_java_order(self):
        sources=['mark(5)','mark(6)','p.accept(mark(5), mark(6))']
        events=[self.event(self.expr(s,'straight')) for s in sources]
        self.assertEqual(1,len({e['regionId'] for e in events}))
        self.assertEqual(sorted(e['orderWithinRegion'] for e in events),[e['orderWithinRegion'] for e in events])
        self.assertEqual(events[1]['eventId'],events[2]['predecessors'][0])

    def test_initializer_constructor_and_result_identity(self):
        declaration=self.expr('p = new ExpressionProbe(mark(1), mark(2))','straight')
        constructor=self.linked(declaration,'initializerId');event=self.event(constructor)
        self.assertEqual('ObjectCreationExpr',constructor['kind']);self.assertIsNotNone(event['resultId'])
        self.assertLess(self.event(self.expr('mark(2)','straight'))['orderWithinRegion'],event['orderWithinRegion'])
        self.assertLess(event['orderWithinRegion'],self.event(declaration)['orderWithinRegion'])

    def test_repeated_calls_and_results_do_not_merge(self):
        calls=[e for e in self.data['expressions'].values() if e['source']=='mark(7)' and self.names.get(e['memberId'])=='straight']
        self.assertEqual(2,len(calls));events=[self.event(e) for e in calls]
        self.assertEqual(2,len({e['eventId'] for e in events}));self.assertEqual(2,len({e['resultId'] for e in events}))

    def test_assignment_links_to_the_correct_local_declaration(self):
        assignment=self.expr('x = mark(4)','straight');target=self.linked(assignment,'assignmentTargetId')
        declaration=self.expr('x = mark(3)','straight')
        self.assertEqual(declaration['nodeId'],target['links']['declarationId'])
        self.assertEqual('mark(4)',self.linked(assignment,'valueId')['source'])

    def test_same_spelling_in_other_members_has_distinct_identity(self):
        a=self.expr('value = 1','names');b=self.expr('value = 2','otherNames')
        self.assertNotEqual(a['nodeId'],b['nodeId'])
        assignment=self.expr('this.value = value','names')
        self.assertEqual(a['nodeId'],self.linked(assignment,'valueId')['links']['declarationId'])
        self.assertEqual('FieldAccessExpr',self.linked(assignment,'assignmentTargetId')['kind'])

    def test_branch_loop_short_circuit_ternary_and_compound_are_not_linearized(self):
        for method in ['branch','loop','shortCircuit','ternary','compound']:
            events=[e for e in self.data['events'].values() if self.names.get(e['memberId'])==method]
            self.assertTrue(events,method)
            for e in events:
                self.assertIsNone(e['orderWithinRegion'],method);self.assertEqual([],e['predecessors'])
                self.assertEqual('PARTIAL',self.data['regions'][e['regionId']]['status'])

    def test_lambda_body_is_deferred_and_isolated_from_creation(self):
        inner=self.event(self.expr('mark(8)','deferred'))
        creation=self.event(self.expr('() -> mark(8)','deferred'))
        self.assertEqual('DEFERRED',inner['executionMode']);self.assertNotEqual(inner['regionId'],creation['regionId'])
        region=self.data['regions'][inner['regionId']]
        self.assertEqual(creation['regionId'],region['parentRegionId'])
        self.assertNotIn(inner['eventId'],creation['predecessors'])

    def test_method_reference_evaluates_bound_receiver_but_does_not_invoke_target(self):
        ref=self.expr('make()::acceptOne','boundReference');event=self.event(ref)
        receiver=self.event(self.linked(ref,'receiverId'))
        self.assertEqual('METHOD_REFERENCE_CREATION',event['eventKind']);self.assertEqual('DEFERRED',ref['targetExecution'])
        self.assertEqual(receiver['eventId'],event['predecessors'][0])
        self.assertEqual(0,len([e for e in self.data['expressions'].values() if e['source']=='acceptOne()']))

    def test_anonymous_member_is_not_executed_in_constructor_sequence(self):
        body=self.event(self.expr('mark(99)','run'));outer=self.event(self.expr('mark(0)','anonymous'))
        self.assertNotEqual(body['regionId'],outer['regionId']);self.assertNotEqual(body['memberId'],outer['memberId'])

    def test_lvalue_receiver_and_index_calls_precede_rhs_and_write(self):
        assignment=self.expr('items[mark(0)].value = mark(1)','arrayWrite')
        events=[self.event(self.expr(s,'arrayWrite')) for s in ['mark(0)','mark(1)']]+[self.event(assignment)]
        self.assertEqual(sorted(e['orderWithinRegion'] for e in events),[e['orderWithinRegion'] for e in events])
        self.assertEqual('FieldAccessExpr',self.linked(assignment,'assignmentTargetId')['kind'])

    def test_literals_preserve_values_and_numeric_tokens(self):
        self.assertEqual('甲😀',self.expr('"甲😀"','literals')['literalValue'])
        self.assertEqual('\n',self.expr("'\\n'",'literals')['literalValue'])
        self.assertEqual(('0x7fffL','JAVA_TOKEN'),tuple(self.expr('0x7fffL','literals')[k] for k in ['literalValue','literalRepresentation']))
        self.assertIsNone(self.expr('null','literals')['literalValue'])
        expr=self.expr('"甲😀"','literals');span=expr['anchor']['span'];self.assertEqual(5,span['end']-span['start'])

    def test_untrusted_or_missing_compiler_evidence_is_not_promoted(self):
        call=self.expr('p.accept(mark(5), mark(6))','straight')
        self.assertTrue(call['bindings']);self.assertIsNone(call['bindings'][0]['merged'])
        self.assertNotIn('CONFIRMED',json.dumps(call['bindings']))

    def test_compiler_confirmed_type_qualifier_has_no_receiver_evaluation(self):
        from compiler_evidence import analyze_snapshot
        compiler=self.root/'compiler-qualifiers';analyze_snapshot(self.index,compiler)
        data=read_expressions(compiler)
        arrays=[e for e in data['expressions'].values() if e['kind']=='NameExpr' and e['source']=='Arrays']
        self.assertEqual(1,len(arrays));qualifier=arrays[0]
        self.assertEqual('TYPE_QUALIFIER_NO_EVALUATION',qualifier['evaluationClassification'])
        self.assertNotIn(qualifier['exprId'],{e['exprId'] for e in data['events'].values()})
        self.assertEqual(self.db_before,hashfile(self.index/'index/semantic.db'))

    def test_empty_class_and_old_index_version_are_distinguished(self):
        file=next(v for v in self.data['files'].values() if v['path'].endswith('/Empty.java'))
        self.assertEqual('parsed',file['parseStatus'])
        changed=self.root/'old-version';shutil.copytree(self.index,changed)
        db=SemanticIndex(changed)
        try:
            for row in db.db.execute('SELECT id,payload FROM files').fetchall():
                payload=json.loads(row['payload']);payload.pop('expressionFactsVersion',None)
                db.db.execute('UPDATE files SET payload=? WHERE id=?',(json.dumps(payload),row['id']))
            db.db.commit()
        finally:db.close()
        with self.assertRaisesRegex(ValueError,'EXPRESSION_FACTS_MISSING'):read_expressions(changed)

    def test_deterministic_export_and_no_overwrite(self):
        for name in ['first','second']:export_expressions(self.index,self.root/name)
        for name in ['expression-facts.json','report.json','manifest.json']:
            self.assertEqual((self.root/'first'/name).read_bytes(),(self.root/'second'/name).read_bytes())
        with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):export_expressions(self.index,self.root/'first')
        with self.assertRaisesRegex(ValueError,'OUTPUT_NOT_DISJOINT'):export_expressions(self.index,self.index/'nested')

    def test_unknown_file_and_tampered_source_are_rejected(self):
        with self.assertRaisesRegex(ValueError,'UNKNOWN_SOURCE_FILE'):read_expressions(self.index,['../escape.java'])
        changed=self.root/'tampered';shutil.copytree(self.index,changed)
        next((changed/'source').rglob('*.java')).write_bytes(b'class Changed {}')
        with self.assertRaisesRegex(ValueError,'SOURCE_HASH_MISMATCH'):read_expressions(changed)

    def test_cross_region_predecessor_is_rejected(self):
        changed=copy.deepcopy(self.data)
        a=next(e for e in changed['events'].values() if e['executionMode']=='DEFERRED')
        b=next(e for e in changed['events'].values() if e['regionId']!=a['regionId'])
        a['predecessors']=[b['eventId']]
        with self.assertRaisesRegex(ValueError,'INVALID_EVENT_PREDECESSOR'):validate_relations(changed)

    def test_fake_order_in_unsupported_region_is_rejected(self):
        changed=copy.deepcopy(self.data)
        event=next(e for e in changed['events'].values() if changed['regions'][e['regionId']]['status']=='PARTIAL')
        event['orderWithinRegion']=0
        with self.assertRaisesRegex(ValueError,'UNSUPPORTED_REGION_HAS_LINEAR_ORDER'):validate_relations(changed)

    def test_deleting_a_nonfirst_required_predecessor_is_rejected(self):
        changed=copy.deepcopy(self.data)
        event=next(e for e in changed['events'].values() if e['predecessors'])
        event['predecessors']=[]
        with self.assertRaisesRegex(ValueError,'INVALID_EVENT_PREDECESSOR'):validate_relations(changed)

    def test_raw_missing_predecessor_is_not_repaired_silently(self):
        changed=self.root/'raw-missing-predecessor';shutil.copytree(self.index,changed)
        db=SemanticIndex(changed)
        try:
            for row in db.db.execute('SELECT id,payload FROM nodes').fetchall():
                value=json.loads(row['payload'])
                if value.get('evaluation',{}).get('predecessors'):
                    value['evaluation']['predecessors']=[]
                    db.db.execute('UPDATE nodes SET payload=? WHERE id=?',(json.dumps(value),row['id']));db.db.commit();break
        finally:db.close()
        with self.assertRaisesRegex(ValueError,'INVALID_EVENT_PREDECESSOR'):read_expressions(changed)

    def test_event_member_mismatch_is_rejected(self):
        changed=copy.deepcopy(self.data);next(iter(changed['events'].values()))['memberId']='wrong-member'
        with self.assertRaisesRegex(ValueError,'EVENT_MEMBER_MISMATCH'):validate_relations(changed)

    def test_region_parent_cycle_is_rejected(self):
        changed=copy.deepcopy(self.data);region=next(iter(changed['regions'].values()));region['parentRegionId']=region['regionId']
        with self.assertRaisesRegex(ValueError,'REGION_PARENT_CYCLE'):validate_relations(changed)

    def test_anonymous_creation_belongs_to_outer_executable_member(self):
        created=next(e for e in self.data['expressions'].values() if e['kind']=='ObjectCreationExpr' and e.get('anonymousBody'))
        self.assertEqual('anonymous',self.names[created['memberId']])
        self.assertEqual(created['memberId'],self.data['regions'][self.event(created)['regionId']]['memberId'])


if __name__=='__main__':unittest.main()
