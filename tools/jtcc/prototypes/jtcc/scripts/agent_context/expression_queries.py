"""Indexed, read-only D3 queries over the existing expression ABI."""
class ExpressionQueries:
    def __init__(self,view,data):
        self.view=view;self.data=data
        self.by_id=data['expressions'];self.by_node={e['nodeId']:e for e in self.by_id.values()}
        self.by_expr_event={e['exprId']:e for e in data['events'].values()}
        self.by_result={e['resultId']:e for e in data['events'].values() if e['resultId']}
        self.region_events={r:[] for r in data['regions']}
        for e in data['events'].values():self.region_events[e['regionId']].append(e)
        for events in self.region_events.values():events.sort(key=lambda e:(e['orderWithinRegion'] if e['orderWithinRegion'] is not None else e['anchor']['span']['start'],e['eventId']))
        self.source_views={}

    def expression(self,expr_id):return self.by_id[expr_id]
    def expression_by_node(self,node_id):return self.by_node.get(node_id)
    def event_for_expression(self,expr_id):return self.by_expr_event.get(expr_id)
    def events_in_region(self,region_id):return self.region_events[region_id]
    def declaration(self,symbol_id):return self.view.symbols.get(symbol_id)
    def source_anchor(self,expr_id):return self.expression(expr_id)['anchor']

    def binding(self,expr_id):
        bound=[b for b in self.expression(expr_id)['bindings'] if b.get('merged') and b['merged'].get('trusted')]
        return bound[0] if len(bound)==1 else None

    def expression_type(self,expr_id):
        e=self.expression(expr_id);b=self.binding(expr_id)
        if b and b['merged'].get('inferredType'):
            return {'status':'COMPILER_BOUND','type':b['merged']['inferredType'],'referenceId':b['referenceId']}
        if e.get('literalTypeHint'):return {'status':'SYNTAX_HINT','type':e['literalTypeHint'],'referenceId':None}
        return {'status':'UNKNOWN','type':None,'referenceId':None}

    def source_for_node(self,node_id):
        node=self.data['nodes'][node_id];anchor=node['anchor'];fid=anchor['fileId']
        if fid not in self.source_views:self.source_views[fid]=self.view.material.source(self.view.files[fid])[0]
        span=anchor['span']
        return self.source_views[fid].slice_text(span['start'],span['end']) if span['start'] is not None else None

    def is_local(self,node_id):
        node=self.data['nodes'].get(node_id)
        if not node:return False
        if node['kind']=='Parameter':return True
        parent=self.data['nodes'].get(node['parentId'],{})
        return node['kind']=='VariableDeclarator' and parent.get('kind')=='VariableDeclarationExpr'

    def platform_target(self,expr_id):
        b=self.binding(expr_id)
        if not b:return None
        t=b['merged'].get('compilerTarget') or {};o=t.get('origin',{});env=self.view.environments[self.expression(expr_id)['anchor']['environmentId']]
        return t if o.get('kind')=='PLATFORM' and o.get('release')==env['javaRelease'] and o.get('platformApiHash')==env.get('platformApiHash') else None
