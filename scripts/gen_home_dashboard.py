#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["websockets>=12", "pyyaml>=6"]
# ///
"""Generate dashboards/home-dashboard.yaml. Scene buttons come from live scene entities.

Usage: scripts/gen_home_dashboard.py, then scripts/ha_install.py dashboards home-dashboard
"""

import json
import re

import yaml

from ha_install import REPO, HAClient, get_config

with HAClient(get_config(False)) as ha:
    states = ha.call("get_states")
    names = {s["entity_id"]: s["attributes"].get("friendly_name", "") for s in states}
    scene_ids = {s["entity_id"]: s["attributes"]["id"] for s in states if s["entity_id"].startswith("scene.") and "id" in s["attributes"]}
    scene_lights = {s["entity_id"]: ha.rest("GET", f"config/scene/config/{s['attributes']['id']}").get("entities", {})
                    for s in states if s["entity_id"].startswith("scene.") and "id" in s["attributes"]}

ROOMS = [  # (name, slug, scene prefix, icon, temp, humidity, motion, lights)
 ("Living room","living_room","living","mdi:sofa-outline","sensor.living_room_temperature","sensor.living_room_humidity",None,
  [("light.living_room_ceiling","Ceiling","mdi:ceiling-light-outline"),("light.living_room_globe","Globe","mdi:globe-light-outline"),
   ("light.living_room_standing","Standing lamp","mdi:floor-lamp-outline"),("light.dinnertable_left","Dinner table left","mdi:ceiling-light-multiple-outline"),
   ("light.dinnertable_right","Dinner table right","mdi:ceiling-light-multiple-outline")]),
 ("Kitchen","kitchen","kitchen","mdi:fridge-outline","sensor.kitchen_motion_3_temperature",None,"binary_sensor.kitchen_motion_3_occupancy",
  [("light.kitchen_ceiling","Ceiling","mdi:ceiling-light-outline"),("light.kitchen_lightstrip","Light strip","mdi:led-strip-variant"),
   ("light.kitchen_lightstrip_top","Light strip top","mdi:led-strip-variant")]),
 ("Office","office","office","mdi:desk","sensor.office_sensor_temperature","sensor.office_sensor_humidity",None,
  [("light.office_ceiling","Ceiling","mdi:ceiling-light-outline"),("light.office_desklight_light","Desk light","mdi:desk-lamp"),
   ("light.office_lightstrip","Light strip","mdi:led-strip-variant")]),
 ("Bedroom","bedroom","bedroom","mdi:bed-outline","sensor.bedroom_temperature_temperature","sensor.bedroom_temperature_humidity",None,
  [("light.bedroom_ceiling","Ceiling","mdi:ceiling-light-outline"),("light.bedroom_standing","Standing lamp","mdi:floor-lamp-outline")]),
 ("Hallway","hallway","hallway","mdi:door","sensor.frontdoor_sensor_temperature",None,"binary_sensor.hallway_motion_occupancy_2",
  [("light.hallway_ceiling","Ceiling","mdi:ceiling-light-outline")]),
 ("Bathroom","bathroom","bathroom","mdi:shower","",None,None,
  [("light.bathroom_mirror","Mirror","mdi:mirror"),("light.bathroom_spots","Spots","mdi:light-recessed"),
   ("light.toilet_ceiling","Toilet","mdi:toilet")]),
]

def sub(entity, icon=None, **kw):
    b = {"entity": entity, "show_state": True, "show_background": False}
    if icon: b["icon"] = icon
    return b | kw

def scene_output(e):
    return sum(l.get("brightness") or 0 for l in scene_lights.get(e, {}).values() if l.get("state") == "on")

def scene_hint(e, full):
    """Icon and tint: the most saturated colour light, else dark/light by total brightness against `full`."""
    on = [l for l in scene_lights.get(e, {}).values() if l.get("state") == "on"]
    colored = [l for l in on if l.get("color_mode") in ("xy", "hs", "rgb") and (l.get("hs_color") or [0, 0])[1] > 20]
    bri = scene_output(e) / full if on else 1
    mix = round(5 + 55 * bri ** 1.5)  # brighter scenes get a stronger tint
    if colored:
        return "mdi:palette", "rgb({},{},{})".format(*max(colored, key=lambda l: l["hs_color"][1])["rgb_color"]), mix
    if bri < 0.4:
        return "mdi:weather-night", "rgb(121,134,203)", mix
    return ("mdi:white-balance-sunny" if bri > 0.7 else "mdi:weather-sunset"), "rgb(255,193,7)", mix

def scenes(prefix, room):
    out, es = [], [e for e in sorted(names) if e.startswith(f"scene.{prefix}_") and not e.endswith("_off")]
    # total output against the room's brightest scene (at least one full light), so adding a light never dims the hint
    full = max([255] + [scene_output(e) for e in es])
    for e in es:
        icon, tint, mix = scene_hint(e, full)
        label = re.sub(rf"^{re.escape(prefix)}\s*-?\s*", "", names[e], flags=re.I).strip() or names[e]
        hold = ({"action": "navigate", "navigation_path": f"/config/scene/edit/{scene_ids[e]}"} if e in scene_ids
                else {"action": "more-info"})
        out.append({"type": "custom:bubble-card", "card_type": "button", "button_type": "name",
                    "name": label.capitalize(), "icon": icon,
                    "styles": f".bubble-button-card-container {{ background: color-mix(in srgb, {tint} {mix}%, var(--bubble-main-background-color, var(--secondary-background-color))) !important; }}\n"
                              f".bubble-icon {{ color: {tint} !important; }}\n",
                    "tap_action": {"action": "perform-action", "perform_action": "scene.turn_on", "target": {"entity_id": e}, "data": {"transition": 0.5}},
                    "hold_action": hold,
                    "button_action": {"tap_action": {"action": "perform-action", "perform_action": "scene.turn_on", "target": {"entity_id": e}, "data": {"transition": 0.5}},
                                      "hold_action": hold}})
    return [{"type": "horizontal-stack", "cards": out[i:i+2]} for i in range(0, len(out), 2)]

room_cards, popups = [], []
DEVICES = {"living_room": [("switch.living_room_subwoofer", "Subwoofer", "mdi:speaker"),
                           ("switch.christmas_lights_1", "Christmas lights 1", "mdi:string-lights"),
                           ("switch.christmas_lights_2", "Christmas lights 2", "mdi:string-lights")]}

# Bubble Card's button background and radius, so charts match the cards around them
BUBBLE_STYLE = {"style": "ha-card { border: none; box-shadow: none; border-radius: var(--bubble-border-radius, 32px);"
                         " background: var(--bubble-main-background-color, var(--secondary-background-color)); }\n"}


# 30 min averages, then TAIL picks what to plot. The first block starts 5 min into the chart: the card's window
# starts a moment after the generator's, and the extrema search skips points before it (group_by can't mix functions or skip labels)
ROOM_AVG = """
const r = await hass.callWS({type: "history/history_during_period", start_time: new Date(start).toISOString(),
  end_time: new Date(end).toISOString(), entity_ids: [entity.entity_id], minimal_response: true, no_attributes: true});
const b = {};
for (const p of r[entity.entity_id] || []) {
  const v = parseFloat(p.s);
  if (!isNaN(v)) (b[Math.max(Math.floor(p.lu * 1000 / 1800000) * 1800000, new Date(start).getTime() + 300000)] ??= []).push(v);
}
const out = Object.keys(b).map(Number).sort((x, y) => x - y).map(t => [t, b[t].reduce((a, c) => a + c, 0) / b[t].length]);
TAIL
"""
# Keep the endpoint and its label inside the card's window, even if the history request takes time.
ROOM_NOW_POINT = "const value = parseFloat(entity.state);\nconst point = [end.getTime(), value];"
ROOM_AVG_NOW = ROOM_AVG.replace("TAIL", ROOM_NOW_POINT + "\nif (Number.isFinite(value)) out.push(point);\nreturn out;")
# one low/high point, dropped within 1 h of now where its label would cover the "now" label
TEMP_EXTREME = {f: ROOM_AVG.replace("TAIL", f"const e = out.reduce((a, p) => Math.{f}(a[1], p[1]) === p[1] ? p : a, out[0]);\n"
                                            f"return e && Date.now() - e[0] > 3600000 ? [e, [e[0] + 1, e[1] {'+' if f == 'min' else '-'} 1e-6]] : [];")
                for f in ("min", "max")}  # the nudged copy keeps the card's extrema search, which treats the last value as lasting to the chart end, on e


def two_cols(left, right):
    # pop-up body: twice as wide with two columns on desktop, one column on phones (right below left)
    col = {"type": "custom:layout-card", "layout_type": "custom:grid-layout", "layout": {"margin": "0", "padding": "0"}}
    return {"width_desktop": "1080px",
            # layout-card puts margin: var(--masonry-view-card-margin, 4px 4px 8px) on each card, on top of grid-gap
            "styles": ":host { --masonry-view-card-margin: 0px; }\n",
            "cards": [col | {"cards": [col | {"cards": c, "layout": col["layout"] | {"grid-template-columns": "1fr", "grid-gap": "8px"}}
                                       for c in (left, right)],
                             "layout": col["layout"] | {"grid-template-columns": "1fr", "grid-gap": "12px",
                                                        "mediaquery": {"(min-width: 768px)": {"grid-template-columns": "1fr 1fr"}}}}]}


for (name, slug, prefix, icon, temp, humidity, motion, lights) in ROOMS:
    group, hash_ = f"light.{slug}_lights", f"#{slug.replace('_', '-')}"
    subs = ([sub(temp, "mdi:thermometer")] if temp else []) + [sub(f"sensor.{slug}_lights_on", "mdi:lightbulb-group-outline", tap_action={"action": "more-info", "entity": group})]
    room_cards.append({"type": "custom:bubble-card", "card_type": "button", "button_type": "state", "entity": group,
        "name": name, "icon": icon, "show_state": False, "modules": ["default", "ulm_icon", "room_status", "room_bg_icon"],
        "tap_action": {"action": "navigate", "navigation_path": hash_}, "hold_action": {"action": "toggle"},
        "button_action": {"tap_action": {"action": "navigate", "navigation_path": hash_}, "hold_action": {"action": "toggle"}},
        "sub_button": {"main": [], "bottom": subs}, "grid_options": {"rows": 2}, "card_layout": "large", "styles": ":host { margin: 0 !important; --row-height: 45px; }\n.bubble-content-container { align-self: center; }\n.bubble-sub-button { pointer-events: none; }\n"})
    head = [sub(temp, show_icon=True)] if temp else []
    cards = [{"type": "custom:bubble-card", "card_type": "separator", "name": "Lights", "icon": "mdi:lightbulb-outline"}]
    cards += [{"type": "custom:bubble-card", "card_type": "button", "button_type": "slider", "entity": e, "name": n,
               "icon": ic, "show_state": True, "modules": ["default", "ulm_icon"]} for e, n, ic in lights]
    if slug in DEVICES:
        cards += [{"type": "custom:bubble-card", "card_type": "separator", "name": "Devices", "icon": "mdi:power-plug-outline"}]
        cards += [{"type": "custom:bubble-card", "card_type": "button", "button_type": "switch", "entity": e, "name": n,
                   "icon": ic, "show_state": True, "modules": ["default", "ulm_icon"]} for e, n, ic in DEVICES[slug]]
    presence = [e for e in (motion, "binary_sensor.frontdoor_sensor_contact" if slug == "hallway" else None) if e]
    if presence:
        cards += [{"type": "custom:bubble-card", "card_type": "separator", "name": "Presence", "icon": "mdi:motion-sensor"}]
        cards += [{"type": "custom:bubble-card", "card_type": "button", "button_type": "state", "entity": e,
                   "show_state": True, "show_last_changed": True} for e in presence]
    right, sc = [], scenes(prefix, name)
    if sc:
        right += [{"type": "custom:bubble-card", "card_type": "separator", "name": "Scenes", "icon": "mdi:palette-outline"}] + sc
    if temp:
        right += [{"type": "custom:bubble-card", "card_type": "separator", "name": "Temperature (24 h)", "icon": "mdi:thermometer"},
                  {"type": "custom:apexcharts-card", "graph_span": "24h", "card_mod": BUBBLE_STYLE,
                   "header": {"show": False},
                   # The legacy tooltip.x.format leaves the crosshair stuck with the single-point Now series.
                   "modern_tooltip": {"time_format": "HH:mm"},
                   "experimental": {"color_threshold": True},
                   "apex_config": {"legend": {"show": False}, "chart": {"height": 180},
                                   "grid": {"show": False, "padding": {"top": -10, "right": 5, "bottom": -2, "left": 4}},
                                   "markers": {"size": [0, 0, 0, 4] + ([0] if humidity else [])},
                                   # Extend the value left above the endpoint so it doesn't need its own column.
                                   "dataLabels": {"textAnchor": "end", "offsetY": -10,
                                                  "formatter": '[[[ return (value) => value.toFixed(1) + "°C"; ]]]'},
                                   "xaxis": {"tickAmount": 4, "labels": {"datetimeUTC": False, "format": "HH:mm"}}},
                   "yaxis": [{"id": "temperature", "min": "|-1|", "max": "|+1|", "decimals": 0, "apex_config": {"tickAmount": 3}},
                             # Round the humidity range out with headroom, staying within 0–100%.
                             *([{"id": "humidity", "opposite": True, "decimals": 0,
                                 "min": '[[[ return Number.isFinite(value) ? Math.max(0, Math.floor((value - 2) / 5) * 5) : 0; ]]]',
                                 "max": '[[[ return Number.isFinite(value) ? Math.min(100, Math.ceil((value + 2) / 5) * 5) : 100; ]]]',
                                 "apex_config": {"tickAmount": 2, "showForNullSeries": False, "labels": {"offsetX": -8,
                                     "formatter": '[[[ return (value) => value.toFixed(0) + "%"; ]]]'}}}] if humidity else [])],
                   "series": [{"entity": temp, "name": "Temperature", "type": "line", "curve": "smooth", "stroke_width": 3,
                               "yaxis_id": "temperature", "data_generator": ROOM_AVG_NOW,
                               "color_threshold": [{"value": 16, "color": "#2196f3"}, {"value": 19, "color": "#4caf50"},
                                                   {"value": 22, "color": "#ff9800"}, {"value": 25, "color": "#f44336"}]},
                              # Label the historical extrema separately from the live reading.
                              *({"entity": temp, "name": n, "type": "line", "color": "#ff9800", "extend_to": False, "yaxis_id": "temperature",
                                 "stroke_width": 0, "show": {"extremas": f, "in_tooltip": False},
                                 "data_generator": TEMP_EXTREME[f]} for n, f in (("Low", "min"), ("High", "max"))),
                              {"entity": temp, "name": "Now", "type": "line", "color": "#2196f3", "extend_to": False,
                               "yaxis_id": "temperature", "stroke_width": 0,
                               "show": {"datalabels": True, "in_tooltip": False},
                               "data_generator": ROOM_NOW_POINT + "\nreturn Number.isFinite(value) ? [point] : [];"},
                              *([{"entity": humidity, "name": "Humidity", "type": "line", "color": "#397ca8",
                                  "yaxis_id": "humidity", "curve": "smooth", "stroke_width": 1,
                                  "data_generator": ROOM_AVG_NOW}] if humidity else [])]}]
    popups.append({"type": "custom:bubble-card", "card_type": "pop-up", "hash": hash_, "name": name, "icon": icon,
        "entity": group, "button_type": "switch", "show_header": True, "modules": ["default", "room_brightness"],
        "tap_action": {"action": "toggle"}, "hold_action": {"action": "more-info"},
        "sub_button": {"main": head, "bottom": []}, **(two_cols(cards, right) if right else {"cards": cards})})

B = "custom:bubble-card"
VAC = "vacuum.roborock_qrevo_master"
WASHER = "input_select.washing_machine"
PRINTER_DEV = "3e33c4e522ff2944ddc80ed8bcea3fd7"
AMS_DEV = "5048ad5e4696e2a7552e5a9f8fcfa27b"
AMS_HT_DEV = "ad1cbcf25b073b0932127969cd6e72a0"
EXT_SPOOL_DEV = "f1652ef561e7e44960e6963f968d96d4"
modes = [{"name": "HVAC modes menu", "select_attribute": "hvac_modes", "state_background": False, "show_arrow": False}]

def act(action, entity):
    return {"action": "perform-action", "perform_action": action, "target": {"entity_id": entity}}

PRINT = "sensor.p1s_print_status"

def print_button(action, icon, *states, **tap):
    press = {"action": "perform-action", "perform_action": "button.press", "target": {"entity_id": f"button.p1s_{action}_printing"}} | tap
    return {"entity": f"button.p1s_{action}_printing", "icon": icon, "show_state": False, "show_background": True,
            "tap_action": press, "visibility": [{"condition": "state", "entity": PRINT, "state": list(states)}]}

def status(cond, card):
    return {"type": "conditional", "conditions": [cond], "card": card}

# Match the view badges' theme colors while keeping the smaller heading badge size.
HEADING_BADGE_PILL = """.heading-badge, button.button {
  box-sizing: border-box;
  min-height: 26px;
  padding: 0 8px;
  border: var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color));
  border-radius: 9999px;
  background: var(--ha-card-background, var(--card-background-color));
}
button.button::before { content: none; }
"""
HEADING_BADGE_STYLE = {"style": {
    "hui-entity-heading-badge $": {"ha-heading-badge $": HEADING_BADGE_PILL},
    "hui-button-heading-badge $": {"ha-control-button $": HEADING_BADGE_PILL},
}}

weather_badges = [
    {"type": "entity", "entity": "weather.knmi_eindhoven", "show_state": True,
     "tap_action": {"action": "navigate", "navigation_path": "#weather"}},
    {"type": "entity", "entity": "sensor.outside_temperature", "show_state": True,
     "tap_action": {"action": "more-info"}},
]

room_badges = [
    {"type": "entity", "entity": "sensor.lights_on_total", "icon": "mdi:lightbulb-group", "show_state": True,
     "tap_action": {"action": "more-info", "entity": "light.all_lights"},
     "visibility": [{"condition": "numeric_state", "entity": "sensor.lights_on_total", "above": 0}]},
    {"type": "button", "text": "All off", "icon": "mdi:lightbulb-off-outline",
     "tap_action": act("light.turn_off", "light.all_lights"),
     "visibility": [{"condition": "state", "entity": "light.all_lights", "state": "on"}]},
]

ALERT_TEMPLATES = {h["name"]: h["state"] for h in yaml.safe_load((REPO / "helpers/alerts.yaml").read_text())["template"]["sensor"]}


alert_popups = []


def device_alert(count_sensor, helper_name, title, icon, hash_, *, show_level=False):
    # reuse the helper's Jinja so the summary and list always match its count
    listing = ALERT_TEMPLATES[helper_name].replace("{{ ns.items | count }}", "{{ ns.items | to_json }}")
    assert listing != ALERT_TEMPLATES[helper_name], f"{helper_name}: template must end in {{{{ ns.items | count }}}}"
    # one Bubble button per device, so the pop-up matches the rest of the dashboard
    level_style = ""
    if show_level:
        level_style = (", 'styles': \"${(() => { const line = card.querySelector('.bubble-state');"
                       " if (line) line.innerText = \" ~ (i.level | to_json) ~ \"; return ''; })()}\"")
    rows = ALERT_TEMPLATES[helper_name].replace("{{ ns.items | count }}", (
        "{% set out = namespace(cards=[]) %}{% for i in ns.items %}"
        "{% set out.cards = out.cards + [{'type': 'custom:bubble-card', 'card_type': 'button', 'button_type': 'state',"
        " 'entity': i.entity, 'name': i.name, 'show_state': true, 'modules': ['default']" + level_style + "}] %}"
        "{% endfor %}{{ out.cards }}"))
    # line 1 "<title> (N)", line 2 "Name (level), ..."; renderTemplate renders Jinja server-side
    styles = ("${(() => {\n"
              f"  const r = renderTemplate({json.dumps(listing)});\n"
              "  let items = [];\n"
              "  try { items = Array.isArray(r) ? r : JSON.parse(r || '[]'); } catch (e) {}\n"
              f"  const name = card.querySelector('.bubble-name'), line = card.querySelector('.bubble-state');\n"
              f"  if (name) name.innerText = `{title} (${{items.length}})`;\n"
              "  if (line) line.innerText = items.map((i) => i.level ? `${i.name} (${i.level})` : i.name).join(', ');\n"
              "  return '';\n"
              "})()}\n")
    alert_popups.append({"type": B, "card_type": "pop-up", "hash": hash_, "name": title, "icon": icon,
                         "button_type": "name", "modules": ["default"], "sub_button": {"main": [], "bottom": []},
                         "styles": ("${(() => { const n = card.querySelector('.bubble-name');"
                                    f" if (n) n.innerText = `{title} (${{hass.states['{count_sensor}']?.state ?? 0}})`;"
                                    " return ''; })()}\n"),
                         "cards": [{"type": "custom:auto-entities", "filter": {"template": rows}, "show_empty": False,
                                    "card": {"type": "vertical-stack"}, "card_param": "cards"}]})
    nav = {"action": "navigate", "navigation_path": hash_}
    return status({"condition": "numeric_state", "entity": count_sensor, "above": 0},
                  {"type": B, "card_type": "button", "button_type": "state", "entity": count_sensor, "name": title,
                   "icon": icon, "show_state": True, "modules": ["default", "room_status"], "styles": styles,
                   "tap_action": nav, "button_action": {"tap_action": nav}})


WARNING = "binary_sensor.knmi_warning"
knmi_warning = status({"condition": "state", "entity": WARNING, "state": "on"},
    {"type": B, "card_type": "button", "button_type": "state", "entity": WARNING, "name": "Weather warning",
     "icon": "mdi:alert-outline", "show_state": False, "show_attribute": True, "attribute": "title",
     "modules": ["default", "room_status"], "tap_action": {"action": "navigate", "navigation_path": "#weather"},
     "button_action": {"tap_action": {"action": "navigate", "navigation_path": "#weather"}}})

def roborock_alert(cond, title, show_state=True):
    nav = {"action": "navigate", "navigation_path": "#vacuum"}
    return status(cond, {"type": B, "card_type": "button", "button_type": "state", "entity": cond["entity"],
                         "name": title, "icon": "mdi:alert-outline", "show_state": show_state, "modules": ["default"],
                         "styles": ".bubble-icon { color: var(--warning-color) !important; }\n",
                         "tap_action": nav, "button_action": {"tap_action": nav}})


status_cards = [
    knmi_warning,
    roborock_alert({"condition": "state", "entity": "sensor.roborock_qrevo_master_vacuum_error",
                    "state_not": ["none", "unknown", "unavailable"]}, "Roborock vacuum error"),
    roborock_alert({"condition": "state", "entity": "sensor.roborock_qrevo_master_dock_dock_error",
                    "state_not": ["ok", "unknown", "unavailable"]}, "Roborock dock error"),
    roborock_alert({"condition": "state", "entity": "binary_sensor.roborock_qrevo_master_dock_clean_water_box",
                    "state": "on"}, "Roborock: Check clean water tank", show_state=False),
    roborock_alert({"condition": "state", "entity": "binary_sensor.roborock_qrevo_master_dock_dirty_water_box",
                    "state": "on"}, "Roborock: Check dirty water tank", show_state=False),
    device_alert("sensor.low_battery_count", "Low battery count", "Low batteries", "mdi:battery-alert-variant-outline", "#low-batteries"),
    device_alert("sensor.disconnected_device_count", "Disconnected device count", "Disconnected devices", "mdi:lan-disconnect", "#disconnected-devices"),
    device_alert("sensor.stale_device_count", "Stale device count", "Stale devices", "mdi:clock-alert-outline",
                 "#stale-devices", show_level=True),
    status({"condition": "state", "entity": PRINT, "state": ["running", "pause"]},
           {"type": B, "card_type": "button", "button_type": "name", "entity": PRINT, "name": "Printing",
            "icon": "mdi:printer-3d-nozzle", "show_state": True, "modules": ["default", "room_status"],
            "tap_action": {"action": "navigate", "navigation_path": "bambu"},
            "button_action": {"tap_action": {"action": "navigate", "navigation_path": "bambu"}},
            # file name as the title, progress as the state line
            "styles": ("${(() => { const n = card.querySelector('.bubble-name'), l = card.querySelector('.bubble-state');"
                       " const task = hass.states['sensor.p1s_task_name']?.state;"
                       " if (n) n.innerText = task && !['unknown', 'unavailable', ''].includes(task) ? task : 'Printing';"
                       " if (l) l.innerText = `${hass.states['sensor.p1s_print_progress']?.state ?? 0}%`"
                       " + (state === 'pause' ? ' · paused' : '');"
                       " return ''; })()}\n"),
            "sub_button": [
                sub("sensor.p1s_remaining_time", "mdi:timer-sand"),
                print_button("pause", "mdi:pause", "running"),
                print_button("resume", "mdi:play", "pause"),
                print_button("stop", "mdi:stop", "running", "pause", confirmation={"text": "Stop the print? It can't be resumed."})]}),
    status({"condition": "state", "entity": PRINT, "state": ["running", "pause"]},
           {"type": "picture-entity", "entity": "camera.p1s_camera", "camera_view": "live", "show_name": False, "show_state": False,
            "tap_action": {"action": "navigate", "navigation_path": "bambu"}}),
    status({"condition": "state", "entity": WASHER, "state": "Running"},
           {"type": B, "card_type": "button", "button_type": "name", "entity": WASHER,
            "name": "Washing machine running", "icon": "mdi:washing-machine", "modules": ["default", "room_status"],
            "sub_button": [{"entity": "sensor.washing_machine_power", "show_state": True, "show_background": False}]}),
    status({"condition": "state", "entity": WASHER, "state": "Done"},
           {"type": B, "card_type": "button", "button_type": "name", "entity": WASHER,
            "name": "Washing machine done", "icon": "mdi:washing-machine-alert", "modules": ["default", "room_status"],
            "sub_button": [{"name": "Emptied", "icon": "mdi:check", "show_name": True, "sub_button_type": "default",
                            "tap_action": {"action": "perform-action", "perform_action": "input_select.select_option",
                                           "target": {"entity_id": WASHER}, "data": {"option": "Standby"}}}]}),
    status({"condition": "state", "entity": "binary_sensor.frontdoor_sensor_contact", "state": "on"},
           {"type": B, "card_type": "button", "button_type": "state", "entity": "binary_sensor.frontdoor_sensor_contact",
            "name": "Front door open", "icon": "mdi:door-open", "show_last_changed": True}),
]

CLIMATE_STYLE = ":host { --bubble-state-climate-heat-color: #bf360c; }\n"

climate = [
    {"type": "heading", "heading": "Climate", "heading_style": "title"},
    {"type": B, "card_type": "climate", "entity": "climate.living_room", "name": "Central heating", "icon": "mdi:radiator",
     "min_temp": 15, "max_temp": 23, "step": 0.5, "state_color": True, "show_state": True, "card_layout": "large",
     "show_attribute": True, "attribute": "current_temperature", "sub_button": modes,
     "modules": ["default", "room_status"], "styles": CLIMATE_STYLE},
    {"type": B, "card_type": "climate", "entity": "climate.living_room_airco", "name": "Air conditioning",
     "icon": "mdi:air-conditioner", "state_color": True, "show_state": True, "card_layout": "large", "sub_button": modes,
     "modules": ["default", "room_status"], "styles": CLIMATE_STYLE},
]

ECHT_DAYS = (1, 4, 5, 6)  # Monday is 0, as in Python's weekday().
ECHT_WEATHER_SCHEDULE = f"now().weekday() in {list(ECHT_DAYS)}"

weather = [
    {"type": "heading", "heading": "Weather", "heading_style": "title", "badges": weather_badges,
     "card_mod": HEADING_BADGE_STYLE},
    {"type": B, "card_type": "button", "button_type": "state", "entity": "weather.knmi_eindhoven", "name": "Weather Eindhoven",
     "button_action": {"tap_action": {"action": "navigate", "navigation_path": "#weather"}}, "tap_action": {"action": "navigate", "navigation_path": "#weather"},
     "card_layout": "large-2-rows", "show_state": True, "show_attribute": True, "attribute": "temperature",
     "sub_button": [sub("sensor.knmi_max_temperature_today", "mdi:thermometer-chevron-up"),
                    sub("sensor.knmi_min_temperature_today", "mdi:thermometer-chevron-down"),
                    sub("sensor.knmi_precipitation_today", "mdi:weather-rainy")]},
    # Use Home Assistant's local time, not the dashboard viewer's timezone.
    status({"condition": "template", "value_template": "{{ " + ECHT_WEATHER_SCHEDULE + " }}"},
           {"type": B, "card_type": "button", "button_type": "state", "entity": "weather.echt", "name": "Weather Echt",
            "show_state": True, "show_attribute": True, "attribute": "temperature",
            "tap_action": {"action": "more-info"}, "button_action": {"tap_action": {"action": "more-info"}}}),
]

# the zoommap gadget has fixed sizes (330x330, 550x512) that never fit the pop-up width;
# this animated image scales with the card instead
radar = {"type": "picture", "image": "https://image.buienradar.nl/2.0/image/animation/RadarMapRainNL"
         "?height=512&width=500&renderBackground=True&renderBranding=False&renderText=True"}


# Buienradar has no rain graph widget, but its raintext endpoint allows CORS: "<0-255>|HH:MM" per 5 min,
# 0 = dry, else 10^((v-109)/32) mm/h
def rain_series(name, color):
    # Use a stable chart entity so a missing work zone doesn't hide the home series.
    setup = "const latitude = 51.44, longitude = 5.48;" if name != "Work" else """
const {latitude, longitude} = hass.states['zone.work']?.attributes ?? {};
if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return [];
const parts = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/Amsterdam', weekday: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
}).formatToParts(now);
const {weekday, hour, minute} = Object.fromEntries(parts.map(({type, value}) => [type, value]));
const localMinute = Number(hour) * 60 + Number(minute);
if (weekday === 'Sat' || weekday === 'Sun' || localMinute < 360 || localMinute >= 1080) return [];
"""
    timestamp = """
    const pointMinute = h * 60 + m;
    if (pointMinute < 360 || pointMinute >= 1080) return [];
    const time = (Math.floor(now.getTime() / 60000) + pointMinute - localMinute) * 60000;
""" if name == "Work" else """
    const d = new Date(now); d.setHours(h, m, 0, 0);
    if (d < now - 3600e3) d.setDate(d.getDate() + 1);  // times past midnight
    const time = d.getTime();
"""
    if name == "Echt":
        day_names = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
        setup = "const days = " + json.dumps([day_names[day] for day in ECHT_DAYS]) + """;
const latitude = 51.10583, longitude = 5.87361;
const local = new Intl.DateTimeFormat('en-GB', {
  timeZone: 'Europe/Amsterdam', weekday: 'short', hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
});
const parts = (date) => Object.fromEntries(local.formatToParts(date).map(({type, value}) => [type, value]));
if (!days.includes(parts(now).weekday)) return [];
// Match local clock labels in forecast order to real instants, including DST changes.
const step = 5 * 60000;
const firstSlot = Math.floor(now.getTime() / step) * step;
const points = Array.from({length: 26}, (_, i) => {
  const time = firstSlot + (i - 1) * step;
  return {time, ...parts(time)};
});
let previous = -1;
"""
        timestamp = """
    const index = points.findIndex((point, i) => i > previous && +point.hour === h && +point.minute === m);
    if (index < 0) return [];
    previous = index;
    const {time, weekday} = points[index];
    if (!days.includes(weekday)) return [];
"""
    return {"entity": "sun.sun", "name": name, "unit": "mm/h", "type": "column", "color": color,
        "data_generator": "const now = new Date();\n" + setup + r"""
try {
  const r = await fetch(`https://gpsgadget.buienradar.nl/data/raintext?lat=${latitude}&lon=${longitude}&c=${now.getTime()}`);
  if (!r.ok) return [];
  return Array.from((await r.text()).matchAll(/^(\d{1,3})\|(\d{2}):(\d{2})\r?$/gm)).flatMap(([, v, h, m]) => {
    [v, h, m] = [v, h, m].map(Number);""" + timestamp + """
    return [[time, v ? Math.round(10 ** ((v - 109) / 32) * 10) / 10 : 0]];
  });
} catch {
  return [];
}"""}


def rain_chart(compact):
    home_rain = rain_series("Home", "#2196f3")
    work_rain = rain_series("Work", "#ff9800")
    echt_rain = rain_series("Echt", "#9c27b0")
    # Keep Home and Work visible even with no data; the title carries the third legend slot on Echt days.
    legend_style = """#header { display: flex; align-items: baseline; gap: 8px; }
#header::before, #header::after, #header__title::after {
  order: 1;
  flex-shrink: 0;
  color: var(--secondary-text-color);
  font-size: 12px;
  padding-left: 12px;
  background: radial-gradient(circle closest-side, var(--rain-legend-color) 85%, transparent) left center / 8px 8px no-repeat;
}
#header::before { margin-left: auto; }
"""

    def legend_label(selector, entry):
        return f'{selector} {{ content: "{entry["name"]}"; --rain-legend-color: {entry["color"]}; }}\n'

    legend_style += (
        "{% if " + ECHT_WEATHER_SCHEDULE + " %}\n"
        "#header__title { display: flex; flex: 1; align-items: baseline; gap: 8px; min-width: 0; }\n"
        "#header__title::after { margin-left: auto; }\n"
        "#header::before { margin-left: 0; }\n"
        + legend_label("#header__title::after", work_rain)
        + legend_label("#header::before", home_rain)
        + legend_label("#header::after", echt_rain)
        + "{% else %}\n"
        + legend_label("#header::before", work_rain)
        + legend_label("#header::after", home_rain)
        + "{% endif %}\n"
    )
    return {"type": "custom:apexcharts-card", "graph_span": "2h", "span": {"start": "minute"}, "update_interval": "5min",
        "grid_options": {"columns": "full", "rows": "auto"},  # fixed rows leave blank space under the chart
        "header": {"show": True, "title": "Rain next 2 hours", "show_states": False} | (
            {"title_actions": {"tap_action": {"action": "navigate", "navigation_path": "#weather"}}} if compact else {}),
        "yaxis": [{"min": 0, "max": "~3", "decimals": 1, "apex_config": {"tickAmount": 3}}],
        "card_mod": {"style": BUBBLE_STYLE["style"] + legend_style},
        "apex_config": {"chart": {"height": 150 if compact else 220}, "legend": {"show": False},
                        "tooltip": {"x": {"format": "HH:mm"}},
                        "xaxis": {"tickAmount": 4, "labels": {"datetimeUTC": False, "format": "HH:mm"}}},
        "series": [home_rain, work_rain, echt_rain]}


weather.append(rain_chart(True))

energy_summary = [
    {"type": "heading", "heading": "Energy", "heading_style": "title"},
    {"type": B, "card_type": "button", "button_type": "state", "entity": "sensor.power_consumed", "name": "Energy",
     "icon": "mdi:lightning-bolt", "show_state": True,
     "tap_action": {"action": "navigate", "navigation_path": "energy"},
     "button_action": {"tap_action": {"action": "navigate", "navigation_path": "energy"}},
     "sub_button": [sub("sensor.water_pulse_meter", "mdi:water")]},
]


def vac_state(*states):
    return [{"condition": "state", "entity": VAC, "state": list(states)}]


def clean(name, icon, area=None):
    action = ({"action": "perform-action", "perform_action": "vacuum.clean_area", "target": {"entity_id": VAC},
               "data": {"cleaning_area_id": [area]}} if area else act("vacuum.start", VAC))
    return {"type": B, "card_type": "button", "button_type": "name", "name": name, "icon": icon,
            "tap_action": action, "button_action": {"tap_action": action}}


vacuum_controls = [
    sub("sensor.roborock_qrevo_master_current_room", "mdi:map-marker-outline", visibility=vac_state("cleaning", "returning")),
    {"name": "Return to dock", "icon": "mdi:home-import-outline", "tap_action": act("vacuum.return_to_base", VAC),
     "visibility": [{"condition": "state", "entity": VAC, "state_not": "docked"}]},
    {"name": "Pause", "icon": "mdi:pause", "tap_action": act("vacuum.pause", VAC),
     "visibility": vac_state("cleaning", "returning")},
    {"name": "Start", "icon": "mdi:play", "tap_action": {"action": "navigate", "navigation_path": "#vacuum-start"},
     "visibility": vac_state("docked", "idle", "paused", "error")},
]

vacuum_cards = [
    {"type": "heading", "heading": "Vacuum", "heading_style": "title"},
    {"type": B, "card_type": "button", "button_type": "state", "entity": VAC, "name": "Robot vacuum", "icon": "mdi:robot-vacuum",
     "show_state": True, "show_last_changed": False, "modules": ["default", "ulm_icon", "room_status"],
     "tap_action": {"action": "navigate", "navigation_path": "#vacuum"},
     "button_action": {"tap_action": {"action": "navigate", "navigation_path": "#vacuum"}},
     # progress in the state line while cleaning, instead of a sub-button
     "styles": ("${['cleaning', 'returning'].includes(state) ? `.bubble-state::after { content: '\\\\00a0· ${"
                "hass.states['sensor.roborock_qrevo_master_cleaning_progress']?.state ?? 0}%'; }` : ''}\n"),
     "sub_button": vacuum_controls},
]

def vac_tile(entity, name, icon, *states):
    t = {"type": B, "card_type": "button", "button_type": "state", "entity": entity, "name": name,
         "show_state": True, "show_last_changed": False, "modules": ["default", "ulm_icon"],
         "tap_action": {"action": "more-info"}, "button_action": {"tap_action": {"action": "more-info"}}}
    if icon: t["icon"] = icon
    return t | {"visibility": vac_state(*states)} if states else t

vacuum_info = [
    vac_tile("sensor.roborock_qrevo_master_battery", "Battery", None),
    vac_tile("sensor.roborock_qrevo_master_current_room", "Room", "mdi:map-marker-outline", "cleaning", "returning"),
    vac_tile("sensor.roborock_qrevo_master_cleaning_progress", "Progress", "mdi:progress-clock", "cleaning", "returning"),
    vac_tile("sensor.roborock_qrevo_master_cleaning_area", "Cleaned area", "mdi:texture-box"),
    vac_tile("sensor.roborock_qrevo_master_cleaning_time", "Cleaning time", "mdi:timer-outline") | {
        # Bubble keeps rewriting the state text, so overlay the minutes instead of setting it
        "styles": (".bubble-state { visibility: hidden; position: relative; }\n"
                   ".bubble-state::after { visibility: visible; position: absolute; left: 0; content: '${Math.round(state / 60)} min'; }\n")},
]

vacuum_map_popup = {"type": B, "card_type": "pop-up", "hash": "#vacuum", "name": "Robot vacuum", "icon": "mdi:robot-vacuum",
    "entity": VAC, "button_type": "state", "show_state": True, "modules": ["default"],
    "sub_button": {"main": vacuum_controls[1:], "bottom": []},
    "cards": [{"type": "grid", "columns": 2, "square": False, "cards": vacuum_info},
              {"type": "custom:xiaomi-vacuum-map-card", "vacuum_platform": "Roborock", "entity": VAC,
               "map_source": {"camera": "image.roborock_qrevo_master_appartement_custom",
                              "crop": {"top": 215, "bottom": 175, "left": 190, "right": 205}},
               "map_locked": True, "calibration_source": {"camera": True}}]}

vacuum_popup = {"type": B, "card_type": "pop-up", "hash": "#vacuum-start", "name": "Start cleaning", "icon": "mdi:robot-vacuum",
    "entity": VAC, "button_type": "name", "modules": ["default"], "close_on_click": True, "sub_button": {"main": [], "bottom": []},
    "cards": [{"type": "horizontal-stack", "cards": [clean("Kitchen", "mdi:fridge-outline", "kitchen"),
                                                     clean("Living room", "mdi:sofa-outline", "living_room")]},
              {"type": "horizontal-stack", "cards": [clean("Office", "mdi:desk", "office"),
                                                     clean("All", "mdi:home-outline")]}]}

home = {"title": "Home", "path": "home", "icon": "mdi:home-variant-outline",
        "show_icon_and_title": True, "type": "sections", "max_columns": 2,
        "sections": [{"type": "grid", "column_span": 2, "cards": [
                         {"type": "heading", "heading": "Rooms", "heading_style": "title", "badges": room_badges,
                          "card_mod": HEADING_BADGE_STYLE},
                         # layout-card: 2 rooms per row on phone, 3 from 768px
                         {"type": "custom:layout-card", "layout_type": "custom:grid-layout", "grid_options": {"columns": "full"}, "cards": room_cards,
                          "layout": {"grid-template-columns": "repeat(2, 1fr)", "grid-gap": "6px", "margin": "0", "padding": "0",
                                     "mediaquery": {"(min-width: 768px)": {"grid-template-columns": "repeat(3, 1fr)"}}}}]},
                     {"type": "grid", "cards": weather + energy_summary},
                     {"type": "grid", "cards": [
                         {"type": "heading", "heading": "Status", "heading_style": "title",
                          "visibility": [{"condition": "or", "conditions": [c["conditions"][0] for c in status_cards]}]},
                     ] + status_cards + climate + vacuum_cards},
                     {"type": "grid", "cards": popups + [vacuum_map_popup, vacuum_popup] + alert_popups}]}

def usage_chart(title, series):
    return {"type": "custom:apexcharts-card", "graph_span": "6h", "header": {"show": True, "title": title, "show_states": False},
            "card_mod": BUBBLE_STYLE,
            "apex_config": {"chart": {"height": 150}, "legend": {"show": False},
                                                     "xaxis": {"labels": {"datetimeUTC": False, "format": "HH:mm"}}},
            "series": [series]}


energy = {"title": "Energy", "path": "energy", "icon": "mdi:lightning-bolt",
          "show_icon_and_title": True, "type": "sections", "max_columns": 2, "sections": [
    {"type": "grid", "column_span": 2, "cards": [
        {"type": "heading", "heading": "Last 6 hours", "heading_style": "title"},
        # stacked on phone, side by side from 768px
        {"type": "custom:layout-card", "layout_type": "custom:grid-layout", "grid_options": {"columns": "full"},
         "layout": {"grid-template-columns": "1fr", "grid-gap": "8px", "margin": "0", "padding": "0",
                    "mediaquery": {"(min-width: 768px)": {"grid-template-columns": "repeat(3, 1fr)"}}}, "cards": [
        usage_chart("Power", {"entity": "sensor.power_consumed", "name": "Power", "color": "#ffc107", "stroke_width": 2,
                              "group_by": {"func": "avg", "duration": "5min"}}),
        # the gas meter only reports a cumulative total, so show the hourly change from its statistics
        usage_chart("Gas", {"entity": "sensor.gas_consumed", "name": "Gas", "type": "column", "color": "#ff7043",
                            "unit": "m³", "float_precision": 2, "statistics": {"type": "change", "period": "hour", "align": "start"}}),
        usage_chart("Water", {"entity": "sensor.water_pulse_meter", "name": "Water", "color": "#2196f3", "stroke_width": 2,
                              "unit": "l/min", "group_by": {"func": "max", "duration": "5min"}})]}]},
    {"type": "grid", "cards": [{"type": "energy-date-selection"}, {"type": "energy-distribution", "link_dashboard": True},
                               {"type": "energy-sources-table", "types": ["grid", "gas", "water"], "show_only_totals": True}]},
    {"type": "grid", "cards": [{"type": "energy-usage-graph"}, {"type": "energy-water-graph"}]}]}

def printer_power(name, switch, power, icon, tap=None):
    # Match the standalone Bambu dashboard: green on, red off, neither when unavailable.
    return {"type": B, "card_type": "button", "button_type": "switch", "entity": switch,
            "name": name, "icon": icon, "show_state": True,
            "sub_button": [sub(power, visibility=[{"condition": "state", "entity": power,
                                                  "state_not": ["unknown", "unavailable"]}])],
            "grid_options": {"columns": 12},
            "styles": """.bubble-button-background {
  opacity: 1 !important;
  background-color: ${state === 'on' ? 'color-mix(in srgb, var(--green-color) 15%, transparent)' : state === 'off' ? 'color-mix(in srgb, var(--red-color) 10%, transparent)' : 'transparent'} !important;
}
.bubble-icon {
  color: ${state === 'on' ? 'var(--green-color)' : state === 'off' ? 'var(--red-color)' : 'var(--disabled-text-color)'} !important;
}
"""} | ({"tap_action": tap, "button_action": {"tap_action": tap}} if tap else {})


speed = "select.p1s_printing_speed"
speed_unavailable = ["unavailable", "unknown"]
speed_label = {"type": B, "name": "Printing speed", "icon": "mdi:speedometer", "show_state": True}
print_controls = {"type": "vertical-stack", "cards": [
    status({"condition": "state", "entity": speed, "state_not": speed_unavailable},
           speed_label | {"card_type": "select", "entity": speed}),
    status({"condition": "state", "entity": speed, "state": speed_unavailable},
           speed_label | {"card_type": "button", "button_type": "state", "entity": "sensor.p1s_speed_profile"}),
    # Bambu Cards 0.8.5 has no option to hide just the speed row. Keep its other controls.
    {"type": "custom:ha-bambulab-print_control-card", "printer": PRINTER_DEV,
     "card_mod": {"style": BUBBLE_STYLE["style"] + "#speed { display: none !important; }\n"
                           ".buttons-container { justify-content: center !important; }\n"}}]}

# The simple Bambu status card renders its ha-card inside a nested shadow root.
printer_status = {"type": "custom:mod-card",
    "card": {"type": "custom:ha-bambulab-print_status-card", "printer": PRINTER_DEV, "style": "simple"},
    "card_mod": {"style": {
        ".": "ha-card { background: none; box-shadow: none; border: none; }\n",
        "ha-bambulab-print_status-card $": {"a1-screen-card $":
            "ha-card { border-radius: var(--bubble-border-radius, 32px) !important; }\n"
            ".ha-bambulab-ssc-control-button { border-radius: 999px !important; }\n"
            ".ha-bambulab-ssc-sensors { border-radius: 20px !important; }\n"}}}}

filament_pill = {"ha-bambulab-spool $": ".ha-bambulab-spool-info { border-radius: 999px !important; }\n"}


def ams_overview(device, columns):
    # The vector AMS card nests its ha-card. Keep its four rows when wrapping it for card-mod.
    return {"type": "custom:mod-card", "grid_options": {"columns": columns, "rows": 4},
            "card": {"type": "custom:ha-bambulab-ams-card", "ams": device, "style": "vector",
                     "show_info_bar": True, "show_type": True},
            "card_mod": {"style": {
                ".": "ha-card { height: 100%; background: var(--ha-card-background, var(--card-background-color)); }\n",
                "ha-bambulab-ams-card $": {"vector-ams-card $": filament_pill | {
                    "info-bar $": ".info { border-radius: 999px !important; }\n"}}}}}


# Leave the independently powered switches visible even when the printer is offline.
printer_online = [{"condition": "state", "entity": "binary_sensor.p1s_online", "state": "on"}]
bambu = {"title": "Bambu P1S", "path": "bambu", "icon": "mdi:printer-3d",
         "show_icon_and_title": True, "type": "sections", "max_columns": 2, "sections": [
    {"type": "grid", "column_span": 2, "cards": [
        printer_power("P1S power", "switch.3d_printer_power_strip_1", "sensor.p1s_power", "mdi:printer-3d",
                      act("script.turn_on", "script.p1s_power_toggle")),
        printer_power("AMS HT power", "switch.ams_ht_power", "sensor.ams_ht_power", "mdi:power-plug"),
        {"type": "custom:layout-card", "layout_type": "custom:grid-layout", "grid_options": {"columns": "full"},
         "visibility": printer_online,
         "layout": {"grid-template-columns": "minmax(0, 1fr)", "grid-gap": "8px", "margin": "0", "padding": "0",
                    "mediaquery": {"(min-width: 768px)": {"grid-template-columns": "repeat(2, minmax(0, 1fr))"}}},
         "cards": [printer_status,
                   {"type": "picture-entity", "entity": "camera.p1s_camera", "camera_view": "live",
                    "fit_mode": "cover", "show_name": False, "show_state": False,
                    # MJPEG sets the image width but leaves its height at the feed's natural ratio.
                    "card_mod": {"style": {"hui-image $": {"ha-camera-stream $":
                        "@media (min-width: 768px) { img { height: 100%; } }\n"}}}},
                   print_controls]}]},
    {"type": "grid", "visibility": printer_online, "cards": [
        {"type": "heading", "heading": "AMS", "heading_style": "subtitle"},
        ams_overview(AMS_DEV, 12)]},
    {"type": "grid", "visibility": printer_online, "cards": [
        # The Bambu info bar suppresses its built-in title on the AMS HT.
        {"type": "heading", "heading": "AMS HT", "heading_style": "subtitle", "grid_options": {"columns": 6}},
        {"type": "heading", "heading": "External spool", "heading_style": "subtitle", "grid_options": {"columns": 6}},
        ams_overview(AMS_HT_DEV, 6),
        {"type": "custom:ha-bambulab-spool-card", "spool": EXT_SPOOL_DEV, "show_info_bar": True, "show_type": True,
         "grid_options": {"columns": 6}, "card_mod": {"style": filament_pill}}]}]}

temps = [(n, t) for n, _, _, _, t, *_ in ROOMS if t] + [("Outside", "sensor.outside_temperature")]
forecast = {"type": "custom:weather-forecast-card", "entity": "weather.knmi_eindhoven", "show_current": False,
            "forecast": {"extra_attribute": "precipitation_probability"}}
def sep(name, icon):
    return {"type": B, "card_type": "separator", "name": name, "icon": icon}

weather_popup = {"type": B, "card_type": "pop-up", "hash": "#weather", "name": "Weather", "icon": "mdi:weather-partly-cloudy",
    "entity": "weather.knmi_eindhoven", "button_type": "state", "show_state": True, "show_attribute": True, "attribute": "temperature",
    "modules": ["default"], "sub_button": {"main": [], "bottom": []},
    **two_cols(
        [knmi_warning,
         sep("Forecast", "mdi:calendar-outline"),
         {"type": "markdown", "content": "{{ states('sensor.knmi_weather_forecast') }}"},
         forecast | {"default_forecast": "hourly", "forecast_types": "hourly"},
         forecast | {"default_forecast": "daily", "forecast_types": "daily"},
         sep("Temperature", "mdi:thermometer"),
         {"type": "custom:apexcharts-card", "graph_span": "48h",
          "header": {"show": True, "title": "Temperature", "show_states": True, "colorize_states": True},
          "apex_config": {"legend": {"show": False}}, "series": [{"entity": e, "name": n} for n, e in temps]}],
        [sep("Rain radar", "mdi:radar"), radar, rain_chart(False)])}
home["sections"][-1]["cards"].append(weather_popup)

dash = {"x-meta": {"title": "Home", "icon": "mdi:home-variant-outline", "show_in_sidebar": True},
        "views": [home, energy, bambu]}
hdr = "# Home dashboard on Bubble Card. Deploy: scripts/ha_install.py dashboards home-dashboard\n# Needs: helpers/rooms.yaml, bubble-modules/ulm_icon.yaml. Generated by scripts/gen_home_dashboard.py; edit that, not this file.\n"
(REPO / "dashboards/home-dashboard.yaml").open("w").write(hdr + yaml.dump(dash, Dumper=type('D', (yaml.SafeDumper,), {'ignore_aliases': lambda *a: True}), sort_keys=False, allow_unicode=True, width=120))
