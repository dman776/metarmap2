### Unreleased

- **The square visualizer buttons are one shared piece, on Home, the Map page and the Cockpit's Map tab.** A new server-rendered template (`vis_buttons.tpl`) draws the buttons, and the Map page's pick list now copies them instead of building them in JavaScript, then keeps them in step with the Chart (the active one highlighted, auto-rotate's skipped ones dimmed and marked) by changing their state rather than redrawing them. They look the same on the Map page and the Cockpit. No API change.
- **The Home page's visualizer buttons are square, with the icon on top and the name underneath.** They are the same buttons as the Map page's visualizer pick list, in a grid of equal 100 px squares that wraps to the page's width (the active one is highlighted, a visualizer left out of auto-rotate is dimmed), instead of a row of text-only buttons of different widths. No API change.
- **The Cockpit's auto-rotate countdown stops while a forecast step is held (B135).** Holding +3h, +6h or +12h on Flight Category Forecast or Precipitation Forecast makes auto-rotate skip its turns, but the Cockpit's clock kept counting down to a change that never came. It is now hidden while a step is held and comes back once the step is let go of or runs out. The Copilot's countdown stops the same way. API: `/api/live`'s `visualizer.autoRotate.next` is `null` while a step is held, not only when auto-rotate is off. See [API.md](API.md).
- **The Micro counts down to the next auto-rotate in Visualizer mode.** With **Micro shows** set to **Visualizer** and **Auto-rotate visualizers** on, a thin 2-pixel bar along the bottom of the Micro starts full width and shrinks to nothing over the auto-rotate delay, so you can see when the next visualizer comes. It is hidden while a forecast step is held, and the Map page's copy of the Micro draws the same bar. API: `display.screen` in `/api/live` gains `bar` (0 to 128 pixels), present only in this case.
- **The Copilot's step chips pick the forecast time (B134, Copilot part).** On Flight Category Forecast and Precipitation Forecast, tap **Now**, **+3h**, **+6h** or **+12h** on the Copilot and the Chart holds that time (the Copilot's own change, in its repository). The held chip is marked and counts down; a refused tap or no answer puts the chips back with a message. It needs a Chart with the forecast time picker (this release); with an older Chart the chips only show the step and a tap says "Update the Chart to pick a time". See [API.md](API.md).
- **The forecast steps in the legend are buttons (B134, Web part).** On Flight Category Forecast and Precipitation Forecast, click or tap **+3h**, **+6h** or **+12h** in the legend (Map page, Home, Cockpit) and the whole Chart holds that time; **Now** lets it step by itself again. A held step is yellow, apart from the outlined step that is on while it cycles, with a note under the buttons ("Holding +6h, back to auto in 12:34") that follows the Chart's count. The buttons are 44 px tall, work with the keyboard and show a focus ring; a refused click shows the reason in a notice. They are not offered on a visualizer without steps. Needs the Chart's `POST /api/forecast-step` and `/api/live`'s `visualizer.step` pin fields (`pinned`, `pinnedIndex`, `pinSecondsLeft`); the step list also moved from `<li>` text to buttons in `/map/legend`.
- **A forecast can be held at +3h, +6h or +12h on the Chart (B134, Chart part).** Flight Category Forecast and Precipitation Forecast can now be told which step to show: the pixels (and so the web map, the Cockpit, the Copilot and the Micro, "FC +6h") hold that step instead of stepping, until **Now** lets them step by themselves again (starting over at Now; Now also starts the steps over when none is held), the time runs out, or another visualizer is picked by hand (picking the one already running changes nothing); new METARs and settings changes keep it, and auto-rotate skips its turns while a step is held (it rotates again once the step is let go of or runs out). A held step shows each airport's look for that step, steadily: a flight category in its color, and in Precipitation Forecast the step's own look (a light rain keeps breathing, a heavy one blinking); an airport with no TAF, or one that doesn't reach that far, shows the dim white, and one whose forecast is the same all day is unchanged. Lightning still flashes over it when **Lightning on forecasts** is on, and the legend keeps the entries of the whole forecast. New setting **Hold a picked step** (`visualizer.forecast_pin_minutes`, 1 to 120 minutes, 15 by default; the Config page offers 5, 10, 15 and 30 minutes, 1 and 2 hours) in the **Forecast** card of Config > Visualizers; when it runs out the steps go on by themselves within a second. API: new `POST /api/forecast-step` with `{"index": n}` (1 to 3 hold +3h, +6h or +12h; 0 is Now), no login needed, like picking a visualizer; it answers `{"ok": true, "step": ...}`, or a JSON `{"error", "reason"}` with 400 `invalid` (a body that isn't JSON, or not a step the visualizer has) or 409 `no_steps` (the visualizer running has no steps). `/api/live`'s `visualizer.step` gains `pinned`, `pinnedIndex` and `pinSecondsLeft` (null while it steps by itself; while held, `index` is the held step); `/api/status`'s `config` gains `visualizer.forecast_pin_minutes`. See [API.md](API.md).
- **Live traffic stays on the map when you zoom out past its limit.** The aircraft already drawn stay where they were (they stop moving within a minute, as adsb.fi isn't asked for a view that wide) and the checkbox reads "Live traffic, zoom in…"; zoom back in and they refresh. Before, they all vanished at 500 NM. No API change.
- **Live traffic shows when the Map page is zoomed further out, to about 500 NM.** It used to stop at 250 NM from the view's center to a corner (the most one adsb.fi request covers) and say "zoom in…". A view up to 250 NM is unchanged; a wider one, up to 500 NM, is now covered by 4 adsb.fi circles of at most 250 NM laid over the view (6 near 500 NM or far north or south, where 4 would leave a corner out), and every corner of the view is inside one. The Chart still asks adsb.fi at most once a second: a page's request fetches one circle and answers at once with what the Chart has, and the others are fetched in the background, one after another, so the outer parts of a wide view fill in over a few seconds ("Live traffic, loading…" until they have). An aircraft that two circles see is shown once. Every answer, including a single circle's and the one around the airports (with no view), now holds at most 1,500 aircraft, the ones nearest the circle's own center (the view's center for several circles); a single 250 NM circle rarely has that many. If one of a wide view's circles fails, the others' aircraft stay on the map and the note shows no error; it says "couldn't reach adsb.fi" only when every circle fails. A 429 from adsb.fi still stops every fetch for a minute. The Chart keeps up to 19 circles, enough for three of the widest views at once; a view that doesn't fit beside the ones other pages are looking at waits ("loading…") until one of them stops, rather than the views taking turns throwing each other's aircraft away. Panning a wide view gets the view you stop at its aircraft first, within a few seconds: the circles of the views you passed are fetched no further, and dropped, a few seconds after you move on. With many wide views open at once each circle is fetched about once a second in turn, so with three of the widest (18 circles) each one is updated about every 20 s rather than every interval. Past 500 NM it still says "zoom in…". No config change. API: `/api/traffic` takes optional `dlat` and `dlon` (the view's half-height and half-width in degrees, which the Map page sends), `max_view` is now 500, and the answer has two new fields, `circles` (each adsb.fi circle with its own `fetched` and `error`) and `loading`; for a view of several circles `center` and `radius` describe a circle around all of them, `fetched` is the oldest circle's, and `error` is set only when every circle fails. See [API.md](API.md).
- **The Cockpit's Info tab lists its airports A to Z.** Plain code order, so numbered identifiers (K11R, K3F3) come before KACP. The Map tab, `/api/live` and the Copilot keep pixel order. No API change.
- **The Chart Planner has a Back view.** The **Build map** card's view buttons are now **Map | Board | Back**. Back draws the same plan seen from behind the board, flipped left to right, with the same pixel numbers, strings, cuts and joins, for placing the pixels from the back once the holes are drilled in the front. A note under the buttons says so, and the browser remembers the view. The printed plan (Download PDF) gets a Back view page after the board map; its note says to measure X from the top-right corner on that page. No API change.
- **The README's first screen leads with the photo, a "Jump to" row and four highlights.** Documentation only; nothing changes on the Chart.

### dman776 26.11.26 (2026-11-26)

- **The Chart Planner can be told airports to keep that are not in the list.** Under the **Must keep** ticks there is a new box, **More airports to keep**: type airport codes (spaces or commas between, in any case, such as `KBOS KJFK`) and they join the ticked ones, so the plan always includes them. The box shows only for **Recommended** (the one source where the ticks list only your current airports); with Current or Paste it is hidden and nothing typed is sent. With Recommended and no current airports, only the box shows. A code that is not 3 or 4 letters or digits is refused with an error. A typed code the plan cannot place (no known position, or outside the chart) is left out and listed under left out with its reason; typed codes count toward the Chart's pixel limit like ticked ones. A saved or earlier plan puts the kept codes that have no tick back into the box when it is loaded, so it round-trips. The Must keep ticks are now in alphabetical order. No API change (the codes go in the existing `must_keep`).
- **Saved plans: a late "Renamed" or "Deleted" no longer writes over a Load, and a saved plan is synced to disk (B122).** After a Rename or Delete answered, the list was read again with the buttons on, so a Load started in that moment could have its "Loaded ..." status replaced by the older "Renamed to ..." or "Deleted ..." (and the focus moved); the older change now stays quiet when a newer one has begun. A saved plan is now flushed to disk (the file, then its folder) before the save is reported, so a power cut cannot leave a half-written plan. The Web pages' JavaScript has its first tests (`npm test`, jsdom, in `tests/js`: the Chart Planner's printed plan and its Saved plans; developer-only, nothing is installed on the Chart) and a job in the tests workflow. No API change.
- **The Chart Planner can print its plan to a PDF (B125).** The **Build map** card has a **Download PDF** button (on once there is a plan, a loaded saved plan too) that opens your browser's print dialog on a printable plan: choose **Save as PDF** (on an iPhone or iPad, Share, then Save to Files). The file is suggested as "MetarMap plan - <chart> - <date>", and the plan's heading says "MetarMap plan - <chart>". The browser makes the PDF: no new library, nothing downloaded, and it works with no internet. The plan is the header (chart, board size, settings, counts), the board map on one page (numbered pixels, wires told apart by line style as well as colour so it reads in grayscale, the start, a dotted line from each pixel moved more than 1 mm to its true place, a legend and the board's dimensions), a table of every pixel in wired order to mark the board by (a tick box, pixel number, airport code and name, string, pixel in string such as "3 of 50", Status, where a cut or a join falls, and X and Y from the board's top-left corner; hidden pixels are listed as skipped), then the shopping list, cut list, joins, power, problems and board sizes to try. Status is On target or Moved by how much and which way (N, NE...); a moved pixel's row is shaded with a thick left rule and its Status is bold; the header repeats on each page. The page itself is hidden when printing, and the print layout is dropped again once the dialog closes. A saved plan missing a field prints a dash instead of a number. No API change.

- **An update that dies can no longer lose the Chart's settings (B123).** An update used to copy `config.json` to a temporary folder (`/tmp`), reset and check out the new code, and copy it back, with nothing to put it back if the update crashed in between (and a reboot may clear `/tmp`). The copy is now `config.json.update-backup` beside `config.json` (git ignores it), written whole and swapped in, and it goes back in a `finally` even if the update raises; if putting it back fails, the update says so and the copy stays. If the power fails mid-update, the next update puts a leftover copy back first, but only if it reads as valid JSON and `config.json` is missing or is the repo's own copy (so a copy that went stale while you changed settings is left alone). `airports.json` is kept the same way (`airports.json.update-backup`), which only matters when you pick a release from before v2.4.0, whose checkout would replace it with its sample file. The log lines say "saving config files..." and "restoring config files...". No API change.
- **A visibility reported in metres is shown in metres (B80).** A report from outside the US that gives its visibility in metres used to show it as odd miles fractions on the Decoded tab and in the spoken weather and the spoken ATIS. It now says it as the report did: "6 km", "800 m", "1,500 m" (below 5 km, in steps of 100 m; from 5 km, whole kilometres), "10 km or more" for 9999 and CAVOK, and "less than 50 m" for 0000. The spoken weather says "Visibility six kilometres.", "Visibility eight hundred metres.", "Visibility ten kilometres or more." and "Visibility less than fifty metres."; a trend group's visibility uses the same wording. A report in miles is unchanged, and so are the Micro, the flight category and the API (`/api/live` and the Decoded lines keep their fields; only the `Visibility` text of a metric report changes).

- **The Chart Planner can save, load, rename and delete plans.** A new **Saved plans** card on `/config/planner` (above the form) lists the plans kept on the Chart, and a **Save this plan** card (the first card in the result column, above Apply) keeps the finished plan under a name you type (it starts as the chart and today's date, such as Houston 2026-11-25). A saved plan holds both the form's settings and the finished result, so **Load** shows the build map, the lists and the `config.json` snippet at once, with no download and no new plan, fills the form from its settings (change one and plan again with fresh airports), and says "Loaded from saved plan X, saved <time>". A loaded plan goes through the same Apply preview, backup and Undo as a new one: it gets a new job id, so an earlier preview's token is stale, and it is applied against the Chart's airports as they are when you preview it. **Rename** and **Delete** change only the saved plan; Delete asks first, on the page (no browser dialog). Names are 1 to 60 characters with no slashes or control characters; a name already taken is refused (never overwritten); at most 50 plans, each at most 8 MB; Save and Load are refused while a plan is running, and Save when nothing has finished. The plans are files in `planner-saves/` next to `config.json` (one `<id>.jsonl` each, named by an id, never by the typed name), written whole and moved into place, so they survive a restart and an update; a file that is damaged, too big or edited by hand is ignored, and a Load of a plan the page cannot show says so instead of failing. Save sends the id of the plan on the page, so a tab that shows an older plan is refused (`stale`); a saved plan is checked on Load for the right types, finite numbers and a number of strings that fits the Chart, and nothing is built from a bad number. New routes: `GET` and `POST /config/planner/saves`, `POST /config/planner/saves/<id>/load`, `.../rename` and `.../delete` (JSON only, like the Undo), and `loaded` in `GET /config/planner/progress`. See [API.md](API.md).

- **The Chart Planner no longer downloads everything again when the chart's area changes.** A recommended plan used to cache only the whole answer for the exact box, and its tiles started at the box's own corner, so moving or resizing the chart downloaded every tile again ("Downloading stations: tile N of M"). The tiles now sit on a fixed global grid (every 2.5 degrees from 0, 0), so two areas that overlap share tiles, and each tile's stations are kept for a day in `planner-cache/tiles.json` (a dense tile's four quarters too; a tile over the sea with no stations is kept as well). Only tiles that downloaded completely are kept; a failed or cut-off one is asked for again next time. As tiles now reach past the chart, only the stations inside it are used, so the airports for an area are the same as before. Each airport's details (tower, passengers, runways) are kept for 30 days in `planner-cache/details.json`, and only the airports not there are asked for, so the details bar counts only the batches really downloaded. Cached tiles count as done at once, so the bar starts where the cache leaves it. The whole-answer cache (`planner-cache/airports.json`, a day) is still used first and is still what an offline run falls back to; an expired tile is downloaded again, never used as a fallback. A cache file that cannot be read (a number too big for a float, nesting too deep for JSON) is ignored and downloaded again. A detail number from the API beyond 2**53 (e.g. 1e20 passengers, a runway of 99999999999999999999 ft) now counts as unknown (0), like other junk values, so it is cached instead of being asked for on every run. A small chart, or one whose edges are not on the grid, can cost more requests the first time (its area is rounded out to whole 2.5 degree cells); the cache pays that back the next time. The planner's `fetched_at` for a plan pieced partly from cached tiles is now the date of the oldest cached tile it used (not the time of the download), so that answer is not kept longer than those tiles; cached airport details do not change it.

- **Kokoro now says "ATIS" right.** Kokoro mispronounced the word, so every "ATIS" in the text sent to a Kokoro server (a spoken ATIS or a METAR that mentions it) is now sent with Kokoro's phoneme override, `[ATIS](/ˈAtɪs/)`; text already marked up, and words that merely contain it (DATIS), are left alone. Piper (Wyoming) is unchanged. No API change.

- **Every module passes mypy (B107).** The last 4, `body`, `decode`, `metar` and `renderer`, are fixed and the `[[tool.mypy.overrides]]` list is gone from `pyproject.toml`, so CI type-checks all of `src/metarmap`. The fixes are annotations (`Optional` attributes set to `None` in `__init__`, typed empty lists and dicts), `get()` calls given `""` for a missing key, and a few asserts where a match or a frame is always there. One small change: `/raw/<code>` for an airport with no report now says N/A, as `/raw` does, instead of failing with a server error. No API change.
- **8 more modules pass mypy (B107).** `app`, `atis_spoken`, `feeds`, `leds/animations`, `planner/airports`, `speech`, `spoken` and `visualizers/style` are off the `[[tool.mypy.overrides]]` list in `pyproject.toml`, so CI keeps them clean; 4 modules are left (`body`, `decode`, `metar`, `renderer`). The fixes are annotations, None checks and asserts where a look's `period` or `step` is always set for its effect; `clock` is `Optional[Clock]` in `metar` and `renderer` (which stay on the list); a `Renderer` property pair that mypy read as read-only was reordered, and the ATIS helpers take any set of ids instead of a mutable `Set`. Development only; nothing on the Chart changes. No API change.

- **21 more modules pass mypy (B107).** Their type errors are fixed and they are off the `[[tool.mypy.overrides]]` list in `pyproject.toml`, so CI keeps them clean; 12 modules are left. The fixes are annotations (`Report.airmets` and `sigmets` are lists of hazard names, not dicts; `Look.tagged()` takes the possibly empty keys it already skipped; `display` takes `clock=None`) and None guards that never fire today. Development only; nothing on the Chart changes. No API change.

- **A new airport's put-off fetch logs one line, not two (B98).** When an airport is added while a METAR fetch is under way, its fetch waits for that one and the log says "an airport changed: its METAR comes after the fetch under way". If another fetch (e.g. a Fetch METARs that was waiting) got in first when that one ended, the same line was logged a second time for the same change; now it is logged once. Its METAR is still fetched right after. Log only. No API change.

- **An older refresh can no longer put old METARs back on the LEDs and the Map page (B97).** The reports the LEDs and the Map page show are rebuilt after each METAR fetch and after each advisory, TFR, FAA status and TAF fetch, on their own threads. A rebuild that started from the old METARs could finish after the one for a new METAR fetch and replace the new reports with the old ones until the next refresh. One lock now covers each rebuild from reading the fetched reports to saving the result, and a METAR fetch swaps in its reports under the same lock (the parse itself runs outside it), so the rebuilds happen one at a time. No API change.

- **A time in an ATIS's weather no longer stops it being read out (B118).** The AWOS's spoken weather is read with `parse_raw()` without a time to date it against, so a DDHHMMZ at the start of an ATIS's weather sentence (e.g. `251953Z 11007KT 10SM ...`) raised an error instead of being read. That time is now skipped and the rest of the weather is read as before; the report it gives has no observation time, which the spoken weather doesn't use. Mock METARs, which are read with the current time, are unchanged. No API change.

- **Reading a typed METAR has its own module (B114).** `parse_raw()` and its helpers, which read a METAR typed by hand (the mock METARs and the AWOS's spoken weather), moved from `metar.py` to a new `rawparse.py`, which mypy checks in full; `metar.py` keeps fetching, the JSON reports, the mocks and the cache, and `metarmap.metar.parse_raw` still works. Development only; nothing on the Chart changes. No API change.

- **Type checking with mypy in CI (B107).** The visualizers now declare their `settings` argument as `Settings` instead of leaving it untyped, and CI runs mypy on Python 3.9 (`check_untyped_defs` on). Modules that still have type errors are listed under `[[tool.mypy.overrides]]` in `pyproject.toml`; fixing one and deleting it from the list keeps it clean from then on. Development only: mypy 1.19.1 and `types-requests` join the dev dependencies. No API change.

- **Errors in the display, the LEDs and the network announcement now log their traceback (B111).** Warnings such as "render error", "draw ...", "locate ..." and "can't announce the map on the network" used to log one line; they now include the traceback in `metarmap.log` and the journal, so a failure shows where it was raised (a render error that repeats logs its traceback once, not every retry). Development only: two silent best-effort fallbacks (the version lookup and the planner's progress report) now log at debug level. No API change.

- **The Cockpit is now at `/cockpit`.** Its page used to be at `/remote`; that address still works and redirects to `/cockpit` (no login needed, as before), so bookmarks and Home Screen icons keep working. The page, its script and its screenshots are renamed to match (`cockpit.tpl`, `cockpit.js`, `docs/images/cockpit_*`); the Cockpit's last tab and mode are kept. The top menu's Cockpit link goes to `/cockpit`. API: `GET /remote` is now `GET /cockpit` (see [API.md](API.md)); the other routes are unchanged.

- **Pixels with the same look share one animation (B88).** The Chart used to run one animation per pixel, so 200 pixels breathing the same green meant 200 animation steps every frame. Now every pixel showing the same look at the same moment (same effect, colors and timing) is drawn by one animation over all of those pixels, so a frame costs about as many steps as there are different looks on the map (a typical Flight Category or Precipitation map has fewer than ten). Rainbow and Chase still run as one animation over the strip, as before. On a 200-pixel test map (run on a Mac) the time to work out a frame dropped from about 0.2 ms to 0.015 ms when the pixels step, and from about 0.1 ms to 0.006 ms between steps, which should lower a Pi Zero's idle CPU. The pixels, locate pulses, transitions and the Map page show exactly what they did before. No API change.

- **The Advisories visualizer does less work per refresh (B88).** The G-AIRMET and SIGMET areas in effect are now worked out once per refresh rather than once per airport, and each area carries a bounding box, so most airports are ruled out with a quick range check and only those near an area get the full polygon test. About 15 to 20 times less work for the hazards on a 200-airport map. The pixels and the Map page show exactly what they did before. One small change: an area with a corner that isn't a number is now skipped (as one with fewer than three corners always was). No API change.

- **The pixels can fade between visualizers (B117).** A new **Transition** choice in **Config > Visualizers > Global**: **Cut** (the default, as before), **Dissolve** (each pixel blends from its old color into the new one) or **Dip to black** (each pixel fades out, then up into the new look). It lasts 0.5 s and applies however the visualizer changes (a button, auto-rotate, the Micro, the Cockpit, the Copilot, Home Assistant). It affects only the Chart's pixels; the Map page still switches at once. New setting `visualizer.transition` (`cut`, `dissolve` or `dip`), saved like any other and listed in `/api/status`'s `config`. See [API.md](API.md).

- **The Cockpit dims in quiet hours (B105).** While `led.quiet_hours` are active the Cockpit covers itself with a dark overlay (about 15% brightness). The first touch only wakes it, pressing nothing underneath, and it dims again 30 seconds after the last touch; when quiet hours end the overlay goes at once. `GET /api/live` has a new boolean `quiet` (true while quiet hours are active now), worked out from the clock with no extra I/O; The Copilot dims the same way (metarmap2_remote PR #49).

- **Config's plan-backup files are their own class (B112).** The copies of `config.json` that applying a plan leaves beside it (making, listing, pruning, removing and marking them undone) moved from `Config` into a `PlanBackups` class; `Config` keeps `plan_backups()`, `next_plan_backup_name()` and `restore_plan_backup()` and so shrinks to read, write, edit and publish. Development only; nothing on the Chart changes. No API change.

- **The other long functions are split into small ones (B109).** `run_update` is now an `_Update` class with a method per stage (pick what to install, save the settings, install, restore, report), and the planner's 2-opt/Or-opt search is a `_Path` class with a method per pass. `build_sheet`, `plan_changes`, the web `status`, and the body, remarks and typed-METAR parsers each call small helpers instead of doing it all in one body. Development only; nothing on the Chart changes. No API change.

- **`app.py` is split into small classes (B106).** Its 43 loose `f(app)` functions are now `Feeds` (`feeds.py`: the METAR, advisory, TFR, FAA status and TAF fetches, the one-at-a-time fetch lock and the retry; the retry's state is on the object instead of module globals), `Rotation` (`rotation.py`: auto-rotate) and `Lighting` (`lighting.py`: brightness by the sun and quiet hours), each taking only the parts it uses and built by `App`. `app.py` keeps `App`, `build`, `run`, the config wiring and `main`. Log lines from the fetches now come from the `metarmap.feeds` logger. Development only; nothing on the Chart changes. No API change.

- **Imports are at the top of the file where they can be (B110).** `legend_item()` moved from `visualizers/visualizer.py` to its own `visualizers/legend.py`, so `visualizer.py` can import `style` at the top, and `metar.py` and `update.py` import `decode`, `versions` and the settings at the top. The few that stay inside a function have a comment saying why. The web code takes a small `Services` Protocol (`web/services.py`) instead of the whole `App`, so `web/` no longer imports `app.py` and tests can pass small fakes. Development only; nothing on the Chart changes. No API change.

- **The web routes are split into classes (B108).** `control.py` and `planner.py` built their routes as one long function of nested closures; they are now small Routes classes grouped by concern (visualizer, config, system, update; the planner). Development only; nothing on the Chart changes. No API change.

- **The tests run in about a quarter of the time.** pytest now runs them on every core (pytest-xdist, in the `dev` extra; `-n0` runs one test in the foreground), and the test that drew every visualizer no longer waits a second for each: it is one test per visualizer (3 minutes down to under a minute). Development only; nothing on the Chart changes. No API change.

- **Config > System > Software is in the order you use it.** **Update to**, then the **Branch** (dev_mode, with Branch picked), then the running version with **Check now**, then **Install a release** (now shown even when GitHub lists no releases: disabled, "No releases yet") and a new **Update** button last. While a check runs (after changing Update to or the branch, or with Check now), every control on the card is off, and is back when it ends, also if it fails; a change made while a check is running can no longer save a setting the check isn't reading, and checks now run one at a time on the Chart. A check now redraws just the Software card (and the header's update badge and the System tab's dot) when it ends, instead of reloading the whole page (it reloads only if the card can't be redrawn). The Check now button is no longer a `data-call` button (the page runs it). No API change.

- **The Cockpit shows the raw METAR while an AWOS plays.** On the Info tab's **AWOS** mode the bar used to show the spoken sentence; it now shows the airport's raw METAR, so you can follow along and learn to read one (the spoken sentence is still shown if the raw METAR can't be fetched). ATIS is unchanged. No API change.

- **Fetches cost a Pi Zero much less CPU.** Every data source (METARs, TAFs, advisories, TFRs, delays, traffic, ATIS) used to open a new connection for each request, and on the Pi each new connection spent about 1.4 s of CPU reading the certificate bundle, about half the time of the fetch burst every 10 minutes. They now share one session that keeps connections open and reads the bundle once; a fetch over a kept-open connection the server had already closed is sent again once, on a new one. Nothing else is retried, as before: a connection that can't be made, a timeout, a certificate that fails and a 429's Retry-After reach the caller at once. The session keeps no cookies, as before. The planner's airport search and the Kokoro speech requests to a host name go through it too (Kokoro still opens a new connection for each clip). A request with its own TLS settings (`REQUESTS_CA_BUNDLE`, a proxy) or to an address given as an IP is sent the way it was before.

### dman776 26.11.18 (2026-11-18)

- **The version comes from the release tag.** There is no version number to set in the code any more: the Chart's version is the newest `v` release tag its code is at or after (read from git; from the installed package when there is no checkout; `0+unknown` if neither is known). Making a release is naming this heading, committing, and tagging.

- **A locate pulse no longer stops the other pixels, and lightning, forecasts and breathing cost the Chart less.** The white pulse that finds an airport's pixel (the Micro's **Highlight active airport** for each airport it shows, the locate buttons on the METARs page and in the Cockpit, `GET /locate/<pixel>`, Home Assistant's `metarmap.locate`) used to freeze every animation on the strip for its second: a forecast's fade or a breathing pixel stood still each time the Micro moved on to an airport. Now only that one pixel pulses, drawn in the same frames as the others, which keep moving; the pixel goes back to its own look at the end (still in step with a forecast), also when new METARs or a setting change rebuild the pixels mid-pulse. A second locate of the same pixel takes over the pulse. Locate still waits for the pulse (the Micro's pages and `GET /locate` follow it), still ignores Rainbow, Chase and hidden pixels, and a virtual airport still pulses on the Map page only. Separately, after a change the strip is now sent once more at the next frame and resent for 0.03 s (was 0.1 s, longer than lightning's 0.05 s flicker steps), so a glitch on the data line is still put right at once but the render loop no longer draws a frame every hundredth of a second while a pixel flickers: on a 200-pixel test map (run on a Mac) breathing pixels went from about 25 frames and 20 strip sends a second to 10 and 10, and a forecast with lightning from about 43 frames and 28 sends to 24 and 7. See [API.md](API.md).

- **Fetch METARs says why the fetch failed.** If fetching the METARs by hand (**Fetch METARs** on the Home page, or `GET /fetch`) fails with an unexpected error, the button now shows the Chart's reason instead of acting as if it worked, and `GET /fetch` answers 500 with that reason (before the fetch moved to the background it answered a bare "Internal Server Error"; an error about a file only says to see the Chart's log). METARs that don't come because aviationweather.gov isn't answering still count as a normal fetch that is tried again every minute. The next regular fetch stays where it was. Also, for a moment after you switch visualizers, the legend lists all of the new visualizer's entries and its step starts at the first, instead of mixing in the previous visualizer's. See [API.md](API.md).

- **The pages reload themselves after an update, also the iPhone and iPad Home Screen app.** A web page left open (Home, METARs, Map, Config and the Cockpit) now notices that the Chart was updated and reloads, so new pages and visualizers show without closing the app. An iPhone or iPad keeps a Home Screen app alive and resumes it as it was, which is why it kept the old pages. Each page checks when you come back to it (the app returns to the front, or the tab is shown again) and about every 5 minutes while it is open, so the reload comes when you return or within about five minutes, not at the moment of the update (nothing is asked while it is hidden). It compares the version and the commit, so a branch install (the version stays the same while the code changes) reloads it too. It never reloads while you are typing in a text field (it tries again at the next check), not twice within a minute, and a Chart that is restarting or can't be reached is ignored. The pages (and the icons in `/static`) are now sent with `Cache-Control: no-cache`, so a reload always asks the Chart for the current ones (an unchanged one is a tiny 304); the scripts and styles are already linked with a changing `?v=`. `GET /api/version` now also answers `commit` (the first 7 characters of the running commit, `null` without git; `version` is unchanged, so the Copilot and Home Assistant are not affected). The Cockpit's own check was replaced by this one (it asked every minute, now every 5 minutes and on return). See [API.md](API.md#get-apiversion).

- **The announcement says which build the Chart runs.** Besides `version`, the Chart's network announcement now carries `commit` (the first 7 characters of the running commit) and `ahead` (the commits after the release tag it is at or after, `0` on a release), so the Copilot's map list can show "v26.11.12+8 7df0437". They are sent only when the running version is the release tag it is at or after, plus commits, and are left out for a version bumped but not yet tagged, a pre-release, no release tag, local changes to the code or no git (the list then shows just the version), and `version` is unchanged, so an older Copilot works as before. See [API.md](API.md#finding-charts-on-the-network).

- **A hidden tab stops asking the Chart.** The Map page, the Cockpit and the Home page's fetch countdown now stop asking the Chart for updates while their browser tab is hidden (another tab in front, or the screen off), and ask again at once when the tab comes back, which spares the Chart's CPU. A Home page left hidden while new METARs arrive reloads when you return to it. The Map page's radar and traffic already paused this way.

- **The pixels keep moving while new METARs download, and a forecast keeps its step.** Every METAR fetch now runs in the background: the regular 10-minute fetch of the METARs and the G-AIRMETs and SIGMETs, the retry every minute after a failed fetch, the fetch for a newly added airport and **Fetch METARs** on the Home page. The strip keeps animating while aviationweather.gov answers (it used to stand still for as long as the fetch took, up to half a minute when the service was slow, and again at every retry while it was failing). **Dim while updating** still fades the pixels down during a fetch, but they keep moving. Only one fetch runs at a time: a regular fetch or retry that comes due while one is running is skipped, a new airport's METAR is fetched right after the running fetch, and **Fetch METARs** waits up to 20 s for the running fetch and then fetches (so it can take a little longer to come back); if that fetch is still running after 20 s, the button says a fetch is already running instead. When new data arrives in the middle of Flight Category Forecast or Precipitation Forecast, the forecast goes on at the step it was on instead of jumping back to Now, on the strip, the Micro and the pages, and setting the Pi's clock back no longer holds a forecast at Now. For scripts and integrations: `GET /fetch` now waits up to 20 s for a fetch already under way before it fetches (up to about 80 s in all, was about 30 s), and answers 503 if that fetch is still running (see [API.md](API.md)).

- **Error dialogs on the web pages say why.** When a button's request fails (a refused save, a conflict, a fetch that is already running), the dialog now shows the Chart's own reason instead of just the status ("400 Bad Request").

- **A dimmer "nothing here" in Advisories, TFR and FAA Delays.** An airport with no advisory, no TFR nearby or no FAA delay now lights a dimmer white on the strip (15% instead of about 20%), so the airports that do have something stand out more. The legends still say "Dim white", and the web map looks the same (it brightens very dim colors so they stay visible). The slow breathing while a feed's first data is loading, and the dim white of Wind, Wind gusts and Wind direction, are unchanged.

- **Cheaper TFR checks on large charts.** Working out which airports are inside or near a TFR now skips TFRs that are far away and remembers each airport's distances until the TFR list changes, which lowers the CPU use of the Chart's update cycle. Nothing about what the TFR visualizer shows has changed.

- **Lighter `/api/live` and `/api/status`, and a new `/api/version`.** All the Chart's JSON answers are now compact (no spaces after separators; same fields, same order), and `/api/live` and `/api/status` are gzipped when the client asks for it (`Accept-Encoding: gzip`), which makes them much smaller to send; these answers carry `Vary: Accept-Encoding`. Home Assistant asks for gzip by default and decodes it on its own, so the integration needs no change. The Copilot doesn't ask, so it still gets plain (compact) JSON. The new `GET /api/version` returns just `{"version": "..."}` (no login, never cached), and the Cockpit uses it to notice an update instead of reading all of `/api/status`. See [API.md](API.md#get-apiversion).

- **Advisories, TFR and FAA Delays breathe dim white, not red, until their first data, and a failed first fetch is tried again every minute.** Switching to Advisories could leave every pixel on the slow red "no data" blink for up to 10 minutes: the first G-AIRMET fetch after a start is tried once, and when it failed (aviationweather.gov timing out or dropping the connection) nothing asked again until the next regular fetch. Now an airport that is only waiting for a feed's first data slowly breathes dim white (legend entry "Waiting for the G-AIRMETs and SIGMETs", "Waiting for the TFR list" or "Waiting for the FAA status", `key` `waiting`, `effect` `pulse`), and a job asks again every 60 s for any of the three feeds whose first try failed, until each has loaded once (the later regular fetches keep the old data on a failure, as before). The slow red blink stays for what is a real problem: in Advisories and TFR an airport whose position is unknown (its legend entry is now "The airport's position isn't known"), and in FAA Delays a status the Chart can't read. The waiting breath shows with **Missing data blink** off too. See [API.md](API.md).

- **Pick a visualizer straight from the Map page.** The visualizer's name between the arrows is now a button: tap it and a grid of every visualizer opens (each a tile with its icon above its name, the active one highlighted), and tapping one switches to it at once; the arrows stay. It works the same in the page header and in the map's own control in fullscreen. On the Cockpit's Map tab (`/remote`) that control is always shown, since the Cockpit has no page header. The ones left out of auto-rotate are dimmed and say "skipped" but can still be picked, and the list follows the active visualizer and the skip list as auto-rotate and the Cockpit change them. It closes when you pick, tap outside or press Escape; the arrow keys (left and right by one, up and down by a row), Home, End and Enter work in it, tiles are 72 px tall and the grid is 4 wide on a desktop and 3 on a tablet or phone, and it scrolls only if the screen is too short. Nothing changed in the API. Not yet tried on the iPad's Safari 12 (checked in Chrome at desktop, tablet and phone widths).

- **The Map page says why an airport is closed.** Click an airport the FAA lists as closed, under a ground stop or delayed, and its **Summary** tab starts with a line like "Closed by the FAA until 14 Nov 22:30Z", then the FAA's own text under it: a closure's NOTAM, or the reason for a ground stop or delay (such as "thunderstorms"). It shows with any visualizer, not only FAA Delays. `/api/metar/<code>` has the new `faa` field (see [API.md](API.md#get-apimetarcode)).

- **Live traffic follows the map.** Tick **Live traffic** on the Map page and pan or zoom: you now see the aircraft in the view, not only the ones around your airports (pan to New York and you see New York's traffic). A view more than 250 NM from its center to a corner (the most one adsb.fi request covers) makes the checkbox read "Live traffic, zoom in…" instead, and "Live traffic, loading…" the moment you zoom in far enough, and again whenever moving the map makes the Chart fetch. The Chart shares what it fetched between pages looking at the same place, asks adsb.fi at most once a second, and starts only one new place per `geo.map.traffic_seconds`; the answer is gzipped (about 21 KB instead of 85 KB for a busy circle). `/api/traffic` takes `lat`, `lon` and `nm`, and its answer has `too_wide` and `max_view` (see [API.md](API.md#get-apitraffic)). Measured on a Pi Zero W, a busy fetch takes about 0.25 to 0.5 s of its one core; not yet tried on the iPad's Safari 12.

- **The Chart serves its visualizer icons, so the Copilot can show icons it doesn't know yet.** Each visualizer's icon is now also at `/api/icon/<name>`, as a small 20x20 mask that a client draws in its own colors, and `/api/status` and `/api/live` give each visualizer an `iconRev` that changes only when its icon does. A Copilot can then fetch the icon of a visualizer that is newer than its firmware (FAA Delays' hourglass, for one) and keep it, instead of showing none; the Copilot firmware that does this comes in a later release. The icons are drawn ahead of time, so the Chart does no drawing when asked, and nothing else in `/api/status` or `/api/live` changed. Rainbow's icon there is its plain one-color version (three arcs), since a mask has no colors. For developers: after changing an icon's shape in `web/icons.py`, run `tools/make_icon_masks.py` (it needs `rsvg-convert`) and commit the regenerated `web/icon_masks.py`; the tests check that they match. New endpoint in `API.md`.

- **No lightning flicker in Advisories, TFR and FAA Delays.** These three show something other than the weather at the airport, so a lightning flicker over their colors only got in the way (a thunderstorm could hide a TFR or a ground stop). They no longer flash lightning, and their legends no longer list it; every other weather visualizer is unchanged, and the lightning settings in Config work as before.

- **FAA Delays (new visualizer): each airport by its FAA status.** Every airport shows its worst status on the FAA's NAS Status right now: closed is magenta, a ground stop blinks red (bright and dim), a delay is yellow under 30 minutes, orange for 30-59 minutes and red for an hour or more, and no delay is dim white. A delay's minutes are a Ground Delay Program's average, or the middle of an arrival or departure delay's range. Only full closures count: a NOTAM that closes an airport only to some aircraft (`TO NON SKED`, `EXC` or `PPR`, such as LAX, SAN and LAS closed to transient general aviation until 2027) is left out, and a closure lights only between its NOTAM's start and end. The status is fetched in the background every 5 minutes (about 2 KB) and the pixels are redrawn only when something changed. The FAA names airports by their FAA id (SAN, HNL), so the station lookup now also keeps each airport's FAA id: Hawaii, Alaska and the territories match once it has run, the lower 48 at once. An airport the FAA does not list (one outside the US, or in Hawaii, Alaska or the territories before the lookup has run) is dim white, as with no delay; before the first status comes, every airport shows "No FAA status yet" (the missing-data blink). It is number 13: Flight Category Forecast is now 14, Precipitation Forecast 15, Rainbow 16 and Chase 17 (use ids, see API.md). Its icon is a new `hourglass`; a Copilot with the matching firmware fetches it from the Chart (see "The Chart serves its visualizer icons" above). Ground stops, Ground Delay Programs and arrival and departure delays follow the FAA's documented format but have not been seen in the live feed yet.

- **Hidden pixel: a wired pixel that shows nothing.** **Config > Airports** has a **Hidden pixel** switch on every pixel row: a pixel that is wired but shows nothing and is not an airport. It bridges a gap in a string so no wire has to be cut, and its number stays in the strip. The row goes quiet (a "hidden pixel" badge) and its code, name, Micro and mock boxes are disabled; a row that still has an airport cannot be hidden and a hidden row cannot take a code (the page shows the server's sentence under the row); the spare pixels at the end of the last string stay plain blank rows. The tab's count line says how many are hidden. In **Plan a new chart**, **Allow skipped pixels** now works (it was disabled): it is sent with the plan, remembered when the page reloads, and the plan draws hidden pixels as hollow dashed pins labelled "hidden" (hollow circles on the Board view), counts them on the shopping list, shows them in the Apply panel and writes them as `"skip": true` in the `config.json` snippet and on Apply. Rainbow and Chase leave hidden pixels dark, and Locate skips them (the startup sweep and the test pattern still light every pixel). What Home Assistant, the Cockpit and the Copilot see is unchanged: hidden pixels are not listed, and the other pixels keep their numbers. For scripts: `airports[].skip` in `config.json` and a new `/config/airports/<pixel>/skip/<true|false>` route.

- **Plan a new chart: the Undo stays on the page, also after a restart.** **Undo last apply** now sits in its own card at the top of the page whenever a backup exists, with or without a plan on screen (it used to vanish when a restart cleared the plan).

- **Plan a new chart: Apply to this Chart.** A finished plan has an **Apply to this Chart...** button. It opens a panel on the page (no pop-up) that sums up the change (airports moved, added, dropped ones that become virtual airports, the pixel count before and after), warns that the strip must be wired in the plan's order, names the backup and asks you to tick "My strip is wired in this order" before **Apply** enables. Apply makes a timestamped backup of `config.json` (private from the first byte; the newest 5 are kept, and an older one is removed only after the write has worked; a write that fails takes its backup away again, so an Undo is only offered for an apply that happened; the time in the name never goes below the newest backup's, so a Pi whose clock was behind still undoes the right apply), changes the airports, pixel count and virtual airports, and offers **Restart now** when the strip has to restart for the new pixel count (the same test as the Airports page's banner). A plan the Chart already has says "Nothing to apply" and makes no backup. The wiring warning names the real LED numbers, codes in a hand-edited `config.json` are compared without case or spaces, and a code twice is refused with its place. **Undo last apply** (asks first) restores those from the backup, also after a reload: other settings stay, airport edits made since are lost. If the plan or config changed since you looked, the panel checks again; it is off while a plan runs. The config snippet stays for carrying a plan to another Chart.

- **Plan a new chart: the airport download sends several requests at a time and shows its progress.** It now sends 3
  requests at a time instead of one (still within aviationweather.gov's limit of 100 a minute), so one slow answer no
  longer holds up the rest. How much faster that is depends on how often the weather service times out: one test of a
  16-tile box took 15.7 s instead of 40.1 s, another 28.2 s instead of 11.9 s because a timeout held one request for
  20 s. A whole national chart has not been timed yet; it takes minutes the first time, and the airports are saved for
  a day. The bar now fills during the download (stations 0 to 60%, airport details to 70%, then the plan) with labels
  such as "Downloading stations: tile 87 of 270", and never goes back when the tile estimate grows. `fraction` in
  `/config/planner/progress` is no longer null during the fetch (once the fetch reports). When saved airports answer
  instead of a download, the result's notes say how old they are. A busy weather service that answers 429 slows the
  requests once per burst, not once per request, and the requests already queued wait out the pause too.
- **Plan a new chart** (the Chart Planner page, B90 part 3): a new page at `/config/planner`, reached from the
  **Plan a new chart** button on **Config > Airports**. Pick a chart (a sectional, starting with the Web map's, or the
  US Wall Planning chart), the airports (your current ones, a pasted list of codes, or a recommended set picked from the
  METAR stations on the chart: a number of strings (it starts at the strings your kept airports fill, and you raise it
  to ask for more), a number of airports or as many as fit, with an even-coverage slider and "must keep"
  ticks), the board size (width and height in inches; only Houston's 22 in height and the wall chart's shape are measured, so check the
  height of any other sectional), and the pitch, spacing, move, string length and tolerance. The result is a build map (every pixel
  numbered with its airport, the wire coloured green, amber or red with the extension to cut printed on it, the free
  joins dashed with their cable length, a start marker and a line to where each moved pixel truly is; the
  map is a Leaflet map like the Map page's: drag, scroll, pinch or double-click to zoom, with the pixels at their real
  latitude and longitude (a chart across the date line, such as the Western Aleutians, shows continuously), the
  chart's usable area outlined, and an optional **Background** (None, Sectional, Satellite or Street, with an
  **Opacity** slider; off by default, remembered in the browser; the Sectional is the FAA's VFR Sectional, and a hint says to zoom in when it is too far out to show, as on the whole-US chart). Without internet for Leaflet the page shows the Board view and a note, with the lists and the snippet. A **Map | Board** switch shows the board's own
  drawing in millimetres instead (the Fit, - and + buttons belong to that view); the map spans the page and the lists sit under it in two columns on a wide screen), a cut list, joins, a shopping list, power advice, the crowded airports and why, the three nearest board
  sizes, and the airports in the new order as a `config.json` snippet to copy. Lengths show in mm and inches. **Allow skipped pixels** is
  shown off until the Chart supports it, and **Apply to this Chart** (the next entry) can put a finished plan on the
  Chart. The planning runs in the background (the airport fetch of a national chart takes a few minutes on
  a Pi), with progress and a Cancel button that also stops a plan in the middle; a reloaded page picks the running plan
  up. A plan never goes over the Chart's 1000 pixels, the pitch (20 mm or more), string length (10 or more), spacing and
  moves (up to 25 mm) have limits that keep it from running for hours, a plan still running after 15 minutes is
  stopped, and the board sizes are not tried above 400 airports. New endpoints in `API.md`.

### dman776 26.11.12 (2026-11-12)

- **The Chart announces itself on the network**: the first part of running several maps on one network. Each Chart now
  tells the network it is there (zeroconf, as a `_metarmap2._tcp` service named for the map), so a Copilot can find it
  without an address. **Config > System > Access** has a new **Map name** (blank uses the computer's name) and an
  **Announce on the network** switch, and `/api/status` has `name` and `announcing`. It needs the `zeroconf` Python
  package: `install.sh` installs it, but an update doesn't install packages, so on an existing Chart Home shows an
  **Install network discovery** button that runs `pip install --only-binary :all: zeroconf` and starts announcing at once,
  with no restart. Only a ready-made package is used: a Pi Zero (Python 3.9) gets zeroconf 0.39.4, which installs in
  seconds, where the newest release would be compiled for over ten minutes and fail.
  The dialog says the one-time install can take 5 minutes or more on a Pi Zero and can be closed: the install goes on,
  and the button glows and counts the time (a page opened meanwhile picks it up), then the page reloads when it is done.
  The dialog shows pip's stage and the time it has taken, and every line pip prints goes to
  `metarmap.log` (`pip: ...`, with a note every 15 seconds while it is quiet). Without the package the Chart runs as
  before. The Copilot's map picker is still to come
- **A map can have no pixels, only virtual airports**: **Number of pixels** on the Airports page now accepts 0. With 0
  the Chart does not open the LED strip at all (the pin and the NeoPixel library are left alone), and the airports
  are all virtual: the Map page, the API and Home Assistant work as before. It used to refuse anything under 1
- **Scheduled jobs are on time during forecast looks, and the Chart uses less of the Pi's processor again**: between
  frames the Chart now rests until the next pixel is due to change, where before it checked every pixel 20 to 100
  times a second, and it stops each second to run its scheduled jobs. Before, while a forecast visualizer played its
  sequence (20 to 28 seconds), the METAR fetch, auto-rotate, the sunrise and sunset brightness and quiet hours waited
  for the sequence to end, so they could be up to half a minute late. Now the METAR fetch every 10 minutes can come
  part way through a forecast sequence: the lights hold for a few seconds while it runs, and the sequence starts again
  from Now. A step no longer waits for the Chart's next check before it changes, which takes away a small part of
  the delay that let a forecast sequence run a little long; the pixels keep in step with each other as before. A
  brightness or visualizer change, new METARs, the end of a locate pulse and the fetch dim still show within about a
  twentieth of a second
- **The Chart uses less of the Pi's processor**: while every pixel shows a steady color (Flight Category on a quiet
  day, for example), the Chart now checks its pixels 20 times a second instead of 100, and it sends the colors to the
  pixel strip only when something changes (a new color goes out at every check for its first tenth of a second, and
  the strip every second anyway, so a pixel that picked up a wrong color is put right), where before it sent the
  whole strip at every check, whatever the visualizer. Blinking, breathing, lightning, Rainbow, Chase, the fetch dim, locate pulses and the startup sequences look the same, and a brightness or visualizer change still
  shows within about a twentieth of a second. It also fixes a slow build-up of bookkeeping between METAR fetches
  (a few hundred small leftovers by the time the Chart rebuilt its animations)
- **A stuck speech server no longer leaves the Listen, AWOS and ATIS buttons hanging**: the Chart now gives the
  speech server (Kokoro or Piper) at most 2 minutes in all to read a report, the new **Time limit** in
  Config > System > Spoken weather (5 to 300 seconds, `speech.timeout`), where before a server that sent its answer
  slowly could keep it waiting without end. A Kokoro slower than real time needs about twice the report's length,
  so raise it if a long ATIS stops early. If the server doesn't answer in time, the button says "Kokoro didn't answer
  in 120 s". After that, or if the server can't be reached, the Chart stops asking it for 30 seconds and answers at
  once, "The speech server isn't answering; trying again in 25 s", waiting longer each time it still doesn't answer
  (up to 5 minutes); the first report it reads, or a change to any speech setting, ends the wait, and reports the
  Chart already has still play. **Test** in Config and the Pronunciation page's speaker still ask the server during
  the wait, so you can try it again right after restarting it. The Web, the Cockpit and the Copilot show that line
  where they show an error today. Pressing the same airport again (or on two
  devices) while its report is being made no longer asks the server twice, and when a report can't play, the Web and
  the Cockpit no longer ask for it a second time just to learn why. Each report's time is in the log, with a warning
  over 10 seconds and an error when it didn't answer. New for clients: 504 for a server that didn't answer in time (on
  `/api/speak/<code>.audio`, `/api/atis/<code>.audio` and `/config/say.audio`) and 503 while it's left alone (the
  first two), `speechOk` and `speechError` in `/api/live`, and `/config/speak/<code>.audio` (login needed) for
  Config's Test (API.md)
- **The Chart's web server queues more waiting connections**: when the Pi is busy, up to 64 connections wait their
  turn instead of being turned away (it was 5)
- **Installing the Chart turns Wi-Fi power saving off**: with it on, a Pi Zero W could take minutes to fetch what takes
  seconds (the AWOS and ATIS audio from a speech server ran at ~19 KB/s, against ~690 KB/s with it off).
  `./install.sh`, for a first install or a re-run, now installs the `iw` package, adds a small
  `wifi-powersave-off.service` that switches it off at every boot (or, where NetworkManager runs the Wi-Fi, a
  NetworkManager setting that does the same), applies it right away and prints the result. It does nothing on a Chart
  with no Wi-Fi, and a Wi-Fi chip that can't do it only gets a warning; the install carries on. A hand-made service of
  the same name is replaced. Check with `iw dev wlan0 get power_save`
- **Press and hold a visualizer to skip it**: on the Cockpit and on the Copilot, hold a visualizer's icon for about
  half a second to leave it out of auto-rotate, and hold it again to put it back. A skipped visualizer shows a dimmed
  icon and a small "skip" badge (the Cockpit also confirms with a message; the Copilot says something only when it
  can't, and plays a high pop for a skip and a low pop for putting it back); a tap still picks it. It is the same list
  as Config > Visualizers > *Visualizers in auto-rotate*, kept on the Chart, so every Cockpit and Copilot sees the same
  marks. The Copilot needs firmware newer than v26.11.10 for this (its other news: a chime when it reaches the Chart,
  a **Sounds** setting on its web page, and a speaker button on its logo's splash for the volume).
  Rainbow and Chase can't be skipped (auto-rotate always leaves them out), nor can the last visualizer auto-rotate
  still shows. New for clients: `GET /visualizer/<id>/skip` and `/unskip` (saved, no login, answer
  JSON), `skipped` on each entry of `/api/status`'s `visualizers`, and `skip` in `/api/live`'s
  `visualizer.autoRotate`. Skipping or unskipping doesn't restart the auto-rotate countdown or refresh the LEDs
  (also when the list is edited in Config), and a refusal (400) answers JSON with a `reason`
- **The spoken weather says more, as a pilot would**: an airport's AWOS (the METARs page, the Map page's Listen tab,
  the Cockpit) now reads four more things when the METAR has them, each as its own sentence. After the visibility,
  the runway visual range, a sentence per runway ("Runway two eight R V R two thousand four hundred feet.",
  "Runway one tree R V R variable from two thousand six hundred to more than six thousand feet, improving."; a runway
  reported without a value isn't read, as the Decoded tab leaves it out). After the altimeter, from the remarks: the
  peak wind ("Peak wind two niner zero at tree five, at one four five zero Zulu."), a wind shift ("Wind shift at zero
  five two zero Zulu, frontal passage.") and when rain, snow or other precipitation began and ended ("Rain began zero
  tree zero niner Zulu, ended zero tree two seven Zulu."). The flight category is still last. A METAR without them
  reads as before, and nothing else from the remarks is read. The spoken ATIS now reads the runway visual range in
  its weather line too (the ATIS remarks are still left out). API: `/api/speak/<code>` and `/api/speak` have the new
  sentences, and `/api/atis/<code>` (and its `lines`) the runway visual range (API.md)

- **Lightning remarks explained, and distant lightning no longer flashes**: the Decoded tab on the Map page now reads a
  METAR's lightning remark: how often (occasional, frequent, continuous), what kind (in-cloud, cloud-to-cloud,
  cloud-to-ground, cloud-to-air), how far (overhead, in the vicinity, distant) and which way (`OCNL LTGICCG E AND SW`:
  Lightning: Occasional in-cloud and cloud-to-ground, east and southwest; `LTG DSNT ALQDS`: Distant in all quadrants;
  `FRQ LTGICCG OHD-S-SW AND DSNT W`: Frequent in-cloud and cloud-to-ground, overhead and south through southwest,
  distant west). It used to say only "Lightning observed" and list the group again under Other remarks. The Summary
  tab and the spoken weather say it too, without the kind ("Occasional lightning distant north.", "Frequent lightning
  overhead.", "Lightning in the vicinity, east and southwest."). The pixel's lightning flicker now means lightning at,
  over or near the airport: an airport whose only lightning is distant (`LTG DSNT`, more than 10 miles away, the most
  common lightning remark from automated stations) no longer flashes, unless it also reports a thunderstorm (`TS`,
  `VCTS`), which flashes as before. A mock METAR follows the same rule. API: `lightning` in `/api/status` and
  `/api/live` is `true` only for lightning at, over or near the airport (it was `true` for any `LTG`, distant too), and
  in `/api/metar/<code>` the `decoded` Lightning lines and the `summary` lightning sentences say more (API.md)

- **The Decoded tab reads the whole METAR**: an airport's Decoded tab on the Map page now also explains the groups of
  the report itself that the weather feed leaves out. A special report (SPECI) or a corrected one (COR, or CCA, CCB...
  for the first, second... correction) gets a **Report type** line after Observed; any other report has none (AUTO
  isn't shown: most US reports are automated, and Station type already says so), so most reports look as before.
  After Wind, **Wind variability** (`350V050`: varying between 350° and 050°). After Visibility, the **Lowest
  visibility** (`0500NE`: 500 m to the northeast) and the **Runway visual range**, one line per runway
  (`R13R/1200VP6000FT`: Runway 13 right: varying 1,200 to more than 6,000 ft; `R24/0600N`: Runway 24: 600 m, no
  change); a runway reported as `R24/////` (no value) has no line. A cloud layer reported with CB or TCU says
  cumulonimbus or towering cumulus, and one whose height isn't known (`FEW///CB`), which the feed leaves out, gets its
  own line after the others (Few cumulonimbus, height not known). Where the Clouds line said Clear, CAVOK now has a
  line saying what it means (ceiling and visibility OK: visibility 10 km or more, no cloud below 5,000 ft, no
  cumulonimbus or towering cumulus, no significant weather), and NSC and NCD say no significant cloud and no clouds
  detected. After Altimeter, for reports outside the US: **Recent weather** (`RERA`: rain since the last routine
  report, not now), **Wind shear** (`WS R20`), **Runway state** (`R24L/290145`: wet or water patches, covering
  51-100%, 1 mm deep, friction coefficient 0.45; a code that isn't in the WMO tables is shown as reported) and the
  **Trend** for the next two hours (NOSIG: no significant change; `TEMPO 4000 RA BKN014`: temporarily visibility
  4,000 m, rain, broken 1,400 ft). Groups it doesn't know, like military color states (BLU, YLO1), are left out as
  before, in the trend too; another code in a trend that it can't read is shown as reported. A METAR typed as a mock
  now reads its weather and clouds as the fetched one does, without the trend's (a mock with `TEMPO ... RA` used to
  show rain on its pixel), and reads `9999NDV` and clouds like `BKN020///`; a mock with a visibility like `1/0SM` is
  refused as not a METAR (it used to fail with an error). Nothing else changes: the lightning flag, the pixel looks,
  the Micro and the spoken weather work as they did. API: in `/api/metar/<code>`, `decoded` has the new labels
  (API.md)

- **The Decoded tab explains a METAR's remarks**: an airport's Decoded tab on the Map page now reads what follows RMK
  in the METAR, in plain English after Altimeter and Lightning: the sea-level pressure, the exact temperature and
  dewpoint, precipitation since the last hourly report (or in 3, 6 and 24 hours), the pressure trend, the peak wind, a
  wind shift (frontal passage), tower, surface and variable visibility, a variable ceiling, the 6 and 24 hour high and
  low temperatures, when rain, snow or a thunderstorm began or ended, ice, snow depth and snowfall, sensors out of
  service, and the station type and maintenance flag. Anything it doesn't read yet is listed as **Other remarks**, as
  the raw text: thunderstorm locations (like `TS E AND SW MOV NE`; lightning is read since, see above), icing
  (`VRY LGT ICG`), local winds (`HARBOR WIND 11015KT`), visibility in one direction (`VIS N-E 1 1/4`), showers around
  the station (`SHRA ALQDS`) and other plain-language remarks. A METAR with no remarks looks as before.
  Nothing else changes: the lightning flag, the pixel looks, the Micro and the spoken weather work as they did. The
  Decoded tab scrolls inside the popup when the list is long, and its label column is narrower so the values keep room

- **The Web map polls less data**: a pixel that steps through colors, like the Flight Category Forecast, used to send
  every frame of its loop to the browser, about 79 KB per poll for 50 pixels. It now sends each color once and how
  many frames it holds, 12 to 26 KB, and looks the same. API: in `/api/live` a `cycle` look (`leds[].look`) keeps
  `colors` as the distinct colors in order of first appearance and adds `runs`, `[[colorIndex, frames], ...]`, one
  full loop; `step` is unchanged and other effects are unchanged. The Copilot only uses the distinct colors and is
  unaffected

### dman776 26.11.10 (2026-11-10)

- **Changing Update to or Branch checks GitHub right away**: in Config > System > Software, picking a new channel or
  branch saves it and then runs Check now for you, the button glowing while it checks, so the status line is current
  without pressing anything. It only checks, never installs. If the setting can't be saved nothing is checked, and
  choosing Branch with none picked yet waits until you pick one
- **Lightning on forecasts**: Flight Category Forecast and Precipitation Forecast no longer flash lightning (or list it
  in the legend) by default, where a flash over the steps can be distracting. A new switch in Config > Visualizers >
  Forecast turns it back on. The other visualizers keep flashing. It shows only while Lightning animation is on, and that
  setting still wins: with it off there is no lightning anywhere. `lightning.forecast`, off by default
- **Precipitation Forecast** (new visualizer): every airport steps through its weather now (the METAR) and as its TAF
  forecasts it 3, 6 and 12 hours ahead, fading from one step to the next, all airports together, each step looking as it
  does in Precipitation (the color is what it is, the effect how heavy). A TEMPO or PROB group counts when its weather is
  more significant (thunderstorms, then ice, snow, rain...; the heavier of two of one kind). A dry forecast is off, and a
  step with no TAF is the dim white of Flight Category Forecast. It shares that visualizer's settings, so the Config
  card is now **Forecast**, and its step indicator. It is number 14: Rainbow is now 15 and Chase 16 (use ids, see
  API.md). Its icon is a new `umbrella`; the Copilot draws none for it until it learns the name
- **Config > Visualizers has a card for each visualizer with settings of its own**: the old **Visualizer** card is
  now **Global** (default visualizer, missing data blink, only show legend items in use, lightning, auto-rotate),
  followed by **Flight Category** (estimated category breathing), **Forecast** (step time, TEMPO and
  PROB) and **TFR** (nearby distance). A new visualizer with settings gets a card named after it. The settings
  and the API are unchanged
- **Flight Category Forecast shows its step**: the Map page's legend, the Cockpit and Home list Now, +3h, +6h and
  +12h with the one on lit, and the Micro in Visualizer mode shows it as its title ("FC +3h"). They follow the pixels,
  not the page: a step is the time you set plus a second of fade. `/api/live`'s `visualizer.step`. An airport with
  lightning now flashes over all of the steps instead of only the first four seconds of them
- **Flight Category Forecast** (new visualizer): every airport steps through its flight category now (the METAR) and
  as its TAF forecasts it 3, 6 and 12 hours ahead, fading from one step to the next, all airports together. A TEMPO
  or PROB group counts when it is worse than the base forecast (turn that off in Config > Visualizers); each step
  shows for 6 seconds by default (also a setting). An airport that issues no TAF (only about 700 US stations do) shows
  a dim white for the forecast steps. TAFs come from aviationweather.gov, fetched at most every 30 minutes. It is
  number 13, after TFR: Rainbow is now 14 and Chase 15 (use ids, see API.md). Its icon is a new `clock`; the
  touchscreen draws none for it until it learns the name
- **Less CPU while pixels animate**: the LED loop ticked 100 times a second whatever the pixels were doing, which kept a
  Pi's CPU at 100% with Flight Category Forecast (every pixel animating). It now ticks at an eighth of the shortest
  step of the looks on the pixels (at most every 0.05 s); Rainbow and Chase keep the full speed. The pages' poll (`/api/live`) also converts the looks once per
  rebuild instead of at every poll: with Flight Category Forecast that was 17 times the work of Flight Category,
  for every open page, every second
- **The Chart starts without waiting for the airport lookup**: where the airports without a report are, and their
  names, are looked up in the background at startup. aviationweather.gov's station lookup has taken 20 s (and answered
  504), which held the LEDs back that long. The pixels come first; the Map page's rings and any empty airport names
  follow when the lookup is done, and a failed lookup is tried again every minute, as before
- **The Cockpit has an icon on the Home Screen**: saving it to an iPad's (or iPhone's) Home Screen shows the MetarMap2
  plane instead of a blank page thumbnail. An icon already added stays as it was: remove it and add it again
- **Click a line of an ATIS to hear it**: on the Pronunciation page's sample, the Cockpit's ATIS, the METARs page and
  the Map popup's Listen tab, a click on a line jumps the audio to it. It also works before you've pressed Play (the
  Pronunciation page) and after the reading has ended. The start of a line is worked out from its words, so a jump
  lands half a second early, not to miss it
- **The Micro can show the visualizer**: Config > Physical display > Micro has **Micro shows**, Airports (each airport
  in turn, as before) or Visualizer: the visualizer's short name on the top (yellow) rows and its icon below, like the
  startup splash, redrawn as soon as the visualizer changes (the buttons, auto-rotate, Home Assistant). No pixel
  pulses in Visualizer mode; quiet hours still blank it. Rainbow and Chase have one-color icons for it. The Map
  page's Micro shows it too; `display_screen.shows` in the API
- **The Micro's splash at startup**: "MetarMap2" on the top (yellow) rows and the airplane logo centered below, for 5
  seconds while the rest of the Chart starts (in place of "MAP / Starting.."); the airports follow. The Map page's
  Micro shows it too
- **Cockpit and Map page on an older iPad's Safari**: the map's background (the sectional, satellite or radar) shows
  again; the legend's title used a call older Safari doesn't have, and the map stopped before loading its tiles. The
  Cockpit's Info tab shows Locate, AWOS and ATIS again instead of drawing the airports over them
- **Cockpit in the top menu**, between Map and Config: it opens the Cockpit (`/remote`), the kiosk page for a tablet
- **Names for the five pieces**: MetarMap2 is now **Chart** (the map on the wall: the Pi and its LEDs), **Micro** (the
  OLED screen), **Web** (the web UI), **Cockpit** (the kiosk page at `/remote`) and **Copilot** (the touchscreen,
  metarmap2_remote). The README introduces them; page titles say "MetarMap2 Web" (the Cockpit, "Cockpit · MetarMap2",
  and "Cockpit" on an iPad's Home Screen); the web UI says Cockpit where it said Remote, and Micro where it said OLED
  (the Config section, the Airports page's column, the Home and Cockpit switches, the Map page's copy). The brand
  beside the logo is "MetarMap2 Web", Home's **LED brightness** is **Pixel brightness**, and the Map page is a "Live mirror of
  the Chart and the Micro. Click an airport for its weather." The legends say "What the
  pixels mean" (Map, Home and the Cockpit). Home and the Cockpit say pixel for LED (Pixel brightness, "The pixels
  return to their normal schedule") and the Chart for the device ("Restart the Chart now?", "Can't reach the Chart",
  "back on when the Chart restarts"), and the Cockpit's
  name is beside its logo. Config says so too: quiet hours force "the pixels' brightness" to 0% (the Micro blank), the
  Wi-Fi switch moves "the Chart", and the Airports page asks to remove airports "from the Chart". Config: Physical display's **LED pixels** is **Chart pixels** (and the Micro's **Highlight active airport** pulses
  "the pixel of the airport on screen"), the **Virtual
  map** tab is **Web map**, and the Visualizers tab and the Airports page say pixel where they said LED, and the Chart
  where they meant the device ("Shown when the Chart starts"). The README and API.md follow: pixel for the light at an airport (LED where it means the
  hardware: the strip, the wiring), the Chart for the device. Only what you read changed: the URLs (`/remote`),
  settings (`display_screen.*`, `led.*`) and API fields are the same

### dman776 26.11.08 (2026-11-08)

- **Visualizer icons and short names**: each visualizer has an icon (a cloud for Ceiling, a droplet for Dewpoint
  Spread...) and a short name for small screens ("Density Alt", "Wind Dir"). The Remote page's visualizer chips
  show the icons, and the Map page's legend shows the running visualizer's beside its name. `/api/status` and
  `/api/live` send both as `shortName` and `icon` (the icon by name, from a fixed list in API.md), for the
  touchscreen remote's new visualizer picker
- **Pronunciation for the AWOS and the airport's name**: the Pronunciation page's tunings (`speech.tunings`) are now
  said in the AWOS too (`/api/speak/<code>`, its audio), not only the ATIS, and in both the airport's name follows
  them (the ATIS's first line, the AWOS's first words), as an airport's own or every airport's
- **Hear a tuning before saving it**: a speaker beside each row of the Pronunciation page reads its "say it as" aloud
  right away, saved or not, to tweak until it sounds right (`GET /config/say.audio?text=...`, login needed; at most
  200 characters). It and Try it's ATIS never play at once
- **Config > System > Spoken weather**: Pronunciation moved from under Spoken ATIS to under the speech server, as it
  is for the AWOS too; it shows whenever speech is on. Its page says "Spoken weather is off" (was "Spoken ATIS is
  off") only when speech is off or has no server
- **Listen in the Map page's airport popup** (and the Remote page's Map tab): with spoken weather on, a fourth tab,
  **Listen**, plays the airport's **AWOS**, and its **ATIS** where it publishes one (with spoken ATIS on), with the
  information letter and time. While it plays, the popup shows the raw METAR (AWOS), or the ATIS as the FAA wrote it,
  line by line, the line being read lit. Closing the popup stops it; the
  popup's tab is remembered as the others are (Summary when spoken weather is off). If it can't play, it says why in
  the popup. On the Remote page, the popup and the Info tab never talk at once (one stops the other), and leaving
  the Map tab stops the popup's
- **Spoken ATIS** (`/api/atis/<code>.audio`, `/api/atis/<code>`, `/api/atis`; README: *Spoken ATIS*): the real ATIS
  for the airports that publish a digital one (about 75 large US airports; KHOU and KIAH around Houston), from
  atis.info, read aloud by the spoken weather's server. Turned on in **Config > System > Spoken weather**
  (**Spoken ATIS**, `speech.atis`, off by default). The FAA's contractions are written out as words, runways and
  taxiways as a pilot says them ("runway two six left", "taxiway Echo Alpha"), and the weather as the AWOS says it;
  an airport with arrival and departure ATIS reads both. atis.info is asked only when an ATIS is played (at most once
  a minute) and every half hour for which airports have one
  - `/api/live`'s `leds[].atis`: the airport has an ATIS to hear
  - The speech cache keeps up to 32 MB of clips (was 60 clips), as an ATIS is a few times a METAR's length, and the
    speech servers have 2 minutes to read one (was 1)
  - "Intcntl" in a station's name is read as "Intercontinental" (the AWOS too)
- **The Remote page's Info tab** takes the place of the Locator and AWOS tabs: the airports, and what a press does,
  picked at the top: **Locate** (its LED pulses), **AWOS** (with spoken weather on) or **ATIS** (with spoken ATIS on;
  only the airports that publish one). The search and the "Locate is paused" badge are there for Locate, the bar
  of what's being read for AWOS and ATIS. `/remote#locator`, `#awos` and `#atis` open the Info tab in that mode, and
  the tab and mode last used come back
- **The METARs page has an ATIS button** beside AWOS, for the airports that publish a digital ATIS
- **Read the ATIS along** while it plays: line by line, the FAA's text over how it's said, the line being said lit
  and kept in view. On the Remote page's Info tab (ATIS mode) and in a panel on the METARs page.
  `/api/atis/<code>/lines` gives the lines
- **Pronunciation** (Config > System > Spoken weather > Pronunciation, `speech.tunings`): words and phrases of an
  ATIS said your way (a fix, a local name, the FAA's typos), for every airport or one, matched as whole words before
  the map's own rules. The page lists the words in your airports' ATIS that the map reads as written, and **Try it**
  shows and plays an ATIS with them

- **`/api/live` says whether the map can speak** (`speech`): true with spoken weather on and a server set, so the
  touchscreen remote offers hold-to-hear only then
- **Spoken weather sounds more like an AWOS**:
  - Flight categories as words: "VFR", "Marginal VFR", "IFR", "Low IFR" instead of "V F R", so the voice doesn't
    pause between the letters
  - Aviation digits: "tree" for 3 and "niner" for 9 ("altimeter tree zero zero five", "wind two niner zero"); teens
    and tens stay as they are ("thirty", "nineteen")

### dman776 26.11.07 (2026-11-07)

- **A METAR as text to be read aloud** (`/api/speak/<code>` and `/api/speak`): ATIS style, with every number spelled
  out as words ("wind one three zero at eight", "altimeter three zero zero five") so a text-to-speech voice can't
  misread it, `not reported` for what a report leaves out, and the airport's name with its abbreviations written
  out
- **The METARs read aloud** (`/api/speak/<code>.audio`, optional; README: *Spoken weather*): turned on in
  **Config > System > Spoken weather** (**Enable speech**), and read by a speech server on another computer, so a Pi
  Zero W can do it: Piper in Home Assistant (its Piper add-on, over the Wyoming protocol) or Kokoro (Kokoro-FastAPI).
  The section has each server's address and voice (and Kokoro's speed), and **Test** to hear one. Each clip is kept
  until the next METAR
  - **AWOS** buttons: beside each airport's Locate on the METARs page, and an AWOS tab on the Remote page; a press
    plays the report in the browser, with the words on the Remote
- **Home's Fetch METARs button counts down to the next fetch**: a ring (as on the Remote's auto-rotate) and the time
  left, in place of the button's icon. After a failed fetch it counts down to the retry (every minute). When the fetch
  has come, the page reloads with the new METARs
  - Fetch METARs by hand restarts the 10-minute wait, so the next regular fetch is a whole interval later instead of
    maybe a minute
  - `/api/live` has `fetch`: `next` (Unix time), `seconds` (the wait's length) and `fetched` (the last fetch)
- **Quiet hours play the startup sequence**: with the startup sequence on (`led.inittest`), the map goes dark at the
  start of quiet hours with the same sequence: the darkness follows its path, e.g. Radar's beam sweeps the colors off
  clockwise from north, Sweep from the same side, Sparkle LED by LED. Comet runs the other way along the strip and
  leaves it dark. At the end of quiet hours, the startup sequence lights the map up again. Only at the scheduled
  times (a settings change switches the LEDs at once, as before), and not while the LEDs are at 0% anyway
- **The OLED screen follows quiet hours**: with `led.quiet_hours` on, the screen is blank from the start time to the
  end time, like the LEDs, and the airports come back at the end. Turning quiet hours on or off, or changing the
  times, applies to the screen at once. The Home page's screen preview is blank meanwhile
- **The app is named MetarMap2**: the web header, the browser tab titles (`Home · MetarMap2`), the Remote page's logo,
  the README, API.md and the systemd service's description. The service is still `metarmap.service` and the package
  `metarmap`, so updates and `python -m metarmap` work as before
- **Auto-rotate can skip visualizers with nothing to show** (Config > Visualizers, under auto-rotate,
  `visualizer.auto_rotate.skip_dark`, off by default): a visualizer that would leave every LED and virtual airport
  off, such as Precipitation on a dry day or Advisories with none in effect, is passed over until it has something
  to show. A red "METAR not available" blink counts as something. If every other visualizer is dark, the current one
  stays. The previous/next buttons still go to every visualizer. In `/api/status`'s `config` too
- **Only show legend items in use** (Config > Visualizers, `visualizer.legend_in_use_only`, off by default): the
  legends on Home, Map and Remote list only what the LEDs are showing now, e.g. just VFR and MVFR, and follow the
  LEDs as they change (a fetch, an airport change, another visualizer). Rainbow and Chase always show their whole
  legend
  - The map knows exactly which entries are in use: each LED's look names the legend entries it shows (light snow:
    Snow and Light; an estimated MVFR: MVFR and Estimated; lightning over anything)
  - `/api/live` has `visualizer.legendInUse` (the entries' keys) and `legendInUseOnly`; `/api/status`'s legend
    entries have a `key` and `inUse`, so Home Assistant and metarmap2_remote can filter too
  - Precipitation's legend has the "METAR not available" entry the others have
- **Auto-rotate waits after a visualizer is picked by hand**: choosing one (Home, Map, Remote, Home Assistant or
  `/visualizer/...`) or using previous/next starts the auto-rotate delay again, so it's shown for the whole delay
  instead of being replaced whenever the timer was due. The Remote's countdown starts over with it
- **`geo.city` can't be one of astral's group names any more**: `Europe`, `US`, `UTC`, `Asia`, `Africa`, `America`,
  `Atlantic`, `Australia`, `Brazil`, `Etc`, `Indian` and `Pacific` passed the check added in 26.11.04 (they're in
  astral's list) but aren't cities, so the map stopped at startup with an `AttributeError`. A hand-edited one is now
  reset to Houston when the map starts, setting one through `/config/edit/geo.city` is refused, and `install.sh`
  asks for another city
- **One palette for the LED colors** (inside the code; every LED looks as before):
  - `lib/colors.py` writes its colors in ordinary RGB (`RED = (255, 0, 0)`) and gives the LEDs their (green, red,
    blue) order in one place, `color(NAME)`
  - No color is written as a raw tuple anywhere else: the flight category colors (LIFR is `DARK_MAGENTA`),
    precipitation, lightning, chase, rainbow, the startup sequences and the renderer use named colors
  - Five color names and four helpers nothing used are gone

### dman776 26.11.04 (2026-11-04)

- **Calendar version numbers**: releases from now on are named by date, `vYY.MM.DD` (`v26.11.04`), with `.1`, `.2`...
  for another the same day. The update check, the Update button, the release picker and `install.sh` read both
  kinds; the older `v1.1.0` to `v3.2.0` releases sort below every date and can still be installed. A map on 3.2.0
  sees the first dated release as an update (README: Versions)
- **The web code and the rest of the map** (inside the code; the web UI and the API work as before):
  - The web modules' `services` is typed as the map's `App`, and reads its parts directly instead of guessing
    whether each one is there (`getattr(services, "releases", None)` and five more)
  - When auto-rotate next changes the visualizer comes from `app.next_rotation()`, so `/api/live` no longer reads
    the scheduler's jobs
  - `GET /fetch` runs the same refetch as the map (`app.refetch_metars()`) instead of a copy of its steps
- **Config page groups**: settings that belong to a switch sit indented under it, with a line down their left side,
  and are hidden while it's off: Startup sequence (Sequence, and Sweep direction only for Sweep), Quiet hours,
  the OLED's Enabled, Lightning animation, Auto-rotate and, for the Branch update channel, the branch. The three
  brightness sliders are grouped under a Brightness heading
- **The update code has its own module** (inside the code; updating works as before): `run_update()`, `run_git()`,
  `install_newest_release()` and `restart()` moved from `lib/utils.py` to `update.py`, next to `releases.py`, which
  checks what's newest. `install.sh` calls it from there
  - Four helpers nothing used are gone from `lib/utils.py` (the old color `wheel` and three list and proportion
    functions)
  - The city lookups behind the sun times and the OLED's time zone (`get_location()`, `get_sun_times()`) moved
    from `lib/utils.py` to `sun.py`, which uses them
  - `lib/utils.py` is gone: Celsius to Fahrenheit is in `lib/units.py`, and the startup ping in `app.py`, its only
    user
- **A slow aviationweather.gov no longer holds up startup**: the map fetches the G-AIRMETs and SIGMETs in the
  background, as it already did the TFRs, and the Advisories visualizer shows them when they come (the log says how
  long they took). One restart had waited 21 seconds for them
- **Startup sequences**: besides the rainbow Comet, the map can fade in to the visualizer from where each airport
  is, over 3 seconds:
  - **Center out** from the middle of the box around the airports to its edges, and **Edges in** the other way
  - **Sweep** across the map from one of 8 sides (`led.init_sweep_from`: west to east, northwest to southeast...)
  - **Radar sweep**: a beam turning clockwise from north
  - **Sparkle in**: one LED at a time, in random order
  - Config > Physical display: the switch is now "Startup sequence" (still `led.inittest`, so Home Assistant's
    switch works as before), with a Sequence select (`led.init_sequence`, Comet by default), a Sweep direction and
    **Play now**. Changing either plays it once. A visualizer that drives the whole strip (Rainbow, Chase) fades
    in white, then starts. New `GET /led/init_sequence/play`

- **A parsed METAR is a `Report`** (inside the code; the web UI, the API and Home Assistant work as before):
  - Each airport's report is a frozen dataclass (`models.Report`, with `SkyLayer` for the clouds) with snake_case
    fields, instead of a dict with the API's camelCase keys; an airport with no report is `None` instead of `{}`
  - `Report.to_api()` gives the field names `/api/status` uses, and a test checks they're the same as before
  - The class that fetches them is `metar.Reports` (was `metar.METAR`)
- **A report without wind, visibility or an altimeter setting shows dashes** on the OLED instead of
  `CALM / 0SM / 0.00`, and the Map page's Decoded and Summary tabs leave out the wind instead of saying "Calm".
  The Wind and Wind Gusts LEDs show missing data for it instead of calm. A calm wind (`00000KT`) is still CALM, and
  the API still sends 0 for all three
- **At startup the LEDs show the visualizer first**, then the first "Highlight active airport" pulse 2 seconds
  later. It used to come right after the test pattern, before any visualizer color. The OLED shows the first
  airport at once
- **A misspelled `geo.city` no longer stops the map at startup.** A hand-edited city the sun times don't know is
  logged and replaced by Houston when the map starts, as other invalid settings are, and setting one through
  `/config/edit/geo.city` is refused. It used to fail with an `AttributeError` while loading the sun times
- **The METAR fetches say who they are**: every request to aviationweather.gov, the FAA's TFR list and adsb.fi
  sends `metarmap2/<version> (+https://github.com/dman776/metarmap2)`. The METAR and station fetches sent a fake
  Edge browser's User-Agent; the TFR, advisory and traffic fetches sent `metarmap/<version>`
- Cleanups inside the code: the standard library's `zoneinfo` instead of `pytz` (no longer a dependency);
  `pyproject.toml` is the one list of dependencies (`requirements.txt`, which nothing used, is gone); no more
  `class X(object)`

### dman776 3.2.0 (2026-11-03)

- **Settings follow their own rules** (inside the code; the web UI and the API work as before):
  - What each setting accepts (the LED pins and color orders, the lightning colors, the TFR distance, the traffic
    interval, quiet hours times, the update channel and branch) is part of the settings themselves (`settings.py`),
    with the same error messages
  - A hand-edited `config.json` value a setting doesn't accept is logged and replaced by its default when the map
    starts, as quiet hours times already were (e.g. `led.pin` 7 becomes 18)
  - Every change to the settings or the airports is announced, and the map follows it from one list in `app.py`
    (the LEDs, the OLED, auto-rotate and quiet hours timers, the update check, a new airport's name and METAR).
    Saving a value it already had no longer redoes those; one of them failing is logged and no longer fails the
    page
- **Visualizers have ids** (`wind_direction`), which `config.json` saves instead of a number (`visualizer.active`)
  and names (`visualizer.auto_rotate.skip`), so adding a visualizer anywhere in the list or rewording a name no longer
  moves anyone's settings. An older `config.json` is converted once when the map starts, keeping the same visualizers
  (`visualizer.numbering` is no longer needed)
  - `/visualizer/<id>` and `/config/edit/visualizer.active/<id>`; numbers still work, so Home Assistant and scripts
    that use them keep working
  - `/api/status` and `/api/live` add each visualizer's `id`; `visualizer.active` in `/api/status`'s `config` is the
    id
  - Inside the code: each visualizer declares itself as one `Visualizer` (id, name, description, legend, look or
    strip look, barbs, areas), checked when the map starts; `exclusive` comes from having a strip look
- **The log** (`metarmap.log`):
  - Problems are logged as `WARNING` or `ERROR` (everything was `INFO`), so `grep -E "WARNING|ERROR" metarmap.log`
    finds them
  - A line says where it was logged as `metarmap.metar.fetch:379`, the standard way (the class name is gone), in
    local time
  - Tracebacks are on lines of their own, as Python prints them, instead of one long line with `\n` in it
  - The journal (`journalctl -u metarmap`) gets warnings, errors and crashes only, in the same format, instead of a
    second copy of the whole log
  - Inside the code: every module logs with Python's `logging` (`metarmap/logs.py` sets it up when the map starts);
    `lib/safe_logging.py` and `lib/logger.py` are gone. Running the tests no longer writes to `metarmap.log`

### dman776 3.1.5 (2026-11-03)

- **Current brightness schedule highlight** (Home): highlight the active sun-brightness period rather than the next
  event; while quiet hours are active, highlight the Quiet hours row instead. From Travis Cole (traviscole)
- Remote: the visualizer's name is larger, to read across the room (it grows with the screen)
- **Remote: controls in a footer** (Visualizer tab, under the legend, which still scrolls): an auto-rotate switch with a
  small clock counting down to the next visualizer, LED brightness and the OLED switch. The Config tab is gone. The
  auto-rotate switch is saved (`visualizer.auto_rotate.enabled`), with no login, through the new
  `/visualizer/auto_rotate/on` and `/off`; `/api/live` has `visualizer.autoRotate` for the countdown
- Remote: spacing that works on an older iPad's Safari (before 14.1)

### dman776 3.1.4 (2026-11-02)

- **Estimated flight category breathing** (Config > Visualizers, `visualizer.estimated_category_breathing`,
  on by default): off shows an estimated flight category in a steady color instead of breathing. The estimate and
  its color are unchanged, the OLED still marks it (`VFR*`), and the Map page's popup says *No category*; the
  legend follows the setting. From Travis Cole (traviscole)

- **Quiet hours** (Config > Physical display, `led.quiet_hours`, off by default): override physical LED
  brightness to 0% between local start/end times, including overnight intervals, then return to the sun schedule.
  The Home page displays one quiet-hours row and mutes only sun events within that interval; the original next-event
  highlight remains unchanged. Invalid hand-edited time values are logged and quiet hours are disabled at startup.
  From Travis Cole (traviscole)

### dman776 3.1.3 (2026-11-01)

- Faster LEDs on a long strip: the animations draw into the strip first and the renderer sends it once per frame.
  Each LED's animation used to send the whole strip itself, so a 252-LED map made 252 transfers a frame and the LEDs
  updated one after the other. Found and fixed by Travis Cole (traviscole), who tested it on a Raspberry Pi Zero W
  with 252 LEDs
- **Missing data blink** (Config > Visualizers, `visualizer.missing_data_blink`, on by default): off leaves an airport
  dark instead of blinking slow red when its report lacks what the visualizer shows, such as no flight category,
  visibility or sky condition. It applies in every visualizer, on the LEDs, the Map page and the legends (which say
  *Off*); lightning still flashes over a dark airport. Idea from Travis Cole (traviscole)
- **Lightning color** (Config > Visualizers, `lightning.color`): the lightning flashes can be yellow (the default) or
  white, on the LEDs, the Map page and the legends. Precipitation's thunderstorm with no precipitation stays yellow,
  since its snow is white. Idea from Travis Cole (traviscole)

### dman776 3.1.2 (2026-11-01)

- `python -m metarmap --port 8080` runs the web server on another port for that run, without editing `config.json`
  (which keeps its port): for trying the map on a computer, where port 80 needs `sudo`. `--version` prints the
  version, and `--help` lists both
- The LED colors live in the code now, not in `config.json`: its `color` section is gone, and an older file's is
  dropped when the map starts. Only Flight Category, Precipitation and the lightning flash used it (every other
  visualizer already had its colors in code), and the web UI couldn't change it. The colors are the same as before;
  a color changed by hand in `config.json` goes back to the default

### dman776 3.1.1 (2026-11-01)

- Advisories visualizer (G-AIRMETs and SIGMETs), after Dewpoint Spread: each airport in the color of the advisory it's
  inside, below 18,000 ft. G-AIRMETs in steady colors: IFR orange, mountain obscuration magenta, turbulence yellow,
  low-level wind shear red, strong surface wind blue, icing cyan; two at once alternate (the more important first),
  none is dim white. A SIGMET takes over, with a fast bright-and-dim blink in its hazard's color: thunderstorms
  (including the US convective SIGMETs) and tropical cyclones red, severe icing cyan, severe turbulence and mountain
  wave yellow, volcanic ash, dust and sand storms orange. The legend names each G-AIRMET's group: Sierra (IFR,
  mountain obscuration), Tango (turbulence, wind) or Zulu (icing). G-AIRMETs replaced text AIRMETs over the contiguous
  US in January 2025; the map fetches them and the SIGMETs from aviationweather.gov with the METARs (every 10
  minutes): the G-AIRMET snapshot nearest the current time, and the SIGMETs valid now. On the Map page, the areas are
  drawn in their hazard's color while Advisories is showing, SIGMETs with a heavier dashed outline; click one for its
  altitudes, cause, movement and times, and a SIGMET's text. New `GET /api/advisories`; `visualizer.areas` in
  `/api/live`
- TFR visualizer, after Advisories: each airport in the color of the TFR (temporary flight restriction) it's in or
  near, by type: VIP red, hazards (wildfires, disasters, launches) orange, security magenta, special blue, air shows
  and sports yellow, drone restrictions over public gatherings cyan. Solid inside a TFR, dim within the new **TFR
  nearby distance** (Config > Visualizers, `tfr.nearby_nm`, 10 NM by default, 0 for inside only), breathing for one
  that starts within 24 hours; none is dim white. Only TFRs with a floor below 18,000 ft count. The map fetches the
  FAA's TFR list from tfr.faa.gov with the METARs (every 10 minutes, in the background), and each new TFR's detail
  once, for its areas' outlines, altitudes and times. On the Map page, the TFRs are drawn in their type's color while
  TFR is showing (upcoming ones dashed); click one for its NOTAM, altitudes and times, with a link to its page on
  tfr.faa.gov. New `GET /api/tfrs`; `visualizer.areas` in `/api/live` is now which areas the Map page draws
  (`advisories` or `tfrs`), or `null`
- Rainbow and Chase move up by two (now 13 and 14). A `config.json` from before (`visualizer.numbering` 2 or 3) keeps
  showing the same visualizer; scripts that call `/visualizer/<n>` need the new numbers. Home Assistant picks
  visualizers by name, so it's unaffected

### dman776 3.1.0 (2026-10-31)

- Live traffic on the Map page, from [adsb.fi](https://adsb.fi/): tick **Live traffic** (under the background
  switcher; remembered in that browser) to show the aircraft around your airports, each pointing along its track and
  gliding between updates. Click one for its details (type, operator, registration, altitude and climb, speed,
  track, squawk, with a link to globe.adsb.fi): the map follows it and draws its trail until the popup closes or the
  map is dragged. Emergency squawks are red
- Each aircraft's icon shows its class, from the category it broadcasts and its type: light aircraft (a C172) are a
  small straight-wing plane, then bigger jets for small, large and heavy (twin engines) and the biggest (A380, 747:
  four engines), plus helicopters, gliders, balloons, drones and airport vehicles, each class in its own color
  (light blue, small lime, large white, heavy pink, super purple, helicopters yellow; red only for emergencies). The
  live traffic note has a key to the classes on the map, and the popup names the class. The followed aircraft keeps
  its color in an amber glow. `kind` and `category` in `/api/traffic`
- Config > Virtual map > Live traffic: **Update every** (2 to 60 s, 5 by default; adsb.fi allows one request a
  second) and **Ground traffic** (off by default). The map only asks adsb.fi while a page shows live traffic, and
  every open page shares one fetch. New `GET /api/traffic` (see API.md); `geo.map.traffic_seconds` and
  `geo.map.traffic_ground` settings
- Wind barbs on the Map page while Wind, Wind Gusts or Wind Direction runs: each airport's staff points where the
  wind blows from, with a pennant for 50 kt, a full feather for 10 and a half for 5 (sustained speed, rounded to
  5 kt; gusts stay in the popup). White with a dark edge, so they read on every background. Calm, variable (`VRB`)
  and no direction have none. An airport whose barb points east has its code on the left of the dot instead.
  `wind` (`{"dir", "kt"}`) in `/api/live`'s `leds`, `null` otherwise
- Precipitation legend: removed "Moderate (rain)", which repeated "Rain" (both solid blue). Moderate is solid, as
  each kind's own entry shows; the legend still lists Light (breathing), Heavy (fast blink) and In the vicinity (dim)

### dman776 3.0.3 (2026-10-30)

- Config > LED pixels: Data pin (GPIO 18, 12, 13, 21 or 10) and Color order (GRB or RGB), both after a restart.
  Before, they could only be changed in `config.json`
- The Config page has tabs: Physical display (LED pixels and the OLED screen), Visualizers, Airports, Virtual map
  (the Map page's settings) and System (software updates, the web login and Wi-Fi). The address keeps the tab
  (`/config#system`) and the last one is remembered; the System tab has a dot when an update is available
- After Restart, the web page waits 10 s (was 5) before it starts checking whether the map is back

### dman776 3.0.2 (2026-10-29)

- Wind Direction visualizer, after Wind Gusts: each airport in the color of the direction its wind blows from, in
  eight 45° sectors (red from the north, then orange, yellow, green, cyan, blue, purple and magenta clockwise).
  Calm is dim white and variable (`VRB`) breathes white
- The visualizers from Pressure on move up by one number (Rainbow is now 11, Chase 12). A `config.json` from before
  (no `visualizer.numbering`) keeps showing the same visualizer; scripts that call `/visualizer/<n>` need the new
  numbers. Home Assistant picks visualizers by name, so it's unaffected

### dman776 3.0.1 (2026-10-27)

- Remote page (`/remote`): a kiosk remote control for the map, laid out for an iPad, with Visualizer, Map, Locator
  and Config tabs. On the Map tab the radar ("Weather") background refreshes every few minutes
- Lightning: one double flicker (every 2 s) over every weather visualizer, for an airport reporting `LTG` or any
  thunderstorm (`TS`, including `VCTS`). It always honors `lightning.animation`: with it off, Precipitation shows the
  storm's precipitation and the other visualizers a steady yellow (dim for `VCTS`)
- `dev_mode` (top level in `config.json`, edited by hand only, off by default) for testing on a real map:
  - Config > Software > *Update to* gains **Branch**, with a list of GitHub's branches (refreshed by each check), to
    install a pushed branch. With `dev_mode` off, a saved `branch` channel acts as Releases
  - Update and Install restart the map when the new code is in
  - **Mock METARs**: each Airports row has a *Mock METAR* field that replaces the airport's real report on the LEDs,
    OLED, web pages and API, until cleared. It can't be set by URL. Airports with one say `mock` on the Home, METARs
    and Airports pages and the Map popup, and have `"mock": true` in the API. Changing the airport's code removes it
- Config > Software moved to the top of Config's right-hand column
- Every log message now starts with the module, class and function that logged it, and the line number

### dman776 3.0.0 (2026-10-26)

- Virtual airports: airports with no LED, after the strip's (`led.virtual_count`, set on Config > Airports below the
  number of LEDs). They're fetched and shown like the others on the Map page, in a dashed circle, and in
  `/api/status` for Home Assistant. On the OLED (if switched on) and its copy on the Map page, a virtual airport's
  code is in a dashed box, and so is its code on the map. Their effects always run. Rainbow covers them too, while
  Chase (a wiring check) leaves them dark. Locate pulses them on the Map page only. The LEDs and the virtual airports
  together are at most 1000 airports, since each one is part of every METAR fetch. Changing the number of LEDs keeps
  the virtual airports after them. In an older `config.json`, airports past `led.count` (already on the Map page
  only) become virtual airports. `/api/status` airports and `/api/live` LEDs have a new `virtual` field
- The pages' script and style links (`?v=`) change whenever a file in `static/` does, not only with the version.
  Between releases (an update on the `latest` channel) browsers kept running a cached `app.js` with the new pages,
  so the new Virtual airports number did nothing until a hard refresh

### dman776 2.9.3 (2026-10-26)

- `install.sh` installs the newest release (a tag such as `v2.9.2`) instead of the newest commit of the branch that
  was cloned, then carries on with that release's own installer. A folder that's already on a release (picked over
  SSH or on the web UI), has changes to the code, or has `update.channel` set to `latest` is left as it is, and
  `./install.sh --latest` keeps the newest commit, for testing. If GitHub can't be reached or has no releases yet, it
  installs what's there and says so
- The header shows when the map isn't running a release: the dot by the version turns amber, the version reads
  `v2.9.2 +3 · 5c3e5a5` (commits after the last release, and the commit; `*` for code changed on the map), and an
  amber pill ("Unreleased: 3 commits after v2.9.2") links to the commit on GitHub. It also catches a version bump
  that hasn't been tagged ("Not tagged: v2.9.3") and pre-releases. The footer, Config > Software (with a link to the
  commit) and `build` in `/api/status` say the same. It's read when the map starts, so it's what's running, not what
  an update has put on disk before the restart

### dman776 2.9.2 (2026-10-26)

- Flight Category: a station that doesn't report a flight category, but reports its visibility or sky condition, gets
  an estimate from them (FAA limits; the worse of ceiling and visibility decides). Its LED breathes slowly in that
  category's color instead of shining steadily, with an "Estimated" entry in the legend. With only one of the two
  reported, the real category could be worse than shown, never better. Checked against live reports: the estimate
  matched the reported category for all 249 stations that report both. A station that reports neither still
  blinks red
- OLED: an estimated flight category has a `*` after it (`VFR*`), on the screen and its copy on the Map page. The
  category moved 4 px left to make room for `MVFR*`; the widest airport code (`KWWW`) still clears it

### dman776 2.9.1 (2026-10-26)

- README credits: the project started from prueker/METARMap, with portions by @lostlocalhost and John Marzulli, and
  has since been rewritten from scratch (it's no longer a GitHub fork). Removed the "free for personal use" header
  from `app.py`, which contradicted the MIT `LICENSE`
- **Dim while updating** fades instead of cutting: about 0.6 s down to half brightness, and 0.6 s back up after the
  download. At night levels (around 1%) it takes fewer, larger steps, because the Pi's LED library ignores
  brightness changes under 0.001; that way the brightness always comes back exactly where it was
- Config > LED pixels: the brightness levels and the test pattern no longer need a restart. A changed level applies
  right away if it's the one in use now (daytime, dawn/dusk or night), and the others at their time of day; turning
  on **Test pattern on startup** runs it once now. No setting needs a restart any more

### dman776 2.9.0 (2026-10-26)

- Updates install releases (git tags like `v2.9.0`) instead of the newest commit, and never go back to an older
  version. The map asks GitHub for a new release when it starts and every 6 hours; when there is one, every page
  shows **Update available** at the top, and the Home page's button reads **Update to v2.9.0**. After installing,
  the note says to restart
- Config > Software: **Check now**, the update channel (**Releases**, or **Latest commit** for a map you test
  unreleased changes on), and **Install a release** to install any release, older ones too (it asks before going
  back). `update.channel` setting; `POST /update/start` takes `{"version": "v2.7.0"}`; new `GET /update/check`;
  `update` in `/api/status`
- A map that installed a release isn't on a branch any more, so `git pull` over SSH needs `git checkout master`
  first. Maps on 2.8.4 and earlier still have the old Update button: their next update pulls the newest commit
  (including this change), and the one after that uses releases
- Release routine: bump the version, commit, `git tag -a vX.Y.Z`, push the commit and the tag

### dman776 2.8.4 (2026-10-25)

- Map page fullscreen: previous/next visualizer buttons, with the visualizer's name, under the background switcher
  (the page's own buttons are out of sight in fullscreen). They only show in fullscreen
- Removed the `tools/` folder (the old LED test, a Wi-Fi access point experiment and some scratch scripts). The
  README's LED troubleshooting step and the installer's closing message now point to the Chase visualizer and the
  "Test pattern on startup" setting instead of `tools/test1.py`

### dman776 2.8.3 (2026-10-25)

- Wind Gusts now shows how much stronger the gusts are than the wind (the gust spread) instead of repeating Wind's
  colors with a flash: dim white with no gusts, then blue (1-9 kt above the wind), yellow (10-14), orange (15-19)
  and red (20 or more). Wind shows how strong the wind is; this shows how much it swings, in steady colors. Its
  name and number are unchanged
- Fixed: the map used a whole CPU core (100%) all the time. The LED loop asked the animations "is it time yet?"
  thousands of times a second; it now rests 10 ms between checks (the fastest effect changes every 100 ms), so
  an idle map uses under 1%. The LEDs look the same, and the tests run faster too
- Rainbow and Chase are always at the end of the visualizer list. Ceiling and Dewpoint Spread are now 8 and 9,
  Rainbow 10 and Chase 11. A saved default visualizer (`visualizer.active`) of 8 or 9 now means Ceiling or
  Dewpoint Spread instead of Rainbow or Chase; set it again on the Config page if it was one of those. Home
  Assistant picks visualizers by name, so it isn't affected

### dman776 2.8.0 (2026-10-25)

- New visualizer, Ceiling: the lowest broken or overcast layer (or the vertical visibility when the sky is
  obscured), at the flight category limits: white above 3,000 ft, yellow 1,000-3,000, orange 500-999, red below
  500, and dim white with no ceiling. Flight Category shows the worse of ceiling and visibility; this shows the
  ceiling on its own
- New visualizer, Dewpoint Spread (fog risk): red at 1°C or less, orange at 2°C, yellow at 3-4°C, white when it's
  drier
- Both are added at the end of the list (numbers 10 and 11), so the numbers of the others, and a saved default
  visualizer, don't change

### dman776 2.7.0 (2026-10-25)

- Precipitation is in auto-rotate now, and the OLED's locate pulse works while it's shown (it was marked as using
  the whole strip, like Rainbow and Chase, though it lights each airport on its own)
- Config > Visualizer: untick visualizers to leave them out of auto-rotate (`visualizer.auto_rotate.skip`, a list
  of names). Applies right away; the previous/next buttons still go to every visualizer. If nothing is left to
  rotate to, the visualizer stays where it is
- The LEDs dim to half their brightness while new METARs download (at least a second), as a sign of an update.
  Turn it off with **Config > LED pixels > Dim while updating** (`led.dim_on_refresh`)
- Auto-rotate (on/off and the delay) takes effect right away, without a restart
- Restart waits 5 seconds (was 15) before checking whether the map is back
- Map page: a fullscreen button (on a phone without fullscreen, the map fills the window; Esc or the button
  closes it)
- Map page: the visualizer name and legend follow the visualizer when it changes, including auto-rotate and Home
  Assistant, and the previous/next buttons no longer reload the page, so the zoom and position stay
- Map page: the legend starts closed, and the browser remembers whether you opened it
- Map popup: a new Summary tab (the first one) with the weather in plain English: what the flight category
  means, the weather, wind, ceiling, density altitude, and fog and icing warnings. Also `summary` in
  `/api/metar/<code>`
- Without an LED strip, a new number of LEDs takes effect right away, without a restart
- New data, a new visualizer or new airports show on the LEDs right away, instead of after the current animation
  finishes
- Airports page: airports with an empty name get their name filled in from aviationweather.gov (e.g. "Houston/
  Hobby Arpt"), and changing an airport's code changes its name to the new airport's. Names you type are kept
- METARs come from aviationweather.gov's JSON API instead of XML: about half the download, and one fewer
  package (`xmltodict` is no longer needed). The map shows exactly the same data; each airport's data also has
  its `name` now (e.g. "Houston/Hobby Arpt, TX, US")
- The OLED screen turns on and off right away from Config (or Home Assistant's switch, or
  `/config/edit/display_screen.enabled/...`), without a restart
- Home page: an OLED display switch under LED brightness turns the screen, and its copy on the Map page, on or
  off. Like the brightness it isn't saved; the screen is back on when the map restarts. Also `/display/on` and
  `/display/off`, and `display` in `/api/status`
- Fixed: turning off an airport's OLED switch on the Airports page gave "400 Bad Request"
- API.md no longer says config edits run the value as Python code (they haven't since 2.2.4)

### dman776 2.6.1 (2026-10-25)

- Fewer greens: only Flight Category's VFR is green now. Wind (and Wind Gusts) 1-9 kt is blue, Density Altitude under
  1,000 ft above the field is cyan, Temperature 65-79°F is cyan, and Visibility is white over 5 miles, then yellow
  (3-5), orange (1-3) and red (under 1)

### dman776 2.6.0 (2026-10-25)

The LEDs now follow one set of rules in every visualizer (see the legends):

- An airport with no report is off; a report without the value a visualizer shows is a slow red blink
- Light weather (`-`) breathes without going dark, moderate is solid, heavy (`+`) blinks between bright and dim,
  and "in the vicinity" (`VC`) is dim, whatever the weather
- Precipitation: the color is what it is (rain blue, drizzle dim blue, snow white, freezing rain and drizzle, ice
  pellets and hail cyan, thunderstorms yellow, squalls, funnel clouds and similar magenta, unknown precipitation
  orange, fog, smoke, haze and mist as before). The most significant weather wins, two kinds at once (e.g. `-RASN`)
  alternate, and a thunderstorm with rain or snow alternates their color with yellow. Fixes heavy rain showing solid,
  freezing rain looking like rain, and ice pellets, hail, squalls and showers nearby blinking red as "unknown". New
  color settings: `color.weather.snow`, `ice`, `hazard` and `unknown`; `color.weather.drizzle` is no longer used
- Wind, Temperature, Pressure and Density Altitude use a few solid bands instead of blended colors. Wind: calm dim
  white, 1-9 kt green, 10-14 yellow, 15-24 orange, 25+ red. Temperature has its own band below freezing. Density
  Altitude shows how far the density altitude is above the field (under 1,000 ft green ... 3,000 ft or more red)
- Wind Gusts: the wind's color, alternating with the gusts' color when it's gusting
- Visibility uses the flight category limits and colors (over 5 miles VFR ... under 1 mile LIFR)
- The legends are built from the same tables as the colors, so they always match. (Before: Wind said calm was off
  but showed dark gray, and Wind Gusts described the wrong color)
- A density altitude for a sea-level airport or at 0°C is no longer treated as missing

### dman776 2.5.0 (2026-10-25)

- Config > Access: change the web UI login and the Pi's Wi-Fi network from the web UI. On a Raspberry Pi (only), a
  new web UI password also becomes the Linux password of the Pi's login user (e.g. `pi`); if that can't be set,
  nothing changes. A Wi-Fi change keeps the old network, so the Pi goes back to it if it can't join the new one
- New `POST /config/login` and `POST /config/wifi` (see API.md); passwords go in the request body, never a URL

### dman776 2.4.3 (2026-10-25)

- Code: the visualizers are modules of plain functions instead of classes; METAR parsing is plain functions
  (`process()`, `parse_report()`) separate from fetching; attributes like `self.__data__` are now `self._data`.
  The LEDs, pages and API are unchanged

### dman776 2.4.2 (2026-10-25)

- Map page: an airport's popup has Raw and Decoded tabs. Decoded shows the report in plain English (wind, visibility,
  weather, clouds with the ceiling marked, temperature, dewpoint, altimeter, lightning) and how long ago it was made.
  The popup remembers the tab you used last
- New `GET /api/metar/<code>`: an airport's METAR, raw and decoded (see API.md)
- Visibility reported as a fraction (`1/2`, `1 1/2`) no longer stops an airport's METAR from being read
- Map page popups open below the zoom and background buttons instead of under them
- Airports page: the heading says how many LEDs have an airport and how many don't (it said "one airport each")
- Map page: airports that aren't reporting are shown as empty, uncolored rings with their code, instead of being left off
  the map. Their positions come from aviationweather.gov's station information, looked up once per airport; a
  failed lookup is retried every minute, like a failed METAR fetch
- A failed METAR fetch (e.g. aviationweather.gov answering 502 Bad Gateway) is retried every minute until it
  works, instead of leaving the map without data until the next fetch 10 minutes later
- `install.sh` no longer says the web UI password can be changed on the Config page (it can't yet)

### dman776 2.4.1 (2026-10-25)

- New `install.sh` sets up a Pi in one step: system packages, I2C, a Python environment (`.venv`) with the map's
  packages, the web UI login and city, and the service. It works on Raspberry Pi OS Bullseye and Bookworm (which no
  longer allows `sudo pip3 install`), and is safe to run again
- Rewrote the README: features, parts and wiring, installing with `install.sh`, setting up airports, settings,
  updating and troubleshooting
- New installs serve the web UI on port 80 (http://metarmap.local/) instead of 8080; existing maps keep their setting

### dman776 2.4.0 (2026-10-25)

- Airports now live in `config.json` as a list, one entry per LED (`code`, `name`, `display`). On its first start the
  map moves them there from `airports.json`, which it keeps as a backup. `NULL...` placeholders become LEDs with no
  airport
- Airports page: set the number of LEDs, move airports up and down, edit names, and clear an LED; changes show on
  the LEDs right away, and a new airport's METAR is fetched straight away
- The same airport can be on more than one LED
- New API routes for airports by LED (see API.md); the older by-code routes still work
- `/api/status`: an airport's `text` is its name, or `""` (older `airports.json` files had numbers there)
- Fixed an error when the OLED loop was restarted before it had started (e.g. an airport edit right after startup)
- Restart waits 15 seconds (was 30) before checking whether the map is back
- The web server answers requests in parallel, so a slow METAR fetch (`/fetch`) no longer holds up the Map page,
  Home Assistant or loading pages
- `config.json` is saved safely: changes from parallel requests take turns, and the file is written in full before
  it replaces the old one, so a power cut while saving can't leave it half-written
- If the web server can't start (e.g. its port is in use), the LEDs and OLED keep running and the error is logged

### dman776 2.3.1 (2026-10-25)

- Restructured the web UI and API into `metarmap/web/`: `create_app()` replaces the `WebServer` class, the routes are
  split into pages, API and control, and each page's data is prepared in Python instead of in its template
- Added tests for the API's fields, the control routes and the background update
- The pages, API and URLs are unchanged

### dman776 2.3.0 (2026-10-24)

- The code is now a Python package, `metarmap`, in `src/metarmap/`; run the map with `python3 -m metarmap`
  (`controller.py` still works, so maps with the old service file keep starting after an update)
- `metarmap.service` runs `python3 -m metarmap` as root directly instead of through `sudo`. At startup the map
  switches an installed service file that still runs `controller.py` to the new one (only if it's one of the
  service files this project shipped; the old one is kept as `metarmap.service.controller-py.bak`). The new service
  is used from the next reboot or `sudo systemctl restart metarmap`
- `metarmap/app.py` builds the map in one place instead of using globals; the settings object no longer carries the
  renderer, OLED loop or sun times around
- Restart (from the web UI or after an update) starts `python3 -m metarmap`
- The web UI and API are unchanged

### dman776 2.2.6 (2026-10-24)

- Map page: the "What the LEDs mean" legend is now on the map (bottom left), collapsible, and starts collapsed on phones

### dman776 2.2.5 (2026-10-24)

- Fixed stale METARs: the map now asks for each station's latest report (asking for 5 hours of reports could hit the
  API's 400-report limit and drop the newest ones); a latest report older than 5 hours counts as not reporting
- Update shows a progress bar instead of git's output, and only shows details if it fails
- Restart closes any open popup, waits 30 seconds, then reloads the page once the map is back
- Update runs git as the owner of the map's folder (e.g. `pi`) instead of root, and gives back files earlier updates
  left owned by root, so file permissions stay consistent
- Fixed a startup crash on the Pi caused by a conflicting `GPIO.setmode()` call
- Crashes are now written to metarmap.log as well as the system journal
- Removed "Raw" from the menu (the `/raw` page is still there)
- The map runs without a Raspberry Pi: with no LED strip or OLED screen it uses in-memory stand-ins, and the web UI
  works as usual (see Development in the README)
- Restructured the LED renderer and OLED loop behind small interfaces, with tests; the LEDs and OLED show exactly
  what they did before

### dman776 2.2.4 (2026-10-24)

- Restructured the visualizers so each one only decides how an airport's LED looks; the LEDs show exactly what they did before
- `config.json` now has a schema: missing settings get defaults, and Config edits are checked against each setting's type
- Config edits with an unknown setting or a bad value now return a clear error (HTTP 400) instead of failing or adding a stray key
- Config edits no longer run the value as Python code
- Chase visualizer adapts to the number of LEDs (`led.count`)
- Added unit tests (pytest), linting (ruff) and GitHub Actions; development setup is in `pyproject.toml`
- Moved the LED test and other one-off scripts to `tools/` (the LED test is now `sudo python3 tools/test1.py`)

### dman776 2.2.3 (2026-10-24)

- Fixed the OLED display occasionally getting stuck and no longer rotating
  - METAR data is now replaced all at once, so the display never reads a half-updated set of airports
  - A malformed METAR only affects its own airport (and is logged) instead of stopping processing for the rest
  - The display loop recovers from errors, picks up airport edits safely, and shows "--" for values it can't format
  - A watchdog restarts the display if it stops changing for 60 seconds
  - LED updates from the display's locate pulse and the main loop no longer overlap
- Errors in background threads are now written to metarmap.log
- Fixed error handling for METAR fetches that could stop the whole map

### dman776 2.2.2 (2026-10-24)

- Home page shows the last METAR fetch time with how long ago it was, and flags it when it is over 20 minutes old

### dman776 2.2.1 (2026-10-24)

- New airplane logo in the web UI, plus a matching browser tab icon

### dman776 2.2 (2026-10-24)

- Map page is now a live mirror of the physical map: every LED's real color and effect (blinking, pulsing, lightning flashes, rainbow, chase), the white locate pulse, and a window showing the OLED screen
- Map page backgrounds: FAA chart (VFR Sectional, VFR Terminal Area or IFR Enroute Low), satellite, or live NEXRAD weather radar
- Map page works with any FAA sectional; choose your chart and starting view under Config → Map page (new `geo.map` settings)
- Added `GET /api/live` for the Map page; the OLED and renderer now report what they are showing
- Config edits accept plain text values (such as a chart name)

### dman776 2.1 (2026-10-24)

- Redesigned the web UI: dark theme, top navigation bar, and layouts that work on phones
- Home page shows flight category counts, the airports below VFR, and highlights the next scheduled brightness change
- Added a "What the LEDs mean" legend for every visualizer on the home page (also in `/api/status`)
- Visualizer descriptions are now plain text; each visualizer lists its legend in a new `legend` property
- METARs page: filter by flight category, search by ICAO code, and a Locate button on every row
- Config page: toggle switches, auto-rotate and schedule brightness settings, and a reminder when a change needs a restart
- Map page: darker map with markers colored by flight category
- Removed Bootstrap, jQuery and Font Awesome; the UI now uses its own stylesheet and script served from `/static`
- Copyright year in the footer updates automatically

### dman776 2.0 (2026-10-23)

- Added a JSON REST API (`GET /api/status`) for scripts and home automation, documented in API.md
- Used by the Home Assistant integration ([metarmap2_ha](https://github.com/dman776/metarmap2_ha))

### dman776 1.16 (2025-09-18)

- Updated to the new aviationweather.gov API (Sept 2025)
- Handle METARs that report a variable (VRB) wind direction

### dman776 1.15 (2024-07-01)

- Fixed startup check now that aviationweather.gov no longer answers pings
- Reload sun times every day so the home page stays accurate

### dman776 1.14 (2024-01-15)

- Added light freezing rain to the Precipitation visualizer
- Adjusted the order precipitation codes are checked in

### dman776 1.13 (2024-01-15)

- Precipitation visualizer now runs in exclusive mode
- Changed snow visuals

### dman776 1.12 (2024-01-15)

- Added light unknown precipitation to the Precipitation visualizer
- Light snow is now white

### dman776 1.11 (2024-01-15)

- Added light freezing drizzle to the Precipitation visualizer

### dman776 1.10 (2024-01-14)

- Added light snow and snow to the Precipitation visualizer

### dman776 1.9 (2023-11-12)

- Fixed the OLED display when wind speed is variable (VRB)

### dman776 1.8 (2023-10-22)

- Fixed broken aviationweather.gov API call
- Fixed visibility when it isn't reported

### dman776 1.7 (2023-05-08)

- Added the map's IP address to the home page
- Visualizer and brightness changes no longer need authentication

### dman776 1.6 (2023-03-21)

- Added auto-rotate of visualizers (`visualizer.auto_rotate` in config.json)
- Added the UP (unknown precipitation) code to the Precipitation visualizer
- Fixes for METARs that don't report temperature or dewpoint
- Fixed the Density Altitude and Flight Category visualizers; moved colors out of metar.py

### dman776 1.5 (2023-03-16)

- Added DensityAltitude visualizer (and others)
- Added config page for airports (including OLED display)
- Added authentication to webserver for config edits
- Added sunrise (etc) times to web server index page
- Added self-update and restart buttons
- Added online map of FlightCategory to web server

### dman776 1.0 (2023-02-01)

- Completely rewritten and multi-threaded
- Added webserver (Bottle) with templates
- Added multiple visualizers of data
- Added Renderer class for map display
- Added Display class for OLED display
- Added Metar class for metar data management
- Added Scheduler for various tasks
- Added Completely new configuration management
- Added Auto-restart capability
