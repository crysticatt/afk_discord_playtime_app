# Game Time Grinder

A Windows desktop dashboard and system-tray companion that connects to Discord Rich Presence and rotates your Game Time badge artwork.

> **Important:** this only changes the artwork shown in your custom Rich Presence activity. It does **not** unlock Discord badges or add real Game Time hours. Discord's Game Time progression is based on games Discord itself detects.

## Features

- A dark, modern dashboard with live Discord connection status.
- Runs in the background from the Windows system tray. Closing the window hides it; use the tray menu to reopen or quit.
- Cycles through all 10 Game Time badge artworks (default: every 5 minutes).
- Click any badge tile to preview and show it immediately.
- Pause/resume rotation, rotate now, and reconnect to Discord.
- Settings UI for the application ID, activity text, rotation interval, and optional GitHub button.
- Keeps the same activity timer when the artwork changes.
- Automatically retries when Discord Desktop is closed or disconnected.
- Saves settings in \`%APPDATA%\\GameTimeGrinder\\config.json\`.

## 1. Upload the badge art to Discord

1. Download the [badge artwork pack](https://github.com/crysticatt/afk_discord_playtime_app/releases) or the ZIP shared with this project.
2. Open the [Discord Developer Portal](https://discord.com/developers/applications).
3. Select your **Game Time Grinder** application.
4. Open **Rich Presence → Art Assets**.
5. Upload the ten PNG files.
6. Keep the asset keys exactly as the lowercase filenames (without \`.png\`):

| Asset key | Badge tier | Milestone |
|---|---|---:|
| \`casual\` | Casual | 1 hour |
| \`recreational\` | Recreational | 5 hours |
| \`dedicated\` | Dedicated | 20 hours |
| \`committed\` | Committed | 75 hours |
| \`serious\` | Serious | 150 hours |
| \`devoted\` | Devoted | 300 hours |
| \`seasoned\` | Seasoned | 500 hours |
| \`ironclad\` | Ironclad | 1,000 hours |
| \`unshakeable\` | Unshakeable | 2,000 hours |
| \`eternal\` | Eternal | 5,000+ hours |

The dashboard sword icons are local previews. Discord displays the uploaded art from your application's Rich Presence assets.

## 2. Run from source

Requirements: Windows 10/11, Python 3.10+, and the Discord desktop app.

Double-click \`run_windows.bat\`, or run:

\`\`\`powershell
py -3 -m pip install -r requirements.txt
py -3 app.py
\`\`\`

The dashboard opens. Closing it hides the window in the system tray instead of quitting.

## 3. Build a standalone EXE

Double-click \`build_windows.bat\`. When it finishes, the executable is:

\`\`\`
dist\GameTimeGrinder.exe
\`\`\`

Discord Desktop must still be installed and running for Rich Presence. The EXE is built locally on your Windows machine.

## Settings

Open **Presence settings** in the dashboard. The default values are:

- Application ID: \`1576363176843546745\`
- Rotation interval: \`5\` minutes
- Activity details: \`Grinding those hours 🎮\`
- GitHub profile button: enabled

The interval can be set from 1 minute to 24 hours. Settings are saved to your user profile.

## Troubleshooting

- **Waiting for Discord desktop:** open the Discord desktop app and keep it running. The web version does not provide the local RPC connection.
- **Artwork missing in Discord:** upload each image in Developer Portal → Rich Presence → Art Assets and check the asset key spelling.
- **No tray icon:** check the Windows hidden-icons overflow beside the taskbar clock.
- **Logs:** \`%APPDATA%\\GameTimeGrinder\\app.log\`.

## Notes

- Set your Discord application's name to **Game Time Grinder** in the Developer Portal.
- The activity timer is cosmetic session timing for Rich Presence; the app does not simulate or spoof game activity.
- Badge names/artwork are mirrored from a community-maintained archive of Discord CDN assets. The archive is unofficial and not affiliated with Discord.
