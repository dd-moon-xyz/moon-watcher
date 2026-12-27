# Moon Watcher

Displays NASA’s south-up Moon image on a 480×480 HyperPixel Round. The display rotates 180° and checks for the nearest hourly frame every ten minutes. A bundled image appears when NASA is unavailable.

On a Raspberry Pi with the display configured, run from the repository root with uv.

```sh
uv sync
uv run python -m moon_watcher
```

Press Escape to exit. The app uses pigpiod for backlight control on GPIO 19. It continues displaying images when the daemon is unavailable.

For PM2, run `pm2 start ecosystem.config.js` after syncing. The configuration assumes Wayland on `wayland-0` for user ID 1000.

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
