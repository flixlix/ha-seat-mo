<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/seat_mo/brand/dark_logo.png">
  <img src="custom_components/seat_mo/brand/logo.png" alt="SEAT MÓ" height="96">
</picture>

# SEAT MÓ for Home Assistant

[![ko-fi support](https://img.shields.io/badge/support-me-ff5e5b?style=flat-square&logo=ko-fi)](https://ko-fi.com/flixlix)

Shows the battery, range, location and more of your SEAT MÓ eScooter, using your My SEAT MÓ account.

Unofficial. The API was worked out from the Android app, so SEAT can change or block it at any time. Not affiliated with SEAT. The SEAT MÓ name and logo belong to SEAT.

## Entities

- **Sensors:** battery, range, odometer, CO2 saved, last connection, status
- **Binary sensors:** charging, battery removed, in use
- **Device tracker:** location

Data refreshes every 5 minutes. This integration only reads data. It can't control the scooter.

## Install

You need [HACS](https://www.hacs.xyz/docs/use/) and Home Assistant 2026.1 or newer.

1. Add this repository to HACS:

   [![Open in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=flixlix&repository=ha-seat-mo&category=integration)

   Or open HACS, choose **Custom repositories** in the menu at the top right, and add `https://github.com/flixlix/ha-seat-mo` as an **Integration**.
2. Download **SEAT MÓ** and restart Home Assistant.
3. Get the [app file](#app-file) ready.
4. Add the integration, then enter your My SEAT MÓ email and password and upload the app file:

   [![Add integration](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=seat_mo)

   Or go to **Settings > Devices & services > Add integration** and pick **SEAT MÓ**.

<details>
<summary>Without HACS</summary>

Download `seat_mo.zip` from the [latest release](https://github.com/flixlix/ha-seat-mo/releases/latest), unpack it into `custom_components/seat_mo` in your Home Assistant config folder, restart, and continue with step 3.

</details>

The scooter must already be linked in the My SEAT MÓ app.

### App file

The login needs a token that is built into the My SEAT MÓ app and is the same in every copy. This repository doesn't include it. Home Assistant reads it from the app file you upload, keeps the token and deletes the file.

The easiest way is on an Android phone that has the My SEAT MÓ app:

1. Install [APK Extractor](https://play.google.com/store/apps/details?id=com.kolehoenicke.apkextractor) from Google Play. It is free, [open source](https://github.com/KoleHoenicke/apk-extractor) and has no ads.
2. Open it, search for **My SEAT MÓ** and tap it. Save the file to your **Downloads** folder.
3. Open Home Assistant on the same phone and add the SEAT MÓ integration.
4. Tap **Android app file**, pick the file from Downloads and submit.

The file is an APK or a ZIP. Upload it as it is, without unpacking it. Afterwards you can delete it and uninstall APK Extractor.

**Only have an iPhone?** The iPhone app can't be used for this. Borrow an Android phone and install My SEAT MÓ on it. You don't need to log in there. The file works for any account.

<details>
<summary>Other ways</summary>

**With a computer:** connect the phone with [adb](https://developer.android.com/tools/adb), then upload `base.apk`:

```
adb shell pm path seat.code.emobility.myseatmo
adb pull <path ending in base.apk>
```

**With another extractor app:** APK, APKS, APKM, XAPK and ZIP files work.

**By hand:** open the APK with [jadx](https://github.com/skylot/jadx) and look in `res/values/strings.xml` for `public_token_release`, or `anonymous_access_token_release` in older versions. Paste it as the app token.

</details>

## Errors

Error messages end with a code and details, for example `MO-12: sign-in, HTTP 403, SEAT code 2117`. They also appear in the Home Assistant log. The SEAT code comes from SEAT and helps when the reason is unknown.

| Code | Problem |
| --- | --- |
| MO-11 | Wrong email or password |
| MO-12 | Password expired |
| MO-13 | Account not confirmed |
| MO-14 | Too many login attempts |
| MO-15 | App token rejected |
| MO-16 | App version no longer accepted |
| MO-17 | Login rejected, unknown reason |
| MO-18 | Access refused right after logging in |
| MO-21 | No scooter linked |
| MO-31 | SEAT server not reachable |
| MO-32 | SEAT server too slow |
| MO-33 | SEAT server error |
| MO-34 | Unexpected answer from SEAT |
| MO-35 | Too many requests |
| MO-36 | Request refused |
| MO-41 | App file not readable |
| MO-42 | No token in the app file |
| MO-43 | Uploaded file gone |
| MO-44 | No app file or token given |

To report a problem, [open an issue](https://github.com/flixlix/ha-seat-mo/issues) with the full error message, what you were doing, and the diagnostics file from the integration page if it is set up. Never post your password or the app token.

## Good to know

- Home Assistant stores your password, like any other integration that logs in for you.
- **Download diagnostics** on the integration gives a copy of the scooter data and the last error, without VIN, plate or location.

## Support

If this integration is useful to you, you can support my work on Ko-fi:

[![Support me on Ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/flixlix)

## Development

Needs Python 3.14.

```
pip install -r requirements_test.txt
ruff check . && ruff format --check .
pytest
```

To publish a version, set it in `manifest.json` and publish a GitHub release with the same number, for example `v0.1.0`. The release workflow attaches `seat_mo.zip`, which HACS downloads.

## License

[MIT](LICENSE). This covers the code, not the SEAT MÓ name and logo.
