# Requirements

## Provider data and setup

- Verify the public MEMODéchets lookup and schedule responses for local
  development. Confirm provider support, automated access terms, and rate
  limits before publishing.
- Retrieve JSON asynchronously through Home Assistant's managed HTTP session.
  Apply request timeouts and honor rate-limit responses. Use one scheduled
  refresh per zone per day for local testing pending verified provider limits.
- Configure the integration through the Home Assistant UI. Select a
  municipality, then select a collection zone from the zones offered for that
  municipality. Persist stable identifiers and prevent duplicate entries for
  the same municipality-zone pair. Surface lookup and validation failures in
  the config flow.
- During zone setup, let users choose which annotations to include for waste
  type 11 (paper and cardboard). Preselect the verified household annotation
  when it is present. An empty selection disables type 11 for that zone.
- Let users exclude entire collection types during zone setup using provider
  labels. Save their numeric type identifiers. An excluded type appears in
  neither the combined calendar nor any per-type calendar or sensor.

## Collections and entities

- Use the provider annotation to distinguish household paper from industrial
  cardboard when they share a source category. Include confirmed household
  paper and exclude known industrial cardboard from household entities.
  Match complete annotations without regard to case or repeated whitespace.
  Exclude type 11 events with a missing, blank, or unselected annotation.
- Expose one combined read-only calendar per entry and one read-only calendar
  per supported household collection type available in the selected zone.
  Represent date-only collections as all-day events. Preserve multiple
  distinct collections on the same date and return events in chronological
  order.
- Expose a next collection date and a countdown in whole days for each
  supported collection type available in the zone. Use the Swiss collection
  date, so a collection today has a countdown of zero. Recalculate at Swiss
  local midnight and whenever refreshed data changes the next collection. A
  successful schedule with no upcoming collection yields an unknown value.
  A failed refresh yields unavailable entities that recover on success.
- Provide English, German, French, and Italian translations for config-flow
  forms, errors, abort reasons, entity names, and integration-defined
  collection labels. Preserve municipality and zone names supplied by the API.

## Verification and distribution

- Cover parsing, filtering, dates, deduplication, config-entry setup and unload,
  calendar range queries, sensor rollover, and recovery with unit and Home
  Assistant integration tests. Include mocked empty schedules, malformed JSON,
  missing annotations, timeouts, rate limiting, and HTTP errors.
- Check formatting and lint with Ruff, types with mypy, and behavior with
  pytest in GitHub Actions. Validate the implemented integration with Hassfest
  and HACS, then smoke-test Marketplace installation, setup, and updates.
- Verify the current Marketplace requirements before implementation decisions
  that affect distribution and again before release or catalog submission.
  Use GitHub Releases with a versioned manifest and user-facing changelog.
