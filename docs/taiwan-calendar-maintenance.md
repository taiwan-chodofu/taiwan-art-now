# Taiwan calendar maintenance

Source: https://data.gov.tw/dataset/14718 (DGPA). Use standard CSV, not Google calendar format.
2026 and 2027 source review: Actions 46227060318; regression, coverage and editorial checks at 66a4d7c: 46227207912, 46227207913, 46227207907.

Release scope: 2026 corrections and 2027 date coverage, Taiwan UTC+8 rollover, existing closure precedence, monthly coverage guard. No venue opening is guaranteed by government holidays. Preserve legacy 2026-12-31 exception for compatibility; it is not a public holiday.

Annual process: by September obtain next-year official CSV, validate all dates using scripts/validate_holiday_csv.py, compare named holidays and weekday holidays with app.py mapping, review substitute labels and revisions, add new year without deleting historical data, run CI, review PR before merge. Monthly guard checks next year from September; scheduled execution requires default-branch merge. Verify notification settings separately.

Future work: discover official standard CSV links automatically; reject missing/ambiguous links, validate before generating a review-only PR, do not auto-merge. Preserve last verified calendar on failure. Test live source discovery and revised-year ambiguity before enabling automation.

Release gate: confirm latest CI and explicit owner approval; smoke-test home, detail and nearby after deployment. Roll back via revert if regression.
