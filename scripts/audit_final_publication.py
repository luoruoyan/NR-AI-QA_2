"""Inventory and scan explicitly allowed public paths without printing secret values."""
import hashlib,json,re,subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/final_release'
ALLOWED=('src/nr_ai_qa/','tests/','scripts/','configs/','specs/','data/replay/','docs/','environment/','.github/workflows/')
FILES={'README.md','.gitignore','.streamlit/config.toml','requirements-dashboard.txt','requirements-gpu.txt','pytest.ini'}
FORBIDDEN=('sdk/','reports/','logs/','environment/stage','data/private/','.venv/','venv/')
BAD_SUFFIX={'.npz','.npy','.so','.pem','.key','.env','.whl','.tar','.gz','.zip'}
PATTERNS={
 'PRIVATE_KEY':re.compile(rb'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
 'AWS_ACCESS_KEY':re.compile(rb'AKIA[0-9A-Z]{16}'),
 'OPENAI_STYLE_KEY':re.compile(rb'\bsk-[A-Za-z0-9_-]{20,}'),
 'BEARER_TOKEN':re.compile(rb'Bearer\s+[A-Za-z0-9._-]{20,}',re.I),
 'CREDENTIAL_ASSIGNMENT':re.compile(rb'(?i)(?:api[_-]?key|secret[_-]?access[_-]?key)\s*[:=]\s*["\x27][A-Za-z0-9._-]{20,}["\x27]')}


def main():
    tracked=set(subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0'))-{''}
    untracked=set(subprocess.check_output(['git','ls-files','--others','--exclude-standard','-z'],cwd=ROOT).decode().split('\0'))-{''}
    candidates=[];excluded=[];findings=[];large=[];binary=[]
    for name in sorted(tracked|untracked):
        p=ROOT/name
        if not p.is_file() or p.is_symlink():continue
        if name in {'docs/final_release/final_publication_manifest.json', 'docs/final_release/security_audit.json'}:
            excluded.append({'path':name,'reason':'GENERATED_AUDIT_OUTPUT_AVOIDS_SELF_REFERENTIAL_HASH'})
            continue
        allowed=name in FILES or name.startswith(ALLOWED)
        if not allowed or name.startswith(FORBIDDEN) or p.suffix.lower() in BAD_SUFFIX or '/__pycache__/' in name:
            excluded.append({'path':name,'reason':'OUTSIDE_ALLOWLIST_OR_FORBIDDEN'});continue
        raw=p.read_bytes();row={'path':name,'sha256':hashlib.sha256(raw).hexdigest(),'size':len(raw),'tracked':name in tracked}
        candidates.append(row)
        if len(raw)>2_000_000:large.append({'path':name,'size':len(raw)})
        if b'\x00' in raw[:8192]:binary.append({'path':name,'tracked':name in tracked,'reason':'BINARY_REVIEW_REQUIRED'})
        else:
            for label,pattern in PATTERNS.items():
                if pattern.search(raw):findings.append({'path':name,'rule':label,'status':'MANUAL_REVIEW_REQUIRED'})
    identity={'target':'https://github.com/luoruoyan/NR-AI-QA_2','allowed_prefixes':list(ALLOWED),'allowed_root_files':sorted(FILES),
              'excluded_prefixes':list(FORBIDDEN),'forbidden_suffixes':sorted(BAD_SUFFIX),'files':candidates,'excluded':excluded}
    audit={'status':'MANUAL_REVIEW_REQUIRED' if findings or large or binary or not (ROOT/'LICENSE').is_file() else 'SCANNED',
           'secrets_findings':findings,'large_files':large,'binary_files':binary,
           'root_license':'PRESENT' if (ROOT/'LICENSE').is_file() else 'NOT_DECLARED',
           'third_party_rights':'MANUAL_RIGHTS_REVIEW_REQUIRED','note':'Pattern scanning cannot prove absence of secrets or establish redistribution rights.'}
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'final_publication_manifest.json').write_text(json.dumps(identity,indent=2)+'\n')
    (OUT/'security_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(json.dumps({'allowed_files':len(candidates),'excluded':len(excluded),'secret_findings':len(findings),'large':len(large),'binary_review':len(binary),'root_license':audit['root_license']}))

if __name__=='__main__':main()
