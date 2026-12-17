# Drybox — Home Assistant integration

Local, cloud-free Home Assistant integration for Amrox-based dehumidifier HMI panels
(firmware `AmroxController` / `AmroxHMIPanel`). It polls the device's on-LAN HTTP API and
exposes humidity, temperature, onboard sensors, connectivity, and fan/dehumidifier controls
— no vendor cloud, no `agax.se`.

> Developed and tested against a real device running
> `DH Rev5873`. Not affiliated with or endorsed by Amrox.

## Features

- **Sensors:** humidity (%), temperature (°C), per-onboard-sensor temp + humidity,
  Wi-Fi signal (dBm), device clock.
- **Binary sensors:** Cloud connected, RS485 connected, Filter change needed.
- **Controls:** Dehumidifier mode and Fan mode selects (Auto / Off / On).
- **Settings:** humidity setpoint, hysteresis, start delay and room volume (numbers);
  energy save, mould index compensation, night mode, radon mode and fan
  low-temperature cutoff (switches); filter change needed (binary sensor).
- **Button:** Reset filter, to press after replacing the filter.
- **Local polling** every 30 s over plain HTTP. Config flow (UI) — no YAML.
- One HA device, keyed by the unit's MAC.

## Installation (HACS)

1. HACS → ⋮ → **Custom repositories** → add `https://github.com/ptorsten/drybox-hass`,
   category **Integration**.
2. Install **Drybox Dehumidifier**, then restart Home Assistant.
3. **Settings → Devices & services → Add integration → Drybox**, enter the device IP.

### Manual installation

Copy `custom_components/drybox` into your HA `config/custom_components/` and restart.

## Configuration

| Field | Required | Notes |
|---|---|---|
| Host | yes | The device's LAN IP or hostname, e.g. `192.168.1.50`. |
| Web password | no | Only if a web password (`htpwd`) has been set on the unit. |

The integration finds the device at `http://<host>/` and reads `/d`, `/gs`, and `/status`.
Requires Home Assistant 2025.3 or newer. If the web password is changed later, Home
Assistant prompts for the new one (re-authentication).

## What maps to what

| HA entity | Source | Field |
|---|---|---|
| Humidity | `/d` `ss` (or `/status`) | `rh_pct` |
| Temperature | `/d` `ss` (or `/status`) | `temp_c` |
| Onboard sensor N temp/humidity | `/status` | `onboard_sensor_N_*` |
| Cloud / RS485 connected | `/status` | `cloud_connected`, `rs485_connected` |
| Wi-Fi signal | `/status` | `rssi_dbm` |
| Dehumidifier / Fan mode | `/status` (read) + `/cs?g=H\|F&v=` (write) | mode |

### Device settings

The `/gs` settings are read every poll and written with `/cs?<field>=<value>`:

| Field | HA entity | Range | Meaning |
|---|---|---|---|
| `s5` | Humidity setpoint (number) | 0–100 % | Target relative humidity (device accepts 0..127). |
| `s0` | Humidity hysteresis (number) | 0–3 % | Dehumidification starts above setpoint + hysteresis and stops below setpoint − hysteresis. |
| `s4` | Dehumidification start delay (number) | 0, 12, 24, 36, 48 h | Delay before dehumidification starts once humidity is above the setpoint. |
| `s9` | Room volume setting (number) | 1–5 | Volume setting used by the fan table. |
| `s1` | Energy save (switch) | 0/1 | Half heater power when humidity is close to the setpoint. |
| `s3` | Mould index compensation (switch) | 0/1 | Adjusts the humidity comparison value by temperature. |
| `s6` | Night mode (switch) | 0/1 | At night, run the fan according to the table. |
| `s7` | Radon mode (switch) | 0/1 | Fan always follows the table; the low-temperature cutoff is ignored. |
| `s8` | Fan low-temperature cutoff (switch) | 0/1 | Fan stops below 2 °C and runs 15 min every 4 hours. |
| `s10` | Filter change needed (binary sensor) | 0/1 | The filter needs replacing. |
| `s11` | Device clock (sensor) | `YYMMDD hh:mm:ss` | Device date and time. |
| `s2` | — | — | Not used by the device. |

## Protocol & security notes

The underlying device API is documented in
[`HTTP_API.md`](docs/HTTP_API.md). Important caveats for anyone running this on their LAN:

- All device traffic is **plain HTTP** (older firmware had no TLS at all).
- The web session cookie is a **static literal** (`sessionid=valid`) and the default web
  password is a well-known constant — treat the device as effectively unauthenticated on
  the network and keep it on a trusted VLAN.

## Disclaimer

This is an independent, community project for interoperating with hardware you own. Use at
your own risk. Writes (mode changes, and any future settings support) command real hardware.

## License

MIT — see [LICENSE](LICENSE).
