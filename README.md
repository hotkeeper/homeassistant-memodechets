# MEMODéchets for Home Assistant

Custom integration for Swiss MEMODéchets waste collection schedules.
Choose a municipality and collection zone in Home Assistant to see upcoming
household collections in read-only calendars and use next-date and countdown
sensors in automations.

## Install through Home Assistant Marketplace

This method requires Home Assistant 2026.11 or later and a public GitHub
repository. If this repository is private, follow the
[local installation steps](#local-installation).

1. Open **Settings → Marketplace** and select **Add from link**.
2. Connect GitHub if prompted. Copy this repository URL into the link field:

   ```text
   https://github.com/hotkeeper/homeassistant-memodechets
   ```

   GitHub displays a copy button on the code block. Select **Add** after
   entering the URL. If Marketplace asks for a type, choose **Integration**.
3. Open **MEMODéchets** in Marketplace and select **Install**.
4. Under **Settings → Devices & services**, select **Add integration** and
   search for **MEMODéchets**. Choose your municipality, zone, and collection
   filters.

[Marketplace custom repository documentation](https://www.home-assistant.io/integrations/marketplace/#custom-repositories)

## Local installation

1. Copy `custom_components/memodechets` into the `custom_components`
   folder of your Home Assistant configuration.
2. Restart Home Assistant 2026.11 or later. Under **Settings → Devices &
   services**, select **Add integration** and search for **MEMODéchets**.
3. Choose your municipality and collection zone, then select which
   collection types to hide and which paper and cardboard annotations to include.

The connector uses the public MEMODéchets calendar website and refreshes once
a day per zone. Only locations with a supported public calendar page appear
in setup. Provider confirmation and a Marketplace catalog listing are pending.

## Change your municipality, zone, or filters

In **Settings → Devices & services → MEMODéchets**, open the three-dot menu
for your configured entry and select **Reconfigure**. For Düdingen, choose
**Düdingen** first, then select the calendar that serves your address. The
provider lists **Zone 2**, **Zone 3**, **Zone 4**, and **Zonen 1 - 4**.
[Düdingen's published zone list](https://www.memodechets.ch/Commune/Dudingen)

Switching zones changes the zone-specific entities. Review any automations
that reference the previous zone's entities.

## Project links

- [Requirements](REQUIREMENTS.md)
- [Architecture](ARCHITECTURE.md)
- [Contributing and release checklist](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)
- [GitHub issues](https://github.com/hotkeeper/homeassistant-memodechets/issues)
- [GitHub releases](https://github.com/hotkeeper/homeassistant-memodechets/releases)

Licensed under the [MIT License](LICENSE).
