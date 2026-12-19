%include("header.tpl", title="Home", page="home")
% from metarmap.web import icons
{{!icons.sprite()}}
<section class="page-head">
    <div>
        <h1>Map status</h1>
        <p>{{len(stations)}} airports · METARs update every 10 minutes</p>
        <p class="fetched" data-fetched="{{int(fetched.timestamp()) if fetched else ''}}">
            <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/></svg>
            % if fetched:
            Last METAR fetch <span class="mono">{{fetched.strftime("%Y-%m-%d %H:%M:%S")}}</span>
            <span class="ago"></span>
            % else:
            METARs not fetched yet
            % end
        </p>
    </div>
    <div class="actions">
        <button class="btn primary fetch-btn" type="button" data-call="/fetch">
            <svg class="fetch-icon" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="M21 12a9 9 0 1 1-3-6.7L21 8"/><path d="M21 3v5h-5"/></svg>
            <!-- the countdown to the next fetch (app.js), in place of the icon once the map says when -->
            <svg class="fetch-ring" id="fetch-ring" width="18" height="18" viewBox="0 0 36 36" aria-hidden="true" hidden><circle class="track" cx="18" cy="18" r="15"/><circle class="left" id="fetch-ring-left" cx="18" cy="18" r="15" pathLength="100" stroke-dasharray="100 100"/></svg>
            Fetch METARs
            <span class="fetch-time" id="fetch-time" role="timer" aria-label="Next fetch"></span>
        </button>
        % release = get('release')
        % newer = release and release['available'] and not release['installed']
        <button class="btn{{' primary' if newer else ''}}" id="update" type="button" data-update>
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/></svg>
            % if newer and release['channel'] == 'releases':
            Update to {{release['available']}}
            % else:
            Update
            % end
        </button>
        % discovery = get('discovery')
        % if discovery and discovery['missing']:
        <button class="btn primary" id="install-discovery" type="button" data-install-package title="Install the zeroconf package, so the Copilot and other pages can find this map on the network">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M3 12h18"/><path d="M12 3a14 14 0 0 1 0 18a14 14 0 0 1 0-18"/></svg>
            <span class="btn-text">Install network discovery</span>
        </button>
        % end
        <button class="btn danger" type="button" data-call="/restart" data-then="restart" data-confirm="Restart the Chart now?">
            <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" aria-hidden="true"><path d="M12 3v9"/><path d="M6.3 6.3a8 8 0 1 0 11.4 0"/></svg>
            Restart
        </button>
    </div>
</section>

<section class="cat-tiles" aria-label="Flight categories">
    % for c in cats:
    <div class="card tile {{c.lower()}}">
        <div class="lbl">{{c}}</div>
        <div class="row"><span class="n">{{counts[c]}}</span><span class="muted">{{'airport' if counts[c] == 1 else 'airports'}}</span></div>
    </div>
    % end
    <div class="card tile">
        <div class="lbl">No data</div>
        <div class="row"><span class="n">{{len(no_data)}}</span><span class="mono muted" style="font-size: 12px">{{' · '.join(no_data[:3])}}{{' …' if len(no_data) > 3 else ''}}</span></div>
    </div>
</section>

<section class="split">
    <div class="main">
        <div class="card pad">
            <div class="card-row" style="display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap">
                <div class="lbl">Visualizer</div>
                % if active['exclusive']:
                <span class="badge warn">Exclusive · Locate is paused</span>
                % else:
                <span class="badge ok">Allows interrupts</span>
                % end
            </div>
            <div class="vis-head">
                <button class="btn icon" type="button" aria-label="Previous visualizer" data-call="/visualizer/previous" data-then="home">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="m15 6-6 6 6 6"/></svg>
                </button>
                <div style="flex: 1; min-width: 0">
                    <div class="name">{{active['name']}}</div>
                    <div class="desc">{{active['description']}}</div>
                </div>
                <button class="btn icon" type="button" aria-label="Next visualizer" data-call="/visualizer/next" data-then="home">
                    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" aria-hidden="true"><path d="m9 6 6 6-6 6"/></svg>
                </button>
            </div>
            %include("legend.tpl", legend=active['legend'], filtered=active['filtered'], step=active['step'])
            <!-- the Map page's pick-list buttons (.vis-opt): square, the icon on top and the name underneath -->
            <div class="vis-grid" role="group" aria-label="Choose a visualizer">
                % for v in visualizers:
                <button class="vis-opt{{' on' if v['id'] == active['id'] else ''}}{{' skipped' if v['skipped'] else ''}}" type="button" aria-pressed="{{'true' if v['id'] == active['id'] else 'false'}}" data-call="/visualizer/{{v['id']}}" data-then="home">{{!icons.use(v['icon'], 26)}}<span class="nm">{{v['name']}}</span>{{!'<span class="tag">skip</span>' if v['skipped'] else ''}}</button>
                % end
            </div>
        </div>
    </div>

    <div class="side">
        <div class="card pad">
            <label class="lbl" for="brightness">Pixel brightness</label>
            <div class="big" id="brt_label">{{int(round(brightness * 100))}}%</div>
            <input id="brightness" type="range" min="0" max="1" step="0.01" value="{{brightness}}" data-label="brt_label" data-format="pct">
            % if quiet_hours.enabled and quiet_hours.start != quiet_hours.end:
            <p class="muted" style="margin: 0; font-size: 13px">Quiet hours: {{quiet_hours.start}}–{{quiet_hours.end}} (0%).<span class="quiet-details">The pixels return to their normal schedule when quiet hours end.</span></p>
            % else:
            <p class="muted" style="margin: 0; font-size: 13px">Temporary. The schedule below sets it again at the next sun event.</p>
            % end
            % if schedule:
            <dl class="sched">
                % for s in schedule:
                % if s.get('quiet_event'):
                <div class="quiet-row{{' current' if s['current'] else ''}}">
                    <dt>Quiet hours{{' · current' if s['current'] else ''}}</dt>
                    <dd><span class="sched-time quiet-times" title="{{s['start']}}–{{s['end']}}"><span>{{s['start']}}</span><span class="quiet-end">{{s['end']}}</span></span><span class="sched-arrow">→</span><span class="sched-level">0%</span></dd>
                </div>
                % else:
                <div class="{{'current ' if s['current'] else ''}}{{'muted-event' if s.get('muted') else ''}}">
                    <dt>{{s['name']}}{{' · current' if s['current'] else ''}}</dt>
                    <dd><span class="sched-time">{{s['time'].strftime("%H:%M")}}</span><span class="sched-arrow">→</span><span class="sched-level">{{int(round(s['level'] * 100))}}%</span></dd>
                </div>
                % end
                % end
            </dl>
            % end
        </div>
        % if oled_on is not None:
        <div class="card pad">
            <div class="set-inline">
                <label class="lbl" for="oled-on">Micro</label>
                <input id="oled-on" class="switch" type="checkbox"{{!' checked' if oled_on else ''}}>
            </div>
            <p class="muted" style="margin: 0; font-size: 13px">Turns the screen, and its copy on the Map page, on or off. Temporary: it's back on when the Chart restarts.</p>
        </div>
        % end
    </div>
</section>

% if below_vfr:
<section class="card">
    <div class="card-head">
        <h2>Below VFR</h2>
        <a href="/metars" style="font-size: 14px; font-weight: 500">All METARs →</a>
    </div>
    <div class="scroll-x">
        % for s in below_vfr:
        <div class="trow brief">
            <span class="station"><b>{{s['code']}}</b>{{!'<span class="badge-mock" title="A mock METAR from the Airports page (dev_mode)">mock</span>' if s['mock'] else ''}}
                % if s['name']:
                <span>{{s['name']}}</span>
                % end
            </span>
            <span class="pill {{s['cat'].lower()}}">{{s['cat']}}</span>
            <span class="raw" title="{{s['raw']}}">{{s['raw']}}</span>
            <span class="mono muted" style="font-size: 13px; text-align: right">{{s['obsTime'].strftime("%H:%MZ") if s['obsTime'] else '—'}}</span>
        </div>
        % end
    </div>
</section>
% end

%include("footer.tpl")
