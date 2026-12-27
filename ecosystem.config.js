module.exports = {
    apps: [
        {
            name: "moon-watcher",
            script: "uv run --no-sync python -m moon_watcher",
            env: {
                XDG_RUNTIME_DIR: process.env.XDG_RUNTIME_DIR || `/run/user/${process.getuid()}`,
                WAYLAND_DISPLAY: process.env.WAYLAND_DISPLAY || "wayland-0",
                SDL_VIDEODRIVER: "wayland",
            },
            restart_delay: 5000,
            watch: false,
        },
    ],
}
