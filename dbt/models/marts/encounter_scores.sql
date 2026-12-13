WITH scores AS (
    SELECT
          E.id AS encounter_id
        , MAX(QS.form_date) AS form_date
        , E.patient_id
        , MAX(CASE
            WHEN QS.form_name = 'QIDS-SR16 (Self-Report)'
            THEN QS.form_score
          END) AS sr_score
        , MAX(CASE
            WHEN QS.form_name = 'QIDS-C16 (Clinician-Rated)'
            THEN QS.form_score
          END) AS c_score

    FROM {{ source('raw_stg', 'encounter') }} AS E

    INNER JOIN {{ ref('qids_scores') }} AS QS
        ON E.id = QS.encounter_id
        AND E.patient_id = QS.patient_id

    GROUP BY E.id, E.patient_id
)

SELECT
      encounter_id
    , form_date
    , patient_id
    , sr_score
    , c_score
    , c_score - sr_score AS c_minus_sr_score
    , ABS(c_score - sr_score) AS absolute_score_difference
    , CASE
    WHEN sr_score IS NOT NULL
        AND c_score IS NOT NULL
    THEN 'Y'
    ELSE 'N'
  END AS is_paired

FROM scores