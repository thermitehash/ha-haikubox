# Privacy policy: Haikubox for Home Assistant

**Effective date: 8 December 2026**

This policy covers the **Haikubox** Home Assistant integration in this
repository (`custom_components/haikubox/`). "We" means the developer,
thermitehash. This integration is not made by Haikubox.

## The short version

**We collect nothing.** There are no accounts, analytics, tracking,
advertising or crash reporting. We run no servers.

## What leaves your Home Assistant

The integration makes HTTPS `GET` requests to Haikubox's public API at
`api.haikubox.com`, and nowhere else:

- your box's **serial code** (in the request address), to identify the box,
- the date, year or number of hours to read.

Haikubox receives these requests the way it receives requests from its own
app, and handles them under [Haikubox's own privacy
policy](https://haikubox.com). Requests are made when Home Assistant starts,
when you add the box, and then at the interval you choose (default every 5
minutes). Nothing is ever sent *to* your box or changed on Haikubox.

## What is stored on your Home Assistant

- **Settings**: the serial code and polling interval, with Home Assistant's
  integration settings.
- **A small state file** in Home Assistant's storage folder
  (`.storage/haikubox.<entry id>`): the species this box has heard (so new
  species can be recognized), the species heard today, and the last
  detection. It's deleted when you remove the box from Home Assistant.
- **Entity states and history**, kept by Home Assistant's recorder like any
  other sensor. The per-species lists are excluded from the recorder.

Haikubox's API also returns links to audio clips of detections. The
integration ignores them: no audio is downloaded or stored.

## Diagnostics

Diagnostics leave out your serial code and box name.

## Children

The integration does not knowingly handle information about children.

## Changes and contact

Changes to this policy are made in this file, with its history on GitHub.
Questions: open an issue at
<https://github.com/thermitehash/ha-haikubox/issues>.
