# Game Time Grinder

A small Windows tray app that rotates Game Time badge artwork in Discord Rich Presence.

## Download and run

Download the latest **Windows build** from [Releases](https://github.com/crysticatt/afk_discord_playtime_app/releases):

- \`GameTimeGrinder.exe\` — standalone, one-file Windows app. No Python installation or terminal needed.
- \`GameTimeGrinder-badge-art-1024x1024.zip\` — the real Game Time badge PNGs for Discord's Rich Presence art assets.

Double-click the EXE. The dashboard opens and the app connects to Discord Desktop. On startup, it checks GitHub Releases for a newer Windows build; if one is available, it asks whether to download and install it, then restarts. Updates are downloaded from this project's official GitHub release assets. Closing the window hides it in the system tray; right-click the tray icon to open, pause, rotate, reconnect, or quit.

## First-time Discord art setup

Discord Rich Presence only displays images uploaded to your own application. Upload the art pack once:

1. Download and extract \`GameTimeGrinder-badge-art-1024x1024.zip\`.
2. Open [your application's Rich Presence Art Assets](https://discord.com/developers/applications/1576363176843546745/rich-presence/assets).
3. Upload the ten PNG files.
4. Keep each filename (without \`.png\`) as its asset key, all lowercase: \`casual\`, \`recreational\`, \`dedicated\`, \`committed\`, \`serious\`, \`devoted\`, \`seasoned\`, \`ironclad\`, \`unshakeable\`, \`eternal\`.

The art pack contains square 1024×1024 PNGs. The app also downloads and caches the real badge art locally for its preview. It needs internet access the first time it fetches each image.

## Controls

- Pick any badge tile to publish it immediately.
- Set the rotation interval (1–1,440 minutes).
- Edit the activity details and Application ID.
- Pause, resume, skip, or reconnect from the dashboard or tray menu.
- Settings and downloaded artwork live in \`%APPDATA%\\GameTimeGrinder\\\.

## Important

This app changes the artwork and text of a custom Rich Presence activity. It does not unlock official Discord Game Time badges or generate actual Game Time. Discord independently tracks detected games; see [Discord's badge guide](https://support.discord.com/hc/en-us/articles/44369363856663-Discord-Profile-Badges-What-Each-Badge-Means).

## Artwork source

The PNGs are the real Game Time badge artwork mirrored by the community archive [dev-hoehle/discord-badges](https://github.com/dev-hoehle/discord-badges). The archive is unofficial; Discord retains ownership of its badge artwork.

## Build from source

For contributors only, on Windows with Python 3.10+:

\`\`\`powershell
py -3 -m pip install -r requirements.txt pyinstaller
py -3 -m PyInstaller --noconfirm --clean --onefile --windowed --name GameTimeGrinder --collect-all pystray --collect-all pypresence --collect-all PIL app.py
\`\`\`

Or run \`build_windows.bat\`.

Every push to \`main\` runs the Windows build workflow and publishes a prerelease with the EXE and art ZIP.
