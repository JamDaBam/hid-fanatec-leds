# hid-fanatec-leds

Scripts that drive the rev lights of Fanatec wheels under Linux from the telemetry of games. Each game has its own folder with a standalone script.

## Games

| Game | Folder |
| --- | --- |
| Richard Burns Rally (NGP plugin, e.g. RallySimFans) | [rbr](rbr) |

## Requirements

- The [hid-fanatecff](https://github.com/gotzl/hid-fanatecff) driver, which exports the LEDs of the wheel in `/sys/class/leds`
- The wheelbase in PC mode
- Write access to the LEDs. The udev rules of the driver grant it to the `games` group, which you can join with `sudo usermod -aG games $USER`, followed by logging out and in again.
- Python 3.10 or newer, no additional packages
