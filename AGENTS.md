# Instructions for Codex

<!-- postman-cli:installation:start -->
Postman CLI is installed on this device, and can be used for API Engineering work.
<!-- postman-cli:installation:end -->

Read [REQUIREMENTS.md](REQUIREMENTS.md) and [ARCHITECTURE.md](ARCHITECTURE.md)
before changing integration behavior. Follow the test and release instructions
in [CONTRIBUTING.md](CONTRIBUTING.md).

## Verify the provider before implementing

- Verify the public MEMODéchets routes with representative read-only
  responses before using them for local development. Confirm provider
  support, automated access terms, and rate limits from documentation or
  correspondence before publishing.
- Record the verified URLs, parameters, authentication, limits, schema, and
  observed error behavior in the architecture document. Verify municipality
  and zone identifiers, date coverage, and the exact annotation semantics for
  household paper and industrial cardboard. Record the source and date checked.
- Turn representative responses into sanitized test fixtures. Treat
  unconfirmed endpoint details and annotation values as open questions.
- Verify the Home Assistant config-flow, entity, translation, and compatibility
  APIs against the versions the integration targets.

## Verify distribution before publishing

- Check the current
  [Marketplace integration guide](https://contributors.home-assistant.io/marketplace/guides/integrations/),
  [validation requirements](https://contributors.home-assistant.io/marketplace/reference/validation/),
  and [catalog requirements](https://contributors.home-assistant.io/marketplace/guides/catalog/).
  Verify the release layout and minimum Home Assistant version against them.
- Use [the project repository](https://github.com/hotkeeper/homeassistant-memodechets)
  for documentation and [its issue tracker](https://github.com/hotkeeper/homeassistant-memodechets/issues)
  for bug reports. Use `@hotkeeper` in the future integration manifest's
  `codeowners` field, based on the repository owner.
- Keep tests deterministic and mock provider traffic. Run Ruff, mypy, pytest,
  Hassfest, and HACS validation as applicable and report the checks run.
- Before publishing, check provider access terms again and complete the
  release checklist. Publishing a GitHub release and submitting to the catalog
  require maintainer authorization.
