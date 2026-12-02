from nr_ai_qa.dashboard.scientific_models import scoped_cases, requirement_links, ai_parameter_diff


def test_scope_does_not_upgrade_old_or_unqualified_cases():
    current='a'*64
    record={'cases':[
        {'case_id':'qualified','source_sha256':current,'evidence_status':'QUALIFIED_RECORD'},
        {'case_id':'unqualified','source_sha256':current,'evidence_status':'NOT_EVALUATED_FOR_PYTEST'},
        {'case_id':'old','source_sha256':'b'*64,'evidence_status':'QUALIFIED_RECORD'}]}
    assert [x['case_id'] for x in scoped_cases(record,'Current Qualified',current)] == ['qualified']
    assert [x['case_id'] for x in scoped_cases(record,'Current Observed',current)] == ['qualified','unqualified']
    assert [x['case_id'] for x in scoped_cases(record,'Historical Research',current)] == ['old']


def test_requirement_join_requires_evidence_id_and_requirement_binding():
    record={'obligations':[{'obligation_id':'O','requirement_id':'R','evidence_ids':['E']}],
            'cases':[{'case_id':'C','evidence_id':'E','requirement_ids':['R'],'test_family':'golden'},
                     {'case_id':'forged','evidence_id':'E','requirement_ids':['other'],'test_family':'golden'}]}
    links=requirement_links(record)
    assert [(x['requirement_id'],x['case_id']) for x in links] == [('R','C')]
    assert requirement_links({'obligations':record['obligations'],'cases':[record['cases'][1]]}) == []


def test_ai_diff_needs_both_inputs_and_recorded_plan_binding():
    assert ai_parameter_diff({'rv':0},{'rv':1},None) == {'status':'UNLINKED_EVIDENCE','changes':{}}
    assert ai_parameter_diff({'rv':0},{'rv':1},'f'*64) == {'status':'PARAMETER_COMPARISON','changes':{'rv':{'before':0,'after':1}}}
    assert ai_parameter_diff({'rv':0},{'rv':0},'f'*64)['status']=='NO_PARAMETER_CHANGE'


def test_combination_values_come_from_registry_predicate_not_case_or_id_text():
    from nr_ai_qa.dashboard.scientific_models import predicate_combination_rows
    obligation={'obligation_id':'misleading-bg-1__rv-1','category':'PAIRWISE',
                'predicate':{'values':{'bg':2,'rv':3}},'evidence_ids':['E']}
    result=predicate_combination_rows([obligation],'PAIRWISE',('bg','rv'))
    assert result[0]['bg']=='2' and result[0]['rv']=='3'
    assert predicate_combination_rows([{'obligation_id':'PAIRWISE-bg-2__rv-3','category':'PAIRWISE'}],
                                      'PAIRWISE',('bg','rv')) == []


def test_coverage_denominator_excludes_pending_scope_without_marking_it_pass():
    from nr_ai_qa.dashboard.scientific_models import coverage_counts
    rows=[{'category':'RULE','status':'NOT_EXERCISED','evidence_ids':[]},
          {'category':'RULE','status':'PENDING_SPEC_REVIEW','evidence_ids':['not-counted']}]
    assert coverage_counts(rows) == {'RULE':{'target':1,'qualified':0}}


def test_gate_display_never_promotes_missing_or_unknown_values():
    from nr_ai_qa.dashboard.scientific_models import gate_status
    assert gate_status({},'current') == 'NOT_ASSESSED'
    assert gate_status({'current':'SURPRISE'},'current') == 'BLOCKED'
    assert gate_status({'current':'WARN'},'current') == 'WARN'
