"""
Drives the LED strip: turns the active visualizer's looks into animations and runs them.
"""

import logging
import math
import threading
import time
from contextlib import contextmanager
from dataclasses import replace
from typing import Any, Dict, List, Optional, Tuple

from adafruit_led_animation.animation.pulse import Pulse
from adafruit_led_animation.animation.rainbowcomet import RainbowComet
from adafruit_led_animation.color import WHITE
from adafruit_led_animation.helper import PixelSubset
from adafruit_led_animation.sequence import AnimateOnce

import metarmap.lib.colors as colors_lib
from metarmap.clock import Clock
from metarmap.leds import intro
from metarmap.leds.animations import animation_for, look_interval
from metarmap.leds.strip import PixelGroup
from metarmap.models import Look
from metarmap.sun import SunTimes, brightness_for, level_at, quiet_hours_active
from metarmap.visualizers import index_of, visualizer

try:  # the animations' own clock, so "when it's next due" and "now" agree
    from adafruit_led_animation import monotonic_ms
except ImportError:  # an older library

    def monotonic_ms():
        return time.monotonic_ns() // 1_000_000


log = logging.getLogger(__name__)

# The animations decide when each effect moves on (the fastest changes every 0.1 s). Between frames the loop sleeps
# until the first of them is next due, instead of asking them "is it time yet?" many times a second.
FRAME_SECONDS = 0.01
MAX_FRAME_SECONDS = 0.05  # frame_seconds() at most
SLICE_SECONDS = 0.05  # the longest single sleep, so a change (brightness, locate, new data) still shows at once
IDLE_SECONDS = 0.5  # a frame at least this often, so the strip's resend (leds/strip.py) still runs on a still map
RENDER_SECONDS = 1.0  # render() returns after about this long, so the main loop's scheduled jobs run on time

INTRO_FRAME_SECONDS = 0.02  # a startup sequence's frames: 50 a second is smooth, and leaves the Pi time to spare
DIM_FACTOR = 0.5  # how bright the LEDs are while METARs are fetched, as a part of their brightness
DIM_SECONDS = 1  # the shortest dim, so a quick fetch still shows
FADE_SECONDS = 0.6  # the dim fades down and back up over this long, rather than cutting
FADE_STEPS = 12  # at most; about 20 a second
# the Pi's NeoPixel library ignores a brightness change smaller than 0.001, so each fade step is at least this big
# (at night, 1% brightness, that means fewer, larger steps; otherwise steps would be dropped and the level drift)
FADE_MIN_STEP = 0.0011
LOCATE_SECONDS = 1.0  # a locate() pulse: dark, up to white and back down once, over this long
LOCATE_SPEED = 0.1  # a step of it
LOCATE_GRACE = 0.5  # a pulse still on this long after it should have ended (no frames drawn meanwhile) is ended
# a change to another visualizer (visualizer.transition): dissolve blends over this long, dip fades out for half of it
# and in for the other half. Frames come at least every TRANSITION_FRAME_SECONDS meanwhile, for a smooth blend
TRANSITION_SECONDS = 0.5
TRANSITION_FRAME_SECONDS = 0.02


def at_time(look, seconds):
    """
    `look` as it is `seconds` in: a cycle (a forecast's frames) starts at the frame it's on by then, the others as
    they are. So new data keeps a forecast's step (Renderer.update_data()).
    """
    if look.effect != "cycle" or not look.colors or not look.step or seconds <= 0:
        return look
    n = int(seconds / look.step) % len(look.colors)
    return replace(look, colors=look.colors[n:] + look.colors[:n])


# the effects whose animation draws the same color on every LED it has, from nothing but its look and the frames'
# times (Solid, Blink, ColorCycle, Pulse: no randomness, nothing per LED). LEDs with equal looks (at_time() of the same
# moment) share one of those, drawn over all of them, so it runs once a frame, not once per LED (200 breathing LEDs were
# 200 animate() calls a frame on a Pi Zero). A rainbow or chase spreads along its LEDs: one per LED, as before
SHARED_EFFECTS = frozenset({"off", "solid", "blink", "pulse", "cycle"})


def look_groups(looks):
    """
    [(look, [LED, ...]), ...]: the LEDs of `looks` (in LED order) gathered by equal look, in order of each look's first
    LED. A look whose effect isn't in SHARED_EFFECTS (or that can't be compared by hash) has a group of its own.
    """
    groups = []
    shared: Dict[Any, List[int]] = {}  # look -> its group's LEDs
    for i, look in enumerate(looks):
        members = None
        if look.effect in SHARED_EFFECTS:
            try:
                members = shared.get(look)
                if members is None:
                    members = shared[look] = []
                    groups.append((look, members))
            except TypeError:  # unhashable (e.g. colors given as lists): its own group
                members = None
        if members is None:
            members = []
            groups.append((look, members))
        members.append(i)
    return groups


class _Held:
    """
    The one LED a locate() pulse draws into: Pulse fills it, and the render loop puts its color on the strip over
    what the LED's own animation drew. So the pulse never writes the strip itself, and that animation keeps running.
    """

    auto_write = False

    def __init__(self):
        self.color = colors_lib.color(colors_lib.OFF)

    def __len__(self):
        return 1

    def __getitem__(self, i):
        return self.color

    def fill(self, color):
        self.color = tuple(color)

    def show(self):
        pass


class _Located:
    """A locate() pulse over one LED: what's under it, and when it's over."""

    def __init__(self, under, until):
        self.held = _Held()
        self.pulse = Pulse(self.held, speed=LOCATE_SPEED, period=LOCATE_SECONDS, color=WHITE)
        self.pulse.add_cycle_complete_receiver(self._complete)
        self.under = under  # the LED's own color, as its animation last drew it
        self.until = until  # monotonic_ms: ended then even if it never finished (no frames were drawn)
        self.finished = False  # its one pulse is over
        self.done = threading.Event()  # set when it's off the LED (finished, replaced or dropped): locate() returns

    def _complete(self, _animation):
        self.finished = True


def rgb(color):
    """An LED's color as a tuple: a whole-strip animation (Rainbow) may set a packed 0xRRGGBB int (the in-memory strip
    keeps it as set; a NeoPixel strip gives tuples back)."""
    if isinstance(color, int):
        return ((color >> 16) & 0xFF, (color >> 8) & 0xFF, color & 0xFF)
    return tuple(color)


class NoSteps(Exception):
    """pin_step() on a visualizer with no steps (only the forecast visualizers have them)."""


class _Pin:
    """A step held by pin_step(): for which visualizer, which step, and until when (Clock.monotonic)."""

    def __init__(self, vis, index, until):
        self.vis, self.index, self.until = vis, index, until


def blend(start, end, t):
    """The color `t` (0 to 1) of the way from `start` to `end`."""
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(start, end))


class _Transition:
    """
    A change to another visualizer, over TRANSITION_SECONDS: each LED from the color it showed at the switch (frozen,
    so the old animations stop at once) to what the new animations draw now (live). render() draws the new animations
    as usual, keeps what they drew (live) and puts the blend on the strip in its place.
    """

    def __init__(self, style, frozen, started):
        self.style = style  # "dissolve" or "dip"
        self.frozen = frozen  # each LED's color at the switch
        self.started = started  # Clock.monotonic()
        # each LED's color as the new animations last drew it; None until their first frame
        self.live: Optional[List[Any]] = None

    def color(self, i, t):
        """LED i's color `t` (0 to 1) of the way through."""
        assert self.live is not None  # the render loop sets it after the first frame, before it blends
        frozen, live = self.frozen[i], self.live[i]
        if self.style == "dip":  # down to dark, then up to the new color
            off = (0,) * len(live)
            return blend(frozen, off, t * 2) if t < 0.5 else blend(off, live, t * 2 - 1)
        return blend(frozen, live, t)


def frame_due(animations, window=0):
    """
    When to draw the next frame of `animations`, in the LED library's monotonic_ms: the last time any of them that
    isn't frozen is next due within `window` ms of the first one, so LEDs due at nearly the same time (a few ms
    apart, from how long each frame took) share a frame and stay together. With no window, when the first is due.
    None if none is running. Raises LookupError if one doesn't say (Animation._next_update: another version of the
    library).
    """
    dues = []
    for animation in animations:
        if getattr(animation, "_paused", False):
            continue
        at = getattr(animation, "_next_update", None)
        if isinstance(at, bool) or not isinstance(at, (int, float)):
            raise LookupError(f"{type(animation).__name__} has no _next_update")
        dues.append(at)
    if not dues:
        return None
    first = min(dues)
    return max(at for at in dues if at <= first + window)


class Renderer:
    """
    Runs the LED animations for the active visualizer.

    strip: a NeoPixel strip or metarmap.leds.strip.FakeStrip
    metars: anything with a .data dict of airport -> Report or None (metar.Reports)
    config: settings, including the airport on each LED (config.data.airports)
    sun: today's sun times, for the scheduled brightness
    """

    def __init__(self, strip, metars, config, visualizers, sun: SunTimes, clock: Optional[Clock] = None):
        self._pixels = strip
        # one addressable subset per LED, for an airport whose look no other LED has (else a PixelGroup: _rebuild)
        self._pix = [PixelSubset(strip, i, i + 1) for i in range(len(strip))]
        self._metars = metars
        self._config = config
        self._sun = sun
        self._clock = clock or Clock()
        # when (Clock.monotonic: the wall clock can jump back) the steps of a stepping visualizer started, and for
        # which visualizer; set by _rebuild()
        self._started, self._started_for = self._clock.monotonic(), None
        # the step pin_step() holds the LEDs at (the forecast time picker), until it expires; None: they step
        self._pin: Optional[_Pin] = None
        # numbers the rebuilds in the order they start, and the one whose looks are in: an older one never replaces a
        # newer one's (one that fails leaves the older one's in)
        self._generation = self._installed = 0
        self._visualizers: list = visualizers
        self._vis = visualizers[0]
        self.active_visualizer: int = 0
        # counts the rebuilds of the looks: what's made from led_states() (the web's leds[]) is kept until it changes
        self.revision = 0
        self._looks: List[Any] = []  # one Look per airport, in LED order
        self._strip_look: Optional[Look] = None  # set instead when one look drives the whole strip
        self._hidden: Tuple[int, ...] = ()  # the Hidden Pixels a whole-strip look must leave dark (see _darken_hidden)
        self._animations: List[Any] = []
        self._frozen: Optional[List[Any]] = None  # the animations stop() froze, until resume()
        # LED number -> _Located: the locate() pulses on now, drawn by render() over those LEDs' own animations
        self._pulses: Dict[int, _Located] = {}
        self._transition: Optional[_Transition] = None  # a _Transition to the visualizer just picked, while it's on
        self._drawn = False  # a frame has been drawn: no transition into the first visualizer (startup)
        # (animations, monotonic_ms) when render() draws the next frame of those animations; other ones draw at once
        self._next_frame: Tuple[Optional[List[Any]], int] = (None, 0)
        # set (never waited on) when the strip must be drawn at once: a brightness change, a locate() pulse, resume()
        self._wake = threading.Event()
        # the traceback is logged once per distinct error, not every retry
        self._last_render_error: Optional[str] = None
        self._warned = False  # logged that the animations don't say when they're next due
        # {"pixel": n, "at": epoch seconds} of the last locate() pulse
        self.last_locate: Optional[Dict[str, Any]] = None
        self._subscribers: List[Any] = []  # called when the visualizer changes: see subscribe()
        # the main loop and other threads (OLED locate, web) both drive the LEDs; only one at a time
        self._lock = threading.RLock()
        self.adjust_brightness_for_time()
        self.clear()
        self.refresh()

    # ---- looks -> animations ------------------------------------------------------------------------------------

    def _rebuild(self, keep_step=False, transition=False):
        """
        New looks and animations from the data, settings and visualizer. keep_step (new data only): a stepping
        visualizer (Flight Category Forecast) goes on at the step it's on instead of starting again at Now.
        transition (another visualizer): the LEDs change to it as visualizer.transition says. A step held by
        pin_step() is held in the new looks too.
        """
        # web threads (a visualizer picked, a setting changed) and the fetch's thread can rebuild at the same time
        with self._lock:
            self._generation += 1
            generation = self._generation
        vis = self._vis
        data = self._metars.data
        settings = self._config.data
        strip_look = visualizer.strip_look(vis, settings)
        lit = settings.led.count
        pin = self._pin
        held = pin.index if pin is not None and pin.vis is vis else None
        # the steps of a stepping visualizer count from here; new data keeps the count (step(), at_time())
        keep = keep_step and vis.steps is not None and self._started_for is vis
        started = self._started if keep else self._clock.monotonic()
        if strip_look is not None:
            # with no LEDs (virtual airports only) a strip left open on a Pi has nothing to animate
            looks, animations = [], [animation_for(strip_look, self._pixels)] if lit else []
        else:
            looks = visualizer.looks(vis, [a.code for a in settings.airports], data, settings, held)
            # the virtual airports (after led.count) have no LED; their looks are for the web map. A strip still
            # longer than led.count (a NeoPixel strip until the restart) keeps its extra LEDs dark
            elapsed = max(0.0, self._clock.monotonic() - started)
            pix = self._pix  # read once: a resize() in another thread replaces it
            shown = [at_time(look, elapsed) for look in looks[: min(settings.led.count, len(pix))]]
            # one animation per distinct look, over all its LEDs (look_groups): they're all built now, so LEDs with
            # equal looks are at the same step at every frame, as their own animations would be
            animations = [
                animation_for(look, pix[leds[0]] if len(leds) == 1 else PixelGroup(self._pixels, leds))
                for look, leds in look_groups(shown)
            ]
        # a whole-strip look (Rainbow, Chase) is one animation over every LED, so it would light the Hidden Pixels too;
        # a look per airport already draws "off" for an LED with no airport
        hidden = (
            tuple(i for i, a in enumerate(settings.airports[:lit]) if a.skip and not a.code and i < len(self._pixels))
            if strip_look is not None
            else ()
        )
        # the animations and the Hidden Pixels they must leave dark change together, between two frames: a frame that
        # drew the old animations with the new (empty) mask would light a Hidden Pixel for one frame when a web thread
        # leaves Rainbow or Chase (the lock is reentrant: resize() calls this inside it)
        with self._lock:
            if self._installed > generation:
                # a rebuild started after this one (another visualizer, or newer data) is already in: it read
                # everything this one did, or newer. Else a fetch landing during a visualizer change could put back
                # the old visualizer's looks
                return
            if transition:
                self._start_transition()  # from what the LEDs show now, before anything below changes them
            if strip_look is None or not lit:
                off = colors_lib.color(colors_lib.OFF)
                live = self._transition.live if self._transition is not None else None
                for i in range(lit, len(self._pixels)):  # nothing draws them now: dark, not stuck on their last color
                    self._pixels[i] = off
                    if live is not None and i < len(live):
                        # a transition on now puts its colors back before each frame: dark there too (with a locate()
                        # pulse ended below on it), so the LED fades out instead of staying lit
                        live[i] = rgb(off)
            # a locate() pulse goes on over the new animations (they draw every LED on their first frame, so what's
            # under it is new too), except on an LED that's no longer lit or under a visualizer that ignores locate()
            self._end_pulses(lambda n: vis.exclusive or n >= lit, restore=False)
            self._looks, self._strip_look, self._animations, self._hidden = looks, strip_look, animations, hidden
            self._started, self._started_for = started, vis  # the steps count from here (step())
            self._installed = generation
            self._look_dicts = None  # led_states()'s cache
            self.revision += 1

    def _start_transition(self):
        """
        Starts a change to the new visualizer as visualizer.transition says (in the lock), from the colors on the LEDs
        now: mid-way through another one, the blend shown. Cut (or no frame drawn yet: startup, or a startup sequence
        has the strip) changes at once, and ends one that's on.
        """
        style = self._config.data.visualizer.transition
        if style not in ("dissolve", "dip") or not self._drawn or self._frozen is not None:
            self._transition = None
            return
        frozen = [rgb(self._pixels[i]) for i in range(len(self._pixels))]
        self._transition = _Transition(style, frozen, self._clock.monotonic())
        self._wake.set()

    def _under_transition(self):
        """The new animations' own colors back in the strip's buffer, so an LED not due this frame keeps its own."""
        transition = self._transition
        if transition is not None and transition.live is not None:
            for i in range(min(len(self._pixels), len(transition.live))):
                self._pixels[i] = transition.live[i]

    def _draw_transition(self):
        """
        Keeps what the frame drew (the new animations, the Hidden Pixels dark, a locate() pulse) and puts the blend
        from the frozen colors on the strip in its place. At the end it leaves the frame as drawn, and ends.
        """
        transition = self._transition
        if transition is None:
            return
        transition.live = [rgb(self._pixels[i]) for i in range(len(self._pixels))]
        t = max(0.0, (self._clock.monotonic() - transition.started) / TRANSITION_SECONDS)
        if t >= 1:
            self._transition = None
            return
        for i in range(min(len(self._pixels), len(transition.frozen))):
            self._pixels[i] = transition.color(i, t)

    @property
    def transitioning(self):
        """Whether the LEDs are changing to another visualizer now (visualizer.transition)."""
        return self._transition is not None

    @property
    def looks(self):
        """The current look of each LED, in airport order."""
        return list(self._looks)

    def _shown(self):
        """
        (visualizer, looks, started) for the legend and the step, read together: a rebuild installs the looks and the
        step count under the lock, but a visualizer change sets _vis before they're in. Until then it's the active
        visualizer (the name the pages show) with no looks (every legend entry in use) and its steps from now, not the
        last one's looks or step count. Only the read is in the lock: the render loop takes it every frame.
        """
        with self._lock:
            vis = self._vis
            if self._started_for is not vis:  # its rebuild isn't in yet
                return vis, [], self._clock.monotonic()
            return vis, self._looks, self._started  # _looks is replaced at each rebuild, never changed in place

    def legend_in_use(self):
        """The keys of the active visualizer's legend entries the LEDs show now (virtual airports too); None while one
        look drives the whole strip."""
        vis, looks, _ = self._shown()
        return visualizer.in_use(vis, looks, self._config.data)

    def legend(self):
        """The active visualizer's legend, each entry with inUse: whether an LED shows it now (always, for a whole
        strip look, and for every entry while nothing is shown, e.g. no airports)."""
        vis, looks, _ = self._shown()
        used = visualizer.in_use(vis, looks, self._config.data)
        items = visualizer.legend(vis, self._config.data)
        return [{**item, "inUse": not used or item["key"] in used} for item in items]

    def step(self):
        """
        Which step a stepping visualizer (Visualizer.steps: Flight Category Forecast) is on now, as {"labels": [...],
        "index": n, "prefix": "FC", "pinned": bool, "pinnedIndex": n or None, "pinSecondsLeft": s or None}, counted
        from when the LEDs were last built; None for any other visualizer. While pin_step() holds a step, index is
        that step and pinSecondsLeft how long it's still held (whole seconds, rounded up).
        """
        self.expire_pin()
        vis, _, started = self._shown()
        if vis.steps is None or vis.look is None:
            return None
        steps = vis.steps(self._config.data)
        seconds = steps["seconds"]
        pin = self._pin
        now = self._clock.monotonic()
        pinned_index: Optional[int]
        seconds_left: Optional[int]
        if pin is not None and pin.vis is vis:
            index, pinned_index, seconds_left = pin.index, pin.index, max(0, math.ceil(pin.until - now))
        else:
            elapsed = max(0.0, now - started)
            index = int((elapsed % (len(steps["labels"]) * seconds)) // seconds)
            pinned_index = seconds_left = None
        return {
            "labels": steps["labels"],
            "index": index,
            "prefix": steps.get("prefix", ""),
            "pinned": pinned_index is not None,
            "pinnedIndex": pinned_index,
            "pinSecondsLeft": seconds_left,
        }

    def pin_step(self, index):
        """
        Holds the active stepping visualizer's LEDs at step `index` (the forecast time picker: 1 is +3h) for
        visualizer.forecast_pin_minutes, instead of stepping; 0 (Now) is release_step(). Picking the step held now
        starts its time again. Each airport whose look steps shows that step's look (Visualizer.step_look: one with
        no forecast there its dim white), with lightning over it as before; a look that's the same all day is
        unchanged. Kept through new data and settings changes, and auto-rotate waits (holding); ended by another
        visualizer picked, release_step() or its time running out (expire_pin()). Returns step(). Raises NoSteps for
        a visualizer with no steps, ValueError for a step it doesn't have.
        """
        with self._lock:
            vis = self._vis
            if vis.steps is None or vis.look is None:
                raise NoSteps(f"{vis.name} has no forecast steps to hold")
            labels = vis.steps(self._config.data)["labels"]
            if isinstance(index, bool) or not isinstance(index, int) or not 0 <= index < len(labels):
                raise ValueError(f"The step is a whole number from 0 to {len(labels) - 1}")
            if index > 0:
                before = self._pin
                until = self._clock.monotonic() + self._config.data.visualizer.forecast_pin_minutes * 60
                self._pin = _Pin(vis, index, until)
                same = before is not None and before.vis is vis and before.index == index
        if index == 0:
            return self.release_step()
        if not same:
            log.info(f"holding {vis.name} at {labels[index]}")
            self._rebuild(keep_step=True)  # cut to it; the cycle's count goes on underneath
        return self.step()

    def release_step(self):
        """
        The picker's Now: lets go of a step pin_step() holds, and starts the active stepping visualizer's steps over
        at Now, held or not (a visualizer without steps is left alone). Returns step().
        """
        with self._lock:
            self._pin = None  # a pin left over from another visualizer goes too
            steps = self._vis.steps is not None and self._vis.look is not None
        if steps:
            log.info("the forecast steps start over at Now, by themselves")
            self._rebuild()
        return self.step()

    @property
    def holding(self):
        """Whether pin_step() holds the active visualizer at a step now (auto-rotate waits meanwhile)."""
        self.expire_pin()
        pin = self._pin
        return pin is not None and pin.vis is self._vis

    def expire_pin(self):
        """
        Ends a pin_step() whose time is up: the LEDs step by themselves again, from Now. render() calls it each time
        round (about once a second) and step() before it answers, so a pin that's over is never reported.
        """
        pin = self._pin
        if pin is None or (pin.vis is self._vis and self._clock.monotonic() < pin.until):
            return
        with self._lock:
            if self._pin is not pin:  # released or replaced meanwhile
                return
            self._pin = None
            if pin.vis is not self._vis:  # another visualizer's (it changed meanwhile): its looks aren't in
                return
        log.info("the held forecast step's time is up: the steps go on by themselves")
        self._rebuild()

    @property
    def strip_look(self):
        return self._strip_look

    @property
    def animations(self):
        """The animations running now: one per distinct look (its LEDs share it), or the one whole-strip look's."""
        return list(self._animations)

    def led_states(self):
        """
        What every LED is doing right now, for the web UI: {pixel: look} plus any look that drives the whole strip.
        While one does, the virtual airports get their own look: the strip's (rainbow) or off (chase, a wiring check).
        """
        # converted once per rebuild, not at every poll of every open page: a stepping look has ~140 colors per LED
        # (Flight Category Forecast), which pegged a Pi's CPU
        # (the revision is kept with them: a rebuild racing this call can't leave old dicts under the new revision)
        # (the virtual airports' look too: read outside the lock, _strip_look or _vis could already be the next
        # rebuild's, e.g. a strip look with none cached, or Rainbow's look for Chase's virtual airports)
        cached = self._look_dicts
        if cached is None or cached[0] != self.revision:
            with self._lock:  # the looks and the revision change together, under this lock
                strip = self._strip_look.to_dict() if self._strip_look is not None else None
                vis = self._vis if self._started_for is None else self._started_for  # the one these looks are for
                cached = self._look_dicts = (
                    self.revision,
                    [look.to_dict() for look in self._looks],
                    strip,
                    strip if strip is None or vis.covers_virtual else Look.off().to_dict(),
                )
        _, looks, strip, virtual = cached
        leds = dict(enumerate(looks))
        if strip is not None:
            settings = self._config.data
            leds.update({i: virtual for i in range(settings.led.count, len(settings.airports))})
        return leds, strip

    # ---- running the LEDs -------------------------------------------------------------------------------------

    def draw_frame(self):
        """
        Draws the visualizer's first frame at once. At startup the LEDs then show it before the OLED loop's first
        locate() pulse (otherwise the pulse comes first and the visualizer only after it).
        """
        try:
            with self._lock:
                self._draw(self._animations)
        except Exception as e:
            log.warning("draw_frame error: " + str(e), exc_info=True)

    def _draw(self, animations):
        """One frame of `animations` (in the lock), sent to the strip once."""
        self._under_transition()  # the new visualizer's own colors back in the buffer, not the blend...
        self._under_pulses()  # ...and a located LED's own color, for its animation...
        for animation in animations:  # ...each animation draws into the strip's buffer if it's due...
            animation.animate(show=False)
        self._darken_hidden()  # ...a whole-strip look leaves the Hidden Pixels dark...
        self._draw_pulses()  # ...a locate() pulse goes over its LED...
        self._draw_transition()  # ...a change of visualizer blends it all from the old colors...
        self._pixels.show()  # ...and the strip is sent once per frame
        self._drawn = True

    def _darken_hidden(self):
        """
        Puts the Hidden Pixels (LEDs wired into the string that are not an airport) back to off after a whole-strip look
        has drawn: Rainbow and Chase draw one animation over every LED. Called between drawing and show(), in
        the lock, so the strip's skip-unchanged check sees the final colors. The startup sequences and the test
        pattern write the LEDs themselves and still light them: they check the hardware.
        """
        if self._hidden:
            off = colors_lib.color(colors_lib.OFF)
            for i in self._hidden:
                self._pixels[i] = off

    def frame_seconds(self):
        """
        The shortest gap between two frames. A whole-strip look (Rainbow, Chase) is one animation, cheap to run, so it
        gets FRAME_SECONDS: a later frame makes its steps uneven (stutter). Looks per LED are one animation per distinct
        look (up to one per LED): an eighth of the shortest step of those, within FRAME_SECONDS and MAX_FRAME_SECONDS,
        so LEDs due at nearly the same time are drawn in one frame (100 frames a second for a look that changes every
        0.2 s kept a Pi's CPU at 100% with Flight Category Forecast). MAX_FRAME_SECONDS when nothing moves (every look
        solid or off). It's also the steady tick if the animations can't say when they're next due (another library
        version).
        """
        if self._strip_look is not None:
            return FRAME_SECONDS
        steps = [look_interval(look) for look in self._looks]
        steps = [step for step in steps if step]
        return min(MAX_FRAME_SECONDS, max(FRAME_SECONDS, min(steps) / 8)) if steps else MAX_FRAME_SECONDS

    def render(self):
        """
        Runs the active visualizer's animations for about RENDER_SECONDS, then returns, so the main loop runs its
        scheduled jobs on time (and calls render() again). The animations keep their place in between: a fade or a
        forecast goes on where it was. Between frames it sleeps until the first animation is next due, in slices of
        at most SLICE_SECONDS, so new animations (new data, visualizer or strip length), a brightness change or the
        end of a locate() pulse reach the LEDs at once. A locate() pulse is drawn in the same frames, over its LED.
        """
        try:
            self.expire_pin()  # a held forecast step whose time is up is rebuilt now: at most a second late
            built = self._animations
            tick = self.frame_seconds()
            until = monotonic_ms() + RENDER_SECONDS * 1000
            while self._rest(built, until):
                with self._lock:  # one frame at a time, so locate() and the web UI can get in between frames
                    if self._animations is not built:
                        break  # rebuilt: the main loop starts the new animations
                    self._wake.clear()
                    self._draw(built)
                    self._next_frame = (built, self._next_frame_at(built, tick))
        except Exception as e:
            first = self._last_render_error != repr(e)
            self._last_render_error = repr(e)
            log.warning("render error: " + str(e), exc_info=first)
            time.sleep(FRAME_SECONDS)  # the main loop calls render() again at once: no hot loop of errors

    def _rest(self, built, until):
        """
        Sleeps (outside the lock) until the next frame of `built` is due: True. False, at once, when the animations
        were rebuilt or it's `until` (monotonic_ms), for render() to return. Never sleeps more than SLICE_SECONDS at a
        time: no Event.wait(timeout), which on the Pi's Python 3.9 follows the wall clock, and that can jump (NTP).
        """
        while True:
            if self._animations is not built:
                return False
            now = monotonic_ms()
            if now >= until:
                return False
            frame_of, at = self._next_frame
            if frame_of is not built or self._wake.is_set() or now >= at:
                return True
            time.sleep(min(SLICE_SECONDS, (min(at, until) - now) / 1000))

    def _next_frame_at(self, built, tick):
        """
        When (monotonic_ms) to draw the next frame: when the first animation is next due, or the last of those due
        within `tick` (frame_seconds()) of it, so LEDs due at nearly the same time share one frame (frame_due()); at
        least `tick` after this frame and at most IDLE_SECONDS after it. A locate() pulse's steps count as one more
        animation. While the strip settles after a change (SkipUnchangedShow.settling(): it sends the change again at
        the next frame, e.g. each step of a forecast fade) after `tick`, which is well before the next step.
        """
        now = monotonic_ms()
        soonest, latest = now + tick * 1000, now + IDLE_SECONDS * 1000
        try:
            due = frame_due(list(built) + [located.pulse for located in self._pulses.values()], window=tick * 1000)
        except LookupError as e:
            if not self._warned:
                self._warned = True
                log.warning(f"the LED animations don't say when they're next due ({e}): rendering at a steady tick")
            due = soonest
        at = latest if due is None else max(soonest, due)
        settling = getattr(self._pixels, "settling", None)
        if callable(settling) and settling():
            at = min(at, soonest)
        if self._transition is not None:  # each step of the blend, until it ends
            at = min(at, now + min(tick, TRANSITION_FRAME_SECONDS) * 1000)
        return min(at, latest)

    def update_data(self, metars):
        """New data (a fetch): the same visualizer, so a forecast goes on at the step it's on (not back to Now)."""
        log.info("updating data in the renderer")
        self._metars = metars
        self._rebuild(keep_step=True)

    def stop(self):
        """Freezes the animations, e.g. while a startup sequence has the strip (a locate() pulse on now ends)."""
        with self._lock:
            self._end_pulses(lambda n: True)
            self._transition = None  # the sequence writes the LEDs itself; the visualizer is shown as it is after it
            if self._frozen is None:
                self._frozen = self._animations
                for animation in self._frozen:
                    animation.freeze()

    def resume(self):
        """Lets the animations stop() froze go on, and draws them at once (also the end of a startup sequence)."""
        with self._lock:
            if self._frozen is not None:
                for animation in self._frozen:
                    animation.resume()
                self._frozen = None
            self._wake.set()

    def resize(self, count):
        """
        Gives the strip `count` LEDs now, if it can change its length (the in-memory strip). A NeoPixel strip can't:
        the new number takes effect after a restart. Returns whether the strip was resized.
        """
        if not callable(getattr(self._pixels, "resize", None)):
            return False
        with self._lock:
            self._pixels.resize(count)
            self._pix = [PixelSubset(self._pixels, i, i + 1) for i in range(len(self._pixels))]
            self._transition = None  # its colors are for the old length
            self._rebuild()
            self.clear()
        return True

    def clear(self):
        self._pixels.fill(colors_lib.color(colors_lib.OFF))
        self._pixels.show()

    def animate_once(self, effect, clear=True):
        with self._lock:
            self.stop()
            try:
                animations = AnimateOnce(effect)
                while animations.animate():
                    time.sleep(FRAME_SECONDS)
                if clear:
                    self.clear()
            finally:
                self.resume()

    def locate(self, pixnum):
        """
        Pulses one LED white once (ignored while an exclusive visualizer is running, and for a Hidden Pixel). A
        virtual airport has no LED: only the web map pulses it (from last_locate).

        The pulse goes over that one LED: render() draws its steps in the same frames as every other LED's animation,
        which all keep running (the LED's own too, underneath), and the LED is back to its own look at the end. Returns
        when the pulse is over (the OLED loop's pages follow it); only the caller's thread waits, not the LEDs. A
        second locate() of the same LED meanwhile takes over the pulse, and the first returns.
        """
        if self._vis.exclusive:
            return
        try:
            n = int(pixnum)
            airports = self._config.data.airports
            if 0 <= n < len(airports) and airports[n].skip and not airports[n].code:
                return  # a Hidden Pixel has no airport to find: nothing pulses, on the strip or on the web map
            self.last_locate = {"pixel": n, "at": self._clock.time()}
            located = self._start_pulse(n)
            if located is not None:
                self._clock.wait(located.done, LOCATE_SECONDS + LOCATE_GRACE)
        except Exception as e:
            log.exception(f"locate {pixnum}: {e}")

    def _start_pulse(self, n):
        """
        Puts a locate() pulse over LED n (taking over one already there) and wakes render(). None if it's ignored: an
        exclusive visualizer, or no such LED (past led.count or the strip: a virtual airport). Checked in the lock, so
        a resize() or a visualizer change since locate() looked counts.
        """
        with self._lock:
            if self._vis.exclusive or not 0 <= n < min(self._config.data.led.count, len(self._pixels)):
                return None
            before = self._pulses.get(n)
            # what's under it: the LED's own color, not the pulse it takes over from (nor a transition's blend)
            transition = self._transition
            if before is not None:
                under = before.under
            elif transition is not None and transition.live is not None and n < len(transition.live):
                under = transition.live[n]
            else:
                under = tuple(self._pixels[n])
            located = _Located(under, monotonic_ms() + (LOCATE_SECONDS + LOCATE_GRACE) * 1000)
            self._pulses[n] = located
            if before is not None:
                before.done.set()
            self._wake.set()  # its first step now, not at the other animations' next one
            return located

    def _under_pulses(self):
        """Puts each located LED's own color back in the strip's buffer, so its animation goes on from there."""
        for n, located in self._pulses.items():
            if n < len(self._pixels):
                self._pixels[n] = located.under

    def _draw_pulses(self):
        """
        Steps each locate() pulse if it's due and draws it over its LED, after the frame's animations. A pulse that's
        over (or overdue: no frames for a while) leaves its LED to its own color, in this frame.
        """
        if not self._pulses:
            return
        now = monotonic_ms()
        for n, located in list(self._pulses.items()):
            if n >= len(self._pixels):  # the strip got shorter
                self._end_pulse(n, restore=False)
                continue
            located.under = tuple(self._pixels[n])  # as the LED's own animation (or none) left it this frame
            located.pulse.animate(show=False)
            if located.finished or now >= located.until:
                self._end_pulse(n)
            else:
                self._pixels[n] = located.held.color

    def _end_pulse(self, n, restore=True):
        located = self._pulses.pop(n)
        if restore and n < len(self._pixels):
            self._pixels[n] = located.under
            live = self._transition.live if self._transition is not None else None
            if live is not None and n < len(live):
                live[n] = rgb(located.under)  # what a transition on now puts back before the next frame, not the pulse
        located.done.set()

    def _end_pulses(self, which, restore=True):
        """Ends the locate() pulses on the LEDs `which(n)` picks (in the lock)."""
        for n in [n for n in self._pulses if which(n)]:
            self._end_pulse(n, restore)

    # ---- visualizers ------------------------------------------------------------------------------------------

    @property
    def visualizer(self):
        """(number, Visualizer) of the one running now."""
        return self.active_visualizer, self._visualizers[self.active_visualizer]

    @visualizer.setter
    def visualizer(self, key):
        """Switches to a visualizer by its id ("wind") or number (3, "3"). Raises LookupError if there's none."""
        number = index_of(key, self._visualizers)
        with self._lock:  # with the pin: pin_step() reads _vis in the lock, so no pin outlives its visualizer
            changed = number != self.active_visualizer
            if changed:
                self._pin = None  # a held forecast step is the visualizer's own: the next one steps by itself
            self._vis = self._visualizers[number]
            self.active_visualizer = number
        self._rebuild(transition=changed)  # refresh() rebuilds the same one: no transition
        if changed:
            for callback in list(self._subscribers):
                callback()

    @property
    def visualizers(self):
        return self._visualizers

    def subscribe(self, callback):
        """
        Calls callback() after the visualizer changes to another one: picked, next, previous or auto-rotate (not
        refresh(), which rebuilds the same one). Runs in the thread that changed it.
        """
        self._subscribers.append(callback)

    def refresh(self):
        self.visualizer = self.active_visualizer

    def visualizer_next(self, skip_exclusive=False, skip=(), skip_dark=False):
        """
        Switches to the next visualizer, leaving out the exclusive ones if skip_exclusive, those whose id is in
        `skip`, and, if skip_dark, those that would leave every LED and virtual airport off (auto-rotate). If there's
        nothing to switch to, the visualizer stays.
        """
        total = len(self._visualizers)
        for step in range(1, total + 1):  # one lap, ending back at the current visualizer
            vnum = (self.active_visualizer + step) % total
            vis = self._visualizers[vnum]
            if (skip_exclusive and vis.exclusive) or vis.id in skip:
                continue
            if skip_dark and vnum != self.active_visualizer and self._dark(vis):
                continue
            self.visualizer = vnum
            return

    def _dark(self, vis):
        """Whether `vis` would show nothing now: every airport's look off (a whole-strip look never is)."""
        settings = self._config.data
        if visualizer.strip_look(vis, settings) is not None:
            return False
        looks = visualizer.looks(vis, [a.code for a in settings.airports], self._metars.data, settings)
        return all(look.effect == "off" for look in looks)

    def visualizer_previous(self):
        self.visualizer = (self.active_visualizer - 1) % len(self._visualizers)

    # ---- brightness -------------------------------------------------------------------------------------------

    def brightness(self, level: float):
        if 0 <= level <= 1:
            with self._lock:  # not in the middle of a frame's send
                self._pixels.brightness = level
                self._wake.set()  # render() sends it at once, not at the next animation's step

    @contextmanager
    def dimmed(self):
        """
        Dims the LEDs while the block runs (a METAR fetch), when led.dim_on_refresh is on: a short fade down, and
        back up afterwards, unless something else changed the brightness meanwhile (the web UI, the brightness
        schedule).
        """
        if not self._config.data.led.dim_on_refresh:
            yield
            return
        normal = self._pixels.brightness
        dim = self._fade(normal, normal * DIM_FACTOR)
        started = self._clock.time()
        try:
            yield
        finally:
            if dim is not None:
                self._clock.wait(threading.Event(), DIM_SECONDS - (self._clock.time() - started))
                self._fade(dim, normal)

    def _fade(self, start, end):
        """
        Steps the brightness from `start` to `end` over FADE_SECONDS. Stops if something else changes it meanwhile.
        Returns the brightness it ended at (what the strip reports), or None if it stopped.
        """
        steps = max(1, min(FADE_STEPS, int(abs(end - start) / FADE_MIN_STEP)))
        level = start
        for n in range(1, steps + 1):
            with self._lock:
                if self._pixels.brightness != level:
                    return None  # changed by someone else: theirs wins
                self._pixels.brightness = start + (end - start) * n / steps if n < steps else end
                self._pixels.show()
                self._wake.set()  # and render() draws frames again, for the strip's settling resends of the change
                level = self._pixels.brightness
            if n < steps:
                self._clock.wait(threading.Event(), FADE_SECONDS / steps)
        return level

    def pixels(self):
        return self._pixels

    @property
    def config(self):
        return self._config

    def quiet_hours_active(self):
        """Whether the current local time is inside the quiet-hours window."""
        return quiet_hours_active(self._clock.now(), self._config.data.led.quiet_hours)

    def brightness_for(self, now):
        """The scheduled LED brightness at `now` (timezone-aware), from today's sun times."""
        if quiet_hours_active(now, self._config.data.led.quiet_hours):
            return 0.0
        return brightness_for(now, self._sun.times, self._config.data.led.brightness)

    def scheduled_level(self):
        """Which led.brightness setting is in use now: "normal", "dimmed" or "off"."""
        return level_at(self._clock.now(), self._sun.times)

    def adjust_brightness_for_time(self):
        log.info("adjust brightness for time")
        self.brightness(self.brightness_for(self._clock.now()))

    def test_pattern(self):
        """
        The startup sequence (led.init_sequence), once: at startup with led.inittest on, when it's turned on or
        changed, and from the Config page's Play now. Comet is a rainbow along the strip; the others fade each LED
        in to its visualizer color, in an order from where its airport is (leds/intro.py).
        """
        sequence = self._config.data.led.init_sequence
        if sequence == "comet":
            self.animate_once(RainbowComet(self._pixels, speed=0.05, tail_length=5, bounce=False))
        else:
            self.fade_in(sequence)

    def fade_out(self):
        """
        Takes the map dark with the startup sequence (led.init_sequence), when quiet hours begin: the same path, from
        each LED's color to dark (Radar's beam sweeps the colors off clockwise from north). Comet runs the other way
        along the strip and leaves it dark.
        """
        sequence = self._config.data.led.init_sequence
        if sequence == "comet":
            self.animate_once(RainbowComet(self._pixels, speed=0.05, tail_length=5, reverse=True, bounce=False))
            return
        count = min(self._config.data.led.count, len(self._pixels))
        with self._lock:
            self._end_pulses(lambda n: True)  # a locate() pulse's LED fades from its own color, not the pulse's white
            sources = [tuple(self._pixels[i]) for i in range(count)]  # what each LED shows now
        self._play_sequence(sequence, lambda t, starts: intro.colors_out_at(t, starts, sources))

    def fade_in(self, sequence):
        """
        Fades the LEDs in to the visualizer's colors over intro.SECONDS, each starting when the sequence says. A
        visualizer that drives the whole strip (Rainbow, Chase) fades in white, then starts.
        """
        count = min(self._config.data.led.count, len(self._pixels))
        if self._strip_look is not None:
            targets = [intro.WHITE] * count
        else:
            targets = [intro.target(look) for look in self._looks[:count]]
            targets += [intro.OFF] * (count - len(targets))
        self._play_sequence(sequence, lambda t, starts: intro.colors_at(t, starts, targets))

    def _play_sequence(self, sequence, colors_at):
        """
        Plays a sequence over intro.SECONDS: colors_at(t, starts) gives every LED's color t seconds in, starts being
        when each LED's fade begins (intro.start_times, from where its airport is).
        """
        settings = self._config.data
        count = min(settings.led.count, len(self._pixels))
        codes = [a.code for a in settings.airports[:count]]
        position = getattr(self._metars, "position", None)  # metar.Reports; a test's data may not have it
        positions = [position(code) if code and position else None for code in codes]
        positions += [None] * (count - len(positions))  # LEDs past the airports
        starts = intro.start_times(sequence, positions, settings.led.init_sweep_from)
        never = threading.Event()  # the clock's wait, so a test's fake clock runs it at once
        with self._lock:
            self.stop()
            try:
                begin = self._clock.time()
                while True:
                    t = self._clock.time() - begin
                    for i, color in enumerate(colors_at(t, starts)):
                        self._pixels[i] = color
                    self._pixels.show()
                    if t >= intro.SECONDS:
                        break
                    self._clock.wait(never, INTRO_FRAME_SECONDS)
            finally:
                self.resume()


if __name__ == "__main__":
    print("Renderer")
