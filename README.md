# Haikubox for Home Assistant

[![Validate](https://github.com/thermitehash/ha-haikubox/actions/workflows/validate.yml/badge.svg)](https://github.com/thermitehash/ha-haikubox/actions/workflows/validate.yml)
[![HACS Custom](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://hacs.xyz/docs/faq/custom_repositories)

Bring the birds your [Haikubox](https://haikubox.com) hears into Home
Assistant: the last bird heard, today's and this year's species counts, and
an event for every detection, so you can announce a new species, log first
sightings of the day, or put a bird board on a dashboard.

> **Unofficial.** This integration is not made, endorsed or supported by
> Haikubox or Loggerhead Instruments. "Haikubox" is their trademark.

## How it works (and why it isn't local)

Haikubox has **no local connection**: no LAN API, no MQTT and no web page on
the box itself. The box uploads what it hears to Haikubox's servers, and the
only way to read it is Haikubox's free, public
[REST API](https://api.haikubox.com/docs) (in beta). This integration polls
that API every 5 minutes by default. It needs no account and no API key:
just your box's **serial code**.

If you want bird detection that never leaves your network, run
[BirdNET-Go](https://github.com/tphakala/birdnet-go) on your own hardware
with a microphone or a camera's audio, and send its detections to Home
Assistant over MQTT. The two can run side by side.

## 1. Find your serial code

Either works:

- **The share link**: in the Haikubox app or on the web, open your box and
  share it. The link looks like `https://birds.haikubox.com/listen/<serial>`.
  You can paste the whole link.
- **The serial code** alone (letters and numbers), from your box's settings.

## 2. Install with HACS

1. In Home Assistant, open **HACS** (Marketplace) → ⋮ → **Custom repositories**.
2. Add `https://github.com/thermitehash/ha-haikubox`, category **Integration**.
3. Find **Haikubox**, select **Download**, then restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → Haikubox**, and
   paste your share link or serial code.

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=thermitehash&repository=ha-haikubox&category=integration)

Manual install: copy `custom_components/haikubox` into your Home Assistant
`config/custom_components/` folder and restart.

### Options

**Configure** on the integration sets how often to check for new birds:
2 to 60 minutes, default 5. Haikubox may rate-limit very frequent requests.

## 3. Entities

Each box is a device with these entities (names start with your box's name):

| Entity | What it shows |
| --- | --- |
| `sensor.<box>_last_bird` | Common name of the last bird heard. Attributes: `scientific_name`, `species_code`, `detected_at`. |
| `sensor.<box>_last_heard` | When the last bird was heard (timestamp). |
| `sensor.<box>_species_today` | Number of species heard today (the box's own day). Attribute `species`: every species with its count. |
| `sensor.<box>_detections_today` | Total detections today. |
| `sensor.<box>_top_bird_today` | Most-heard bird today, with its `count`. |
| `sensor.<box>_species_this_year` | Species heard this year. Haikubox only lists the year's **top 75**, so this stops at 75. |
| `sensor.<box>_top_bird_this_year` | Most-heard bird this year, with its `count`. |
| `event.<box>_bird_heard` | Fires for each new detection (see below). |

The `species` lists aren't written to the recorder database, to keep it small.

### The "Bird heard" event

Every new detection fires `event.<box>_bird_heard` with one of three event
types, the most specific that applies:

| Event type | When |
| --- | --- |
| `new_species` | The first time this box has ever heard the species, as far as the integration knows. |
| `first_today` | The first time the species is heard today (the box's local day). |
| `detected` | Any other detection. |

Event attributes: `common_name`, `scientific_name`, `species_code`,
`detected_at`. The same data is also fired on the event bus as
`haikubox_bird` (with `type`, `entity_id` and `device_id`), for template
triggers.

Good to know:

- **Nothing is announced for birds heard before you add the box.** When you
  first set it up, every species in this year's and last year's top-75 lists
  counts as already known, so you don't get a flood of "new species".
  Because those lists stop at 75, a rare species that was heard before can
  still show up once as `new_species`.
- Haikubox's detections endpoint returns a **sample** (up to 5 per species per
  window), not every call. Every species heard is included, so
  `first_today` and `new_species` are reliable, but `detected` events are a
  sample too. Use `detections_today` for totals.
- After Home Assistant was down, the integration looks back over the gap (up
  to 24 hours) and announces what it missed, capped at 25 events per check
  (`new_species` and `first_today` are always kept).

### Example: announce a new species

```yaml
alias: Announce new bird species
triggers:
  - trigger: state
    entity_id: event.haikubox_bird_heard
conditions:
  - condition: state
    entity_id: event.haikubox_bird_heard
    attribute: event_type
    state: new_species
  - condition: sun
    after: sunrise
    before: sunset
actions:
  - action: notify.notify
    data:
      message: >-
        New bird at the Haikubox: {{ state_attr('event.haikubox_bird_heard', 'common_name') }}
mode: queued
```

Rename `event.haikubox_bird_heard` to match your box.

## Diagnostics

**Download diagnostics** on the device gives settings, counts and poll
status. Your box's serial code and name are left out.

## Development

```bash
pip install -r requirements_test.txt
pytest
ruff format --check . && ruff check .
python script/gen_translations.py   # after editing strings.json
script/render_brand.sh              # after editing assets/*.svg
```

Releases are cut automatically from `main` when `manifest.json`'s version is
new; notes come from `docs/releases/v<version>.md`. Decisions made while
building are in [DECISIONS.md](DECISIONS.md).

## Privacy

Short version: this integration sends your box's serial code to Haikubox's
public API to read your box's detections, and nothing else, anywhere. The
developer receives nothing. Full policy: [PRIVACY.md](PRIVACY.md).

## License

MIT. Detection data from Haikubox's API is licensed by Haikubox under
[CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/).
