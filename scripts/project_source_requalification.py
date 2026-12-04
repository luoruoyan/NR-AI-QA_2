"""Compare frozen and current source without granting execution qualification."""
import json
from pathlib import Path
from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.provenance import digest

ROOT=Path(__file__).resolve().parents[1]


def main():
    frozen=json.loads((ROOT/'reports/coverage_v2/pusch-full-coverage-20261203-final/source_manifest.json').read_text())
    current=source_manifest()
    before={r['relative_path']:r['sha256'] for r in frozen['files']};after={r['relative_path']:r['sha256'] for r in current['files']}
    path=ROOT/'docs/final_investigation/source_requalification.json';assessment=json.loads(path.read_text())
    assessment['current_source_sha256']=digest(current)
    assessment['changes']=[{'path':k,'before_sha256':before.get(k),'after_sha256':after.get(k),
        'component':'DASHBOARD_ONLY' if k.startswith('src/nr_ai_qa/dashboard/') else 'INVESTIGATION_WORKFLOW',
        'runtime_dependency':'DYNAMIC_AND_TRANSITIVE_ANALYSIS_INCOMPLETE','required_requalification':'IMPACT_REVIEW_REQUIRED'}
        for k in sorted(before.keys()|after.keys()) if before.get(k)!=after.get(k)]
    path.write_text(json.dumps(assessment,indent=2)+'\n')
    print(json.dumps({'status':assessment['status'],'current_source_sha256':digest(current),'changed_files':len(assessment['changes'])}))


if __name__=='__main__':main()
