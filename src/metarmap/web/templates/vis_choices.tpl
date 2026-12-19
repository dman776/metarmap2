<!-- every visualizer's button, the one list the pick lists are copied from (map.js); data-* is the active one -->
<div id="vis-choices" data-active="{{active['index']}}" data-active-id="{{active['id']}}" data-active-name="{{active['name']}}" hidden>
    %include("vis_buttons.tpl", visualizers=visualizers, active=active, call=False)
</div>
<script src="/static/vis_buttons.js?v={{assets}}"></script>
