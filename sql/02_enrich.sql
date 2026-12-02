-- The top live source for each company's careers page, with its URL kept beside the value.
CREATE OR REPLACE TABLE `my-project.crm.company_careers` AS
WITH found AS (
    SELECT
        c.company_name,
        `my-project.specstream.web_search`(CONCAT(c.company_name, ' careers page'), 3) AS result
    FROM `my-project.crm.companies` AS c
)

SELECT
    company_name,
    JSON_VALUE(result, '$.sources[0].url') AS careers_url,
    JSON_VALUE(result, '$.sources[0].snippet') AS snippet,
    JSON_VALUE(result, '$.price_usd') AS price_usd
FROM found;

-- One cited answer per row: the value and the page that states it.
WITH answered AS (
    SELECT
        c.company_name,
        `my-project.specstream.web_answer`(CONCAT('Where is ', c.company_name, ' headquartered?')) AS a
    FROM `my-project.crm.companies` AS c
)

SELECT
    company_name,
    JSON_VALUE(a, '$.value') AS headquarters,
    JSON_VALUE(a, '$.page') AS source_page
FROM answered;

-- Every source of one search, as rows.
SELECT
    JSON_VALUE(s, '$.rank') AS source_rank,
    JSON_VALUE(s, '$.title') AS title,
    JSON_VALUE(s, '$.url') AS url
FROM UNNEST(JSON_QUERY_ARRAY(`my-project.specstream.web_search`('bigquery remote functions pricing', 5), '$.sources')) AS s;
