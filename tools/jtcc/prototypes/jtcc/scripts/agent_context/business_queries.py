"""Read-only statement roles, bound identities and source members for D5."""
import json
from semantic_index import uid
import jtcc as core


class BusinessQueries:
    def __init__(self,view):
        self.view=view
        paths=[f['path'] for f in view.files.values() if f['path'].endswith('.java') and f['path'].startswith('src/main/')]
        self.query=view.prepare_expressions(paths)
        self.nodes={};self.local={};self.children={}
        for row in view.db.execute('SELECT * FROM nodes'):
            if row['id'] not in self.query.data['nodes']:continue
            node={**dict(row),'data':json.loads(row['payload'])};self.nodes[row['id']]=node
            self.local[(row['file_id'],node['data']['nodeId'])]=row['id']
        for node in self.nodes.values():
            p=node['data'];children=[self.local[(node['file_id'],i)] for i in p.get('children',[])]
            if any(self.nodes[i]['parent_id']!=node['id'] for i in children):raise ValueError('BUSINESS_PARENT_ROLE_MISMATCH')
            self.children[node['id']]=children
        self.members={k:s for k,s in view.symbols.items() if s['kind'] in {'method','constructor'} and s['node_id'] in self.nodes}

    def role(self,node,key):
        raw=self.nodes[node];value=raw['data'].get(key)
        result=self.local.get((raw['file_id'],value)) if value is not None else None
        if value is not None and result not in self.children[node]:raise ValueError('BUSINESS_STATEMENT_ROLE_INVALID')
        return result

    def body(self,symbol):
        s=self.members[symbol];children=self.children[s['node_id']]
        blocks=[n for n in children if self.nodes[n]['kind']=='BlockStmt']
        if len(blocks)!=1:raise ValueError('BUSINESS_BODY_UNAVAILABLE')
        return blocks[0]

    def binding(self,node):
        e=self.query.expression_by_node(node)
        b=self.query.binding(e['exprId']) if e else None
        if not b:raise ValueError('BUSINESS_BINDING_UNCONFIRMED')
        target=b['merged'].get('compilerTarget')
        if not target:raise ValueError('BUSINESS_TARGET_UNAVAILABLE')
        return {'referenceId':b['referenceId'],'target':target,'sourceSymbolId':b['targetSymbolId'] if b['targetSymbolId'] in self.view.symbols else None}

    def anchor(self,node):return self.query.data['nodes'][node]['anchor']

    def source_member(self,target,environment):
        origin=target.get('origin',{});declaration=origin.get('declaration',{});caller=self.view.environments.get(environment,{})
        if origin.get('kind')!='SOURCE' or not declaration:return None
        exact=[]
        for k,s in self.members.items():
            file=self.view.files[s['file_id']];d=s['detail'];env=self.view.environments[s['environment_id']]
            visible=any(file['path'].startswith(root.rstrip('/')+'/') for root in caller.get('sourceRoots',[]))
            compatible=all(caller.get(key)==env.get(key) for key in ['moduleId','javaRelease','platformApiHash','classpath'])
            if visible and compatible and file['path']==declaration.get('file') and file['source_hash']==declaration.get('sourceHash') and d['start']==declaration.get('start') and d['end']==declaration.get('end') and s['declaration_owner']==target.get('owner'):
                exact.append(k)
        if len(exact)==1:return exact[0]
        links=getattr(self,'sourceLinks',None)
        if links:
            match=links['matches'].get(core.digest([target,environment]))
            proofs=[p for p in links['proofs'].values() if p['callerEnvironmentId']==environment and p['declarationElementKey']==target.get('elementKey') and p['permitsConditionalDeclarationReference'] and not p['permitsRuntimeEquivalence']]
            if match and match['status']=='EXACT' and match['symbolId'] in self.members and len(proofs)==1:return match['symbolId']
        return None

    def fingerprint(self,symbol):
        s=self.members[symbol];body=self.body(symbol);a=self.anchor(body)
        text=self.query.source_for_node(body)
        return {'environmentId':s['environment_id'],'methodSymbol':symbol,'signature':s['declared_signature'],
                'bodyHash':core.digest(text),'sourceAnchor':a,'compilerEvidenceRevision':self.query.data['compilerEvidenceRevision'],'rulesVersion':'bounded-business-v1'}
