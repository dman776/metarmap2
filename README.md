# MetarMap2

A Raspberry Pi turns a wall map into a live weather display: a pixel (an LED) at each airport shows its current conditions from
[aviationweather.gov](https://aviationweather.gov) (VFR green, MVFR blue, IFR red, LIFR purple, and more). An
optional small OLED screen cycles through the details for the airports you pick, and a web UI lets you control and
set up the Chart from your phone.

![The MetarMap2 map on a wall: an FAA sectional chart with a pixel at each airport](docs/images/physical_map.jpg)

**Jump to:** [What you need](#what-you-need) · [Try it without hardware](#try-it-on-your-computer) · [Install](#install) ·
[Plan a new chart](#plan-a-new-chart) · [Web API and Home Assistant](#web-api-home-assistant-and-metarmap2-copilot) ·
[Wiki](https://github.com/dman776/metarmap2/wiki)

- **No hardware to start**: run it on your own computer and watch the live map in your browser.
- **Plan the build**: the Chart Planner picks the airports, lays them out on your board and prints a wiring plan as a PDF.
- **Control it from any device on your network**: a web UI for your phone, a tablet Cockpit, an HTTP API and a Home Assistant integration.
- **More than flight categories**: wind, gusts, ceilings, AIRMETs and SIGMETs, TFRs, FAA delays, forecasts and lightning reports.

It comes in five pieces:

| | |
|---|---|
| **MetarMap2 Chart** | The map on the wall: a Raspberry Pi and a pixel (an LED) at each airport |
| **MetarMap2 Micro** | The optional small OLED screen, cycling through the airports you pick |
| **MetarMap2 Web** | The web UI, to watch, control and set up the Chart from a phone or computer |
| **MetarMap2 Cockpit** | A remote control for a tablet in kiosk mode, at `/cockpit` |
| **MetarMap2 Copilot** | An optional 2.8" touchscreen beside the Chart ([metarmap2_remote](https://github.com/dman776/metarmap2_remote)) |

Written from the ground up (see [Credits](#credits)).

## Features

- **Visualizers**: show the flight category, wind, wind gusts, wind direction, temperature, pressure, precipitation,
  visibility, density altitude, ceiling, dewpoint spread (fog risk), AIRMETs and SIGMETs (the advisory over each
  airport: IFR, mountain obscuration, turbulence, wind shear, strong wind or icing, and SIGMETs such as
  thunderstorms blinking on top), TFRs (temporary flight restrictions in or near each airport, by type) or FAA Delays
  (the FAA's airport status, see below) on the pixels, plus Flight Category Forecast and Precipitation Forecast (each airport steps through now and the TAF's
  3, 6 and 12 hours ahead) and the Rainbow and Chase patterns.
  Switch between them on the web UI, or let the Chart rotate through them.
- **FAA Delays**: each airport in its worst status on the FAA's
  [NAS Status](https://nasstatus.faa.gov/) right now: **closed** magenta, a **ground stop** blinking red (bright and
  dim), a **delay** yellow under 30 minutes, orange for 30-59 minutes and red for an hour or more (a Ground Delay
  Program's average delay, or the middle of an arrival or departure delay's range), and **no delay** dim white. Only
  full closures count: a NOTAM that closes an airport only to some aircraft (`TO NON SKED`, `EXC` or `PPR`, such as
  the long-running closures of LAX, SAN and LAS to transient general aviation) is left out. The status is fetched every
  5 minutes. US airports only: the FAA's ids (SAN, HNL) are matched to your airports through the station lookup, so
  Hawaii, Alaska and the territories work once it has run; until then, and for airports outside the US, the pixel
  is dim white, as with no delay. Before the first status comes, every pixel slowly breathes dim white ("Waiting for
  the FAA status"; Advisories and TFR do the same until their first data). A failed first fetch is tried again every
  minute.
- **Lightning**: airports reporting lightning or a thunderstorm flicker yellow or white (a double flash every 2 s) in every weather visualizer (not in Advisories, TFR or FAA Delays, which aren't about the weather at the airport), unless you turn the animation off in Config. Lightning at, over or near the airport counts; distant lightning alone (more than 10 miles away, `LTG DSNT` in the METAR) doesn't flash, though the Decoded tab and the spoken weather still mention it.
- **Estimated flight categories**: a station that doesn't report its flight category, but does report its visibility
  or clouds, gets an estimate from them. Its pixel breathes slowly so you can tell, and the Micro shows it with a `*`
  (`VFR*`).
- **Dimming by time of day**: the pixels dim at sunset, go nearly dark at dusk, dim again at dawn and are back to full
  brightness at sunrise, using the sun times for your city.
- **MetarMap2 Micro**, the OLED screen (optional): wind, visibility, pressure, temperature, dewpoint and report time
  for each airport you choose, with that airport's pixel pulsing while it's shown.
  Or set it to show the active visualizer's name and icon; with auto-rotate on, a thin bar along the bottom shrinks to
  show the time left before the next visualizer.
- **MetarMap2 Web**, the web UI: current conditions, a METAR list, a live map that mirrors the Chart and the Micro, and
  settings.
  Click an airport on the map for its weather in plain English, its raw METAR, or the METAR decoded line by line,
  remarks included (exact temperature, hourly precipitation, peak wind, wind shifts...), and what the JSON feed leaves
  out (runway visual range, CAVOK, the trend, runway state, a special or corrected report...).
  The map can go fullscreen, and follows the visualizer as it changes. Tap or click the visualizer's name between the
  arrows (also in fullscreen, and always on the Cockpit's Map tab) to pick any visualizer from a grid of icons; the
  ones you've skipped from auto-rotate say "skipped". Tick **Live traffic** to see the aircraft
  in the map's view (pan and zoom to look at any city); click one for its details and the map follows it. Update and restart the Chart from the Home
  page. **MetarMap2 Cockpit**, at `/cockpit`, is a remote control for a tablet in kiosk mode.
- **API and Home Assistant**: everything in the web UI also works over HTTP (see [API.md](API.md)); the
  [metarmap2_ha](https://github.com/dman776/metarmap2_ha) integration adds the map to Home Assistant.
- **MetarMap2 Copilot** (optional): [metarmap2_remote](https://github.com/dman776/metarmap2_remote) is firmware for
  a small ESP32-S3 touch display that sits beside the Chart and works like the Cockpit, and can switch between Charts on
  the network.

## Screenshots

### The map page

The Map page mirrors the Chart, with a copy of the Micro, over an FAA chart, satellite imagery or live radar.

![The Map page's Wind visualizer over the FAA sectional chart, with the legend and the Micro's copy](docs/images/map_sectional.jpg)

Tap or click the visualizer's name to pick any visualizer from a grid of icons (the one in use is highlighted, the
ones you've skipped from auto-rotate say "skipped"):

![The Map page with the visualizer picker open: a grid of icon tiles, the active one highlighted and some marked skipped](docs/images/map_visualizer_picker.jpg)

The Wind Direction visualizer, with wind barbs, over the radar background:

![The Wind Direction visualizer over live radar: each airport in the color of the direction its wind blows from, with a barb](docs/images/map_wind_direction_with_barbs.jpg)

The two forecast visualizers step through now, +3h, +6h and +12h, all airports together, and the legend lights the step
being shown. The steps are buttons: click or tap **+3h**, **+6h** or **+12h** (on the Map page, Home or the Cockpit) to hold the
Chart on that time, shown in yellow with a note counting down to when it goes back to stepping by itself, or **Now** to let it
step again. Flight Category Forecast, here on +6h, shows each airport's flight category as its TAF forecasts it (a dim
white is an airport with no TAF, or one that doesn't reach that far):

![The Map page's Flight Category Forecast with +6h held: the legend's step bar lit yellow with its countdown note, and the Micro's copy saying FC +6h](docs/images/map_forecast_step.jpg)

Precipitation Forecast colors each airport by the weather its TAF forecasts (rain blue, snow white and so on), here on
+6h held (the step bar's button lit yellow, with its countdown note):

![The Map page's Precipitation Forecast with +6h held: the legend's step bar (Now, +3h, +6h, +12h) with +6h lit yellow](docs/images/map_precipitation_forecast.jpg)

Click an airport for its weather in plain English, the raw METAR, or the METAR decoded line by line, with its
remarks explained (lightning too: how often, what kind, how far and which way; those it can't read yet, like
thunderstorm locations, icing and local winds, stay as raw text), and the groups of
the report itself that the weather feed leaves out: whether it's a special or corrected report, the wind's variable
direction, runway visual range, the lowest visibility, cumulonimbus and towering cumulus (even when their height isn't
known), CAVOK, NSC and NCD,
recent weather, wind shear, runway state (snow, ice, braking) and the trend for the next two hours (NOSIG, BECMG,
TEMPO). With
[spoken weather](#spoken-weather) on, its **Listen** tab plays the airport's AWOS, and its ATIS where it publishes one
(with [Spoken ATIS](#spoken-atis) on). While it plays, the popup shows the raw METAR (AWOS), or the ATIS as the FAA
wrote it, the line being read lit:

![An airport's popup on the Map page, with its weather in plain English](docs/images/map_airport_popup.jpg)

The **Decoded** tab lists the report line by line, and grows with what the report says (here an IFR report with rain,
mist, a variable ceiling, the pressure tendency and the precipitation totals; the list scrolls inside the popup):

![An airport's popup on the Decoded tab: observed time, wind, visibility, weather, clouds, temperature, dewpoint, altimeter, station type, sea-level pressure, pressure tendency, variable ceiling and precipitation](docs/images/map_decoded_tab.jpg)

### Live traffic

Tick **Live traffic** to see the aircraft in the map's view from [adsb.fi](https://adsb.fi/), each icon sized and
colored by the class of aircraft (light, small, large, heavy, helicopter...). It follows the map: pan to New York and you
see New York's traffic. It shows the traffic up to about 500 NM from the center to a corner: past 250 NM (the most one
adsb.fi request covers) the Chart asks for a few areas side by side, about a second apart, so the outer ones fill in over
a few seconds. Zoom out further and it asks you to zoom in: a whole country holds thousands of aircraft, too many for a
Pi Zero to fetch and draw.

![Live traffic on the Map page over radar, with a key to the aircraft classes](docs/images/map_live_traffic.jpg)

Click an aircraft for its details; the map follows it and draws its trail.

![An aircraft's popup: type, operator, registration, altitude, speed, track and squawk](docs/images/map_aircraft_popup.jpg)

### Home and METARs

The Home page has the Chart's status, the visualizer and its legend, brightness and the Micro switch, and the airports
that are below VFR. Pick a visualizer from the grid of square buttons (icon on top, name underneath), the same buttons as
on the Map page. The METARs page lists every airport's report.

![The Home page: airports by flight category, the active visualizer with its legend, brightness and the Micro switch](docs/images/page_home.png)

With Flight Category Forecast active, the legend gets a step bar (Now, +3h, +6h, +12h) that follows the step the pixels
are on:

![The Home page with Flight Category Forecast active: its legend with the step bar holding +6h](docs/images/page_home_forecast.png)

![The METARs page: every airport's flight category and raw report](docs/images/page_metars.png)

### Config

Settings save as you change them.

![Config, Physical display: the Chart pixels (data pin, color order, startup sequence, brightness, quiet hours) and the Micro](docs/images/config_physical_display.png)

![Config, Visualizers: the global settings (default visualizer, missing data blink, legend items in use, lightning and its color, transition between visualizers, auto-rotate), then Flight Category, Forecast (with Hold a picked step) and TFR](docs/images/config_visualizers.png)

![Config, Airports: the airport at each pixel, in the order the pixels are wired, with the Hidden pixel switch (pixels 3 and 7 are hidden)](docs/images/config_airports.png)

![Config, Web map: the Map page's background, chart and starting view, and the live traffic settings](docs/images/config_web_map.png)

A setting tagged **Restart** (the data pin and the color order, here) takes effect when the Chart restarts: after you
change one, a banner at the top offers **Restart now**.

![Config with the restart banner: "Some changes take effect after the map restarts" and a Restart now button, above the Physical display tab where Data pin and Color order are tagged Restart](docs/images/config_restart_banner.png)

Config, System: **Software** (**Update to**, **Check now**, **Install a release** and **Update**),
**Spoken weather** (the speech server, Pronunciation, Spoken ATIS and a Test button) and **Access** (the Chart's name on
the network, the web login and the Wi-Fi network):

![Config, System, Software: Update to, the running version with Check now, Install a release and Update](docs/images/config_system_software.png)

![Config, System, Spoken weather: Enable speech, the Kokoro speech server, voice, speed, time limit, Pronunciation, Spoken ATIS and Test](docs/images/config_system_spoken_weather.png)

![Config, System, Access: map name, announce on the network, the web UI login (user name, new password, confirm) and the Wi-Fi network](docs/images/config_system_access.png)

#### Plan a new chart

Building a new Chart? **Config > Airports > Plan a new chart** (`/config/planner`) lays the airports out on a board for
you. Choose the chart printed on the board, the airports (your current ones, a list you paste, or recommended ones from
the METAR stations on the chart: you choose a number of strings to fill, which starts at what your kept airports already
fill, a number of airports, or as many as fit; your own airports start ticked as "must keep", in alphabetical order, untick any you do not want; with Recommended, type more codes such as "KBOS KJFK" in the box under the ticks to keep airports that are not listed there; a malformed code is refused with an error, and one with no known position or outside the chart is left out and listed in the result), the board's
width and height in inches (only Houston's and the wall chart's heights are measured: check the height of any other sectional), and the pixel pitch (20 mm or more), spacing and move (up to 25 mm) and string length (10 or more). It draws a build map across the full width of the page (on a wide screen the cards under it sit in two columns). The map is the same kind of map as the Map page: drag, scroll, pinch or double-click to zoom. Every pixel is a numbered circle (tap it for its airport, string, position and how far it moved), the wire is green, amber or red, and the usable area of the chart is outlined; airport codes show beside the pixels from zoom 8 up, or always for a plan under 40 pixels. With 60 pixels or fewer you can Tab to the pixels and open one with the keyboard; a bigger plan skips them, so the keyboard is not trapped by a thousand stops. Pick a **Background** (None, Sectional, Satellite or Street) and its **Opacity** above the map: it starts on None, and the browser remembers your choice. The Sectional is the FAA's VFR Sectional chart (Satellite is Esri imagery, Street is OpenStreetMap), credited on the map; tiles load only for the part you are looking at. The FAA's tiles are scaled down below their own zoom range, but not below zoom 5: on the whole-US chart the map starts zoomed out, so the page says "Zoom in to see the sectional" beside the Background control until you do (it never changes your zoom). The map itself comes from Leaflet, loaded from unpkg.com like the Map page: on a Chart with no internet the page shows the Board view with a note, and the lists and the snippet still work. **Map | Board | Back** switches to the board's own drawing in millimetres, with its own Fit, - and + buttons. **Back** is the same board seen from behind, flipped left to right, for placing the pixels from the back once the holes are drilled in the front; the browser remembers the view. Under it are the wire to
cut, the join cables, what to buy and the power you need, and the airports in the new pixel order as a
`config.json` snippet to copy. Planning runs in the background and can be cancelled. A recommended plan first downloads the airports (minutes for a national chart, which we have not yet timed from start to end: it sends 3 requests at a time, within aviationweather.gov's limit of 100 a minute), and the bar shows where it is ("Downloading stations: tile 87 of 270", then "Downloading airport details"); the estimate of the tiles can grow as the download goes, but the bar never goes back, and airports saved in the last day are reused instead of downloaded again (the result's notes say so). The download is also kept in pieces in `planner-cache/` next to `config.json`: the stations of each 2.5 degree tile for a day (`tiles.json`) and each airport's details for 30 days (`details.json`), so after you move or resize the chart only the new tiles and airports are downloaded, and the bar starts with the saved tiles already done.
**Allow skipped pixels** (in step 5, Options and power) uses a spare pixel of the last string to bridge a gap instead of cutting the wire: the pixel is wired but hidden. The plan then draws it as a hollow dashed pin labelled "hidden" (a hollow circle on the Board view), the shopping list says "Hidden pixels: N", the Apply panel says how many hidden pixels it wires, and the `config.json` snippet has them as `"skip": true` rows. Applying writes them to **Config > Airports** as Hidden pixel rows. When it is off, the plan only tells you how many hidden pixels would remove the extensions left.

Planning alone never changes the Chart. When a plan has finished, **Apply to this Chart...** (above the lists, next to the snippet) puts it on the Chart that serves the page: it checks what would change and shows it in a panel on the page (airports moved, added, dropped ones that become virtual airports, virtual airports that get a pixel, the pixel count before and after), with a warning that the strip must be wired in the plan's order, the name of the backup it will make, and a tick box, "My strip is wired in this order", that must be ticked before **Apply** works. Apply makes the airport list exactly the plan: the plan's airports in plan order (an airport the Chart already had keeps its name, OLED flag and mock METAR, matched by code), then blank pixels for the spare ones on the last string, then the airports the plan dropped as virtual airports (Apply never deletes an airport). The pixel count (`led.count`) becomes the number of strings x the string length. Before it writes, Apply makes a timestamped backup of `config.json` (`config.json.before-plan-<time>`, UTC; the newest 5 are kept, and an older one is only removed once the write has worked) and then changes only the airports, the pixel count and the virtual airports. The backup is made private from the start and goes away again if the write fails, so an Undo is only ever offered for an apply that happened; a plan the Chart already has says "Nothing to apply" and makes no backup. A **Restart now** button appears when the strip has to restart to run the new pixel count (the same test as the banner on the Airports page). **Undo last apply** (it asks first) puts those three back from the newest backup, also after a reload or restart (it sits in its own card at the top of the page, whether or not a plan is on screen): other settings stay, but airport edits made since the apply (including virtual airports added) are lost. The snippet is for carrying a plan to another Chart.

**Download PDF.** The **Build map** card's **Download PDF** button (on once there is a plan, a loaded saved plan too) opens your browser's print dialog on a printable plan: choose **Save as PDF** there (on an iPhone or iPad, tap Share, then Save to Files). The file is suggested as "MetarMap plan - Houston - 2026-11-26". It holds the settings and counts, the board map on one page (wires differ by line style as well as colour, so it reads in grayscale), the same map as the Back view (flipped, X measured from the top-right corner), a table of every pixel in wired order for marking the board (a tick box, airport code and name, string, pixel in string, Status, where a cut or join falls, and X and Y from the board's top-left corner; hidden pixels are marked skipped), and the shopping, cut, join and power lists with the problems. Status is On target or Moved with the distance and direction; a moved pixel's row is shaded with a thick left rule and its Status is bold. No internet is needed for it.

![A page of the printed plan: the airports in wired order, with a tick box, Status, the join between strings and X and Y from the board's top-left corner; moved pixels are shaded](docs/images/planner_pdf_page.png)

**Saved plans.** The **Saved plans** card (above the form) keeps plans on the Chart, in `planner-saves/` next to `config.json`, so they survive a restart and an update. When a plan has finished, **Save this plan** (the first card in the result column, above Apply to this Chart) keeps it under a name you type (it starts as the chart and today's date, such as Houston 2026-11-25; a name that is already taken is refused, up to 50 plans, up to 60 characters). **Load** shows a saved plan at once, with its build map, lists and snippet, with no download and no new plan, and fills the form with the settings it was planned with, so you can change one and plan again with fresh airports; a note says which plan was loaded and when it was saved (it follows a rename of that plan). Save always saves the plan the page shows: if another browser tab has planned or loaded a plan since, the Chart refuses with a message and the page shows the current plan. A loaded plan goes through the same **Apply to this Chart...** as a new one (a preview, a backup and an Undo), checked against the Chart's airports as they are then. **Rename** and **Delete** (which asks first, on the page) change only the saved plan, never the Chart. Load is not offered while a plan is running.

![Saved plans: the card above the form with three saved plans, each with its chart, airports, strings, board size and date, and Load, Rename and Delete](docs/images/config_planner_saved.png)

![Plan a new chart: the form, step 2, Which airports, with Recommended chosen, a number of strings, Even coverage, Start fresh, the Must keep ticks and the More airports to keep box, then step 3, Board size](docs/images/config_planner.png)

![Apply this plan to this Chart: the Save this plan card above it, then the confirmation panel with what changes, the wiring warning, the backup name and the tick box before Apply](docs/images/config_planner_apply.png)

![The plan's build map, a Leaflet map like the Map page: each pixel numbered, the wire green where it fits and red where an extension is needed, a dashed join cable and the start; Background is None](docs/images/config_planner_map.png)

![The same plan with the Sectional background: drag, scroll or pinch to zoom](docs/images/config_planner_sectional.jpg)

### Cockpit

MetarMap2 Cockpit, at `/cockpit`, is a remote control for a tablet in kiosk mode, here on an iPad in landscape: pick a
visualizer, or, on the **Info** tab, press an airport to find its pixel (**Locate**), or, with spoken weather on, to hear
its **AWOS** (the bar shows the raw METAR while it plays) or **ATIS**. Press and hold a visualizer for about half a
second to leave it out of auto-rotate: its icon dims and a small **skip** badge shows, and a message says "skipped".
Hold it again to put it back ("back in rotation"). A plain tap still picks it, skipped or not. Rainbow and Chase are
always left out of auto-rotate, so they can't be skipped, and the last visualizer auto-rotate still shows can't be
skipped either. It's the same list as
Config > Visualizers > *Visualizers in auto-rotate*, kept on the Chart. During the Chart's quiet hours the Cockpit
dims itself to about 15% brightness; a touch wakes it (and presses nothing) for 30 seconds.

The Cockpit's **Map** tab has the visualizer name between arrows in the map itself; tap the name to pick any visualizer from a grid of icons, as on the Map page
(on the Cockpit it is a tap, on the Map page a tap or a click).

![The Cockpit's Visualizer tab](docs/images/cockpit_visualizer.png)

![The Cockpit's Map tab: the map with the background switcher, Live traffic, the visualizer name between arrows and the Micro's copy](docs/images/cockpit_map.jpg)

![The Cockpit's Info tab: a button for each airport with its flight category's dot, and the search box](docs/images/cockpit_info.png)

For a dedicated screen instead of a tablet, MetarMap2 Copilot
([metarmap2_remote](https://github.com/dman776/metarmap2_remote)) is a companion project: firmware for a 2.8" ESP32-S3
touchscreen (the LCDwiki ES3C28P) that sits beside the Chart, controls the visualizer and finds or reads out an airport,
and updates itself from GitHub releases.

## What you need

- A Raspberry Pi with Wi-Fi (a Zero W, 3, 4 or 5) and a microSD card
- A strip or string of WS2811/WS2812 ("NeoPixel") LEDs, one per airport, and a 5V power supply big enough for them
- A map, and a frame or board to mount it and the LEDs
- Optional, for the Micro: a 128x64 SSD1306 I2C OLED screen

Wiring:

- **LEDs**: data to GPIO 18 (pin 12), ground to a Pi ground, power from the 5V supply. GPIO 12, 13, 21 or 10 also
  work: pick it in Config > Physical display > Chart pixels. See Adafruit's
  [NeoPixels on Raspberry Pi](https://learn.adafruit.com/neopixels-on-raspberry-pi/raspberry-pi-wiring) guide.
- **Micro (the OLED screen)**: SDA to GPIO 2 (pin 3), SCL to GPIO 3 (pin 5), VCC to 3.3V, GND to ground.

The original project's write-ups cover the build in detail:
[making the map](https://slingtsi.rueker.com/making-a-led-powered-metar-map-for-your-wall/) and
[adding the display](https://slingtsi.rueker.com/adding-a-mini-display-to-show-metar-information-to-the-metar-map/).

## Try it on your computer

You don't need a Raspberry Pi, LEDs or an OLED screen to try MetarMap2. On your own computer it runs with in-memory
stand-ins for the LED strip and the screen, and the web UI works as it does on a Pi, with live METARs: the Map page
shows each airport's pixel, colors and effects included, over an FAA chart, and a copy of the Micro.

These steps are for macOS or Linux, with Python 3.9 or newer and git installed.

1. Download MetarMap2 and install what it needs:

   ```sh
   git clone https://github.com/dman776/metarmap2
   cd metarmap2
   python3 -m venv .venv
   .venv/bin/pip install -e .
   ```

2. Start it on port 8080 (the Chart's own port, 80, usually needs `sudo` on a computer):

   ```sh
   .venv/bin/python -m metarmap --port 8080
   ```

   `--port` is for that run only; `config.json` keeps its port, so you can copy the folder to a Pi as it is.

3. Open http://localhost:8080. The first METARs arrive within a few seconds. The Config pages ask for the login in
   `config.json` (`metar` / `map` to start).

It starts with the 50 example airports around Houston; change them on **Config > Airports**. Settings are saved in
the `config.json` of the folder you start it from, and the log is `metarmap.log` in the same folder (warnings and
errors also show in the terminal). Settings for the hardware, such as the pixels' data pin, are saved but have nothing to drive. Stop the Chart with Ctrl-C.

## Install

1. With [Raspberry Pi Imager](https://www.raspberrypi.com/software/), write **Raspberry Pi OS Lite** to the microSD
   card. In Imager's settings, set:
   - a hostname, such as `metarmap`
   - a user name and password
   - your Wi-Fi network
   - your time zone (the Chart dims at your local sunset and sunrise)
   - SSH turned on
2. Put the card in the Pi, power it up, and wait a minute or two for it to join your Wi-Fi.
3. Connect to it from your computer with `ssh pi@metarmap.local`, using your hostname and user name.
4. Install git, download MetarMap2 and run the installer:

   ```sh
   sudo apt update && sudo apt install -y git
   git clone https://github.com/dman776/metarmap2
   cd metarmap2
   ./install.sh
   ```

   The installer sets up everything the Chart needs and asks for:
   - a user name and password for the web UI's settings pages
   - your city, for the sunrise and sunset times (a larger city nearby works too)

   It installs the newest **release** (a tagged version), not the newest commit, which may be unfinished, then
   starts the Chart and prints its web address. Installing takes a few minutes, longer on a Pi Zero. Running
   `./install.sh` again is safe; it keeps your settings, and leaves a folder that's already on a release (one you
   picked yourself) where it is. To install the newest commit instead, for testing, use `./install.sh --latest`.
   It also turns the Pi's Wi-Fi power saving off, for good (see Troubleshooting), which keeps downloads from crawling.
5. Open the web address, go to **Config > Airports**, and set up your airports (next section).

## Setting up your airports

On **Config > Airports**:

1. Set **Number of pixels** to the number of LEDs on your strip, then restart the Chart when it asks. (Without a
   strip, the web map changes right away.)
2. Enter the ICAO code (such as `KDFW`) of the airport at each pixel, in the order the pixels are wired, starting
   from the one nearest the Pi. Leave a code empty for a pixel that isn't at an airport.
3. Turn on **Micro** for the airports you want on the screen. Each airport's name fills itself in; change it if
   you like (an emptied name fills in again).
4. Use the up and down arrows to move an airport to another pixel; the others shift along.
5. Switch on **Hidden pixel** for a pixel that is wired but should show nothing: it bridges a gap in a string so no
   wire has to be cut, and its number stays in the strip. The row goes quiet (a **hidden pixel** badge) and its code,
   name and Micro boxes are locked. A row that still has an airport cannot be hidden (remove the airport first), and a
   hidden row cannot take a code (switch Hidden pixel off first); the page shows the Chart's sentence under the row.
   Locate ignores hidden pixels; the startup sweep and the test pattern still light them. The spare pixels at the end of the last string are plain blank rows: leave Hidden pixel off. Rainbow and Chase
   leave hidden pixels dark.

Changes save right away. To check the wiring order:
- Choose the **Chase** visualizer on the Home page, which lights each pixel in turn.
- Or use the locate button next to an airport on the **METARs** page, which pulses that airport's pixel white once
  (the other pixels keep animating).

## Settings

**Config** has the rest of the settings:
- the default visualizer and auto-rotate, including which visualizers it shows
- whether an airport blinks red when its report lacks what the visualizer shows (**Missing data blink**, on by
  default), or stays dark
- whether an estimated flight category breathes or shows a steady color (**Estimated flight category breathing**, on
  by default)
- how long the two forecast visualizers show each step, and whether they count a TEMPO or PROB group of the TAF
  (**Forecast step time**, **Forecast counts TEMPO and PROB**, in the **Forecast** card of Config > Visualizers)
- how long a forecast step picked in the legend holds the Chart before it steps by itself again (**Hold a picked
  step**, 15 minutes by default, in the same card). While a step is held the pixels show that step steadily (a
  breathing light rain keeps breathing, lightning still flashes); an airport with no TAF shows the dim white, and one
  whose forecast is the same all day is unchanged. Auto-rotate waits while a step is held; picking another
  visualizer yourself lets go of it (picking the one already running changes nothing), and **Now** starts the steps over at Now; new METARs don't
- whether the legends list only what the pixels are showing now (**Only show legend items in use**, off by
  default)
- lightning: the animation on or off, its color (yellow or white), and whether the two forecast visualizers flash it (off by default)
  (**Lightning on forecasts**, in the **Forecast** card of Config > Visualizers, shown while the animation is on)
- the Micro (the OLED screen)
- the map page's chart
- the pixel brightness for day, dawn and dusk, and night
- optional **Quiet hours** with local start/end times (0% pixel brightness during the interval);
  Home shows one quiet-hours row and mutes sun events that fall within the window
- whether the pixels fade down while new METARs download (**Dim while updating**, on by default); they keep moving, and a forecast keeps its step

Most settings take effect right away. The data pin and the color order (tagged **Restart**) and the number of pixels
wait for a restart: a banner offers **Restart now**.

**Config > System > Access** changes:
- the web UI login. On a Raspberry Pi, the new password also becomes the password of the Pi's login user
  (e.g. `pi`), so you don't have two to remember. On any other machine only the web UI login changes.
- **Map name** and **Announce on the network**: what this Chart is called when it tells the network it is there (zeroconf),
  so a Copilot can list it. The name has no dots and is at most 40 characters; blank uses the computer's name. This
  needs the `zeroconf` Python package. A new install has it; an updated Chart doesn't, and Home shows an **Install
  network discovery** button (it runs `pip install --only-binary :all: zeroconf`, which takes a ready-made package so a Pi Zero doesn't compile
  one, and starts announcing, with no restart).
- the Wi-Fi network. The Pi switches a few seconds after you save, and keeps the old network: if it can't join
  the new one, it goes back. To reach the Chart afterwards, put your phone or computer on the new network too.

Everything is saved in `config.json` in the `metarmap2` folder. To edit that file by hand, stop the map first
(`./stop.sh`), then start it again (`./start.sh`).

## Updating

The Chart checks GitHub for a new release when it starts and every 6 hours. When there is one, every page shows
**Update available** at the top, and the Home page's button reads **Update to v2.9.0** (for example). Click it, then
use **Restart**. Your `config.json` is kept.

After an update, a page you left open (also the iPhone or iPad Home Screen app, which otherwise keeps showing the old
pages) reloads by itself when you come back to it, or within 5 minutes if you are looking at it. It checks the Chart's
version and commit, so a branch install (same version, new code) reloads it too. A page you are typing in waits.

**Config > System > Software** has more:
- The controls run top to bottom: **Update to**, the **Branch** (only in dev_mode, with Branch picked), the running
  version with **Check now**, **Install a release** and **Update**.
- **Check now** asks GitHub straight away. Changing **Update to** or the branch checks too (it never installs). While a
  check runs, the whole card is off, so a second change can't start before the first check is done. When it ends, the
  card, the header's update badge and the System tab's dot redraw in place.
- **Update to**: **Releases** (the default) installs only released versions, and never goes back to an older one.
  **Latest commit** installs the newest code on GitHub, released or not. Use it on a Chart you test changes on.
- **Install a release** installs any release, older ones too, whichever **Update to** says, to go back if a new one has a
  problem. It asks first before going back.
- **Update** installs what **Update to** says.

Or, over SSH, the newest release:

```sh
cd metarmap2
git fetch --tags
git checkout v2.9.0      # the release you want
./install.sh
```

Running `./install.sh` after an update also installs any new packages the Chart needs. On a Chart that has installed a
release, `git pull` says it isn't on a branch: `git checkout master` first (or pick **Latest commit** above).

## Spoken weather

The Chart can read an airport's METAR aloud, as an AWOS does: an **AWOS** button beside each airport on the METARs
page, in the **Listen** tab of an airport's popup on the Map page (and the Cockpit's Map tab), an **AWOS** mode
on the Cockpit's Info tab, and `http://metarmap.local/api/speak/KHOU.audio` for anything
else (`/api/speak/KHOU` shows the words). It's off until you turn it on. It's for fun, not for flight planning: listen
to the airport's own AWOS, ASOS or ATIS for that.

It reads the time, wind, visibility, weather, lightning, sky, temperature, altimeter and flight category, with the
digits as pilots say them ("tree", "niner"). When the METAR has them, it also reads the runway visual range after the
visibility ("Runway two eight R V R two thousand four hundred feet."), and after the altimeter the peak wind, a wind
shift and when rain or snow began and ended ("Peak wind two niner zero at tree five, at one four five zero Zulu.",
"Wind shift at zero five two zero Zulu, frontal passage.", "Rain began zero tree zero niner Zulu, ended zero tree two
seven Zulu."). The spoken ATIS reads the runway visual range the same way.

A speech server on another computer reads the reports; the Chart sends it the words and keeps the audio it gets back,
so even a Pi Zero W can do it. Two kinds work:
- **Piper in Home Assistant** (free, offline): install the **Piper** add-on, then in **Settings > Add-ons > Piper >
  Configuration > Network** set the port to `10200` and save (add-ons don't open their ports to your network until
  you do). The Chart talks to it over the Wyoming protocol, as Home Assistant does; any
  [wyoming-piper](https://github.com/rhasspy/wyoming-piper) server works the same way.
- **[Kokoro](https://github.com/remsky/Kokoro-FastAPI)** (Kokoro-FastAPI, free, runs on your own computer): its
  address and port, e.g. `http://192.168.0.164:8880`.

Then on the Chart: **Config > System > Spoken weather**, turn on **Enable speech**, pick the server and fill in its
address. **Test** plays the first airport's report there and then, or says what's wrong.

The first time an airport is asked for, the server takes a few seconds to make its report; after that the Chart keeps
it until the next METAR, so playing it again is instant.

Settings (`speech` in `config.json`):
- `enabled`: spoken weather on or off (off by default; the rest is kept while it's off)
- `engine`: `wyoming` (Piper, e.g. Home Assistant's) or `kokoro`
- `wyoming_host`, `wyoming_port`, `wyoming_voice`: Home Assistant's address, `10200`, and a Piper voice such as
  `en_US-lessac-medium` or `en_US-ryan-high` (empty: the add-on's own; Home Assistant downloads a voice the first time
  it's asked for)
- `kokoro_url`, `kokoro_voice`, `kokoro_speed`: the Kokoro server, a voice such as `af_heart` or `bm_george`, and how
  fast it reads (0.5 to 2)
- `timeout` (**Time limit**): the most seconds the Chart waits for the server to read one report, either kind (5 to
  300; 120 by default). A Kokoro without a fast graphics card can be slower than real time, taking about twice as
  long as the report it reads (30 seconds or more for an AWOS, 2 to 3 minutes for a long ATIS): raise the limit if a
  long ATIS stops with "didn't answer". The Copilot waits 120 seconds for the sound to start, so a report that takes
  longer won't play on it, even when the Web and the Cockpit play it

If `/api/speak/<code>.audio` answers with an error, it says why: speech is off, no server is set, the server can't be
reached (for Home Assistant, check the add-on's port), the server didn't answer within the time limit ("Kokoro didn't
answer in 120 s"), or the server's own reason, such as a voice it doesn't have.

A slow or stuck server doesn't hold everything up. After it doesn't answer in time, or can't be reached, the Chart
stops asking it for 30 seconds and says so at once ("The speech server isn't answering; trying again in 25 s"); if it
still doesn't answer, it waits longer each time (1, 2, 4, then 5 minutes), and the first report it reads ends the
wait. Reports the Chart already has still play meanwhile, and changing any speech setting (the server, voice, speed or
time limit) tries again right away. So does **Test** in Config (and the Pronunciation page's speaker): after
restarting a stuck server (a Kokoro that stopped answering), press Test to try it at once. Pressing the same airport
twice while it's being read makes one request, not two. Different reports asked for at once (several airports, or
several devices) are separate requests, and Kokoro reads one at a time: the third in line can run out of time while
it waits for the other two, and start the wait. Each report's time is in the Chart's log, with a warning for one that
takes over 10 seconds.

### Spoken ATIS

About 75 large US airports publish their ATIS as text (the FAA's digital ATIS, D-ATIS). With **Spoken ATIS** on
(**Config > System > Spoken weather**, `speech.atis`), the Chart reads an airport's real ATIS aloud too, through the
same speech server: `http://metarmap.local/api/atis/KHOU.audio` (`/api/atis/KHOU` shows the words). Unlike the AWOS
it has the information letter, the approaches and runways in use, and the NOTAMs. An airport with separate arrival
and departure ATIS reads both, arrival first.

The text comes from [atis.info](https://atis.info), an unofficial copy of the FAA's D-ATIS with no published terms,
so it's off until you turn it on, and the Chart only asks it when someone plays an ATIS (at most once a minute, one
request for every airport) and every half hour to know which airports have one. The FAA writes ATIS in its
contractions ("DEPG RY 15L", "TWY EA CLSD"); the Chart writes those out as words ("departing runway one five left",
"taxiway Echo Alpha closed") so the voice reads them right. A contraction it doesn't know is read as it's written.

**Read along**: while an ATIS plays, the page shows it line by line, the FAA's text over how it's said, with the
line being said lit and kept in view: a way to learn to read a D-ATIS. On the Cockpit's Info tab (ATIS mode)
under the airports, in the Listen tab of an airport's popup on the Map page (the FAA's text only; closing the popup stops it), and on
the METARs page in a panel at the bottom (× closes it and stops the audio). The voice
doesn't say when it reaches each line, so the Chart works it out from the lines' lengths: close, not exact.
Click a line to jump to it, while it plays or after; on the Pronunciation page's sample, before pressing Play too.

![The METARs page reading KHOU's ATIS: the panel at the bottom shows each line as the FAA wrote it, then as it is said, the line being read lit](docs/images/atis_read_along.png)

**Pronunciation** (**Config > System > Spoken weather > Pronunciation**, `speech.tunings`): your own words for what
the Chart doesn't say well, such as a fix or a local name (`MNSTR` said "monster"), a typo in the FAA's text
(`GRO UND` said "ground"), or a word you'd rather hear another way (`RNAV` said "are nav"), for every airport or one.
Each is matched as whole words, in any case, before the Chart's own rules, and is said exactly as you write it, in the
ATIS and the AWOS alike, the airport's name included (`Hobby` said "Hobbie" for KHOU). The speaker beside each row
reads its "say it as" aloud right away, saved or not, so you can tweak the spelling until it sounds right. The page
lists the words in your airports' ATIS now that the Chart reads as written (press one to tune it), and **Try it** shows
and plays an airport's ATIS with your tunings as saved.

![The Pronunciation page: the words said another way (MNSTR, RNAV, and Hobby for KHOU only), the words read as written and Try it with KHOU's ATIS line by line](docs/images/config_pronunciation.png)

Like the spoken weather, it's for fun, not for flight planning.

## Web API, Home Assistant and MetarMap2 Copilot

`GET /api/status` returns the Chart's state as JSON. The web UI's controls are plain HTTP requests too, so scripts and
home automation can use them. See **[API.md](API.md)** for every endpoint.

```sh
curl http://metarmap.local/api/status                            # current state (JSON)
curl http://metarmap.local/api/version                           # just the software version (JSON)
curl http://metarmap.local/brightness/0.25                       # set the pixels' brightness
curl http://metarmap.local/visualizer/next                       # next visualizer
curl -X POST -H 'Content-Type: application/json' -d '{"index": 2}' http://metarmap.local/api/forecast-step  # hold a forecast at +6h (0: Now)
curl -u metar:map http://metarmap.local/config/edit/lightning.animation/false
curl -u metar:map http://metarmap.local/config/edit/lightning.forecast/true   # lightning on the forecast visualizers too (off by default)
```

The [metarmap2_ha](https://github.com/dman776/metarmap2_ha) custom integration controls the map from Home Assistant
through this API. It provides:
- a brightness light and a visualizer selector
- fetch and restart buttons
- config switches and numbers
- flight-category sensors
- a `metarmap.locate` action

MetarMap2 Copilot (the [metarmap2_remote](https://github.com/dman776/metarmap2_remote) firmware) uses the same API from a
small touchscreen on your network: it reads `/api/live` and `/api/status`, and sends `/visualizer/...`, `/brightness/...` and
`/locate/...`. It doesn't need the Chart's username and password.

## Troubleshooting

- **Is it running?** `systemctl status metarmap`. Start and stop it with `./start.sh` and `./stop.sh`.
- **What happened?** The map's log is `metarmap.log` in the `metarmap2` folder (older ones are `metarmap.log.1`,
  `.2`, ...). Problems are marked `WARNING` or `ERROR` (`grep -E "WARNING|ERROR" metarmap.log`), and those, with
  crashes, also go to `journalctl -u metarmap`.
- **Pixels stay dark or show the wrong colors**:
  1. Check the data wire goes to the pin set in Config > Physical display > Chart pixels (GPIO 18 unless you changed it) and that the
     strip shares a ground with the Pi.
  2. Run a test pattern: choose the **Chase** visualizer on the Home page (it lights each pixel in turn), or turn on
     **Startup sequence** in Config > Physical display (turning it on plays it along the strip once, right away).
  3. If red and green are swapped, change **Color order** in Config > Physical display > Chart pixels (GRB or RGB) and restart.
- **The Micro (OLED screen) stays blank**: `sudo i2cdetect -y 1` should show the screen at address `3c`. If it shows nothing,
  check the wiring, and that I2C is on (`sudo raspi-config`, Interface Options).
- **Downloads are very slow, or spoken weather takes minutes to load**: Wi-Fi power saving is on, and on a Pi Zero W
  it can hold downloads from other hosts to ~19 KB/s (about 690 KB/s with it off). `./install.sh` turns it off for
  good: it writes `wifi-powersave-off.service` (or, where NetworkManager runs the Wi-Fi,
  `/etc/NetworkManager/conf.d/wifi-powersave-off.conf`), starts it and applies it right away; running it again
  rewrites the same file, replacing a hand-made one of that name. Check with `iw dev wlan0 get power_save` (it should
  say `Power save: off`). It does nothing on a Pi with no Wi-Fi interface, and a driver that can't switch power
  saving only gets a warning. To undo it: `sudo systemctl disable --now wifi-powersave-off.service`, delete
  `/etc/systemd/system/wifi-powersave-off.service` (or the NetworkManager `.conf`), and reboot.
- **An airport's pixel is off**: it hasn't reported in the last 5 hours, or its code is wrong. The METARs page shows
  which airports have no data.

## Development

You can work on the Chart without a Raspberry Pi. With no LED strip or OLED screen, it uses in-memory stand-ins,
and the web UI (including the live Map page and its Micro window) works as usual with real METARs.

- Set up: `uv sync --extra dev` (or `python3 -m venv .venv && .venv/bin/pip install -e ".[dev]"`)
- Run the tests: `.venv/bin/pytest`. They run on every core (pytest-xdist, `-n auto`), so after pulling into an older
  setup run the set-up line again, or pytest stops with `unrecognized arguments: -n`. For one test, or to see its
  `print` output, add `-n0`: `.venv/bin/pytest -n0 tests/test_renderer.py -k chase`
- Check the types: `.venv/bin/mypy`. Every module passes, so a new error fails CI. CI runs it on Python 3.9 with a
  pinned mypy, so a newer Python can report different errors
- Run the JavaScript tests (the Chart Planner page, in jsdom; needs Node 22 or newer, and is for developers only: the
  Chart never needs Node): `npm ci && npm test`. They load the real `planner.tpl` and `planner.js` with a fake `fetch`
  (`tests/js`)
- Check the code: `.venv/bin/ruff check .`
- Run the map: `.venv/bin/python -m metarmap --port 8080` (or `.venv/bin/metarmap --port 8080`), from the folder
  with `config.json`. Without `--port` it uses `web_server.port` from `config.json` (80); `--version` prints the
  version

For testing on a real Chart, set `"dev_mode": true` in `config.json` by hand (stop the Chart first). Then **Config >
System > Software > Update to** offers **Branch**, to install a branch you pushed to GitHub (**Check now** refreshes the list),
and every row on **Config > Airports** gets a **Mock METAR** field: paste a raw METAR and it replaces that airport's
real report on the pixels and everywhere else, until you clear it. Mocked airports are marked `mock` on the web pages.

The code is the `metarmap` package in `src/metarmap/`:
- `app.py` builds the Chart from `config.json` (settings, METARs, LED renderer, OLED loop, scheduled jobs) and runs it;
  `feeds.py` fetches the feeds and retries a failed one, `rotation.py` is auto-rotate, `lighting.py` is brightness by
  the sun and quiet hours
- `config.py` and `settings.py`: `config.json`, including the airport on each pixel
- `metar.py`: reading METARs (`process()`, `parse_report()`) and fetching them (`METAR`); `rawparse.py`: a METAR
  typed by hand (the mocks, `parse_raw()`); `decode.py`: a METAR in plain English; `renderer.py` and `leds/`: the
  LEDs; `display.py` and `oled/`: the OLED screen
- `visualizers/`: how each visualizer colors the pixels. Each is a module of functions (`legend()`, and `look()` or
  `strip_look()`) that ends by declaring itself, `VISUALIZER = Visualizer(id=..., name=..., ...)`, which checks it
  (`visualizers/visualizer.py`; `visualizers/legend.py` builds the legend entries); `visualizers.ALL` lists them in the web UI's order
- `web/`: the web UI and API. `create_app()` builds it; the routes are in `pages.py`, `api.py`, `control.py` and `planner.py` (the last two as Routes classes,
  one per concern), and `views.py` prepares what each page shows; `services.py` is the narrow `Services` Protocol they take in place of the whole `App` (templates in `web/templates/`, files in `web/static/`)
- `releases.py`: what's newest on GitHub (the "Update available" check); `update.py`'s `run_update()` installs it
- `service.py`: switches an older installed `metarmap.service` (one that runs `controller.py`) to the current one

`install.sh` sets up a Pi; `metarmap.service` is the systemd service it installs.

## Changes

See [CHANGELIST.md](CHANGELIST.md).

### Versions

Releases are named by the date they're made, `vYY.MM.DD` (`v26.11.04`), with `.1`, `.2`... for another release
the same day (`v26.11.04.1`). Releases up to `v3.2.0` used the older numbers; they sort below every date and can
still be installed. A Chart on `3.2.0` or older only sees three-number releases, so the first release of a day is
always a plain date.

To make a release: name the CHANGELIST's `### Unreleased` heading after the version (`26.11.04`), commit, then tag
it (`git tag v26.11.04`), push the tag and create the GitHub release from it. There is no version number to set in
the code: `metarmap.__version__` is the newest `v` tag the code is at or after, read from git (or from the installed
package's metadata when there is no checkout). Python's packaging tools show the version without the zeros
(`26.11.4`); the Chart shows it as written.

## Credits

MetarMap2 started from [prueker/METARMap](https://github.com/prueker/METARMap), Philip Rueker's Raspberry Pi METAR
map, with portions by [@lostlocalhost](https://github.com/lostlocalhost) and
[John Marzulli](https://github.com/JohnMarzulli/categorical-sectional). It has since been
rewritten from scratch, with a web UI, an API, a Home Assistant integration and more, and shares little, if any, of
their code. Their work is where the idea and the first version came from, and John Marzulli's visualizer ideas were
a particular inspiration. Thank you.

Live traffic comes from [adsb.fi](https://adsb.fi/)'s open data, a community ADS-B network. Their terms allow
personal, non-commercial use only.
