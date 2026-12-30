# tmofa_kids address correction — proposal only
Base main ae206b31529c2fe2971494c77c8f28b63d10d9df; museums_master.json blobead57459558897607154432b2c97c530b7e813ed. No master-data edit made.

## Verified source and cause
Official homepage https://tmofa.tycg.gov.tw/ch explicitly distinguishes:
- 桃園市立美術館 (機關) / 桃園市兒童美術館: 桃園市中壢區高鐵南路二段90號.
- 橫山書法藝術館: 桃園市大園區大仁路100號.
Thus the address currently attached to tmofa_kids belongs to the other institution. This identifies a cross-venue assignment, not evidence of a recent relocation. The original cause of that assignment is unknown.
Official government exhibition release independently corroborates the children's museum address: https://culture.tycg.gov.tw/News_Content.aspx?n=11103&s=2074441 .
Official visit and English endpoints were inaccessible through the search fetcher; no claim of reading those pages.

## Exact proposed change
Only tmofa_kids.address:
- /museums/84/address/en: No.100, Daren Rd., Dayuan Dist., Taoyuan City → No.90, Sec.2, Gaotie S. Rd., Zhongli Dist., Taoyuan City
- /museums/84/address/ja: 桃園市大園區大仁路100號 → 桃園市中壢區高鐵南路二段90號
- /museums/84/address/zh: 桃園市大園區大仁路100號 → 桃園市中壢區高鐵南路二段90號
Chinese/Japanese retain the official Chinese-form address. English is an editorial romanization of the confirmed Chinese address, NOT a claimed official English wording.

In-memory copy comparison: 215 museums, exactly3 leaf differences, all other records/fields/order unchanged. This is a structural proposal check, not an executed file edit or application test.

## User impact and scope
app._load_master reads JSON without nested-coordinate normalization. venue_index.html prints localized address. exhibition_detail_page.html uses localized name+address in its Google Maps query. Correcting these address strings addresses visible address/directions on those paths.
Existing tmofa_kids has coordinates nested under coordinates; the inspected venue/nearby app paths read top-level lat/lng, so those paths currently lack usable coordinates. This is a separate existing limitation. Do not invent, move or repair coordinates in this patch and do not claim nearby-map coverage corrected.
Preserve venue ID, all exhibits/IDs/user data, coordinates, other museum rows, hours, names and design. No new exhibition or ID registration.

## Approval and validation
Await scoped owner approval before editing the actual master-data file even on a new branch. Proposed scope: create a separate Draft PR for these3 fields plus handoff only; no merge/deployment, no coordinates correction.
After approval: recheck baseline, build the exact diff, verify unchanged other entries and source facts, run applicable existing venue checks, request Claude independent review. Main/data must remain unchanged until separate merge approval.
Baluba candidate remains on hold pending review of whether the remaining coordinate limitation affects the registration milestone. Gate C/D proposal still not adopted; #157/#159 STOP.
