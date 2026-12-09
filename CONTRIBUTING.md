# Contributing

Use Linux or WSL with Python 3.14.2 or later in the 3.14 series for the Home
Assistant test environment. CI uses Python 3.14 and targets the initial
Marketplace compatibility baseline, Home Assistant 2026.11.0.

```sh
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install --group dev
```

Once the integration and tests are present, run these commands from the
repository root.

```sh
python -m ruff check .
python -m ruff format --check .
python -m mypy custom_components tests
python -m pytest
```

Use sanitized fixtures and simulated failures in tests. Record verified
provider behavior in [ARCHITECTURE.md](ARCHITECTURE.md) and user-facing changes
under **Unreleased** in [CHANGELOG.md](CHANGELOG.md). Report bugs through
[GitHub issues](https://github.com/hotkeeper/homeassistant-memodechets/issues).

## Release checklist

1. Recheck the provider access terms and current Marketplace packaging,
   compatibility, and validation requirements. Confirm the oldest supported
   Home Assistant version in `hacs.json` against test results.
   [Marketplace release guide](https://contributors.home-assistant.io/marketplace/guides/releases/)
2. Update the manifest's version and add a changelog heading of the form
   `## [0.1.0] - YYYY-MM-DD`. Ensure CI, Hassfest, and HACS validation pass
   without ignored checks. Test a Marketplace custom-repository install,
   config flow, entity behavior, and upgrades when an earlier version exists.
3. Create and push a matching version tag such as `0.1.0`. After the tag
   workflows pass, publish a full GitHub release from that tag with
   user-facing notes. The source archive contains the integration.
   [GitHub releases](https://github.com/hotkeeper/homeassistant-memodechets/releases)
4. For catalog listing, enable issues and set a repository description and
   topics. Submit the integration using the current catalog process once the
   release and both validation runs are available.
   [Marketplace catalog guide](https://contributors.home-assistant.io/marketplace/guides/catalog/)
