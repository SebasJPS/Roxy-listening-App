# Roxy Espresso

> Needs the Home Assistant integration [Roxy Espresso](https://github.com/SebasJPS/Roxy-listening-App), version 0.5.0 or later. It talks to the machine over Bluetooth; this plugin shows what it knows.

Your Roxy Espresso on a Tessera screen: the shot while it runs, and what to change for the next one.

- **While a shot runs** the tile shows what is in the cup, the time and the pressure as it goes. In grey behind it lies your last good shot with the same beans.
- **The rest of the day** it shows what the barista of the integration suggests ("Grind finer: 12 to 11"), over the pressure of the last shot.
- **While the machine heats** it shows how far it is.
- **A tap** opens the whole advice. Tap a long suggestion to read the rest in place of the curve. There you can also rate the shot on screen and free the machine for the Roxy app or take it back.

## Set up

1. Install the Roxy Espresso integration in Home Assistant and set up your machine.
2. Add this plugin to a screen in Tessera. The screen builds once.
3. In Layout, place the **Roxy Espresso** tile from the library's Plugins group.
4. In the inspector, choose **Fill from a device** and pick your Roxy. That fills in the display, the taste and the release switch.

To rate shots and free the machine, the screen must be allowed to perform Home Assistant actions.

## Good to know

- Your rating stays with the shot on screen even if another espresso is ready. If the screen switches to the next shot, the taste menu closes. Choose the same taste again to undo a rating.
- The plugin never changes anything on the machine. Temperature and yield you set in the Roxy app, the grind on your grinder.
- The advice comes in the language of Home Assistant, the other words in the language of the screen.
- Shots you make while the machine is free for the Roxy app do not show: Home Assistant does not see them.
- The curve moves about once a second.
- It uses no internet service.
