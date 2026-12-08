# Haikubox: decisions made without asking

Decisions taken while building a release, one line of reason each, so they
can be reviewed and reverted. Newest release first.

## 0.1.0: First release

1. **Cloud polling, not local.** Haikubox has no LAN API, MQTT or on-box web
   page; its public REST API (api.haikubox.com, beta, no key) is the only
   interface. `iot_class` is `cloud_polling`. The README says so up front and
   points to BirdNET-Go for a fully local setup.
2. **Field names come from the live API**, read on 2026-12-08: box info
   `{haikuboxName, id, tz}`; detections `{sn, cn, dt, spCode, wav, offset}`;
   daily/yearly counts `[{bird, count}]`. Daily and yearly counts answer
   **404 with text "No detections for this date."** when empty, which is read
   as an empty list. There is no confidence value in the API.
3. **Setup takes the serial or the share link** (`…/listen/<serial>`), so
   people can paste what the Haikubox app shares. The unique id is the
   lower-cased serial.
4. **Default poll every 5 minutes** (options: 2–60). The API's rate limits are
   unpublished; 5 minutes is 4 small requests per poll (yearly counts are read
   at most hourly).
5. **"Today" is the box's own day**, from the time zone the API reports for
   the box, falling back to Home Assistant's.
6. **One event entity with three types** (`new_species`, `first_today`,
   `detected`, the most specific wins) plus a `haikubox_bird` bus event, so
   both entity triggers and template triggers work.
7. **"Known species" is seeded from this year's and last year's top-75
   lists** on first setup, and nothing is announced for earlier detections,
   so adding the box doesn't flood automations. Known/seen sets persist in
   `.storage` so restarts don't re-announce.
8. **Lookback after downtime** = hours since the last detection + 1, capped
   at the API's 24 hours. **At most 25 events per poll**; `new_species` and
   `first_today` are never dropped.
9. **Audio clip links (`wav`) are not exposed.** They're signed, expiring
   URLs; storing them in states/history would fill the database with dead
   links.
10. **Per-species lists are unrecorded attributes**, to keep the recorder
    database small.
11. **Brand art is original** (a singing bird), not Haikubox's logo; the
    README states the integration is unofficial.
12. **Diagnostics redact the serial and the box name** and show only counts.
13. **`main` was seeded with a one-file initial commit** (LICENSE + README
    stub) so the first pull request had a base branch in the new, empty repo.
