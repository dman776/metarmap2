"""
What the OLED shows, as plain data. The screen drivers draw it; the web UI mirrors it.

A screen is a dict:
  kind     "airport" (an airport's page) or "message" (startup and other messages)
  airport  the station shown, or None for a message
  title    big text at the top left
  virtual  True for a virtual airport (no LED on the strip): the title is drawn in a dashed box (airports only)
  badge    flight category at the top right ("" if none), with a "*" when it's estimated (the station didn't
           report one; see decode.estimate_category)
  page     1 (wind, visibility, pressure), 2 (temperature, dewpoint, time) or 0 (no data / a message)
  icon     message icon name (messages only)
  splash   True for the startup screen (a message): the title centered on the top (yellow) rows, the logo below
  visualizer_icon  the icon name (visualizer.ICONS) on a visualizer's screen (a message, display_screen.shows
           "visualizer"): its short name as the title, laid out like the splash
  lines    three {"icon": name, "text": str} lines
"""

from typing import Optional

from metarmap.decode import estimate_category
from metarmap.lib.units import celsius_to_fahrenheit
from metarmap.models import Report

MISSING = "--"

# icon names used in screens; each driver maps them to its own glyphs
ICON_NAMES = ("wind", "visibility", "pressure", "temp", "dewpoint", "date", "info")


def safe_text(fn, data):
    """
    Runs one line's formatter; a value that can't be shown becomes "--" instead of failing the page.
    """
    try:
        text = fn(data)
        return MISSING if text in (None, "") else str(text)
    except (KeyError, TypeError, ValueError, AttributeError):
        return MISSING


def wind_text(data: Report):
    speed = data.wind_speed
    if not isinstance(speed, int):
        return speed
    if speed <= 0:
        return "CALM"
    wind_dir = str(data.wind_dir).upper()
    wind_dir = "VRB" if wind_dir in ("VRB", "") else f"{int(wind_dir):03d}"
    gust = f"G{int(data.wind_gust_speed):02d}" if data.wind_gust else ""
    return f"{wind_dir}@{speed:02d}{gust}"


def visibility_text(data: Report):
    if data.visibility_sm is None:
        return None
    return f"{data.vis}SM"


def temp_text(celsius):
    if celsius is None:
        return None
    return f"{celsius}\N{DEGREE SIGN}C / {celsius_to_fahrenheit(celsius):.0f}\N{DEGREE SIGN}F"


def time_text(obs, tz):
    return "{} {}".format(obs.astimezone(tz).strftime("%H:%MC"), obs.strftime("%H:%MZ"))


def badge_text(data: Optional[Report]):
    """ "IFR"; "VFR*" for a category estimated from the visibility and ceiling; "" if neither (or no report)."""
    if data is None:
        return ""
    if data.flight_category:
        return str(data.flight_category)
    estimate = estimate_category(data)
    return estimate + "*" if estimate else ""


def screen_for(station, data: Optional[Report], page, tz=None, virtual=False):
    """
    What the screen shows for one airport: page 1 (wind, visibility, pressure),
    page 2 (temperature, dewpoint, time) or page 0 (no data). A virtual airport (no LED) has its code in a dashed box.
    """
    if page == 0:
        return {
            "kind": "airport",
            "airport": station,
            "title": station,
            "virtual": virtual,
            "badge": "",
            "page": 0,
            "lines": [{"icon": "", "text": "Data"}, {"icon": "", "text": "Unavailable"}, {"icon": "", "text": ""}],
        }
    if page == 1:
        lines = [
            {"icon": "wind", "text": safe_text(wind_text, data)},
            {"icon": "visibility", "text": safe_text(visibility_text, data)},
            {"icon": "pressure", "text": safe_text(lambda d: f"{d.altimeter_inhg:2.2f}", data)},
        ]
    else:
        lines = [
            {"icon": "temp", "text": safe_text(lambda d: temp_text(d.temp_c), data)},
            {"icon": "dewpoint", "text": safe_text(lambda d: temp_text(d.dewpoint_c), data)},
            {"icon": "date", "text": safe_text(lambda d: time_text(d.obs_time, tz), data)},
        ]
    return {
        "kind": "airport",
        "airport": station,
        "title": station,
        "virtual": virtual,
        "badge": badge_text(data),
        "page": page,
        "lines": lines,
    }


def message_screen(title, icon="", line1="", line2="", line3=""):
    """A message such as "MAP / Starting.."."""
    return {
        "kind": "message",
        "airport": None,
        "title": title,
        "badge": "",
        "page": 0,
        "icon": icon,
        "lines": [{"icon": "", "text": t} for t in (line1, line2, line3)],
    }


def splash_screen():
    """
    The startup screen: "MetarMap2" on the top (yellow) rows and the logo centered below. A message, so anything
    that doesn't know `splash` shows it as one.
    """
    screen = message_screen("MetarMap2")
    screen["splash"] = True
    return screen


def visualizer_screen(short_name, icon, step=None, bar=None):
    """
    The Micro in Visualizer mode (display_screen.shows): the visualizer's short name on the top (yellow) rows and its
    icon centered below, like the splash. A message, so anything that doesn't know the icon shows the name.
    `bar`, when auto-rotate is on, is the width in pixels of the thin line along the bottom that counts down to the
    next change.
    """
    if step:  # a stepping visualizer's step now takes the title: "FC +3h" (the name has no room beside it)
        short_name = f"{step['prefix']} {step['labels'][step['index']]}".strip()
    screen = message_screen(short_name)
    screen["visualizer_icon"] = icon
    if bar is not None:
        screen["bar"] = bar
    return screen


# ---- which airports, which pages -------------------------------------------------------------------------------


def airports_to_show(airports):
    """
    The airports set to show on the OLED, in LED order, as (pixel, code).
    `airports` is the airport on each LED, then the virtual ones (settings.Airport: code, display).
    """
    return [(pixel, a.code) for pixel, a in enumerate(airports) if a.display and a.code]


def pages_for(metar: Optional[Report]):
    """An airport with a report shows pages 1 and 2; one without shows the "Data Unavailable" page."""
    return (1, 2) if metar else (0,)
