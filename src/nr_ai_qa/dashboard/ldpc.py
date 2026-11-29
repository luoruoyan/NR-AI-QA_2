"""Read a sanitized, integrity-checked LDPC replay snapshot."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SNAPSHOT = ROOT / 'data/replay/ldpc'


def load_ldpc(root=SNAPSHOT):
    root = Path(root)
    raw = (root / 'snapshot.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != (root / 'snapshot.sha256').read_text().strip():
        raise ValueError('Snapshot hash mismatch')
    data = json.loads(raw)
    if data.get('schema_version') != 1 or data.get('execution_source') != 'REPLAY':
        raise ValueError('Invalid LDPC snapshot')
    if not isinstance(data.get('coverage'), dict) or not isinstance(data.get('cases'), list):
        raise ValueError('Missing LDPC evidence')
    return data



def load_v11(root=ROOT / 'data/replay/ldpc_v1_1'):
    root = Path(root)
    raw = (root / 'snapshot.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != (root / 'snapshot.sha256').read_text().strip():
        raise ValueError('Snapshot hash mismatch')
    data = json.loads(raw)
    if (data.get('schema_version') != 1 or data.get('execution_source') != 'HOST_AND_HISTORICAL_REPLAY' or
        data.get('status') not in {'HOST_IMPLEMENTATION_PARTIAL', 'READY_FOR_GPU_AUTHORIZATION'} or
        data.get('current_gpu') != 'NOT_EXECUTED'):
        raise ValueError('Invalid pre-acceptance snapshot')
    coverage = data.get('historical_coverage')
    if (not isinstance(coverage, dict) or type(coverage.get('verified')) is not int or
        type(coverage.get('target')) is not int or not 0 <= coverage['verified'] <= coverage['target'] or
        not isinstance(data.get('gaps'), list)):
        raise ValueError('Invalid coverage')
    return data


def show_ldpc(st):
    st.subheader('LDPC 测试域')
    st.caption('只读回放。结果来自所选运行记录，页面不会启动 GPU 或模型。')
    try:
        data = load_ldpc()
    except (OSError, ValueError, TypeError):
        st.warning('DATA_MISSING：LDPC 证据快照缺失或校验失败。')
        return
    st.write('历史 GPU 运行', data['run_id'])
    try:
        v11 = load_v11()
    except (OSError, ValueError, TypeError):
        v11 = None
        st.warning('DATA_MISSING：当前工程状态快照缺失或校验失败。')
    if v11:
        st.subheader('当前工程状态')
        st.warning(f"{v11['status']}：当前源码尚未进行新 GPU 验收。")
        st.dataframe(v11['gaps'], hide_index=True)
        with st.expander('RV 调查、故障和来源'):
            st.caption('来源哈希属于所载快照，当前代码变动后不能自动继承历史 GPU 资格。')
            st.json({'rv': v11.get('rv_investigation'), 'fault': v11.get('fault'),
                     'ai': v11.get('ai'), 'regression': v11.get('regression'),
                     'provenance': v11.get('provenance'), 'gates': v11.get('quality_gates')})
    if data.get('current_source_qualification', {}).get('status') == 'GPU_REQUALIFICATION_REQUIRED':
        st.warning('本次回放的执行源码与当前源码不同，当前源码的 GPU 资格待复验。')
    st.dataframe([{'类型': k, **v} for k, v in data['coverage'].items()], hide_index=True)
    st.warning('覆盖率仅适用于已声明的候选域。受控故障不代表产品缺陷。')
    tabs = st.tabs(['需求与覆盖', '候选和缺口', 'GPU 执行', '故障检测', 'AI 与调查', '回归与门禁'])
    with tabs[0]:
        st.dataframe(data.get('requirements', []), hide_index=True)
    with tabs[1]:
        st.dataframe(data.get('gaps', []), hide_index=True)
    with tabs[2]:
        cases = data['cases']
        selected = st.selectbox('运行来源', ['全部', 'REAL_GPU'])
        rows = cases if selected == '全部' else [r for r in cases if r.get('source') == selected]
        st.dataframe(rows, hide_index=True)
    with tabs[3]:
        st.dataframe(data.get('faults', []), hide_index=True)
    with tabs[4]:
        st.json(data.get('ai', {'status': 'DATA_MISSING'}))
        st.json(data.get('investigation', {'status': 'DATA_MISSING'}))
    with tabs[5]:
        st.json(data.get('quality_gates', {'status': 'DATA_MISSING'}))
        st.dataframe(data.get('regression_candidates', []), hide_index=True)
