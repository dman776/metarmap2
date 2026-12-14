# MetarMap2 Web API

The Chart runs a [Bottle](https://bottlepy.org) web server on the port set by `web_server.port` in [config.json](config.json) (default `80`).
Every endpoint uses `GET`. Most endpoints return the web UI's HTML pages. `/api/status` is the only one that returns JSON, so use it to read the Chart's state from scripts and integrations such as [Home Assistant](https://github.com/dman776/metarmap2_ha).

```
http://<map-host>[:port]/<endpoint>
```

## Authentication

Endpoints marked **auth** use HTTP Basic authentication. The credentials are `web_server.user` and `web_server.password` in `config.json`; the defaults are `metar` / `map`, and you should change them. The username comparison ignores the case of what the client sends, so keep `web_server.user` lowercase.

```sh
curl -u metar:map http://metarmap.local/config
```

## Status (JSON)

### `GET /api/status`

Returns a read-only snapshot of the Chart's state as `application/json`. No authentication. The JSON is compact (no spaces after `:` and `,`; the examples below are spaced for reading), and the answer is gzipped (level 1) when the request has `Accept-Encoding: gzip`; a client that doesn't ask gets plain JSON. Home Assistant's HTTP client asks by default and decodes it transparently; the Copilot doesn't ask, so it gets plain compact JSON. These answers (`/api/status`, `/api/live` and `/api/traffic`) carry `Vary: Accept-Encoding`.

```json
{
  "version": "1.16.2",
  "ip": "192.168.1.50",
  "name": "Houston map",
  "announcing": true,
  "brightness": 0.5,
  "visualizer": {
    "active": 0,
    "id": "flight_category",
    "name": "Flight Category",
    "shortName": "Flight Cat",
    "icon": "plane",
    "iconRev": "7cb23636",
    "exclusive": false,
    "description": "Display the flight category (ie. VFR, MVFR, IFR, LIFR).",
    "legend": [
      { "key": "VFR", "label": "VFR", "detail": "Green", "colors": ["#00ff00"], "effect": "solid", "period": null,
        "inUse": true },
      { "key": "missing", "label": "Flight category missing", "detail": "Blinking red (other METAR data is available)",
        "colors": ["#ff0000"], "effect": "blink", "period": 2, "inUse": false }
    ]
  },
  "visualizers": [
    { "index": 0, "id": "flight_category", "name": "Flight Category", "shortName": "Flight Cat", "icon": "plane",
      "iconRev": "7cb23636", "exclusive": false, "skipped": false },
    { "index": 1, "id": "wind", "name": "Wind", "shortName": "Wind", "icon": "wind", "iconRev": "d3c55152",
      "exclusive": false, "skipped": true }
  ],
  "config": {
    "visualizer.active": "flight_category",
    "visualizer.auto_rotate.enabled": false,
    "visualizer.auto_rotate.delay_seconds": 60,
    "visualizer.auto_rotate.skip": [],
    "visualizer.auto_rotate.skip_dark": false,
    "visualizer.transition": "cut",
    "visualizer.missing_data_blink": true,
    "visualizer.estimated_category_breathing": true,
    "visualizer.forecast_step_seconds": 6,
    "visualizer.forecast_include_tempo": true,
    "visualizer.forecast_pin_minutes": 15,
    "lightning.animation": true,
    "lightning.color": "yellow",
    "lightning.forecast": false,
    "display_screen.enabled": true,
    "display_screen.locate_active": true,
    "display_screen.delay": 5.0,
    "display_screen.shows": "airports",
    "led.inittest": true,
    "led.init_sequence": "comet",
    "led.init_sweep_from": "W",
    "led.dim_on_refresh": true,
    "led.brightness.normal": 0.5,
    "led.brightness.dimmed": 0.1,
    "led.brightness.off": 0.01,
    "led.quiet_hours.enabled": false,
    "led.quiet_hours.start": "23:00",
    "led.quiet_hours.end": "05:00"
  },
  "display": { "enabled": true, "on": true },
  "suntimes": {
    "dawn": "2026-10-23T07:00:12-05:00",
    "sunrise": "2026-10-23T07:25:40-05:00",
    "sunset": "2026-10-23T18:45:03-05:00",
    "dusk": "2026-10-23T19:10:31-05:00"
  },
  "build": {
    "tag": "v2.9.2",
    "ahead": 3,
    "commit": "5c3e5a5",
    "sha": "5c3e5a5…",
    "modified": false,
    "release": false,
    "untagged": false,
    "describe": "v2.9.2+3",
    "chip": "v2.9.2 +3 · 5c3e5a5",
    "pill": "Unreleased: 3 commits after v2.9.2",
    "url": "https://github.com/dman776/metarmap2/commit/5c3e5a5…"
  },
  "update": {
    "current": "2.8.4",
    "channel": "releases",
    "dev_mode": false,
    "branch": "",
    "branches": [],
    "commit": "41cd311",
    "available": "v2.9.0",
    "installed": null,
    "releases": ["v2.9.0", "v2.8.4", "v2.8.2"],
    "checked": "2026-10-26T14:00:00+00:00",
    "error": null
  },
  "lastFetchTime": "2026-10-23T12:00:00.123456",
  "missingStations": ["KXYZ"],
  "airports": [
    {
      "code": "KGLS",
      "pixel": 5,
      "text": "Galveston",
      "display": true,
      "virtual": false,
      "mock": false,
      "flightCategory": "IFR",
      "raw": "KGLS 231753Z 00000KT 2SM BR OVC004 24/23 A3000",
      "windDir": "0",
      "windSpeed": 0,
      "windGustSpeed": 0,
      "vis": 2,
      "obs": "BR",
      "tempC": 24,
      "dewpointC": 23,
      "altimHg": 30.0,
      "lightning": false,
      "obsTime": "2026-10-23T17:53:00+00:00"
    }
  ]
}
```

| Field | Description |
|---|---|
| `version` | metarmap2 software version |
| `ip` | IP address of the Chart |
| `name` | What the Chart is called on the network: `web_server.name`, else the computer's name. The Copilot's list of maps shows it |
| `announcing` | Whether the Chart is telling the network it is here (see "Finding Charts on the network"): `web_server.announce` is on and the zeroconf package is installed |
| `brightness` | Current pixel brightness, `0.0`–`1.0` |
| `build` | What's running, read when the Chart started: `tag` is the release it's at or after (`null` if none), `ahead` how many commits after it, `commit` and `sha` the commit, `modified` whether the code was changed on the Chart itself (`config.json` and `airports.json` don't count). `release` is true on a release exactly; otherwise `pill` says why not ("Unreleased: 3 commits after v2.9.2", "Not tagged: v2.9.3" when `untagged`, "Pre-release: v2.9.0-rc1", "Modified: local changes to v2.9.2", "Unreleased: no release tag"). `chip` is the header's version text and `url` the commit on GitHub (`null` if the Chart isn't from GitHub). `null` outside a git checkout. |
| `update` | What's newest on GitHub: `current` is the running version, `commit` the running commit, `channel` is the channel in use (`branch` counts as `releases` without `dev_mode`), `available` the release (or, on the `latest` and `branch` channels, the commit) an update would install, or `null` when up to date; `installed` is what an update installed that needs a restart; `releases` lists the releases that can be installed, newest first; with `dev_mode`, `branches` lists GitHub's branches and `branch` is the one the `branch` channel follows; `checked` is when GitHub was last asked, and `error` why that failed. `null` if the Chart doesn't check. |
| `visualizer` | The visualizer that is running now: `active` is its number, `id` its id (see the table under Control). `shortName` is its name where there's little room (at most 11 characters, e.g. "Density Alt"), and `icon` names what its icon shows: one of `plane`, `cloud`, `eye`, `wind`, `gust`, `compass`, `thermometer`, `droplet`, `mountain`, `gauge`, `rain`, `warning`, `ban`, `rainbow`, `chase`, `clock`, `umbrella`, `hourglass` (each visualizer has its own; a client draws them its own way, and for a name it doesn't know it can fetch the icon from `/api/icon/<name>`, or show none). `iconRev` names that icon's current drawing: it is the ETag of `/api/icon/<name>`, and changes only when the drawing does, so a client that saved an icon fetches it again only when `iconRev` differs. `exclusive` visualizers ignore `/locate`. |
| `visualizer.legend` | What the pixels mean for that visualizer. `colors` are CSS hex colors; two or more mean a gradient across the range. `effect` is `solid`, `blink`, `pulse`, `flash` (the first color with flashes of the second), `chase` or `off`. `period` is the seconds per blink or pulse, or `null`; `low` is a pulse's dimmest point (0 to 1, 0.3 is never dark), or `null`. `key` names the entry (stable, unlike `label`, which can change with the settings); `inUse` is whether a pixel (or a virtual airport) shows it now, always `true` for a whole-strip visualizer (Rainbow, Chase). Right after a visualizer change, until its pixels are built (usually well under a second), the legend is the new visualizer's with every entry `true`. |
| `visualizers` | Every visualizer, in index order: `index` is its number and `id` its id, both accepted by `/visualizer/<id>`; `shortName`, `icon` and `iconRev` as in `visualizer` |
| `config` | The saved `config.json` values, keyed by the dotted path accepted by `/config/edit` |
| `display` | MetarMap2 Micro, the OLED screen: `enabled` is the Config setting (`display_screen.enabled`); `on` is whether it's showing now (false after `/display/off`, or when not enabled) |
| `suntimes` | Today's dimming schedule (ISO 8601 with time zone) |
| `lastFetchTime` | When METARs were last fetched, in the Chart's local time (ISO 8601, no time zone); `null` before the first fetch |
| `missingStations` | Airports that had no METAR in the last fetch |
| `airports` | Airports in pixel order, skipping pixels with no airport. `pixel` is the pixel index (counting from 0). `text` is the airport's name (`""` if none) and `display` whether it's shown on the Micro. `virtual` is true for a virtual airport (after the pixels, `pixel` at least `led.count`): no pixel, so only on the Map page, here, and on the Micro if `display` is on (its code in a dashed box). An airport on two pixels is listed twice. The METAR fields are `null` when the Chart has no data for the airport. `windDir` is a string because it can be `VRB`. `lightning` is `true` for lightning at, over or near the airport, read from the METAR's lightning remark: an `LTG` group with no distance (at the station, within 5 miles), `OHD` (overhead) or `VC` (5 to 10 miles), such as `OCNL LTGICCG E AND SW`, `FRQ LTGCG OHD` or `LTG VC`; distant lightning alone (`LTG DSNT W`, beyond 10 miles) is `false`. It used to be `true` for any `LTG` in the raw text. A thunderstorm (`TS`, `VCTS`...) isn't in it: it flashes the pixel either way. |

### `GET /api/live`

What the physical map is doing right now. The Map page polls it every second. No authentication. Like `/api/status`, the JSON is compact and the answer is gzipped (level 1) when the request has `Accept-Encoding: gzip`, with `Vary: Accept-Encoding`; a client that doesn't ask gets plain JSON.

```json
{
  "now": 1792854523.9,
  "brightness": 0.5,
  "quiet": false,
  "visualizer": { "active": 0, "id": "flight_category", "name": "Flight Category", "shortName": "Flight Cat",
                  "icon": "plane", "iconRev": "7cb23636", "exclusive": false, "areas": null,
                  "autoRotate": { "enabled": true, "seconds": 60, "next": 1792854560.0, "skip": ["wind"] },
                  "legendInUse": ["VFR", "IFR", "lightning"], "legendInUseOnly": false },
  "fetch": { "next": 1792854900.0, "seconds": 600, "fetched": 1792854300.2 },
  "strip": null,
  "leds": [
    { "code": "KLBX", "pixel": 4, "name": "", "virtual": false, "lat": 29.11, "lon": -95.46, "flightCategory": "IFR",
      "raw": "KLBX 241453Z ... RMK AO2 OCNL LTGICCG OHD", "lightning": true,
      "look": { "effect": "cycle", "colors": ["#00ff00", "#2ad400", "#ff0000"],
                "runs": [[0, 30], [1, 1], [2, 65], [1, 1], [0, 35]], "step": 0.2 }, "wind": null }
  ],
  "locate": { "pixel": 5, "at": 1792854523.96 },
  "display": {
    "enabled": true,
    "screen": { "airport": "KGLS", "title": "KGLS", "virtual": false, "badge": "LIFR", "page": 1,
                "lines": [ { "icon": "wind", "text": "150@08" }, { "icon": "visibility", "text": "1SM" },
                           { "icon": "pressure", "text": "29.98" } ] }
  },
  "speech": true,
  "speechOk": true,
  "speechError": ""
}
```

| Field | Description |
|---|---|
| `quiet` | `true` while quiet hours (`led.quiet_hours`) are active now, `false` otherwise and when they're disabled. The Cockpit dims itself to a dark overlay while it is `true` (a touch wakes it for 30 seconds), and the Copilot dims the same way (metarmap2_remote PR #49). Worked out from the clock alone, no extra I/O. A client that doesn't know it can ignore it |
| `leds[].lat`, `leds[].lon` | Where the airport is: from its METAR, or for an airport without a report, from aviationweather.gov's station information. `null` if neither knows it. `raw` is `null` for an airport without a report. |
| `leds[].look` | The pixel's current effect: `solid`, `off`, `blink` (`period` seconds per on/off cycle; with two `colors` it alternates between them instead of turning off), `pulse` (`period`; `low`, if present, is its dimmest point, e.g. `0.3`, otherwise it fades to off), or `cycle` (steps through a loop of frames, `step` seconds each). Colors are CSS hex colors. A `cycle` look is sent as a palette plus runs, which keeps a Flight Category Forecast pixel to a few hundred bytes: `colors` are the distinct colors in order of first appearance, and `runs` is `[[colorIndex, frames], ...]` (`colorIndex` indexes into `colors`, `frames` is how many consecutive frames show it). The runs are one full loop, which the client repeats; the last run may repeat the first run's color. At time `t` the frame is `floor(t / step) % total`, `total` being the sum of the runs' frame counts. `runs` is present only when `effect` is `cycle`; for every other effect `colors` is as before. A client that read `colors` as the whole sequence must use `runs` to expand it. |
| `leds[].wind` | While a wind visualizer runs (Wind, Wind Gusts, Wind Direction): the airport's wind for its barb on the Map page, `{"dir": 270.0, "kt": 12}` (the direction it blows from, and the sustained speed). `null` when it's calm, variable (`VRB`), has no direction or no report, and for every other visualizer. |
| `leds[].virtual` | A virtual airport: no pixel on the strip, so the Map page draws it in a dashed circle. |
| `leds[].lightning` | Lightning at, over or near the airport, as `/api/status`'s `airports[].lightning`: not distant lightning alone (`LTG DSNT`). `false` with no report. |
| `visualizer.shortName`, `visualizer.icon`, `visualizer.iconRev` | As in `/api/status`, for the visualizer running now |
| `visualizer.areas` | Which areas the Map page draws while the visualizer runs: `advisories` (Advisories, from `/api/advisories`), `tfrs` (TFR, from `/api/tfrs`), else `null` |
| `fetch` | The METAR fetch: `next` is when it next happens (Unix time, compare it with `now`; `null` if none is scheduled), `seconds` how long that wait is (600 for the regular fetch every 10 minutes; 60 for a retry after a failed fetch, which comes first), `fetched` when METARs were last fetched (`null` before the first). `GET /fetch` restarts the 10-minute wait. The Home page's Fetch METARs button counts down with it, and reloads once the next fetch has come |
| `visualizer.autoRotate` | Auto-rotate: `enabled` and `seconds` are its settings (`visualizer.auto_rotate`); `next` is when it next changes the visualizer (Unix time, compare it with `now`), `null` while it's off and while a forecast step is held (`visualizer.step.pinned`; auto-rotate skips its turns then, so no change is due and a countdown stops rather than running down to nothing; `next` is a time again once the step is let go of or runs out). Picking a visualizer by hand (`/visualizer/...`) starts the wait again, so `next` moves a whole delay ahead. `skip` is the list of visualizer ids auto-rotate leaves out (`visualizer.auto_rotate.skip`; `[]` for none), so a client sees a change made elsewhere within a second |
| `visualizer.legendInUse` | The `key`s of the legend entries the pixels (and virtual airports) show now, in the legend's order (see `/api/status`'s `visualizer.legend`); `null` for a whole-strip visualizer (Rainbow, Chase), whose legend is always shown whole. Follows the pixels: a fetch, an airport change or a different visualizer changes it. Right after a visualizer change, until its pixels are built, it is `[]` (no entry shown yet: list them all), for the new visualizer |
| `visualizer.step` | For a visualizer whose pixels step through the same steps together (Flight Category Forecast, Precipitation Forecast): `{"labels": ["Now", "+3h", "+6h", "+12h"], "index": 1, "prefix": "FC", "pinned": false, "pinnedIndex": null, "pinSecondsLeft": null}` (`prefix` is `FC` or `PF`, the Micro's title is the prefix and the label: "PF +3h"), `index` being the step on now (counted from when the pixels were last rebuilt: a fetch, a setting or a different visualizer; right after a visualizer change, until its pixels are built, the new visualizer's `index` `0`). While a step is held (`POST /api/forecast-step`, see *Control*) `pinned` is `true`, `index` and `pinnedIndex` are the held step, and `pinSecondsLeft` is how many whole seconds (rounded up) it is still held; when it isn't held `pinnedIndex` and `pinSecondsLeft` are `null`. `null` for every visualizer that has no steps |
| `visualizer.legendInUseOnly` | The `visualizer.legend_in_use_only` setting: whether the web pages list only those entries |
| `strip` | Set when one effect drives the whole strip instead: `rainbow` (`period`) or `chase` (`step`, `size`, `spacing`); it is never a `cycle`, so it has no `runs`. The virtual airports keep their own `look` meanwhile: the same rainbow, or `off` for a chase (a wiring check). |
| `speech` | Whether spoken weather can be asked for (`/api/speak/<code>.audio`): `speech.enabled` on, with a server set for `speech.engine`. The METARs page's AWOS buttons, the Cockpit's AWOS mode (Info tab), the Map page popup's Listen tab and the touchscreen remote's hold-to-hear show only then |
| `speechOk`, `speechError` | How the last spoken clip went, for the speech server set now (the Chart remembers it; asking `/api/live` never asks the server): `speechOk` is `null` before any clip has been made (and while `speech` is `false`), `true` once one was made, `false` after one failed, and while the Chart leaves the server alone after it didn't answer (see `/api/speak/<code>.audio`). `speechError` is that failure's line, e.g. `Kokoro didn't answer in 120 s`, or while the server is left alone the line its 503 says, `The speech server isn't answering; trying again in 25 s`; `""` otherwise. Another server, voice, speed or time limit set starts afresh (`null`). The Listen, AWOS and ATIS buttons show it when a clip can't play |
| `leds[].atis` | The airport's real ATIS can be read aloud (`/api/atis/<code>.audio`): `speech.atis` and spoken weather are on, and it publishes a digital ATIS. The list of airports with one is refreshed every half hour. The ATIS buttons (METARs page, the Cockpit, the Map page popup's Listen tab) show only for these |
| `locate` | The last white locate pulse: the pixel number `pixel` and Unix time `at`. `null` until the first one. A virtual airport's pulse is only shown on the Map page. |
| `display.on` | Whether the screen is showing; `false` after `/display/off` (then `screen` is `null`) |
| `display.screen` | What the Micro shows. `badge` is the flight category, with a `*` after one that's estimated from the visibility and ceiling (`VFR*`). `virtual` is true for a virtual airport, whose code is in a dashed box. `page` is 1 or 2 for an airport, 0 for "Data Unavailable" or a message (then `airport` is `null`). Icons: `wind`, `visibility`, `pressure`, `temp`, `dewpoint`, `date`. For the first 5 seconds after the Chart starts, the splash: a message with `splash: true` and the title `MetarMap2` (the Micro draws the logo under it). With `display_screen.shows` `visualizer`: a message whose title is the visualizer's short name, with `visualizer_icon` its icon name (as `visualizer.icon`), drawn under the title. `bar` (an integer, 0 to 128) is the width in pixels of the thin 2-pixel countdown bar along the bottom of the Micro: it shrinks from 128 to 0 over `visualizer.auto_rotate.delay_seconds`, counting down to the next auto-rotate change. It is present only in this Visualizer mode with auto-rotate on and no forecast step held, and absent otherwise. |

### `GET /api/version`

What the Chart runs, `{"version": "26.11.16", "commit": "7df0437"}`, for a page that only needs to know whether the
Chart was updated (every web page polls it, on returning to the page and every 5 minutes, and reloads when `version` or
`commit` differs from what it was made with). `commit` is the first 7 characters of the running commit (the code that
was loaded when the Chart started), or `null` when the Chart has no git information; a branch install keeps its
`version` while the code changes, so compare both, and compare only `version` when either `commit` is `null`. A
client that doesn't know `commit` can ignore it (added after the first release of this endpoint). No authentication.
The answer has `Cache-Control: no-store`. `/api/status` still has `version` too (and `build.commit`).

### `GET /api/icon/<name>`

A visualizer's icon, for a client that draws it itself (the Copilot fetches the ones it doesn't have). No
authentication. `<name>` is an icon name as in `/api/status`'s `visualizer.icon`, e.g. `/api/icon/hourglass`. The
answer is `application/octet-stream`, exactly 400 bytes: a 20x20 alpha mask, row by row from the top left, one byte a
pixel from `0` (clear) to `255` (solid), to be drawn in whatever color the client likes. Rainbow's is three plain arcs,
in one color like the rest (a mask has no colors); Chase's dots fade, as on the web.

| Header | Value |
|---|---|
| `ETag` | `"<iconRev>"`: the icon's `iconRev` from `/api/status`, in quotes (8 hex digits) |
| `Cache-Control` | `public, max-age=86400` |
| `X-Icon-Size` | `20` (pixels a side) |

The masks are part of the Chart's code (drawn ahead of time; the Chart draws nothing when asked), so an icon changes
only with an update, and `iconRev` with it. Send `If-None-Match` with the ETag you have to get a `304` with no body when
it is still current. A query such as `?v=7cb23636` is ignored. Errors are JSON, `{"error": "<sentence>", "reason":
"<code>"}`:

| Status | Meaning |
|---|---|
| 400 | Not an icon name (`"reason": "invalid"`): a name is lowercase letters, digits and `_`, starting with a letter |
| 404 | No icon by that name (`"reason": "unknown"`) |

```sh
curl -s http://metarmap.local/api/icon/hourglass | xxd | head -3
curl -sI -H 'If-None-Match: "3e3d702c"' http://metarmap.local/api/icon/hourglass   # 304 while it is current
```

### `GET /api/metar/<code>`

One airport's METAR, raw and in plain English. The Map page's Summary and Decoded tabs use it, and the Cockpit's AWOS bar shows its raw field. No authentication. The code is
case-insensitive; an airport that isn't on the Chart is a 404.

```json
{
  "code": "KHOU",
  "raw": "METAR KHOU 241753Z 10013G19KT 10SM SCT044 28/16 A3020 RMK AO2 ...",
  "mock": false,
  "flightCategory": "VFR",
  "obsTime": "2026-10-24T17:53:00+00:00",
  "decoded": [
    { "label": "Observed", "text": "24 Oct 17:53Z" },
    { "label": "Wind", "text": "100° at 13 kt, gusts 19 kt" },
    { "label": "Visibility", "text": "10+ miles" },
    { "label": "Clouds", "text": "Scattered 4,400 ft" },
    { "label": "Temperature", "text": "28°C / 82°F" },
    { "label": "Dewpoint", "text": "16°C / 61°F (spread 12°C)" },
    { "label": "Altimeter", "text": "30.20 inHg" }
  ],
  "faa": null,
  "summary": [
    "VFR: ceiling above 3,000 ft and visibility over 5 miles",
    "Wind from the east (100°) at 13 knots, gusting to 19",
    "No ceiling; scattered clouds at 4,400 ft",
    "Density altitude 1,300 ft (field elevation 46 ft)"
  ]
}
```

| Field | Description |
|---|---|
| `decoded` | One line per item the report has, in this order: `Observed`, `Report type` (only for a special report, `SPECI`, or a corrected one, `COR` or `CCA`, `CCB`...: `Special report (unscheduled)`, `Routine report, corrected`, `Special report (unscheduled), corrected (first correction)`, with `, delayed` after them for `RTD`; none for any other report, so none for `AUTO` alone, which isn't shown even with `SPECI` or `COR`), `Wind`, `Wind variability` (`350V050`: `Varying between 350° and 050°`), `Visibility` (in miles, or as reported for a report in metres: `6 km`, `800 m`, `1,500 m`, `10 km or more` for 9999, `less than 50 m` for 0000; trend-group visibility of 5 km or more uses km, e.g. `visibility 8 km`; with `9999NDV`, an unlabeled `Directional variation not available` after it), `Lowest visibility` (`0500NE`: `500 m to the northeast`), `Runway visual range` (one line per runway, later ones with an empty `label`: `Runway 28: 2,400 ft`, `Runway 06: more than 6,000 ft`, `Runway 13 right: varying 1,200 to more than 6,000 ft`, `Runway 24: 600 m, no change`; feet or metres as reported; trend `improving`, `worsening` or `no change`; a runway reported as `R24/////` has no line, and no runway with a value means no `Runway visual range` line), `Weather` (e.g. `Light rain, mist`), `Clouds` (one line per layer; later layers have an empty `label`, the ceiling is marked, a layer reported with `CB` or `TCU` adds `, cumulonimbus` or `, towering cumulus`, and a `CB` or `TCU` whose height isn't known, which the feed leaves out, is one more unlabeled line after them: `Few cumulonimbus, height not known` for `FEW///CB`, `Towering cumulus, cover and height not known` for `//////TCU`; `NSC` and `NCD` are one line saying what they mean, where they used to be `Clear`) or, for `CAVOK`, one `CAVOK` line in its place (`Ceiling and visibility OK: visibility 10 km or more, no cloud below 5,000 ft, no cumulonimbus or towering cumulus, no significant weather`), `Temperature`, `Dewpoint`, `Altimeter`, `Recent weather` (`RERA`: `Rain (since the last routine report, not now)`), `Wind shear` (`Runway 20`, `All runways`; one line per group), `Runway state` (WMO runway state groups, one line per runway: `Runway 24 left: wet or water patches, covering 51-100%, 1 mm deep, friction coefficient 0.45`, `All runways: cleared, friction coefficient 0.70`, `Airport closed by snow`; a group with a code that isn't in the WMO tables, or for runway `99`, is its raw text), `Trend` (one line per trend group: `No significant change expected in the next 2 hours` for `NOSIG`, `Becoming ...` or `Temporarily ...` with its times, wind, visibility, weather and clouds, e.g. `Temporarily from 04:30Z until 05:00Z: visibility 4,000 m, thunderstorm with rain`; military color states such as `BLU` or `YLO1` are left out, and any other code it can't read is shown as it is, after the rest), `Lightning` (one line per lightning group of the remarks, later ones with an empty `label`: how often, what kind, then where, e.g. `Occasional in-cloud and cloud-to-ground, east and southwest` for `OCNL LTGICCG E AND SW`, `Distant north` for `LTG DSNT N`, `Frequent cloud-to-ground, overhead` for `FRQ LTGCG OHD`, `In the vicinity, east and southwest` for `LTG VC E AND SW`, `Distant in all quadrants` for `LTG DSNT ALQDS`, `Frequent in-cloud and cloud-to-ground, overhead and south through southwest, distant west` for `FRQ LTGICCG OHD-S-SW AND DSNT W`; `Lightning observed` for an `LTG` alone. Distant lightning has its line though it doesn't set `lightning`. It used to be one `Lightning observed` line for any `LTG`), then what the remarks (everything after `RMK`) say, one line per item, in this order (not the report's): `Station type`, `Sea-level pressure`, `Precise temperature`, `Precise dewpoint`, `Temperature (last 6 hours)`, `Temperature (last 24 hours)`, `Pressure tendency`, `Peak wind`, `Wind shift`, `Tower visibility`, `Surface visibility`, `Variable visibility`, `Variable ceiling`, then in the order reported `Precipitation (since the last hourly report)`, `Precipitation (last 3 hours)`, `Precipitation (last 6 hours)`, `Precipitation (last 3 or 6 hours)` (a 6 group in a report that is neither the 3- nor the 6-hourly one), `Precipitation (last 24 hours)`, `Ice accretion (since the last hourly report)`, `Ice accretion (last 3 hours)`, `Ice accretion (last 6 hours)`, `Snow depth`, `Snowfall (last 6 hours)`, `Snow water equivalent`, `Precipitation began/ended`, `Thunderstorm began/ended`, `Sensors out of service`, `Special reports`, `Maintenance`. An item can go on over more lines with an empty `label`: `Rising rapidly` or `Falling rapidly` after the `Pressure tendency`, and one line per further weather in `Precipitation began/ended` (e.g. `Rain began 03:09Z, ended 03:27Z`, then `Snow ended 03:19Z`). An amount of zero is `Trace`, and `////` is `Couldn't be measured`. Last, `Other remarks` has the raw text of every group it doesn't read, as reported, in one line: thunderstorm and cloud locations (`TS E AND SW MOV NE`, `CB DSNT W`; the lightning groups are read, so no longer here), icing (`VRY LGT ICG`), local winds (`HARBOR WIND 11015KT`, `ROOF WIND ...`), visibility in one direction (`VIS N-E 1 1/4`), showers around the station (`SHRA ALQDS`) and any other plain-language remark; if the remarks can't be read at all, they are all here. A report with no `RMK` has none of these. Empty when the airport isn't reporting. Weather codes the Chart doesn't know are shown as they are. |
| `summary` | A few sentences about the weather, in this order, for what the report has: the flight category and what it means, the weather (e.g. `Light rain, mist`), the lightning (one sentence per lightning group, without its kind: `Occasional lightning, east and southwest`, `Lightning distant north`, `Frequent lightning overhead`, `Lightning in the vicinity, east and southwest`; `Lightning reported` when the report says no more; distant lightning too), the wind, the ceiling (or the lowest clouds, or `Clear skies`), the density altitude (to the nearest 100 ft), a fog warning when the temperature and dewpoint are 2°C or less apart, and an icing warning between -20°C and 2°C with clouds or precipitation. Empty when the airport isn't reporting. |
| `faa` | What the FAA's NAS Status lists for the airport now, or `null` (no listing, normal, not fetched yet, or the airport isn't reporting): `{"kind", "text", "reason", "minutes", "until"}`. `kind` is `closed`, `ground_stop` or `delay`; `text` is a sentence (`Closed by the FAA until 14 Nov 22:30Z`, `FAA ground stop`, `FAA delay of about 45 min`); `reason` is the FAA's own text, a closure's NOTAM (`!MIA 11/159 SUA AD AP CLSD ... 2611141600-2611142230`) or a ground stop's or delay's reason (`thunderstorms`), `""` if it has none; `minutes` the delay's (else `null`); `until` when a closure ends (ISO time; `null` for what isn't a closure or has no end). The same status the FAA Delays visualizer colors |
| `raw`, `flightCategory`, `obsTime` | `null` when the airport isn't reporting |

### `GET /api/speak/<code>`, `GET /api/speak`

An airport's METAR as text to be read aloud as an AWOS reads it, for text to speech (`text/plain`). No authentication. The code is
case-insensitive; an airport that isn't on the Chart is a 404. `/api/speak` gives every airport on the Chart as JSON,
`{code: text}`, in the Chart's order.

```
David Wayne Hooks Memorial. Weather at zero zero five tree Zulu. Wind not reported. Visibility one zero. Sky
condition few clouds at four thousand niner hundred, few clouds at seven thousand five hundred. Temperature two one,
dew point one six. Altimeter tree zero zero five. VFR.
```

Everything is spelled out as words, so a speech model can't read a number two ways: digit by digit for the wind, the
times, the temperature and the altimeter, in English for cloud heights, runway visual range and visibility
fractions (a visibility reported in metres is said in metres or kilometres: `Visibility six kilometres.`, `Visibility eight hundred metres.`, `Visibility ten kilometres or more.`). The digits are said
as pilots and controllers say them: `tree` for 3 and `niner` for 9. In order: the
airport's name (the Chart's own, else the station's, with `Rgnl`, `Muni`, `Intl`... written out; else its letters), the
observation time in Zulu, the wind, the visibility, the runway visual range (a sentence per runway, as the Decoded
tab shows it: `Runway two eight R V R two thousand four hundred feet.`, `Runway one tree R V R variable from two
thousand six hundred to more than six thousand feet, improving.`, `less than` for an `M`; a runway reported as
`R24/////` isn't said), the weather, the lightning (a sentence per lightning group: how
often, how far and which way, not its kind: `Occasional lightning distant north.`, `Frequent lightning overhead.`,
`Lightning in the vicinity, east and southwest.`; `Lightning observed.` when the report says no more), the sky (the first broken or
overcast layer is the `ceiling`), the temperature and dew point (`minus` below zero), the altimeter, then from the
remarks the peak wind (`PK WND 29035/1450`: `Peak wind two niner zero at tree five, at one four five zero Zulu.`),
a wind shift (`WSHFT 0520 FROPA`: `Wind shift at zero five two zero Zulu, frontal passage.`) and when precipitation
began and ended, a sentence per kind in the order reported (`RAB0309E0327`: `Rain began zero tree zero niner Zulu,
ended zero tree two seven Zulu.`; a thunderstorm's own times, `TSB07`, aren't said), and last the flight category.
A time given only as minutes (`RAB09`) is in the report's hour, or the hour before; in a report with no time of its
own it's said as minutes past the hour (`Rain began zero niner past the hour.`). The runway visual range and these
remarks are said only when the report has them; nothing else from the remarks is said (no sea-level pressure,
pressure tendency or precise temperature). What the report leaves out of the rest is said to be `not reported`; an
airport with no report says so. The words, the
airport's name too, follow `speech.tunings` (the Pronunciation page), as the ATIS does.

### `GET /api/speak/<code>.audio`

The same text, read aloud, as WAV (`audio/wav`, 16-bit mono at the voice's rate: 16 or 22.05 kHz from Piper, 24 kHz
from Kokoro). No authentication. With `speech.enabled` on, a speech server on another computer reads it
(`speech.engine`): Piper over the Wyoming protocol, such as Home Assistant's Piper add-on (`speech.wyoming_host`), or
Kokoro-FastAPI (`speech.kokoro_url`); README, *Spoken weather*. Each clip is kept until the airport's text changes,
so asking again is instant.

A clip has `speech.timeout` seconds (120 by default) in all, connecting and reading included; asked for twice at once,
it's made once, the second ask waiting for the first's clip or error. After the server didn't answer in time or
couldn't be reached, the Chart leaves it alone for 30 s, then 1, 2, 4 and at most 5 minutes while it still doesn't,
and answers 503 at once meanwhile; a clip already made still plays, and the first clip made, or another engine,
server, voice, speed or time limit set, ends the wait. `GET /config/speak/<code>.audio` (login needed; Config's
Test) and `/config/say.audio` ask the server even during the wait, to try one just restarted; they answer as this
route does. `/api/live`'s `speechOk` and `speechError` say how the last clip went.

Errors are plain text saying why:

| Status | Why |
|---|---|
| 404 | The airport isn't on the Chart |
| 503 | Speech is off (`speech.enabled`), or no server is set for the engine; or the server is being left alone after it didn't answer: `The speech server isn't answering; trying again in 25 s` |
| 504 | The server didn't answer in `speech.timeout`: `Kokoro didn't answer in 120 s` (or `Piper ...`) |
| 502 | The server couldn't be reached, or failed (its reason, e.g. a voice it doesn't have) |

### `GET /api/atis/<code>`, `GET /api/atis/<code>.audio`, `GET /api/atis`

An airport's real ATIS, the FAA's digital ATIS (D-ATIS) from [atis.info](https://atis.info), as text to be read aloud
(`text/plain`), and read aloud as WAV, as `/api/speak` does. No authentication. Needs `speech.atis` on (and, for
the audio, spoken weather: `speech.enabled` and a server). Only about 75 large US airports publish one;
`/api/live`'s `leds[].atis` says which of the Chart's do. An airport with arrival and departure ATIS reads both,
arrival first.

```
Houston Hobby Airport information Quebec, one seven five tree Zulu. Wind zero niner zero at six. ... ILS approach
runway one tree right approach in use. Landing and departing runway one tree right. ... Taxiway Echo closed. ...
Advise you have information Quebec.
```

The FAA's contractions are written out as words (`DEPG` departing, `OTS` out of service, `TWY EA` taxiway Echo
Alpha, `RY8R` runway eight right, `126.225` one two six point two two five), and the weather groups are read as the
AWOS reads them, the runway visual range too; the altimeter's own words in parentheses and the remarks are left out
(so no peak wind, wind shift or precipitation began and ended). Letters said as letters
(`ILS`, `VOR`) and identifiers (`VNY`) stay in capitals.

`GET /api/atis/<code>/lines` is the same ATIS line by line, for reading along: each line the FAA's text (`raw`, as
written, with the altimeter's words and the remarks) and how it's said (`said`), with the entries it comes from:

```json
{ "code": "KHOU",
  "lines": [ { "raw": "HOU ATIS INFO Q 1753Z.", "said": "Houston Hobby Airport information Quebec, one seven five tree Zulu." },
             { "raw": "LNDG AND DEPG RWY 13R.", "said": "Landing and departing runway one tree right." } ],
  "entries": [ { "type": "combined", "code": "Q", "time": "1753", "updatedAt": "2026-11-07T17:54:35Z" } ] }
```

The words follow `speech.tunings` (the Pronunciation page): whole words or phrases said another way, for every airport
or one, before the Chart's own rules. The airport's name in the first line is tuned as the AWOS's is.

`/api/atis` lists the Chart's airports that have one, with each ATIS's `type` (`combined`, `arr` or `dep`), its
information letter (`code`), its `time` (HHMM, UTC) and when atis.info last updated it (`updatedAt`):

```json
{ "KHOU": [ { "type": "combined", "code": "Q", "time": "1753", "updatedAt": "2026-11-07T17:54:35Z" } ] }
```

The Chart asks atis.info only when an ATIS is asked for: one request for every airport, at most once a minute, and
longer after a failure. Errors are plain text saying why:

| Status | Why |
|---|---|
| 404 | The airport isn't on the Chart, or has no digital ATIS |
| 503 | Spoken ATIS is off (`speech.atis`), or speech is off or has no server (the audio); or the speech server is being left alone after it didn't answer, as for `/api/speak/<code>.audio` |
| 504 | The speech server didn't answer in `speech.timeout` (the audio), as for `/api/speak/<code>.audio` |
| 502 | atis.info, or the speech server, couldn't be reached or failed |

### `GET /api/advisories`

The G-AIRMETs and SIGMETs the Advisories visualizer shows, for the Map page's areas. No authentication. The Chart
fetches both from aviationweather.gov with the METARs (every 10 minutes). Only areas starting below 18,000 ft are
included (no high-level turbulence, and no freezing level lines), and only those in effect now.

- **G-AIRMETs** (graphical AIRMETs): over the contiguous US, text AIRMETs ended in January 2025 and G-AIRMETs
  replaced them. The Chart takes the forecast snapshot nearest the current time.
- **SIGMETs**: the US convective SIGMETs (thunderstorms) and the other SIGMETs, from the US and other countries:
  thunderstorms, severe turbulence and icing, mountain wave, volcanic ash, dust and sand storms, tropical cyclones.

```json
{
  "airmet": { "fetched": 1793576671.42, "error": null },
  "sigmet": { "fetched": 1793576671.52, "error": null },
  "areas": [
    { "kind": "SIGMET", "hazard": "CONV", "name": "Convective SIGMET", "series": "41C", "qualifier": null,
      "observed": true, "base": 0, "top": 37000, "moving": "Toward 320° at 5 kt", "from": 1793573700,
      "expires": 1793580900, "text": "CONVECTIVE SIGMET 41C\nVALID UNTIL 0055Z\nLA AND CSTL WTRS\n...",
      "coords": [[31.41, -92.07], [30.53, -91.56], [29.98, -92.3]], "color": "#ff0000" },
    { "kind": "AIRMET", "hazard": "IFR", "product": "SIERRA", "name": "IFR", "base": 0, "top": null,
      "due_to": "CIG BLW 010 VIS BLW 3SM PCPN BR", "severity": null, "valid": "2026-11-02T00:00:00.000Z", "from": null,
      "expires": 1793588400, "coords": [[36.12, -91.52], [35.81, -90.11], [34.95, -90.33]], "color": "#ff7e00" }
  ]
}
```

| Field | Description |
|---|---|
| `airmet`, `sigmet` | Each feed's last fetch that worked (`fetched`, Unix time; `null` before the first) and why its last one failed (`error`). A feed that fails keeps its last areas until they expire |
| `areas` | The SIGMETs first, then the G-AIRMETs |
| `areas[].kind`, `hazard` | `AIRMET`: `IFR`, `MT_OBSC` (mountain obscuration), `TURB-LO` / `TURB-HI` (turbulence), `LLWS` (low-level wind shear), `SFC_WND` (sustained surface wind of 30 kt or more) or `ICE`. `SIGMET`: `CONV` (US convective), `TS` (thunderstorms), `TC` (tropical cyclone), `ICE`, `TURB`, `MTW` (mountain wave), `VA` (volcanic ash), `DS` (dust storm) or `SS` (sandstorm) |
| `areas[].base`, `top` | Altitudes in feet: `base` 0 is the surface (G-AIRMET icing based at the freezing level gives its lowest); `top` is `null` when none is given |
| `areas[].product` | A G-AIRMET's group: `SIERRA`, `TANGO` or `ZULU` |
| `areas[].qualifier`, `observed`, `moving`, `series`, `text` | A SIGMET's qualifier as issued (`SEV`, `OCNL SEV`, `FRQ`, `EMBD`...), whether it's observed or forecast, where it's heading, its series and its text |
| `areas[].valid` | A G-AIRMET's snapshot time (ISO) |
| `areas[].from`, `expires` | When it's valid from (SIGMETs; `null` for G-AIRMETs) and until (Unix time) |
| `areas[].coords` | The area's outline, `[lat, lon]` pairs |
| `areas[].color` | The hazard's color in the Advisories visualizer (CSS hex) |

### `GET /api/tfrs`

The TFRs (temporary flight restrictions) the TFR visualizer shows, for the Map page's outlines. No authentication.
From the FAA's [tfr.faa.gov](https://tfr.faa.gov/): its list, fetched in the background with the METARs (every 10
minutes), and each new TFR's detail for its areas. Only areas in effect now or starting within 24 hours, with a floor
below 18,000 ft, are included. TFRs without an outline (some long-running security areas) are left out.

```json
{
  "fetched": 1793578000.5,
  "error": null,
  "nearby_nm": 10,
  "areas": [
    { "notam": "6/3889", "type": "HAZARDS", "description": "BAYOU GAUCHE, LA, Thursday, October 29, 2026 through ...",
      "upcoming": false, "name": "Hazard Area1", "floor": 0, "floor_ref": "AGL", "ceiling": 2500, "ceiling_ref": "AGL",
      "from": 1793299080, "until": 1794010500, "coords": [[29.79, -90.42], [29.8, -90.39], [29.77, -90.38]],
      "url": "https://tfr.faa.gov/tfr3/?page=detail_6_3889", "color": "#ff7e00" }
  ]
}
```

| Field | Description |
|---|---|
| `fetched`, `error` | When the list was last fetched (Unix time; `null` before the first) and why the last fetch failed. The TFRs from the last list that came are kept |
| `nearby_nm` | `tfr.nearby_nm`: the TFR visualizer also shows TFRs this close to an airport |
| `areas[].type` | `VIP`, `HAZARDS`, `SECURITY`, `SPECIAL`, `AIR SHOWS/SPORTS` or `UAS PUBLIC GATHERING` |
| `areas[].upcoming` | `true` for one starting within 24 hours, `false` for one in effect now |
| `areas[].floor`, `ceiling` | In feet, `AGL` or `MSL` (`floor_ref`, `ceiling_ref`); `ceiling` is `null` when none is given |
| `areas[].from`, `until` | When the area is in effect (Unix time): `from` is `null` when no start is given (in effect), `until` when no end is given (until further notice) |
| `areas[].coords` | The area's outline, `[lat, lon]` pairs |
| `areas[].url` | The TFR's page on tfr.faa.gov |
| `areas[].color` | The type's color in the TFR visualizer (CSS hex) |

### `GET /api/traffic`

The aircraft around what the Map page is looking at (or, with no query, around the Chart's airports), from
[adsb.fi](https://adsb.fi/)'s open data. The Map page asks for it while its **Live traffic** box is ticked, and again
when the map is moved or zoomed. No authentication. The answer is gzipped when the request has `Accept-Encoding: gzip`.

Query (all three together, or none):

| Parameter | Description |
|---|---|
| `lat`, `lon` | The center of the view, in degrees |
| `nm` | The radius of the view in nautical miles, from its center to a corner. Over 500 (`max_view`) the answer has `too_wide: true` and no aircraft |
| `dlat`, `dlon` | Optional, both or neither: half the view's height and half its width, in degrees (the Map page sends them). Used only for a view over 250 NM, to lay its circles over the view's box; without them it is taken as a square. Each must be over 0, `dlat` at most 90 and `dlon` at most 180 |

A 400 for a missing or non-numeric value, a `lat` outside -90 to 90, a `lon` outside -180 to 180 (the Map page wraps it), an `nm` that is 0 or less, or too large to be a number, and a `dlat` or `dlon` alone or out of range.

The Chart asks adsb.fi only when this is requested and what it has for that place is older than
`geo.map.traffic_seconds`. A view up to 250 NM (the most one adsb.fi request covers) is one circle: it is snapped to a 0.25° grid and a circle of 40, 75, 110, 150, 200 or 250 NM that covers it (a view too close to 250 NM to snap gets its own exact circle), so
pages looking at about the same place share one fetch. A view over 250 and up to 500 NM is cut into 2 x 2 boxes (3 x 2
or 2 x 3 where that is not enough, near 500 NM and at high latitudes), each with its own circle of at most 250 NM that
holds the whole box (snapped like the above where it can be), and the aircraft from them are merged: each one (by `hex`)
once, at its newest position. Any answer (one circle's too) holds at most 1,500 aircraft: the ones nearest the middle of the circle for one circle, of the view for several. Any two fetches are at least 1.1 s
apart (adsb.fi allows one a second), however many circles, pages or places: a request fetches at most one circle and
answers at once with what the Chart has, and for a view of several circles the Chart fetches the others in the
background, one a second in turn as they come due, circles never fetched first, those of the view asked about last
first of all (`loading` is `true` until each has an answer or an error, so a page can ask again soon). So a circle is
fetched again about once an `interval` only while all the circles being looked at fit in it at one a second; with more
(18 circles take about 20 s) each one is fetched about once a round. Only one view
with a circle that has not been fetched before starts per `interval`, or sooner once the last view to start has not
been asked about for 2.5 s (the page has moved on, e.g. panning; a page waiting for a view asks every 1.2 s), so a page
looking somewhere new may get `fetched: null` first and has the aircraft on a later poll. Circles nobody asks about for 2 minutes are forgotten (at
most 19 are kept). A circle a page is still asking about (within the interval and 10 s; one never fetched, within 2.5 s) is never dropped to make room, and never-fetched circles are dropped first: when the views being looked at need more than 19 circles, a view that doesn't fit has `loading: true` and nothing fetched until another page stops asking. Nothing is fetched while no page asks. A failed fetch waits longer each time (twice the interval, doubling, at most 5 minutes; at least a minute
after adsb.fi answers 429, and then nothing is fetched for any circle; the answer's `error` says so), and keeps the aircraft from the last fetch that worked. adsb.fi's data is
free for personal, non-commercial use, and must be credited.

```json
{
  "now": 1793466896.77,
  "interval": 5.0,
  "fetched": 1793466896.42,
  "error": null,
  "center": [30.41495, -93.75705],
  "radius": 216,
  "source": { "name": "adsb.fi", "url": "https://adsb.fi/" },
  "too_wide": false,
  "max_view": 500,
  "circles": [
    { "center": [30.41495, -93.75705], "radius": 216, "fetched": 1793466896.42, "error": null }
  ],
  "loading": false,
  "aircraft": [
    {
      "hex": "a0822c", "flight": "UCA4878", "reg": "N13161", "type": "E45X", "desc": "EMBRAER ERJ-145XR",
      "operator": "UNITED AIRLINES INC", "lat": 30.006683, "lon": -95.498765, "ground": false, "alt": 2450,
      "gs": 211.0, "track": 90.54, "vrate": -1152, "squawk": "4561", "emergency": null, "category": "A2",
      "kind": "small", "at": 1793466896.25
    }
  ]
}
```

| Field | Description |
|---|---|
| `now`, `fetched` | Unix times on the Chart's clock: now, and the last fetch that worked (`null` before the first). For a view of several circles, the oldest of their last fetches that worked (`null` until one has) |
| `interval` | Seconds between fetches: `geo.map.traffic_seconds`, kept between 2 and 60 |
| `error` | Why the last fetch failed (e.g. `couldn't reach adsb.fi: …`, `no airport positions yet`), else `null`. For several circles, only when every circle's last fetch failed (the first one's error); one failing leaves `error` `null` and the other circles' aircraft shown, and `circles[].error` says which. While adsb.fi's 429 wait lasts it is `adsb.fi says too many requests` |
| `center`, `radius` | The circle the aircraft are from: for a view up to 250 NM, the snapped circle above; with no query, around every airport plus 25 NM, at most 250 NM (adsb.fi's limit). For a view of several circles, a circle around all of them, centered on the view's center (so `radius` can be over 250). `null` before the first fetch worked |
| `too_wide`, `max_view` | `true` when the view's `nm` is over `max_view` (500), or its `dlat`/`dlon` box is too big for 6 circles: no aircraft, and nothing fetched |
| `circles[]` | Each adsb.fi circle the view is made of (one up to 250 NM, 4 to 6 over it; none for a view too wide): its `center` and `radius` (NM, at most 250), and its own `fetched` and `error` (as above) |
| `loading` | `true` while `error` is `null` and a circle of the view has nothing yet and no error of its own (still to be fetched, or waiting for room, see above): the aircraft so far are in `aircraft[]`, and more come on a later poll |
| `aircraft[]` | Aircraft with a position no older than 60 s, each once (by `hex`) however many circles saw it, at most 1,500 in any answer (one circle's and the airports' too; the ones nearest the circle's own center are kept for one circle, the view's center for several). Ones on the ground only with `geo.map.traffic_ground` |
| `aircraft[].alt` | Barometric altitude in feet (the GPS one if there's none); `null` on the ground |
| `aircraft[].gs`, `track`, `vrate` | Ground speed (kt), track (degrees true) and vertical rate (ft/min); `null` when not sent |
| `aircraft[].category` | The ADS-B emitter category the aircraft sends (`A1` to `A7`, `B1` to `B7`, `C1` to `C3`), `null` if none |
| `aircraft[].kind` | What the Map page draws, from `category`: `light` (A1, and B4 ultralights), `small` (A2, and A6 high performance), `large` (A3, A4), `heavy` (A5), `helicopter` (A7), `glider` (B1), `balloon` (B2), `drone` (B6), `vehicle` (C1, C2), else `unknown`. Some ICAO types override it: `super` for the biggest (A388, 747, An-124, C-5…), and `helicopter` for common helicopter types, since many send `A1` |
| `aircraft[].emergency` | adsb.fi's emergency status (e.g. `general`), `null` for none. Squawks 7500, 7600 and 7700 are in `squawk` |
| `aircraft[].at` | When the position was reported (the Chart's clock). The Map page moves each aircraft along its track from there |

## Control

These endpoints change the Chart immediately. Except for auto-rotate, nothing they change is saved to `config.json`, so the changes are lost on restart. Each one returns the HTML of a UI page; ignore it.

| Endpoint | Description |
|---|---|
| `GET /brightness/<level>` | Set pixel brightness, `0.0`–`1.0`; the Chart ignores values outside that range. The dimming schedule overrides it at the next dawn, sunrise, sunset or dusk. |
| `GET /display/on`, `GET /display/off` | Turn the Micro on or off (blank). Not saved: it's back on when the Chart restarts. A 409 if the screen is turned off in Config (`display_screen.enabled`), which is the saved setting. |
| `GET /visualizer/<id>` | Switch to a visualizer by its id, e.g. `/visualizer/wind_direction`, or by its number, `/visualizer/3` (see the table below). A 404 for one there isn't. |
| `POST /api/forecast-step` | The forecast time picker for Flight Category Forecast and Precipitation Forecast. Needs `Content-Type: application/json` (any other content type, an empty body or malformed JSON gets a 400 `invalid`). Body JSON `{"index": n}`, `n` a whole number from 0 to 3: `1`, `2` and `3` hold the pixels (and so the Web map, the Cockpit, the Copilot and the Micro) at +3h, +6h or +12h for `visualizer.forecast_pin_minutes`, instead of stepping; `0` (Now) lets them step by themselves again, starting over at Now (also when no step is held: it always restarts the steps at Now). Picking the step already held starts its time again. Needs no login, like `/visualizer/<id>`. Answers `{"ok": true, "step": <`/api/live`'s `visualizer.step`>}`. Errors are JSON, `{"error": "message", "reason": "..."}`: a 400 `invalid` (the body is not a JSON object (see the content type above), or `index` is missing, not a whole number (a boolean or `1.5` is refused) or not a step the visualizer has) and a 409 `no_steps` (the visualizer running has no steps). A GET is a 405. New METARs and settings changes keep the held step; another visualizer picked by hand (picking the one already running changes nothing), `0`, or the time running out lets go of it. Auto-rotate skips its turns while a step is held and rotates again once it is let go of or runs out. Home Assistant and the Copilot's tappable step chips call it (the Copilot sends `{"index": n}` and then reads `visualizer.step`: `labels`, `index`, `pinned`, `pinnedIndex` and `pinSecondsLeft`). A Chart without the pin fields in `visualizer.step`, or without this endpoint (a 404 or 405), leaves the Copilot's chips showing the step only, and a tap says "Update the Chart to pick a time". `/map/legend`'s step items are `<li data-step="n">` holding a button (the held one has class `held`, the one stepping `on`) and a `steps-note` item ("Holding +6h") that the pages fill in with the count from `pinSecondsLeft`. |
| `GET /visualizer/next` | Next visualizer; after the last one it goes back to the first |
| `GET /visualizer/previous` | Previous visualizer; before the first one it goes to the last |
| `GET /visualizer/auto_rotate/on`, `GET /visualizer/auto_rotate/off` | Turn auto-rotate on or off (the Cockpit's switch). Saved, as `visualizer.auto_rotate.enabled`, though it needs no login: it changes only that setting. The timer starts again now. |
| `GET /visualizer/<id>/skip`, `GET /visualizer/<id>/unskip` | Leave a visualizer out of auto-rotate, or put it back (the Cockpit's press-and-hold; any client may use it). `<id>` is an id or a number, as in `/visualizer/<id>`. Saved in `visualizer.auto_rotate.skip` (checked like `/config/edit`), though it needs no login: it changes only that setting. Unlike the other routes here, the answer is JSON: `{"id": "wind", "skipped": true, "skip": ["wind"]}` (`skip` is the whole list after the change). Repeating one changes nothing. Changing the skip list neither restarts the auto-rotate countdown (`next` stays) nor refreshes the LEDs (this holds for `/config/edit/visualizer.auto_rotate.skip` too; `enabled` and `seconds` still restart it). A 400 for an unknown visualizer, for skipping an exclusive one (Rainbow, Chase: always left out, nothing to save; unskipping one is a harmless 200 with `"skipped": false`), and for skipping the last one that auto-rotate still shows (at least one non-exclusive visualizer always stays); its body is JSON, `{"error": "message", "reason": "unknown" | "exclusive" | "last"}`. Skipping the running visualizer is fine: it keeps running, and picking a skipped one by hand still works. `skipped` in `/api/status`'s `visualizers` and `skip` in `/api/live`'s `visualizer.autoRotate` say which are left out (an exclusive visualizer is always left out but shows `"skipped": false`, since it isn't in the list). |
| `GET /locate/<pixel>` | Pulse one pixel white, once (about a second). The other pixels keep animating meanwhile, and the pixel goes back to its own look at the end. The request returns when the pulse is over. A second locate of the same pixel during a pulse starts it again (the first request returns then). Ignored while an exclusive visualizer is running, and for a hidden pixel. |
| `GET /led/init_sequence/play` | Play the startup sequence (`led.init_sequence`) once now, whether or not `led.inittest` is on. Returns at once. |
| `GET /fetch` | Fetch METARs from aviationweather.gov now. **The request does not return until the fetch finishes**; other requests are answered in the meantime. Only one METAR fetch runs at a time: if one is already under way (the regular fetch, a retry, or a new airport's), the request waits up to 20 s for it to end, then fetches. That is usually a few seconds, but up to about 80 s in the worst case (it was about 30 s). If that fetch is still running after 20 s, the answer is a 503 (`A METAR fetch is already running; try again in a moment`) and nothing is fetched. If the fetch fails with an unexpected error, the answer is a 500 with the reason (`The METAR fetch failed: ...`); METARs that don't come (aviationweather.gov not answering, or sending something unreadable) are not an error here: the answer is still 200, the old data stays, and the fetch is tried again every minute, as after a failed regular fetch. The next regular fetch is then a whole 10 minutes later (`/api/live`'s `fetch.next`); a 503 or a 500 leaves it where it was. |

With auto-rotate on, a visualizer picked with `/visualizer/<id>`, `next` or `previous` is shown for the whole auto-rotate delay before the next change.

Visualizers:

| # | Id | Name | Exclusive |
|---|---|---|---|
| 0 | `flight_category` | Flight Category | |
| 1 | `wind` | Wind | |
| 2 | `wind_gusts` | Wind Gusts | |
| 3 | `wind_direction` | Wind Direction | |
| 4 | `pressure` | Pressure | |
| 5 | `precipitation` | Precipitation | |
| 6 | `temperature` | Temperature | |
| 7 | `visibility` | Visibility | |
| 8 | `density_altitude` | Density Altitude | |
| 9 | `ceiling` | Ceiling | |
| 10 | `dewpoint_spread` | Dewpoint Spread | |
| 11 | `advisories` | Advisories | |
| 12 | `tfr` | TFR | |
| 13 | `faa_delays` | FAA Delays | |
| 14 | `flight_category_forecast` | Flight Category Forecast | |
| 15 | `precipitation_forecast` | Precipitation Forecast | |
| 16 | `rainbow` | Rainbow | yes |
| 17 | `chase` | Chase | yes |

Use the id in scripts and automations: it never changes, while a number moves when a visualizer is added before
it (Wind Direction after 3.0.1, Advisories and TFR after 3.1.0, Precipitation Forecast and FAA Delays later each did) and a name can be reworded. `config.json`
saves ids; one saved before ids (`visualizer.active` a number, with `visualizer.numbering`) is converted when the
map starts, keeping the same visualizer.

```sh
curl http://metarmap.local/brightness/0.25
curl http://metarmap.local/visualizer/wind
```

## Configuration (auth)

### `GET /config/edit/<key>/<value>`

Saves one value to `config.json`, then refreshes the active visualizer. `key` is the dotted path to the setting, such as `lightning.animation` or `display_screen.delay`.

- **Booleans:** send `true` or `false`.
- **Numbers:** send them as-is, for example `5` or `0.25`.
- **Strings:** URL-encode them, for example `geo.map.chart` → `Dallas-Ft%20Worth`. Quoting them (`%22Dallas%22`) also still works.

Each value is checked against the setting's type: an unknown setting or a value that doesn't fit is a 400 with the reason.

Settings that apply right away:
- `display_screen.enabled`: turns the Micro on or off (blank)
- `tfr.nearby_nm`: the TFR visualizer also shows a TFR this close to an airport (dim), 0 to 50 NM; 0 is inside only. 10 by default. Applies right away
- `lightning.animation`: a double flicker every 2 s on airports with lightning at, over or near them (an `LTG` remark with no distance, `OHD` or `VC`; not distant lightning alone, `LTG DSNT`) or a thunderstorm (`TS`, `TSRA`, `VCTS`...), over whatever every weather visualizer shows; Rainbow and Chase are unaffected. Off: no flashes anywhere (Precipitation still shows a thunderstorm: its precipitation, else yellow)
- `visualizer.transition`: how the Chart's pixels change when the visualizer changes, by any route (a button, auto-rotate, the Micro, a client): `cut` (at once, the default), `dissolve` (each pixel blends from its color to the new one) or `dip` (each pixel fades to dark, then up to the new color). Always 0.5 s. Pixels only: the Map page switches at once. Any other value is a 400 (Config > Visualizers > Global)
- `visualizer.missing_data_blink`: the slow red blink on an airport whose report lacks what the visualizer shows (no flight category, visibility or sky condition; no wind speed; weather codes the Chart doesn't know...), in every visualizer. `false`: those pixels stay dark, and the legends say *Off*. `true` by default. An airport that is only waiting for a feed's first data (G-AIRMETs and SIGMETs, the TFR list, the FAA status) is not missing data: it breathes dim white (legend `key` `waiting`, `effect` `pulse`) until the data comes, with this setting on or off. An airport whose position is unknown is still missing data in Advisories and TFR.
- `visualizer.estimated_category_breathing`: an estimated flight category (the station reported visibility or clouds, but no category) breathes slowly. `false`: a steady color, like a reported category; the Micro still marks it (`VFR*`). `true` by default
- `visualizer.forecast_step_seconds`: Flight Category Forecast and Precipitation Forecast show each step (now, +3, +6 and +12 hours) this many seconds (2-30), fading into the next. `6` by default (Config > Visualizers > Forecast)
- `visualizer.forecast_pin_minutes`: how long a step picked with `POST /api/forecast-step` (the legend's +3h, +6h and +12h buttons) is held before the forecast visualizers step by themselves again, 1-120 minutes. `15` by default (Config > Visualizers > Forecast, **Hold a picked step**). Another visualizer picked by hand clears the hold (picking the one already running changes nothing); auto-rotate waits while a step is held.
- `visualizer.forecast_include_tempo`: the forecast visualizers count a TEMPO or PROB group of the TAF when it is worse than the base forecast: the worst flight category in effect (Flight Category Forecast), the most significant weather (Precipitation Forecast). `false`: the base forecast, FM and BECMG groups only. `true` by default (Config > Visualizers > Forecast)
- `visualizer.legend_in_use_only`: the legends on Home, Map and Cockpit list only the entries the pixels are showing now (e.g. only VFR and MVFR), and follow them as they change. `false` (everything the visualizer can show) by default
- `lightning.forecast`: `true`: Flight Category Forecast and Precipitation Forecast flash lightning too; `false`: they show no lightning flashes and no lightning legend entry. The other visualizers always follow `lightning.animation` (off there means no lightning anywhere). `false` by default (Config > Visualizers > Forecast, shown only while Lightning animation is on)
- `lightning.color`: the flicker's color, `yellow` (the default) or `white`; anything else is a 400. Precipitation's thunderstorm stays yellow either way (its snow is white)
- `display_screen.locate_active`
- `display_screen.delay`
- `display_screen.shows`: what the Micro shows: `airports` (each airport in turn, with its pixel's pulse; the default) or `visualizer` (the active visualizer's short name and icon, redrawn when it changes, with no pulses, and with auto-rotate on a thin countdown bar along the bottom, `display.screen.bar` in `/api/live`); anything else is a 400. Applies right away
- `update.channel`: what **Update** installs: `releases` (the newest release tag, never an older one; the default), `latest` (the newest commit on GitHub, released or not, for testing) or, only with `dev_mode`, `branch` (the newest commit of `update.branch`, even after a force push)
- `update.branch`: the branch on GitHub the `branch` channel follows, e.g. `/config/edit/update.branch/feature/radar`. A name starting with `-`, with `..` or with spaces is a 400

`dev_mode` (top level, `false` by default) can only be changed by editing `config.json` by hand: `/config/edit/dev_mode/…` is a 400. With it on, Config > System > Software offers **Branch** under *Update to*, with a list of GitHub's branches (refreshed by each check: push a branch, then **Check now**). Turning it off makes a `branch` channel act as `releases`; the saved channel and branch stay. It also turns on mock METARs on the Airports page (see *Mock METARs*).
- `led.brightness.normal`, `led.brightness.dimmed`, `led.brightness.off`: the level in use now changes right away; the others take over at their sun time
- `led.quiet_hours.enabled`, `led.quiet_hours.start`, `led.quiet_hours.end`: the pixels are off (0%), and the Micro blank, from the start time to the end time, in the Pi's local time; the window can cross midnight. Times are 24-hour `HH:MM` (e.g. `/config/edit/led.quiet_hours.start/22:30`); anything else is a 400. Changes apply right away
- `led.inittest`: whether the startup sequence plays when the Chart starts; turning it on also plays it once now. With quiet hours on, it also plays when they end, and when they begin the same sequence takes the Chart dark (the same path, each pixel from its color to dark; Comet runs the other way, leaving the strip dark). Only at the scheduled times, not when a settings change starts or ends quiet hours, and not while the pixels are at 0% anyway
- `led.init_sequence`: the startup sequence: `comet` (a rainbow along the strip; the default), `center_out` (the Chart fades in from the middle of the box around the airports out to its edges), `edges_in` (from the edges in to the middle), `sweep` (across the Chart, from `led.init_sweep_from`), `radar` (a beam from north, clockwise) or `sparkle` (one pixel at a time, in random order). All but `comet` fade each pixel in to its visualizer color over 3 seconds. Changing it plays it once now
- `led.init_sweep_from`: where `sweep` starts: `W` (west to east; the default), `NW`, `N`, `NE`, `E`, `SE`, `S` or `SW`. Changing it plays the sequence once now
- `led.dim_on_refresh`: the pixels fade to half their brightness while METARs are fetched (at least a second), then fade back
- `speech.enabled`: spoken weather on or off (`/api/speak/<code>.audio`, and the AWOS buttons on the METARs page and the Cockpit)
- `speech.engine`: the speech server: `wyoming` (Piper, e.g. Home Assistant's add-on) or `kokoro` (Kokoro-FastAPI)
- `speech.wyoming_host`, `speech.wyoming_port`, `speech.wyoming_voice`: the Piper server (Home Assistant's address; port 10200) and the voice to ask it for (e.g. `en_US-lessac-medium`; empty: its own). An empty host or voice is sent as `-`
- `speech.atis`: the spoken ATIS on or off (`/api/atis`, from atis.info; off by default)
- `speech.tunings`: the Pronunciation page's list, `[{"text": "MNSTR", "say": "monster", "airport": ""}]` (`airport` empty for every airport). Saved as a whole with `POST /config/tunings` and `{"tunings": [...]}` (login needed), not with `/config/edit`. `GET /config/say.audio?text=...` (login needed) reads any words aloud as WAV, at most 200 characters, for the page's speaker beside each tuning: 400 for no words or too many, 502, 503 and 504 as for `/api/speak/<code>.audio` (it asks the server even while the Chart leaves it alone, so no 503 for that)
- `speech.kokoro_url`, `speech.kokoro_voice`, `speech.kokoro_speed`: the Kokoro server (e.g. `/config/edit/speech.kokoro_url/192.168.0.164:8880`; `http://` is added), its voice (e.g. `af_heart`) and speed (0.5 to 2). An empty address is sent as `-`
- `speech.timeout`: the most seconds a spoken clip may take, either engine (5 to 300; 120 by default). Past it the audio routes answer 504, and the Chart leaves the server alone a while (503); see `/api/speak/<code>.audio`
- `visualizer.active`, the default visualizer used at startup, by id (`/config/edit/visualizer.active/wind`); a number is taken too and saved as the id. An unknown one is a 400. Saving it doesn't change the visualizer that's running now; use `/visualizer/<id>` for that.
- `visualizer.auto_rotate.enabled`
- `visualizer.auto_rotate.delay_seconds` (the new delay starts counting when it's saved)
- `visualizer.auto_rotate.skip`: the visualizers auto-rotate leaves out, as a JSON list of ids, e.g. `/config/edit/visualizer.auto_rotate.skip/%5B%22wind%22%2C%22wind_gusts%22%5D` for `["wind","wind_gusts"]` (`[]` leaves none out). Names and numbers are taken too, and saved as ids; an unknown one is a 400. Exclusive visualizers (`"exclusive": true` in `/api/status`) are always left out. `/visualizer/<id>/skip` and `/unskip` edit this list one visualizer at a time, with no login (see *Control*); here, a list that leaves out every visualizer is accepted, and auto-rotate then stays on the current one. The previous/next buttons still go to every visualizer.
- `visualizer.auto_rotate.skip_dark`: auto-rotate also leaves out a visualizer while it would show nothing: every pixel and virtual airport off (e.g. Precipitation on a dry day, or Advisories with none in effect). A red "METAR not available" blink counts as showing something. If every other visualizer is dark, the current one stays

Map page settings (apply the next time the Map page is opened):
- `geo.map.background`: `sectional`, `satellite` or `radar`
- `geo.map.chart_type`: `sectional`, `terminal` (VFR Terminal Area) or `ifr_low` (IFR Enroute Low)
- `geo.map.chart`: the sectional name, as listed in [sectionals.json](src/metarmap/web/static/sectionals.json), such as `Houston`. If it's missing or unknown, the Chart uses the sectional that covers the most airports.
- `geo.map.view`: `airports` (fit to the airports), `chart` (the whole sectional) or `custom` (`geo.map.center` and `geo.map.zoom`)
- `geo.map.traffic_seconds`: how often live traffic is fetched from adsb.fi (see `/api/traffic`), 2 to 60 seconds,
  5 by default. adsb.fi allows one request a second; anything outside that range is a 400. Applies right away
- `geo.map.traffic_ground`: `true` to show aircraft on the ground too (off by default). Applies right away

```sh
curl -u metar:map http://metarmap.local/config/edit/lightning.animation/false
curl -u metar:map http://metarmap.local/config/edit/display_screen.delay/10
```

### Airports

The airports are the `airports` list in `config.json`, one entry per pixel in the order the pixels are wired:
`{"code": "KHOU", "name": "Hobby", "display": true}`. A pixel with no airport has `"code": ""`. A **Hidden Pixel** is a
pixel that is wired into the string but shows nothing and is not an airport (a plan uses one to bridge a gap between
two airports, so the string needs no cut): `{"code": "", "name": "", "display": false, "skip": true}`. `skip` is only
written to `config.json` when it is `true` (an older file is unchanged), a Hidden Pixel always has an empty code and
is always on the strip (never a virtual airport). It is dark in every visualizer, Rainbow and Chase leave it dark
too, and Locate ignores it (nothing pulses, on the strip or on the web map); the startup sequence and the test
pattern still light every pixel, hidden ones included, since they check the hardware. **Nothing changes in what
other programs see:** a Hidden Pixel, like any pixel with no airport, is left out of `/api/status`'s `airports` and
`/api/live`'s `leds` (there is no `skip` key there), and the other pixels keep their `pixel` numbers (the gap is
simply there). The list has
`led.count` entries, then `led.virtual_count` virtual airports: airports with no pixel, shown on the Map page and in
`/api/status` (for Home Assistant), and on the Micro if their `display` is on, with the code in a dashed box. `/config/edit/led.count/<n>`
also adds pixels with no airport at the end of the strip, or removes the airports on the last pixels; the virtual
airports after them are kept. `/config/edit/led.virtual_count/<n>` adds or removes virtual airports at the end. The
two together are at most 1000 airports (each is part of every METAR fetch). `led.count` can be 0: the Chart then
opens no LED strip and every airport is virtual. A new pixel count takes effect after a restart, except without an
LED strip (the in-memory one), where it takes effect right away.

`<led>` counts from 0. In a URL, `-` stands for an empty code or name.

| Endpoint | Description |
|---|---|
| `GET /config/airports/<led>/code/<code>` | Set the airport on a pixel: a 3-4 character ICAO code, or `-` for none. A new code replaces the name with the new airport's (from aviationweather.gov's station information), and METARs are fetched in the background. |
| `GET /config/airports/<led>/name/<name>` | Set the airport's name, shown in the web UI. An empty name (`-`) is filled in with the airport's name after the next METAR fetch. |
| `GET /config/airports/<led>/display/<true\|false>` | Whether the airport is shown on the Micro. A 400 for a Hidden Pixel (it has no airport to show) |
| `GET /config/airports/<led>/skip/<true\|false>` | Turn the **Hidden Pixel** switch on or off for a pixel. The sentences count pixels from 1 (the route's `<led>` counts from 0). A 400 (nothing changes) to turn it on for a pixel that has an airport (`pixel 3 has the airport KHOU: remove the airport first (clear its code), then turn Hidden Pixel on`) or for a virtual airport (`virtual airport 1 has no pixel: Hidden Pixel is for a pixel on the strip`); turning it on also takes the OLED flag off. Giving a Hidden Pixel an airport (`.../code/<code>`, or the older by-code edit) is a 400 until the switch is off (`pixel 3 is a Hidden Pixel: turn Hidden Pixel off before giving it the airport KIAH`). Clearing its code (`-`) is fine. Published to the Chart as `airports.skip`, which refreshes the pixels |
| `GET /config/airports/move/<from>/<to>` | Move the airport on pixel `from` to pixel `to`; the airports in between shift by one (a Hidden Pixel moves with its row). A 400, nothing moved, for a move that would push a Hidden Pixel past the strip, among the virtual airports |
| `POST /config/airports/mock` | `dev_mode` only (a 400 without it): the Airports page's *Mock METAR* field. `{"pixel": 0, "metar": "METAR KDWH 272353Z AUTO 08003KT 9SM CLR 21/18 A3014"}` saves it as the airport's `mock_metar` in `config.json` and shows it at once, and after every fetch, in place of the fetched report; `"metar": ""` goes back to the real one. Text that doesn't start like a METAR (airport code, then the time) is a 400. Answers `{"code", "mock", "flightCategory"}`. See *Mock METARs* below. |
| `GET /config/airports/edit/<oldcode>/<newcode>` | Older, by code: change the first airport with `oldcode` to `newcode` |
| `GET /config/airports/edit/prop/<airport>/<key>/<value>` | Older, by code: set `text` (the name) or `display` of the first airport with that code (not `mock_metar`: a 400) |

#### Mock METARs (`dev_mode`)

To test a report on the Chart, type a raw METAR in an airport's *Mock METAR* field on the Airports page (shown only with `dev_mode`), or put it in `config.json` as the airport's `"mock_metar"` (then restart). It replaces that airport's real report everywhere: the pixels, the Micro, Home Assistant and the web pages, until it's cleared. The Chart reads the report's body: wind (`KT` or `MPS`), visibility (`9SM`, `1 1/2SM`, `M1/4SM`, `P6SM`, meters, `CAVOK`), weather codes, clouds and `VV`, temperature/dewpoint, and the altimeter (`A` or `Q`); of the remarks, only the lightning groups (`LTG`, `OCNL LTGICCG OHD`, `LTG DSNT W`...), which set `lightning` as a fetched report's do (not for distant lightning alone; in a report without `RMK`, a lightning group anywhere counts). The flight category comes from the visibility and ceiling (FAA limits), and the time from `DDHHMMZ` (this month, or last month if that day is still ahead). The airport's name and position stay its real station's. A mocked airport says `mock` on the Home, METARs and Airports pages and in the Map popup, and has `"mock": true` in `/api/status`, `/api/live` and `/api/metar/<code>`; the pixels and the Micro look as a real report would. With `dev_mode` off, saved mocks are ignored. Changing the airport's code removes its mock.

All of them save `config.json`, update the pixels, restart the Micro's loop, and redirect to `/config/airports`.
A pixel number or code that doesn't exist is a 404; a bad code or value is a 400.

Older maps kept the airports in a separate `airports.json`. The first start of a version with the `airports` list
moves them into `config.json` (`NULL...` placeholders become pixels with no airport) and leaves `airports.json` as a
backup. Airports past `led.count` in an older file (they were already on the Map page only) become virtual airports.

### Login and Wi-Fi

Both take a JSON body (`Content-Type: application/json`) so passwords never appear in a URL, and both need
authentication. A bad value is a 400 with the reason.

| Endpoint | Description |
|---|---|
| `POST /config/login` | `{"user": "pilot", "password": "..."}`: sets the web UI login. On a Raspberry Pi (only), the password also becomes the Linux password of the Pi's login user (the owner of the `metarmap2` folder, e.g. `pi`), set with `chpasswd`; that happens first, and if it fails nothing changes (500). Leave out `password` to change only the user name, which is stored in lower case. Returns `{"user": "pilot", "linux_password": "changed for pi"}` (or `"skipped (not a Raspberry Pi)"` on any other machine, or `"skipped (not running as root)"`). The old login stops working at once. |
| `POST /config/wifi` | `{"ssid": "Cabin", "password": "..."}` (no password for an open network): switches the Pi to that Wi-Fi network 3 seconds after answering `202 {"ssid": "Cabin", "current": "HomeNet", "delay": 3}`. The current network is kept, so if the Pi can't join the new one it goes back. Uses NetworkManager (Bookworm) or `wpa_supplicant` (Bullseye). |

```sh
curl -u metar:map -H 'Content-Type: application/json' -d '{"user": "pilot", "password": "n3w pass"}' \
     http://metarmap.local/config/login
```

## Maintenance (auth)

| Endpoint | Description |
|---|---|
| `GET /update` | Updates the Chart from GitHub as `update.channel` says, keeping `config.json` (and an older `airports.json`): on `releases`, the newest release tag (`v2.9.0`), only if it's newer than the running version; on `latest`, the newest commit; on `branch` (`dev_mode`), the newest commit of `update.branch`. Waits until it's done and returns the output as HTML. Restart afterwards to use the new code (the web UI's Update and Install buttons restart the Chart for you when new code was installed). |
| `POST /update/start` | Starts the same update in the background (or reports the one already running) and returns its progress, as below. Used by the web UI's progress bar. With a JSON body `{"version": "v2.7.0"}` it installs that release instead, older or newer, whatever the channel. A `version` that isn't a release version is a 400. |
| `POST /update/packages` | Installs the zeroconf package with `pip` in the background (Home's "Install network discovery" button, which shows while `web_server.announce` is on and the package is missing) and returns its progress. The Chart starts announcing itself when it is installed, with no restart. |
| `GET /update/packages/progress` | Progress of that install, in the same shape as `/update/progress`; `changed` is true once zeroconf is installed, and `errors` holds the last lines of pip's output if it failed. `label` is the stage pip is at, and `elapsed` the whole seconds it has run (to its end once `done`; Home counts them on its button); every line pip prints is also in `metarmap.log` as `pip: ...`. pip is stopped after 15 minutes. |
| `GET /update/progress` | Progress of the update started with `/update/start`: `{"fraction": 0.4, "label": "Downloading the update", "done": false, "ok": null, "changed": null, "target": "v2.9.0", "message": "", "errors": []}`. When `done`, `ok` says whether it worked, `changed` whether new code was installed, `target` what was installed (a release tag, or a commit on the `latest` channel), `message` a one-line summary such as `Installed v2.9.0` or `Already on the newest release (v2.8.4)`, and `errors` holds git's error messages. |
| `GET /update/check` | Asks GitHub now what's newest (the Chart also does this when it starts and every 6 hours) and returns the same object as `update` in `/api/status`. |
| `GET /restart` | Clears the pixels and restarts the Chart's process. The connection usually drops before a response is sent. |

## Chart Planner (auth)

The planner behind `/config/planner` lays airports out on a board and returns a build sheet. Planning only reads: it
never changes the Chart's settings (applying a finished plan is a separate step, "Applying a plan" below). It runs as
one background job; only one runs at a time. The airport fetch of a national
chart is about 280 requests, sent 3 at a time but never faster than about 92 a minute in all (aviationweather.gov limits
a client to 100 requests a minute), so it takes minutes (never under three, and longer when the API is slow; a whole national chart has not been timed yet); a fetch
still running after 15 minutes gives up (the plan after it has its own 15 minute limit, below). If the weather service
answers 429 (too many requests), all three workers pause for its `Retry-After` (at least 2 s, at most 30 s), the requests
that were already queued wait out the pause too, and the gap between requests grows by half, once per burst of 429s and
never past 5 s.

| Endpoint | Description |
|---|---|
| `POST /config/planner/plan` | Starts a plan from a JSON body (below) and answers `202` with the job. A value that can't be used (or a body that is not JSON, `400`, or over 100 KB, `413`) is `{"error": "<sentence>", "reason": "invalid"}` and nothing starts (a code or value it echoes back is cut to 40 characters; a number too big to read, such as a 400-digit integer, is refused like any other bad number). While a plan runs the answer is `409` with the running job's fields plus `"reason": "running"` and `"error": "A plan is already running"`. |
| `GET /config/planner/progress` | The job: `{"id", "idle", "fraction", "label", "done", "ok", "cancelled", "message", "error", "elapsed", "params", "result", "loaded"}`, plus `"fetched_at"` and `"stale"` once an airport fetch has finished. `loaded` is `null` for a plan made here, and `{"id", "name", "saved_at"}` for a job that was loaded from a saved plan ("Saved plans" below). `fraction` is 0 to 1 and never goes down; it is `null` only at the start of an airport fetch (`label` `Fetching airports from aviationweather.gov`), until the fetch first reports. For a recommended plan the fetch fills 0 to 0.6 (`label` `Downloading stations: tile 87 of 270`; the total can grow when a dense tile splits), 0.6 to 0.7 (`Downloading airport details: batch 5 of 25`), and the rest of the plan (finding positions, choosing, planning, the board-size trials) 0.7 to 1.0; a pasted list or the current airports have no download and use 0 to 1. The download is also kept in pieces in `planner-cache/` next to `config.json`: each 2.5 degree tile's stations for a day (`tiles.json`) and each airport's details for 30 days (`details.json`). Cached tiles count as done at once, so `Downloading stations: tile N of M` may start partway through, and the details batch count covers only the airports not yet cached. When airports saved in the last day answer (the whole-answer copy, or every tile and every airport's details from those two caches), nothing is downloaded, there is no download label, and the result's `notes` says `The airports came from the copy saved 7 minutes ago.` `fetched_at` is the time of that copy; for a plan pieced partly from cached tiles it is the date of the oldest cached tile used (cached details do not change it), and for a fresh download it is the end of the fetch. Keys of the job that start with `_` are internal and are not in the JSON. `elapsed` is whole seconds; `params` is the body that was accepted (so a reloaded page can fill the form again); `result` is `null` until `done` and `ok`. Before any job `idle` is true and `done` is true. The job `id` is a whole number that goes up by one per job (a plan or a Load) and starts at a random number each time the Chart starts, so an id from before a restart never matches a new job. The last job stays until the next one starts. |
| `POST /config/planner/cancel` | Asks the running job to stop and answers with the job; its `label` is `Cancelling` until it ends with `cancelled` true. The airport fetch sends no new request (a request already sent finishes, up to 30 s), and choosing and planning stop between their sweeps and passes (they ask every few pins, and measured on a Mac with 1000 airports the longest time between two questions was 0.01 s with the defaults and 0.14 s for the worst input allowed; a Pi Zero is 20 to 40 times slower, so a few seconds there, and one position lookup request can take up to 8 s before a cancel is seen); a cancel that comes after the last step still ends the job as cancelled, never as a success. Nothing running: the job as it is. |

Request body of `POST /config/planner/plan` (all but `chart` optional; numbers may be strings):

| Key | Default | |
|---|---|---|
| `chart` | | A sectional's name or `US Wall Planning` (case is ignored; an unknown name is a `400`) |
| `source` | `current` | `current` (the Chart's pixels' airports), `paste` or `recommended` (METAR stations in the chart's box, from aviationweather.gov, cached for a day) |
| `codes` | `[]` | For `paste`: a list of text codes, or text with spaces, commas or lines between the codes (at most 10000 entries, 1000 airports once the duplicates are gone) |
| `must_keep` | `[]` | Codes never dropped, and the only ones kept from your own airports when `source` is `recommended`: the page ticks the current airports for you unless `start_fresh` is true, so an API caller lists the ones to keep. A code that is not among the airports being planned is listed in `left_out`. More codes than the Chart can take (1000 pixels minus the virtual airports) is a `400` before anything starts |
| `start_fresh` | `false` | `true` or `false` (the text `"false"` is a `400`). Only decides which current airports the page ticks as must keep; the plan keeps exactly `must_keep` |
| `target` | `"strings"` | `recommended` only: `"strings"` (a number of whole strings of `string_len`, see `strings`), `"max"` (as many as fit) or a whole number of airports (1 up to the Chart's 1000-pixel limit). Every target stops at 1000 pixels minus the virtual airports, and `notes` says so when that limit applied. If fewer airports fit than the target asks for, `notes` says how many fit and that a larger board or a smaller minimum spacing would fit more. A pasted or current list over that limit is a failed job |
| `strings` | the strings `must_keep` fills | Whole number, at least 1: with `target` `"strings"`, the plan fills this many strings of `string_len` pixels (`strings` x `string_len` airports). Empty or missing: the strings the `must_keep` airports already need, `max(1, ceil(must_keep / string_len))`, which adds nothing when they fill whole strings, so raise it to ask for more. A number too small for `must_keep` is raised to what they need, and `notes` says so. Ignored (answered as `null` in `params`) for any other `target` |
| `coverage` | `0` | 0 to 1: importance first (0) to evenly spread (1) |
| `width_in`, `height_in` | `32`, the chart's board shape | Board in inches (above 0, at most 400). `height_in` empty or missing: the chart's own shape. Only Houston's and the wall chart's shapes are measured |
| `pitch`, `min_gap`, `max_move` | `80`, `18`, `18` | mm. `pitch` 20 to 1000; `min_gap` and `max_move` 0 to 25 (limits that keep a plan from running for hours on a Pi: on a Mac the worst 1000-pin input they allow, a dense blob that cannot fit, takes about 40 s and a normal one 5 to 10 s; a plan still running after 15 minutes is stopped and the job ends with an `error` saying so, whatever the values) |
| `string_len`, `tolerance` | `50`, `5` | pixels (10 to 1000); percent |
| `suggest_sizes` | `true` | `true` or `false`. Also try the ten other widths from 90% to 115% of `width_in` in 2.5% steps, keeping the board's shape (the board's own width is the plan itself). Not tried, with a note in `notes`, for a plan of more than 400 airports |
| `start_corner` | none | `tl`, `tr`, `bl` or `br` |
| `brightness`, `ma_white_5v`, `ma_white_12v` | `0.5`, `60`, `25` | For the power advice |
| `allow_skips` | `false` | `true` or `false`. Let the plan hide pixels in the middle of a string to bridge a gap between two airports instead of leaving an extension to cut and splice. A hidden pixel uses one of the spare slots of the last string (the strings stay full), is never the first or last pixel of a string, and is a pixel of `sheet.pixels` with `skipped: true` and no `code`. Apply writes each as a Hidden Pixel (`skip: true`) |

`result`: `{"message", "chart": {"name", "kind", "margins": {"left", "right", "top", "bottom"}, "height_measured",
"outline", "bounds"},
"sheet", "airports", "names", "left_out": [{"code", "reason"}], "notes": [], "stale", "fetched_at", "sizes": null or
{"best": [{"width_in", "height_in", "extensions", "crowded", "drops"}], "current": {...}}, "recommended",
"skips_allowed" (what `allow_skips` was), "seconds", "made_at"}`. `sheet` is the build sheet (`board`, `settings`, `pixels`, `start`,
`route`, `cuts`, `joins`, `strings`, `shopping`, `problems` with `skips_wanted` and `skips_note`, `power`), all
lengths in mm; `airports` is the airports in the new pixel order in the shape of `config.json`'s `airports`
(`{"code", "name", "display", "skip"}`; a hidden pixel is `{"code": "", "name": "", "display": false, "skip": true}`, every
other entry has `"skip": false`). For a map that draws the plan over real tiles, each
entry of `sheet.pixels` also has `lat` and `lon` (where the pixel is placed) and `orig_lat` and `orig_lon` (where its
airport really is; `null` for a hidden pixel); `chart.outline` is the map area (the board less its margins, the shaded
area of the board view) as 64 `[lat, lon]` points, clockwise from the top left (16 along each edge, the first point not
repeated; a conic chart's edges are curves, which is why they are sampled); `chart.bounds` is
`{"south", "west", "north", "east"}` around the outline and every pixel, true and placed, for fitting a map to the plan.
All of them are to 5 decimals and in the chart's own longitude range: the Western Aleutian Islands chart crosses the
antimeridian, so its longitudes go up to 187.65 and are never wrapped back to -172.35, and a map draws it without a
jump. `left_out` lists the codes that were not planned, each with a `reason`: `no known position`, `the position lookup failed (offline?)`,
`outside the <chart> chart` or `not one of the airports being planned`. If the airports saved in the last day answered, `notes` says how old they are (`The airports came from the copy saved 7 minutes ago.`). If the airport fetch failed and an older cache was used, `stale` is true and `notes` says so; a fetch that
failed with no cache ends the job with `ok` false and the reason in `error`.

### Applying a plan

These four routes put the last finished plan into **this Chart's** `config.json` (the airports and the LED counts) and
undo it. They work from the plan the server holds, never from a list the browser sends, and they need the login like
the rest of Config. Every answer is JSON; a failure is `{"error": "<sentence>", "reason": "<code>"}`, never an HTML
error page.

The airports become exactly the plan, in the plan's LED order: an airport the Chart already had keeps its name, its OLED
flag and its other keys (a mock METAR) by its code; an airport the Chart did not have is added with its name from the
plan; the blank LEDs of the last string follow (`led.count` becomes the strings x `string_len` of the plan, the spare
pixels have no airport); then the **virtual airports** (the web map only, after the strip): the airports the plan
dropped, in their old order (a plan never deletes an airport), then the virtual ones the Chart already had (a virtual
airport the plan now includes becomes a real one; a virtual placeholder with no airport is left out). `led.virtual_count`
is the number of virtual airports. All of it is saved in one write and published once, so the OLED, the strip and the
METAR fetch follow once. `restart_needed` (in the answers of the apply and the Undo) says whether the new pixel count differs from the pixels
the strip is running with, the same test as the banner on the Airports page: an in-memory strip follows the new count
at once, a NeoPixel strip only at a restart.

| Endpoint | Description |
|---|---|
| `GET /config/planner/apply/preview` | What applying would do, computed now against the Chart as it is: `{"ok": true, "job": <the plan's id>, "token": "<64 hex digits>", "summary": {...}, "backup": "config.json.before-plan-YYYYMMDD-HHMMSS"}` (`backup` is the name the copy would get; the time can differ by a second). The `token` identifies this exact preview (the plan, the Chart's airports now and the airports it would have). Changes nothing. `409` `{"error", "reason"}` when there is nothing to apply: `no_result` (nothing planned yet), `running` (a plan is running), `cancelled` or `failed` (the last plan has no result), `over_limit` (the airports and the virtual ones would be over 1000). |
| `POST /config/planner/apply` | Body `{"token": "<from the preview>"}`. Applies the plan only if the token still matches, then answers `200` `{"ok": true, "backup": "<file name>", "summary": {...}, "restart_needed": <whether the strip has to restart for the new pixel count>}`. The check and the write happen under the Chart's config lock, so a change made after the preview (by anyone), or a newer plan, is never overwritten: `409` `"reason": "stale"` (look at the preview again). Also `409` `running` (a plan or another apply is running), `unchanged` (`Nothing to apply: the Chart already has this plan`: the preview's `summary.unchanged` is true; nothing is written, no backup is made and no Undo is offered), the preview's other reasons, and `invalid` (a list that cannot be saved, for example an airport code twice: the sentence names the code and where, such as `pixel 3 and virtual airport 2`). A body that is not a JSON object with a text `token` is `400` `"reason": "invalid"` (a body that is not JSON, or over 100 KB, likewise). If the copy of `config.json` or the write fails: `500` `"reason": "failed"`, and nothing has changed. A token works once: after an apply the Chart is different and the same token is `stale`. |
| `GET /config/planner/apply/status` | `{"undo": {"available": bool, "backup": "<file name>" or null, "made_at": "<ISO time>" or null, "summary": {...} or null}}`: the newest applied plan that has not been undone, for the Undo button. It lives in files beside `config.json`, so it survives a restart. |
| `POST /config/planner/undo` | Body `{"backup": "<name from the status>"}` (it must be the newest one: `409` `stale` otherwise. The name is easy to guess, so it is not what keeps another website from posting an Undo with your login: that is that a cross-site form cannot send `application/json`, which the route requires, and a text, form or missing content type is a `400` `invalid`). Puts back **only** the airports, `led.count` and `led.virtual_count` that the backup has; every other setting changed since stays as it is. `200` `{"ok": true, "restored": {"airports": <with a code>, "led_count", "virtual_count"}, "backup": "<name>", "restart_needed": <whether the strip has to restart for the restored pixel count>}`; `409` `none` (nothing to undo), `running` (an apply is running); `400` `invalid` (no text `backup`); `500` `failed` (the backup cannot be read, nothing changed). The backup and its summary are renamed `...-undone` and `...-undone.summary.json`, so a second Undo goes to the apply before it, one step at a time. Airport edits made since the apply (including virtual airports added) are lost: only the three settings above come back from the backup. |

**The backup.** Before it writes, an apply copies `config.json` to `config.json.before-plan-YYYYMMDD-HHMMSS` in the same
folder (UTC), with the summary beside it in `config.json.before-plan-YYYYMMDD-HHMMSS.summary.json`. The copy holds the
web password, so it is made private (mode 0600) from the first byte and then takes the original's mode; the pattern
is in `.gitignore`. The time in the name never goes below the newest backup's, so a Pi whose clock was behind (it
booted before the time was set) still sorts the new backup as the newest: it is never pruned at once and Undo
restores the right apply. Only after the write has succeeded are all but the newest 5 removed, and only files with
exactly those names (a file you named `...before-plan-<time>.mine` stays). An apply that cannot make the copy does not
write anything, and one whose write fails takes its copy away again (`500` `failed`, and no Undo is offered for an
apply that did not happen). A plan the Chart already has makes no backup at all.

`summary` (in the preview, the apply and the status): `kept` (airports on the same LED as now), `moved` (on another LED),
`moves` (`[{"code", "from", "to"}]`, LED numbers from 0), `added` (codes), `became_virtual` (codes the plan dropped),
`promoted` (virtual airports that became real), `blank_leds` (the plain blank LEDs: the spare pixels at the end of the
last string, which are not Hidden Pixels, so an airport can be added there later), `hidden` (the plan's hidden pixels
between two airports, written as Hidden Pixel rows; a skipped pixel after the last airport has nothing to bridge and
is a plain blank; the strip is rebuilt from the plan, so a Hidden Pixel the Chart has now that the plan does not hide
is a plain blank afterwards, and Undo brings it back),
`blank_virtual_dropped`, `merged_duplicates` (a code that was twice in the config), `led_count` and `virtual_count`
(`{"from", "to"}`), `airports_total`, `over_limit`, `limit` (1000), `unchanged` (applying would change nothing: the apply answers `409` `unchanged`) and
`wiring_note`, a sentence for the confirmation: the strip has to be wired in this order (it names the pixel numbers, counted from 1, of the
first and last airport, counting hidden or blank pixels, and the hidden pixels by number: `Pixel 12 is a
hidden pixel: wire it into the string, but it shows no airport.`) or the pixels light for the wrong airports.

### Saved plans

A finished plan can be kept on the Chart and loaded again later: the form's settings (the job's `params`) **and** the
finished `result` (build map, lists, `config.json` snippet), so a Load shows the plan at once, with no airport download and no
new plan, and the page fills the form from the saved `params` so it can be planned again with fresh data. The plans are
files in `planner-saves/` next to `config.json` (the same working folder as `planner-cache/` and the plan backups), so
they survive a restart and an update. All routes need the login; every answer is JSON, and a failure is
`{"error": "<sentence>", "reason": "<code>"}`. Every `POST` body must be a JSON object (a text, form or missing content
type, a body that is not JSON, or one over 100 KB, `413`, is `400` `"reason": "invalid"`), so a cross-site form cannot
post one with your login. A plan is named by its `id` (`YYYYMMDD-HHMMSS-<8 hex digits>`, UTC), never by the name the
user typed: the name is only text kept inside the file, so no name can reach a path.

| Endpoint | Description |
|---|---|
| `GET /config/planner/saves` | `{"saves": [{"id", "name", "saved_at" (ISO time, UTC), "format", "summary": {"chart", "airports" (with a code), "pixels", "strings", "board_in": [width, height], "message"}}], "limit": 50, "max_name": 60}`, newest first. Reads one short line of each file, never a whole plan. A file that is not exactly what a save writes (hand-edited, cut short, over 8 MB, a link, an `id` in it that is not its file name, NaN or an infinite number) is not listed. The size is checked before any parsing, and an integer of more than 30 digits is refused. |
| `POST /config/planner/saves` | Body `{"name": "<text>", "job": <the id of the plan on the page>}`. Saves the planner's current finished plan (one made here or a loaded one); `job` is the `id` of the job the page shows, and a different current job (another tab planned or loaded a plan) is `409` `stale` and nothing is saved. A missing or non-integer `job` is `400` `invalid` and answers `201` `{"ok": true, "save": {<a list entry>}}`. The name is trimmed, its spaces become one each, it is NFC, 1 to 60 characters, with no `/` or `\`, control, format or line separator character, else `400` `invalid`. A name that is taken (compared without case) is `409` `exists`: nothing is overwritten (delete or rename the old one). Also `409` `nothing` (no plan yet, or the last one was cancelled or failed), `running` (a plan is running), `stale` (see `job`), `full` (50 plans are saved), `too_big` (over 8 MB; a 1000-airport plan is about 1 MB); `500` `failed` (the file cannot be written; nothing changed). |
| `POST /config/planner/saves/<id>/load` | Body `{}`. Makes the saved plan the planner's current finished job, as if it had just been planned, and answers `200` `{"ok": true, "job": {<the same object as /config/planner/progress>}}` with `loaded` set; the page shows it and fills the form from `params`. It gets a **new job `id`**, so a preview made for the plan before it is `stale`, and apply works as for any plan: a preview is computed against the Chart's airports as they are when it is asked for, so a plan saved when the Chart had other airports is applied against the Chart as it is now (and is `stale` if the Chart changes after its preview). `409` `running` while a plan is running (a cancel still ending counts as running; the running plan is not touched). `404` `not_found` (no such `id`, or one that is not shaped like an id). `409` `unreadable` (the file is damaged, edited, or its `params` or `result` are not what the planner makes: the `params` must pass the form's own checks and the `result` must have the shapes the page draws and Apply reads: the right types throughout, finite numbers, as many airports as pixels, and `sheet.shopping.strings` from 1 up to what the Chart takes, with `(strings - 1) x string_len` under the pixels and the pixels at most `strings x string_len` (the plan's own shape; up to a string over 1000 pixels is allowed, and the preview then answers `over_limit` as for a fresh plan), so no number in a file can make the Chart build something huge) and `format` (saved by a version that wrote another file `format`; it is still listed, so it can be deleted). A load that is refused changes nothing. |
| `POST /config/planner/saves/<id>/rename` | Body `{"name": "<text>"}`, the same name rules. `200` `{"ok": true, "save": {<list entry>}}`. `409` `exists` (another plan has the name; the same plan with other capitals is fine), `unreadable`; if that plan is the one on the page (loaded), `loaded.name` in the progress follows the new name; `400` `invalid`; `404` `not_found`; `500` `failed`. |
| `POST /config/planner/saves/<id>/delete` | Body `{}`. `200` `{"ok": true}`; `404` `not_found`; `500` `failed`. Also removes a plan whose body is damaged, which the list still shows (its Load says `unreadable`), so the page can clear it. A file whose header is damaged is not listed at all, so the page cannot offer it: remove that file from `planner-saves/` by hand. |

**The files.** One file per plan, `planner-saves/<id>.jsonl`, two lines of JSON: a header `{"format": 1, "id", "name",
"saved_at", "summary"}` (all a listing reads) and the body `{"params", "result"}`. A file is written whole beside its place
and moved into it (a reader never sees half of one), mode 0644, under a lock, so two saves of one name or past the limit
cannot both succeed. Nothing in the folder is ever an error: files that do not match are ignored, and so are
temporary files left by a crash. Loading a plan does not change `config.json`: only Apply does, with the same preview, token,
backup and Undo as for a new plan.

## Web UI pages

| Endpoint | Auth | Description |
|---|---|---|
| `GET /` | | Home: flight category counts, visualizer controls and legend, brightness and sun times |
| `GET /metars` | | Table of METARs for every airport |
| `GET /map` | | Live mirror of the Chart and the Micro on an FAA chart, satellite or radar background (a new radar scan every 5 minutes while radar is shown). An airport's popup has Summary, Raw and Decoded tabs, and with spoken weather on a Listen tab: its AWOS (showing the raw METAR), and its ATIS (the FAA's text, read along) where `leds[].atis` |
| `GET /map/legend` | | The active visualizer's legend (HTML), which the Map page and the Cockpit swap in when the visualizer changes |
| `GET /cockpit` | | MetarMap2 Cockpit: a remote control laid out for an iPad in kiosk mode, in three tabs: Visualizer (the visualizers and the legend, with a footer of controls: the auto-rotate switch with a countdown to the next visualizer, which is saved, and pixel brightness and the Micro switch, which aren't), Map (the Map page's live map, with its visualizer arrows and the name that opens a grid of every visualizer) and Info (every airport, A to Z; a press locates it, or with spoken weather on, reads its AWOS (the bar showing the raw METAR), or with `speech.atis` its ATIS: Locate, AWOS and ATIS modes, ATIS showing only the airports with one). It follows changes made anywhere else (it polls `/api/live`). `/cockpit#map` or `#info` opens that tab, and `#locator`, `#awos` or `#atis` the Info tab in that mode; otherwise it opens the tab and mode last used on that device. *Add to Home Screen* opens it full screen. `GET /remote` (its old address) redirects here (303 See Other) |
| `GET /raw` | | Raw METAR text for every airport, followed by the full parsed data |
| `GET /raw/<code>` | | Raw METAR text for one airport |
| `GET /debug` | | Debug information |
| `GET /config` | yes | Configuration page |
| `GET /config/airports` | yes | Airport configuration page |
| `GET /config/planner` | yes | Plan a new chart (the Chart Planner): a form and, when a plan has run, its build map, lists and a `config.json` snippet. Reached from the button on `/config/airports`. See "Chart Planner" above |
| `GET /config/speak/<code>.audio` | yes | Config's Test: an airport's AWOS as `/api/speak/<code>.audio`, but asking the speech server even while the Chart leaves it alone after it didn't answer |
| `GET /static/<file>` | | Stylesheet and script for the web UI |


## Finding Charts on the network

A Chart announces itself with zeroconf (mDNS and DNS-SD) when `web_server.announce` is on (the default) and the
`zeroconf` Python package is installed. Without the package the Chart runs as before; Home shows an
**Install network discovery** button that installs it. A client (the Copilot's map list) browses for the service type
`_metarmap2._tcp` and reads each one:

| Part | Value |
| --- | --- |
| Instance name | The map's name (`web_server.name`, else the computer's name). Two Charts with the same name become `name-2` (the first to announce keeps it; `/api/status`'s `name` is the one announced). |
| Host | `metarmap2-<six hex digits of the MAC>.local.`, and the Chart's IPv4 address (announced again within 5 minutes of a change) |
| Port | The Chart's web UI port |
| TXT `version` | The Chart's version, such as `26.11.10` |
| TXT `commit` | The first 7 characters of the commit the Chart runs, such as `7df0437`. Sent only when the running version is the release tag it is at or after, plus commits: a git checkout without local changes whose nearest release tag is `version` (left out for a version bumped but not yet tagged, a pre-release tag, no tag, local changes or no git) |
| TXT `ahead` | How many commits the running code is after the release tag it is at or after, as a decimal string such as `8` (`0` when exactly on a release). Sent with `commit` and left out with it. `version` + `ahead` + `commit` give "v26.11.12+8 7df0437" |
| TXT `path` | `/api/status`: where to read the Chart's state (no login) |
