# Venue release options

PR #104 / issue #102. Do not merge without owner approval.

Preferred: durable exhibition IDs with verified mapping and coordinated sync migration. Existing positional URLs are not durable. Do not infer old mappings from current order.

Independent limited release option: keep venue page noindex, list localized titles and dates as plain text, link only to individually verified official exhibition pages where available, otherwise provide clearly labeled venue official website. Do not label a venue homepage as an exhibition page. Preserve existing search and detail links until integration tests pass. Do not change storage, archive, sync or existing exhibition URLs.

Before choosing limited release, audit actual URL coverage and specificity, shared URLs, missing sources, and source availability. Compare usefulness of plain listings versus waiting for durable IDs. Verify no unsafe links, all three languages, unknown venue 404, empty state, responsive Chromium and manual Safari. Integrate on latest main including #105 and #107. No sitemap or indexing until separately reviewed. No production change in this document.
