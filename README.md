# Moon Watcher

Displays NASA’s south-up Moon image on a 480×480 HyperPixel Round. The display rotates 180° and checks for the nearest hourly frame every ten minutes. A bundled image appears when NASA is unavailable.

On a Raspberry Pi with the display configured, run from the repository root with uv.

```sh
uv sync
uv run python -m moon_watcher
```

Press Escape to exit. The app uses pigpiod for backlight control on GPIO 19. It continues displaying images when the daemon is unavailable.

For PM2, run `pm2 start ecosystem.config.js` after syncing. The configuration assumes Wayland on `wayland-0` for user ID 1000.
