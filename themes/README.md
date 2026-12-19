# Forge Themes

Six starter presets designed for remote navigation and television viewing. Try them in Forge Studio or use a config directly:

```sh
python3 launcher.py --preview --config themes/violet.json
python3 launcher.py --tv YOUR_TV_IP --config themes/ember.json
```

| Preset | Character |
|---|---|
| [Matrix](matrix.json) | Terminal green and charcoal |
| [Amber](amber.json) | Warm retro terminal |
| [Ice](ice.json) | Cold circuitry blue |
| [Violet](violet.json) | Midnight ultraviolet |
| [Ember](ember.json) | Red-orange signal |
| [Mono](mono.json) | Precision grayscale |

Every preset is JSON with a theme, title, message and optional ordered list of app slugs. VIZIO Home is automatically retained. Use Forge Studio to customize and export a new design. Keep the exported `*.local.json` file private if it contains names or personal messages.

## Contribute a preset

Submit a focused pull request with an original, generic config. Add a short descriptive entry here, test offline, and never include personal details, identifiers, screenshots from a private account, credentials, or third-party copyrighted artwork. New palette code must include matching CSS and canvas colors.

This is a bundled and contributor-curated gallery, not a hosted marketplace or an external download service.
