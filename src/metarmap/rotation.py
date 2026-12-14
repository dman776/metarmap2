"""Auto-rotate: the schedule that changes the visualizer every few seconds, when it's turned on."""

import logging
import time
from typing import Optional

import schedule

from metarmap.config import Config
from metarmap.renderer import Renderer

log = logging.getLogger(__name__)


class Rotation:
    def __init__(self, config: Config, renderer: Renderer, scheduler: schedule.Scheduler):
        self.config = config
        self.renderer = renderer
        self.scheduler = scheduler

    def schedule(self):
        """
        Schedules auto-rotate from the settings, starting the wait now; called again when they change, so they need no
        restart, and when the visualizer changes, so one picked by hand is shown for the whole delay.
        """
        self.scheduler.clear("rotate_visualizer")
        rotate = self.config.data.visualizer.auto_rotate
        if rotate.enabled:
            self.scheduler.every(rotate.delay_seconds).seconds.do(self.rotate).tag("rotate_visualizer")

    def next_rotation(self) -> Optional[float]:
        """
        When auto-rotate next changes the visualizer (Unix time), or None when it's off or waits on a held forecast
        step (no change comes when the time runs out), so the pages' countdown stops instead of running down to nothing.
        """
        if self.renderer.holding:
            return None
        runs = [job.next_run for job in self.scheduler.get_jobs("rotate_visualizer") if job.next_run is not None]
        return min(runs).timestamp() if runs else None  # schedule's times are the map's local time

    def remaining(self) -> Optional[float]:
        """
        How much of the wait for the next change is left (1.0 just after one, down to 0.0); None if auto-rotate is
        off, or waits on a held forecast step (no change comes when it runs out).
        """
        rotate = self.config.data.visualizer.auto_rotate
        when = self.next_rotation()
        if when is None or rotate.delay_seconds <= 0:
            return None
        return min(1.0, max(0.0, (when - time.time()) / rotate.delay_seconds))

    def rotate(self):
        if self.renderer.holding:  # a forecast step picked on the pages: shown until it's let go or runs out
            log.info("auto-rotate waits: a forecast step is held")
            return
        rotate = self.config.data.visualizer.auto_rotate
        self.renderer.visualizer_next(skip_exclusive=True, skip=rotate.skip, skip_dark=rotate.skip_dark)
