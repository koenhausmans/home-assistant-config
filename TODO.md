TODO Automation Blueprints:
===========================

- [x] Renamed repo to ha-automation-blueprints, please update documentation.
- [x] Propose a new folder structure, next to lighting/switch automations (which have the same purpose but different input?), there is also the appliance washing machine blueprint and I want to add an automation for climate control using my airco.
- [x] I want to have a blueprint to use my airconditioning for heating my apartment. It should be possible to specify on a day by day basis (weekly schedule) when the airconditioning should function. It should provide a setpoint for the morning period (configurable), as well as the evening period. On friday I work from home and I want it to function the entire day. Is there some mechanism to recognize if somebody is at home? I have nest thermostat that has a home/away function, could this be used for triggering the airco as well? My girlfriend doesn't have the Nest app installed on her phone and I'd like to keep it that way.
- [x] Rewrite README.md to no longer contain "Blueprint x - ...". Table with the blueprints and links towards the actual blueprint?

- [ ] Rename local repository to the new naming

Air-conditioning blueprint:
---------------------------

- [ ] Is this weekly schedule documented somewhere?
  - Monday morning 06:30 - 08:30 and evening 18:00 - 22:30
  - Tuesday morning 07:00 - 08:00
  - Wednesday evening 18:00 - 22:30
  - Thursday morning 06:30 - 08:30 and evening 18:00 - 22:30
  - Friday morning: 07:00 - 08:30 daytime entire day until 17:00, no evening. Start daytime only if present
  - Saturday daytime 9:00 - 17:00, but only start if present
  - Sunday daytime 9:00 - 18:00, but only if present. Evening 18:00 - 22:30

Scripts:
--------

- [ ] Is there a possibility to automatically install these blueprints (updates to the blueprints) to my Home Assistant installation using a script? I do not want to store the Home Assistant URL in the source code. Can you propose a scripts/ folder with an install.sh script to install. On first execution ask for the HA URL and credentials that are useful and store them in a local configuration file for next executions. This config file should be gitignored.

Dashboard:
----------

- [ ] Add bathroom temperature & humidity sensor in Home Assistant, currently not installed yet
- [X] Add titles with the tabbar on the Home dashboard
- [ ] Fix energy graphs, remove heating, add dot at end with current value if not zoomed
- [ ] Why is there a lower limit of 17C for the Central heating?

Cleanup after the new `home-dashboard` dashboard works:
----------------------------------------------------

- [X] Removed the old `dashboard-home` dashboard. The Vacuum popup in `home-dashboard` replaces its Vacuum view.
- [X] Remove the `ui-lovelace-minimalist` dashboard and the UI Lovelace Minimalist integration.
- [ ] Remove unused frontend resources, after checking the other dashboards (`bambu-dashboard`, `dashboard-power`, `dashboard-temperature`, `roborock-qrevo`, `lovelace`) don't use them: button-card, vertical-stack-in-card, hui-element, config-template-card, custom-ui, light-entity-card, my-cards, state-switch, mushroom. Keep card-mod and layout-card: `home-dashboard` uses them.
- [ ] Remove the dashboards now covered by `home-dashboard` tabs: `dashboard-power`, `dashboard-temperature`, `bambu-dashboard`, `roborock-qrevo`, `map`.
- [ ] After removing `bambu-dashboard`: button-card, config-template-card and timer-bar-card are likely unused too.
- [X] Delete `input_boolean.washing_machine_running`: replaced by `input_select.washing_machine` (blueprint v0.3.0).
- [ ] Delete the `Toilet lights` group (`light.toilet_lights`) and `Toilet lights on` sensor in HA: the toilet light moved into `Bathroom lights`.
- [ ] Check for old blueprint copies in HA (imported from previous repo URLs), re-point their automations, delete the copies.


