"""
Tests for the web UI and API (metarmap.web): every page renders, the API's fields, the routes that change the map,
and the view data behind the pages.
"""

import base64
import gzip
import io
import json
import os
import pathlib
import re
import struct
import subprocess
import threading
import time
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
import schedule

import metarmap.lib.colors as colors_lib
from metarmap import __version__, discovery
from metarmap import app as app_module
from metarmap.advisories import Advisories
from metarmap.app import App
from metarmap.clock import FakeClock
from metarmap.leds.strip import FakeStrip
from metarmap.models import Look, Report, SkyLayer
from metarmap.renderer import Renderer
from metarmap.settings import Airport, Settings
from metarmap.sun import SunTimes
from metarmap.tfr import Tfrs
from metarmap.traffic import Traffic
from metarmap.visualizers import advisories as advisories_vis
from metarmap.visualizers import flightcategory, rainbow, style, wind, wind_direction, windgusts
from metarmap.visualizers import tfr as tfr_vis
from metarmap.visualizers.visualizer import ICONS
from metarmap.web import api, control, create_app, icons, site, views
from metarmap.web.services import Services

AUTH = "Basic " + base64.b64encode(b"metar:map").decode()
OBS = datetime(2026, 10, 24, 17, 53, tzinfo=timezone.utc)
NOON = datetime(2026, 10, 24, 17, 0, tzinfo=timezone.utc)
SUN = {
    "dawn": NOON.replace(hour=11),
    "sunrise": NOON.replace(hour=12),
    "sunset": NOON.replace(hour=23),
    "dusk": NOON.replace(hour=23, minute=30),
}


def metar(category, **extra):
    return Report(
        **{
            "flight_category": category,
            "raw": f"METAR {category}",
            "obs_time": OBS,
            "wind_speed": 5,
            "wind_dir": "100",
            "latitude": 29.6,
            "longitude": -95.3,
            **extra,
        }
    )


class Client:
    """Calls a bottle app directly (no socket)."""

    def __init__(self, app):
        self.app = app

    def __call__(self, path, method="GET", auth=True, body=None, headers=None):
        data = json.dumps(body).encode() if body is not None else b""
        path, _, query = path.partition("?")
        environ = {
            "REQUEST_METHOD": method,
            "PATH_INFO": path,
            "QUERY_STRING": query,
            "SERVER_NAME": "test",
            "SERVER_PORT": "80",
            "SERVER_PROTOCOL": "HTTP/1.1",
            "wsgi.url_scheme": "http",
            "wsgi.input": io.BytesIO(data),
            "wsgi.errors": io.StringIO(),
            "CONTENT_LENGTH": str(len(data)),
            "CONTENT_TYPE": "application/json",
        }
        for name, value in (headers or {}).items():
            environ["HTTP_" + name.upper().replace("-", "_")] = value
        if auth is True:
            environ["HTTP_AUTHORIZATION"] = AUTH
        elif auth:
            environ["HTTP_AUTHORIZATION"] = "Basic " + base64.b64encode(auth.encode()).decode()
        status, headers = [], []

        def start_response(s, h, exc_info=None):
            status.append(s)
            headers.extend(h)

        result = self.app(environ, start_response)
        try:
            self.raw = b"".join(result)  # the body's bytes, for the binary ones (an icon mask)
        finally:
            if hasattr(result, "close"):
                result.close()  # as a WSGI server does: a static file's body is an open file
        self.headers = dict(headers)
        return int(status[0].split()[0]), self.raw.decode(errors="replace")  # binary bodies (audio) too

    def json(self, path, **kwargs):
        status, body = self(path, **kwargs)
        assert status in (200, 202), body
        assert self.headers["Content-Type"] == "application/json"
        return json.loads(body)


# ---- a whole map on fake hardware -------------------------------------------------------------------------------


@pytest.fixture
def client(make_app):
    app = make_app()
    c = Client(create_app(app, ip="10.0.0.2"))
    c.services = app
    yield c
    if app.display:
        app.display.stop()


@pytest.mark.parametrize(
    "path",
    [
        "/",
        "/metars",
        "/raw",
        "/map",
        "/debug",
        "/config",
        "/config/airports",
        "/cockpit",
        "/static/app.js",
        "/static/cockpit.js",
        "/update/progress",
    ],
)
def test_pages(client, path):
    status, body = client(path)
    assert status == 200, body


def test_raw_code_without_a_report_says_na(client):
    client.services.metars.data["KSAN"] = None
    status, body = client("/raw/KSAN")
    assert status == 200, body
    assert "<b>KSAN</b>: N/A" in body


# the exact guards in each polling script: a hidden tab asks nothing, and its return asks at once
POLL_GUARDS = {
    "map.js": [
        "if (!document.hidden) pollTimer = setTimeout(poll, POLL_MS)",
        "!document.hidden && !polling",
        "pageshow",
    ],
    "cockpit.js": ["if (!document.hidden) poll();"],
    "app.js": [
        "if (!document.hidden) timer = {id: setTimeout(pollFetch",
        "!document.hidden && !fetching",
        "pageshow",
        "if (checkingVersion || document.hidden) return;",
    ],
}


@pytest.mark.parametrize("script", sorted(POLL_GUARDS))
def test_polling_scripts_pause_while_the_tab_is_hidden(client, script):
    # the polls are browser code the tests can't run: check each script's guards (the pages' comments say why)
    body = client(f"/static/{script}")[1]
    body = body if isinstance(body, str) else body.decode()
    for guard in POLL_GUARDS[script]:
        assert guard in body, guard


def test_config_needs_a_login(client):
    for path in ("/config", "/config/airports", "/config/edit/display_screen.delay/7", "/update/progress"):
        assert client(path, auth=False)[0] == 401


def test_pages_show_the_version(client):
    assert f"10.0.0.2 · v{__version__}" in client("/")[1]


def test_visualizer_routes(client):
    renderer = client.services.renderer
    assert client("/visualizer/next")[0] == 200
    assert renderer.visualizer[0] == 1
    assert client("/visualizer/previous")[0] == 200
    assert renderer.visualizer[0] == 0
    assert client("/visualizer/3")[0] == 200
    assert renderer.visualizer[0] == 3
    assert client("/visualizer/precipitation")[0] == 200  # by id
    assert renderer.visualizer[1].id == "precipitation"
    for unknown in ("nope", "99"):
        assert client(f"/visualizer/{unknown}")[0] == 404
    assert renderer.visualizer[1].id == "precipitation"


def vis_buttons(body):
    """The `.vis-opt` buttons of a page, as {visualizer id: its class}."""
    found = re.findall(r'<button class="(vis-opt[^"]*)"[^>]*data-id="([^"]+)"[^>]*>.*?</button>', body, re.S)
    return {vid: cls for cls, vid in found}


def test_home_page_visualizer_buttons_choose_by_id(client):
    client.services.config.data.visualizer.auto_rotate.skip = ["wind"]
    body = client("/")[1]
    assert 'data-call="/visualizer/flight_category" data-then="home"' in body
    assert 'data-call="/visualizer/wind_direction"' in body
    assert 'class="chip" type="button" aria-pressed' not in body
    assert '<symbol id="vi-plane"' in body
    buttons = vis_buttons(body)
    assert buttons["flight_category"] == "vis-opt on"
    assert buttons["wind"] == "vis-opt skipped"
    assert buttons["wind_gusts"] == "vis-opt"
    assert re.search(r'<button class="vis-opt on"[^>]*aria-pressed="true"[^>]*data-id="flight_category"', body)
    assert re.search(r'<button class="vis-opt skipped"[^>]*aria-pressed="false"[^>]*data-id="wind"', body)
    assert (
        '<use href="#vi-plane"/></svg><span class="nm">Flight Category</span><span class="tag">skipped</span>' in body
    )


def test_visualizer_buttons_are_the_same_on_home_map_and_cockpit(client):
    client.services.config.data.visualizer.auto_rotate.skip = ["wind"]
    pages = {path: client(path)[1] for path in ("/", "/map", "/cockpit")}
    marks = {path: vis_buttons(body) for path, body in pages.items()}
    assert len(marks["/"]) == len(client.services.renderer.visualizers)
    assert marks["/"] == marks["/map"] == marks["/cockpit"]

    # one markup: the Home page's only differ by data-call/data-then
    def plain(body):
        found = re.findall(r'<button class="vis-opt.*?</button>', body, re.S)
        return [re.sub(r' data-call="[^"]*" data-then="[^"]*"', "", b) for b in found]

    assert plain(pages["/"]) == plain(pages["/map"]) == plain(pages["/cockpit"])
    assert 'data-call="/visualizer/wind"' not in pages["/map"]
    assert 'id="vis-choices"' not in pages["/"]


def test_default_visualizer_by_id_or_number(client):
    config = client.services.config
    assert client("/config/edit/visualizer.active/wind")[0] == 200
    assert config.data.visualizer.active == "wind"
    assert client("/config/edit/visualizer.active/3")[0] == 200  # Home Assistant before ids sends the number
    assert config.data.visualizer.active == "wind_direction"
    assert client("/config/edit/visualizer.active/nope")[0] == 400
    assert '<option value="wind_direction" selected>Wind Direction</option>' in client("/config")[1]
    assert client.json("/api/status", auth=False)["config"]["visualizer.active"] == "wind_direction"


def test_brightness(client):
    assert client("/brightness/0.3")[0] == 200
    assert client.services.renderer.pixels().brightness == 0.3


def test_micro_shows_on_the_config_page(client):
    body = client("/config")[1]
    assert 'data-key="display_screen.shows"' in body and '<option value="airports" selected>Airports</option>' in body
    assert client("/config/edit/display_screen.shows/visualizer")[0] == 200
    assert client.services.config.data.display_screen.shows == "visualizer"
    assert '<option value="visualizer" selected>Visualizer</option>' in client("/config")[1]
    assert client("/config/edit/display_screen.shows/both")[0] == 400


def test_config_edit(client):
    assert client("/config/edit/display_screen.delay/7")[0] == 200
    assert client.services.config.data.display_screen.delay == 7
    assert client("/config/edit/no.such/1")[0] == 400
    assert client("/config/edit/display_screen.delay/soon")[0] == 400


def test_traffic_settings(client):
    assert client("/config/edit/geo.map.traffic_seconds/10")[0] == 200
    assert client.services.config.data.geo.map.traffic_seconds == 10
    for seconds in ("1", "0.5", "61", "fast"):  # adsb.fi allows one request a second; 2 s at least
        assert client(f"/config/edit/geo.map.traffic_seconds/{seconds}")[0] == 400
    assert client.services.config.data.geo.map.traffic_seconds == 10
    assert client("/config/edit/geo.map.traffic_ground/true")[0] == 200
    assert client.services.config.data.geo.map.traffic_ground is True
    assert 'data-key="geo.map.traffic_seconds"' in client("/config")[1]


def test_api_traffic(client):
    calls = []

    def get(url, **kwargs):
        calls.append(url)
        return SimpleNamespace(
            status_code=200,
            raise_for_status=lambda: None,
            json=lambda: {
                "ac": [
                    {"hex": "a0822c", "flight": "UCA4878 ", "alt_baro": 2450, "lat": 30.0, "lon": -95.5, "seen_pos": 1}
                ]
            },
        )

    # the fake map fetched no METARs, so it doesn't know where its airports are
    client.services.traffic = Traffic(
        lambda: client.services.config.data.geo.map, lambda: [(29.65, -95.28)], get=get, spawn=lambda work: None
    )
    traffic = client.json("/api/traffic")
    assert [a["flight"] for a in traffic["aircraft"]] == ["UCA4878"]
    assert traffic["source"]["name"] == "adsb.fi"
    client.json("/api/traffic")
    assert len(calls) == 1  # the second page gets the same fetch


def test_api_traffic_without_it(services):
    assert api.traffic(services) is None


def test_api_traffic_follows_the_view(client):
    urls = []

    def get(url, **kwargs):
        urls.append(url)
        return SimpleNamespace(status_code=200, raise_for_status=lambda: None, json=lambda: {"ac": []})

    client.services.traffic = Traffic(lambda: client.services.config.data.geo.map, lambda: [], get=get)
    traffic = client.json("/api/traffic?lat=40.7128&lon=-74.006&nm=60")
    assert traffic["center"] == [40.75, -74.0] and traffic["too_wide"] is False
    assert client.json("/api/traffic?lat=39&lon=-98&nm=1000")["too_wide"] is True
    assert len(urls) == 1


def test_api_traffic_covers_a_wide_view_with_several_circles(client):
    urls = []

    def get(url, **kwargs):
        urls.append(url)
        return SimpleNamespace(status_code=200, raise_for_status=lambda: None, json=lambda: {"ac": []})

    client.services.traffic = Traffic(
        lambda: client.services.config.data.geo.map, lambda: [], get=get, spawn=lambda work: None
    )
    traffic = client.json("/api/traffic?lat=39&lon=-98&nm=480&dlat=5&dlon=8")
    assert traffic["too_wide"] is False and traffic["max_view"] == 500
    assert len(traffic["circles"]) >= 4 and traffic["loading"] is True
    assert len(urls) == 1  # the others in the background (not run here)


@pytest.mark.parametrize(
    "query",
    [
        "lat=40",
        "lat=40&lon=-74",
        "lat=x&lon=-74&nm=60",
        "lat=95&lon=-74&nm=60",
        "lat=40&lon=-74&nm=0",
        "lat=40&lon=-74&nm=nan",
        "lat=40&lon=-74&nm=400&dlat=4",
        "dlon=8",
        "lat=40&lon=-74&nm=400&dlat=x&dlon=8",
        "lat=40&lon=-74&nm=400&dlat=0&dlon=8",
        "lat=40&lon=-74&nm=400&dlat=4&dlon=200",
        "lat=40&lon=-74&nm=400&dlat=nan&dlon=8",
        "lat=40&lon=-74&nm=400&dlat=4&dlon=inf",
    ],
)
def test_api_traffic_refuses_a_bad_view(client, query):
    client.services.traffic = Traffic(lambda: client.services.config.data.geo.map, lambda: [])
    status, _ = client(f"/api/traffic?{query}")
    assert status == 400


def test_api_traffic_is_gzipped_when_asked(client):
    client.services.traffic = Traffic(
        lambda: client.services.config.data.geo.map,
        lambda: [],
        get=lambda url, **kwargs: SimpleNamespace(
            status_code=200, raise_for_status=lambda: None, json=lambda: {"ac": []}
        ),
    )
    status, _ = client("/api/traffic?lat=40&lon=-74&nm=60", headers={"Accept-Encoding": "gzip"})
    assert status == 200 and client.headers["Content-Encoding"] == "gzip"
    assert json.loads(gzip.decompress(client.raw))["too_wide"] is False


def test_api_traffic_is_plain_without_the_header(client):
    client.services.traffic = Traffic(
        lambda: client.services.config.data.geo.map,
        lambda: [],
        get=lambda url, **kwargs: SimpleNamespace(
            status_code=200, raise_for_status=lambda: None, json=lambda: {"ac": []}
        ),
    )
    status, body = client("/api/traffic?lat=40&lon=-74&nm=60")
    assert status == 200 and "Content-Encoding" not in client.headers and json.loads(body)["too_wide"] is False


def test_api_advisories(client):
    def get(url, **kwargs):
        if "gairmet" in url:
            data = [
                {
                    "hazard": "IFR",
                    "geometryType": "AREA",
                    "product": "SIERRA",
                    "base": None,
                    "top": None,
                    "validTime": "2026-11-02T00:00:00.000Z",
                    "expireTime": None,
                    "due_to": "CIG BLW 010",
                    "coords": [{"lat": "29", "lon": "-96"}, {"lat": "29", "lon": "-94"}, {"lat": "31", "lon": "-95"}],
                }
            ]
        else:
            data = [
                {
                    "hazard": "CONV",
                    "base": None,
                    "top": 45000,
                    "validTimeFrom": None,
                    "validTimeTo": None,
                    "coords": [{"lat": 29, "lon": -96}, {"lat": 29, "lon": -94}, {"lat": 31, "lon": -95}],
                }
            ]
        return SimpleNamespace(status_code=200, raise_for_status=lambda: None, json=lambda: data)

    client.services.advisories = Advisories(get=get)
    assert client.json("/api/advisories")["areas"] == []  # before the first fetch
    client.services.advisories.fetch()
    state = client.json("/api/advisories")
    assert [(a["kind"], a["hazard"], a["color"]) for a in state["areas"]] == [
        ("SIGMET", "CONV", advisories_vis.css("CONV", "SIGMET")),
        ("AIRMET", "IFR", advisories_vis.css("IFR")),
    ]
    assert state["areas"][1]["coords"][0] == [29.0, -96.0]
    assert state["airmet"]["error"] is None and state["sigmet"]["fetched"] is not None


def test_api_tfrs(client):
    detail = (
        "<XNOTAM-Update><TFRAreaGroup><aseTFRArea><txtName>Area A</txtName>"
        "<codeDistVerLower>HEI</codeDistVerLower><valDistVerLower>0</valDistVerLower>"
        "<uomDistVerLower>FT</uomDistVerLower><codeDistVerUpper>ALT</codeDistVerUpper>"
        "<valDistVerUpper>3000</valDistVerUpper><uomDistVerUpper>FT</uomDistVerUpper></aseTFRArea>"
        "<abdMergedArea><Avx><geoLat>29.90000000N</geoLat><geoLong>095.40000000W</geoLong></Avx>"
        "<Avx><geoLat>29.90000000N</geoLat><geoLong>095.30000000W</geoLong></Avx>"
        "<Avx><geoLat>30.00000000N</geoLat><geoLong>095.30000000W</geoLong></Avx></abdMergedArea>"
        "</TFRAreaGroup></XNOTAM-Update>"
    )

    def get(url, **kwargs):
        if url.endswith("exportTfrList"):
            return SimpleNamespace(
                raise_for_status=lambda: None,
                json=lambda: [{"notam_id": "6/4313", "type": "VIP", "description": "HOUSTON, TX"}],
            )
        return SimpleNamespace(raise_for_status=lambda: None, text=detail)

    client.services.tfrs = Tfrs(get=get, sleep=lambda s: None)
    assert client.json("/api/tfrs")["areas"] == []  # before the first fetch
    client.services.tfrs.fetch()
    (area,) = client.json("/api/tfrs")["areas"]
    assert (area["notam"], area["type"], area["color"]) == ("6/4313", "VIP", tfr_vis.css("VIP"))
    assert area["ceiling"] == 3000 and area["until"] is None and area["upcoming"] is False


def test_api_tfrs_without_them(services):
    assert api.tfrs(services) is None


def test_tfr_nearby_setting(client):
    assert 'data-key="tfr.nearby_nm"' in client("/config")[1]
    assert client("/config/edit/tfr.nearby_nm/20")[0] == 200
    assert client.services.config.data.tfr.nearby_nm == 20
    for bad in ("-1", "51", "far"):
        assert client(f"/config/edit/tfr.nearby_nm/{bad}")[0] == 400
    assert client.services.config.data.tfr.nearby_nm == 20


def test_api_advisories_without_them(services):
    assert api.advisories(services) is None


def test_live_says_when_the_map_draws_the_advisory_areas(client):
    renderer = client.services.renderer
    assert client.json("/api/live")["visualizer"]["areas"] is None
    renderer.visualizer = "advisories"
    assert client.json("/api/live")["visualizer"]["areas"] == "advisories"
    renderer.visualizer = "tfr"
    assert client.json("/api/live")["visualizer"]["areas"] == "tfrs"


def test_led_pin_and_order(client):
    def led():
        return client.services.config.data.led  # a save reads config.json back, so look it up each time

    assert client("/config/edit/led.pin/12")[0] == 200
    assert client("/config/edit/led.order/RGB")[0] == 200
    assert (led().pin, led().order) == (12, "RGB")
    assert client("/config/edit/led.pin/4")[0] == 400  # not a pin the NeoPixel library can drive
    assert client("/config/edit/led.order/BRG")[0] == 400
    assert (led().pin, led().order) == (12, "RGB")
    body = client("/config")[1]
    assert '<option value="12" selected>GPIO 12</option>' in body
    assert '<option value="RGB" selected>RGB</option>' in body


def test_missing_data_blink(client):
    def blink():
        return client.services.config.data.visualizer.missing_data_blink

    assert blink() is True
    assert client.json("/api/status", auth=False)["config"]["visualizer.missing_data_blink"] is True
    assert client("/config/edit/visualizer.missing_data_blink/false")[0] == 200
    assert blink() is False
    assert client.json("/api/status", auth=False)["config"]["visualizer.missing_data_blink"] is False
    assert 'data-key="visualizer.missing_data_blink"' in client("/config")[1]


def test_estimated_category_breathing(client):
    def breathing():
        return client.services.config.data.visualizer.estimated_category_breathing

    assert breathing() is True
    assert client.json("/api/status", auth=False)["config"]["visualizer.estimated_category_breathing"] is True
    assert client("/config/edit/visualizer.estimated_category_breathing/false")[0] == 200
    assert breathing() is False
    assert client.json("/api/status", auth=False)["config"]["visualizer.estimated_category_breathing"] is False
    assert 'data-key="visualizer.estimated_category_breathing"' in client("/config")[1]


def test_quiet_hours(client):
    def quiet():
        return client.services.config.data.led.quiet_hours

    assert client("/config/edit/led.quiet_hours.start/22:30")[0] == 200
    assert client("/config/edit/led.quiet_hours.start/7:00")[0] == 400
    assert client("/config/edit/led.quiet_hours.enabled/true")[0] == 200
    assert (quiet().enabled, quiet().start, quiet().end) == (True, "22:30", "05:00")
    config = client.json("/api/status", auth=False)["config"]
    assert (config["led.quiet_hours.enabled"], config["led.quiet_hours.start"]) == (True, "22:30")
    assert 'data-key="led.quiet_hours.start"' in client("/config")[1]


def test_lightning_color(client):
    def color():
        return client.services.config.data.lightning.color

    assert color() == "yellow"
    assert client("/config/edit/lightning.color/white")[0] == 200
    assert color() == "white"
    assert client("/config/edit/lightning.color/purple")[0] == 400
    assert client("/config/edit/lightning.color/%23ffffff")[0] == 400  # a name, not a hex color
    assert color() == "white"
    assert client.json("/api/status", auth=False)["config"]["lightning.color"] == "white"
    assert '<option value="white" selected>White</option>' in client("/config")[1]


def test_lightning_forecast(client):
    def forecast():
        return client.services.config.data.lightning.forecast

    assert forecast() is False
    assert client.json("/api/status", auth=False)["config"]["lightning.forecast"] is False
    assert client("/config/edit/lightning.forecast/true")[0] == 200
    assert forecast() is True
    assert client("/config/edit/lightning.forecast/maybe")[0] == 400
    assert client.json("/api/status", auth=False)["config"]["lightning.forecast"] is True


def test_config_tabs(client):
    body = client("/config")[1]
    tabs = re.findall(r'<a class="tab" href="([^"]+)" data-tab="(\w+)"', body)
    assert tabs == [
        ("#physical", "physical"),
        ("#visualizers", "visualizers"),
        ("/config/airports", "airports"),
        ("#map", "map"),
        ("#system", "system"),
    ]
    assert re.findall(r'data-panel="(\w+)"( hidden)?>', body) == [
        ("physical", ""),
        ("visualizers", " hidden"),
        ("map", " hidden"),
        ("system", " hidden"),
    ]
    panel = body[body.index('data-panel="physical"') : body.index('data-panel="visualizers"')]
    assert "<h2>Chart pixels</h2>" in panel and "<h2>Micro</h2>" in panel  # the OLED screen
    assert "<h2>Web map</h2>" in body and 'class="subnav"' not in body

    airports = client("/config/airports")[1]
    tabs = re.findall(r'<a class="tab" href="([^"]+)" data-tab="(\w+)"( aria-current="page")?', airports)
    assert tabs[0] == ("/config#physical", "physical", "") and tabs[2] == (
        "/config/airports",
        "airports",
        ' aria-current="page"',
    )


def test_airport_edit_restarts_the_display(client):
    app = client.services
    app.display.start()
    old_thread = app.display._thread
    code = app.config.airports[1].code
    status, _ = client(f"/config/airports/edit/prop/{code}/display/true")
    assert status == 303 and client.headers["Location"].endswith("/config/airports")
    assert app.config.airports[1].display is True
    assert app.display._thread is not old_thread and app.display.is_alive()  # restarted, for the new airports


def test_airports_page(client):
    app = client.services
    body = client("/config/airports")[1]
    assert body.count('data-field="code"') == app.config.data.led.count
    assert "50 pixels in the order they're wired: 50 with an airport." in body
    client("/config/edit/led.count/52")
    client("/config/airports/0/code/-")
    assert "52 pixels in the order they're wired: 49 with an airport, 3 without." in client("/config/airports")[1]
    assert 'id="restart-banner" role="status" hidden' in body


def test_auto_rotate_changes_without_a_restart(client):
    scheduler = client.services.scheduler
    assert not scheduler.get_jobs("rotate_visualizer")
    assert client("/config/edit/visualizer.auto_rotate.enabled/true")[0] == 200
    (job,) = scheduler.get_jobs("rotate_visualizer")
    assert job.interval == client.services.config.data.visualizer.auto_rotate.delay_seconds
    assert client("/config/edit/visualizer.auto_rotate.delay_seconds/20")[0] == 200
    assert [j.interval for j in scheduler.get_jobs("rotate_visualizer")] == [20]
    assert client("/config/edit/visualizer.auto_rotate.enabled/false")[0] == 200
    assert not scheduler.get_jobs("rotate_visualizer")
    body = client("/config")[1]
    assert 'data-key="visualizer.auto_rotate.enabled"' in body
    assert 'data-key="visualizer.auto_rotate.enabled" data-restart' not in body.replace(" checked", "")


def test_brightness_levels_apply_without_a_restart(client, monkeypatch):
    app = client.services
    monkeypatch.setattr(app.renderer, "scheduled_level", lambda: "normal")  # daytime, whatever time the test runs
    monkeypatch.setattr(app.renderer, "brightness_for", lambda now: app.config.data.led.brightness.normal)
    assert client("/config/edit/led.brightness.normal/0.3")[0] == 200
    assert app.renderer.pixels().brightness == 0.3  # the level in use: right away
    assert client("/config/edit/led.brightness.off/0.02")[0] == 200
    assert app.renderer.pixels().brightness == 0.3  # night's level: at dusk
    assert app.config.data.led.brightness.off == 0.02
    body = client("/config")[1]
    assert 'data-key="led.brightness.normal" data-label="led-brightness-normal-val" data-format="pct">' in body
    assert 'data-key="led.brightness.' in body and "Brightness levels load at midnight" not in body
    assert not re.search(r'data-key="led\.brightness\.[^"]*"[^>]*data-restart', body)


def test_turning_on_the_test_pattern_runs_it(client, monkeypatch):
    app = client.services
    ran = threading.Event()
    monkeypatch.setattr(app.renderer, "test_pattern", ran.set)
    assert client("/config/edit/led.inittest/false")[0] == 200
    assert not ran.wait(0.2)  # turning it off doesn't
    assert client("/config/edit/led.inittest/true")[0] == 200
    assert ran.wait(5)


def test_play_the_startup_sequence_now(client, monkeypatch):
    app = client.services
    ran = threading.Event()
    monkeypatch.setattr(app.renderer, "test_pattern", ran.set)
    app.config.edit("led.inittest", "false")
    assert client("/led/init_sequence/play")[0] == 200
    assert ran.wait(5)  # whether or not it plays at startup


def test_the_startup_sequence_on_the_config_page(client):
    body = client("/config")[1]
    assert 'data-key="led.init_sequence"' in body and '<option value="radar">Radar sweep</option>' in body
    assert '<option value="comet" selected>Comet</option>' in body
    assert 'data-key="led.init_sweep_from"' in body and '<option value="W" selected>West to east</option>' in body
    assert 'data-call="/led/init_sequence/play"' in body
    assert client("/config/edit/led.init_sequence/spiral")[0] == 400
    assert client("/config/edit/led.init_sweep_from/up")[0] == 400


def test_config_groups_show_under_their_switch(client):
    """Settings nested under a switch (or a select's value) are drawn hidden while it's off."""
    app = client.services
    body = client("/config")[1]
    assert body.count("<div") == body.count("</div>")  # the groups are closed where they should be
    assert '<div class="sub" data-when="led-inittest">' in body  # on in the repo's config.json
    assert '<div class="sub" data-when="led-init-sequence" data-when-value="sweep" hidden>' in body  # Comet
    assert '<div class="sub" data-when="led-quiet_hours-enabled" hidden>' in body
    assert '<div class="sub" data-when="display_screen-shows" data-when-value="airports">' in body
    for key in ("led.inittest", "led.quiet_hours.enabled", "display_screen.enabled", "lightning.animation"):
        app.config.edit(key, "false")
    app.config.edit("visualizer.auto_rotate.enabled", "true")
    app.config.edit("led.init_sequence", "sweep")
    body = client("/config")[1]
    assert '<div class="sub" data-when="led-inittest" hidden>' in body
    assert '<div class="sub" data-when="led-init-sequence" data-when-value="sweep">' in body
    assert '<div class="sub" data-when="display_screen-enabled" hidden>' in body
    assert '<div class="sub" data-when="lightning-animation" hidden>' in body
    assert '<div class="sub" data-when="visualizer-auto_rotate-enabled">' in body
    # every group's switch or select is on the page
    for when in re.findall(r'data-when="([^"]+)"', body):
        assert f'id="{when}"' in body, when


def test_choose_visualizers_for_auto_rotate(client):
    app = client.services
    body = client("/config")[1]
    assert 'data-rotate="wind" checked' in body and 'data-rotate="flight_category" checked' in body
    assert 'data-rotate="rainbow"' not in body  # exclusive ones are never in the rotation
    assert 'data-rotate="precipitation" checked' in body
    assert "Rainbow and Chase are always left out" in body

    # (the paths are as the server decodes them); ids, as the page sends them
    assert client('/config/edit/visualizer.auto_rotate.skip/["wind","wind_gusts"]')[0] == 200
    assert app.config.data.visualizer.auto_rotate.skip == ["wind", "wind_gusts"]
    body = client("/config")[1]
    assert 'data-rotate="wind" checked' not in body and 'data-rotate="wind"' in body
    assert client.json("/api/status", auth=False)["config"]["visualizer.auto_rotate.skip"] == ["wind", "wind_gusts"]

    # names, as API.md showed them before ids, are saved as ids
    assert client('/config/edit/visualizer.auto_rotate.skip/["Wind Direction"]')[0] == 200
    assert app.config.data.visualizer.auto_rotate.skip == ["wind_direction"]
    assert client('/config/edit/visualizer.auto_rotate.skip/["Nope"]')[0] == 400

    assert client("/config/edit/visualizer.auto_rotate.skip/[]")[0] == 200  # [] = leave none out
    assert app.config.data.visualizer.auto_rotate.skip == []
    assert client("/config/edit/visualizer.auto_rotate.skip/Wind")[0] == 400  # a list, not a name


def test_set_move_and_count_airports(client, monkeypatch):
    app = client.services
    fetched = threading.Event()
    monkeypatch.setattr(app.metars, "fetch", fetched.set)
    first, second = app.config.airports[0].code, app.config.airports[1].code

    assert client("/config/airports/0/code/kdwh")[0] == 303
    assert app.config.airports[0].code == "KDWH"
    assert fetched.wait(5)  # a new code gets its METAR right away, in the background
    assert client("/config/airports/0/name/Hooks Memorial")  # as the server decodes it[0] == 303
    assert app.config.airports[0].name == "Hooks Memorial"
    assert client("/config/airports/1/display/true")[0] == 303 and app.config.airports[1].display is True

    assert client("/config/airports/move/1/0")[0] == 303
    assert [a.code for a in app.config.airports[:2]] == [second, "KDWH"]

    assert client("/config/edit/led.count/3")[0] == 200
    assert len(app.config.airports) == 3
    # the in-memory strip changes length now: no restart
    assert len(app.renderer.pixels()) == 3 and len(app.renderer.looks) == 3
    assert 'id="restart-banner" role="status" hidden' in client("/config/airports")[1]
    assert first != second


def test_virtual_airports_page(client):
    app = client.services
    assert client("/config/edit/led.virtual_count/2")[0] == 200
    assert client("/config/airports/50/code/KDWH")[0] == 303
    assert client("/config/airports/50/display/true")[0] == 303  # on the OLED too, with its code in a dashed box
    body = client("/config/airports")[1]
    assert "50 pixels in the order they're wired and 2 virtual airports: 51 with an airport, 1 without." in body
    assert body.count('class="ap-divider"') == 1 and body.count('<span class="tag">virtual</span>') == 2
    assert 'data-led="50" data-field="display" checked>' in body
    assert 'data-led="51" data-field="display" disabled>' in body  # no airport yet
    assert 'id="led-count" class="led-count" type="number" inputmode="numeric" min="0" max="998"' in body
    # the virtual airports get looks for the web map but no animation: one per distinct look of the 50 LEDs
    looks = app.renderer.looks
    assert len(looks) == 52 and len(app.renderer.animations) == len(set(looks[:50]))
    assert sum(len(a.pixel_object) for a in app.renderer.animations) == 50

    assert client("/config/edit/led.count/3")[0] == 200  # the virtual airports stay, after the strip
    assert [a.code for a in app.config.airports[3:]] == ["KDWH", ""]
    assert client("/config/edit/led.virtual_count/998")[0] == 400  # 1000 airports at most, with the LEDs


def test_led_count_on_a_strip_that_cant_resize(client):
    """A NeoPixel strip's length is fixed when it opens: the new count waits for a restart."""
    app = client.services

    class FixedStrip(FakeStrip):
        resize = None

    app.renderer._pixels = FixedStrip(len(app.renderer.pixels()))
    assert client("/config/edit/led.count/3")[0] == 200
    assert len(app.renderer.pixels()) == 50
    assert "the new number takes effect after the Chart restarts" in client("/config/airports")[1]


@pytest.mark.parametrize(
    "path, status",
    [
        ("/config/airports/0/code/NOT-AN-AIRPORT", 400),
        ("/config/airports/0/colour/red", 400),
        ("/config/airports/999/code/KDWH", 404),
        ("/config/airports/move/0/999", 404),
        ("/config/airports/edit/KXXX/KDWH", 404),
        ("/config/edit/led.count/-1", 400),
    ],
)
def test_bad_airport_edits(client, path, status):
    before = list(client.services.config.airports)
    assert client(path)[0] == status
    assert client.services.config.airports == before


def test_led_changes_show_right_away(client):
    app = client.services
    app.metars.data = {"KDWH": metar("LIFR")}
    client("/config/airports/2/code/KDWH")
    assert app.renderer.looks[2] == Look.solid(flightcategory.COLORS["LIFR"])


def test_fetch(client, monkeypatch):
    app = client.services
    code = app.config.airports[0].code
    monkeypatch.setattr(app.metars, "fetch", lambda: setattr(app.metars, "data", {code: metar("IFR")}))
    (job,) = app.scheduler.get_jobs("fetch")
    job.next_run = datetime.now() + timedelta(seconds=30)  # the regular fetch nearly due
    assert client("/fetch")[0] == 200
    assert app.renderer.looks[0] == Look.solid(flightcategory.COLORS["IFR"])
    (job,) = app.scheduler.get_jobs("fetch")
    assert (job.next_run - datetime.now()).total_seconds() >= 595  # a whole 10 minutes from the fetch by hand


def test_fetch_while_a_fetch_is_stuck_is_a_503(client, monkeypatch):
    """GET /fetch waits FETCH_WAIT_SECONDS for a fetch under way, then says so instead of answering as if it worked."""
    from metarmap import feeds as feeds_module

    app = client.services
    monkeypatch.setattr(feeds_module, "FETCH_WAIT_SECONDS", 0.01)
    monkeypatch.setattr(app.metars, "fetch", lambda: pytest.fail("fetched alongside the fetch under way"))
    (job,) = app.scheduler.get_jobs("fetch")
    due = job.next_run
    with app.feeds.fetching:  # a fetch under way
        status, body = client("/fetch")
    assert status == 503 and "A METAR fetch is already running" in body
    assert app.scheduler.get_jobs("fetch")[0].next_run == due  # the regular fetch stays where it was


def test_fetch_that_fails_is_a_500(client, monkeypatch, caplog):
    """A fetch by hand that raises says why, as before the fetch moved to a thread, and leaves nothing held."""
    app = client.services
    monkeypatch.setattr(app.metars, "fetch", lambda: (_ for _ in ()).throw(RuntimeError("boom")))
    (job,) = app.scheduler.get_jobs("fetch")
    due = job.next_run
    status, body = client("/fetch")
    assert status == 500 and "The METAR fetch failed: boom" in body
    assert "METAR fetch failed: boom" in caplog.text  # logged
    assert not app.feeds.fetching.locked()
    assert app.scheduler.get_jobs("fetch")[0].next_run == due  # the regular fetch stays where it was
    monkeypatch.setattr(app.metars, "fetch", lambda: True)
    assert client("/fetch")[0] == 200  # and the next one works


def test_fetch_that_fails_on_a_file_doesnt_say_where(client, monkeypatch):
    """/fetch needs no login: an OSError's text (a path, an errno) stays in the log."""
    app = client.services
    error = PermissionError(13, "Permission denied", "/home/pi/metarmap2/config.json")
    monkeypatch.setattr(app.metars, "fetch", lambda: (_ for _ in ()).throw(error))
    status, body = client("/fetch")
    assert status == 500 and "The METAR fetch failed (see the Chart" in body
    assert "config.json" not in body and "Permission denied" not in body
    assert not app.feeds.fetching.locked()


def test_live_says_when_the_next_fetch_is(client):
    f = client.json("/api/live")["fetch"]
    assert f["seconds"] == 600 and f["next"] > time.time() + 590


def test_the_fetch_button_has_a_countdown(client):
    page = client("/")[1]
    assert 'id="fetch-ring"' in page and 'id="fetch-time"' in page


# ---- the Services protocol: the web layer needs only these members of the map ------------------------------------


def test_app_satisfies_the_services_members(services):
    for name in Services.__annotations__:
        assert hasattr(services, name), name
    for name in ("refetch_metars", "schedule_fetch", "next_fetch", "next_rotation"):
        assert callable(getattr(services, name))


def test_services_lists_everything_the_web_code_uses():
    web = pathlib.Path(app_module.__file__).parent / "web"
    used = {m for path in web.glob("*.py") for m in re.findall(r"\bservices\.(\w+)", path.read_text())}
    assert (
        used - set(Services.__annotations__) - {"refetch_metars", "schedule_fetch", "next_fetch", "next_rotation"}
        == set()
    )


def test_the_schedules_come_from_services_not_from_the_app_module():
    rotation = SimpleNamespace(
        config=SimpleNamespace(
            data=SimpleNamespace(
                visualizer=SimpleNamespace(auto_rotate=SimpleNamespace(enabled=True, delay_seconds=30, skip=[]))
            )
        ),
        next_rotation=lambda: 123.0,
        next_fetch=lambda: {"next": 1.0, "seconds": 600, "fetched": None},
    )
    assert api.auto_rotate(rotation) == {"enabled": True, "seconds": 30, "next": 123.0, "skip": []}
    assert api.fetch_schedule(rotation)["seconds"] == 600


def test_fetch_by_hand_asks_services_to_refetch_and_reschedule(monkeypatch):
    calls = []
    fake = SimpleNamespace(
        refetch_metars=lambda: calls.append("refetch") or True, schedule_fetch=lambda: calls.append("schedule")
    )
    monkeypatch.setattr(control.pages, "index", lambda services, site: "home")
    routes = control.SystemRoutes(None, None, fake, None)
    assert routes.fetch() == "home"
    assert calls == ["refetch", "schedule"]


# ---- the API, against fake services with known data ----------------------------------------------------------


@pytest.fixture
def services():
    settings = Settings()
    settings.airports = [
        Airport(code="KHOU", name="Hobby", display=True),
        Airport(),
        Airport(code="KIAH"),
        Airport(code="KDKR", name="Crockett"),
    ]
    config = SimpleNamespace(data=settings, airports=settings.airports)
    data = {"KHOU": metar("VFR", lightning=True), "KIAH": metar("IFR"), "KDKR": None}
    metars = SimpleNamespace(
        data=data,
        lastFetchTime=datetime(2026, 10, 24, 12, 55),
        missing_stations=lambda: ["KDKR"],
        position=lambda code: None,
    )
    sun = SunTimes("Houston", SUN)
    renderer = Renderer(FakeStrip(4), metars, config, [flightcategory.VISUALIZER, rainbow.VISUALIZER], sun)
    display = SimpleNamespace(screen={"kind": "message", "title": "MAP"}, on=True)
    # a map without the update check, traffic, advisories or TFRs
    return App(config, sun, metars, renderer, display, schedule.Scheduler())


def test_status(services):
    status = api.status(services, "10.0.0.2")
    assert status["version"] == __version__ and status["ip"] == "10.0.0.2"
    assert status["visualizer"]["active"] == 0 and status["visualizer"]["name"] == "Flight Category"
    assert status["visualizer"]["id"] == "flight_category"
    assert [v["name"] for v in status["visualizers"]] == ["Flight Category", "Rainbow"]
    assert [(v["index"], v["id"]) for v in status["visualizers"]] == [(0, "flight_category"), (1, "rainbow")]
    assert status["visualizers"][1]["exclusive"] is True
    assert [(v["shortName"], v["icon"]) for v in status["visualizers"]] == [
        ("Flight Cat", "plane"),
        ("Rainbow", "rainbow"),
    ]
    assert (status["visualizer"]["shortName"], status["visualizer"]["icon"]) == ("Flight Cat", "plane")
    assert status["config"]["display_screen.delay"] == 5.0
    assert status["config"]["display_screen.shows"] == "airports"
    assert status["suntimes"]["dawn"] == SUN["dawn"].isoformat()
    assert status["lastFetchTime"] == "2026-10-24T12:55:00"
    assert status["missingStations"] == ["KDKR"]
    # LEDs with no airport are skipped, but the others keep their LED number
    assert [(a["code"], a["pixel"]) for a in status["airports"]] == [("KHOU", 0), ("KIAH", 2), ("KDKR", 3)]
    khou = status["airports"][0]
    assert khou["text"] == "Hobby" and khou["flightCategory"] == "VFR" and khou["lightning"] is True
    assert khou["obsTime"] == OBS.isoformat()
    assert status["airports"][2]["flightCategory"] is None
    json.dumps(status)


def test_live(services):
    live = api.live(services, now=123.0)
    assert live["now"] == 123.0
    assert [(led["code"], led["pixel"]) for led in live["leds"]] == [("KHOU", 0), ("KIAH", 2), ("KDKR", 3)]
    assert live["leds"][1]["look"] == Look.solid(flightcategory.COLORS["IFR"]).to_dict()
    assert live["leds"][1]["lat"] == 29.6
    assert live["leds"][2]["look"]["effect"] == "off"  # no report
    assert live["strip"] is None
    # KHOU's lightning flicker is a cycle: each color once, plus [colorIndex, frames] runs over one loop
    cycle = live["leds"][0]["look"]
    assert cycle["effect"] == "cycle" and set(cycle) == {"effect", "colors", "runs", "step"}
    assert cycle["colors"] == [colors_lib.to_css(style.LIGHTNING), colors_lib.to_css(flightcategory.COLORS["VFR"])]
    assert cycle["runs"][:3] == [[0, 3], [1, 2], [0, 3]]
    assert sum(n for _, n in cycle["runs"]) == 80  # 4 s of 0.05 s frames
    json.dumps(live)
    assert live["quiet"] is False  # quiet hours are off
    assert (live["visualizer"]["shortName"], live["visualizer"]["icon"]) == ("Flight Cat", "plane")
    assert live["display"] == {"enabled": True, "on": True, "screen": {"kind": "message", "title": "MAP"}}
    services.config.data.display_screen.enabled = False
    assert api.live(services)["display"] == {"enabled": False, "on": False, "screen": None}


def test_live_says_when_quiet_hours_are_active(services):
    quiet = services.config.data.led.quiet_hours
    quiet.start, quiet.end = "22:00", "05:00"  # overnight
    clock = FakeClock(datetime(2026, 1, 15, 23, 30).astimezone())  # 23:30 local
    services.renderer._clock = clock
    assert api.live(services)["quiet"] is False  # disabled
    quiet.enabled = True
    assert api.live(services)["quiet"] is True
    clock.set_wall_clock(datetime(2026, 1, 16, 4, 0).astimezone())
    assert api.live(services)["quiet"] is True
    clock.set_wall_clock(datetime(2026, 1, 16, 12, 0).astimezone())
    assert api.live(services)["quiet"] is False


def test_the_old_remote_address_redirects_to_the_cockpit_without_a_login(client):
    for auth in (True, False):
        status, _ = client("/remote", auth=auth)
        assert status == 303
        assert client.headers["Location"].endswith("/cockpit")
    assert client("/cockpit", auth=False)[0] == 200


def test_cockpit_has_the_quiet_hours_overlay(client):
    body = client("/cockpit")[1]
    assert 'id="r-dim"' in body
    js = client("/static/cockpit.js")[1]
    assert "live.quiet" in js


# ---- cheap payloads: compact JSON, gzip when asked, leds[] made once per change, /api/version ----------------------


@pytest.mark.parametrize("path", ["/api/live", "/api/status"])
def test_big_answers_are_gzipped_when_asked(client, path):
    status, plain = client(path, auth=False)
    assert status == 200 and "Content-Encoding" not in client.headers
    assert client.headers["Vary"] == "Accept-Encoding" and client.headers["Content-Type"] == "application/json"
    assert plain == json.dumps(json.loads(plain), separators=(",", ":"), ensure_ascii=True)  # compact separators
    status, _ = client(path, auth=False, headers={"Accept-Encoding": "gzip, deflate"})
    assert (
        status == 200 and client.headers["Content-Encoding"] == "gzip" and client.headers["Vary"] == "Accept-Encoding"
    )
    assert client.headers["Content-Type"] == "application/json"
    assert len(client.raw) < len(plain)
    assert int(client.headers["Content-Length"]) == len(client.raw)  # the gzipped size, not the plain one
    packed = json.loads(gzip.decompress(client.raw))
    assert set(packed) == set(json.loads(plain))  # same fields (live's now and status's times differ)


def test_live_and_status_decode_to_the_same_data_as_before(client):
    live = json.loads(api.live_json(client.services, api.LiveLeds(client.services)))
    again = api.live(client.services, now=live["now"])
    assert live == json.loads(json.dumps(again))
    assert list(live) == list(again)  # the same order, leds[] where it was
    assert json.loads(api.dumps(api.status(client.services, "10.0.0.2"))) == json.loads(
        json.dumps(api.status(client.services, "10.0.0.2"))
    )


def test_plain_json_has_no_spaces_but_the_data_is_the_same():
    data = {"a": [1, 2, {"b": "x, y: z"}], "c": None}
    assert api.dumps(data) == '{"a":[1,2,{"b":"x, y: z"}],"c":null}'
    assert json.loads(api.dumps(data)) == data


def test_live_leds_are_made_once_until_something_changes(services):
    cache = api.LiveLeds(services)
    first = cache.text()
    assert cache.text() == first and cache.builds == 1  # a poll with no change reuses the text
    assert json.loads(first) == json.loads(json.dumps(api.live(services)["leds"]))
    assert api.live_json(services, cache).count(first) == 1 and cache.builds == 1


def test_live_leds_follow_a_new_report(services):
    cache = api.LiveLeds(services)
    cache.text()
    services.metars.data["KIAH"] = metar("LIFR")
    services.renderer.update_data(services.metars)
    after = json.loads(cache.text())
    assert cache.builds == 2 and after[1]["flightCategory"] == "LIFR"


def test_live_leds_follow_a_report_that_changes_without_a_rebuild(services):
    cache = api.LiveLeds(services)
    cache.text()
    services.metars.data["KIAH"] = metar("MVFR", raw="METAR NEW")  # the renderer isn't told (yet)
    assert json.loads(cache.text())[1]["raw"] == "METAR NEW" and cache.builds == 2


def test_live_leds_follow_a_visualizer_and_an_airport_name(services):
    cache = api.LiveLeds(services)
    before = json.loads(cache.text())[0]["look"]
    services.renderer.visualizer = "rainbow"
    assert json.loads(cache.text())[0]["look"] != before
    assert cache.builds == 2
    services.config.airports[0].name = "Renamed"
    assert json.loads(cache.text())[0]["name"] == "Renamed" and cache.builds == 3


def test_live_leds_follow_the_atis_list_and_the_led_count(services):
    cache = api.LiveLeds(services)
    cache.text()
    services.atis = SimpleNamespace(available=lambda: {"KHOU"})
    services.speech = SimpleNamespace(health=lambda: (True, ""))
    services.config.data.speech.enabled = True
    services.config.data.speech.wyoming_host = "10.0.0.9"
    assert json.loads(cache.text())[0]["atis"] is True and cache.builds == 2
    services.config.data.led.count = 3
    assert json.loads(cache.text())[2]["virtual"] is True and cache.builds == 3


def test_live_leds_cache_is_safe_across_threads(services):
    cache = api.LiveLeds(services)
    seen = []
    threads = [threading.Thread(target=lambda: seen.append(cache.text())) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(set(seen)) == 1 and cache.builds == 1


def test_the_renderer_counts_its_rebuilds(services):
    before = services.renderer.revision
    services.renderer.refresh()
    assert services.renderer.revision > before


def test_api_version(client):
    """Without git info (the test map has no release check) commit is null: a page then compares the version only."""
    status, body = client("/api/version", auth=False)
    assert status == 200 and json.loads(body) == {"version": __version__, "commit": None}
    assert client.headers["Content-Type"] == "application/json" and client.headers["Cache-Control"] == "no-store"
    assert len(body) < 60


def test_api_version_has_the_running_commit(make_app):
    c = unreleased_client(make_app, described="v2.8.4-3-g1234567")
    assert c.json("/api/version", auth=False) == {"version": __version__, "commit": SHA[:7]}
    c.services.display.stop()


PAGES = [
    "/",
    "/metars",
    "/map",
    "/debug",
    "/config",
    "/config/airports",
    "/config/pronunciation",
    "/config/planner",
    "/cockpit",
]


def test_the_planner_page_has_a_download_pdf_button_that_starts_off(client):
    body = client("/config/planner")[1]
    button = re.search(r'<button[^>]*id="pl-print-btn"[^>]*>', body).group(0)
    assert " disabled" in button  # on only once there is a plan
    assert 'type="button"' in button and "onclick" not in button
    assert "Download PDF" in body
    assert "MetarMap plan - " in client("/static/planner.js")[1]  # the document title the PDF is named from
    assert "body.pl-printing" in client("/static/style.css")[1]  # the print stylesheet


@pytest.mark.parametrize("path", PAGES)
def test_every_page_carries_its_version_and_loads_the_update_check(client, path):
    body = client(path)[1]
    assert f' data-version="{__version__}" data-commit="">' in body  # no git: no commit
    assert '<script src="/static/app.js?v=' in body


@pytest.mark.parametrize("path", PAGES)
def test_every_page_carries_the_running_commit(make_app, path):
    c = unreleased_client(make_app, described="v2.8.4-3-g1234567")
    assert f' data-version="{__version__}" data-commit="{SHA[:7]}">' in c(path)[1]
    c.services.display.stop()


def test_the_pages_and_unversioned_static_files_are_revalidated(client):
    for path in PAGES + ["/static/favicon.svg", "/static/apple-touch-icon.png"]:
        client(path)
        assert client.headers["Cache-Control"] == "no-cache", path
    # the 304 of a revalidation keeps the header too
    client("/static/favicon.svg", headers={"If-None-Match": client.headers["Etag"]})
    assert client.headers["Cache-Control"] == "no-cache"


def test_versioned_static_files_are_left_to_the_browser(client):
    """?v= changes with the file, so app.js and the others cost no request at all while their address is the same."""
    for name in ("app.js", "style.css", "cockpit.js"):
        client(f"/static/{name}?v=1")
        assert "Cache-Control" not in client.headers, name


def test_routes_keep_their_own_cache_control(client):
    client("/api/version", auth=False)
    assert client.headers["Cache-Control"] == "no-store"
    client("/api/icon/hourglass", auth=False)
    assert client.headers["Cache-Control"] == "public, max-age=86400"
    client("/api/live", auth=False)
    assert client.headers.get("Cache-Control") != "no-cache"
    client("/api/speak/KHOU.audio", auth=False)
    assert client.headers.get("Cache-Control") != "no-cache"


def test_one_update_check_for_every_page(client):
    """app.js reloads a page whose version or commit differs from /api/version; the Cockpit has no check of its own."""
    js = client("/static/app.js")[1]
    js = js if isinstance(js, str) else js.decode()
    for part in (
        "fetch('/api/version'",
        "fetch('/api/status'",
        "body.commit !== now.commit",
        "RELOAD_GUARD_MS",
        "typing()",
    ):
        assert part in js, part
    assert "'visibilitychange', checkVersion" in js and "e.persisted" in js
    remote = client("/static/cockpit.js")[1]
    remote = remote if isinstance(remote, str) else remote.decode()
    assert "/api/version" not in remote and "dataset.version" not in remote


def test_b102_cockpit_shows_the_raw_metar_during_awos(client):
    remote = client("/static/cockpit.js")[1]
    remote = remote if isinstance(remote, str) else remote.decode()
    assert "'/api/metar/' + encodeURIComponent(code)" in remote  # the raw METAR in the bar
    assert "base + encodeURIComponent(code)" in remote  # the spoken sentence is the fallback
    assert "m.raw" in remote
    assert "is-metar" in remote and "wordsRaw" in remote  # monospace only for the raw METAR
    css = client("/static/style.css")[1]
    css = css if isinstance(css, str) else css.decode()
    assert ".r-speak-text.is-metar" in css and "max-height: 6em" in css
    assert "ticket !== presses" in remote  # a late reply to an earlier press is dropped


def test_live_leds_follow_a_position_given_to_a_report_without_one(services):
    cache = api.LiveLeds(services)
    services.metars.data["KIAH"] = metar("IFR", latitude=None, longitude=None)  # a mock Report: no lat/lon
    first = json.loads(cache.text())
    assert first[1]["lat"] is None and cache.builds == 1
    services.metars.position = lambda code: (29.98, -95.34) if code == "KIAH" else None
    after = json.loads(cache.text())
    assert (after[1]["lat"], after[1]["lon"]) == (29.98, -95.34) and cache.builds == 2


def test_live_leds_follow_a_hidden_pixel_inserted_or_removed(services):
    cache = api.LiveLeds(services)
    assert [led["pixel"] for led in json.loads(cache.text())] == [0, 2, 3]
    services.config.airports.insert(0, Airport())  # no rebuild told: the key itself sees the shift
    assert [led["pixel"] for led in json.loads(cache.text())] == [1, 3, 4] and cache.builds == 2
    del services.config.airports[0]  # and out again
    assert [led["pixel"] for led in json.loads(cache.text())] == [0, 2, 3] and cache.builds == 3


def test_live_leds_follow_a_strip_look_with_virtual_airports(services):
    services.config.data.led.count = 3
    services.renderer.visualizer = "rainbow"
    cache = api.LiveLeds(services)
    first = json.loads(cache.text())
    assert first[2]["virtual"] is True and first[2]["look"]["effect"] == "rainbow"
    services.config.data.led.count = 4  # KDKR is on the strip now: no longer in the strip's look
    after = json.loads(cache.text())
    assert after[2]["virtual"] is False and cache.builds == 2
    services.config.airports.append(Airport(code="KSGR"))  # a virtual one joins in
    last = json.loads(cache.text())
    assert last[3]["code"] == "KSGR" and last[3]["virtual"] is True and cache.builds == 3
    assert last[3]["look"]["effect"] == "rainbow"


def test_the_looks_never_stay_under_a_newer_revision(services):
    r = services.renderer
    r.led_states()
    r._look_dicts = (r.revision - 1, ["stale"], None, None)  # what a rebuild racing the fill would have left
    looks, _ = r.led_states()
    assert looks[0] != "stale" and r._look_dicts[0] == r.revision


def test_live_json_splices_even_when_the_placeholder_text_is_in_the_data(services):
    services.config.data.visualizer.auto_rotate.skip = ["__leds__"]
    cache = api.LiveLeds(services)
    live = json.loads(api.live_json(services, cache))
    assert live["visualizer"]["autoRotate"]["skip"] == ["__leds__"]
    assert [led["code"] for led in live["leds"]] == ["KHOU", "KIAH", "KDKR"]
    assert api.LEDS_PLACEHOLDER != "__leds__" and len(api.LEDS_PLACEHOLDER) > 32


# ---- visualizer icons as masks (/api/icon/<name>, iconRev) ------------------------------------------------------

# what /api/status said about each visualizer before iconRev: none of these may go or change name
STATUS_VISUALIZER_KEYS = {"active", "id", "name", "shortName", "icon", "exclusive", "description", "legend"}
STATUS_VISUALIZERS_KEYS = {"index", "id", "name", "shortName", "icon", "exclusive", "skipped"}
LIVE_VISUALIZER_KEYS = {
    "active",
    "id",
    "name",
    "shortName",
    "icon",
    "exclusive",
    "areas",
    "autoRotate",
    "legendInUse",
    "legendInUseOnly",
    "step",
}


def test_icon_mask_route(client):
    status, _ = client("/api/icon/hourglass", auth=False)  # public, as /api/status
    # bottle writes the header as "Etag" (HTTP header names are case-insensitive)
    assert status == 200
    assert client.raw == icons.mask("hourglass") and len(client.raw) == 400
    assert client.headers["Content-Type"] == "application/octet-stream"
    assert client.headers["Etag"] == f'"{icons.mask_rev("hourglass")}"'
    assert client.headers["Cache-Control"] == "public, max-age=86400"
    assert client.headers["X-Icon-Size"] == "20"
    assert client("/api/icon/hourglass?v=whatever", auth=False)[0] == 200  # the query is ignored
    assert client.raw == icons.mask("hourglass")


def test_icon_mask_route_not_modified(client):
    etag = f'"{icons.mask_rev("chase")}"'
    for asked in (etag, f'"00000000", {etag}', f"W/{etag}", "*"):
        status, body = client("/api/icon/chase", auth=False, headers={"If-None-Match": asked})
        assert (status, body) == (304, ""), asked
        assert client.headers["Etag"] == etag
    status, _ = client("/api/icon/chase", auth=False, headers={"If-None-Match": '"00000000"'})
    assert status == 200 and len(client.raw) == 400  # an old rev: the new mask


@pytest.mark.parametrize("path", ["/api/icon/sun", "/api/icon/snowflake_2"])
def test_icon_mask_route_unknown(client, path):
    status, body = client(path, auth=False)
    assert status == 404
    assert client.headers["Content-Type"] == "application/json"
    assert json.loads(body)["reason"] == "unknown" and json.loads(body)["error"]


@pytest.mark.parametrize("name", ["../x", "..%2Fx", "Plane", "PLANE", "1plane", "_plane", "plane.svg", "a b"])
def test_icon_mask_route_malformed(client, name):
    status, body = client(f"/api/icon/{name}", auth=False)
    assert status == 400, name
    assert client.headers["Content-Type"] == "application/json"
    assert json.loads(body)["reason"] == "invalid"


def test_icon_revs_in_status_and_live(client):
    status = client.json("/api/status", auth=False)
    for entry in [status["visualizer"], *status["visualizers"]]:
        client(f"/api/icon/{entry['icon']}", auth=False)
        assert entry["iconRev"] == client.headers["Etag"].strip('"')
    assert set(status["visualizer"]) == STATUS_VISUALIZER_KEYS | {"iconRev"}
    assert all(set(v) == STATUS_VISUALIZERS_KEYS | {"iconRev"} for v in status["visualizers"])
    live = client.json("/api/live", auth=False)["visualizer"]
    assert live["iconRev"] == icons.mask_rev(live["icon"]) == status["visualizer"]["iconRev"]
    assert set(live) == LIVE_VISUALIZER_KEYS | {"iconRev"}


def test_live_says_whether_the_map_can_speak(services):
    """The touchscreen remote offers hold-to-hear only then: speech on, with a server set for its engine."""
    from metarmap.speech import Speech

    speech = services.config.data.speech
    assert api.live(services)["speech"] is False  # off by default
    services.speech = Speech(lambda: speech)
    speech.enabled = True
    assert api.live(services)["speech"] is False  # no server yet
    speech.wyoming_host = "192.168.0.14"
    assert api.live(services)["speech"] is True
    speech.engine = "kokoro"
    assert api.live(services)["speech"] is False  # Kokoro's address isn't set
    speech.kokoro_url = "http://192.168.0.164:8880"
    assert api.live(services)["speech"] is True
    speech.enabled = False
    assert api.live(services)["speech"] is False


def test_live_places_airports_without_a_report(services):
    """The Map page shows them as open rings, so they need a position from the station lookup."""
    kdkr = next(led for led in api.live(services)["leds"] if led["code"] == "KDKR")
    assert (kdkr["lat"], kdkr["lon"], kdkr["raw"]) == (None, None, None)
    services.metars.position = lambda code: (31.307, -95.404) if code == "KDKR" else None
    kdkr = next(led for led in api.live(services)["leds"] if led["code"] == "KDKR")
    assert (kdkr["lat"], kdkr["lon"], kdkr["raw"], kdkr["look"]["effect"]) == (31.307, -95.404, None, "off")
    khou = next(led for led in api.live(services)["leds"] if led["code"] == "KHOU")
    assert (khou["lat"], khou["lon"]) == (29.6, -95.3)  # a report's own position comes first


def test_virtual_airports_in_the_api(services):
    services.config.data.led.count = 3  # KDKR, on the 4th, is virtual
    assert [a["virtual"] for a in api.status(services, "")["airports"]] == [False, False, True]
    live = api.live(services)
    assert [led["virtual"] for led in live["leds"]] == [False, False, True]
    services.renderer.visualizer = 1  # rainbow: the virtual airport joins in, in its own look
    assert api.live(services)["leds"][2]["look"]["effect"] == "rainbow"


def test_live_whole_strip_visualizer(services):
    services.renderer.visualizer = 1  # rainbow
    live = api.live(services)
    assert live["strip"]["effect"] == "rainbow"
    assert live["visualizer"] == {
        "active": 1,
        "id": "rainbow",
        "name": "Rainbow",
        "shortName": "Rainbow",
        "icon": "rainbow",
        "iconRev": icons.mask_rev("rainbow"),
        "exclusive": True,
        "areas": None,
        "autoRotate": {"enabled": False, "seconds": 60, "next": None, "skip": []},
        "legendInUse": None,  # a whole-strip look: its legend is always shown whole
        "legendInUseOnly": False,
        "step": None,
    }


def test_the_legend_entries_in_use(services):
    """KHOU is VFR with lightning, KIAH IFR, and KDKR has no report: the entries the LEDs show, in legend order."""
    in_use = ["VFR", "IFR", "lightning", "no_report"]
    vis = api.live(services)["visualizer"]
    assert vis["legendInUse"] == in_use and vis["legendInUseOnly"] is False
    legend = api.status(services, "")["visualizer"]["legend"]
    assert [item["key"] for item in legend if item["inUse"]] == in_use
    assert {"MVFR", "LIFR", "estimated", "missing"} <= {item["key"] for item in legend if not item["inUse"]}


def test_whole_strip_legend_is_all_in_use(services):
    services.renderer.visualizer = "rainbow"
    assert all(item["inUse"] for item in api.status(services, "")["visualizer"]["legend"])


def legend_rows(body):
    """The legend rows in a page, as {key: hidden}."""
    return {key: hidden == " hidden" for key, hidden in re.findall(r'<li data-key="([^"]+)"( hidden)?>', body)}


@pytest.mark.parametrize("page", ["/", "/map", "/cockpit"])
def test_legend_in_use_only(client, page):
    """No METARs fetched: every airport is "METAR not available", the only entry in use."""
    rows = legend_rows(client(page)[1])
    assert rows and not any(rows.values())  # off: everything
    assert client("/config/edit/visualizer.legend_in_use_only/true")[0] == 200
    rows = legend_rows(client(page)[1])
    assert rows["no_report"] is False and rows["VFR"] is True and rows["MVFR"] is True
    assert client.json("/api/live", auth=False)["visualizer"]["legendInUseOnly"] is True


def test_skip_dark_switch_on_the_config_page(client):
    assert 'data-key="visualizer.auto_rotate.skip_dark"' in client("/config")[1]
    assert client.json("/api/status", auth=False)["config"]["visualizer.auto_rotate.skip_dark"] is False
    assert client("/config/edit/visualizer.auto_rotate.skip_dark/true")[0] == 200
    assert client.json("/api/status", auth=False)["config"]["visualizer.auto_rotate.skip_dark"] is True


def test_legend_in_use_only_switch_on_the_config_page(client):
    assert 'data-key="visualizer.legend_in_use_only"' in client("/config")[1]
    assert client.json("/api/status", auth=False)["config"]["visualizer.legend_in_use_only"] is False


def test_live_wind_barbs(services):
    """Only the wind visualizers send each airport's wind, for the Map page's barbs."""
    assert [led["wind"] for led in api.live(services)["leds"]] == [None, None, None]  # Flight Category
    services.metars.data["KIAH"] = replace(services.metars.data["KIAH"], wind_dir="VRB", wind_speed=4)
    for vis in (wind, windgusts, wind_direction):
        services.renderer = Renderer(FakeStrip(4), services.metars, services.config, [vis.VISUALIZER], services.sun)
        # KHOU 100° at 5 kt; KIAH variable and KDKR (no report) get no barb
        assert [led["wind"] for led in api.live(services)["leds"]] == [{"dir": 100.0, "kt": 5}, None, None]


def test_wind_barb():
    assert api.wind_barb(Report(wind_dir="270", wind_speed=12)) == {"dir": 270.0, "kt": 12}
    assert api.wind_barb(Report(wind_dir="0", wind_speed=0)) is None  # calm
    assert api.wind_barb(Report(wind_dir="VRB", wind_speed=3)) is None
    assert api.wind_barb(Report(wind_speed=8)) is None  # no direction
    assert api.wind_barb(None) is None  # not reporting


def test_metar(services):
    m = api.metar(services, "KHOU")
    assert (m["code"], m["raw"], m["flightCategory"], m["obsTime"]) == ("KHOU", "METAR VFR", "VFR", OBS.isoformat())
    assert {"label": "Wind", "text": "100° at 5 kt"} in m["decoded"]
    assert api.metar(services, "KDKR")["decoded"] == []  # on the map, not reporting
    assert api.metar(services, "KXXX") is None  # not on the map


def test_metar_faa_status(services):
    """The popup says what the FAA lists for the airport: its sentence and its own text, only when it isn't normal."""
    until = datetime(2026, 11, 14, 22, 30, tzinfo=timezone.utc)
    m = services.metars.data["KHOU"]
    assert api.metar(services, "KHOU")["faa"] is None  # no status yet
    closed = {"kind": "closed", "minutes": None, "reason": "!HOU 11/159 AD AP CLSD", "until": until.timestamp()}
    services.metars.data["KHOU"] = replace(m, faa_status=closed)
    assert api.metar(services, "KHOU")["faa"] == {
        "kind": "closed",
        "text": "Closed by the FAA until 14 Nov 22:30Z",
        "reason": "!HOU 11/159 AD AP CLSD",
        "minutes": None,
        "until": until.isoformat(),
    }
    stop = {"kind": "ground_stop", "minutes": None, "reason": "", "until": None}
    services.metars.data["KHOU"] = replace(m, faa_status=stop)
    assert api.metar(services, "KHOU")["faa"]["text"] == "FAA ground stop"
    assert api.metar(services, "KHOU")["faa"]["until"] is None
    services.metars.data["KHOU"] = replace(m, faa_status={"kind": "normal", "minutes": None})
    assert api.metar(services, "KHOU")["faa"] is None
    assert api.metar(services, "KDKR")["faa"] is None  # not reporting


def test_metar_summary(services):
    services.metars.data["KHOU"] = replace(
        services.metars.data["KHOU"], sky_conditions=(SkyLayer("BKN", 2500),), weather="-RA"
    )
    summary = api.metar(services, "KHOU")["summary"]
    assert summary[:2] == ["VFR: ceiling above 3,000 ft and visibility over 5 miles", "Light rain"]
    assert "Ceiling 2,500 ft (broken)" in summary
    assert api.metar(services, "KDKR")["summary"] == []


def test_map_legend_follows_the_visualizer(services):
    """The Map page swaps in the new legend when the visualizer changes, without reloading (or losing its zoom)."""
    c = Client(create_app(services, ip=""))
    status, body = c("/map/legend", auth=False)
    assert status == 200 and 'class="legend"' in body and "<html" not in body
    assert 'data-then="none"' in c("/map", auth=False)[1]
    assert 'data-active="0" data-icon="plane"' in c("/map", auth=False)[1]
    assert '<symbol id="vi-plane"' in c("/map", auth=False)[1]  # map.js draws the legend title's icon from it


def test_map_visualizer_name_opens_a_pick_list(services):
    """The Map page's visualizer name is a button, and the page lists every visualizer (skipped ones marked)."""
    services.config.data.visualizer.auto_rotate.skip = ["wind"]
    c = Client(create_app(services, ip=""))
    body = c("/map", auth=False)[1]
    assert 'class="vis-pick" type="button" aria-expanded="false"' in body
    assert "aria-haspopup" not in body
    assert 'data-id="flight_category"' in body  # the active one, for the control
    for v in services.renderer.visualizers:  # Rainbow and Chase too
        skipped = " skipped" if v.id == "wind" else ""
        on = " on" if v.id == "flight_category" else ""
        assert f'<button class="vis-opt{on}{skipped}" type="button"' in body
        assert f'data-id="{v.id}" data-name="{v.name}">' in body
    assert body.count('<button class="vis-opt') == len(services.renderer.visualizers)


def test_icons_draw_every_visualizer_icon():
    assert set(icons.SHAPES) == set(ICONS)
    sprite = icons.sprite()
    assert all(f'<symbol id="vi-{name}"' in sprite for name in ICONS)
    assert (
        icons.use("cloud", 18)
        == '<svg class="vi" width="18" height="18" aria-hidden="true"><use href="#vi-cloud"/></svg>'
    )
    assert icons.use("nope") == ""


def test_metar_route(services):
    c = Client(create_app(services, ip=""))
    assert c.json("/api/metar/khou", auth=False)["code"] == "KHOU"
    assert c("/api/metar/KXXX", auth=False)[0] == 404


def test_speak_routes(services):
    c = Client(create_app(services, ip=""))
    status, body = c("/api/speak/khou", auth=False)
    assert status == 200 and c.headers["Content-Type"] == "text/plain; charset=utf-8"
    assert body.startswith("Hobby. Weather at") and "Lightning observed." in body
    assert c("/api/speak/KXXX", auth=False)[0] == 404
    everything = c.json("/api/speak", auth=False)
    assert list(everything) == ["KHOU", "KIAH", "KDKR"]  # the map's order, the empty LED skipped
    assert everything["KHOU"] == body
    assert everything["KIAH"].startswith("K I A H. ")  # no name: its letters
    assert everything["KDKR"] == "Crockett. No weather report is available."


def test_speak_audio(services):
    from metarmap import speech as speech_module
    from metarmap.settings import SpeechSettings
    from metarmap.speech import Speech

    settings = SpeechSettings(enabled=True)
    texts = []

    def connect(address, timeout=None):
        class Socket:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

            def settimeout(self, seconds):
                pass

            def sendall(self, data):
                texts.append(speech_module.read_wyoming_event(io.BytesIO(data))[1]["text"])

            def makefile(self, mode):
                fmt = {"rate": 16000, "width": 2, "channels": 1}
                return io.BytesIO(
                    speech_module.wyoming_event("audio-start", fmt)
                    + speech_module.wyoming_event("audio-chunk", fmt, b"\x01\x02" * 50)
                    + speech_module.wyoming_event("audio-stop")
                )

        return Socket()

    services.speech = Speech(lambda: settings, connect=connect)
    c = Client(create_app(services, ip=""))
    status, body = c("/api/speak/khou.audio", auth=False)
    assert status == 503 and "speech.wyoming_host" in body  # no server set yet
    settings.wyoming_host = "192.168.0.14"
    status, body = c("/api/speak/khou.audio", auth=False)
    assert status == 200 and c.headers["Content-Type"] == "audio/wav" and body.startswith("RIFF")
    assert texts == [c("/api/speak/KHOU", auth=False)[1]]  # what the text route says
    # Safari (iPad) plays an <audio> only from ranges: bytes 0-1 first, then the rest; the cache answers them
    status, part = c("/api/speak/khou.audio", auth=False, headers={"Range": "bytes=0-1"})
    assert status == 206 and part == "RI" and c.headers["Content-Range"] == f"bytes 0-1/{len(body)}"
    assert c.headers["Accept-Ranges"] == "bytes"
    status, rest = c("/api/speak/khou.audio", auth=False, headers={"Range": "bytes=2-"})
    assert status == 206 and "RI" + rest == body and len(texts) == 1
    assert c("/api/speak/khou.audio", auth=False, headers={"Range": f"bytes={len(body)}-"})[0] == 416
    assert c("/api/speak/KXXX.audio", auth=False)[0] == 404


def test_a_speech_server_not_answering(services):
    """504 when it doesn't answer in speech.timeout, then 503 at once while it's left alone; /api/live says why."""
    import requests

    from metarmap.speech import Speech

    c = speaking_map(services)  # atis.info faked, for /api/atis/<code>.audio
    speech = services.config.data.speech
    speech.engine, speech.kokoro_url = "kokoro", "http://192.168.0.164:8880"
    clock = SimpleNamespace(now=1000.0)
    posts = []

    def post(url, **kwargs):
        posts.append(url)
        raise requests.ReadTimeout("read timed out")

    services.speech = Speech(lambda: speech, post=post, clock=lambda: clock.now)
    live = api.live(services)
    assert (live["speech"], live["speechOk"], live["speechError"]) == (True, None, "")  # nothing asked yet
    status, body = c("/api/speak/khou.audio", auth=False)
    assert (status, body) == (504, "Kokoro didn't answer in 120 s")
    assert c.headers["Content-Type"] == "text/plain; charset=utf-8"
    live = api.live(services)
    assert (live["speechOk"], live["speechError"]) == (False, "The speech server isn't answering; trying again in 30 s")
    clock.now += 5
    waiting = "The speech server isn't answering; trying again in 25 s"
    assert c("/api/speak/kiah.audio", auth=False) == (503, waiting)
    assert c("/api/atis/khou.audio", auth=False) == (503, waiting)
    assert len(posts) == 1  # none of them asked it
    live = api.live(services)
    assert (live["speechOk"], live["speechError"]) == (False, waiting)  # what the buttons say meanwhile
    # Config's Test and the Pronunciation speaker ask anyway (behind the login): a server just restarted
    assert c("/config/speak/khou.audio", auth=False)[0] == 401
    assert c("/config/speak/khou.audio") == (504, "Kokoro didn't answer in 120 s")
    assert c("/config/say.audio?text=hi") == (504, "Kokoro didn't answer in 120 s")
    assert len(posts) == 3
    speech.timeout = 180  # another time limit: asked again at once
    assert c("/api/speak/khou.audio", auth=False) == (504, "Kokoro didn't answer in 180 s")
    assert len(posts) == 4
    speech.enabled = False
    live = api.live(services)
    assert (live["speech"], live["speechOk"], live["speechError"]) == (False, None, "")


def test_live_says_the_speech_server_works(services):
    from metarmap.speech import Speech

    speech = services.config.data.speech
    speech.enabled, speech.engine, speech.kokoro_url = True, "kokoro", "http://192.168.0.164:8880"
    answer = SimpleNamespace(status_code=200, iter_content=lambda size: iter([b"\x01\x02" * 10]), close=lambda: None)
    services.speech = Speech(lambda: speech, post=lambda url, **kwargs: answer)
    c = Client(create_app(services, ip=""))
    assert c("/api/speak/khou.audio", auth=False)[0] == 200
    live = c.json("/api/live", auth=False)
    assert (live["speechOk"], live["speechError"]) == (True, "")


def test_the_web_server_queues_waiting_connections():
    """socketserver's 5 drops connections while a Pi Zero W is busy; they wait their turn instead."""
    from metarmap.web import ThreadingServer

    assert ThreadingServer.request_queue_size >= 64


def info_modes(page):
    """The Info tab's modes, as its selector offers them."""
    return re.findall(r'<button class="chip" type="button" data-mode="(\w+)"', page)


def test_the_info_tab_offers_awos_with_a_server(client):
    """Only once there's a speech server to read the reports: then AWOS beside Locate, on the same airports."""
    page = client("/cockpit")[1]
    assert info_modes(page) == [] and 'id="r-speak-audio"' not in page
    client.services.config.data.speech.enabled = True
    client.services.config.data.speech.wyoming_host = "192.168.0.14"
    page = client("/cockpit")[1]
    assert info_modes(page) == ["locate", "awos"] and 'id="r-speak-audio"' in page
    codes = [a.code for a in client.services.config.airports if a.code]
    assert re.findall(r'data-speak="([A-Z0-9]+)"', page) == sorted(codes)  # each airport, A to Z
    assert page.count('data-call="/locate/') == len(codes)  # Locate is the mode it opens in (cockpit.js)
    pairs = re.findall(r'data-station="([A-Z0-9]+)"[^>]*?data-pixel="(\d+)"', page, re.S)
    expected = [(a.code, str(i)) for i, a in enumerate(client.services.config.airports) if a.code]
    assert pairs == sorted(expected)  # each tile keeps its own pixel; the map's list isn't reordered


def test_the_info_tab_offers_atis_with_speech_atis(client):
    speech = client.services.config.data.speech
    speech.enabled, speech.wyoming_host, speech.atis = True, "192.168.0.14", True
    client.services.atis = SimpleNamespace(available=lambda: {"KHOU"})
    page = client("/cockpit")[1]
    assert info_modes(page) == ["locate", "awos", "atis"]
    assert re.findall(r'data-station="(\w+)" data-speak="\w+" data-atis="true"', page) == ["KHOU"]
    assert 'id="r-no-atis"' in page
    speech.atis = False
    assert info_modes(client("/cockpit")[1]) == ["locate", "awos"]


def test_config_has_a_spoken_weather_section(client):
    page = client("/config")[1]
    assert 'id="speech"' in page and 'data-key="speech.wyoming_host"' in page and 'data-empty="-"' in page
    assert 'id="speech-timeout" type="range" min="5" max="300" step="5" value="120" data-key="speech.timeout"' in page
    assert '<option value="en_US-lessac-medium">' in page
    first = next(a.code for a in client.services.config.airports if a.code)
    assert f'id="speech-test" data-code="{first}"' in page


def test_a_dash_empties_the_speech_server_and_voice(client):
    """A URL can't end in nothing, so the page sends "-" for an emptied box (as the Airports page does)."""
    assert client("/config/edit/speech.wyoming_host/192.168.0.14")[0] == 200
    assert client("/config/edit/speech.wyoming_voice/en_US-ryan-high")[0] == 200
    assert client("/config/edit/speech.wyoming_host/-")[0] == 200
    assert client("/config/edit/speech.wyoming_voice/-")[0] == 200
    speech = client.services.config.data.speech  # a save reads config.json back, so look it up now
    assert (speech.wyoming_host, speech.wyoming_voice) == ("", "")


def test_kokoro_settings(client):
    assert client("/config/edit/speech.engine/kokoro")[0] == 200
    assert client("/config/edit/speech.kokoro_url/192.168.0.164:8880")[0] == 200  # http:// is added
    assert client.services.config.data.speech.kokoro_url == "http://192.168.0.164:8880"
    assert client("/config/edit/speech.kokoro_url/http://192.168.0.164:8880/")[0] == 200  # a / is dropped
    assert client.services.config.data.speech.kokoro_url == "http://192.168.0.164:8880"
    assert client("/config/edit/speech.kokoro_url/ftp://x")[0] == 400
    assert client("/config/edit/speech.kokoro_url/-")[0] == 200
    assert client.services.config.data.speech.kokoro_url == ""
    assert client("/config/edit/speech.kokoro_voice/bm_george")[0] == 200
    assert client("/config/edit/speech.kokoro_voice/George!")[0] == 400
    assert client("/config/edit/speech.kokoro_speed/1.25")[0] == 200
    assert client("/config/edit/speech.kokoro_speed/5")[0] == 400
    for sent, status in (("4", 400), ("301", 400), ("5", 200), ("300", 200)):
        assert client(f"/config/edit/speech.timeout/{sent}")[0] == status, sent
    assert client.services.config.data.speech.timeout == 300
    assert client("/config/edit/speech.engine/espeak")[0] == 400


def test_the_awos_mode_follows_the_engine(client):
    speech = client.services.config.data.speech
    speech.enabled, speech.engine, speech.kokoro_url = True, "kokoro", "http://192.168.0.164:8880"
    assert "awos" in info_modes(client("/cockpit")[1])
    speech.engine = "wyoming"  # and no Home Assistant set
    assert "awos" not in info_modes(client("/cockpit")[1])


def test_config_shows_the_engines_settings(client):
    page = client("/config")[1]
    assert '<option value="wyoming" selected>' in page and '<option value="kokoro">' in page
    assert 'data-when="speech-engine" data-when-value="kokoro" hidden' in page
    assert '<option value="bm_george">' in page
    client.services.config.data.speech.engine = "kokoro"
    page = client("/config")[1]
    assert 'data-when="speech-engine" data-when-value="wyoming" hidden' in page
    assert 'data-when="speech-engine" data-when-value="kokoro">' in page


def test_the_metars_page_has_awos_buttons_with_a_server(client):
    page = client("/metars")[1]
    assert "data-awos=" not in page and 'id="awos-audio"' not in page and "trow metar awos" not in page
    client.services.config.data.speech.enabled = True
    client.services.config.data.speech.wyoming_host = "192.168.0.14"
    page = client("/metars")[1]
    codes = [a.code for a in client.services.config.airports if a.code]
    assert re.findall(r'data-awos="([A-Z0-9]+)"', page) == codes  # one beside each Locate
    assert page.count('data-call="/locate/') == len(codes)
    assert 'id="awos-audio"' in page and "trow metar head awos" in page


def test_enable_speech_opens_the_settings(client):
    speech = client.services.config.data.speech
    speech.wyoming_host = "192.168.0.14"  # a server, but speech off
    page = client("/config")[1]
    assert 'data-key="speech.enabled"' in page
    assert 'data-when="speech-enabled" hidden' in page  # the server settings wait for the switch
    assert "data-awos=" not in client("/metars")[1] and "awos" not in info_modes(client("/cockpit")[1])
    assert client("/config/edit/speech.enabled/true")[0] == 200
    assert 'data-when="speech-enabled">' in client("/config")[1]
    assert "data-awos=" in client("/metars")[1] and "awos" in info_modes(client("/cockpit")[1])


def test_speech_settings(client):
    assert client("/config/edit/speech.wyoming_host/192.168.0.14")[0] == 200
    assert client("/config/edit/speech.wyoming_host/a%20b")[0] == 400
    assert client("/config/edit/speech.wyoming_port/10201")[0] == 200
    assert client("/config/edit/speech.wyoming_voice/en_US-lessac-medium")[0] == 200
    assert client("/config/edit/speech.wyoming_voice/nonsense")[0] == 400


def test_api_routes(services):
    c = Client(create_app(services, ip="10.0.0.2"))
    assert c.json("/api/status", auth=False)["airports"][0]["code"] == "KHOU"
    assert c.json("/api/live", auth=False)["leds"][0]["code"] == "KHOU"


# ---- update ---------------------------------------------------------------------------------------------------


def test_update_runs_in_the_background(services):
    release = threading.Event()

    def run_update(progress, **kwargs):
        progress(0.5, "Downloading the update")
        release.wait(5)
        return SimpleNamespace(ok=True, changed=True, target="v9.0.0", message="Installed v9.0.0", errors=[])

    c = Client(create_app(services, ip="", updates=control.Updates(run_update)))
    assert c.json("/update/progress") == control.NO_UPDATE

    started = c.json("/update/start", method="POST")
    again = c.json("/update/start", method="POST")  # already running: reports the same job
    assert started["done"] is False and again["label"] == "Downloading the update"
    release.set()
    for _ in range(100):
        if c.json("/update/progress")["done"]:
            break
        threading.Event().wait(0.01)
    assert c.json("/update/progress") == {
        "fraction": 0.5,
        "label": "Downloading the update",
        "done": True,
        "ok": True,
        "changed": True,
        "target": "v9.0.0",
        "message": "Installed v9.0.0",
        "errors": [],
    }


def test_update_failure_is_reported():
    def run_update(progress, **kwargs):
        raise RuntimeError("no network")

    updates = control.Updates(run_update)
    job = updates.start()
    for _ in range(100):
        if job["done"]:
            break
        threading.Event().wait(0.01)
    assert job["ok"] is False and job["errors"] == ["no network"]


# ---- releases: "Update available", the update channel and picking a release ---------------------------------

SHA = "1234567" + "0" * 33


def fake_git(
    tags=("v2.8.4", "v2.8.5", "v2.7.0", "v2.9.0-rc1"),
    newest="abcdef1234",
    described="v2.8.4-0-g1234567",
    modified=False,
    branches=None,
):
    """
    git for a ReleaseCheck: GitHub has these tags (and branches: {name: newest commit}); this copy is on commit
    1234567, `described` by git describe (on the v2.8.4 release by default), from github.com/dman776/metarmap2.
    """
    branches = branches or {"master": newest, "feature/radar": "fedcba9876"}

    def run(*args):
        if args[0] == "describe":
            return subprocess.CompletedProcess(args, 0, described + "\n", "")
        if args[:2] == ("remote", "get-url"):
            return subprocess.CompletedProcess(args, 0, "https://github.com/dman776/metarmap2.git\n", "")
        if args[0] == "diff":
            return subprocess.CompletedProcess(args, 1 if modified else 0, "", "")
        if args == ("rev-parse", "HEAD"):
            return subprocess.CompletedProcess(args, 0, SHA + "\n", "")
        if args[:2] == ("ls-remote", "--tags"):
            out = "".join(f"{n:040d}\trefs/tags/{tag}\n" for n, tag in enumerate(tags))
        elif args[:2] == ("ls-remote", "--heads"):
            out = "".join(f"{sha}\trefs/heads/{name}\n" for name, sha in branches.items())
        elif args[:2] == ("ls-remote", "origin"):
            out = f"{newest}\tHEAD\n"
        elif args[0] == "rev-parse":
            out = "1234567\n"
        else:  # merge-base --is-ancestor: GitHub's newest commit isn't in this copy
            return subprocess.CompletedProcess(args, 1, "", "")
        return subprocess.CompletedProcess(args, 0, out, "")

    return run


@pytest.fixture
def release_client(make_app):
    from metarmap.releases import ReleaseCheck

    app = make_app()
    app.releases = ReleaseCheck(channel=lambda: app.config.data.update.channel, current="2.8.4", git=fake_git())
    app.releases.load_build()
    started = []

    def run_update(progress, **kwargs):
        started.append(kwargs)
        return SimpleNamespace(
            ok=True, changed=True, target=kwargs["version"] or "v2.8.5", message="Installed", errors=[]
        )

    c = Client(create_app(app, ip="10.0.0.2", updates=control.Updates(run_update)))
    c.services, c.started = app, started
    yield c
    app.display.stop()


def wait_for_update(c):
    for _ in range(200):
        if c.json("/update/progress")["done"]:
            return c.json("/update/progress")
        threading.Event().wait(0.01)


def test_no_badge_before_a_check(release_client):
    assert "update-badge" not in release_client("/")[1]


def test_badge_and_home_button_when_a_release_is_newer(release_client):
    release_client.services.releases.check()
    home = release_client("/")[1]
    assert '<a class="update-badge" href="/#update">Update available: v2.8.5</a>' in home
    assert "Update to v2.8.5" in home
    assert "Update available: v2.8.5" in release_client("/map")[1]  # every page's header


def test_config_lists_releases_to_pick(release_client):
    release_client.services.releases.check()
    body = release_client("/config")[1]
    assert '<option value="v2.8.5">v2.8.5</option>' in body
    assert '<option value="v2.8.4" selected>v2.8.4 (running)</option>' in body
    assert '<option value="v2.7.0" data-older="true">v2.7.0</option>' in body
    assert "v2.9.0-rc1" not in body  # pre-releases aren't offered
    assert "v2.8.5 is available." in body
    assert f'<a class="mono" href="https://github.com/dman776/metarmap2/commit/{SHA}"' in body
    assert '<option value="releases" selected>Releases</option>' in body


def test_install_a_picked_release(release_client):
    c = release_client
    assert c.json("/update/start", method="POST", body={"version": "v2.7.0"})["target"] == "v2.7.0"
    job = wait_for_update(c)
    assert job["ok"] and c.started == [{"channel": "releases", "version": "v2.7.0", "branch": ""}]
    assert c.services.releases.installed == "v2.7.0"
    assert "Restart to use v2.7.0" in c("/")[1]


def test_update_follows_the_channel(release_client):
    c = release_client
    assert c("/config/edit/update.channel/latest")[0] == 200
    state = c.services.releases.check()
    assert state["available"] == "abcdef1" and state["badge"] == "New commit available"
    assert "New commit available" in c("/")[1] and ">\n            Update\n" in c("/")[1]  # no version to name
    c.json("/update/start", method="POST")
    wait_for_update(c)
    assert c.started == [{"channel": "latest", "version": None, "branch": ""}]
    assert c.services.releases.badge() == "Restart to use v2.8.5"  # installed: it runs after a restart


@pytest.mark.parametrize(
    "path, body",
    [
        ("/update/start", {"version": "latest"}),
        ("/update/start", {"version": "v2.9.0-rc1"}),
        ("/update/start", ["v2.7.0"]),
    ],
)
def test_bad_release_picks_are_400s(release_client, path, body):
    assert release_client(path, method="POST", body=body)[0] == 400


def test_update_start_without_a_content_length(release_client):
    """curl -X POST sends no Content-Length header; that's the channel's update, not a bad body."""
    c = release_client

    def post_without_length(path):
        status = []
        environ = {
            "REQUEST_METHOD": "POST",
            "PATH_INFO": path,
            "QUERY_STRING": "",
            "SERVER_NAME": "test",
            "SERVER_PORT": "80",
            "SERVER_PROTOCOL": "HTTP/1.1",
            "wsgi.url_scheme": "http",
            "wsgi.input": io.BytesIO(b""),
            "wsgi.errors": io.StringIO(),
            "HTTP_AUTHORIZATION": AUTH,
        }
        b"".join(c.app(environ, lambda s, h, exc_info=None: status.append(s)))
        return int(status[0].split()[0])

    assert post_without_length("/update/start") == 202
    wait_for_update(c)
    assert c.started == [{"channel": "releases", "version": None, "branch": ""}]


def test_unknown_update_channel_is_a_400(release_client):
    assert release_client("/config/edit/update.channel/nightly")[0] == 400
    assert release_client.services.config.data.update.channel == "releases"


# ---- dev_mode: updating from a branch --------------------------------------------------------------------------


@pytest.fixture
def dev_client(make_app):
    """A map with dev_mode on, set in config.json by hand."""
    from metarmap.releases import ReleaseCheck

    app = make_app()
    app.config.data.dev_mode = True
    data = lambda: app.config.data  # noqa: E731 (saving replaces it)
    app.releases = ReleaseCheck(
        channel=lambda: data().update_channel(),
        branch=lambda: data().update.branch,
        dev_mode=lambda: data().dev_mode,
        current="2.8.4",
        git=fake_git(),
    )
    app.releases.load_build()
    started = []

    def run_update(progress, **kwargs):
        started.append(kwargs)
        return SimpleNamespace(ok=True, changed=True, target="fedcba9", message="Installed", errors=[])

    c = Client(create_app(app, ip="10.0.0.2", updates=control.Updates(run_update)))
    c.services, c.started = app, started
    yield c
    app.display.stop()


def test_no_branch_choice_without_dev_mode(release_client):
    c = release_client
    c.services.releases.check()
    body = c("/config")[1]
    assert '<option value="branch"' not in body and 'id="update-branch"' not in body
    assert 'id="update-channel" data-key="update.channel" data-check-update>' in body
    assert 'id="update-check"' in body and 'data-call="/update/check"' not in body  # app.js runs it, locking the card
    assert c("/config/edit/update.channel/branch")[0] == 400
    assert c("/config/edit/dev_mode/true")[0] == 400  # config.json only
    assert c.services.config.data.dev_mode is False


def test_dev_mode_lists_the_branches(dev_client):
    c = dev_client
    c.services.releases.check()
    body = c("/config")[1]
    assert '<option value="branch">Branch</option>' in body
    assert 'id="update-branch-row" hidden' in body  # until Branch is picked
    assert '<option value="" selected disabled>Pick a branch</option>' in body
    assert 'id="update-branch" data-key="update.branch" data-check-update>' in body  # a pick runs Check now
    assert 'id="update-channel" data-key="update.channel" data-check-update>' in body
    assert '<option value="feature/radar">feature/radar</option>' in body
    assert c.json("/api/status", auth=False)["update"]["branches"] == ["feature/radar", "master"]


def test_software_controls_in_order(dev_client):
    c = dev_client
    c.services.releases.check()
    card = c("/config")[1].split('id="updates"', 1)[1].split('id="speech"', 1)[0]
    marks = ['id="update-channel"', 'id="update-branch"', 'id="update-check"', 'id="release-pick"', 'id="update-run"']
    places = [card.index(m) for m in marks]
    assert places == sorted(places), places
    assert "data-install-release" in card and "data-update" in card
    assert card.count('autocomplete="off"') == 3  # Firefox keeps a disabled state over a reload otherwise
    assert 'id="update-check" data-call' not in card and "Check now</button>" in card


def test_software_card_can_be_redrawn_in_place(release_client):
    c = release_client
    c.json("/update/check")
    body = c("/config")[1]
    assert body.count('id="updates"') == 1  # app.js swaps this one section for the fresh page's
    assert re.search(r'data-tab="system">System\s*<span class="tab-dot"', body)  # redrawn with it
    js = c("/static/app.js")[1]
    assert "refreshUpdateCard" in js and "update-badge" in js and "getElementById('updates')" in js


def test_release_picker_in_every_mode(release_client):
    c = release_client
    for channel in ("releases", "latest"):
        c("/config/edit/update.channel/" + channel)
        c.services.releases.check()
        body = c("/config")[1]
        assert 'id="release-pick"' in body and "data-install-release" in body, channel
        assert '<option value="v2.7.0"' in body


def test_release_picker_without_releases_is_off(make_app):
    from metarmap.releases import ReleaseCheck

    app = make_app()
    app.releases = ReleaseCheck(channel=lambda: "releases", current="2.8.4", git=fake_git(tags=()))
    app.releases.check()
    c = Client(create_app(app, ip="10.0.0.2"))
    try:
        body = c("/config")[1]
    finally:
        app.display.stop()
    assert 'id="release-pick" disabled data-none' in body and "No releases yet" in body
    assert "data-install-release disabled data-none" in body


def test_update_from_a_branch(dev_client):
    c = dev_client
    assert c("/config/edit/update.channel/branch")[0] == 200
    assert c("/config/edit/update.branch/feature/radar")[0] == 200  # a / in the name (the server decodes %2F)
    assert c.services.config.data.update.branch == "feature/radar"
    state = c.services.releases.check()
    assert state["available"] == "fedcba9" and state["badge"] == "New commit on feature/radar"
    body = c("/config")[1]
    assert 'id="update-branch-row">' in body and '<option value="feature/radar" selected>feature/radar</option>' in body
    assert "A newer commit is on feature/radar (fedcba9)." in body
    c.json("/update/start", method="POST")
    wait_for_update(c)
    assert c.started == [{"channel": "branch", "version": None, "branch": "feature/radar"}]


def test_a_branch_gone_from_github_is_still_shown(dev_client):
    c = dev_client
    c("/config/edit/update.channel/branch")
    c("/config/edit/update.branch/old-work")
    c.services.releases.check()
    body = c("/config")[1]
    assert '<option value="old-work" selected>old-work (not on GitHub)</option>' in body
    assert "There's no branch old-work on GitHub." in body
    assert c.services.releases.state()["available"] is None


@pytest.mark.parametrize("name", ["-x", "a..b", "has space"])
def test_bad_branch_names_are_400s(dev_client, name):
    assert dev_client("/config/edit/update.branch/" + name.replace(" ", "%20"))[0] == 400


def test_dev_mode_off_acts_as_releases(dev_client):
    c = dev_client
    c("/config/edit/update.channel/branch")
    c("/config/edit/update.branch/feature/radar")
    c.services.config.data.dev_mode = False  # turned off by hand
    state = c.services.releases.check()
    assert state["available"] == "v2.8.5", state
    assert '<option value="releases" selected>Releases</option>' in c("/config")[1]
    c.json("/update/start", method="POST")
    wait_for_update(c)
    assert c.started[0]["channel"] == "releases"
    assert c.services.config.data.update.channel == "branch"  # kept for when dev_mode is back on


def test_software_is_first_in_the_system_tab(release_client):
    body = release_client("/config")[1]
    system = body.split('data-panel="system"', 1)[1]
    assert system.index('id="updates"') < system.index('id="access"')
    assert 'class="tab-dot"' not in body  # not checked for updates yet
    release_client("/update/check")
    # v2.8.5 is out, so the System tab has a dot, like the header's badge
    body = release_client("/config")[1]
    assert re.search(r'data-tab="system">System\s*<span class="tab-dot" title="Update available: v2.8.5"', body)


def test_no_update_dot_when_up_to_date(client):
    assert 'class="tab-dot"' not in client("/config")[1]


def test_check_now_and_status(release_client):
    c = release_client
    assert c("/update/check", auth=False)[0] == 401
    assert c.json("/update/check")["available"] == "v2.8.5"
    update = c.json("/api/status", auth=False)["update"]
    assert update["current"] == "2.8.4" and update["available"] == "v2.8.5" and update["channel"] == "releases"
    assert update["releases"] == ["v2.8.5", "v2.8.4", "v2.7.0"] and update["error"] is None


def unreleased_client(make_app, **git):
    from metarmap.releases import ReleaseCheck

    app = make_app()
    app.releases = ReleaseCheck(channel=lambda: "releases", current="2.8.4", git=fake_git(**git))
    app.releases.load_build()
    c = Client(create_app(app, ip="10.0.0.2"))
    c.services = app
    return c


def test_header_on_a_release(release_client):
    home = release_client("/")[1]
    assert "build-pill" not in home and "unreleased" not in home
    assert '<span class="host">10.0.0.2 · v2.8.4</span>' in home


def test_header_on_unreleased_commits(make_app):
    c = unreleased_client(make_app, described="v2.8.4-3-g1234567")
    for path in ("/", "/map", "/config"):
        body = c(path)[1]
        assert (
            f'<a class="build-pill" href="https://github.com/dman776/metarmap2/commit/{SHA}" target="_blank" '
            'rel="noopener" title="This commit on GitHub">Unreleased: 3 commits after v2.8.4</a>'
        ) in body
        assert '<span class="host unreleased">10.0.0.2 · v2.8.4 +3 · 1234567</span>' in body
    assert f"Version {__version__}" in c("/")[1] and "(v2.8.4+3, commit 1234567)" in c("/")[1]  # the footer
    assert c.json("/api/status", auth=False)["build"]["pill"] == "Unreleased: 3 commits after v2.8.4"
    c.services.display.stop()


def test_header_with_local_changes(make_app):
    c = unreleased_client(make_app, modified=True)
    body = c("/")[1]
    assert "Modified: local changes to v2.8.4</a>" in body and "v2.8.4 · 1234567*" in body
    assert "commit 1234567, modified)" in body
    c.services.display.stop()


def test_status_without_the_check(services):
    assert api.status(services, "")["update"] is None


# ---- view data ------------------------------------------------------------------------------------------------


def test_stations_and_summary(services):
    s = views.stations(services.config.airports, services.metars.data)
    assert [x["code"] for x in s] == ["KHOU", "KIAH", "KDKR"]
    assert views.summary(s) == {
        "counts": {"VFR": 1, "MVFR": 0, "IFR": 1, "LIFR": 0},
        "no_data": ["KDKR"],
        "below_vfr": [s[1]],
    }


def test_below_vfr_is_worst_first():
    s = [{"code": c, "cat": cat} for c, cat in (("A", "MVFR"), ("B", "LIFR"), ("C", "VFR"), ("D", "IFR"))]
    assert [x["code"] for x in views.summary(s)["below_vfr"]] == ["B", "D", "A"]


def test_sun_schedule_flags_the_current_period():
    levels = Settings().led.brightness
    schedule = views.sun_schedule(SUN, levels, now=SUN["sunrise"] + timedelta(minutes=1))
    assert [(s["name"], s["level"], s["current"]) for s in schedule] == [
        ("Dawn", levels.dimmed, False),
        ("Sunrise", levels.normal, True),
        ("Sunset", levels.dimmed, False),
        ("Dusk", levels.off, False),
    ]
    at_dusk = views.sun_schedule(SUN, levels, now=SUN["dusk"])
    assert [s["name"] for s in at_dusk if s["current"]] == ["Dusk"]
    before_dawn = views.sun_schedule(SUN, levels, now=SUN["dawn"] - timedelta(minutes=1))
    assert [s["name"] for s in before_dawn if s["current"]] == ["Dusk"]
    assert views.sun_schedule({}, levels) == []


def test_home_brightness_schedule_labels_current_period(client, monkeypatch):
    """The Home template must render the current style, not the old next style."""
    levels = client.services.config.data.led.brightness
    current = views.sun_schedule(SUN, levels, now=SUN["sunrise"])
    monkeypatch.setattr(views, "brightness_schedule", lambda *args, **kwargs: current)
    body = client("/")[1]
    assert "Sunrise · current" in body
    assert 'class="current "' in body
    assert "· next" not in body


def test_home_quiet_hours_row_labels_current(client, monkeypatch):
    """The overridden Quiet Hours row must also get the same current highlight."""
    levels = client.services.config.data.led.brightness
    current = views.sun_schedule(SUN, levels, now=SUN["sunrise"])
    for row in current:
        row["current"] = False
    current.append(
        {
            "name": "Quiet hours",
            "start": "17:00",
            "end": "05:00",
            "level": 0.0,
            "current": True,
            "muted": False,
            "quiet_event": True,
        }
    )
    monkeypatch.setattr(views, "brightness_schedule", lambda *args, **kwargs: current)
    body = client("/")[1]
    assert "Quiet hours · current" in body
    assert 'class="quiet-row current"' in body
    assert "· next" not in body


def test_map_settings_pick_the_chart_covering_the_airports(services):
    sectionals = views.load_sectionals()
    stations = views.stations(services.config.airports, services.metars.data)
    m = Settings().geo.map
    m.chart, m.chart_type = "", "nonsense"
    settings = views.map_settings(m, sectionals, stations)
    assert settings["chart"] == "Houston"
    assert settings["chart_bounds"]["name"] == "Houston"
    assert settings["chart_type"] == "sectional" and settings["chart_service"] == "VFR_Sectional"


def test_is_login():
    web_server = Settings().web_server
    assert views.is_login(web_server, "METAR", "map")
    assert not views.is_login(web_server, "metar", "MAP")


# ---- the server answers requests in parallel ------------------------------------------------------------------


def test_a_slow_fetch_does_not_hold_up_other_requests(services):
    import urllib.request

    from metarmap.web import serve

    release, started = threading.Event(), threading.Event()

    def slow_fetch():
        started.set()
        release.wait(10)  # like aviationweather.gov taking its time

    services.metars.fetch = slow_fetch
    services.metars.last_fetch_ok, services.metars.locate_failed = True, False  # nothing to retry
    services.metars.station_names = lambda: {}  # /fetch names new airports after the fetch
    services.config.fill_names = lambda names: None
    statuses = []
    server = serve(create_app(services, ip="10.0.0.2"), "127.0.0.1", 0)
    base = f"http://127.0.0.1:{server.server_port}"
    try:
        fetch = threading.Thread(
            target=lambda: statuses.append(urllib.request.urlopen(base + "/fetch", timeout=15).status)
        )
        fetch.start()
        assert started.wait(5)
        with urllib.request.urlopen(base + "/api/live", timeout=3) as response:  # answers while /fetch waits
            assert json.loads(response.read())["leds"][0]["code"] == "KHOU"
        assert fetch.is_alive()
        release.set()
        fetch.join(10)
        assert not fetch.is_alive() and statuses == [200]
    finally:
        release.set()
        server.shutdown()
        server.server_close()


# ---- Config > Access: the login and Wi-Fi -----------------------------------------------------------------------


@pytest.fixture
def linux(monkeypatch):
    """Records Linux password changes instead of making them; fail=True makes chpasswd fail."""
    calls = SimpleNamespace(passwords=[], fail=False)

    def set_login_password(password):
        if calls.fail:
            raise control.system.ChangeFailed("chpasswd failed: simulated")
        calls.passwords.append(password)
        return "changed for pi"

    monkeypatch.setattr(control.system, "set_login_password", set_login_password)
    return calls


def test_change_the_login(client, linux):
    status, body = client("/config/login", method="POST", body={"user": "Pilot", "password": "n3w pass"})
    assert status == 200 and json.loads(body) == {"user": "pilot", "linux_password": "changed for pi"}
    assert linux.passwords == ["n3w pass"]  # the Pi's login user gets the same password
    web = client.services.config.data.web_server
    assert (web.user, web.password) == ("pilot", "n3w pass")
    assert client("/config", auth=True)[0] == 401  # the old login no longer works
    assert client("/config", auth="pilot:n3w pass")[0] == 200


def test_change_only_the_user_name(client, linux):
    assert client("/config/login", method="POST", body={"user": "pilot"})[0] == 200
    assert linux.passwords == []
    assert client.services.config.data.web_server.password == "map"


def test_nothing_changes_if_the_linux_password_fails(client, linux):
    linux.fail = True
    status, body = client("/config/login", method="POST", body={"user": "pilot", "password": "n3w pass"})
    assert status == 500 and "nothing was changed" in body
    web = client.services.config.data.web_server
    assert (web.user, web.password) == ("metar", "map")


@pytest.mark.parametrize(
    "body",
    [
        {"user": "two words", "password": "n3w pass"},
        {"user": "a:b"},
        {"user": "pilot", "password": "line\nbreak"},
        ["not", "an", "object"],
    ],
)
def test_bad_logins_change_nothing(client, linux, body):
    assert client("/config/login", method="POST", body=body)[0] == 400
    assert linux.passwords == []  # checked before the Linux password is touched
    assert client.services.config.data.web_server.user == "metar"


def test_login_and_wifi_need_a_login(client):
    assert client("/config/login", method="POST", body={"user": "x"}, auth=False)[0] == 401
    assert client("/config/wifi", method="POST", body={"ssid": "x"}, auth=False)[0] == 401
    assert client("/config/login")[0] == 405  # never by GET, so passwords stay out of URLs


def test_switch_wifi(client, monkeypatch):
    switched = threading.Event()
    calls = []
    monkeypatch.setattr(control, "WIFI_DELAY", 0)
    monkeypatch.setattr(control.system, "current_wifi", lambda: "HomeNet")
    monkeypatch.setattr(
        control.system,
        "set_wifi",
        lambda ssid, password: calls.append((ssid, password)) or switched.set() or "switching",
    )
    status, body = client("/config/wifi", method="POST", body={"ssid": " Cabin ", "password": "pinecones"})
    assert status == 202 and json.loads(body) == {"ssid": "Cabin", "current": "HomeNet", "delay": 0}
    assert switched.wait(5)  # after answering, in the background
    assert calls == [("Cabin", "pinecones")]


def test_bad_wifi_is_refused(client, monkeypatch):
    monkeypatch.setattr(control.system, "set_wifi", lambda *a: pytest.fail("must not switch"))
    assert client("/config/wifi", method="POST", body={"ssid": "Cabin", "password": "short"})[0] == 400
    assert client("/config/wifi", method="POST", body={"ssid": ""})[0] == 400


def test_config_page_shows_access(client, monkeypatch):
    monkeypatch.setattr(control.system, "current_wifi", lambda: "HomeNet")
    monkeypatch.setattr(control.system, "login_user", lambda: "pi")
    monkeypatch.setattr(control.system, "is_root", lambda: True)
    monkeypatch.setattr(control.system, "is_raspberry_pi", lambda: False)  # e.g. another Linux machine as root
    assert "login gets the same password" not in client("/config")[1]
    monkeypatch.setattr(control.system, "is_raspberry_pi", lambda: True)
    body = client("/config")[1]
    assert 'data-form="/config/login"' in body and 'data-form="/config/wifi"' in body
    assert "Now on <b>HomeNet</b>" in body and "<b>pi</b> login gets the same password" in body
    monkeypatch.setattr(control.system, "is_root", lambda: False)  # e.g. on a laptop: it won't change
    monkeypatch.setattr(control.system, "current_wifi", lambda: None)
    body = client("/config")[1]
    assert "login gets the same password" not in body and "Now on" not in body


# ---- the OLED on and off, live ----------------------------------------------------------------------------------


def test_turn_the_oled_off_and_on(client):
    app = client.services
    app.display.start()
    assert client("/config/edit/display_screen.enabled/false")[0] == 200
    app.display._thread.join(5)
    assert not app.display.is_alive() and app.display.screen is None
    assert client.json("/api/live")["display"] == {"enabled": False, "on": False, "screen": None}
    assert client("/config/edit/display_screen.enabled/true")[0] == 200  # e.g. from Home Assistant
    assert app.display.is_alive()
    assert client.json("/api/live")["display"]["enabled"] is True


def test_turning_off_an_airports_oled_switch(client):
    """The Airports page's switch sends false, which the server must take (it used to get "-": a 400)."""
    app = client.services
    assert client("/config/airports/0/display/true")[0] == 303
    assert client("/config/airports/0/display/false")[0] == 303
    assert app.config.airports[0].display is False
    assert client("/config/airports/0/display/-")[0] == 400  # what the page used to send


# ---- the Home page's OLED switch (not saved, like the brightness) -----------------------------------------------


def test_home_page_oled_switch(client):
    app = client.services
    app.display.start()
    assert 'id="oled-on"' in client("/")[1] and "checked" in client("/")[1].split('id="oled-on"')[1][:40]

    assert client("/display/off")[0] == 200
    app.display._thread.join(5)
    assert not app.display.is_alive() and app.display.screen is None
    live = client.json("/api/live")["display"]
    assert live == {"enabled": True, "on": False, "screen": None}  # the Map page shows the screen as off
    assert client.json("/api/status")["display"] == {"enabled": True, "on": False}
    assert app.config.data.display_screen.enabled is True  # not saved: Config still says enabled

    app_module.watch_display(app)  # the watchdog leaves it off
    assert not app.display.is_alive()

    assert client("/display/on")[0] == 200
    assert app.display.is_alive() and client.json("/api/live")["display"]["on"] is True
    assert client("/display/maybe")[0] == 400


def test_no_oled_switch_when_turned_off_in_config(client):
    client("/config/edit/display_screen.enabled/false")
    assert 'id="oled-on"' not in client("/")[1]
    assert client("/display/on")[0] == 409
    assert not client.services.display.is_alive()


# ---- the Remote page ---------------------------------------------------------------------------------------------


def test_the_web_pages_are_metarmap2_web(client):
    """B56: the web UI is MetarMap2 Web; the kiosk page has its own name (test_remote_page)."""
    status, body = client("/map", auth=False)
    assert status == 200 and "<title>Map · MetarMap2 Web</title>" in body
    assert "MetarMap2 Web\n" in body  # the brand beside the logo
    menu = body[body.index('<nav class="nav"') : body.index("</nav>")]
    assert [x.split('"')[1] for x in menu.split("<a href=")[1:]] == ["/", "/metars", "/map", "/cockpit", "/config"]
    assert '<a href="/cockpit">Cockpit</a>' in menu
    assert "Live mirror of the Chart and the Micro. Click an airport for its weather." in body


def test_home_screen_icon_is_a_180_px_png():
    """What iOS draws on the Home Screen (rounding the corners itself): the favicon's plane, filling the square."""
    with open(os.path.join(site.STATIC_DIR, "apple-touch-icon.png"), "rb") as f:
        data = f.read()
    assert data.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">II", data[16:24]) == (180, 180)


def test_remote_page(client):
    app = client.services
    status, body = client("/cockpit", auth=False)  # it changes nothing that's saved: no login
    assert status == 200
    assert "<title>Cockpit · MetarMap2</title>" in body  # MetarMap2 Cockpit (B56)
    assert '<meta name="apple-mobile-web-app-title" content="Cockpit">' in body
    assert '<span class="r-brand-name">Cockpit</span>' in body  # beside the logo
    assert '<body class="kiosk" data-version=' in body and 'class="topbar"' not in body and 'class="foot"' not in body
    assert 'name="apple-mobile-web-app-capable" content="yes"' in body
    assert '<link rel="apple-touch-icon" href="/static/apple-touch-icon.png">' in body  # the Home Screen icon
    assert "apple-touch-icon" not in client("/", auth=False)[1]  # the other pages are not Home Screen apps
    assert [t.split('"')[0] for t in body.split('data-tab="')[1:]] == ["visualizer", "map", "info"]
    assert 'id="info" role="tabpanel" aria-labelledby="tab-info" data-mode="locate" hidden' in body
    # the Map tab: map.js is only loaded when it opens
    assert 'id="r-map" role="tabpanel" aria-labelledby="tab-map" hidden' in body
    assert 'data-script="/static/map.js?v=' in body and '<script src="/static/map.js' not in body
    assert 'id="map-settings"' in body and "leaflet.js" in body
    assert body.count("data-vis=") == len(app.renderer.visualizers)
    assert 'data-vis="0" data-id="flight_category" data-name="Flight Category"' in body
    # each chip has its visualizer's icon, from the page's sprite
    assert body.count('<symbol id="vi-') == len(icons.SHAPES)
    assert '<use href="#vi-plane"/></svg>Flight Category<span class="skip-badge"' in body
    assert 'id="r-legend"' in body and 'class="legend"' in body
    assert 'id="brightness"' in body and "data-update" not in body
    assert "<dialog" not in body  # nothing opens them here; a browser without <dialog> would show them
    codes = [a.code for a in app.config.airports if a.code]
    assert body.count('class="r-apt') == len(codes)
    assert f'data-call="/locate/0" data-then="none"\n                    data-station="{codes[0]}"' in body
    assert 'class="r-modes"' not in body  # no speech: Locate is all Info does
    assert 'id="station-search"' in body  # more than 12 airports
    assert 'id="r-paused" hidden' in body  # Flight Category isn't exclusive
    # the Map tab's visualizer picker: the same buttons as the Map page, and the active one
    choices = body.split('<div id="vis-choices"')[1].split('<div id="legend-source"')[0]
    assert choices.count('<button class="vis-opt') == len(app.renderer.visualizers)  # Rainbow and Chase too
    assert 'data-id="rainbow"' in choices and 'data-id="chase"' in choices
    assert 'data-active-id="flight_category" data-active-name="Flight Category"' in choices
    map_body = client("/map", auth=False)[1]
    assert map_body.split('<div id="vis-choices"')[1].split('<div id="legend-source"')[0].strip() == choices.strip()


def test_remote_controls_need_no_login(client):
    for path in (
        "/visualizer/1",
        "/visualizer/next",
        "/brightness/0.4",
        "/display/on",
        "/locate/0",
        "/map/legend",
        "/api/live",
    ):
        assert client(path, auth=False)[0] == 200, path


@pytest.mark.parametrize("path", ["/visualizer/next", "/visualizer/previous", "/visualizer/wind", "/visualizer/3"])
def test_a_visualizer_picked_by_hand_restarts_the_auto_rotate_countdown(client, path):
    """Home, Map, Remote and Home Assistant all pick through these: the new one shows for the whole delay."""
    app = client.services
    client("/visualizer/auto_rotate/on", auth=False)
    (job,) = app.scheduler.get_jobs("rotate_visualizer")
    job.next_run = datetime.now() + timedelta(seconds=2)  # nearly time to rotate
    assert client(path, auth=False)[0] == 200
    live = client.json("/api/live", auth=False)
    delay = app.config.data.visualizer.auto_rotate.delay_seconds
    assert delay - 1 <= live["visualizer"]["autoRotate"]["next"] - live["now"] <= delay


def test_remote_auto_rotate_switch(client):
    app = client.services
    assert 'id="auto-rotate" class="switch" type="checkbox">' in client("/cockpit", auth=False)[1]
    assert client.json("/api/live", auth=False)["visualizer"]["autoRotate"] == {
        "enabled": False,
        "seconds": app.config.data.visualizer.auto_rotate.delay_seconds,
        "next": None,
        "skip": [],
    }
    assert client("/visualizer/auto_rotate/on", auth=False)[0] == 200  # saved, but no login: only this setting
    assert app.config.data.visualizer.auto_rotate.enabled
    (job,) = app.scheduler.get_jobs("rotate_visualizer")
    assert client.json("/api/live")["visualizer"]["autoRotate"]["next"] == job.next_run.timestamp()
    assert 'id="auto-rotate" class="switch" type="checkbox" checked' in client("/cockpit")[1]
    assert client("/visualizer/auto_rotate/off", auth=False)[0] == 200
    assert not app.config.data.visualizer.auto_rotate.enabled and not app.scheduler.get_jobs("rotate_visualizer")
    assert client("/visualizer/auto_rotate/maybe", auth=False)[0] == 400


def test_auto_rotate_has_no_next_change_while_a_forecast_step_is_held(client):
    """A held forecast step makes auto-rotate wait: next is null (enabled stays true) until the pin runs out."""
    app = client.services
    clock = FakeClock()
    app.renderer._clock = clock
    client("/visualizer/auto_rotate/on", auth=False)
    assert isinstance(client.json("/api/live", auth=False)["visualizer"]["autoRotate"]["next"], float)
    client("/visualizer/flight_category_forecast", auth=False)
    assert client.json("/api/forecast-step", method="POST", body={"index": 2}, auth=False)["ok"] is True
    held = client.json("/api/live", auth=False)["visualizer"]["autoRotate"]
    assert held["enabled"] is True and held["next"] is None
    clock.advance(app.config.data.visualizer.forecast_pin_minutes * 60 + 1)  # the pin's time is up
    over = client.json("/api/live", auth=False)["visualizer"]["autoRotate"]
    assert over["enabled"] is True and isinstance(over["next"], float)


def test_skip_and_unskip_a_visualizer(client):
    """Press and hold on the Cockpit (and the Copilot): saved in visualizer.auto_rotate.skip, no login."""
    app = client.services
    skip = lambda: app.config.data.visualizer.auto_rotate.skip  # noqa: E731

    status, body = client("/visualizer/wind/skip", auth=False)
    assert status == 200
    assert json.loads(body) == {"id": "wind", "skipped": True, "skip": ["wind"]}
    assert skip() == ["wind"]
    assert json.loads(client("/visualizer/wind/skip", auth=False)[1])["skip"] == ["wind"]  # again: the same
    assert json.loads(client("/visualizer/3/skip", auth=False)[1])["skip"] == ["wind", "wind_direction"]  # a number

    # saved to config.json, and the same list /config/edit shows
    assert json.loads(pathlib.Path(app.config._file).read_text())["visualizer"]["auto_rotate"]["skip"] == [
        "wind",
        "wind_direction",
    ]
    assert client.json("/api/status", auth=False)["config"]["visualizer.auto_rotate.skip"] == skip()

    assert json.loads(client("/visualizer/wind/unskip", auth=False)[1]) == {
        "id": "wind",
        "skipped": False,
        "skip": ["wind_direction"],
    }
    assert json.loads(client("/visualizer/wind/unskip", auth=False)[1])["skip"] == ["wind_direction"]  # again
    assert skip() == ["wind_direction"]

    # the running one can be skipped: it keeps running, and the buttons still pick it
    client("/visualizer/precipitation")
    assert client("/visualizer/precipitation/skip", auth=False)[0] == 200
    assert app.renderer.visualizer[1].id == "precipitation"
    assert client("/visualizer/precipitation", auth=False)[0] == 200

    for unknown in ("nope", "99", "-1"):
        assert client(f"/visualizer/{unknown}/skip", auth=False)[0] == 400
        assert client(f"/visualizer/{unknown}/unskip", auth=False)[0] == 400
    assert client("/visualizer/next/skip", auth=False)[0] == 400
    assert client("/visualizer/auto_rotate/skip", auth=False)[0] == 400


def test_skip_leaves_at_least_one_visualizer_and_never_an_exclusive_one(client):
    app = client.services
    rotating = [v.id for v in app.renderer.visualizers if not v.exclusive]
    exclusive = [v.id for v in app.renderer.visualizers if v.exclusive]
    assert exclusive
    for vid in rotating[:-1]:
        assert client(f"/visualizer/{vid}/skip", auth=False)[0] == 200
    last = rotating[-1]
    status, body = client(f"/visualizer/{last}/skip", auth=False)
    assert status == 400 and "last visualizer" in body
    assert app.config.data.visualizer.auto_rotate.skip == rotating[:-1]
    assert client(f"/visualizer/{rotating[0]}/unskip", auth=False)[0] == 200  # and one more can go
    assert client(f"/visualizer/{last}/skip", auth=False)[0] == 200

    for vid in exclusive:  # always left out already: nothing to save
        status, body = client(f"/visualizer/{vid}/skip", auth=False)
        assert status == 400 and "always left out" in body
        assert json.loads(client(f"/visualizer/{vid}/unskip", auth=False)[1])["skipped"] is False


def test_skipped_visualizers_in_the_api_and_the_cockpit(client):
    app = client.services
    status = lambda: {v["id"]: v["skipped"] for v in client.json("/api/status", auth=False)["visualizers"]}  # noqa: E731
    assert not any(status().values())
    assert client.json("/api/live", auth=False)["visualizer"]["autoRotate"]["skip"] == []
    client("/visualizer/wind/skip", auth=False)
    assert status()["wind"] is True and status()["wind_gusts"] is False
    assert client.json("/api/live", auth=False)["visualizer"]["autoRotate"]["skip"] == ["wind"]

    body = client("/cockpit", auth=False)[1]
    assert body.count('<span class="skip-badge"') == len(app.renderer.visualizers)  # the badge is in each chip
    assert body.count('class="chip skipped"') == 1
    assert 'class="chip skipped" type="button" aria-pressed="false" data-call="/visualizer/wind"' in body
    assert 'data-id="wind"' in body and 'id="r-toast"' in body
    js = client("/static/cockpit.js", auth=False)[1]
    for text in ("PRESS_MS = 600", "touchstart", "mousedown", "contextmenu", "/skip", "/unskip", "autoRotate.skip"):
        assert text in js
    assert (
        "PointerEvent" not in js
        and "pointerdown" not in js.split("press and hold a visualizer")[1].split("auto-rotate: the switch")[0]
    )
    css = client("/static/style.css", auth=False)[1]
    assert "-webkit-touch-callout: none" in css and ".skip-badge" in css


def test_remote_page_follows_the_map(client):
    app = client.services
    app.display.start()
    assert 'id="oled-on" class="switch" type="checkbox" checked' in client("/cockpit")[1]
    client("/visualizer/rainbow")  # Rainbow: locate is paused
    client("/config/edit/led.virtual_count/1")
    client("/config/airports/50/code/KDWH")
    body = client("/cockpit")[1]
    assert '<div class="name" id="r-vis-name">Rainbow</div>' in body
    assert '<span class="badge warn" id="r-paused">Locate is paused by Rainbow</span>' in body
    assert 'class="r-grid paused"' in body
    assert 'class="r-apt virtual" type="button" data-call="/locate/50"' in body
    client("/config/edit/display_screen.enabled/false")
    assert 'id="oled-on"' not in client("/cockpit")[1]


# ---- airport names ----------------------------------------------------------------------------------------------


def test_a_new_code_gets_its_name(client, monkeypatch):
    app = client.services
    monkeypatch.setattr(app.metars, "fetch", lambda: None)
    monkeypatch.setattr(app.metars, "name_for", lambda code: {"KDWH": "Houston/D W Hooks Mem"}.get(code, ""))
    client("/config/airports/0/name/My%20field")
    assert client("/config/airports/0/code/kdwh")[0] == 303
    assert (app.config.airports[0].code, app.config.airports[0].name) == ("KDWH", "Houston/D W Hooks Mem")
    assert client("/config/airports/0/code/KXXX")[0] == 303  # unknown: no name
    assert app.config.airports[0].name == ""


def test_script_links_change_with_the_static_files(client, monkeypatch, tmp_path):
    """The version alone stays the same between releases: browsers would keep running a cached, older app.js."""
    from metarmap.web import site

    (tmp_path / "app.js").write_text("")
    monkeypatch.setattr(site, "STATIC_DIR", str(tmp_path))
    first = site.assets_version()
    assert f'/static/app.js?v={first}"' in client("/")[1] and first.startswith(__version__ + ".")
    os.utime(tmp_path / "app.js", (0, 2_000_000_000))
    assert site.assets_version() != first
    assert f'/static/style.css?v={site.assets_version()}"' in client("/")[1]


# ---- mock METARs (dev_mode) on the Airports page ------------------------------------------------------------------

MOCK = "METAR KHOU 272353Z AUTO 08003KT 1/2SM FG OVC002 21/21 A3014 RMK AO2"


@pytest.fixture
def dev_map(make_app):
    app = make_app(dev_mode=True)
    c = Client(create_app(app, ip="10.0.0.2"))
    c.services = app
    yield c
    app.display.stop()


def mock(c, pixel, text):
    return c("/config/airports/mock", method="POST", body={"pixel": pixel, "metar": text})


def test_no_mock_field_without_dev_mode(client):
    assert "data-mock=" not in client("/config/airports")[1]
    assert mock(client, 0, MOCK)[0] == 400
    assert "mock_metar" not in client.services.config.airports[0]._extra


def test_a_mock_metar_replaces_the_real_one_at_once(dev_map):
    c = dev_map
    code = c.services.config.airports[0].code
    assert 'data-mock="0"' in c("/config/airports")[1]
    status, body = mock(c, 0, MOCK.replace("KHOU", code))
    assert status == 200 and json.loads(body)["flightCategory"] == "LIFR"
    assert c.services.config.airports[0]._extra["mock_metar"] == MOCK.replace("KHOU", code)  # saved in config.json
    assert c.services.metars.data[code].mock is True
    assert c.services.renderer.looks[0] == Look.solid(flightcategory.COLORS["LIFR"])  # on the LED now
    assert 'class="tag mock-tag">mock</span>' in c("/config/airports")[1]
    assert 'class="badge-mock"' in c("/metars")[1]
    live = c.json("/api/live")["leds"][0]
    assert live["mock"] is True and c.json(f"/api/metar/{code}")["mock"] is True
    assert next(a for a in c.json("/api/status")["airports"] if a["code"] == code)["mock"] is True
    assert mock(c, 0, "")[0] == 200  # empty: the real report again
    assert "mock_metar" not in c.services.config.airports[0]._extra and code not in c.services.metars.data


def test_bad_mock_metars(dev_map):
    c = dev_map
    assert mock(c, 0, "not a metar")[0] == 400
    assert mock(c, 0, "METAR KHOU 272353Z 08003KT 1/0SM FG OVC002 21/21 A3014")[0] == 400  # not a 500
    assert mock(c, 999, MOCK)[0] == 404
    assert c("/config/airports/mock", method="POST", body={"metar": MOCK})[0] == 400  # no pixel
    assert c("/config/airports/mock", method="POST", body={"pixel": 0, "metar": MOCK}, auth=False)[0] == 401


def test_a_mock_isnt_set_with_a_url(dev_map):
    code = dev_map.services.config.airports[0].code
    assert dev_map(f"/config/airports/edit/prop/{code}/mock_metar/KHOU%20272353Z")[0] == 400


def test_a_new_code_drops_the_mock(dev_map, monkeypatch):
    c = dev_map
    monkeypatch.setattr(c.services.metars, "fetch", lambda: None)
    monkeypatch.setattr(c.services.metars, "name_for", lambda code: "")
    mock(c, 0, MOCK)
    c("/config/airports/0/code/KDWH")
    assert "mock_metar" not in c.services.config.airports[0]._extra


# ---- spoken ATIS ---------------------------------------------------------------------------------------------------

HOBBY_ATIS = {
    "airport": "KHOU",
    "type": "combined",
    "code": "P",
    "datis": "HOU ATIS INFO P 1653Z. 11010KT 10SM SCT080 24/14 A3011 (THREE ZERO ONE ONE). LNDG AND DEPG RWY 13R. "
    "...ADVS YOU HAVE INFO P.",
    "time": "1653",
    "updatedAt": "2026-11-07T17:44:35Z",
}


def speaking_map(services, atis_on=True):
    """services with a speech server that answers with the text as "audio", and atis.info faked with Hobby's ATIS."""
    from metarmap.atis import Atis

    speech = services.config.data.speech
    speech.enabled, speech.wyoming_host, speech.atis = True, "192.168.0.14", atis_on
    services.speech = SimpleNamespace(
        audio=lambda text, force=False: b"RIFF" + text.encode(), health=lambda: (None, "")
    )
    answer = SimpleNamespace(status_code=200, json=lambda: [HOBBY_ATIS], raise_for_status=lambda: None)
    services.atis = Atis(lambda: speech.enabled and speech.atis, get=lambda *a, **k: answer, background=False)
    return Client(create_app(services, ip=""))


def test_atis_routes(services):
    c = speaking_map(services)
    status, body = c("/api/atis/khou", auth=False)
    assert status == 200 and c.headers["Content-Type"] == "text/plain; charset=utf-8"
    assert body.startswith("Hobby information Papa, one six five tree Zulu. Wind one one zero at one zero.")
    assert body.endswith("Landing and departing runway one tree right. Advise you have information Papa.")
    status, why = c("/api/atis/KIAH", auth=False)
    assert status == 404 and why == "KIAH has no digital ATIS"
    assert c("/api/atis/KXXX", auth=False) == (404, "KXXX isn't on the map")
    assert c.json("/api/atis", auth=False) == {
        "KHOU": [{"type": "combined", "code": "P", "time": "1653", "updatedAt": "2026-11-07T17:44:35Z"}]
    }


def test_atis_audio(services):
    c = speaking_map(services)
    status, body = c("/api/atis/khou.audio", auth=False)
    assert status == 200 and c.headers["Content-Type"] == "audio/wav"
    assert body == "RIFF" + c("/api/atis/KHOU", auth=False)[1]  # the words the text route gives, read aloud
    status, part = c("/api/atis/khou.audio", auth=False, headers={"Range": "bytes=0-3"})
    assert status == 206 and part == "RIFF"  # Safari's ranges, as for /api/speak
    assert c("/api/atis/KIAH.audio", auth=False)[0] == 404


def test_atis_off(services):
    c = speaking_map(services, atis_on=False)
    for path in ("/api/atis/KHOU", "/api/atis/KHOU.audio"):
        status, why = c(path, auth=False)
        assert status == 503 and "speech.atis" in why
    assert all(led["atis"] is False for led in api.live(services)["leds"])


def test_live_says_which_airports_have_an_atis(services):
    speaking_map(services)
    assert {led["code"]: led["atis"] for led in api.live(services)["leds"]} == {
        "KHOU": True,
        "KIAH": False,
        "KDKR": False,
    }
    services.config.data.speech.wyoming_host = ""  # no speech server: no ATIS to hear either
    assert not any(led["atis"] for led in api.live(services)["leds"])


def test_atis_setting(client):
    assert 'data-key="speech.atis"' in client("/config")[1]
    assert client("/config/edit/speech.atis/true")[0] == 200
    assert client.services.config.data.speech.atis is True


def test_the_metars_page_has_an_atis_button_where_there_is_one(client):
    speech = client.services.config.data.speech
    speech.enabled, speech.wyoming_host, speech.atis = True, "192.168.0.14", True
    client.services.atis = SimpleNamespace(available=lambda: {"KHOU", "KJFK"})  # KJFK: not on this map
    page = client("/metars")[1]
    assert re.findall(r'data-atis="(\w+)"', page) == ["KHOU"]
    speech.atis = False
    client.services.atis = SimpleNamespace(available=lambda: set())
    assert "data-atis=" not in client("/metars")[1]


# ---- reading along, and the Pronunciation page -----------------------------------------------------------------


def test_atis_lines(services):
    c = speaking_map(services)
    found = c.json("/api/atis/khou/lines", auth=False)
    assert found["code"] == "KHOU"
    assert found["entries"] == [{"type": "combined", "code": "P", "time": "1653", "updatedAt": "2026-11-07T17:44:35Z"}]
    assert found["lines"][0] == {
        "raw": "HOU ATIS INFO P 1653Z.",
        "said": "Hobby information Papa, one six five tree Zulu.",
    }
    assert found["lines"][1]["raw"].endswith("A3011 (THREE ZERO ONE ONE).")  # the FAA's own text
    assert found["lines"][-1] == {"raw": "ADVS YOU HAVE INFO P.", "said": "Advise you have information Papa."}
    assert " ".join(line["said"] for line in found["lines"]) == c("/api/atis/KHOU", auth=False)[1]
    assert c("/api/atis/KIAH/lines", auth=False)[0] == 404


def test_atis_lines_follow_the_tunings(services):
    from metarmap.settings import Tuning

    c = speaking_map(services)
    services.config.data.speech.tunings = [Tuning(text="LNDG AND DEPG", say="arriving and leaving", airport="KHOU")]
    said = [line["said"] for line in c.json("/api/atis/KHOU/lines", auth=False)["lines"]]
    assert "Arriving and leaving runway one tree right." in said


def test_awos_follows_the_tunings(services):
    from metarmap.settings import Tuning

    c = Client(create_app(services, ip=""))
    services.config.data.speech.tunings = [
        Tuning(text="Hobby", say="Hobbie", airport="KHOU"),
        Tuning(text="lightning", say="flashes"),  # every airport's, in the weather too
        Tuning(text="Crockett", say="Crock it", airport="KIAH"),  # another airport's: not KDKR's
    ]
    body = c("/api/speak/khou", auth=False)[1]
    assert body.startswith("Hobbie. Weather at") and "flashes observed." in body  # just as written
    assert c.json("/api/speak", auth=False)["KDKR"] == "Crockett. No weather report is available."


def test_hearing_a_tuning_before_saving_it(client):
    texts = []

    def audio(text, force=False):
        assert force  # it asks even while the server is left alone
        texts.append(text)
        return b"RIFF" + b"\0" * 40

    client.services.speech = SimpleNamespace(audio=audio)
    status, body = client("/config/say.audio?text=" + "eye%20ell%20%20ess")
    assert status == 200 and client.headers["Content-Type"] == "audio/wav" and body.startswith("RIFF")
    assert texts == ["eye ell ess"]  # spaces tidied
    assert client("/config/say.audio?text=%20")[0] == 400
    assert client("/config/say.audio?text=" + "a" * 201)[0] == 400
    assert client("/config/say.audio?text=hi", auth=False)[0] == 401  # any words at all: behind the login
    client.services.speech = None
    assert client("/config/say.audio?text=hi")[0] == 503


def test_saving_tunings(client):
    status, body = client("/config/tunings", method="POST", body={"tunings": [{"text": "mnstr", "say": "monster"}]})
    assert status == 200 and json.loads(body) == {"tunings": [{"text": "MNSTR", "say": "monster", "airport": ""}]}
    assert [t.text for t in client.services.config.data.speech.tunings] == ["MNSTR"]
    status, why = client("/config/tunings", method="POST", body={"tunings": [{"text": "MNSTR", "say": ""}]})
    assert status == 400 and "say MNSTR as what" in why
    assert client("/config/tunings", method="POST", body={"tunings": []}, auth=False)[0] == 401


def test_the_pronunciation_page(client):
    from metarmap.settings import Tuning

    speech = client.services.config.data.speech
    speech.enabled, speech.wyoming_host, speech.atis = True, "192.168.0.14", True
    speech.tunings = [Tuning(text="MNSTR", say="monster")]
    entry = {"type": "combined", "code": "P", "datis": "HOU ATIS INFO P 1653Z. TRSSH AND MNSTR ARR. CAUTION VNY TFC."}
    client.services.atis = SimpleNamespace(available=lambda: {"KHOU"}, entries=lambda code: [entry])
    status, page = client("/config/pronunciation")
    assert status == 200
    assert 'class="tn-text" value="MNSTR"' in page and 'class="tn-say" value="monster"' in page
    assert re.findall(r'data-suggest="(\w+)"', page) == ["TRSSH", "VNY"]  # MNSTR is tuned already
    assert '<option value="KHOU">KHOU</option>' in page and 'id="tn-try"' in page
    assert page.count('class="btn icon tn-play tn-hear"') == 1 and 'id="tn-hear-audio"' in page  # a speaker per row
    assert "Spoken weather is off" not in page
    config = client("/config")[1]
    # under the speech server (it's for the AWOS and the ATIS), not under Spoken ATIS
    assert config.index('href="/config/pronunciation"') < config.index("speech.atis")
    assert config.index('href="/config/pronunciation"') > config.index('id="speech-engine"')
    speech.enabled = False
    assert "Spoken weather is off" in client("/config/pronunciation")[1]
    assert client("/config/pronunciation", auth=False)[0] == 401


def test_the_pages_have_somewhere_to_read_along(client):
    speech = client.services.config.data.speech
    speech.enabled, speech.wyoming_host, speech.atis = True, "192.168.0.14", True
    client.services.atis = SimpleNamespace(available=lambda: {"KHOU"})
    assert 'id="atis-sheet"' in client("/metars")[1]
    assert 'id="r-transcript"' in client("/cockpit")[1]
    speech.atis = False
    client.services.atis = SimpleNamespace(available=lambda: set())
    assert 'id="atis-sheet"' not in client("/metars")[1] and 'id="r-transcript"' not in client("/cockpit")[1]


@pytest.mark.parametrize("page", ["/map", "/cockpit"])
def test_the_map_popup_can_read_along(client, page):
    """The popup's Listen tab (map.js) reads an ATIS along with app.js's window.metarmapTranscript."""
    body = client(page)[1]
    assert "/static/app.js?v=" in body and "/static/map.js?v=" in body


def test_the_forecast_step_follows_the_clock(client):
    """Flight Category Forecast: the legend lists the steps, the one on now lit, and /api/live says which."""
    from metarmap.visualizers import flightcategory_forecast as fcf

    app = client.services
    client(f"/visualizer/{fcf.VISUALIZER.id}")
    live = json.loads(client("/api/live")[1])["visualizer"]
    assert live["step"] == {
        "labels": ["Now", "+3h", "+6h", "+12h"],
        "index": 0,
        "prefix": "FC",
        "pinned": False,
        "pinnedIndex": None,
        "pinSecondsLeft": None,
    }
    body = client("/map/legend")[1]
    assert '<ol class="steps"' in body
    # the steps are buttons (the Web and the Cockpit click them); Now is the one lit
    assert (
        '<li data-step="0" class="on"><button type="button" aria-pressed="true" aria-current="step">Now</button></li>'
        in body
    )
    assert '<li data-step="1"><button type="button" aria-pressed="false">+3h</button></li>' in body
    assert '<li class="steps-note" role="presentation" hidden>' in body
    assert client("/visualizer/flight_category") and json.loads(client("/api/live")[1])["visualizer"]["step"] is None
    assert 'class="steps"' not in client("/map/legend")[1]
    assert app.renderer.step() is None


def test_a_forecast_step_can_be_held_and_let_go(client):
    """POST /api/forecast-step: the forecast time picker. No login needed, like picking a visualizer."""
    client("/visualizer/flight_category_forecast")
    held = client.json("/api/forecast-step", method="POST", body={"index": 2}, auth=False)
    assert held["ok"] is True
    step = held["step"]
    assert step["index"] == step["pinnedIndex"] == 2 and step["pinned"] is True
    assert step["labels"] == ["Now", "+3h", "+6h", "+12h"] and step["prefix"] == "FC"
    assert 0 < step["pinSecondsLeft"] <= 15 * 60
    live = json.loads(client("/api/live")[1])["visualizer"]["step"]
    assert live["pinned"] is True and live["pinnedIndex"] == 2 and live["index"] == 2
    now = client.json("/api/forecast-step", method="POST", body={"index": 0}, auth=False)["step"]
    assert now["pinned"] is False and now["pinnedIndex"] is None and now["pinSecondsLeft"] is None
    assert now["index"] == 0


@pytest.mark.parametrize(
    "body, status, reason",
    [
        ({"index": 4}, 400, "invalid"),
        ({"index": -1}, 400, "invalid"),
        ({"index": "2"}, 400, "invalid"),
        ({"index": True}, 400, "invalid"),
        ({"index": 1.5}, 400, "invalid"),
        ({}, 400, "invalid"),
        ([2], 400, "invalid"),
    ],
)
def test_a_forecast_step_that_isnt_one_is_refused(client, body, status, reason):
    client("/visualizer/flight_category_forecast")
    code, text = client("/api/forecast-step", method="POST", body=body)
    assert code == status and client.headers["Content-Type"] == "application/json"
    answer = json.loads(text)
    assert answer["reason"] == reason and answer["error"]
    assert client.services.renderer.step()["pinned"] is False


def test_a_visualizer_without_steps_cant_be_held(client):
    client("/visualizer/flight_category")
    code, text = client("/api/forecast-step", method="POST", body={"index": 1})
    assert code == 409
    assert json.loads(text) == {"error": "Flight Category has no forecast steps to hold", "reason": "no_steps"}


@pytest.mark.parametrize(
    "raw, content_type",
    [
        (b"{index: 2", "application/json"),  # bottle answers JSON it can't parse with its own HTML 400
        (b'{"index": 2}', "text/plain"),  # not sent as JSON
        (b"", "application/json"),
    ],
)
def test_a_forecast_step_not_sent_as_json_is_refused_in_json(client, raw, content_type):
    client("/visualizer/flight_category_forecast")
    environ = {
        "REQUEST_METHOD": "POST",
        "PATH_INFO": "/api/forecast-step",
        "QUERY_STRING": "",
        "SERVER_NAME": "test",
        "SERVER_PORT": "80",
        "SERVER_PROTOCOL": "HTTP/1.1",
        "wsgi.url_scheme": "http",
        "wsgi.input": io.BytesIO(raw),
        "wsgi.errors": io.StringIO(),
        "CONTENT_LENGTH": str(len(raw)),
        "CONTENT_TYPE": content_type,
    }
    answer = []
    body = b"".join(client.app(environ, lambda status, headers, exc_info=None: answer.append((status, headers))))
    status, headers = answer[0]
    assert status.startswith("400") and dict(headers)["Content-Type"] == "application/json"
    assert json.loads(body)["reason"] == "invalid"
    assert client.services.renderer.step()["pinned"] is False


def test_a_forecast_step_needs_a_post(client):
    assert client("/api/forecast-step")[0] == 405


# /api/live's visualizer.step (and /api/forecast-step's step): the Web, Cockpit and Copilot read these; none may go
# or change name
STEP_KEYS = {"labels", "index", "prefix", "pinned", "pinnedIndex", "pinSecondsLeft"}


@pytest.mark.parametrize("index", [0, 3])
def test_the_step_keeps_its_fields(client, index):
    client("/visualizer/precipitation_forecast")
    answer = client.json("/api/forecast-step", method="POST", body={"index": index}, auth=False)
    assert set(answer) == {"ok", "step"} and set(answer["step"]) == STEP_KEYS
    assert set(json.loads(client("/api/live")[1])["visualizer"]["step"]) == STEP_KEYS


def test_how_long_a_step_is_held_is_a_setting(client):
    assert client.json("/api/status", auth=False)["config"]["visualizer.forecast_pin_minutes"] == 15
    assert client("/config/edit/visualizer.forecast_pin_minutes/60")[0] == 200
    assert client.json("/api/status", auth=False)["config"]["visualizer.forecast_pin_minutes"] == 60
    assert client("/config/edit/visualizer.forecast_pin_minutes/121")[0] == 400
    body = client("/config")[1]
    assert 'data-key="visualizer.forecast_pin_minutes"' in body and '<option value="60" selected>1 hour' in body
    client("/visualizer/flight_category_forecast")
    step = client.json("/api/forecast-step", method="POST", body={"index": 1}, auth=False)["step"]
    assert 59 * 60 < step["pinSecondsLeft"] <= 60 * 60


def test_config_lightning_forecast_toggle_renders_under_lightning_animation(client):
    body = client("/config")[1]
    assert 'data-key="lightning.forecast"' in body
    assert "Lightning on forecasts" in body
    wrapper = body[body.index('data-when="lightning-animation"', body.index("Forecast counts TEMPO")) :]
    assert wrapper.index('data-key="lightning.forecast"') < wrapper.index("</section>")
    client("/config/edit/lightning.animation/false")
    wrapper = client("/config")[1]
    wrapper = wrapper[wrapper.index('data-when="lightning-animation"', wrapper.index("Forecast counts TEMPO")) :]
    assert " hidden" in wrapper[: wrapper.index(">")]


def test_config_visualizers_tab_has_a_card_for_each_visualizer_with_settings(client):
    """Global first, then one card per visualizer (or effect) that has settings of its own."""
    import re

    body = client("/config")[1]
    panel = body[body.index('id="panel-visualizers"') : body.index('id="panel-map"')]
    cards = re.split(r'<section class="card settings"', panel)[1:]
    found = {re.search(r"<h2>(.*?)</h2>", c).group(1): set(re.findall(r'data-key="([^"]+)"', c)) for c in cards}
    assert list(found) == ["Global", "Flight Category", "Forecast", "TFR"]
    assert found["Global"] >= {
        "visualizer.active",
        "visualizer.missing_data_blink",
        "visualizer.legend_in_use_only",
        "lightning.animation",
        "lightning.color",
        "visualizer.auto_rotate.enabled",
        "visualizer.auto_rotate.delay_seconds",
        "visualizer.auto_rotate.skip_dark",
        "visualizer.transition",
    }
    assert found["Flight Category"] == {"visualizer.estimated_category_breathing"}
    assert found["Forecast"] == {
        "visualizer.forecast_step_seconds",
        "visualizer.forecast_pin_minutes",
        "visualizer.forecast_include_tempo",
        "lightning.forecast",
    }
    assert found["TFR"] == {"tfr.nearby_nm"}


def test_skip_refusals_say_why_in_json(client):
    app = client.services
    rotating = [v.id for v in app.renderer.visualizers if not v.exclusive]
    exclusive = next(v.id for v in app.renderer.visualizers if v.exclusive)
    for vid in rotating[:-1]:
        client(f"/visualizer/{vid}/skip", auth=False)
    for path, reason in (
        (f"/visualizer/{rotating[-1]}/skip", "last"),
        (f"/visualizer/{exclusive}/skip", "exclusive"),
        ("/visualizer/nope/skip", "unknown"),
    ):
        status, body = client(path, auth=False)
        assert status == 400
        assert json.loads(body)["reason"] == reason and json.loads(body)["error"]


@pytest.mark.parametrize("key", ["%C2%B2", "%DB%B3", "%D9%A3", "%EF%BC%91"])  # superscript two, other scripts' digits
def test_unicode_digits_are_not_visualizer_numbers(client, key):
    """str.isdigit() is true for them but int() refuses; they're an unknown visualizer, not a 500."""
    assert client(f"/visualizer/{key}", auth=False)[0] == 404
    assert client(f"/visualizer/{key}/skip", auth=False)[0] == 400
    assert client(f"/visualizer/{key}/unskip", auth=False)[0] == 400


def test_skips_at_once_all_land(client):
    """Read, check and save happen as one step: simultaneous skips can't overwrite each other."""
    app = client.services
    ids = [v.id for v in app.renderer.visualizers if not v.exclusive][:6]
    for _ in range(5):
        app.config.edit("visualizer.auto_rotate.skip", "[]")
        barrier = threading.Barrier(len(ids))
        statuses = []

        def skip(vid, barrier, statuses):
            barrier.wait()
            statuses.append(client(f"/visualizer/{vid}/skip", auth=False)[0])

        threads = [threading.Thread(target=skip, args=(vid, barrier, statuses)) for vid in ids]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert statuses == [200] * len(ids)
        assert sorted(app.config.data.visualizer.auto_rotate.skip) == sorted(ids)


def test_skipping_neither_restarts_the_countdown_nor_refreshes_the_leds(client, monkeypatch):
    app = client.services
    app.config.edit("visualizer.auto_rotate.enabled", "true")
    before = app.rotation.next_rotation()
    refreshed = []
    monkeypatch.setattr(app.renderer, "refresh", lambda *a, **k: refreshed.append(1))
    time.sleep(1.1)  # a restarted countdown would end later
    client("/visualizer/wind/skip", auth=False)
    client("/visualizer/wind/unskip", auth=False)
    client('/config/edit/visualizer.auto_rotate.skip/["wind_gusts"]')
    assert app.rotation.next_rotation() == before
    assert refreshed == []
    app.config.edit("visualizer.auto_rotate.delay_seconds", "45")  # the others still reschedule
    assert app.rotation.next_rotation() != before


# ---- the map on the network ---------------------------------------------------------------------------------


def test_home_offers_to_install_network_discovery_only_when_it_is_missing(client):
    discovery = client.services.discovery
    discovery._load = lambda: None
    assert "Install network discovery" in client("/")[1]
    discovery._load = lambda: object()
    discovery._missing_at = float("-inf")
    discovery._module = None
    assert "Install network discovery" not in client("/")[1]
    discovery._module = None
    discovery._load = lambda: None
    discovery._missing_at = float("-inf")
    client("/config/edit/web_server.announce/false")
    assert "Install network discovery" not in client("/")[1]  # switched off: nothing to offer


def test_status_says_the_maps_name(client):
    assert client("/config/edit/web_server.name/Houston")[0] == 200
    status = client.json("/api/status", auth=False)
    assert status["name"] == "Houston" and status["announcing"] is False


def test_map_name_limits(client):
    assert client("/config/edit/web_server.name/" + "x" * 41)[0] == 400
    assert client("/config/edit/web_server.name/Dallas")[0] == 200


def test_installing_the_package_from_home(services):
    ran = threading.Event()

    class Pip:
        stdout = iter(["Successfully installed zeroconf-1\n"])

        def __call__(self, command, **kwargs):
            ran.set()
            return self

        def wait(self):
            return 0

    c = Client(create_app(services, ip="", installs=discovery.PackageInstall(popen=Pip())))
    assert c.json("/update/packages/progress") == control.NO_UPDATE
    assert c.json("/update/packages", method="POST")["target"] == "zeroconf"
    assert ran.wait(5)
    for _ in range(100):
        if c.json("/update/packages/progress")["done"]:
            break
        threading.Event().wait(0.01)
    assert c.json("/update/packages/progress")["ok"] is True
    assert c("/update/packages", method="POST", auth=False)[0] == 401


def test_status_says_the_name_announced_and_restart_withdraws_it(client, monkeypatch):
    discovery = client.services.discovery
    stopped = []
    monkeypatch.setattr(discovery, "stop", lambda: stopped.append(1))
    monkeypatch.setattr("metarmap.update.restart", lambda: None)  # never replace the test process
    discovery.announcing, discovery.registered_name = True, "Houston-2"
    status = client.json("/api/status", auth=False)
    assert status["name"] == "Houston-2" and status["announcing"] is True
    client("/restart")
    assert stopped == [1]


def test_a_name_change_announces_again(client):
    started = []
    client.services.discovery.start = lambda port=None: started.append(1)
    client("/config/edit/web_server.name/Dallas")
    client("/config/edit/web_server.announce/false")
    assert len(started) == 2


def test_markup_airports_page_has_a_hidden_pixel_switch_on_each_pixel_row(client):
    app = client.services
    body = client("/config/airports")[1]
    assert body.count('data-field="skip"') == app.config.data.led.count  # a pixel row each; virtual rows have none
    assert 'aria-label="Hidden pixel, pixel 1"' in body and 'role="switch"' in body
    assert (
        "A hidden pixel is wired but shows nothing: it bridges a gap in a string so no wire has to be cut. "
        "Its number stays in the strip." in body
    )
    assert '<span class="ap-error" role="alert" hidden></span>' in body  # the server's refusal shows here


def test_source_airports_js_saves_the_hidden_pixel_switch_and_shows_the_refusal(client):
    js = client("/static/app.js")[1]
    block = js[js.index("the Hidden pixel switch") : js.index("airports (dev_mode)")]
    assert "/skip/" in block and "note.textContent = err.message" in block  # the server's sentence, as text
    assert "innerHTML" not in block
    assert "?." not in block and "=>" not in block


class FakeSkipConfig:
    """Just what VisualizerRoutes.skip_visualizer uses: the skip list and edit()."""

    def __init__(self, skip=()):
        self._lock = threading.RLock()
        self.data = SimpleNamespace(visualizer=SimpleNamespace(auto_rotate=SimpleNamespace(skip=list(skip))))

    def edit(self, key, value):
        assert key == "visualizer.auto_rotate.skip"
        self.data.visualizer.auto_rotate.skip = json.loads(value)


def skip_routes(skip=(), exclusive=()):
    vis = [SimpleNamespace(id=i, name=i.title(), exclusive=i in exclusive) for i in ("a", "b", "c")]
    config = FakeSkipConfig(skip)
    return control.VisualizerRoutes(SimpleNamespace(visualizers=vis), config, None, None), config


def skip_answer(routes, key, skip):
    import bottle

    bottle.response.status = 200  # so a status left by an earlier test can't hide this one's
    out = json.loads(routes.skip_visualizer(key, skip))
    return out, bottle.response.status_code


def test_routes_skip_unknown_visualizer_is_refused():
    routes, config = skip_routes()
    out, status = skip_answer(routes, "nope", True)
    assert (status, out["reason"]) == (400, "unknown")
    assert config.data.visualizer.auto_rotate.skip == []


def test_routes_skip_exclusive_visualizer_is_refused():
    routes, config = skip_routes(exclusive=("b",))
    out, status = skip_answer(routes, "b", True)
    assert (status, out["reason"]) == (400, "exclusive")
    assert config.data.visualizer.auto_rotate.skip == []


def test_routes_skip_the_last_visualizer_is_refused():
    routes, config = skip_routes(skip=("a", "b"))
    out, status = skip_answer(routes, "c", True)
    assert (status, out["reason"]) == (400, "last")
    assert config.data.visualizer.auto_rotate.skip == ["a", "b"]


def test_routes_skip_and_unskip_are_idempotent():
    routes, config = skip_routes()
    assert skip_answer(routes, "a", True) == ({"id": "a", "skipped": True, "skip": ["a"]}, 200)
    assert skip_answer(routes, "a", True) == ({"id": "a", "skipped": True, "skip": ["a"]}, 200)
    assert skip_answer(routes, "a", False) == ({"id": "a", "skipped": False, "skip": []}, 200)
    assert skip_answer(routes, "a", False) == ({"id": "a", "skipped": False, "skip": []}, 200)


def test_update_routes_wire_the_updates_to_the_config():
    config = SimpleNamespace(
        data=SimpleNamespace(update_channel=lambda: "branch", update=SimpleNamespace(branch="dev"))
    )
    checks = []
    releases = SimpleNamespace(installed=None, check_soon=lambda: checks.append(1))
    updates = control.Updates(run_update=lambda **kw: None)
    control.UpdateRoutes(config, releases, updates, None)
    assert (updates.channel(), updates.branch()) == ("branch", "dev")
    updates.on_done(SimpleNamespace(changed=True, target="v9.9.9"))
    assert releases.installed == "v9.9.9" and len(checks) == 1
    updates.on_done(SimpleNamespace(changed=False, target="v10.0.0"))  # nothing installed: no new version to show
    assert releases.installed == "v9.9.9" and len(checks) == 2


def test_transition_select_on_the_config_page(client):
    body = client("/config")[1]
    assert 'data-key="visualizer.transition"' in body
    assert '<option value="cut" selected>Cut</option>' in body
    assert '<option value="dip">Dip to black</option>' in body
    assert client.json("/api/status", auth=False)["config"]["visualizer.transition"] == "cut"
    assert client("/config/edit/visualizer.transition/dissolve")[0] == 200
    assert client.json("/api/status", auth=False)["config"]["visualizer.transition"] == "dissolve"
    assert '<option value="dissolve" selected>Dissolve</option>' in client("/config")[1]
    assert client("/config/edit/visualizer.transition/fade")[0] == 400


def test_the_legend_shows_a_held_forecast_step_apart_from_the_auto_one():
    """legend.tpl: a pinned step is 'held' with a note; the auto step is 'on'; Cockpit and Map share the template."""
    import bottle

    templates = pathlib.Path(__file__).parent.parent / "src" / "metarmap" / "web" / "templates"
    tpl = bottle.SimpleTemplate(name="legend.tpl", lookup=[str(templates)])
    row = {"colors": ["#fff"], "effect": "solid", "period": 0, "key": "k", "label": "L", "detail": "d"}
    labels = ["Now", "+3h", "+6h", "+12h"]
    held = tpl.render(legend=[row], step={"labels": labels, "index": 0, "pinned": True, "pinnedIndex": 2})
    assert '<li data-step="2" class="held"><button type="button" aria-pressed="true">+6h' in held
    assert 'class="on"' not in held and "aria-current" not in held and held.count('aria-pressed="true"') == 1
    assert '<li class="steps-note" role="presentation">Holding +6h</li>' in held
    auto = tpl.render(legend=[row], step={"labels": labels, "index": 1, "pinned": False, "pinnedIndex": None})
    assert '<li data-step="1" class="on"><button type="button" aria-pressed="false" aria-current="step">' in auto
    assert "held" not in auto and '<li data-step="0"><button type="button" aria-pressed="true">Now' in auto
    for page in ("map.tpl", "cockpit.tpl"):
        assert 'include("legend.tpl"' in (templates / page).read_text()


def test_the_map_copy_of_the_micro_draws_the_countdown_bar(client):
    """The auto-rotate countdown (screen.bar, 0-128) is a strip along the bottom of the Web's copy of the Micro."""
    root = pathlib.Path(__file__).resolve().parents[1] / "src" / "metarmap" / "web" / "static"
    js, css = (root / "map.js").read_text(), (root / "style.css").read_text()
    assert "screen.bar" in js and "/ 128" in js and "'o-bar'" in js
    assert ".o-bar {" in css and "height: 3.125%" in css  # 2 of the 64 rows
