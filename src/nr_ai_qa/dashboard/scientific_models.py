"""Evidence joins used by the offline scientific dashboard; never infer a missing link."""
import re


def scoped_cases(record, scope, source_sha256):
    cases=record.get('cases', [])
    if scope == 'Historical Research':
        return [x for x in cases + record.get('historical_cases', [])
                if x.get('source_sha256') != source_sha256]
    if scope not in {'Current Qualified','Current Observed'}:
        raise ValueError('Unknown evidence scope')
    cases=[x for x in cases if x.get('source_sha256') == source_sha256]
    if scope == 'Current Qualified':
        cases=[x for x in cases if x.get('evidence_status') == 'QUALIFIED_RECORD']
    return cases


def requirement_links(record):
    by_evidence={}
    for case in record.get('cases', []):
        by_evidence.setdefault(case.get('evidence_id'), []).append(case)
    links=[]
    for obligation in record.get('obligations', []):
        rid=obligation.get('requirement_id')
        for evidence_id in obligation.get('evidence_ids') or []:
            for case in by_evidence.get(evidence_id, []):
                if rid and rid in case.get('requirement_ids', []):
                    links.append({'requirement_id':rid,'obligation_id':obligation['obligation_id'],
                        'category':obligation.get('category'),'case_id':case['case_id'],
                        'test_family':case.get('test_family','DATA_NOT_AVAILABLE'),
                        'run_id':case.get('run_id'),'status':case.get('status'),
                        'evidence_id':evidence_id,'evidence_status':case.get('evidence_status')})
    return links


def ai_parameter_diff(before, after, plan_sha256):
    if (not isinstance(before, dict) or not isinstance(after, dict) or
            not isinstance(plan_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}',plan_sha256)):
        return {'status':'UNLINKED_EVIDENCE','changes':{}}
    keys=sorted(set(before)&set(after))
    changes={k:{'before':before[k], 'after':after[k]} for k in keys if before[k]!=after[k]}
    return {'status':'PARAMETER_COMPARISON' if changes else 'NO_PARAMETER_CHANGE','changes':changes}


def predicate_combination_rows(obligations, category, axes):
    rows=[]
    for obligation in obligations:
        values=(obligation.get('predicate') or {}).get('values')
        if obligation.get('category')!=category or not isinstance(values,dict) or set(values)!=set(axes):
            continue
        evidence=obligation.get('evidence_ids') or []
        rows.append({**{k:str(values[k]) for k in axes},'obligation_id':obligation['obligation_id'],
                     'evidence_ids':evidence,'status':'EVIDENCE_QUALIFIED' if evidence else 'NOT_QUALIFIED'})
    return rows


def coverage_counts(obligations):
    totals={}
    for item in obligations:
        if item.get('status') in {'PENDING_SPEC_REVIEW','OUT_OF_SCOPE'}:
            continue
        group=totals.setdefault(item['category'],{'target':0,'qualified':0})
        group['target']+=1
        group['qualified']+=bool(item.get('evidence_ids'))
    return totals


def gate_status(gates,key):
    value=gates.get(key,'NOT_ASSESSED')
    return value if value in {'PASS','WARN','FAIL','BLOCKED','NOT_ASSESSED','NO_BASELINE',
                              'INCONCLUSIVE','INCOMPARABLE','COMPARABLE_PASS','SCENARIO_VALIDATED'} else 'BLOCKED'
