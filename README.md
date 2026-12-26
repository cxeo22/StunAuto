# StunAuto

[Download StunAuto.exe for Windows x64](https://github.com/cxeo22/StunAuto/releases/latest/download/StunAuto.exe)

Save the EXE in a writable folder, open it and press Scan. If [Npcap](https://npcap.com/) is missing, the app downloads the official Windows installer directly from npcap.com, checks its SHA-256 digest and opens it. Review the publisher and license, approve the Windows prompt and finish setup. Scanning continues automatically after successful installation. If Windows requires a restart, reopen the app afterward. Python, Qt and the local maps are included. Only use this on networks you have permission to monitor.

The app selects a network interface using the Windows routing table. It displays the most frequent public endpoint in UDP STUN packets on the first packet and estimates a location after two matches and a unique lead. A server, VPN, relay or provider may be shown. IP locations are estimates and cannot locate a person. Captured addresses stay local. Broad IP ranges show the reported city as an area estimate without a pinpoint. Missing city records fall back to region or country. Range size does not measure location accuracy.

## Street maps

Zoom above 32× to browse online [OpenStreetMap](https://www.openstreetmap.org/copyright) streets and place names. The tile provider receives your connection IP and the area viewed. Street maps have no endpoint pin. Zoom out to return to offline maps. Availability and label coverage vary by area.

## Updates

The portable app checks GitHub Releases at startup. GitHub receives a normal HTTPS request including your connection IP. If you approve an update, the app downloads the EXE, verifies its length and GitHub SHA-256 digest, then uses Windows PowerShell to replace it and restart. This ends any active scan. Releases are not code-signed. If the update fails, use the download link above.

## Build on Windows

Use Python 3.14 x64 in a virtual environment.

    python -m pip install -r requirements.txt
    python prepare.py
    python -m unittest
    python -m PyInstaller StunAuto.spec

To publish, increment VERSION in updates.py and push to main. GitHub Actions tests and builds the EXE and publishes a new release. Existing versions are never overwritten.

## Data and dependencies

[IP geolocation by DB-IP](https://db-ip.com/) using [DB-IP City Lite](https://db-ip.com/db/download/ip-to-city-lite), December 2026, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The database is redistributed compressed. Map outlines, lakes, simplified regional borders and populated places are from [Natural Earth](https://www.naturalearthdata.com/), public domain. See notices for PyQt6, dpkt and maxminddb terms. Npcap is not bundled.
