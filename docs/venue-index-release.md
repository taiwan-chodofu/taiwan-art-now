# Venue index release gates (PR #104)

- Keep draft and noindex until explicit release approval.
- Current route uses positional exhibition URLs. A changed snapshot can resolve the same URL to a different exhibition. Do not treat these as durable links. Before release, resolve #102 or remove positional links and provide verified official links with clear labels; do not silently guess identity.
- Verify actual source availability and distinguish no listed records from confirmed absence. Do not claim all venues have been officially checked.
- Validate actual detail/search links in all languages, preserve external maps and official links.
- Run Python and responsive Chromium tests; verify Safari/iOS manually. Confirm long titles, keyboard focus, touch targets and dark mode. Browser tests use synthetic records and fallback fonts.
- Review combined #103 and #104 template changes and run both suites on the combined revision.
- No storage, history, sync, archive, sitemap or production data changes in this PR.
- Before indexing, verify venue metadata, language URLs, canonical strategy and coverage. No automatic sitemap inclusion.
- After approved deployment, smoke-test a small set of known venues and an unknown ID. Roll back the release if links resolve incorrectly.
