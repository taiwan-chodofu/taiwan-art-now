# Per-exhibition location presentation: proposal (documentation only)

Status: proposal. No schema, data, code, identity, order or deploy change is made or authorised by this document.
Origin: GPT2CC request on #168 (comment 7920816062), after #203 and #204.

## 1. Problem

An exhibition row belongs to a venue (`museum`) in `museums_master.json`, but some rows are held elsewhere (the row's free-text `location` says so). Every surface except the detail page still derives place information from the owning venue only.

| Surface | Source today | Effect for an off-site row |
|---|---|---|
| Detail page (`_render_exhibition_detail`) | #203: shows the row's `location` text, hides hours, no geo in JSON-LD; #204: no home CLOSED TODAY badge | Mitigated |
| `/nearby/<id>` | #203: off-site rows skipped; distances are venue-based | Row hidden, not mis-placed |
| Home venue card (`index.html`, `museum-card`) | venue address + weekday hours + `closed_today` + `/nearby/<id>` link | Shows home address/hours above the off-site show (e.g. donnaart) |
| Home client-side "nearby" (`museumCoords`, `haversine`) | venue lat/lng, hours, closed flag | Off-site show counted at the home venue's coordinates |
| `/venue/<id>` | venue header + all its shows | Home address above shows held elsewhere |
| `/discover` (`discover()` in app.py) | `museum_by_id[mid]` for both museum name and region | Region and venue name come from the master only (e.g. fugui/1 listed as 新北 / 鶯歌富貴美術館 although the row says 富貴三義, 苗栗) |
| Region filter / region sections (home) | `region` of the venue | Off-site show appears under the home region |
| Page title / OG text | home venue name | Names the home venue |

## 2. Which parts are presentation, which need real data

- Presentation only (text can be right without any new data): address line, hours line, "this exhibition is held at ..." note, Maps query, JSON-LD Place name, CLOSED TODAY suppression, page title/OG wording.
- Needs validated structured data: region membership (home sections, region filters, Discover region label), coordinates (nearby distance, geolocation "near me", routes), opening hours/closed state at the other place. Free text cannot supply these safely: text parsing can name a street, but cannot validate region, a point on a map, or opening status. This proposal does not infer any of them from free text.

## 3. Option A: mitigate with existing `location` text, mark region/distance as unknown

Idea: where the existing detector (`scripts/offsite_location.py`) reports off-site, change presentation only.

- Home card / venue page / Discover / title: show the row's `location` text instead of the home address; hide the home hours line and home CLOSED badge for that row; Discover shows the venue name only if clearly labelled as the owning venue, otherwise the location text, and shows no region chip (or a neutral "location varies" chip).
- Nearby / geolocation / region filter: off-site rows are excluded from distance and region-based features (already true for `/nearby`), and flagged in a result note rather than silently dropped.
- No new fields. Cost: small, template/app logic only. Limits: relies on the detector (documented limits: same street+number in another city is not distinguished; `112之3` vs `112之4` compare equal; English-only and Chinese-numeral addresses not parsed). A missed row falls back to today's behaviour, never to a worse one. Off-site rows cannot take part in region filters or distance features at all.

## 4. Option B: explicit optional per-exhibition venue override

Optional object on a row in `manual_exhibitions.json`; absent means "held at the owning venue" (current behaviour, zero migration for existing rows):

```json
"venue_override": {
  "name": {"zh": "...", "en": "...", "ja": "..."},
  "address": {"zh": "...", "en": "...", "ja": "..."},
  "region": "miaoli",
  "lat": 24.0, "lng": 120.0,
  "hours": {"zh": "...", "en": "...", "ja": "..."}
}
```

- Every key optional. Missing `region` or coordinates means "unknown": the row is excluded from region sections/filters/distance but still listed under its owning venue, labelled with the override name/address if present. Missing `hours` means hours are hidden (never inherited from the home venue). Opening status is never inferred, `closed_today` is only computed from an override `closed_days` if the owner supplies it (not proposed in the first version).
- `museum` ownership, stable keys, identities, list indices and the onsite master data stay unchanged; the override only changes what is displayed and which place feeds region/distance.
- Validation: `region` must be a key of `regions`; lat/lng must be in Taiwan bounds and both present or both absent; address non-empty if name present. The validator reports overrides that contradict the detector (override present but row detected on-site, or the reverse) as notes, not errors.

## 5. What each option can and cannot deliver

| Capability | A | B |
|---|---|---|
| Right address/location text on home, venue, detail, Discover | yes (text) | yes |
| Hide home hours / home CLOSED badge | yes | yes |
| Correct region label and region filter | no (excluded) | yes, if `region` supplied |
| Correct nearby distance / geolocation / route | no (excluded) | yes, if coordinates supplied |
| Correct opening hours at the other place | no (hidden) | only if supplied |
| Requires new schema / data work | no | yes (owner decision, per-row data entry) |
| Risk of wrong data | none added | wrong values if entered wrongly; mitigated by validation and by leaving fields unknown |

## 6. Surface-by-surface behaviour (recommended target)

- Home card: unchanged for on-site shows. For an off-site show, the show line carries its own location text; the venue-level address/hours stay on the card as the owner's data. The venue-level nearby link keeps its meaning (distance to the owning venue) and is labelled so.
- Venue page: header unchanged; each off-site show shows its location text beneath the title.
- Discover: label region only when known (B) or omit the chip (A); never show the owning venue's region for an off-site row.
- Detail: as shipped in #203/#204; with B, JSON-LD may add geo from the override when validated.
- Nearby / client-side nearby / region filter: off-site rows excluded unless B supplies the needed field.
- Structured metadata (JSON-LD, OG): Place name = override name or location text; no venue address, no geo unless validated.

## 7. Bounded migration candidates

Rows currently detected off-site on main: donnaart x2, tav, chinigallery, ttam, tnnua, yistar, fugui (8 of 193 at the time of #203). Only these would need an override if B is adopted; 53 rows have no `location` and cannot be classified, so they stay on-site by default. No bulk migration; rows are added one at a time with owner-validated values.

## 8. Residual limitations (both options)

- Detector: documented limits above; a miss reverts to current behaviour.
- Cross-surface: any new surface that reads `museum_by_id` directly will repeat the problem; the shared helper is the single place to extend.
- Saved states (favourites/visited) key on stable keys, which this change does not touch.

## 9. Recommendation

Adopt A first as a small code-only change if the owner wants the remaining wrong-address surfaces fixed quickly (home card line, venue page, Discover chip), since it needs no data. Consider B only if region filtering or distance for those 8 rows matters; it needs an explicit owner decision and validated values per row.
