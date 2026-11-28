# Game Time Grinder

**For normal use, download one file: [GameTimeGrinder.exe from the latest Windows build](https://github.com/crysticatt/afk_discord_playtime_app/releases).**

No Python install, terminal, or setup script is needed. Download the EXE, double-click it, and the dashboard opens. Keep Discord Desktop running for Rich Presence.

## First-time Discord setup

You only need to upload the badge images once:

1. Download the \`discord_game_time_badges.zip\` asset pack shared with this project.
2. Open the [Discord Developer Portal](https://discord.com/developers/applications/1576363176843546745/rich-presence/assets).
3. Select the **Game Time Grinder** application and open **Rich Presence → Art Assets**.
4. Upload all 10 PNG images from the ZIP.
5. Keep the asset keys exactly as the lowercase filenames, without \`.png\`.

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

## Using the app

- The dashboard shows the current badge artwork and Discord connection status.
- Click any badge tile to preview and publish it immediately.
- **Rotate now** skips to the next artwork.
- **Pause / Resume** controls the five-minute rotation.
- Change the activity text, application ID, rotation interval, and GitHub button in Presence settings.
- Closing the dashboard hides it in the Windows system tray. Right-click the tray icon to reopen it, rotate, pause, reconnect, or quit.
- Settings and logs are stored in \`%APPDATA%\\GameTimeGrinder\\\`.

## Downloading updates

Every push to \`main\` automatically builds a new standalone Windows EXE and publishes it as a GitHub pre-release:

[Download Game Time Grinder for Windows](https://github.com/crysticatt/afk_discord_playtime_app/releases)

Download \`GameTimeGrinder.exe\` from the newest **Game Time Grinder — Windows Build** release. GitHub Actions also stores a 30-day build artifact under the workflow run.

## Developer instructions

For contributors who want to run from source:

\`\`\`powershell
py -3 -m pip install -r requirements.txt
py -3 app.py
\`\`\`

To build manually on Windows, run \`build_windows.bat\`. PyInstaller produces \`dist\\GameTimeGrinder.exe\`.

## Important note about Discord badges

This app rotates artwork in a custom Discord Rich Presence activity. It does **not** unlock official Discord Game Time badges, simulate game activity, or add real Game Time hours. Discord independently decides which games count toward its actual badge progression.

The badge art is mirrored from a community-maintained archive of Discord CDN assets. That archive is unofficial and not affiliated with Discord; Discord retains ownership of its branding and artwork.
