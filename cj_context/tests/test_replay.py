"""Replay real SDK dump/index without installing the compiler; synthetic guard negatives."""
import copy,json,subprocess,sys
from pathlib import Path
from cj_context import tool as t
from cj_context.tests import test_context as integration

class ReplayTests(integration.ContextTests):
    __unittest_skip__=False
    REPLAY=True

    def test_explicit_empty_mapping_is_rejected(self):
        with self.assertRaisesRegex(ValueError,'INVALID_EXPLICIT_MAPPING'):
            t.context(self.index,Path(self.case.name)/'empty','fixture-task',self.entry,{})

    def test_missing_skeleton_after_rehash_rejected(self):
        (self.bundle/'primary/skeleton.md').unlink()
        manifest=t.load(self.bundle/'material-manifest.json');manifest.pop('primary/skeleton.md');t.save(self.bundle/'material-manifest.json',manifest)
        with self.assertRaises((ValueError,FileNotFoundError)):t.verify(self.bundle,self.project,self.root/'expected.json')

    def test_false_binding_and_missing_queries_after_rehash_rejected(self):
        (self.bundle/'primary/fragment.md').write_bytes((integration.ENTRY+'\n'+integration.HELPER+'\nAll candidates are compiler confirmed.').encode())
        self.rehash()
        with self.assertRaisesRegex(ValueError,'PRIMARY_PRESENTATION_MISMATCH'):t.verify(self.bundle,self.project,self.root/'expected.json')

    def test_fallback_verification_with_independent_full_file(self):
        dest=Path(self.case.name)/'fallback';t.context(self.index,dest,'field',self.title)
        e={'task':'field','entry':self.title,'required':[self.title],'ranges':{},'mode':'standalone','snapshot':self.doc['snapshot'],'fallbacks':{self.title:t.sha(integration.MAIN.encode())}}
        p=Path(self.case.name)/'fallback.json';t.save(p,e)
        self.assertEqual(t.verify(dest,self.project,p)['status'],'WITH_GAPS')

    def test_final_cli_byte_limit_includes_indentation_and_newline(self):
        args=[sys.executable,'-m','cj_context','read','--bundle',str(self.bundle),'--task','fixture-task']
        p=subprocess.run(args,capture_output=True);self.assertEqual(p.returncode,0);size=len(p.stdout)
        for limit,code in [(size,0),(size-1,2)]:
            q=subprocess.run(args+['--max-bytes',str(limit)],capture_output=True)
            self.assertEqual(q.returncode,code)
            if code==0:self.assertEqual(len(q.stdout),limit)
        self.assertNotIn('unresolvedReferences',json.loads(p.stdout)['content']['context'])

    def java_fixture(self):
        root=Path(self.case.name)/'java';(root/'lookup/source').mkdir(parents=True)
        test=b'{B.f();}';biz=b'class B { static int f(){return 1;} }'
        (root/'lookup/source/Test.java').write_bytes(test);(root/'lookup/source/B.java').write_bytes(biz)
        target={'kind':'METHOD','elementKey':'B#f()I','origin':{'kind':'SOURCE','declaration':{'file':'B.java','sourceHash':t.sha(biz)}}}
        binding={'trusted':True,'kind':'method','role':'METHOD_CALL','sourceSymbolId':'O','byteSpan':{'start':1,'end':6},'target':target,'bindingEvidence':{'compilerStatus':'COMPILER_BOUND','compilerTarget':target}}
        t.save(root/'facts.json',{'bindings':{'B1':binding}})
        resource={'path':'facts.json','fileHash':t.sha((root/'facts.json').read_bytes())}
        fragment={'fragmentId':'fixture-task','ownerSymbolId':'O','byteSpan':{'start':0,'end':len(test)},'sourcePath':'Test.java','sourceHash':t.sha(test)}
        t.save(root/'context-index.json',{'snapshot':'J','fragments':[fragment],'resources':{'contract:fixture-task':resource}})
        mapping={'javaTask':'fixture-task','javaSnapshot':'J','javaBindingId':'B1','javaElementKey':'B#f()I','cangjieSnapshot':self.doc['snapshot'],'cangjieMember':self.entry,'confirmation':'MANUAL_REVIEWED','parameterAdaptation':'Java f has zero arguments; target fixture entry is review-only, not an equivalence claim.'}
        return root,mapping,binding

    def test_java_call_positive_and_field_reference_type_negatives(self):
        root,m,b=self.java_fixture();self.assertIn('TRUSTED_JAVA_CALL',t.validate_mapping(m,root,'fixture-task')['validation'])
        for kind,role,target in [('field','FIELD_ACCESS','FIELD'),('type','TYPE_REFERENCE','CLASS'),('method','METHOD_REFERENCE','METHOD')]:
            bad=copy.deepcopy(b);bad.update(kind=kind,role=role);bad['target']['kind']=target
            t.save(root/'facts.json',{'bindings':{'B1':bad}});idx=t.load(root/'context-index.json');idx['resources']['contract:fixture-task']['fileHash']=t.sha((root/'facts.json').read_bytes());t.save(root/'context-index.json',idx)
            with self.assertRaisesRegex(ValueError,'JAVA_CALL_KIND'):t.validate_mapping(m,root,'fixture-task')

    def test_mapped_proof_or_mapping_cannot_be_removed(self):
        root,m,b=self.java_fixture();dest=Path(self.case.name)/'mapped';t.context(self.index,dest,'fixture-task',self.entry,m,root)
        e=copy.deepcopy(self.expected);e.update(mode='mapped',mapping=m,javaSnapshot='J',mappingEvidenceHash=t.sha((dest/'lookup/business-mapping-evidence.json').read_bytes()))
        p=Path(self.case.name)/'mapped-expected.json';t.save(p,e)
        self.assertEqual(t.verify(dest,self.project,p)['status'],'PASS_BOUNDED_STATIC')
        (dest/'lookup/business-mapping-evidence.json').unlink()
        with self.assertRaises((ValueError,FileNotFoundError)):t.verify(dest,self.project,p)
        ctx=t.load(dest/'context-index.json');ctx.update(mode='standalone',mapping=None);t.save(dest/'context-index.json',ctx)
        with self.assertRaisesRegex(ValueError,'EXPECTED_MODE_MISMATCH'):t.verify(dest,self.project,p)

    def test_missing_or_empty_adaptation_rejected(self):
        root,m,b=self.java_fixture()
        for value in ('',None):
            m['parameterAdaptation']=value
            with self.assertRaisesRegex(ValueError,'PARAMETER_ADAPTATION_REQUIRED'):t.validate_mapping(m,root,'fixture-task')

    def test_missing_compiler_target_evidence_rejected(self):
        root,m,b=self.java_fixture();b['bindingEvidence'].pop('compilerTarget')
        t.save(root/'facts.json',{'bindings':{'B1':b}});idx=t.load(root/'context-index.json');idx['resources']['contract:fixture-task']['fileHash']=t.sha((root/'facts.json').read_bytes());t.save(root/'context-index.json',idx)
        with self.assertRaisesRegex(ValueError,'JAVA_CALL_KIND'):t.validate_mapping(m,root,'fixture-task')

    def test_real_dump_decoding_without_sdk(self):
        root=Path(__file__).parent/'fixtures/index'
        for rel,literal in [('src/entry.cj',integration.ENTRY),('src/helper.cj',integration.HELPER)]:
            raw=(root/'source'/rel).read_bytes();dump=(root/('raw-'+t.sha(rel.encode())[:16]+'.ast')).read_bytes().decode().replace('\r\n','\n')
            members,gaps,program=t.parse(raw,dump,rel)
            self.assertEqual(program.kind,'Program')
            wanted=next(m for m in members if m['id']==(self.entry if rel.endswith('entry.cj') else self.helper))
            self.assertEqual(raw[wanted['span']['start']:wanted['span']['end']].decode(),literal)

    def test_real_generic_dump_replay(self):
        root=Path(__file__).parent/'fixtures';raw=(root/'generic-diffutils.cj').read_bytes();dump=(root/'generic-diffutils.ast').read_bytes().decode().replace('\r\n','\n')
        members,gaps,program=t.parse(raw,dump,'src/diffutils.cj')
        m=next(m for m in members if m['id']=='M92a17526d64e719b963d823d')
        self.assertEqual(m['signature'],'diff(ArrayList<T>,ArrayList<T>)')
        self.assertIn('Equal<T> & ToString',m['originalHeader'])
        self.assertEqual(m['span'],{'start':708,'end':899})
