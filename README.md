# Faber Cloud for Home Assistant

[Česky](README.cs.md)

Unofficial integration for Faber cooker hoods that work with the **Faber Cloud** mobile app. It controls the fan and the light through the same cloud as the app.

> This project is not affiliated with or endorsed by Faber S.p.A. or Franke. Product names belong to their owners. The cloud interface is undocumented and may change at any time. Use at your own risk.

## Install

You need Home Assistant 2025.3 or newer and [HACS](https://hacs.xyz/docs/use/).

**1. Add the repository to HACS and download it**

[![Open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=marekhaken&repository=ha-faber-cloud&category=integration)

Confirm adding the repository, then select **Download**.

If the button does not work: HACS → ⋮ → **Custom repositories** → `https://github.com/marekhaken/ha-faber-cloud`, type **Integration**.

**2. Restart Home Assistant**

**3. Add the integration**

[![Add the integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=faber_cloud)

Or: Settings → Devices & services → **Add integration** → **Faber Cloud**.

**4. Sign in** with the e-mail and password from the Faber Cloud app.

<details>
<summary>Install without HACS</summary>

Copy `custom_components/faber_cloud` to `/config/custom_components/` and restart Home Assistant. You will not be notified about updates.
</details>

### Updates

HACS shows new versions among the other Home Assistant updates. Install the update and restart Home Assistant. You stay signed in.

## What you get

| Entity | Function |
| --- | --- |
| Fan | on, off, speed, and the modes the hood reports (intensive, 24h, automatic, delayed switch-off) |
| Light | on and off; a brightness slider if the light has more than 3 levels |
| Light level | list of levels (for example Off, Medium, High) if the light has 2 or 3 |
| Light tint | list from cold to warm, if the hood supports it; available while the light is on |
| Filters | remaining hours of the grease and carbon filter, and buttons to reset them |
| Connection | whether the hood is online |

The state is read every 30 seconds, so changes made on the hood or in the app appear with a short delay. An internet connection is required.

## Supported hoods

| Hood | State |
| --- | --- |
| Faber Inka Lux Premium | tested |
| Other hoods in the Faber Cloud app | should work, not tested |
| Hoods and taps in the Franke app | not supported |

Speeds, modes and lights are set up from what each hood reports, not from a list of models. Air quality, temperature and humidity readings and up/down movement are not included.

If your model works, or does not, please [open an issue](https://github.com/marekhaken/ha-faber-cloud/issues) with its name and diagnostics.

## Sign-in and privacy

- The password is sent only to Faber's sign-in server and is not stored. Home Assistant keeps a sign-in token, which is also part of its backups.
- The sign-in is renewed twice a day. If Faber still ends it, Home Assistant asks you to sign in again; entities and automations stay.
- Faber has no Google sign-in. An account with a Gmail address still has its own Faber password. If you do not know it, reset it in the app or on the sign-in page.
- If Faber asks for an extra step, choose the **web browser** sign-in and follow the form. On a Mac, `python3 tools/faber_test.py --ha` (needs `aiohttp`) copies the required address for you.

## Troubleshooting

Settings → Devices & services → Faber Cloud → ⋮ → **Download diagnostics**. The integration's own data contains no tokens or device IDs.

`python3 tools/faber_test.py` reads the same data without Home Assistant. It sends no commands to the hood.

**Can it work without the cloud?** Not over the hood's Wi-Fi: on the tested hood, the local interface has no commands for the fan or light.

## License

[MIT](LICENSE)
