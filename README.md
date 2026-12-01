# Fixi for Home Assistant

<p align="center">
  <img src="./docs/fixi-overview.svg" alt="Illustration of Fixi neighborhood reports displayed in a Home Assistant dashboard" width="960">
</p>

<p align="center">
  <a href="https://www.home-assistant.io/"><img src="https://img.shields.io/badge/Home%20Assistant-2026.11.0%2B-18BCF2?style=for-the-badge&amp;logo=homeassistant&amp;logoColor=white" alt="Home Assistant 2026.11.0 or newer"></a>
  <a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/HACS-Custom-orange?style=for-the-badge&amp;logo=homeassistantcommunitystore&amp;logoColor=white" alt="HACS custom integration"></a>
  <a href="./LICENSE"><img src="https://img.shields.io/github/license/ping-localhost/fixi?style=for-the-badge" alt="MIT License"></a>
  <a href="https://github.com/ping-localhost/fixi/stargazers"><img src="https://img.shields.io/github/stars/ping-localhost/fixi?style=for-the-badge" alt="GitHub stars"></a>
  <a href="https://github.com/ping-localhost/fixi/issues"><img src="https://img.shields.io/github/issues/ping-localhost/fixi?style=for-the-badge" alt="Open GitHub issues"></a>
</p>

Show nearby public Fixi reports in Home Assistant. The integration creates
sensors for reports around a chosen location and includes a dashboard card
with report details and an image viewer.

> This is an independent community integration, not an official Fixi product.
> It uses Fixi's undocumented website API, which may change without notice.

## ✨ Features

- 📍 Search reports around a configurable latitude, longitude, and radius.
- 🚦 Create a Home Assistant sensor for each nearby report.
- 🗺️ Show report status, category, address, description, likes, and creation
  time.
- 🖼️ Browse report attachments in a popup without leaving the dashboard.
- ⏱️ Choose an automatic refresh interval from 5 minutes to 24 hours.
- 🕒 See when Fixi data was last successfully refreshed, even when no reports
  are found.

## 📦 Install

<!-- ha-marketplace:exclude-start -->
1. In Home Assistant, open **Settings → Marketplace** and search for **Fixi**.
2. If it is not listed, choose **Add from link** and enter
   `ping-localhost/fixi`, then install the repository.
3. Go to **Settings → Devices & services → Add integration**, search for
   **Fixi**, and choose the location, report limit, and refresh interval.
<!-- ha-marketplace:exclude-end -->

See the [Home Assistant Marketplace documentation][marketplace] for details.

### Configure

Setup defaults to your Home Assistant home location, a **1000 m** radius, up
to **50 reports**, and a **30-minute** refresh interval. You can change these
values later using **Configure** on the Fixi integration entry. The refresh
interval is adjustable from **5 minutes to 24 hours**. The first update runs
when the integration starts; subsequent updates follow the configured interval.

No YAML configuration or Fixi user account is required.

## 🧩 Dashboard card

The Fixi Reports card is included with the integration. Register it as a
JavaScript module resource:

1. Open **Settings → Dashboards → Resources**.
2. Add `/fixi/fixi-reports-card.js` with resource type **JavaScript Module**.
3. Refresh the browser page, then add a **Fixi Reports** card from the card
   picker.

For YAML-managed dashboards, add the resource and card manually:

```yaml
resources:
  - url: /fixi/fixi-reports-card.js
    type: module

views:
  - title: Fixi
    cards:
      - type: custom:fixi-reports-card
        title: Nearby Fixi reports
        max_reports: 30
        show_attachments: true
        show_unavailable: false
```

The visual editor lets you set the title, displayed report limit, attachment
visibility, unavailable-report visibility, and an optional entity filter. With
no entity filter, the card discovers Fixi report sensors automatically.
The visual editor is available for UI-managed dashboards; set card options
directly in YAML for YAML-managed dashboards.
Click an attachment to open it in the card's image popup; close it with the
button, by clicking outside, or with **Escape**.

## 📊 Entities and data

Each nearby report has a sensor whose state is its Fixi status. Attributes
include its public ID, category, address, description, creation/modification
times, likes, comment availability, and attachments. A separate **Fixi Last
Updated** timestamp sensor tracks the last successful refresh. The card header
shows both the latest successful refresh and the latest report entity change.
The report-change time advances only when a report entity's state or attributes
change; a successful poll with identical report data only advances the refresh
time.

If a report disappears from the latest successful nearby-report response, its
sensor is removed. Individual detail requests are best-effort: if one fails,
the nearby report remains available with the fields Fixi returned.

## 🛠️ Development

Install the development dependencies and run the test suite:

```sh
python -m pip install -r requirements_dev.txt
python -m unittest discover -s tests -v
```

## 📄 License

Distributed under the [MIT License](./LICENSE).

[marketplace]: https://www.home-assistant.io/integrations/marketplace/
