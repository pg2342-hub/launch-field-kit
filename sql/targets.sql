-- One row per prescriber: GIST-drug volume, a tier, and the reason for it.
-- Input: table partd(npi, last_name, first_name, city, state, specialty, generic, claims, benes),
-- one row per prescriber and drug, from Medicare Part D Prescribers by Provider and Drug.
-- Part D hides any prescriber-drug pair under 11 claims, so small prescribers never appear.
WITH per AS (
  SELECT npi,
         any_value(last_name) AS last_name, any_value(first_name) AS first_name,
         any_value(city) AS city, any_value(state) AS state, any_value(specialty) AS specialty,
         sum(claims) FILTER (WHERE lower(generic) LIKE 'ripretinib%')  AS ripretinib,
         sum(claims) FILTER (WHERE lower(generic) LIKE 'sunitinib%')   AS sunitinib,
         sum(claims) FILTER (WHERE lower(generic) LIKE 'imatinib%')    AS imatinib,
         sum(claims) FILTER (WHERE lower(generic) LIKE 'avapritinib%') AS avapritinib
  FROM partd GROUP BY npi
), f AS (
  SELECT *,
         coalesce(ripretinib, 0) AS r, coalesce(sunitinib, 0) AS s,
         coalesce(imatinib, 0) AS i, coalesce(avapritinib, 0) AS a,
         regexp_matches(lower(specialty), 'oncolog|hematolog') AND NOT regexp_matches(lower(specialty), 'surg|pediatric')
           AS onc,
         regexp_matches(lower(specialty), 'nurse practitioner|physician assistant') AS app
  FROM per
)
SELECT npi, last_name, first_name, city, state, specialty, r AS ripretinib, s AS sunitinib, i AS imatinib, a AS avapritinib,
  CASE
    WHEN regexp_matches(lower(specialty), 'pediatric') THEN 'exclude'
    WHEN a > 0 AND r = 0 AND s = 0 THEN 'exclude'
    WHEN (onc OR app) AND (r > 0 OR (s > 0 AND i > 0)) THEN 'A'
    WHEN onc AND s > 0 THEN 'B'
    ELSE 'C'
  END AS tier,
  CASE
    WHEN regexp_matches(lower(specialty), 'pediatric') THEN 'Pediatric practice; the label is for adults'
    WHEN a > 0 AND r = 0 AND s = 0 THEN 'Avapritinib only, likely systemic mastocytosis; not an approved use'
    WHEN (onc OR app) AND r > 0 THEN 'Prescribes ripretinib, which is used only in GIST'
    WHEN (onc OR app) AND s > 0 AND i > 0 THEN 'Prescribes both imatinib and sunitinib, the GIST sequence'
    WHEN onc AND s > 0 THEN 'Sunitinib only; may be kidney cancer volume, confirm GIST patients first'
    WHEN i > 0 AND NOT onc THEN 'Imatinib outside medical oncology, often adjuvant GIST after surgery; refer to the treating oncologist'
    ELSE 'Imatinib only, most often chronic myeloid leukemia; not a GIST signal'
  END AS reason,
  3 * r + 2 * least(s, i) + s AS score
FROM f
ORDER BY CASE tier WHEN 'A' THEN 1 WHEN 'B' THEN 2 WHEN 'C' THEN 3 ELSE 4 END, score DESC, npi;
