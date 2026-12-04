"""Unified read-only PUSCH and LDPC evidence dashboard."""
import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from copy import deepcopy
from nr_ai_qa.dashboard.final_registry import load_registry, unique_cases, workflow_html
from nr_ai_qa.dashboard.scientific_models import scoped_cases, requirement_links, predicate_combination_rows, coverage_counts, gate_status

PAGES = ['项目总览', '覆盖与测试规划', 'AI 辅助', '异常调查', '回归与质量门禁']
COVERAGE_TABS = ['需求与义务', '参数组合', '受控故障']
COLORS = {'PASS':'#38a889', 'EXPECTED_DETECTION':'#4389bd', 'INCONCLUSIVE':'#e6a23c',
          'KNOWN_COMPONENT_DISCREPANCY':'#c67a56', 'FAIL':'#d35b5b', 'WARN':'#e6a23c',
          'BLOCKED':'#9099a5', 'DATA_NOT_AVAILABLE':'#9099a5'}


def project_scope(data, scope):
    """Keep source scopes distinct, and recompute coverage from linked evidence."""
    view=deepcopy(data); view['_view_scope']=scope; current=data['sources'].get('gpu_execution_source_sha256', data['sources']['current_project_source_sha256'])
    for name,record in view['scenarios'].items():
        source=data['scenarios'][name]
        record['cases']=scoped_cases(source,scope,current)
        if scope == 'Historical Research':
            record['obligations']=source.get('historical_obligations',[])
            record['coverage']=source.get('historical_coverage',{})
            record['run_ids']=sorted({r['run_id'] for r in record['cases']})
        else:
            evidence_ids={c.get('evidence_id') for c in record['cases'] if c.get('evidence_status')=='QUALIFIED_RECORD'}
            evidence_ids.update(c.get('evidence_id') for c in source.get('host_validation_cases',[])
                                if c.get('source_sha256') == current and c.get('evidence_status') == 'QUALIFIED_RECORD')
            for obligation in record.get('obligations',[]):
                obligation['evidence_ids']=[x for x in obligation.get('evidence_ids',[]) if x in evidence_ids]
            if record.get('obligations'):
                record['coverage']=coverage_counts(record['obligations'])
            record['run_ids']=sorted({r['run_id'] for r in record['cases']})
        record['qualified_gpu_cases']=sum(c.get('evidence_status')=='QUALIFIED_RECORD' for c in record['cases'])
    return view


def selected_names(scenario):
    return ['PUSCH', 'LDPC'] if scenario == 'BOTH' else [scenario]


def scope_caption(name, run):
    st.caption(f'{name} · {"选中来源范围" if run == "全部" else "选中运行"} · 覆盖分母与案例数分别计算')


def rows_for(record, run):
    return [r for r in record['cases'] if run == '全部' or r['run_id'] == run]


def coverage_chart(record, name):
    if not record['coverage']:
        st.info('DATA_NOT_AVAILABLE：当前来源没有合格覆盖矩阵。')
        return
    rows = [{'类别': k, '已验证': v['qualified'], '声明目标': v['target']} for k, v in record['coverage'].items()]
    frame = pd.DataFrame(rows)
    chart = alt.Chart(frame).mark_bar(cornerRadiusEnd=3).encode(
        y=alt.Y('类别:N', sort=None), x=alt.X('已验证:Q', title='已验证义务数'),
        tooltip=['类别:N', '已验证:Q', '声明目标:Q']).properties(height=180, title=f'{name} · 声明域覆盖')
    st.altair_chart(chart, width='stretch')
    st.dataframe(frame, hide_index=True, width='stretch')


def overview(data, scenario, run):
    st.header('项目总览')
    if data['sources'].get('gpu_execution_source_sha256', data['sources']['current_project_source_sha256']) != data['sources']['current_project_source_sha256']:
        st.warning('GPU 结果绑定执行时冻结的源码；项目源码已更新，当前完整项目尚需重新资格确认。')
    st.markdown('**从 5G NR 需求到可复核的 GPU 测试结论。** 通过 NVIDIA Aerial / pyAerial 检查 PUSCH 接收与 LDPC 编解码，并保留测试计划、独立检查与来源证据。')
    st.markdown('<div class="nrqa-flow"><span>需求与约束</span><b>→</b><span>风险与选例</span><b>→</b><span>H20 执行</span><b>→</b><span>独立检查</span><b>→</b><span>调查与回归</span></div>',unsafe_allow_html=True)
    st.subheader('GPU 实验环境')
    e = data['environment']; cols = st.columns(4)
    for col, (label, value) in zip(cols, [('GPU',e['gpu']),('Compute capability',e['compute_capability']),('Driver',e['driver_version']),('pyAerial',e['pyaerial'])]):
        col.metric(label, str(value))
    with st.expander('SDK、容器和运行时来源'):
        st.json(e)
    st.subheader('两条测试链路')
    names=selected_names(scenario)
    columns=st.columns(len(names))
    for name,column in zip(names,columns):
        with column:
            with st.container(border=True):
                record=data['scenarios'][name]; selected=rows_for(record,run)
                st.subheader(name + ' 测试域')
                scope_caption(name,run)
                st.write('上行接收：资源映射、DMRS、信道估计、LLR 与译码接口。' if name=='PUSCH' else '编解码链：CRC、分段、BG/Zc 几何、速率匹配、RV 与载荷恢复。')
                a,b=st.columns(2);a.metric('唯一案例',unique_cases(selected));b.metric('证据合格记录',str(record.get('qualified_gpu_cases','DATA_NOT_AVAILABLE')) if run == '全部' else '按案例查看')
                host_validation=record.get('host_validation_cases',[])
                if name=='PUSCH' and host_validation:
                    st.caption(f"另有 {len(host_validation)} 条 GPU 前输入校验；不计入 GPU Case。")
                if name=='PUSCH':
                    st.caption('未完成证据资格的结果不计为合格覆盖。')
                if record.get('current_source_qualification')!='CURRENT_SOURCE_MATCH':
                    st.warning('该证据绑定原执行源码，当前源码需要重新资格验证。')
                if selected:
                    counts=pd.DataFrame([{'状态':k,'案例记录':sum(x['status']==k for x in selected)} for k in sorted({x['status'] for x in selected})])
                    chart=alt.Chart(counts).mark_bar(cornerRadiusEnd=3).encode(x=alt.X('案例记录:Q',title='案例记录数'),y=alt.Y('状态:N',title=None),color=alt.Color('状态:N',scale=alt.Scale(domain=list(COLORS),range=list(COLORS.values())),legend=None),tooltip=['状态:N','案例记录:Q']).properties(height=160)
                    st.altair_chart(chart,width='stretch')
    st.subheader('仍待研究')
    st.write('RV1 单次传输可恢复性、BG 组件边界、噪声对 BLER 的影响，以及真实产品变更资格均有未解决限制。')


def coverage_page(data, scenario, run):
    st.header('覆盖与测试规划')
    st.warning('覆盖率只适用于各自声明的合法配置域，不代表完整 5G NR 一致性认证。')
    with st.expander('测试生成与覆盖方法'):
        st.write('需求映射为声明义务，再定义合法参数和边界。候选经过约束校验与覆盖选择；独立 Oracle 和实际执行证据共同决定资格覆盖。Pairwise 与所选三元目标分别保留原始分母。')
    for name in selected_names(scenario):
        record=data['scenarios'][name]; st.subheader(name + ' 测试域');scope_caption(name,run)
        if name == 'LDPC' and record.get('current_source_qualification') == 'REQUALIFICATION_REQUIRED':
            st.warning('历史 GPU 证据绑定原执行源码；本次 Dashboard 源码待复验。')
        if run == '全部' and record['coverage']:
            st.caption('声明域资格覆盖：'+' · '.join(f"{key} {value['qualified']}/{value['target']}" for key,value in record['coverage'].items()))
        elif run != '全部': st.info('DATA_NOT_AVAILABLE：该单次运行没有独立发布的完整分母。')
        tabs=st.tabs(COVERAGE_TABS)
        with tabs[0]:
            q=st.text_input(f'{name}：搜索需求、义务或条款',key=f'q_{name}')
            obligations=[o for o in record['obligations'] if q.lower() in str(o).lower()] if run == '全部' else []
            if run != '全部': st.info('DATA_NOT_AVAILABLE：没有发布该运行单独的需求覆盖快照。')
            reqs=sorted({o['requirement_id'] for o in obligations if o.get('requirement_id')})
            if reqs:
                links=requirement_links({'obligations':obligations,'cases':rows_for(record,run)})
                chosen_from_chart=None
                if links:
                    matrix=pd.DataFrame(links).groupby(['requirement_id','test_family'],dropna=False).agg(
                        case_count=('case_id','nunique'),evidence_count=('evidence_id','nunique')).reset_index()
                    pick=alt.selection_point(name='requirement_pick',fields=['requirement_id'],on='click')
                    chart=alt.Chart(matrix).mark_rect(stroke='#f5f8fa',cornerRadius=3).encode(
                        x=alt.X('test_family:N',title='实际测试类型'),y=alt.Y('requirement_id:N',title='需求 ID'),
                        color=alt.Color('case_count:Q',title='案例数',scale=alt.Scale(scheme='tealblues')),
                        tooltip=['requirement_id:N','test_family:N','case_count:Q','evidence_count:Q']).add_params(pick).properties(height=max(160,24*len(reqs)))
                    selected=st.altair_chart(chart,width='stretch',on_select='rerun',key=f'req_heat_{name}')
                    points=selected.selection.get('requirement_pick',[]) if selected else []
                    if points: chosen_from_chart=points[0].get('requirement_id')
                    st.caption('只统计 Requirement → Obligation → Evidence ID 完整匹配的记录。点击色块可选择需求。')
                else: st.info('UNLINKED_EVIDENCE：当前范围没有可核对的需求—义务—案例链。')
                previous_key='_heat_last_'+name
                if chosen_from_chart in reqs and st.session_state.get(previous_key)!=chosen_from_chart:
                    st.session_state['req_'+name]=chosen_from_chart
                st.session_state[previous_key]=chosen_from_chart
                rid=st.selectbox(f'{name}：需求 ID',reqs,index=reqs.index(chosen_from_chart) if chosen_from_chart in reqs else 0,key=f'req_{name}')
                details=next((r for r in record.get('requirements',[]) if r.get('requirement_id')==rid),None)
                if details:
                    st.markdown('**需求含义**  '+str(details.get('description','DATA_NOT_AVAILABLE')))
                    st.caption('依据：'+str(details.get('standard_version','DATA_NOT_AVAILABLE'))+' · '+str(details.get('clause','DATA_NOT_AVAILABLE')))
                    st.write('独立检查：',details.get('oracle_type','DATA_NOT_AVAILABLE'))
                else: st.caption('需求条款及说明：DATA_NOT_AVAILABLE；请参考原始义务记录。')
                selected_obligations=[o for o in obligations if o.get('requirement_id')==rid]
                selected_links=[x for x in links if x['requirement_id']==rid]
                st.write(f'声明义务 {len(selected_obligations)} 项；可关联案例 {len({x["case_id"] for x in selected_links})} 个。')
                with st.expander('详细执行结果与证据'):
                    if selected_links: st.dataframe(selected_links,hide_index=True,width='stretch')
                    else: st.info('UNLINKED_EVIDENCE')
                    st.dataframe(selected_obligations,hide_index=True,width='stretch')
                    linked_evidence={x['evidence_id'] for x in selected_links}
                    linked_cases=[x for x in rows_for(record,run) if x.get('evidence_id') in linked_evidence]
                    st.dataframe(linked_cases,hide_index=True,width='stretch')
            else: st.info('DATA_NOT_AVAILABLE')
        with tabs[1]:
            opts=[o for o in record['obligations'] if o.get('category') in {'PAIRWISE','THREE_WAY','SELECTED_THREEWAY'}] if run == '全部' else []
            if opts:
                pairs=({'BG × RV':('bg','rv'), 'BG × CB Count':('bg','count'),
                       'RV × Qm':('rv','qm'), 'CB Count × Qm':('count','qm')} if name=='LDPC' else
                       {'MCS × PRB':('mcs','num_prbs'), 'MCS × DMRS':('mcs','dmrs_id'),
                        'PRB × DMRS':('num_prbs','dmrs_id'), 'DMRS × 接收天线':('dmrs_id','num_rx_ant')})
                pair=st.selectbox(name+'：参数组合',list(pairs),key=name+'_pair')
                axes=pairs[pair]
                matrix_rows=predicate_combination_rows(opts,'PAIRWISE',axes)
                if matrix_rows:
                    df=pd.DataFrame(matrix_rows)
                    pick_pair=alt.selection_point(name='pair_pick',fields=list(axes),on='click')
                    chart=alt.Chart(df).mark_rect(stroke='white').encode(
                        x=alt.X(axes[0]+':N'),y=alt.Y(axes[1]+':N'),
                        color=alt.Color('status:N',title='证据状态'),
                        tooltip=[axes[0]+':N',axes[1]+':N','status:N','obligation_id:N']).add_params(pick_pair).properties(height=220)
                    event=st.altair_chart(chart,width='stretch',on_select='rerun',key='pair_chart_'+name+'_'+pair)
                    st.caption(f'声明目标 {len(df)}；证据合格 {sum(df.status == "EVIDENCE_QUALIFIED")}。未声明的格子不是覆盖缺口。')
                    points=event.selection.get('pair_pick',[]) if event else []
                    chosen=[r for r in matrix_rows if not points or all(str(r[k])==str(points[0].get(k)) for k in axes)]
                    ids={eid for row in chosen for eid in row['evidence_ids']}
                    with st.expander('组合目标与执行明细'):
                        st.dataframe(chosen,hide_index=True,width='stretch')
                        st.dataframe([r for r in rows_for(record,run) if r.get('evidence_id') in ids],hide_index=True,width='stretch')
                triple_axes=('bg','rv','count') if name=='LDPC' else ('mcs','num_prbs','dmrs_id')
                triple_category='SELECTED_THREEWAY' if name=='LDPC' else 'THREE_WAY'
                triples=predicate_combination_rows(opts,triple_category,triple_axes)
                if triples:
                    fixed,xaxis,yaxis=triple_axes
                    value=st.selectbox(name+'：三元目标 '+fixed+' 切片',sorted({r[fixed] for r in triples}),key=name+'_triple_slice')
                    tdf=pd.DataFrame([r for r in triples if r[fixed]==value])
                    pick_triple=alt.selection_point(name='triple_pick',fields=[xaxis,yaxis],on='click')
                    chart=alt.Chart(tdf).mark_rect(stroke='white').encode(
                        x=alt.X(xaxis+':N',title=xaxis),y=alt.Y(yaxis+':N',title=yaxis),
                        color=alt.Color('status:N',title='证据状态'),tooltip=['obligation_id:N','status:N']).add_params(pick_triple).properties(height=200)
                    event=st.altair_chart(chart,width='stretch',on_select='rerun',key='triple_chart_'+name+'_'+value)
                    points=event.selection.get('triple_pick',[]) if event else []
                    selected_rows=[r for r in triples if r[fixed]==value and (not points or all(str(r[k])==str(points[0].get(k)) for k in (xaxis,yaxis)))]
                    ids={eid for row in selected_rows for eid in row['evidence_ids']}
                    with st.expander('三元目标与执行明细'):
                        st.dataframe(selected_rows,hide_index=True,width='stretch')
                        st.dataframe([r for r in rows_for(record,run) if r.get('evidence_id') in ids],hide_index=True,width='stretch')
            else: st.info('DATA_NOT_AVAILABLE')
            if name=='LDPC': st.caption('BG2 / 单码块 / RV1 和 RV2 的 G=2400 证据与 G=768 的 RV1 单次可恢复性实验分别记录。')
        with tabs[2]:
            cases=[x for x in rows_for(record,run) if x.get('test_family')=='fault' or 'FAULT' in x['case_id']]
            if cases: st.dataframe(cases,hide_index=True,width='stretch')
            else: st.info('DATA_NOT_AVAILABLE')
            st.caption('清洁对照和受控注入用于证明检测机制；单次对照不能估计误报率。')


def ai_page(data,scenario,run):
    st.header('AI 辅助测试')
    st.write('模型提出风险与候选，确定性校验器检查需求、案例和预算；GPU 与独立 Oracle 提供最终观测。')
    followup=data.get('final_investigation',{}).get('followup',{})
    if followup:
        st.subheader('调查跟进')
        st.caption('建议的校验、阻塞和实际执行分别记录；下列跟进不表示新增 GPU 测试。')
        redesigned=data.get('final_investigation',{}).get('live_redesign',{})
        for proposal in redesigned.get('accepted',[]):
            st.write('Live 重设计：',proposal.get('experiment_id'),'·',proposal.get('expected_discriminator'))
            st.caption('校验已接受；当前诊断模块不可用，未产生本轮 GPU 结果。')
        for entry in followup.get('OPEN_INVESTIGATIONS',[]):
            with st.container(border=True):
                st.write(entry['investigation_id'],'·',entry['status'])
                st.caption('原因：'+(entry.get('blocking_reason') or '未记录'))
                st.write('下一步：',entry.get('next_action','DATA_NOT_AVAILABLE'))
    mode = st.selectbox('模型来源',['ALL','LIVE','RECORDED_REPLAY','MOCK'])
    if run != '全部':
        st.info('DATA_NOT_AVAILABLE：该单次运行没有单独发布完整的模型调用关联；请选择全部查看有来源的调用摘要。')
        return
    ldpc_linked=any(d.get('gpu_executed') is True and d.get('plan_sha256') and d.get('evidence_id')
                    for d in data['ai'].get('ldpc_decisions',[]))
    pusch_linked=any(d.get('gpu_executed') is True and d.get('evidence_qualified') is True
                    for d in data['ai'].get('pusch_advice',[]))
    recorded_gpu = mode in ('ALL','LIVE') and ((scenario in ('BOTH','LDPC') and ldpc_linked) or
                                                (scenario in ('BOTH','PUSCH') and pusch_linked))
    live_recorded = (bool(data['ai']['pusch_history']) if scenario == 'PUSCH' else bool(data['ai']['ldpc_accepted_candidates'])) and mode in ('ALL','LIVE')
    validation = ('ACCEPTED / REJECTED' if mode in ('ALL','LIVE') else
                  'ACCEPTED' if mode == 'MOCK' and scenario in ('BOTH','LDPC') else
                  'RECORDED' if mode == 'RECORDED_REPLAY' and scenario in ('BOTH','PUSCH') else 'DATA_NOT_AVAILABLE')
    nodes=[{'label':'Requirements','state':'RECORDED'}, {'label':'Coverage gaps','state':'RECORDED'},
           {'label':'Live LLM','state':'LIVE_RECORDED' if live_recorded else 'NOT_EXECUTED'}, {'label':'Validator','state':validation},
           {'label':'Selection','state':'RECORDED'}, {'label':'GPU','state':'REAL_GPU' if recorded_gpu else 'NOT_EXECUTED'},
           {'label':'Oracle','state':'HISTORICAL_RECORD' if recorded_gpu else 'NOT_EXECUTED'}, {'label':'Investigation','state':'PARTIAL'},
           {'label':'Regression','state':'SYNTHETIC_CHANGE' if scenario != 'PUSCH' else 'HISTORICAL'}]
    components.html(workflow_html(nodes),height=180,scrolling=True)
    st.caption('可播放、暂停、复位和单步查看；动画只改变显示，不启动模型或 GPU。')
    if scenario in ('BOTH','PUSCH') and mode in ('ALL','LIVE'):
        st.subheader('PUSCH · 已记录的模型调用')
        st.caption('历史 Live 建议与历史 GPU 证据；不当作本次新调用。')
        for decision in data['ai'].get('pusch_advice',[]):
            with st.container(border=True):
                st.markdown('**'+str(decision.get('candidate_id','DATA_NOT_AVAILABLE'))+'**')
                a,b=st.columns([3,2])
                with a:
                    st.write('关联需求：',', '.join(decision.get('requirement_ids',[])))
                    st.caption('覆盖目标：'+', '.join(decision.get('target_obligation_ids',[])))
                with b:
                    st.write('校验：',decision.get('validation','DATA_NOT_AVAILABLE'))
                    st.write('GPU 已执行：',str(decision.get('gpu_executed','DATA_NOT_AVAILABLE')))
                    st.caption('BASELINE_PARAMETERS_UNAVAILABLE：不推断参数修改。')
        with st.expander('Live 调用元数据'):
            st.dataframe(data['ai']['pusch_history'],hide_index=True,width='stretch')
            st.dataframe(data['ai'].get('pusch_live_calls',[]),hide_index=True,width='stretch')
        with st.expander('未接受的建议及原因'):
            st.dataframe(data['ai'].get('pusch_rejected',[]),hide_index=True,width='stretch')
            for attempt in data['ai'].get('new_pusch_diagnostics',[]):
                st.write('本轮 Live 噪声调查建议未获采纳：',attempt.get('rejected',[]))
                st.caption('未执行建议实验；历史噪声证据仅作为调查背景。')
    if scenario in ('BOTH','PUSCH') and mode in ('ALL','RECORDED_REPLAY'):
        st.subheader('PUSCH · 录制回放')
        st.json(data['ai'].get('pusch_replay',{'status':'DATA_NOT_AVAILABLE'}))
    if scenario in ('BOTH','LDPC') and mode in ('ALL','LIVE'):
        st.subheader('LDPC · 风险建议与执行')
        st.caption('以下是历史执行批次复用此前真实 Live 响应的记录；当前定向批次未调用 Live 模型。建议、计划、GPU 和证据分别核验。')
        diagnostic=data['ai'].get('new_live_diagnostic')
        if diagnostic:
            with st.container(border=True):
                st.markdown('**本轮 Live 调查建议 · BG-R067**')
                st.write('模型：',diagnostic.get('model','DATA_NOT_AVAILABLE'))
                for proposal in diagnostic.get('accepted',[]):
                    st.write('建议对照：',proposal.get('expected_discriminator','DATA_NOT_AVAILABLE'))
                    st.caption('实验：'+str(proposal.get('experiment_id'))+' · 建议已通过校验，尚未执行。')
                    st.caption('依据：'+', '.join(proposal.get('evidence_ids',[])))
                st.caption('诊断建议不等于 GPU 结果；未建立调度链路产品缺陷结论。')
        for decision in data['ai'].get('ldpc_decisions',[]):
            with st.container(border=True):
                st.markdown('**'+decision['candidate_id']+'**  ·  '+decision['validation'])
                a,b=st.columns([2,3])
                with a:
                    st.caption('需求与风险')
                    st.write(', '.join(decision['requirement_ids']))
                    st.caption(decision['interpretation'])
                with b:
                    diff=decision.get('parameter_diff') or {}
                    if diff and decision.get('plan_sha256') and decision.get('evidence_id'):
                        table=pd.DataFrame([{'参数':k,'对照':v['original'],'建议案例':v['proposed']} for k,v in diff.items()])
                        st.dataframe(table,hide_index=True,width='stretch')
                        st.caption('这是两个真实登记案例的参数对照；不代表模型直接修改配置。')
                    else: st.caption('BASELINE_PARAMETERS_UNAVAILABLE')
                    st.write('GPU 观测：',decision['result'])
                    st.caption('证据：'+str(decision['evidence_id']))
        st.write('被拒绝：',data['ai']['ldpc_rejected_candidates'])
        with st.expander('AI 校验与可靠性'):
            st.json(data['ai'].get('current_diagnostic') or {'status':'DATA_NOT_AVAILABLE'})
            st.caption('最新两次 Live 响应因 Schema 校验失败被拒绝，没有据此新增执行。')
    if scenario in ('BOTH','LDPC') and mode in ('ALL','MOCK'):
        st.subheader('LDPC · Mock 夹具')
        st.json(data['ai'].get('ldpc_mock',{'status':'DATA_NOT_AVAILABLE'}))
    st.subheader('AI 的边界')
    st.write('AI 可以建议风险与可选案例；不能改写 Oracle、合法性、预算、强制测试、人工审批或质量门禁，也不能执行任意 Shell。')


def investigations_page(data,scenario,run):
    st.header('异常调查'); inv=data['investigations']
    choices=[]
    if scenario in ('BOTH','LDPC'): choices += ['BG 组件边界']
    if scenario in ('BOTH','PUSCH'): choices += ['噪声与 LLR']
    selected=st.selectbox('调查对象',choices)
    if selected=='BG 组件边界':
        st.warning('KNOWN_COMPONENT_DISCREPANCY；完整调度路径影响未确定，候选待人工审核。')
        st.caption('以下为原执行源码上的历史调查，不自动提升为当前源码的调查结果。')
        st.write('调查问题：相同边界输入下，SDK Python helper 与原生组件的 BG 和码块几何是否一致？')
        st.write('实验比较两者的 BG/K 输出，并使用相邻边界作为对照。组件差异本身不能证明调度链路失败；下方组件 Decoder 记录属于历史实验，本轮尚未执行。')
        historical=data.get('final_investigation',{})
        boundary=historical.get('bg_boundary',{})
        if boundary.get('records'):
            st.caption('历史组件扫描：9 个实际 GPU 扫描点；以下结果绑定历史来源，并非本轮新执行。')
            frame=pd.DataFrame(boundary['records'])
            frame['组件是否一致']=frame['python_bg']==frame['native_bg_evidence']
            chart=alt.Chart(frame).mark_rect(stroke='white').encode(
                x=alt.X('R:O',title='码率 R'),y=alt.Y('A:O',title='A (bit)'),
                color=alt.Color('组件是否一致:N',title='BG 一致'),
                tooltip=['A:O','R:O','python_bg:Q','native_bg_evidence:Q','python_crop_K:Q','native_K:Q','Zc:Q']).properties(height=200)
            st.altair_chart(chart,width='stretch')
            decoder=historical.get('bg_decoder',{})
            st.write('历史非调度组件 Decoder 对照：CRC',decoder.get('crc','DATA_NOT_AVAILABLE'),
                     '；载荷错误位数',decoder.get('tb_bit_errors','DATA_NOT_AVAILABLE'),
                     '；原始输出与 Wrapper 前缀一致',decoder.get('raw_vs_wrapped_prefix_equal','DATA_NOT_AVAILABLE'))
            st.caption('该组件实验并未证明调度 PUSCH 路径；当前正式诊断模块仍不可用。')
        relevant=[x for x in inv['bg']['cases'] if run == '全部' or x['run_id'] == run]
        if not relevant: st.info('DATA_NOT_AVAILABLE：该运行没有此调查证据。')
        else:
            fig=[]
            for item in relevant:
                if item.get('helper_k') is not None and item.get('k') is not None:
                    fig.extend([{'案例':item['case_id'],'组件':'Python helper','K':item['helper_k']},
                                {'案例':item['case_id'],'组件':'Native','K':item['k']}])
            if fig:
                frame=pd.DataFrame(fig)
                st.altair_chart(alt.Chart(frame).mark_bar().encode(x=alt.X('K:Q',title='码块 K（bit）',scale=alt.Scale(zero=False)),
                    y=alt.Y('案例:N',title='边界案例'),color=alt.Color('组件:N'),yOffset='组件:N',tooltip=['案例:N','组件:N','K:Q']).properties(height=190),width='stretch')
            st.write('边界点的 BG 与 K 不一致；相邻对照点一致。此结果仅覆盖已登记的组件输入，未建立完整调度路径影响。')
            with st.expander('实验配置与原始证据摘要'):st.dataframe(relevant,hide_index=True,width='stretch')
    else:
        numeric=inv['noise']['numeric']; statistical=inv['noise']['statistical']
        st.warning('受控偏置并非产品缺陷；统计不显著不等于等效。')
        st.write('调查问题：受控噪声方差偏置是否改变 LLR，以及当前成对样本能否支持 BLER 差异？同一 IQ 输入用于对照；统计结果受样本规模限制。')
        final=data.get('final_investigation',{})
        if final.get('noise_reversals'):
            st.write('历史实验向均衡器噪声输入加入 +36 dB 偏置；3 对样本出现未偏置失败、偏置通过。')
            st.caption('历史统计记录声明同一 IQ；完整原始输入复现和执行顺序隔离尚未验证。')
            with st.expander('三个反向样本与指标'):
                st.dataframe(final['noise_reversals'],hide_index=True,width='stretch')
            st.write('64 对中 clean-only 失败 3 对、biased-only 失败 0 对；McNemar p=0.25，不支持显著差异或等效结论。')
        if run != '全部' and run != 'v23-20261127':
            st.info('DATA_NOT_AVAILABLE：该运行没有此调查证据。')
        elif numeric.get('frames'):
            frame=pd.DataFrame(numeric['frames']).melt(id_vars=['index'],value_vars=['clean_mean_abs','biased_mean_abs'],var_name='处理',value_name='LLR 平均绝对值')
            st.altair_chart(alt.Chart(frame).mark_line(point=True).encode(x='index:Q',y='LLR 平均绝对值:Q',color='处理:N',tooltip=list(frame.columns)).properties(height=260),width='stretch')
        else: st.info('DATA_NOT_AVAILABLE')
        if run in ('全部','v23-20261127'):
            ps=statistical.get('paired_statistics') or {}
            if ps:
                a,b,c=st.columns(3);a.metric('清洁对照 BLER',f"{100*ps['clean_bler']:.1f}%");b.metric('受控偏置 BLER',f"{100*ps['biased_bler']:.1f}%");c.metric('配对样本',ps['samples'])
                st.write(f"McNemar 双侧 p={ps['mcnemar_exact_two_sided_p']}；配对差值区间 {ps['paired_bootstrap_95_ci']}。现有样本不足以作出等效结论。")
            with st.expander('统计方法与证据'):st.json(statistical)
    if scenario in ('BOTH','LDPC'):
        with st.expander('RV 测试契约复核'):
            st.caption('此处原始调查证据与当前覆盖批次分别记录。')
            st.write('A=288、G=768、RV1 的单次传输记录了 138 个比特错误和非零 CRC。速率匹配索引在声明范围内通过独立检查；没有独立的单次恢复成功保证，因此该观测不构成已确认解码器故障。')
            st.info('HARQ_COMBINING_NOT_VERIFIED：SDK 存在 HARQ 相关入口，但本项目没有完成同一 TB 的软合并实验资格。')
            st.json(inv['rv'].get('contract_review',{'status':'DATA_NOT_AVAILABLE'}))
            relevant=[x for x in inv['rv']['cases'] if run == '全部' or x['run_id'] == run]
            if relevant: st.dataframe(relevant,hide_index=True,width='stretch')
            else: st.info('DATA_NOT_AVAILABLE：该运行没有此调查证据。')
            st.caption('G=2400 的合格结果与 G=768 的单次传输属于不同配置，不能互相证明。')
    with st.expander('证据来源'):
        st.json(data['sources'])


def regression_page(data,scenario,run):
    st.header('回归与质量门禁'); r=data['regression']
    st.markdown('<div class="nrqa-flow"><span>变更</span><b>→</b><span>影响分析</span><b>→</b><span>冻结计划</span><b>→</b><span>执行与 Oracle</span><b>→</b><span>质量门禁</span></div>',unsafe_allow_html=True)
    gates=r.get('current_gates',{})
    if data.get('final_investigation'):
        st.info('当前运行尚未生成正式质量门禁：CURRENT_RUN、DIFFERENTIAL 和 CHANGE_QUALIFICATION 均为 NOT_ASSESSED。')
        st.caption('当前源码包含 Investigation 工作流变更；完整 GPU 回归和来源再资格尚未完成。')
    if gates:
        st.subheader('冻结执行源码的历史联合测试范围')
        st.caption(str(gates.get('scope','DATA_NOT_AVAILABLE')))
        a,b,c=st.columns(3)
        for col,title,key,reason in [(a,'当前运行','current','计划内案例与证据'),(b,'差分','differential','没有可比基线'),(c,'变更资格','change_qualification','没有真实产品变更验收')]:
            with col:
                with st.container(border=True):
                    st.markdown('**'+title+'（历史）**');st.markdown('`'+gate_status(gates,key)+'`');st.caption(reason)
        st.caption(str(gates.get('reason','DATA_NOT_AVAILABLE')))
    if scenario in ('BOTH','LDPC'):
        st.subheader('LDPC 回归与质量门禁')
        if not gates: st.info('当前运行尚未生成正式质量门禁：CURRENT_RUN、DIFFERENTIAL 和 CHANGE_QUALIFICATION 均为 NOT_ASSESSED。')
        with st.expander('历史运行门禁与回归资产'):
            st.caption('历史门禁属于原执行源码，不自动适用于当前定向批次。')
            st.json(r['quality_gates']);st.json(r['ldpc'])
        st.warning('真实 BG 候选 PENDING_REVIEW；模拟变更不是产品修复验证。')
        with st.expander('恢复和变更影响'): st.json({'recovery':r['recovery'],'actual_change_impact':r['actual_change_impact']})
    if scenario in ('BOTH','PUSCH'):
        st.subheader('PUSCH 回归')
        selected=[x for x in r['pusch_runs'] if run == '全部' or x['run_id']==run]
        if selected: st.dataframe(selected,hide_index=True,width='stretch')
        else: st.info('DATA_NOT_AVAILABLE')
        st.caption('历史 pytest 节点与本次 GPU 案例采用不同口径，不能直接相加。')
    with st.expander('证据追溯与限制'):
        st.json(data['sources']);st.write(data['limitations'])


def main():
    st.set_page_config(page_title='NR-AI-QA',layout='wide')
    st.markdown('''<style>
    .block-container {padding-top:2rem;max-width:1500px}
    h1,h2,h3 {letter-spacing:-.02em}
    .nrqa-flow {display:flex;align-items:center;flex-wrap:wrap;gap:.5rem;margin:1.25rem 0 1.8rem}
    .nrqa-flow span {background:#e6f1f3;border-left:3px solid #176b87;padding:.55rem .8rem;color:#183247;font-size:.9rem}
    .nrqa-flow b {color:#61818c;font-weight:400}
    @media(max-width:640px){.block-container{padding-top:1rem}.nrqa-flow{gap:.35rem}.nrqa-flow span{font-size:.8rem}}
    </style>''',unsafe_allow_html=True)
    st.title('NR-AI-QA')
    st.caption('AI-Powered Software Quality Assurance for 5G NR PHY · 只读离线证据')
    try: data=load_registry()
    except (OSError,ValueError,TypeError):
        st.error('DATA_NOT_AVAILABLE：统一证据快照缺失或校验失败。');return
    page=st.sidebar.radio('页面',PAGES)
    scenario=st.sidebar.selectbox('场景',['BOTH','PUSCH','LDPC'])
    run_options=['全部']+sorted({rid for name in selected_names(scenario)
        for rid in data['scenarios'][name]['run_ids']+data['scenarios'][name].get('historical_run_ids',[])})
    run=st.sidebar.selectbox('运行',run_options)
    scope=st.sidebar.selectbox('证据范围',['Current Observed','Current Qualified','Historical Research'],index=0)
    data=project_scope(data,scope)
    if data['sources'].get('gpu_execution_source_sha256',data['sources']['current_project_source_sha256']) != data['sources']['current_project_source_sha256']:
        st.caption('当前展示冻结执行源码的证据；更新后的完整项目源码尚未取得 GPU 再资格。')
    if page=='项目总览':overview(data,scenario,run)
    elif page=='覆盖与测试规划':coverage_page(data,scenario,run)
    elif page=='AI 辅助':ai_page(data,scenario,run)
    elif page=='异常调查':investigations_page(data,scenario,run)
    else:regression_page(data,scenario,run)


if __name__=='__main__': main()
