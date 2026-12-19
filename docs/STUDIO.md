# Forge Studio

Forge Studio is a visual editor for the TV launcher. It is served only to the computer hosting VizioForge, using the same randomized local session URL. It needs no account or external service.

## Start

Run `python3 launcher.py --preview` to try Studio without hardware, or run `python3 launcher.py --tv YOUR_TV_IP` to work on your own compatible television. Open the **Forge Studio** URL printed in Terminal.

## Design controls

- **Identity:** change the large home-screen title and the message tile.
- **Theme gallery:** choose one of six original neon/terminal-inspired palettes.
- **App lineup:** check or uncheck app shortcuts and move them earlier or later. The stock VIZIO Home shortcut is always kept.
- **Apply to preview:** validate and store the design for the current session; the preview is the actual launcher rendered in a frame, with simulated actions.
- **Launch on TV:** apply the design and explicitly send the local launcher URL to the paired TV. In preview mode this button only simulates the launch.
- **Export design:** download JSON containing only your title, message, theme and app slugs. This does not include IPs, pairing identity or credentials.
- **Import JSON:** choose a previously saved design and apply it when ready.
- **Reset changes:** restore the most recently applied session design.

The interactive launcher does not write your design to disk automatically. With [Forge Core](CORE.md), applied designs are saved to the private Core profile and restored on restart. For the interactive launcher, save a local export if you want to reuse it with `--config`. Do not publish personal names, messages or screenshots in theme contributions.

## Preview safety

Studio's preview route uses a simulation-only action endpoint; remote keys, apps and HDMI actions in that preview never operate the actual TV. Forge Remote on the separate Remote tab sends real requests in a live TV session. The session indicator identifies whether you are previewing or connected.

If an update looks good, explicitly launch it. The original VIZIO Home and native streaming apps remain available.
