SELECT
      O.id AS observation_id
    , O.patient_id
    , O.encounter_id
    , CASE
        WHEN O.observation_code = 'qids-sr16-total' THEN 'QIDS-SR16 (Self-Report)'
        WHEN O.observation_code = 'qids-c16-total' THEN 'QIDS-C16 (Clinician-Rated)'
      END AS form_name
    , O.effective_at AS form_date
    , O.value_integer AS form_score
    , O.derived_from
    , O.status
    , CASE
        WHEN O.status IN ('final', 'amended', 'corrected')
            AND O.value_integer IS NOT NULL
            AND O.value_integer BETWEEN 0 AND 27
        THEN 'Y'
        ELSE 'N'
      END AS is_valid

FROM {{ source('raw_stg', 'observation') }} AS O

WHERE O.observation_code IN ('qids-sr16-total', 'qids-c16-total')
