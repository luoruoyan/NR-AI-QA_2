"""Execute an admitted frozen batch inside the pinned pyAerial container."""
import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path

from aerial.phy5g.ldpc import get_mcs
from aerial.phy5g.ldpc.util import get_base_graph, get_code_block_size
from nr_ai_qa.ldpc.execution import check_plan
from nr_ai_qa.qa.runner import QaRunner
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.regression.runtime_inventory import collect_loaded_runtime


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--plan', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    root = (Path.cwd() / 'reports/ldpc_v1').resolve()
    plan_path, out = Path(args.plan).resolve(), Path(args.output).resolve()
    if not plan_path.is_relative_to(root) or not out.is_relative_to(root):
        raise ValueError('Output must be inside reports/ldpc_v1')
    plan = json.loads(plan_path.read_text())
    cases = check_plan(plan, plan['identity'])
    out.mkdir(parents=True, exist_ok=False)
    rows, probes = [], []
    os.environ["NRQA_CAPTURE_PASS_ARRAYS"] = "1"
    with QaRunner(evidence_root=out) as runner:
        for case in cases:
            expected = {'case_id': case['case_id'], 'input_sha256': digest(case),
                        'sdk_helper_bg': int(get_base_graph(case['tb_size'], case['code_rate'])),
                        'sdk_helper_k': int(get_code_block_size(case['tb_size'], case['code_rate'])),
                        'api_source': 'independent SDK utility invocation, not receiver internals'}
            if case['mcs'] is not None:
                q, rate = get_mcs(case['mcs'], 1)
                expected.update(sdk_qm=int(q), sdk_rate_numerator=int(rate))
            probes.append(expected)
            result = runner.execute_case(case)
            rows.append(asdict(result))
            write(out / 'progress.json', {'completed': [r['case_id'] for r in rows],
                                          'plan_sha256': plan['plan_sha256']})
            print(case['case_id'], result.status, flush=True)
        runtime = collect_loaded_runtime()
    write(out / 'sdk_probe.json', probes)
    write(out / 'gpu_results.json', rows)
    write(out / 'runtime_loaded.json', runtime)
    write(out / 'completion.json', {'plan_sha256': plan['plan_sha256'],
          'result_sha256': digest(rows), 'probe_sha256': digest(probes),
          'runtime_sha256': digest(runtime), 'cases': [x['case_id'] for x in rows]})
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
