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

| Option | Default | Meaning |
| --- | --- | --- |
| `--game-dir` | | Folder of RBR, used to read the shift points |
| `--shift-rpm` | 7000 | Shift point if the car is unknown |
| `--start` | 0.7 | Fraction of the shift point at which the first LED turns on |
| `--ip` | 127.0.0.1 | Address to listen on |
| `--port` | 6776 | Port to listen on |
| `--test` | | Run through the LEDs and exit |
