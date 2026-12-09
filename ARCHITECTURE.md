# Architecture

The planned Home Assistant domain is `memodechets`. Installable files will
live in `custom_components/memodechets/`, with tests in `tests/`.

| Module | Responsibility |
| --- | --- |
| `api.py` | Asynchronous municipality, zone, and schedule requests using the shared Home Assistant HTTP session. |
| `models.py` | Normalize validated responses to typed collection records and classify paper and cardboard using verified annotations. |
| `config_flow.py` | Guide municipality and zone selection, validate the resulting entry, and report setup errors. |
| `coordinator.py` | Poll once per config entry and share a single normalized schedule across both platforms. |
| `__init__.py` | Refresh before forwarding entry setup to the calendar and sensor platforms. Unload platforms and unsubscribe listeners on entry removal. |
| `calendar.py` | Provide combined and per-type calendars and answer event range queries from the shared schedule. |
| `sensor.py` | Compute the next date and countdown per type from that same schedule and update when the local day changes. |
| `translations/` | Ship `en.json`, `de.json`, `fr.json`, and `it.json` with matching keys. |

## Provider contract

Endpoint URLs, supported automated access, authentication, identifiers,
pagination, rate limits, date coverage, error responses, and annotation values
are pending verification. Record the provider source, verification date, and
fixture coverage here before implementing the API client or classification
rules. The public site is the starting point for provider documentation or
contact. [MEMODéchets](https://www.memodechets.ch/)

Keep raw field names within the API and normalization layers. Normalize
collection types to stable internal keys. Use a verified provider event ID
for deduplication when available, or a composite of verified fields that
preserves distinct same-day collections. Derive config-entry and entity
identities from stable municipality, zone, and collection type identifiers.

## Refresh and dates

Each config entry manages its coordinator lifecycle. Make the first transient
refresh failure retryable through Home Assistant. Treat a valid empty schedule
as a successful snapshot. Route request and payload failures through the
coordinator's update error state so all entities recover on the next success.

Use `Europe/Zurich` for Swiss collection dates and the countdown rollover.
Model all-day events as a start date and an exclusive end date on the
following day. Honor Home Assistant's requested calendar range using event
overlap. A midnight sensor update reads the existing snapshot and makes no
provider request. Release the midnight listener when its entity is removed.

## Packaging

Ship one integration in the standard custom component directory with a
versioned `manifest.json`, config flow, translations, and brand icon. Set
`documentation` to the project README, `issue_tracker` to GitHub issues,
and `codeowners` to `["@hotkeeper"]`. Keep `hacs.json` in the repository
root. Use GitHub's source archive for each tagged release. See the
[Marketplace repository structure](https://contributors.home-assistant.io/marketplace/reference/repository-structure/).
