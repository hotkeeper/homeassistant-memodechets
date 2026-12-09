# Architecture

The Home Assistant domain is `memodechets`. Its schedule model and entity
platforms live in `custom_components/memodechets/`, with tests in `tests/`.
The integration manifest enables the Home Assistant config flow. The live
connector uses the public website endpoints verified below for local use.

| Module | Responsibility |
| --- | --- |
| `api.py` | Asynchronous municipality, zone, and schedule requests using the shared Home Assistant HTTP session. |
| `models.py` | Store typed household collection records, deduplicate occurrences, and find the next collection. |
| `locations.py` | Parse the French location index and extract schedule references from calendar pages. |
| `schedule.py` | Parse German calendar JSON, classify annotated paper and cardboard, and normalize collection dates. |
| `config_flow.py` | Guide municipality and zone selection, validate the resulting entry, and report setup errors. |
| `coordinator.py` | Poll once per config entry and share a single normalized schedule across both platforms. |
| `__init__.py` | Refresh before forwarding entry setup to the calendar and sensor platforms. Unload platforms and unsubscribe listeners on entry removal. |
| `calendar.py` | Provide combined and per-type calendars and answer event range queries from the shared schedule. |
| `sensor.py` | Compute the next date and countdown per type from that same schedule and update when the local day changes. |
| `translations/` | Ship `en.json`, `de.json`, `fr.json`, and `it.json` with matching keys. |

## Provider contract

On 2026-12-09, an unauthenticated GET to `/Main/Tournees/4167` with
`__Language__=DE`, `start=2026-11-30`, and `end=2027-01-11` returned
HTTP 200 and a JSON array. The same date range returned JSON with and
without the browser's `_` query parameter.
[Observed schedule request](https://www.memodechets.ch/Main/Tournees/4167?__Language__=DE&start=2026-11-30&end=2027-01-11)

The observed records have `title`, `start`, `TypeDechetId`, `imageurl`,
and `annotation` fields. The `start` values have a UTC suffix and use a
space between the date and time. An annotation can be text, an empty string,
or null. The response includes holiday entries with `TypeDechetId: 0`,
including dates outside the requested range.

For schedule `4167`, both paper and cardboard collection kinds have
`TypeDechetId: 11` and the same title. The German annotation distinguishes
`Altpapier + Karton (Haushalte)` from
`Kartonspezialabfuhr (Industrie + Gewerbe)`.

On 2026-12-09, the public site's autocomplete loaded `/FR/Cities.json`,
an array of entries with `Name`, `Url`, and `MetaDatas`. Delémont's two
zone entries have the same `MetaDatas` and different URLs. Each zone's
calendar page configures its own schedule ID in FullCalendar (`4299` and
`4300`). The Givisiez calendar points to `4178`.
[Public municipality list](https://www.memodechets.ch/FR/Cities.json)
[Delémont Zone 1 calendar](https://www.memodechets.ch/MemoDechets/Calendrier/Delemont-Zone-1-Ville-et-Bellerive)
[Delémont Zone 2 calendar](https://www.memodechets.ch/MemoDechets/Calendrier/Delemont-Zone-2-Gare)

The published license terms cover municipalities and waste operators.
The site's robots file disallows `/admin/`. The material reviewed gives
no explicit third-party polling terms or limits for the public JSON
routes. Long-term identifier stability, localized annotations, date-boundary
semantics, pagination, and the provider's error contract remain open.
The offline fixture `tests/fixtures/tournees_de.json` contains representative
public records for the two paper/cardboard annotations, organic waste, and
a holiday. Location tests cover the observed `/MemoDechets/<slug>` entries.
The index also contains `/Commune/<slug>` entries, such as Düdingen, whose
linked page did not expose a calendar in the spot check.
[Provider license terms](https://www.memodechets.ch/Licenceutilisateur)
[MEMODéchets contact](https://www.memodechets.ch/Contact)

A live connector smoke test on 2026-12-09 loaded 212 municipality groups
and produced 8 household collection events for Givisiez in the requested
window. Coverage depends on the dates published for each zone.

Keep raw field names and annotation filtering in the provider adapter.
Store the selected type 11 annotations in the zone's config entry as a list
of strings. Setup will offer nonblank type 11 annotations from the selected
zone, excluding known industrial cardboard. Preselect the verified household
annotation when present. Pass the saved list
as `paper_annotations` to `parse_schedule` for each refresh. Save excluded
collection types as a list of numeric IDs and pass it as `excluded_type_ids`.
The whole-type exclusion takes precedence over annotation selection. Both
filters run before the schedule is shared by the combined calendar and the
per-type calendars and sensors.

The config flow and coordinators share a client backed by Home Assistant's
managed HTTP session. The zone's published URL slug is the config-entry
unique ID. Each refresh resolves the current schedule ID from the zone
calendar page so the saved entry can follow a provider schedule change.

Provide the schedule with stable household type keys and occurrence IDs.
Derive occurrence IDs from a verified provider event ID or from fields that
distinguish same-day collections. Supply supported types even when the
schedule has no dates for them. Derive config-entry identities from stable
municipality and zone identifiers. Entity identities use the entry unique ID
and their collection type key.

## Refresh and dates

Each config entry refreshes once a day. Each refresh makes two read-only
requests and covers 30 days of history and up to a year of upcoming dates.
Requests time out after 15 seconds. An HTTP 429 honors `Retry-After` across
all zones for the instance, with a one-day fallback when the header is
missing or invalid. A first-refresh failure uses Home Assistant's retry
path. A valid empty schedule clears collection dates while keeping existing
types available. The setup preview's included types are saved so they can
also load during an empty period. Newly published types get their own
entities on refresh.

Use `Europe/Zurich` for countdown calculations and rollover. Keep collection
dates as date-only all-day calendar events with an exclusive end date on the
following day. Home Assistant interprets the calendar's all-day boundaries in
its configured timezone. A Swiss midnight sensor update reads the existing
snapshot without polling and its listener is cancelled when the entity is
removed.

## Packaging

Ship one integration in the standard custom component directory with a
versioned `manifest.json`, config flow, translations, and brand icon. Set
`documentation` to the project README, `issue_tracker` to GitHub issues,
and `codeowners` to `["@hotkeeper"]`. Keep `hacs.json` in the repository
root. Use GitHub's source archive for each tagged release. See the
[Marketplace repository structure](https://contributors.home-assistant.io/marketplace/reference/repository-structure/).
