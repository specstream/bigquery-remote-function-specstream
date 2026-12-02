-- Replace my-project, the region and the endpoint with yours (see README, step 3).
-- The linter (SQLFluff 4.5) has no grammar for REMOTE WITH CONNECTION yet, hence each noqa.
CREATE SCHEMA IF NOT EXISTS `my-project.specstream` OPTIONS (location = 'US');

CREATE OR REPLACE FUNCTION `my-project.specstream.web_search`(q STRING, num INT64)  -- noqa: PRS
RETURNS JSON
REMOTE WITH CONNECTION `my-project.us.specstream_conn`
OPTIONS (
    endpoint = 'https://us-central1-my-project.cloudfunctions.net/specstream',
    user_defined_context = [("mode", "search")],
    max_batching_rows = 50
);

CREATE OR REPLACE FUNCTION `my-project.specstream.web_answer`(q STRING)  -- noqa: PRS
RETURNS JSON
REMOTE WITH CONNECTION `my-project.us.specstream_conn`
OPTIONS (
    endpoint = 'https://us-central1-my-project.cloudfunctions.net/specstream',
    user_defined_context = [("mode", "answer")],
    max_batching_rows = 50
);

CREATE OR REPLACE FUNCTION `my-project.specstream.read_page`(url STRING, query STRING)  -- noqa: PRS
RETURNS JSON
REMOTE WITH CONNECTION `my-project.us.specstream_conn`
OPTIONS (
    endpoint = 'https://us-central1-my-project.cloudfunctions.net/specstream',
    user_defined_context = [("mode", "extract")],
    max_batching_rows = 20
);
