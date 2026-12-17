# Amrox HMI Panel — Local HTTP API

The local HTTP API this integration talks to, as developed and tested against a live
dehumidifier unit (`DH Rev5873`, AmroxController **1.1.5873**).
Base URL: `http://<panel-ip>/` or `http://amrox-hmi.local/`. Plain HTTP, no TLS.

> Confidence: the endpoints, methods, control codes and JSON field names below are
> **tested** against a live unit. The physical meaning of the raw `s0..s10` settings
> values is **not** labelled by the device and must be confirmed by changing values on a
> live unit and correlating.

## Authentication

- The UI is protected by a **web-server password** (`htpwd`).
- **Default password: `amrox123`** (also the default password of the device's setup access
  point). It is accepted until the owner changes it.
- **Login:** `POST /chkpass` with the password as the raw request body.
  - On success: responds `OK` **and sets header `Set-Cookie: sessionid=valid`**.
  - On failure: `Wrong password`. `GET /login` serves the login page.
- **The session cookie is a static value: `sessionid=valid`** — not random, not
  per-session, no expiry, identical on every unit. A request carrying that cookie is
  authorised; otherwise the device answers **`403 Forbidden`** (or `401 Unauthorized`).
  **This means any client can skip login by sending `Cookie: sessionid=valid`.** Treat the
  device as effectively unauthenticated on the LAN.
- For a well-behaved integration: `POST /chkpass` with the password, then send the
  returned cookie on subsequent requests.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | Live-data HTML page (also shows HMI + Dehumidifier version) |
| GET | `/d` | **Live display JSON** (poll this) — `ss` encodes Rh%/°C |
| GET | `/status` | **HTML fragment** (NOT JSON) — rich readout; only source of onboard sensors, cloud/RS485, MAC, RSSI |
| GET | `/gs` | **Settings JSON** (`s0..s11` + `F`/`H` modes); feeds the `/set` page |
| GET | `/set` | Settings HTML page |
| GET | `/scan` | Wi-Fi scan results JSON |
| GET | `/cs?...` | **Change setting / issue command** (see below) |
| GET | `/time` | Device time |
| GET | `/wifi` | Wi-Fi settings page |
| GET | `/upgrade` | Firmware upgrade page |
| POST | `/chkpass` | Login (body = password) → `OK` |
| POST | `/upload` | Upload **HMI** firmware `.bin` (reboots after) |
| POST | `/uploadDH` | Upload **dehumidifier** firmware `.bin` (then pushes over RS485) |

## Poll: `GET /d`  (JSON — the main-screen mirror)

Live example: `{"ss": "66% +08C", "led1":"L2","led2":"L0","led3":"L3","WS":4,"WA":0,"WT":4}`

- `ss` — the "sese" display string; **encodes live Rh% and temperature**:
  `"<rh>% <+tt>C"` → parse `(\d+)%\s*([+-]\d+)C`. (The `/status` onboard sensors are more
  precise; `ss` is rounded.)
- `led1..led3` — LED class codes: `L0` yellow, `L1` red, `L2` green, `L3` yellow, `L4` red,
  `L5` green, `L6` brown, `L7` blue, `L8` grey.
- `WS`/`WA`/`WT` — Wi-Fi state / AP clients / Wi-Fi-test status integers.
- (Older panel builds instead carried `XT`/`T` here during a DH firmware transfer.)

## Settings: `GET /gs`  (JSON — this is where `s0..s11` live)

Live example: `{"s0":2,"s1":0,"s2":0,"s3":0,"s4":0,"s5":50,"s6":0,"s7":0,"s8":0,"s9":3,"s10":0,"s11":"261217 21:34:49","F":0,"H":3 }`

- `s0..s10` — raw integer **settings/config** (setpoints, hysteresis, counters…).
  **The device does not label these**; map by changing values on a live unit.
- `s11` — a string field; on the live DH unit it holds the **device clock**
  `"YYMMDD HH:MM:SS"` (writable via `/cs?s11=`).
- `F` — fan mode, `H` — dehumidifier mode. `0`=AUTO seen; note `H`=3 observed live while the
  `/status` row shows "AUTO ON", so the raw enum carries an auto sub-state — treat the
  `/status` class (below) as the source of truth for on/off.

## Readout: `GET /status`  (HTML fragment, NOT JSON)

Returns a block of `<div class="setting"><label>NAME</label><div class="ro-box CLASS">VALUE</div></div>`
rows (the JS does `innerHTML = html`). Parse per row. Confirmed live set:

| label | value format | notes |
|---|---|---|
| `Rh %` | int | rounded |
| `T °C` | int | rounded (`&deg;` in markup) |
| `Dehumidifier` | text + class | class ∈ `status-auto-on`/`-auto-off`/`-blocked`/`-forced` |
| `Fan` | text + class | same class set |
| `ID (MAC)` | `AA:BB:…` | |
| `RSSI` | `■□□□ -77 dBm` | parse the trailing `-?\d+ dBm` |
| `Cloud connected` | `yes ✔️` / `no` | → bool |
| `RS485 connected` | `yes ✔️` / `no` | → bool |
| `Fw` | `DH Rev5873 Dec 11 2026` | dehumidifier fw string |
| `On board sensor N` | `7.9 °C, 65.9 %RH` | **only place with per-sensor temp+RH** (0..N) |

A ready parser for all of the above is `parse_status_html` in
[`custom_components/drybox/api.py`](../custom_components/drybox/api.py) (verified against a
live unit).

## Control: `GET /cs`

Single generic write endpoint, `GET /cs?g=<code>&v=<value>`:

| `g` | Values | Action |
|---|---|---|
| `F` | 0 / 1 / 2 | Fan mode: AUTO / OFF / ON |
| `H` | 0 / 1 / 2 | Dehumidifier mode: AUTO / OFF / ON |
| `B` | 1 | **Factory reset** |
| `B` | 2 | Filter change (reset filter counter) |
| `B` | 3 | Forget stored Wi-Fi SSID/password |
| `B` | 4 | (button; purpose unconfirmed) |
| `U` | -1 | Abort firmware transfer |
| `U` | -2 | (transfer control; unconfirmed) |

Other `/cs` forms:
- `GET /cs?s11=<urlencoded>` — set the `s11` string field.
- `GET /cs?pass=<pw>&ssid=<ssid>` — set Wi-Fi credentials and connect. Returns `OK`,
  `Timeout`, or an error string. (The panel logs these in cleartext — see security note.)

## Wi-Fi scan: `GET /scan`

```json
[ { "ssid": "MyNetwork", "rssi": -52 }, ... ]
```

## Firmware upload

- `POST /upload` — multipart/raw `.bin`, HMI firmware; panel reboots on success.
- `POST /uploadDH` — `.bin` stored in HMI, then streamed to the dehumidifier over RS485
  when its cable is connected. Poll `/d` for `T` (percent) and `XT` (status) during transfer.

## Minimal Home Assistant sketch

The directly useful, confirmed surface for an integration: poll `/d` (and `/status`) for
state, write `/cs?g=F|H&v=...` for control. Example REST + command_line outline:

```yaml
# configuration.yaml (illustrative; add auth handling for /chkpass session)
rest:
  - resource: "http://amrox-hmi.local/gs"
    scan_interval: 10
    sensor:
      - name: "Amrox Fan Mode"
        value_template: "{{ ['auto','off','on'][value_json.F] }}"
      - name: "Amrox Dehumidifier Mode"
        value_template: "{{ ['auto','off','on'][value_json.H] }}"
      # label s0..s10 once correlated on a live unit:
      - name: "Amrox Sensor 0"
        value_template: "{{ value_json.s0 }}"

command_line:
  - switch:
      name: "Amrox Dehumidifier"
      command_on:  "curl -s 'http://amrox-hmi.local/cs?g=H&v=2'"
      command_off: "curl -s 'http://amrox-hmi.local/cs?g=H&v=1'"
```

A proper integration should: establish a session via `POST /chkpass`, reuse the cookie,
poll `/status` + `/d`, and expose `F`/`H` as `select`/`fan`/`humidifier` entities.

## Security notes (carry into any integration)

- All device traffic is plain HTTP; credentials and control are unencrypted on the LAN.
- `GET /cs?pass=&ssid=` and the provisioning flow log the Wi-Fi password in cleartext,
  which is also streamed to the vendor over `ws://www.agax.se/ws/`.
- `/cs?g=B&v=1` is an unauthenticated-looking **factory reset** if session enforcement is
  weak; verify the panel actually requires the session cookie before exposing it in HA.
