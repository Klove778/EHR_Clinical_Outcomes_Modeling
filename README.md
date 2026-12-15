# EHR Clinical Outcomes Modeling

**Purpose:**

To familiarize myself with some of the complexities and common pitfalls of building data models for analysis of clinical assessments. 
  
**Simulated Request:**

“We would like to understand how closely patient-reported depression severity aligns with clinician-assessed depression severity. Please construct a longitudinal dataset comparing QIDS-SR and QIDS-C assessments for patients receiving behavioral health treatment, allowing us to examine discrepancies and how those discrepancies change over time.”

**Approach:**

I used Codex to source and load synthetic EHR data using FHIR standards. I prompted it to purposefully introduce commonly found wrinkles in EHR assessment data that I would have to account for. I used dbt to conduct the data modelling with a local PostgreSQL database.  

Some of the challenges I worked through included:

  - Assessments that do not have a completed status
  - Combining assessments from disparate sources
  - Ensuring no duplicate assessments were present
  - Assessment scoring and pairing



**End Products:**

### `qids_scores`

**Purpose** — Combines scores calculated from questionnaire responses with standalone Observation totals. Each assessment retains its source, and explicitly linked duplicates are counted once.

**Grain** — One row per patient, encounter, and QIDS instrument with a valid score.

**CSV preview**

| qids_score_id | source_id | patient_id | encounter_id | form_name | form_date | form_score | source_type |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Observation_100015 | 100015 | 100001 | 100009 | QIDS-SR16 (Self-Report) | 2025-01-06 08:05:00-06:00 | 6 | Observation |
| Observation_100016 | 100016 | 100001 | 100010 | QIDS-SR16 (Self-Report) | 2025-02-17 08:05:00-06:00 | 4 | Observation |
| Observation_100017 | 100017 | 100001 | 100010 | QIDS-C16 (Clinician-Rated) | 2025-02-17 08:25:00-06:00 | 3 | Observation |
| QuestionnaireResponse_100026 | 100026 | 100001 | 100011 | QIDS-SR16 (Self-Report) | 2025-03-17 09:05:00-05:00 | 9 | QuestionnaireResponse |
| QuestionnaireResponse_100027 | 100027 | 100001 | 100011 | QIDS-C16 (Clinician-Rated) | 2025-03-17 09:25:00-05:00 | 5 | QuestionnaireResponse |

[View the full qids_scores.csv](qids_scores.csv) (16 rows)

### `encounter_scores`

**Purpose** — Places patient and clinician scores side by side to track how their ratings differ over time. When both scores are available, the mart reports the clinician score minus the patient score and the absolute difference.

**Grain** — One row per encounter with at least one valid QIDS score.

**CSV preview**

| encounter_id | form_date | patient_id | sr_score | c_score | c_minus_sr_score | absolute_score_difference | is_paired |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100009 | 2025-01-06 08:05:00-06:00 | 100001 | 6 |  |  |  | N |
| 100010 | 2025-02-17 08:25:00-06:00 | 100001 | 4 | 3 | -1 | 1 | Y |
| 100011 | 2025-03-17 09:25:00-05:00 | 100001 | 9 | 5 | -4 | 4 | Y |

[View the full encounter_scores.csv](encounter_scores.csv) (10 rows)
