"""Unified read-only PUSCH and LDPC evidence dashboard."""
import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from nr_ai_qa.dashboard.final_registry import load_registry, unique_cases, workflow_html

PAGES = ['项目总览', '覆盖与测试规划', 'AI 辅助', '异常调查', '回归与质量门禁']
COLORS = {'PASS':'#38a889', 'EXPECTED_DETECTION':'#4389bd', 'INCONCLUSIVE':'#e6a23c',
          'KNOWN_COMPONENT_DISCREPANCY':'#c67a56', 'FAIL':'#d35b5b', 'WARN':'#e6a23c',
          'BLOCKED':'#9099a5', 'DATA_NOT_AVAILABLE':'#9099a5'}


def selected_names(scenario):
    return ['PUSCH', 'LDPC'] if scenario == 'BOTH' else [scenario]


def scope_caption(name, run):
    st.caption(f'{name} · {"声明的完整测试域" if run == "全部" else "选中运行的案例；覆盖分母不跨运行推断"} · 数据来源为已核验的离线快照')


def rows_for(record, run):
    return [r for r in record['cases'] if run == '全部' or r['run_id'] == run]


def coverage_chart(record, name):
    rows = [{'类别': k, '已验证': v['qualified'], '声明目标': v['target']} for k, v in record['coverage'].items()]
    frame = pd.DataFrame(rows)
    chart = alt.Chart(frame).mark_bar(cornerRadiusEnd=3).encode(
        y=alt.Y('类别:N', sort=None), x=alt.X('已验证:Q', title='已验证义务数'),
        tooltip=['类别:N', '已验证:Q', '声明目标:Q']).properties(height=180, title=f'{name} · 声明域覆盖')
    st.altair_chart(chart, width='stretch')
    st.dataframe(frame, hide_index=True, width='stretch')


def overview(data, scenario, run):
    st.header('项目总览')
    st.write('NR-AI-QA 使用 NVIDIA Aerial / pyAerial 测试 PUSCH 接收机和 LDPC 编解码链路。它把需求、候选生成、GPU 实验、独立检查和证据组织到一个工作流。')
    st.caption('需求 → 风险分析 → 合法候选 → 覆盖选择 → GPU → Oracle → 调查 → 回归')
    st.subheader('GPU 实验环境')
    e = data['environment']; cols = st.columns(4)
    for col, (label, value) in zip(cols, [('GPU',e['gpu']),('Compute capability',e['compute_capability']),('Driver',e['driver_version']),('pyAerial',e['pyaerial'])]):
        col.metric(label, str(value))
    with st.expander('SDK、容器和运行时来源'):
        st.json(e)
    st.subheader('测试域')
    for name in selected_names(scenario):
        record=data['scenarios'][name]; selected=rows_for(record,run)
        st.subheader(name + ' 测试域')
        scope_caption(name,run)
        a,b,c=st.columns(3)
        a.metric('记录中的唯一案例', unique_cases(selected))
        b.metric('案例记录数', len(selected))
        c.metric('来源合格 GPU 记录', str(record.get('qualified_gpu_cases','DATA_NOT_AVAILABLE')) if run == '全部' else '按案例查看')
        if name == 'LDPC':
            st.warning('GPU 证据属于记录的执行源码；当前 Dashboard 源码需要重新资格验证。')
        else:
            st.info('PUSCH 为历史受控域证据；重复案例记录不代表独立执行次数。')
        if run == '全部': coverage_chart(record,name)
        if selected:
            counts=pd.DataFrame([{'状态':k,'案例记录':sum(x['status']==k for x in selected)} for k in sorted({x['status'] for x in selected})])
            st.bar_chart(counts.set_index('状态'))
    st.subheader('仍待研究')
    st.write('RV1 单次传输可恢复性、BG 组件边界、噪声对 BLER 的影响，以及真实产品变更资格均有未解决限制。')


def coverage_page(data, scenario, run):
    st.header('覆盖与测试规划')
    st.warning('覆盖率只适用于各自声明的合法配置域，不代表完整 5G NR 一致性认证。')
    for name in selected_names(scenario):
        record=data['scenarios'][name]; st.subheader(name + ' 测试域');scope_caption(name,run)
        if name == 'LDPC' and record.get('current_source_qualification') == 'REQUALIFICATION_REQUIRED':
            st.warning('历史 GPU 证据绑定原执行源码；本次 Dashboard 源码待复验。')
        if run == '全部': coverage_chart(record,name)
        else: st.info('DATA_NOT_AVAILABLE：该单次运行没有独立发布的完整分母。')
        tabs=st.tabs(['需求与义务','组合覆盖','候选与案例','受控故障'])
        with tabs[0]:
            q=st.text_input(f'{name}：搜索需求、义务或条款',key=f'q_{name}')
            obligations=[o for o in record['obligations'] if q.lower() in str(o).lower()] if run == '全部' else []
            if run != '全部': st.info('DATA_NOT_AVAILABLE：没有发布该运行单独的需求覆盖快照。')
            st.dataframe(obligations,hide_index=True,width='stretch')
        with tabs[1]:
            opts=[o for o in record['obligations'] if o.get('category') in {'PAIRWISE','THREE_WAY','SELECTED_THREEWAY'}] if run == '全部' else []
            if opts:
                matrix = pd.DataFrame([{'义务':o['obligation_id'], '类型':o['category'],
                    '状态':'EVIDENCE_QUALIFIED' if o.get('evidence_ids') or o.get('status')=='VERIFIED_PASS' else str(o.get('status','DATA_NOT_AVAILABLE'))} for o in opts])
                st.altair_chart(alt.Chart(matrix).mark_rect().encode(
                    x=alt.X('类型:N',title='组合类型'), y=alt.Y('义务:N',title='声明的组合义务',axis=None),
                    color=alt.Color('状态:N'), tooltip=['义务:N','类型:N','状态:N']).properties(height=260),width='stretch')
                st.dataframe(opts,hide_index=True,width='stretch')
            else: st.info('DATA_NOT_AVAILABLE')
            if name=='LDPC': st.caption('BG2 / 单码块 / RV1 和 RV2 的 G=2400 证据与 G=768 的 RV1 单次可恢复性实验分别记录。')
        with tabs[2]:
            cases=rows_for(record,run)
            if run == '全部':
                st.write('候选流转（各阶段口径独立）',record.get('candidate_stats',{'status':'DATA_NOT_AVAILABLE'}))
            status=st.selectbox(f'{name}：案例状态',['ALL']+sorted({row['status'] for row in cases}),key=f'status_{name}')
            if status != 'ALL': cases=[row for row in cases if row['status']==status]
            st.dataframe(cases,hide_index=True,width='stretch')
            if cases:
                by_case={f"{row['run_id']} · {row['case_id']}":row for row in cases}
                chosen=st.selectbox(f'{name}：查看案例证据',list(by_case),key=f'evidence_{name}')
                st.json(by_case[chosen])
                st.caption('证据 ID 是原始运行引用；公开快照不包含私有原始报告和数组。')
            if name=='LDPC': st.caption('候选生成数和实际执行数采用不同口径；未执行案例不计入 GPU 覆盖。')
        with tabs[3]:
            cases=[x for x in rows_for(record,run) if x.get('test_family')=='fault' or 'FAULT' in x['case_id']]
            if cases: st.dataframe(cases,hide_index=True,width='stretch')
            else: st.info('DATA_NOT_AVAILABLE')
            st.caption('清洁对照和受控注入用于证明检测机制；单次对照不能估计误报率。')


def ai_page(data,scenario,run):
    st.header('AI 辅助测试')
    st.write('模型提供风险建议，本地校验器、执行计划和 Oracle 决定是否执行以及如何记录结果。')
    mode = st.selectbox('模型来源',['ALL','LIVE','RECORDED_REPLAY','MOCK'])
    if run != '全部':
        st.info('DATA_NOT_AVAILABLE：该单次运行没有单独发布完整的模型调用关联；请选择全部查看有来源的调用摘要。')
        return
    recorded_gpu = (any(rows_for(data['scenarios'][name], '全部') for name in selected_names(scenario))
                    and mode in ('ALL','LIVE'))
    live_recorded = (bool(data['ai']['pusch_history']) if scenario == 'PUSCH' else bool(data['ai']['ldpc_accepted_candidates'])) and mode in ('ALL','LIVE')
    validation = ('ACCEPTED / REJECTED' if mode in ('ALL','LIVE') else
                  'ACCEPTED' if mode == 'MOCK' and scenario in ('BOTH','LDPC') else
                  'RECORDED' if mode == 'RECORDED_REPLAY' and scenario in ('BOTH','PUSCH') else 'DATA_NOT_AVAILABLE')
    nodes=[{'label':'Requirements','state':'RECORDED'}, {'label':'Coverage gaps','state':'RECORDED'},
           {'label':'Live LLM','state':'LIVE_RECORDED' if live_recorded else 'NOT_EXECUTED'}, {'label':'Validator','state':validation},
           {'label':'Selection','state':'RECORDED'}, {'label':'GPU','state':'REAL_GPU' if recorded_gpu else 'NOT_EXECUTED'},
           {'label':'Oracle','state':'QUALIFIED_RECORD' if recorded_gpu else 'NOT_EXECUTED'}, {'label':'Investigation','state':'PARTIAL'},
           {'label':'Regression','state':'SYNTHETIC_CHANGE' if scenario != 'PUSCH' else 'HISTORICAL'}]
    components.html(workflow_html(nodes),height=180,scrolling=True)
    st.caption('可播放、暂停、复位和单步查看；动画只改变显示，不启动模型或 GPU。')
    if scenario in ('BOTH','PUSCH') and mode in ('ALL','LIVE'):
        st.subheader('PUSCH · 已记录的模型调用')
        st.dataframe(data['ai']['pusch_history'],hide_index=True,width='stretch')
        st.dataframe(data['ai'].get('pusch_live_calls',[]),hide_index=True,width='stretch')
        st.dataframe(data['ai'].get('pusch_advice',[]),hide_index=True,width='stretch')
        with st.expander('未接受的建议及原因'):
            st.dataframe(data['ai'].get('pusch_rejected',[]),hide_index=True,width='stretch')
    if scenario in ('BOTH','PUSCH') and mode in ('ALL','RECORDED_REPLAY'):
        st.subheader('PUSCH · 录制回放')
        st.json(data['ai'].get('pusch_replay',{'status':'DATA_NOT_AVAILABLE'}))
    if scenario in ('BOTH','LDPC') and mode in ('ALL','LIVE'):
        st.subheader('LDPC · 风险建议与执行')
        st.write('已接受并实际执行：', ', '.join(data['ai']['ldpc_accepted_candidates']))
        st.write('被拒绝：',data['ai']['ldpc_rejected_candidates'])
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
    if scenario in ('BOTH','LDPC'): choices += ['RV 单次传输','BG 组件边界']
    if scenario in ('BOTH','PUSCH'): choices += ['噪声与 LLR']
    selected=st.selectbox('调查对象',choices)
    if selected=='RV 单次传输':
        st.warning('SINGLE_RV_RECOVERABILITY_INCONCLUSIVE：不同 G 的试验不能互相替代。')
        relevant=[x for x in inv['rv']['cases'] if run == '全部' or x['run_id'] == run]
        if not relevant: st.info('DATA_NOT_AVAILABLE：该运行没有此调查证据。')
        st.dataframe(relevant,hide_index=True,width='stretch')
        rows=[{'case':x['case_id'],'G':x.get('g'),'bit errors':x.get('bit_errors')} for x in relevant if x.get('bit_errors') is not None]
        if rows: st.bar_chart(pd.DataFrame(rows).set_index('case')['bit errors'])
    elif selected=='BG 组件边界':
        st.warning('KNOWN_COMPONENT_DISCREPANCY；完整调度路径影响未确定，候选待人工审核。')
        relevant=[x for x in inv['bg']['cases'] if run == '全部' or x['run_id'] == run]
        if not relevant: st.info('DATA_NOT_AVAILABLE：该运行没有此调查证据。')
        st.dataframe(relevant,hide_index=True,width='stretch')
    else:
        numeric=inv['noise']['numeric']; statistical=inv['noise']['statistical']
        st.warning('受控偏置并非产品缺陷；统计不显著不等于等效。')
        if run != '全部' and run != 'v23-20261127':
            st.info('DATA_NOT_AVAILABLE：该运行没有此调查证据。')
        elif numeric.get('frames'):
            frame=pd.DataFrame(numeric['frames']).melt(id_vars=['index'],value_vars=['clean_mean_abs','biased_mean_abs'],var_name='处理',value_name='LLR 平均绝对值')
            st.altair_chart(alt.Chart(frame).mark_line(point=True).encode(x='index:Q',y='LLR 平均绝对值:Q',color='处理:N',tooltip=list(frame.columns)).properties(height=260),width='stretch')
        else: st.info('DATA_NOT_AVAILABLE')
        if run in ('全部','v23-20261127'): st.json(statistical)
    with st.expander('证据来源'):
        st.json(data['sources'])


def regression_page(data,scenario,run):
    st.header('回归与质量门禁'); r=data['regression']
    st.caption('变更 → 影响分析 → 必需目标 → 冻结计划 → 执行 → Oracle → 证据 → 门禁')
    if scenario in ('BOTH','LDPC'):
        st.subheader('LDPC 回归与质量门禁')
        if data['scenarios']['LDPC'].get('current_source_qualification') == 'REQUALIFICATION_REQUIRED':
            st.warning('以下门禁属于记录的执行源码，不自动适用于当前 Dashboard 源码。')
        if run == '全部': st.json(r['quality_gates']);st.json(r['ldpc'])
        else: st.info('DATA_NOT_AVAILABLE：汇总质量门禁不自动套用于单次运行。')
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
    st.title('NR-AI-QA')
    st.caption('AI-Powered Software Quality Assurance for 5G NR PHY')
    st.info('只读 Replay：不会启动 GPU、访问模型或读取服务器私有目录。')
    try: data=load_registry()
    except (OSError,ValueError,TypeError):
        st.error('DATA_NOT_AVAILABLE：统一证据快照缺失或校验失败。');return
    page=st.sidebar.radio('页面',PAGES)
    scenario=st.sidebar.selectbox('场景',['BOTH','PUSCH','LDPC'])
    run_options=['全部']+sorted({rid for name in selected_names(scenario) for rid in data['scenarios'][name]['run_ids']})
    run=st.sidebar.selectbox('运行',run_options)
    if page=='项目总览':overview(data,scenario,run)
    elif page=='覆盖与测试规划':coverage_page(data,scenario,run)
    elif page=='AI 辅助':ai_page(data,scenario,run)
    elif page=='异常调查':investigations_page(data,scenario,run)
    else:regression_page(data,scenario,run)


if __name__=='__main__': main()
