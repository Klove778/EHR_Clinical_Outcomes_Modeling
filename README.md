# EHR Clinical Outcomes Modeling

This project uses synthetic FHIR R4 records to compare patient-reported and clinician-rated QIDS assessments across behavioral health encounters. Python loads the source records into PostgreSQL. dbt validates the records and produces two tables in the `marts` schema.

| Table | Grain | Rows in the sample |
| --- | --- | ---: |
| `qids_scores` | One valid assessment per patient, encounter and instrument | 16 |
| `encounter_scores` | One encounter with at least one valid assessment | 10 |

The scoring model calculates questionnaire totals from item responses. It retains standalone Observation totals and excludes Observations that explicitly reference an already scored QuestionnaireResponse. The encounter table reports both scores and their difference when both instruments are available.

## Run locally on Windows

1. Create a dedicated PostgreSQL database named `lifestance_demo`. The loader replaces the contents of its demo tables in `raw_stg` on each refresh.
2. Create a local `.env` in the project root with `PGHOST`, `PGPORT`, `PGDATABASE`, `PGUSER` and `PGPASSWORD`. Use an account that can create schemas and tables.
3. From the repository root, run the following in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe data_pipeline/load_fhir.py
.\dbt.cmd build
```

The build runs four models and 15 tests, including a check for duplicate assessments within a patient, encounter and instrument.

## Data versions

Use the checked-in, unpacked JSON files for the build above. The archived ZIPs, dataset READMEs, `generate_qids.py` and `validate_qids.py` describe earlier examples. Running the generator overwrites the current fixtures with scenarios that include ambiguous encounter references and conflicting scores. The legacy validator expects those scenarios.