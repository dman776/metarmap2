<!-- the square visualizer buttons (icon on top, name underneath), one place for Home, the Map page and the Cockpit's Map tab.
     call: add data-call/data-then="home" so app.js picks the visualizer and reloads (Home); map.js wires its own clicks -->
% import html
% from metarmap.web import icons
% for v in visualizers:
% on = v['id'] == active['id']
<button class="vis-opt{{' on' if on else ''}}{{' skipped' if v['skipped'] else ''}}" type="button" aria-pressed="{{'true' if on else 'false'}}" data-id="{{v['id']}}" data-name="{{v['name']}}"{{!' data-call="%s" data-then="home"' % html.escape('/visualizer/' + v['id']) if call else ''}}>{{!icons.use(v['icon'], 26)}}<span class="nm">{{v['name']}}</span><span class="tag">skipped</span></button>
% end
