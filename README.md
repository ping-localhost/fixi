# Home Assistant Fixi Integration

The Fixi integration creates one sensor for each nearby report. It queries
Fixi's website API, which is undocumented and may change without notice.

## Install the integration

1. Open **Marketplace → Integrations** and add this repository as a custom
   repository if it is not already listed.
2. Install **Fixi** and restart Home Assistant.
3. Configure the sensor platform in `configuration.yaml`:

   ```yaml
   sensor:
     - platform: fixi
       latitude: 52.6491
       longitude: 5.1024
       radius: 1000
       count: 50
   ```

`radius` is measured in meters; `count` is the maximum number of reports
requested. The integration fetches the latest app settings and obtains a fresh
token on startup and during scheduled updates. No token needs to be configured
in YAML.

## Install the Lovelace card

The card is included at
`custom_components/fixi/www/fixi-reports-card.js`. After installing the
integration, copy that file to Home Assistant's `/config/www/` directory, for
example as `/config/www/fixi-reports-card.js`.

Register it as a JavaScript module resource:

1. Open **Settings → Dashboards → Resources**.
2. Add `/local/fixi-reports-card.js` with resource type **JavaScript Module**.
3. Refresh the browser page.

Then add a manual card to a dashboard:

```yaml
type: custom:fixi-reports-card
title: Nearby Fixi reports
max_reports: 30
show_attachments: true
```

By default, the card discovers Fixi report entities automatically. To show a
specific set, add their entity IDs:

```yaml
type: custom:fixi-reports-card
title: Fixi reports
entities:
  - sensor.12345_street_lighting
  - sensor.12346_waste
max_reports: 10
show_attachments: true
```

The card displays each report's category, status, address, description,
creation time, likes, comment availability, and image attachments. It sorts
reports newest first and hides unavailable reports unless
`show_unavailable: true` is set. Attachments are limited to HTTP(S) URLs.

## API notes

Nearby reports come from the `/api/publicissues/nearby` endpoint. Authentication
uses Fixi's current web-client flow and does not require a Fixi user account.
