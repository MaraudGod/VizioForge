# Forge Knowledge Base

Start here if you are new to Vizio customization. Choose the path that matches your goal.

| What you want to do | Guide |
|---|---|
| Find your TV's network details and connect safely | [Getting started](GETTING_STARTED.md) |
| Preview and build an original interface | [Forge Studio](STUDIO.md) |
| Find or share theme presets | [Theme gallery](../themes/README.md) |
| Operate the TV from a computer | [Forge Remote](REMOTE.md) |
| Check whether a TV model works | [Compatibility and diagnostics](COMPATIBILITY.md) |
| Write your own integration | [Python SDK](SDK.md) |
| Understand PIN pairing and app launches | [Protocol and architecture](PROTOCOL.md) |
| Keep a public issue or theme free of personal data | [Security policy](../SECURITY.md) |
| Help improve the project | [Contributing](../CONTRIBUTING.md) |

## Suggested learning path

1. Run offline preview and edit the starter design in Forge Studio.
2. Inspect your own television using the read-only report.
3. Pair through its displayed PIN.
4. Launch the custom Home and verify the physical remote navigation.
5. Test one native app and one HDMI input, confirming the actual screen result.
6. Export a private design and document compatibility with the sanitized report.
7. If you want to develop a tool, read the SDK and protocol notes.

This is a safe, reversible application-hosting workflow, not firmware reverse engineering. Compatibility varies; do not use unverified firmware packages or modify a bootloader to make a web launcher work.

## Always-on and standalone research

- [Forge Core](CORE.md): durable local service, setup, privacy and boot behavior.
- [Standalone research](STANDALONE.md): evidence, inert inline probe and reproducible hardware tests.
