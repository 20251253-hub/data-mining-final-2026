"""Reproduce analysis and validate it from the repository's frozen data only."""
from pathlib import Path
import subprocess
import sys

root=Path(__file__).resolve().parents[1]
bundle=['skill/prepare_solar_input.py']
for name in ['source_coverage.csv','activity_filter_audit.csv','activity_status_counts.csv','source_form_coverage.csv',
             'target_overlap.csv','quantitative_filter_sensitivity.csv','clinical_claim_sensitivity.csv',
             'clinical_source_independence.csv','pgx_evidence_map.csv','identity_audit.csv']:
    bundle+=['--table',name]
for args in [['experiment/analyze.py','--offline'],['experiment/verify.py','--replay'],bundle]:
    subprocess.run([sys.executable,*args],cwd=root,check=True)
