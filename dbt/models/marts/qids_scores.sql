WITH domain_groups AS (
    SELECT
        QRI.questionnaire_response_id
        , QRI.patient_id
        , QRI.encounter_id
        , QRI.questionnaire_id
        , CASE
            WHEN QRI.questionnaire_id = 100024 THEN 'QIDS-SR16 (Self-Report)'
            WHEN QRI.questionnaire_id = 100025 THEN 'QIDS-C16 (Clinician-Rated)'
            ELSE 'Unknown form'
          END AS form_name
        , QRI.authored AS form_date
        , QRI.answer_integer AS score
        , CASE
            WHEN CAST(QRI.link_id AS integer) BETWEEN 1 AND 4 THEN 1
            WHEN CAST(QRI.link_id AS integer) BETWEEN 6 AND 9 THEN 2
            WHEN CAST(QRI.link_id AS integer) BETWEEN 15 AND 16 THEN 3
            ELSE CAST(QRI.link_id AS integer)
          END AS domain_id

    FROM {{ source('raw_stg', 'questionnaire_response_item') }} AS QRI

    INNER JOIN {{ ref('stg_questionnaire_validation') }} AS QR
        ON QR.id = QRI.questionnaire_response_id

    WHERE QR.is_valid = 'Y'
        AND QRI.questionnaire_id IN (100024, 100025)

), domain_scores AS (
    SELECT
        questionnaire_response_id
        , patient_id
        , encounter_id
        , questionnaire_id
        , form_name
        , form_date
        , domain_id
        , MAX(score) AS domain_score

    FROM domain_groups

    GROUP BY
        questionnaire_response_id
        , patient_id
        , encounter_id
        , questionnaire_id
        , form_name
        , form_date
        , domain_id

), questionnaire_scores AS (
    SELECT
          CAST(questionnaire_response_id AS text) AS source_id
        , patient_id
        , encounter_id
        , form_name
        , form_date
        , SUM(domain_score) AS form_score
        , 'QuestionnaireResponse' AS source_type

    FROM domain_scores

    GROUP BY
        questionnaire_response_id
        , patient_id
        , encounter_id
        , questionnaire_id
        , form_name
        , form_date

), observation_scores AS (
    SELECT
          CAST(O.observation_id AS text) AS source_id
        , O.patient_id
        , O.encounter_id
        , O.form_name
        , O.form_date
        , O.form_score
        , 'Observation' AS source_type

    FROM {{ ref('stg_qids_observations') }} AS O

    WHERE O.is_valid = 'Y'

        AND NOT EXISTS (
            SELECT 1
            FROM questionnaire_scores AS Q
            WHERE CONCAT('QuestionnaireResponse/', Q.source_id) = ANY(O.derived_from)
        )

), combined_scores AS (
    SELECT * FROM questionnaire_scores

    UNION ALL

    SELECT * FROM observation_scores
)

SELECT
      CONCAT(source_type, '_', source_id) AS qids_score_id
    , source_id
    , patient_id
    , encounter_id
    , form_name
    , form_date
    , form_score
    , source_type

FROM combined_scores
