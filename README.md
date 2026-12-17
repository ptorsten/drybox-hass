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
- **Binary sensors:** Cloud connected, RS485 connected.
- **Controls:** Dehumidifier mode and Fan mode selects (Auto / Off / On).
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

The raw `s0..s10` settings from `/gs` are intentionally **not** exposed as entities yet —
their physical meaning is not labelled by the device. See `docs/` for mapping progress.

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
