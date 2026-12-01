"""
What a visualizer is (Visualizer), and using one: its looks and legend, with the lightning every weather visualizer
shares added over them.
"""

import re
from dataclasses import dataclass, replace
from typing import Callable, List, Optional

from metarmap.models import Look, Report
from metarmap.settings import Settings
from metarmap.visualizers import style
from metarmap.visualizers.legend import legend_item

# Visualizer.areas: the areas the Map page can draw, each from /api/<areas>
AREAS = ("advisories", "tfrs")
ID = re.compile(r"^[a-z][a-z0-9_]*$")
# Visualizer.icon: what each visualizer's icon shows; each client draws the name its own way (the web pages:
# metarmap.web.icons)
ICONS = (
    "plane",
    "cloud",
    "eye",
    "wind",
    "gust",
    "compass",
    "thermometer",
    "droplet",
    "mountain",
    "gauge",
    "rain",
    "warning",
    "ban",
    "rainbow",
    "chase",
    "clock",
    "umbrella",
    "hourglass",
)
SHORT_NAME_MAX = 11  # characters: fits a tile of the touchscreen remote's visualizer picker


@dataclass(frozen=True)
class Visualizer:
    """
    One way of showing the map, declared once at the end of its module (VISUALIZER = Visualizer(...)) and listed in
    visualizers.ALL. Visualizers don't touch the LEDs: the renderer turns their looks into animations.

    id:          what config.json saves (visualizer.active, visualizer.auto_rotate.skip) and the API accepts; never
                 changes, so `name` can
    name, description: shown in the web UI, Home Assistant and on the OLED
    short_name:  the name where there's little room (the touchscreen remote's picker), at most SHORT_NAME_MAX characters
    icon:        what its icon shows (one of ICONS)
    legend:      legend(settings) -> legend_item() entries describing what the LEDs mean
    look:        look(metar, settings) -> how one airport's LED looks (metar is {} when it has no report), or
    strip_look:  strip_look(settings) -> one look for the whole strip (rainbow, chase); exactly one of the two.
                 A strip look makes it exclusive: it has every LED, so /locate is ignored
    covers_virtual: with strip_look, whether the web map's virtual airports show it too (else they stay dark)
    barbs:       the Map page draws each airport's wind barb
    areas:       the areas the Map page draws (one of AREAS), or None
    lightning:   whether lightning flickers over its looks and shows in its legend (with lightning.animation on);
                 False for a visualizer that isn't about the weather at the airport (Advisories, TFR, FAA Delays)
    steps:       steps(settings) -> {"labels": [...], "seconds": s, "prefix": "FC"} for a visualizer whose looks go
                 through the same steps together (Flight Category Forecast), each lasting `seconds`, counted from when
                 the LEDs were built (Renderer.step()). The pages show which step is on, the Micro "<prefix> <label>".
                 None for the rest
    step_look:   step_look(metar, settings, index) -> how one airport's LED looks held at step `index` (with steps):
                 the forecast time picker's pin (Renderer.pin_step()). Only asked for an airport whose look steps
                 (a cycle); a look that's the same all day stays as it is
    Lightning isn't a visualizer's job: looks() and legend() below add it to every one with a look per airport
    that doesn't opt out with lightning=False.
    """

    id: str
    name: str
    description: str
    short_name: str
    icon: str
    legend: Callable[..., List[dict]]
    look: Optional[Callable[[Optional[Report], Settings], Look]] = None
    strip_look: Optional[Callable[[Settings], Look]] = None
    covers_virtual: bool = False
    barbs: bool = False
    areas: Optional[str] = None
    lightning: bool = True
    steps: Optional[Callable[[Settings], dict]] = None
    step_look: Optional[Callable[[Optional[Report], Settings, int], Look]] = None

    def __post_init__(self):
        if not ID.fullmatch(self.id):
            raise ValueError(f"visualizer id {self.id!r}: lower case letters, digits and _, starting with a letter")
        if not 0 < len(self.short_name) <= SHORT_NAME_MAX:
            raise ValueError(
                f"visualizer {self.id}: short_name {self.short_name!r} needs 1-{SHORT_NAME_MAX} characters"
            )
        if self.icon not in ICONS:
            raise ValueError(f"visualizer {self.id}: icon {self.icon!r} is not one of {', '.join(ICONS)}")
        if (self.look is None) == (self.strip_look is None):
            raise ValueError(f"visualizer {self.id}: needs either look or strip_look, not both")
        if self.covers_virtual and self.strip_look is None:
            raise ValueError(f"visualizer {self.id}: covers_virtual is for a strip look")
        if self.areas is not None and self.areas not in AREAS:
            raise ValueError(f"visualizer {self.id}: areas {self.areas!r} is not one of {', '.join(AREAS)}")
        if self.step_look is not None and self.steps is None:
            raise ValueError(f"visualizer {self.id}: step_look is for a visualizer with steps")

    @property
    def exclusive(self) -> bool:
        """Whether it has the whole strip (one strip look), so /locate and auto-rotate leave it alone."""
        return self.strip_look is not None


# ---- using a visualizer -----------------------------------------------------------------------------------------


def strip_look(vis: Visualizer, settings: Settings) -> Optional[Look]:
    """The visualizer's look for the whole strip, or None if it has one look per airport."""
    return vis.strip_look(settings) if vis.strip_look is not None else None


def looks(vis, codes, data, settings: Settings, step: Optional[int] = None) -> List[Look]:
    """
    One look per LED. codes: each LED's airport, in LED order ("" for none, which stays dark);
    data: airport code -> METAR; step: the step a stepping visualizer is held at (see look()), None for its cycle.
    """
    return [look(vis, data.get(code), settings, step) if code else Look.off() for code in codes]


def shows_lightning(vis: Visualizer, settings: Settings) -> bool:
    """
    Whether lightning goes over the visualizer's looks and into its legend: lightning.animation, for one with a look
    per airport that hasn't opted out (lightning=False). A forecast visualizer (one with steps) also needs
    lightning.forecast.
    """
    if vis.look is None or not vis.lightning or not settings.lightning.animation:
        return False
    return vis.steps is None or settings.lightning.forecast


def look(vis, metar, settings: Settings, step: Optional[int] = None) -> Look:
    """
    One airport's look: the visualizer's, with lightning over it when the airport has some. Missing data is off
    instead of a red blink with visualizer.missing_data_blink off. step (a visualizer with step_look): a look that
    steps (a cycle) is held at that step instead, still showing every legend entry its cycle does; one that's the
    same all day (or missing data, or no report) is unchanged. Lightning goes over it as over the cycle.
    """
    base = vis.look(metar, settings)
    if step is not None and vis.step_look is not None and base.effect == "cycle":
        base = replace(vis.step_look(metar, settings, step), legend=base.legend)
    if not settings.visualizer.missing_data_blink and base == style.missing():
        base = Look.off().tagged(*base.legend)  # still the "missing" entry, which then says Off
    return (
        style.with_lightning(base, settings) if shows_lightning(vis, settings) and style.has_lightning(metar) else base
    )


def legend(vis, settings: Settings) -> List[dict]:
    """
    The visualizer's legend, with lightning before "METAR not available" (or last) when it shows lightning, and
    missing data as off with visualizer.missing_data_blink off.
    """
    items = list(vis.legend(settings))
    if shows_lightning(vis, settings):
        at = next((n for n, item in enumerate(items) if item["effect"] == "off"), len(items))
        items.insert(at, style.lightning_legend(settings))
    if not settings.visualizer.missing_data_blink:
        items = [
            legend_item(item["label"], "Off", key=item["key"]) if style.is_missing_legend(item) else item
            for item in items
        ]
    return items


def in_use(vis, looks, settings: Settings) -> Optional[List[str]]:
    """
    The keys of the legend entries the LEDs (`looks`, one per airport) are showing, in the legend's order; None for a
    visualizer with one look for the whole strip, whose legend is always shown whole.
    """
    if vis.look is None:
        return None
    shown = {key for look in looks for key in look.legend}
    return [item["key"] for item in legend(vis, settings) if item["key"] in shown]


def info(vis, settings: Settings) -> dict:
    """What the web UI and API show about a visualizer."""
    return {
        "id": vis.id,
        "name": vis.name,
        "short_name": vis.short_name,
        "icon": vis.icon,
        "description": vis.description,
        "exclusive": vis.exclusive,
        "steps": vis.steps(settings)["labels"] if vis.steps else None,
        "legend": legend(vis, settings),
    }
