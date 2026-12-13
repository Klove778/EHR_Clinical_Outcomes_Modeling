SELECT
      patient_id
    , encounter_id
    , form_name
    , COUNT(*) AS assessment_count

FROM {{ ref('qids_scores') }}

GROUP BY patient_id, encounter_id, form_name

HAVING COUNT(*) > 1
