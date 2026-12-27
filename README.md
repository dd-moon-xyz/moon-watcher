# Moon Watcher

Displays NASA’s south-up Moon image on a 480×480 HyperPixel Round. The display rotates 180° and switches to the nearest hourly frame at 30 minutes past each UTC hour.

Moon frames are displayed exclusively from `~/.cache/moon-watcher/frames/`. On startup and each hourly change, three background workers fill any gaps in the rolling 30-day window (720 hourly frames including the current hour), nearest first. A gray ASCII tqdm bar shows the number of cached frames in the terminal. Restarting resumes from verified files. Expired frames are removed automatically.

Offline playback works while the corresponding frames are cached. If the current frame is missing, the display keeps the previous image or shows the bundled connecting image on startup. The downloader retries incomplete fills after ten minutes. Coverage depends on NASA publishing the requested frames.

On a Raspberry Pi with the display configured, run from the repository root with uv.

```sh
uv sync --locked
uv run --locked python -m moon_watcher
```

Press Escape to exit. The app uses pigpiod for backlight control on GPIO 19. It continues displaying images when the daemon is unavailable and retries the backlight connection on the next refresh. On exit it attempts to restore the previous brightness.

For PM2, run `pm2 start ecosystem.config.js` after syncing. The configuration uses `XDG_RUNTIME_DIR` and `WAYLAND_DISPLAY` from the launching session, defaulting to the current user's runtime directory and `wayland-0`. PM2 waits five seconds before restarting if the graphical session is unavailable.

Display, network and GPIO defaults live in [config.py](src/moon_watcher/config.py). Run the offline tests with `uv run --locked python -m unittest discover -s tests`.

## Raspberry Pi setup and PM2 commands

Use `make stop` and `make restart` to control Moon Watcher. Run `make devcontainer-build` to build the development container.

### Add HyperPixel Driver

**Required OS Version**:
Use the archived version `raspios_arm64-2024-11-19` available from the [official Raspberry Pi image archive.](https://downloads.raspberrypi.com/raspios_arm64/images/)

Do not run `sudo apt upgrade` as it may break compatibility with the HyperPixel drivers on this OS version.

1. Append the following line to the end of the `/boot/firmware/config.txt` file:
    ```bash
    dtoverlay=vc4-kms-dpi-hyperpixel2r
    ```
2. Disable the I2C interface:
    ```bash
    sudo raspi-config nonint do_i2c 1
    ```
3. Reboot your system to apply changes:

    ```bash
    sudo reboot
    ```

### Install Node.js

1. Install NVM (Node Version Manager):

    ```bash
    curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash

    ```

2. Use NVM to install Node.js:

    ```bash
    nvm install v22.11.0

    ```

### PM2 Setup

1. Install PM2 globally:

    ```bash
    npm install pm2 -g

    ```

2. Add the PM2 startup script to ensure the application starts on boot:

    ```bash
    pm2 startup

    ```

### Run Moon Watcher

1. Install uv

    ```bash
    curl -LsSf https://astral.sh/uv/install.sh | sh

    ```

2. create uv python environment

    ```bash
    make uv-setup

    ```

3. Start the application using the following command:

    ```bash
    make start

    ```

### Manually Add a Wi-Fi Network (Optional)

1. Create a New Connection:

    ```bash
    nmcli connection add type wifi ifname wlan0 con-name [CONNECTION_NAME] ssid [SSID]

    ```

2. Set the Wi-Fi Security:

    ```bash
    nmcli connection modify [CONNECTION_NAME] wifi-sec.key-mgmt wpa-psk
    nmcli connection modify [CONNECTION_NAME] wifi-sec.psk [PASSWORD]

    ```

3. Enable Auto-Connect Ensure the connection is set to auto-connect:

    ```bash
    nmcli connection modify [CONNECTION_NAME] connection.autoconnect yes

    ```

4. Check network configuration:

    ```bash
    sudo cat /etc/NetworkManager/system-connections/[CONNECTION_NAME].nmconnection

    ```
