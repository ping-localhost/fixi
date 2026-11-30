# Home Assistant Fixi Integration

Requires Home Assistant 2026.11 or newer. Fixi creates a sensor for each nearby
report using its undocumented website API, which may change without notice.

## Install the integration

<!-- ha-marketplace:exclude-start -->
Open **Settings → Marketplace** and search for **Fixi**. If it is not in the
catalog, select **Add from link** and enter `ping-localhost/fixi`, then install
the repository. See the [Marketplace documentation][marketplace].
<!-- ha-marketplace:exclude-end -->

After installation, open **Settings → Devices & services → Add integration**,
search for **Fixi**, and choose the location and report limits in the setup
form. Latitude and longitude default to your Home Assistant home location;
radius defaults to 1000 meters and the maximum report count to 50. No YAML
configuration is needed. Use **Configure** on the Fixi integration entry to
change these settings later. You can also [open the Fixi setup
flow](https://my.home-assistant.io/redirect/config_flow_start/?domain=fixi).

The integration fetches the latest app settings and obtains a fresh token on
startup and during scheduled updates.

## Add the dashboard card

The card is included with the integration. Register it as a JavaScript module
resource:

1. Open **Settings → Dashboards → Resources**.
2. Add `/fixi/fixi-reports-card.js` with resource type **JavaScript Module**.
3. Refresh the browser page.

If you manage dashboards with `ui-lovelace.yaml` through the Lovelace
integration, add both the resource and card to that file yourself. The visual
editor is available for UI-managed dashboards only:

```yaml
resources:
  - url: /fixi/fixi-reports-card.js
    type: module

views:
  - title: Fixi
    cards:
      - type: custom:fixi-reports-card
        title: Nearby Fixi reports
```

Then add a **Fixi Reports** card from the dashboard card picker. Configure its
title, report limit, attachments, availability, and optional entity filter in
the visual editor. By default, it discovers Fixi report entities
automatically.

The card displays each report's category, status, address, description,
creation time, likes, comment availability, and image attachments. It sorts
reports newest first and hides unavailable reports unless
`show_unavailable: true` is set. Attachments are limited to HTTP(S) URLs.

## API notes

Nearby reports come from the `/api/publicissues/nearby` endpoint. Authentication
uses Fixi's current web-client flow and does not require a Fixi user account.

[marketplace]: https://www.home-assistant.io/integrations/marketplace/
