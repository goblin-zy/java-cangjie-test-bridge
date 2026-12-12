"""Conservative D3 prefixes and whole-member retention, without semantic pruning."""


def build_slices(query,discovery,assertion_facts,origins):
    test_records={t['testId']:t for t in origins['tests']};slices=[];merged=[]
    for test in discovery['tests']:
        all_events=[e for e in query.data['events'].values() if e['memberId']==test['symbolId']]
        all_ids=sorted(e['eventId'] for e in all_events)
        record=test_records[test['testId']]
        for link in record['assertions']:
            event=query.data['events'][link['eventId']];region=query.data['regions'][event['regionId']]
            linear=region['kind']=='DIRECT' and region['status']=='STRUCTURED'
            retained=[e['eventId'] for e in query.events_in_region(region['regionId']) if e['orderWithinRegion']<=event['orderWithinRegion']] if linear else all_ids
            pending=list(link['roles'].values());seen=set()
            while pending:
                v=pending.pop()
                if v is None or v in seen:continue
                seen.add(v);pending.extend(origins['values'][v]['dependencies'])
            slices.append({'assertionId':link['assertionId'],'testId':test['testId'],'regionId':event['regionId'],
                           'rootValueIds':link['roles'],'valueIds':sorted(seen),'eventIds':retained,
                           'policy':'REGION_PREFIX_NO_PRUNING' if linear else 'WHOLE_MEMBER_NO_GLOBAL_ORDER',
                           'barrierEventIds':[b['eventId'] for b in record['barriers'] if b['eventId'] in retained]})
        merged.append({'testId':test['testId'],'eventIds':all_ids,'policy':'WHOLE_MEMBER_RETAINED_INCLUDING_TRAILING_EFFECTS',
                       'fixtureSymbolIds':[f['symbolId'] for f in test.get('fixtures',[])],
                       'barrierEventIds':[b['eventId'] for b in record['barriers']]})
    return {'schemaVersion':'jtcc-semantic-slices-v1','sourceSnapshotId':query.data['sourceSnapshotId'],'assertions':slices,'tests':merged,
            'scope':'CONSERVATIVE_STATIC_SLICES_NOT_RUNTIME_CAUSAL_PROOF'}
