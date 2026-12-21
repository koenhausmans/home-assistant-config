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

- [X] Is it an option to store my dashboard in this repository and auto install it into my home assistant setup?
- [X] Do a proposal for a full dashboard based on the current home dashboard that I once made.
  - Give me a list of modern plugins to use for a dashboard, right now I mostly rely on Bubble Card. Is this still best practice?
  - I prefer to have popup cards for details of a specific room and control individual lights.
  - In the specific room cards I want to be able to toggle the entire room (lights), but also specify a specific scene.
- [X] Add a vacuum bubble card on the home screen, similar to the old dashboard-home.
    - [X] Include buttons on the vacuum bubble card, return to home, pause (when running), or start when not running. On start ask which rooms to clean (several options; Kitchen, Living Room, Office, All)
- [X] What are the tabs at the bottom of the screen doing in this case?
- [X] Add colored background to the room cards in case there is something relevant, lights on = light yellow BG. Notification (e.g. washing machine = orange BG).
- [X] Add a washing machine status if it is running or when it is completed.
- [X] Add warnings in the notifications popup about empty batteries
- [X] Add warnings in the notifications list about disconnected devices (with an optional exemption list from the notifications)
- [X] Change the roborock vacuum tab to a popup when clicking on the vacuum icon on the home tab.
- [X] When clicking on a "Clean Room" button in the vacuum popup, if it is accepted, please close the popup automatically.
- [X] Fix the buienradar popup
  - [X] Move the weather popup to the temperature tab, the current content of the weather popup should move to a (renamed) weather tab.
- [X] Is it possible to add an animation on top of the progress bar for the vacuum? Sort of like a glow overlay that animates from left to right.
- [X] Add a bambulab 3D printer card on the home tab when it is running. Is it possible to show the percentage it is done, the time remaining until completion and a pause(or resume) & stop button?
- [X] Is it possible to add a background icon to the room cards? Make it the current icon, but than rendered on the background of the card. Ideally located on the bottom right and there is some parts of the icons rendered outside of the box for a visually appealing effect.
- [X] Change the view, add the rooms on the top and make them wider, they should cover both columns of the current view.
- [X] Test whether room cleaning works with the Roborock
- [?] Test washing machine notifications
- [X] Test bambulab integration on home page
- [X] Add subwoofer to lviing room popup
- [X] Add bambu printer live feed on home page when the printer is running.
- [X] Remove the map tab
- [X] Move the weather information towards a popup instead of a tab.
- [X] Is it possible to make the bambu tab look more like the other bambu dashboard? At least use bubble cards if possible for the rounded corners?
- [X] Is there a mini bubble card possible to visually shows the rani forecast for the next 2 hours?
- [X] Rename this dashboard to Home and place it at the top of the sidebar. Can you make it the default page on both my laptop as well as my phoneS?
- [X] Reduce the spacing in between the different lights / scenes in the popup.
- [X] Change the Room Temperature graphs to the nicer looking graph of ApexCharts(?).
- [X] Is ApexCharts still being used? I saw something about a license change and therefore closing of the HomeAssistnat plugin. Is that correct? Can you recommend a successor / alternative?
- [X] Add some kind of hint on the scenes that showcase what the scene is about, colored / dark / light. Do a proposal.
   - [X] Increase the scene transition timer. What's the current time set to?
- [X] Make the orange of central heating / air conditioning darker. And add the animated bar (like vacuum / washing machine) overlay here as well.
- [ ] Add the current power / gas / water usage to the home tab. On click move over to the energy tab.
   - Change the energy dashboard, 
- [ ] 3D printer overview
   - Add AMS & AMS HT titles
   - Teh printing speed widget does not seem to be a bubble card, possble to fix?
   - Move the P1S power and the toggle button for turning the 3D printer on to the top left.
   - Add colors to the toggle button. (see Bambu P1S dashboard)
   - Add AMS HT toggle button
   - Can you add a live view of the printer (next to the current widget that allows for switching)?
   - Is the AMS HT even in the dashboard currently? Or is the external spool missing?
   - Add the filament types in the spool overview
- [ ] Energy mode tab page
   - Add the power / gas / water usage over the last few hours
- [ ] Verify Roborock alerts on the live Home dashboard
   - Home → Status now has water-tank warnings and vacuum/dock error messages (e.g. robot trapped). Confirm the entity IDs and visibility after deployment.
- [ ] Add warning when a device (e.g. frontdoor sensor has not communicated for > 3 days)
- [ ] Add bathroom temperature & humidity sensor in Home Assistant, currently not installed yet

Cleanup after the new `home-dashboard` dashboard works:
----------------------------------------------------

- [ ] Remove the old `dashboard-home` dashboard (keep its Vacuum view: move it to `home-dashboard` first).
- [ ] Remove the `ui-lovelace-minimalist` dashboard and the UI Lovelace Minimalist integration.
- [ ] Remove unused frontend resources, after checking the other dashboards (`bambu-dashboard`, `dashboard-power`, `dashboard-temperature`, `roborock-qrevo`, `lovelace`) don't use them: button-card, vertical-stack-in-card, hui-element, config-template-card, custom-ui, light-entity-card, my-cards, state-switch, mushroom. Keep card-mod and layout-card: `home-dashboard` uses them.
- [ ] Remove the dashboards now covered by `home-dashboard` tabs: `dashboard-power`, `dashboard-temperature`, `bambu-dashboard`, `roborock-qrevo`, `map`.
- [ ] After removing `bambu-dashboard`: button-card, config-template-card and timer-bar-card are likely unused too.
- [ ] Delete `input_boolean.washing_machine_running`: replaced by `input_select.washing_machine` (blueprint v0.3.0).
- [ ] Delete the `Toilet lights` group (`light.toilet_lights`) and `Toilet lights on` sensor in HA: the toilet light moved into `Bathroom lights`.
- [ ] Check for old blueprint copies in HA (imported from previous repo URLs), re-point their automations, delete the copies.


