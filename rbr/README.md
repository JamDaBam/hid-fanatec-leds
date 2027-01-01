# Richard Burns Rally

Drives the RPM LEDs from the UDP telemetry of the NGP physics plugin, which is part of RallySimFans. See the [main README](../README.md) for the general requirements.

## Setup

Activate the telemetry with `U` in the NGP plugin dialog, or in `RichardBurnsRally.ini`:

```ini
[NGP]
udpTelemetry=1
udpTelemetryEndpoints=127.0.0.1:6776
```

## Usage

Check that the LEDs work:

```shell
./rbr.py --test
```

Start the script before or while playing, and stop it with `Ctrl+C`:

```shell
./rbr.py --game-dir ".../Richard Burns Rally"
```

The shift points are read from the physics files of the current car, so the script needs the folder of the game. Without it, or if the car is unknown, all gears use the value of `--shift-rpm`.

### Start automatically with Lutris

Lutris can start the script together with the game and stop it afterwards:

1. Right-click the game, choose **Configure** and open the **System options** tab.
2. Show the advanced options.
3. Enter the command with absolute paths as **Pre-launch script**. The quotes are needed because the path contains spaces:

   ```
   /path/to/hid-fanatec-leds/rbr/rbr.py --game-dir "/path/to/Richard Burns Rally"
   ```

4. Leave **Wait for pre-launch script completion** off, otherwise the game never starts.

Turn on the wheel before starting the game, because the script exits if it finds no LEDs.

## Force feedback and USB load

The driver sends one USB report per LED file, so a blinking bar of nine LEDs alone takes 72 reports per second. Together with strong vibrations this was more than a CSL DD accepts: the kernel logged `output queue full` and the force feedback could lag.

On rims with a plain bar of nine LEDs the script therefore sets all LEDs with a single report through the hidraw device of the wheelbase, for which the driver also grants access to the `games` group. All other LEDs, and wheels where this fails, use the LED files.

## Options

| Option | Default | Meaning |
| --- | --- | --- |
| `--game-dir` | | Folder of RBR, used to read the shift points |
| `--shift-rpm` | 7000 | Shift point if the car is unknown |
| `--start` | 0.7 | Fraction of the shift point at which the first LED turns on |
| `--ip` | 127.0.0.1 | Address to listen on |
| `--port` | 6776 | Port to listen on |
| `--test` | | Run through the LEDs and exit |
