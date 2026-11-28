# Game Time Grinder

A small Windows system-tray companion that connects to Discord Rich Presence and rotates the **Game Time badge artwork** every five minutes.

> **Important:** this changes the artwork shown in your custom Discord activity. It does **not** unlock Discord badges or add real Game Time hours. Discord's Game Time progression is based on games Discord itself detects.

## What it does

- Lives in the Windows system tray (no main window).
- Connects to Discord Desktop using local Rich Presence.
- Cycles through all 10 Game Time badge images every 300 seconds.
- Keeps the same session timer while the artwork rotates.
- Retries automatically if Discord is not open or disconnects.
- Tray menu: open config, rotate now, pause/resume, reconnect, quit.
- Uses your Discord application ID: \`1576363176843546745\`.

## 1. Upload the badge art to Discord

1. Download the \`discord_game_time_badges.zip\` asset pack supplied with this project.
2. Open the [Discord Developer Portal](https://discord.com/developers/applications).
3. Select your **Game Time Grinder** application.
4. Open **Rich Presence → Art Assets**.
5. Upload the ten PNG files from the ZIP.
6. Make sure their asset keys are exactly the lowercase filenames (without \`.png\`):

| Asset key | Badge tier | Discord's listed milestone |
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

The app refers to these keys as \`large_image\`. If an image is missing or its key is different, that badge image will not appear in Rich Presence.

## 2. Run from source

Requirements: Windows 10/11 and Python 3.10 or newer. Keep the Discord desktop app running.

Double-click \`run_windows.bat\`, or run:

\`\`\`powershell
py -3 -m pip install -r requirements.txt
py -3 app.py
\`\`\`

The app icon appears in the system tray. Right-click it to open the menu.

## 3. Build a standalone EXE

Double-click \`build_windows.bat\`. When it finishes, the executable is:

\`\`\`
dist\GameTimeGrinder.exe
\`\`\`

The EXE does not include Discord; Discord Desktop must be installed and running for Rich Presence to connect.

## Settings

On first launch the app creates:

\`\`\`
%APPDATA%\\GameTimeGrinder\\config.json
\`\`\`

You can open it from the tray menu. Example:

\`\`\`json
{
  "application_id": "1576363176843546745",
  "rotation_seconds": 300,
  "details": "Grinding those hours 🎮",
  "show_github_button": true
}
\`\`\`

Save changes and restart the app for them to take effect. The rotation interval is clamped to 60–86,400 seconds.

## Notes

- The Rich Presence activity name comes from your Discord application's name in the Developer Portal. Name the application **Game Time Grinder**.
- Rich Presence needs the Discord desktop client, not the Discord website.
- A rotating custom presence is cosmetic. It does not simulate gameplay, bypass Discord's detection, or guarantee any Game Time badge progress.
- The badge images are mirrored from a community-maintained archive of Discord CDN assets. The archive is unofficial and not affiliated with Discord; Discord retains ownership of its branding and badge artwork.
