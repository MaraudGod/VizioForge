# Forge Themes

Six starter presets designed for remote navigation and television viewing. Try them in Forge Studio or use a config directly:

```sh
python3 launcher.py --preview --config themes/violet.json
python3 launcher.py --tv YOUR_TV_IP --config themes/ember.json
```

| Preset | Character |
|---|---|
| [Matrix](matrix.json) | Falling green digital code |
| [Amber](amber.json) | Moving amber oscilloscope |
| [Ice](ice.json) | Drifting ice crystals |
| [Violet](violet.json) | Flowing violet aurora |
| [Ember](ember.json) | Rising fire sparks |
| [Mono](mono.json) | Geometric orbits in grayscale |

Every preset is JSON with a theme, title and optional ordered list of app slugs. VIZIO Home is automatically retained. Use Forge Studio to customize and export a new design. Keep the exported `*.local.json` file private if it contains names or personal website bookmarks.

## Contribute a preset

Submit a focused pull request with an original, generic config. Add a short descriptive entry here, test offline, and never include personal details, identifiers, screenshots from a private account, credentials, or third-party copyrighted artwork. New palette code must include matching CSS and canvas colors.

This is a bundled and contributor-curated gallery, not a hosted marketplace or an external download service.
