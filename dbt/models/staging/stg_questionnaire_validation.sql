WITH  INVALID_QRI AS(

SELECT

questionnaire_response_id

FROM   {{ source('raw_stg', 'questionnaire_response_item') }} AS QRI

WHERE answer_integer IS NULL OR answer_integer NOT BETWEEN 0 AND 3

)

SELECT DISTINCT

QR.*
, CASE WHEN QR.status = 'completed'
       AND QRI.questionnaire_response_id IS NULL
       THEN 'Y' ELSE 'N' END AS is_valid

FROM   {{ source('raw_stg', 'questionnaire_response') }} AS QR

LEFT JOIN INVALID_QRI QRI
ON QRI.questionnaire_response_id =  QR.id
