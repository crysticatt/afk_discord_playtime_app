from __future__ import annotations

import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Any

import pystray
from PIL import Image, ImageDraw
from pypresence import Presence

APPLICATION_ID = "1576363176843546745"
PROJECT_URL = "https://github.com/crysticatt/afk_discord_playtime_app"

BADGES = [
    {"name": "Casual", "key": "casual", "milestone": "1 hour"},
    {"name": "Recreational", "key": "recreational", "milestone": "5 hours"},
    {"name": "Dedicated", "key": "dedicated", "milestone": "20 hours"},
    {"name": "Committed", "key": "committed", "milestone": "75 hours"},
    {"name": "Serious", "key": "serious", "milestone": "150 hours"},
    {"name": "Devoted", "key": "devoted", "milestone": "300 hours"},
    {"name": "Seasoned", "key": "seasoned", "milestone": "500 hours"},
    {"name": "Ironclad", "key": "ironclad", "milestone": "1,000 hours"},
    {"name": "Unshakeable", "key": "unshakeable", "milestone": "2,000 hours"},
    {"name": "Eternal", "key": "eternal", "milestone": "5,000+ hours"},
]

DEFAULT_CONFIG: dict[str, Any] = {
    "application_id": APPLICATION_ID,
    "rotation_seconds": 300,
    "details": "Grinding those hours 🎮",
    "show_github_button": True,
}


def get_config_directory() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("APPDATA", str(Path.home() / "AppData" / "Roaming")))
    else:
        base = Path.home() / ".config"
    return base / "GameTimeGrinder"


class GameTimeGrinder:
    def __init__(self) -> None:
        self.config_dir = get_config_directory()
        self.config_dir.mkdir(parents=True, exist_ok=True)
        self.config_path = self.config_dir / "config.json"
        self.log_path = self.config_dir / "app.log"

        logging.basicConfig(
            filename=self.log_path,
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(message)s",
            encoding="utf-8",
        )
        self.log = logging.getLogger("GameTimeGrinder")

        self.config = self._load_config()
        self.lock = threading.RLock()
        self.wake_event = threading.Event()
        self.stop_event = threading.Event()
        self.current_index = 0
        self.paused = False
        self.force_update = True
        self.reconnect_requested = False
        self.session_start_ms = int(time.time() * 1000)

        self.icon = pystray.Icon(
            "game-time-grinder",
            self._make_tray_image(),
            "Game Time Grinder — starting",
            self._make_menu(),
        )
        self.worker = threading.Thread(
            target=self._presence_worker,
            name="DiscordPresenceWorker",
            daemon=True,
        )

    def _load_config(self) -> dict[str, Any]:
        config = DEFAULT_CONFIG.copy()
        if self.config_path.exists():
            try:
                with self.config_path.open("r", encoding="utf-8") as file:
                    stored = json.load(file)
                if isinstance(stored, dict):
                    config.update(stored)
            except (OSError, json.JSONDecodeError) as exc:
                logging.warning("Could not read config; using defaults: %s", exc)

        app_id = str(config.get("application_id", APPLICATION_ID)).strip()
        if not app_id.isdigit():
            app_id = APPLICATION_ID
        config["application_id"] = app_id

        try:
            config["rotation_seconds"] = max(60, min(86400, int(config["rotation_seconds"])))
        except (TypeError, ValueError):
            config["rotation_seconds"] = 300

        config["details"] = str(config.get("details", DEFAULT_CONFIG["details"]))[:128]
        config["show_github_button"] = bool(config.get("show_github_button", True))

        try:
            with self.config_path.open("w", encoding="utf-8") as file:
                json.dump(config, file, indent=2, ensure_ascii=False)
                file.write("\n")
        except OSError as exc:
            logging.error("Could not write config file: %s", exc)

        return config

    @staticmethod
    def _make_tray_image() -> Image.Image:
        image = Image.new("RGBA", (64, 64), (18, 20, 33, 255))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((2, 2, 61, 61), radius=14, fill=(27, 31, 51), outline=(73, 93, 160), width=3)
        # A simple pixel-like sword emblem.
        draw.polygon([(36, 9), (47, 20), (28, 39), (22, 33)], fill=(151, 113, 255))
        draw.polygon([(36, 9), (47, 20), (41, 26), (30, 15)], fill=(215, 198, 255))
        draw.polygon([(20, 31), (33, 44), (27, 50), (14, 37)], fill=(67, 215, 190))
        draw.polygon([(13, 36), (23, 46), (18, 51), (8, 41)], fill=(241, 205, 95))
        return image

    def _make_menu(self) -> pystray.Menu:
        return pystray.Menu(
            pystray.MenuItem("Open config file", self._open_config),
            pystray.MenuItem("Rotate badge now", self._rotate_now),
            pystray.MenuItem(
                lambda item: "Resume rotation" if self.paused else "Pause rotation",
                self._toggle_pause,
            ),
            pystray.MenuItem("Reconnect to Discord", self._reconnect),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", self._quit),
        )

    def _set_title(self, title: str) -> None:
        try:
            self.icon.title = title
        except Exception:
            self.log.debug("Could not update tray tooltip", exc_info=True)

    def _open_config(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        try:
            if os.name == "nt":
                os.startfile(str(self.config_path))  # type: ignore[attr-defined]
            else:
                import subprocess
                subprocess.Popen(["xdg-open", str(self.config_path)])
        except Exception as exc:
            self.log.error("Could not open config: %s", exc)

    def _rotate_now(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        with self.lock:
            self.current_index = (self.current_index + 1) % len(BADGES)
            self.force_update = True
        self.wake_event.set()

    def _toggle_pause(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        with self.lock:
            self.paused = not self.paused
            self.force_update = True
            paused = self.paused
        self._set_title("Game Time Grinder — rotation paused" if paused else "Game Time Grinder — rotating")
        self.wake_event.set()

    def _reconnect(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        with self.lock:
            self.reconnect_requested = True
        self.wake_event.set()

    def _quit(self, _icon: pystray.Icon, _item: pystray.MenuItem) -> None:
        self.stop_event.set()
        self.wake_event.set()
        self.icon.stop()

    def _build_presence(self, index: int, paused: bool, config: dict[str, Any]) -> dict[str, Any]:
        badge = BADGES[index]
        state_prefix = "Badge art paused" if paused else "Rotating badge art"
        payload: dict[str, Any] = {
            "details": config["details"],
            "state": f"{state_prefix} • {badge['name']} ({badge['milestone']})",
            "large_image": badge["key"],
            "large_text": f"{badge['name']} badge art · {badge['milestone']}",
            "start": self.session_start_ms,
        }
        if config.get("show_github_button"):
            payload["buttons"] = [{"label": "View project", "url": PROJECT_URL}]
        return payload

    @staticmethod
    def _close_rpc(rpc: Presence | None) -> None:
        if rpc is None:
            return
        try:
            rpc.clear()
        except Exception:
            pass
        try:
            rpc.close()
        except Exception:
            pass

    def _presence_worker(self) -> None:
        rpc: Presence | None = None
        interval = int(self.config["rotation_seconds"])
        next_rotation = time.monotonic() + interval

        while not self.stop_event.is_set():
            with self.lock:
                reconnect = self.reconnect_requested
                self.reconnect_requested = False
                should_update = self.force_update
                self.force_update = False
                index = self.current_index
                paused = self.paused
                config = self.config.copy()

            if reconnect and rpc is not None:
                self._close_rpc(rpc)
                rpc = None

            if rpc is None:
                try:
                    rpc = Presence(config["application_id"])
                    rpc.connect()
                    self.log.info("Connected to Discord Rich Presence.")
                    self._set_title("Game Time Grinder — connected to Discord")
                    should_update = True
                    interval = int(config["rotation_seconds"])
                    next_rotation = time.monotonic() + interval
                except Exception as exc:
                    self.log.info("Discord not available yet; retrying: %s", exc)
                    self._set_title("Game Time Grinder — waiting for Discord")
                    self.stop_event.wait(10)
                    continue

            now = time.monotonic()
            if not paused and now >= next_rotation:
                with self.lock:
                    self.current_index = (self.current_index + 1) % len(BADGES)
                    index = self.current_index
                should_update = True
                next_rotation = now + interval

            if should_update:
                try:
                    rpc.update(**self._build_presence(index, paused, config))
                    badge = BADGES[index]
                    self.log.info("Presence updated to %s.", badge["name"])
                    self._set_title(
                        f"Game Time Grinder — {badge['name']}"
                        + (" (paused)" if paused else "")
                    )
                except Exception as exc:
                    self.log.warning("Presence update failed; reconnecting: %s", exc)
                    self._close_rpc(rpc)
                    rpc = None
                    self.stop_event.wait(3)
                    continue

            self.wake_event.wait(1)
            self.wake_event.clear()

        self._close_rpc(rpc)
        self.log.info("Game Time Grinder stopped.")

    def run(self) -> None:
        self.worker.start()
        try:
            self.icon.run()
        finally:
            self.stop_event.set()
            self.wake_event.set()
            self.worker.join(timeout=3)


def main() -> None:
    GameTimeGrinder().run()


if __name__ == "__main__":
    main()
