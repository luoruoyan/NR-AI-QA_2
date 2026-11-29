"""Read-only dashboard for the current NR-AI-QA evidence workflow."""
import streamlit as st
from nr_ai_qa.dashboard.release_snapshot import load
from nr_ai_qa.dashboard.public_filters import enrich_cases, filter_cases


def main():
    st.set_page_config(page_title='NR-AI-QA', layout='wide')
    st.title('NR-AI-QA · 5G PHY 质量验证')
    st.caption('需求 → 测试规划 → GPU 执行 → Oracle → 证据 → 覆盖与回归')
    st.info('只读 Replay：显示已记录的历史证据，不启动 GPU 或模型调用。')
    try:
        data = load()
    except (OSError, ValueError):
        st.error('DATA_MISSING：公开证据快照缺失或校验失败。')
        return
    page = st.sidebar.radio('工作流', ['项目总览', '覆盖与测试规划', 'AI 辅助', '异常调查', '回归与质量门禁', '测试证据', '运行环境'])
    if page == '项目总览':
        st.subheader('已验证的测试范围')
        st.write('LDPC 与 PUSCH；NVIDIA H20；固定 Aerial SDK。覆盖率仅适用于声明的测试域。')
        pusch, ldpc = st.columns(2)
        with pusch:
            st.subheader('PUSCH 测试域')
            st.dataframe([{'目标': k, '已验证': v.get('verified_pass_count'), '分母': v.get('target_count')}
                          for k, v in data['coverage']['categories'].items()], hide_index=True)
        with ldpc:
            st.subheader('LDPC 测试域')
            try:
                from nr_ai_qa.dashboard.ldpc import load_ldpc
                ldpc_data = load_ldpc()
                st.dataframe([{'目标': k, '已验证': v.get('verified_count'), '分母': v.get('target_count')}
                              for k, v in ldpc_data['coverage'].items()], hide_index=True)
            except (OSError, ValueError, TypeError):
                st.warning('DATA_MISSING：LDPC 证据快照缺失或校验失败。')
        st.caption('两组数据来自各自的历史受控模型，不能合并分母，也不代表当前源码的 GPU 资格。')
    elif page == '覆盖与测试规划':
        st.warning('这些数值不代表完整 5G NR 一致性认证。TDL/CDL 尚未覆盖。')
        st.subheader('PUSCH 测试域')
        st.dataframe([{'目标': k, '已验证': v.get('verified_pass_count'), '分母': v.get('target_count')} for k,v in data['coverage']['categories'].items()], hide_index=True)
        query=st.text_input('查找覆盖义务')
        rows=[{'义务':k,'状态':v} for k,v in data['coverage']['obligation_states'].items() if query.lower() in k.lower()]
        if rows: st.dataframe(rows,hide_index=True)
        else: st.info('DATA_MISSING')
        with st.expander('需求来源'): st.json(data['coverage']['coverage_by_source'])
        from nr_ai_qa.dashboard.ldpc import show_ldpc
        show_ldpc(st)
    elif page == 'AI 辅助':
        st.write('模型提供候选建议；程序校验、独立 Oracle 和证据决定结果。')
        st.dataframe(data['ai'],hide_index=True)
        st.caption('Live 表示历史真实调用；本页面只进行 Replay。')
    elif page == '异常调查':
        st.warning('BG-R067：已知组件差异，完整调度路径影响未知；不是已确认产品缺陷。')
        st.info('受控噪声偏置的 BLER 影响仍为 INCONCLUSIVE。')
        for item in data['limitations']: st.write(item)
    elif page == '回归与质量门禁':
        runs={x['run_id']:x for x in data['runs'] if x.get('run_id')}
        if runs:
            chosen=st.selectbox('选择运行',list(runs))
            st.json(runs[chosen])
            if runs[chosen].get('scenario')=='noise': st.json(data['adaptive'])
        else: st.warning('DATA_MISSING')
        st.subheader('独立基线及比较')
        st.json(data['fresh_baseline'])
    elif page == '测试证据':
        rows=enrich_cases(data); choices={}
        for label,key in [('阶段','stage'),('运行','source_run_id'),('场景','scenario'),('状态','status'),('模型来源','model_source'),('执行来源','execution_source')]:
            choices[key]=st.selectbox(label,['All',*sorted({str(x.get(key) or 'DATA_NOT_AVAILABLE') for x in rows})])
        run=choices.pop('source_run_id'); result=filter_cases(rows,run_id=run,**choices)
        if result: st.dataframe(result,hide_index=True)
        else: st.info('DATA_MISSING：没有匹配的证据。')
        st.caption('未记录的 Evidence ID 标记为 DATA_NOT_AVAILABLE。')
    else:
        st.write('SDK commit: 4f65f97c1d5f701ce911f7dda8f1b1f3f0c7693c')
        st.write('Core policy: NRQA-CORE-EXECUTION-V1')
        st.write('公开包与服务器 GPU 验收源码存在差异；Replay 不代表新执行。')
        with st.expander('原始来源映射'): st.json(data['source_mapping'])


if __name__ == '__main__':
    main()
