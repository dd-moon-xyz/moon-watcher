module.exports = {
    apps: [
        {
            name: "moon-watcher",
            script: "uv run --no-sync python -m moon_watcher",
            env: {
                XDG_RUNTIME_DIR: "/run/user/1000",
                WAYLAND_DISPLAY: "wayland-0",
                SDL_VIDEODRIVER: "wayland",
            },
            watch: false,
        },
    ],
}
