# Invariants: washing_machine_done_notifier

- `running` sets the `input_select` helper to `Running`; `done` notifies only while it is `Running`, then sets `Done`. This gate stops idle dips and restarts from firing a false "done".
- Options are exactly `Standby`, `Running`, `Done`: the blueprint selects them by name.
- The loop also ends when the helper leaves `Done` (dashboard acknowledge). After the loop, set `Standby` only if still `Done`, so a new `Running` is never overwritten.
- `mode: restart` — a new `running` cancels the notify loop and re-arms the helper.
- The notify loop is `repeat.until` (body runs before `wait` is read). Timeout re-sends; Acknowledge stops and clears the card.
- Acknowledge comes only from the Companion app (`mobile_app_notification_action`, `ACK_<TAG>`), so `notify_service` is a `mobile_app_*` service. `extra_targets` are delivery-only.
- `tag` groups re-sends, derives the action id and is used by `clear_notification`. Use a distinct tag per appliance.
- Self-contained: no sun engine.
