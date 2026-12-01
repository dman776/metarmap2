% if legend:
<div style="display: flex; flex-direction: column; gap: 10px">
    <div class="lbl">What the pixels mean</div>
    % if defined('step') and step:
    <ol class="steps" aria-label="Forecast time">
        % held = step.get('pinned') and step.get('pinnedIndex') is not None
        % for n, label in enumerate(step['labels']):
        %   here = n == (step['pinnedIndex'] if held else step['index'])
        %   pressed = here if held else n == 0
        <li data-step="{{n}}"{{!' class="' + ('held' if held else 'on') + '"' if here else ''}}><button type="button" aria-pressed="{{'true' if pressed else 'false'}}"{{!' aria-current="step"' if here and not held else ''}}>{{label}}</button></li>
        % end
        <li class="steps-note" role="presentation"{{!'' if held else ' hidden'}}>{{('Holding ' + step['labels'][step['pinnedIndex']]) if held else ''}}</li>
    </ol>
    % end
    <ul class="legend">
        % for item in legend:
        %   colors = item['colors']
        %   style = ''
        %   if len(colors) > 1 and item['effect'] not in ('flash', 'alternate'):
        %     style = '--c: {0}; background: linear-gradient(90deg, {1})'.format(colors[0], ', '.join(colors))
        %   elif colors:
        %     style = '--c: {0}; --c2: {1}'.format(colors[0], colors[-1])
        %   end
        %   if item['period']:
        %     style += '; --period: {0}s'.format(item['period'])
        %   end
        %   if item.get('low'):
        %     style += '; --low: {0}'.format(item['low'])
        %   end
        %   classes = 'led ' + item['effect'] + (' grad' if len(colors) > 1 and item['effect'] not in ('flash', 'alternate') else '')
        %   hide = defined('filtered') and filtered and not item.get('inUse', True)
        <li data-key="{{item['key']}}"{{!' hidden' if hide else ''}}><span class="{{classes}}" style="{{style}}" aria-hidden="true"></span><div><b>{{item['label']}}</b><span class="m">{{item['detail']}}</span></div></li>
        % end
    </ul>
</div>
% end
