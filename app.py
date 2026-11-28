from __future__ import annotations

import json
import logging
import os
import queue
import threading
import time
from pathlib import Path
from typing import Any

import customtkinter as ctk
import pystray
from PIL import Image, ImageDraw
from pypresence import Presence

APPLICATION_ID = "1576363176843546745"
PROJECT_URL = "https://github.com/crysticatt/afk_discord_playtime_app"
DEVELOPER_PORTAL_URL = f"https://discord.com/developers/applications/{APPLICATION_ID}/rich-presence/assets"

PALETTE = {
    "background": "#0B1020",
    "sidebar": "#0D1428",
    "card": "#131D34",
    "card_alt": "#192642",
    "card_hover": "#223453",
    "border": "#293A5B",
    "text": "#F4F6FF",
    "muted": "#9BAAC8",
    "purple": "#A78BFA",
    "purple_dark": "#6D52C7",
    "green": "#55D6A5",
    "orange": "#F5B96B",
    "red": "#F17F91",
}

BADGES = [
    {"name": "Casual", "key": "casual", "milestone": "1 hour", "color": "#C8EDFF"},
    {"name": "Recreational", "key": "recreational", "milestone": "5 hours", "color": "#B3EC88"},
    {"name": "Dedicated", "key": "dedicated", "milestone": "20 hours", "color": "#95FF93"},
    {"name": "Committed", "key": "committed", "milestone": "75 hours", "color": "#49FFEC"},
    {"name": "Serious", "key": "serious", "milestone": "150 hours", "color": "#87FFFF"},
    {"name": "Devoted", "key": "devoted", "milestone": "300 hours", "color": "#7FDBFF"},
    {"name": "Seasoned", "key": "seasoned", "milestone": "500 hours", "color": "#E1CDFF"},
    {"name": "Ironclad", "key": "ironclad", "milestone": "1,000 hours", "color": "#FF73EA"},
    {"name": "Unshakeable", "key": "unshakeable", "milestone": "2,000 hours", "color": "#FF66D1"},
    {"name": "Eternal", "key": "eternal", "milestone": "5,000+ hours", "color": "#FFBB54"},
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


def make_badge_art(index: int, size: int = 192) -> Image.Image:
    """Create a crisp, locally-rendered sword emblem for the dashboard preview."""
    badge = BADGES[index]
    scale = 3
    canvas_size = size * scale
    image = Image.new("RGBA", (canvas_size, canvas_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(image)
    accent = badge["color"]

    pad = int(canvas_size * 0.035)
    draw.ellipse(
        (pad, pad, canvas_size - pad, canvas_size - pad),
        fill=(25, 35, 61, 255),
        outline=tuple(bytes.fromhex(accent.lstrip("#"))) + (255,),
        width=max(3, int(canvas_size * 0.035)),
    )
    draw.ellipse(
        (int(canvas_size * 0.13), int(canvas_size * 0.13),
         int(canvas_size * 0.87), int(canvas_size * 0.87)),
        outline=(255, 255, 255, 24),
        width=max(2, int(canvas_size * 0.012)),
    )

    # Sword blade: point toward the upper-right corner.
    blade = [
        (int(canvas_size * 0.67), int(canvas_size * 0.22)),
        (int(canvas_size * 0.80), int(canvas_size * 0.16)),
        (int(canvas_size * 0.74), int(canvas_size * 0.31)),
        (int(canvas_size * 0.43), int(canvas_size * 0.67)),
        (int(canvas_size * 0.34), int(canvas_size * 0.58)),
    ]
    draw.polygon(blade, fill=accent)
    draw.polygon(
        [
            (int(canvas_size * 0.75), int(canvas_size * 0.19)),
            (int(canvas_size * 0.80), int(canvas_size * 0.16)),
            (int(canvas_size * 0.74), int(canvas_size * 0.31)),
            (int(canvas_size * 0.43), int(canvas_size * 0.67)),
            (int(canvas_size * 0.40), int(canvas_size * 0.63)),
        ],
        fill=(255, 255, 255, 185),
    )
    # Guard, grip and pommel.
    draw.polygon(
        [
            (int(canvas_size * 0.30), int(canvas_size * 0.53)),
            (int(canvas_size * 0.49), int(canvas_size * 0.72)),
            (int(canvas_size * 0.43), int(canvas_size * 0.79)),
            (int(canvas_size * 0.24), int(canvas_size * 0.60)),
        ],
        fill="#E7D7A2",
    )
    draw.polygon(
        [
            (int(canvas_size * 0.27), int(canvas_size * 0.64)),
            (int(canvas_size * 0.36), int(canvas_size * 0.73)),
            (int(canvas_size * 0.27), int(canvas_size * 0.83)),
            (int(canvas_size * 0.18), int(canvas_size * 0.74)),
        ],
        fill="#9A78E8",
    )
    draw.ellipse(
        (int(canvas_size * 0.16), int(canvas_size * 0.72),
         int(canvas_size * 0.27), int(canvas_size * 0.83)),
        fill="#F3D58A",
    )
    return image.resize((size, size), Image.Resampling.LANCZOS)


class GameTimeGrinder:
    """Discord Rich Presence service, Windows tray icon and CustomTkinter dashboard."""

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

        self.lock = threading.RLock()
        self.events: queue.Queue[tuple[str, Any]] = queue.Queue()
        self.wake_event = threading.Event()
        self.stop_event = threading.Event()

        self.config = self._load_config()
        self.current_index = 0
        self.paused = False
        self.force_update = True
        self.reconnect_requested = False
        self.rotation_deadline = time.monotonic() + int(self.config["rotation_seconds"])
        self.pause_remaining: float | None = None
        # pypresence 4.6.x takes epoch milliseconds for start/end.
        self.session_start_ms = int(time.time() * 1000)
        self.connection_status = "Starting up"

        self._preview_images: dict[int, ctk.CTkImage] = {}
        self._tile_images: dict[int, ctk.CTkImage] = {}
        self._badge_buttons: list[ctk.CTkButton] = []

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("dark-blue")

        self.root = ctk.CTk()
        self.root.title("Game Time Grinder")
        self.root.geometry("1080x790")
        self.root.minsize(900, 700)
        self.root.configure(fg_color=PALETTE["background"])
        self.root.protocol("WM_DELETE_WINDOW", self._hide_window)

        self._build_window()
        self.tray = pystray.Icon(
            "game-time-grinder",
            self._make_tray_image(),
            "Game Time Grinder — starting",
            self._make_tray_menu(),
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
        config["application_id"] = app_id if app_id.isdigit() else APPLICATION_ID
        try:
            config["rotation_seconds"] = max(60, min(86400, int(config["rotation_seconds"])))
        except (TypeError, ValueError):
            config["rotation_seconds"] = 300
        config["details"] = str(config.get("details", DEFAULT_CONFIG["details"])).strip()[:128]
        if not config["details"]:
            config["details"] = DEFAULT_CONFIG["details"]
        config["show_github_button"] = bool(config.get("show_github_button", True))
        self._write_config(config)
        return config

    def _write_config(self, config: dict[str, Any]) -> None:
        temporary = self.config_path.with_suffix(".tmp")
        try:
            with temporary.open("w", encoding="utf-8") as file:
                json.dump(config, file, indent=2, ensure_ascii=False)
                file.write("\n")
            temporary.replace(self.config_path)
        except OSError:
            self.log.exception("Could not save configuration")

    @staticmethod
    def _make_tray_image() -> Image.Image:
        image = Image.new("RGBA", (64, 64), (18, 20, 33, 255))
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((2, 2, 61, 61), radius=14, fill=(27, 31, 51), outline=(128, 105, 232), width=3)
        draw.polygon([(37, 8), (51, 20), (28, 43), (21, 36)], fill=(167, 139, 250))
        draw.polygon([(37, 8), (51, 20), (43, 28), (31, 15)], fill=(236, 225, 255))
        draw.polygon([(19, 34), (32, 47), (26, 53), (13, 40)], fill=(75, 220, 190))
        return image

    def _make_tray_menu(self) -> pystray.Menu:
        return pystray.Menu(
            pystray.MenuItem("Open dashboard", lambda _icon, _item: self.events.put(("show", None)), default=True),
            pystray.MenuItem("Rotate badge now", lambda _icon, _item: self.events.put(("rotate", None))),
            pystray.MenuItem("Pause / resume rotation", lambda _icon, _item: self.events.put(("pause", None))),
            pystray.MenuItem("Reconnect to Discord", lambda _icon, _item: self.events.put(("reconnect", None))),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit Game Time Grinder", lambda _icon, _item: self.events.put(("quit", None))),
        )

    def _card(self, parent: Any, **kwargs: Any) -> ctk.CTkFrame:
        return ctk.CTkFrame(
            parent,
            fg_color=kwargs.pop("fg_color", PALETTE["card"]),
            corner_radius=kwargs.pop("corner_radius", 18),
            border_width=kwargs.pop("border_width", 1),
            border_color=kwargs.pop("border_color", PALETTE["border"]),
            **kwargs,
        )

    def _build_window(self) -> None:
        shell = ctk.CTkFrame(self.root, fg_color="transparent")
        shell.pack(fill="both", expand=True, padx=18, pady=18)

        sidebar = ctk.CTkFrame(
            shell, width=205, corner_radius=20,
            fg_color=PALETTE["sidebar"], border_width=1, border_color=PALETTE["border"],
        )
        sidebar.pack(side="left", fill="y", padx=(0, 16))
        sidebar.pack_propagate(False)

        logo = ctk.CTkFrame(sidebar, fg_color=PALETTE["card_alt"], corner_radius=16, height=74)
        logo.pack(fill="x", padx=14, pady=(16, 18))
        logo.pack_propagate(False)
        ctk.CTkLabel(logo, text="⚔", font=ctk.CTkFont(size=30), text_color=PALETTE["purple"]).pack(side="left", padx=(14, 9))
        brand = ctk.CTkFrame(logo, fg_color="transparent")
        brand.pack(side="left", fill="y", pady=13)
        ctk.CTkLabel(brand, text="GAME TIME", font=ctk.CTkFont(size=12, weight="bold"), text_color=PALETTE["text"]).pack(anchor="w")
        ctk.CTkLabel(brand, text="GRINDER", font=ctk.CTkFont(size=12, weight="bold"), text_color=PALETTE["purple"]).pack(anchor="w")

        ctk.CTkLabel(sidebar, text="WORKSPACE", text_color=PALETTE["muted"], font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w", padx=20, pady=(3, 9))
        self._sidebar_button(sidebar, "◈   Overview", command=lambda: self._scroll_to(0.0), active=True)
        self._sidebar_button(sidebar, "⚔   Badge rotation", command=lambda: self._scroll_to(0.34))
        self._sidebar_button(sidebar, "⚙   Settings", command=lambda: self._scroll_to(0.68))
        spacer = ctk.CTkFrame(sidebar, fg_color="transparent")
        spacer.pack(fill="both", expand=True)
        mini_status = self._card(sidebar, fg_color=PALETTE["card"], corner_radius=14)
        mini_status.pack(fill="x", padx=13, pady=(10, 14))
        ctk.CTkLabel(mini_status, text="DISCORD STATUS", text_color=PALETTE["muted"], font=ctk.CTkFont(size=9, weight="bold")).pack(anchor="w", padx=12, pady=(10, 2))
        self.sidebar_status = ctk.CTkLabel(mini_status, text="◌  Connecting", text_color=PALETTE["orange"], font=ctk.CTkFont(size=12, weight="bold"))
        self.sidebar_status.pack(anchor="w", padx=12, pady=(0, 10))

        main = ctk.CTkFrame(shell, fg_color="transparent")
        main.pack(side="left", fill="both", expand=True)

        header = ctk.CTkFrame(main, fg_color="transparent")
        header.pack(fill="x", pady=(2, 15))
        heading = ctk.CTkFrame(header, fg_color="transparent")
        heading.pack(side="left", fill="y")
        ctk.CTkLabel(heading, text="Your grind, in rotation.", text_color=PALETTE["text"], font=ctk.CTkFont(size=26, weight="bold")).pack(anchor="w")
        ctk.CTkLabel(heading, text="A little flex for your Discord profile.", text_color=PALETTE["muted"], font=ctk.CTkFont(size=12)).pack(anchor="w", pady=(3, 0))
        self.header_status = ctk.CTkLabel(
            header, text="●  Starting up", text_color=PALETTE["orange"],
            fg_color="#2B2630", corner_radius=20, padx=14, pady=8,
            font=ctk.CTkFont(size=11, weight="bold"),
        )
        self.header_status.pack(side="right", pady=(7, 0))

        scroll = ctk.CTkScrollableFrame(main, fg_color="transparent", corner_radius=0)
        self.scroll = scroll
        scroll.pack(fill="both", expand=True)
        for column in (0, 1):
            scroll.grid_columnconfigure(column, weight=1, uniform="hero")

        hero_left = self._card(scroll)
        hero_left.grid(row=0, column=0, sticky="nsew", padx=(0, 9), pady=(0, 14))
        ctk.CTkLabel(hero_left, text="NOW SHOWING", text_color=PALETTE["muted"], font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w", padx=19, pady=(17, 2))
        self.preview_art_label = ctk.CTkLabel(hero_left, text="")
        self.preview_art_label.pack(pady=(2, 0))
        self.current_badge_label = ctk.CTkLabel(hero_left, text="Casual", text_color=PALETTE["text"], font=ctk.CTkFont(size=22, weight="bold"))
        self.current_badge_label.pack()
        self.current_milestone_label = ctk.CTkLabel(hero_left, text="1 hour milestone", text_color=PALETTE["muted"], font=ctk.CTkFont(size=12))
        self.current_milestone_label.pack(pady=(2, 8))
        self.current_asset_label = ctk.CTkLabel(
            hero_left, text="ASSET KEY  ·  casual", text_color=PALETTE["purple"],
            fg_color=PALETTE["card_alt"], corner_radius=9, padx=11, pady=5,
            font=ctk.CTkFont(size=10, weight="bold"),
        )
        self.current_asset_label.pack(pady=(0, 17))

        hero_right = self._card(scroll)
        hero_right.grid(row=0, column=1, sticky="nsew", padx=(9, 0), pady=(0, 14))
        ctk.CTkLabel(hero_right, text="ROTATION CONTROL", text_color=PALETTE["muted"], font=ctk.CTkFont(size=10, weight="bold")).pack(anchor="w", padx=19, pady=(17, 11))
        self.countdown_label = ctk.CTkLabel(hero_right, text="05:00", text_color=PALETTE["text"], font=ctk.CTkFont(size=38, weight="bold"))
        self.countdown_label.pack(anchor="w", padx=19)
        ctk.CTkLabel(hero_right, text="until the next badge artwork", text_color=PALETTE["muted"], font=ctk.CTkFont(size=11)).pack(anchor="w", padx=20, pady=(0, 12))
        self.rotation_progress = ctk.CTkProgressBar(hero_right, height=9, corner_radius=8, progress_color=PALETTE["purple"], fg_color=PALETTE["card_alt"])
        self.rotation_progress.pack(fill="x", padx=20, pady=(0, 17))
        self.rotation_progress.set(0)
        controls = ctk.CTkFrame(hero_right, fg_color="transparent")
        controls.pack(fill="x", padx=16)
        controls.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkButton(
            controls, text="↻  Rotate now", height=38, corner_radius=11,
            fg_color=PALETTE["purple_dark"], hover_color="#8066DD",
            font=ctk.CTkFont(size=12, weight="bold"), command=self.rotate_now,
        ).grid(row=0, column=0, padx=3, sticky="ew")
        self.pause_button = ctk.CTkButton(
            controls, text="Ⅱ  Pause", height=38, corner_radius=11,
            fg_color=PALETTE["card_alt"], hover_color=PALETTE["card_hover"],
            text_color=PALETTE["text"], font=ctk.CTkFont(size=12, weight="bold"),
            command=self.toggle_pause,
        )
        self.pause_button.grid(row=0, column=1, padx=3, sticky="ew")
        ctk.CTkButton(
            hero_right, text="Reconnect to Discord", height=32, corner_radius=10,
            fg_color="transparent", hover_color=PALETTE["card_alt"], text_color=PALETTE["muted"],
            font=ctk.CTkFont(size=11), command=self.request_reconnect,
        ).pack(anchor="w", padx=19, pady=(12, 15))

        gallery_card = self._card(scroll)
        gallery_card.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(0, 14))
        gallery_header = ctk.CTkFrame(gallery_card, fg_color="transparent")
        gallery_header.pack(fill="x", padx=19, pady=(16, 11))
        ctk.CTkLabel(gallery_header, text="The badge collection", text_color=PALETTE["text"], font=ctk.CTkFont(size=17, weight="bold")).pack(side="left")
        ctk.CTkLabel(gallery_header, text="10 ARTWORKS  ·  TAP TO PREVIEW", text_color=PALETTE["muted"], font=ctk.CTkFont(size=9, weight="bold")).pack(side="right", pady=(5, 0))

        grid = ctk.CTkFrame(gallery_card, fg_color="transparent")
        grid.pack(fill="x", padx=15, pady=(0, 15))
        for col in range(5):
            grid.grid_columnconfigure(col, weight=1, uniform="badges")
        for index, badge in enumerate(BADGES):
            row, col = divmod(index, 5)
            tile_image = ctk.CTkImage(
                light_image=make_badge_art(index, 96),
                dark_image=make_badge_art(index, 96),
                size=(48, 48),
            )
            self._tile_images[index] = tile_image
            button = ctk.CTkButton(
                grid,
                text=f"{badge['name']}\n{badge['milestone']}",
                image=tile_image,
                compound="top",
                height=106,
                corner_radius=13,
                fg_color=PALETTE["card_alt"],
                hover_color=PALETTE["card_hover"],
                border_width=1,
                border_color=PALETTE["border"],
                text_color=PALETTE["text"],
                font=ctk.CTkFont(size=11, weight="bold"),
                command=lambda selected=index: self.select_badge(selected),
            )
            button.grid(row=row, column=col, padx=4, pady=4, sticky="nsew")
            self._badge_buttons.append(button)

        settings_card = self._card(scroll)
        settings_card.grid(row=2, column=0, columnspan=2, sticky="nsew", pady=(0, 14))
        ctk.CTkLabel(settings_card, text="Presence settings", text_color=PALETTE["text"], font=ctk.CTkFont(size=17, weight="bold")).pack(anchor="w", padx=19, pady=(16, 2))
        ctk.CTkLabel(settings_card, text="Fine-tune what Discord displays while the app is running.", text_color=PALETTE["muted"], font=ctk.CTkFont(size=11)).pack(anchor="w", padx=19, pady=(0, 13))

        fields = ctk.CTkFrame(settings_card, fg_color="transparent")
        fields.pack(fill="x", padx=17)
        for column in (0, 1):
            fields.grid_columnconfigure(column, weight=1, uniform="settings")
        ctk.CTkLabel(fields, text="DISCORD APPLICATION ID", text_color=PALETTE["muted"], font=ctk.CTkFont(size=9, weight="bold")).grid(row=0, column=0, sticky="w", padx=4, pady=(2, 5))
        ctk.CTkLabel(fields, text="ACTIVITY DETAILS", text_color=PALETTE["muted"], font=ctk.CTkFont(size=9, weight="bold")).grid(row=0, column=1, sticky="w", padx=4, pady=(2, 5))
        self.app_id_entry = ctk.CTkEntry(fields, height=38, corner_radius=10, fg_color=PALETTE["card_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"])
        self.app_id_entry.grid(row=1, column=0, sticky="ew", padx=4, pady=(0, 13))
        self.app_id_entry.insert(0, self.config["application_id"])
        self.details_entry = ctk.CTkEntry(fields, height=38, corner_radius=10, fg_color=PALETTE["card_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"], placeholder_text="Grinding those hours 🎮")
        self.details_entry.grid(row=1, column=1, sticky="ew", padx=4, pady=(0, 13))
        self.details_entry.insert(0, self.config["details"])

        ctk.CTkLabel(fields, text="ROTATION INTERVAL (MINUTES)", text_color=PALETTE["muted"], font=ctk.CTkFont(size=9, weight="bold")).grid(row=2, column=0, sticky="w", padx=4, pady=(0, 5))
        self.interval_entry = ctk.CTkEntry(fields, height=38, corner_radius=10, fg_color=PALETTE["card_alt"], border_color=PALETTE["border"], text_color=PALETTE["text"])
        self.interval_entry.grid(row=3, column=0, sticky="ew", padx=4, pady=(0, 12))
        self.interval_entry.insert(0, str(max(1, int(self.config["rotation_seconds"]) // 60)))
        self.github_switch = ctk.CTkSwitch(
            fields, text="Show a GitHub button on my Discord activity",
            progress_color=PALETTE["purple"], button_color=PALETTE["text"],
            button_hover_color=PALETTE["text"], text_color=PALETTE["muted"],
            font=ctk.CTkFont(size=11),
        )
        self.github_switch.grid(row=3, column=1, sticky="w", padx=7, pady=(0, 12))
        if self.config["show_github_button"]:
            self.github_switch.select()
        else:
            self.github_switch.deselect()

        footer = ctk.CTkFrame(settings_card, fg_color="transparent")
        footer.pack(fill="x", padx=19, pady=(0, 16))
        ctk.CTkButton(
            footer, text="Open Discord Art Assets ↗", height=36, corner_radius=10,
            fg_color=PALETTE["card_alt"], hover_color=PALETTE["card_hover"],
            text_color=PALETTE["text"], font=ctk.CTkFont(size=11, weight="bold"),
            command=self.open_art_assets,
        ).pack(side="left")
        ctk.CTkButton(
            footer, text="Save settings", height=36, corner_radius=10,
            fg_color=PALETTE["purple_dark"], hover_color="#8066DD",
            font=ctk.CTkFont(size=11, weight="bold"), command=self.save_settings,
        ).pack(side="right")
        self.settings_feedback = ctk.CTkLabel(settings_card, text="", text_color=PALETTE["green"], font=ctk.CTkFont(size=10))
        self.settings_feedback.pack(anchor="e", padx=20, pady=(0, 8))

        disclaimer = ctk.CTkLabel(
            scroll,
            text="Heads up: this rotates the artwork in your custom Rich Presence. Discord alone decides real Game Time badge progress.",
            text_color=PALETTE["muted"], font=ctk.CTkFont(size=10), wraplength=820, justify="left",
        )
        disclaimer.grid(row=3, column=0, columnspan=2, sticky="w", padx=3, pady=(0, 15))

        self._refresh_badge_ui()

    def _sidebar_button(self, parent: Any, text: str, command: Any = None, active: bool = False) -> None:
        button = ctk.CTkButton(
            parent, text=text, anchor="w", height=40, corner_radius=10,
            fg_color=PALETTE["card_alt"] if active else "transparent",
            hover_color=PALETTE["card_hover"], text_color=PALETTE["text"] if active else PALETTE["muted"],
            font=ctk.CTkFont(size=12, weight="bold" if active else "normal"),
            command=command,
        )
        button.pack(fill="x", padx=12, pady=3)

    def _scroll_to(self, fraction: float) -> None:
        try:
            self.scroll._parent_canvas.yview_moveto(min(1.0, max(0.0, fraction)))
        except Exception:
            self.log.debug("Could not scroll dashboard to section", exc_info=True)

    def _refresh_badge_ui(self) -> None:
        with self.lock:
            index = self.current_index
            paused = self.paused
        badge = BADGES[index]
        if index not in self._preview_images:
            art = make_badge_art(index, 240)
            self._preview_images[index] = ctk.CTkImage(light_image=art, dark_image=art, size=(120, 120))
        self.preview_art_label.configure(image=self._preview_images[index])
        self.current_badge_label.configure(text=badge["name"])
        self.current_milestone_label.configure(text=f"{badge['milestone']} milestone")
        self.current_asset_label.configure(text=f"ASSET KEY  ·  {badge['key']}")
        for position, button in enumerate(self._badge_buttons):
            selected = position == index
            button.configure(
                border_width=2 if selected else 1,
                border_color=PALETTE["purple"] if selected else PALETTE["border"],
                fg_color="#28264B" if selected else PALETTE["card_alt"],
            )
        self.pause_button.configure(text="▶  Resume" if paused else "Ⅱ  Pause")

    def _set_connection_status(self, status: str) -> None:
        self.connection_status = status
        connected = "connected" in status.lower()
        waiting = any(word in status.lower() for word in ("waiting", "retry", "connecting"))
        color = PALETTE["green"] if connected else (PALETTE["orange"] if waiting else PALETTE["red"])
        fg = "#183A36" if connected else ("#3B3023" if waiting else "#3B2630")
        label = "●  " + status
        self.header_status.configure(text=label, text_color=color, fg_color=fg)
        self.sidebar_status.configure(text=label, text_color=color)
        try:
            self.tray.title = f"Game Time Grinder — {status}"
        except Exception:
            pass

    def _process_events(self) -> None:
        try:
            while True:
                event, value = self.events.get_nowait()
                if event == "status":
                    self._set_connection_status(str(value))
                elif event == "show":
                    self.show_window()
                elif event == "rotate":
                    self.rotate_now()
                elif event == "pause":
                    self.toggle_pause()
                elif event == "reconnect":
                    self.request_reconnect()
                elif event == "quit":
                    self.quit()
        except queue.Empty:
            pass

        with self.lock:
            paused = self.paused
            interval = int(self.config["rotation_seconds"])
            if paused:
                remaining = self.pause_remaining if self.pause_remaining is not None else interval
            else:
                remaining = max(0, self.rotation_deadline - time.monotonic())
        seconds = int(remaining + 0.999)
        self.countdown_label.configure(text=f"{seconds // 60:02d}:{seconds % 60:02d}")
        progress = 1.0 - min(1.0, max(0.0, remaining / max(1, interval)))
        self.rotation_progress.set(progress)
        self.root.after(250, self._process_events)

    def _hide_window(self) -> None:
        self.root.withdraw()

    def show_window(self) -> None:
        self.root.deiconify()
        self.root.lift()
        try:
            self.root.focus_force()
        except Exception:
            pass

    def select_badge(self, index: int) -> None:
        with self.lock:
            self.current_index = index
            self.rotation_deadline = time.monotonic() + int(self.config["rotation_seconds"])
            if self.paused:
                self.pause_remaining = int(self.config["rotation_seconds"])
            self.force_update = True
        self.wake_event.set()
        self._refresh_badge_ui()

    def rotate_now(self) -> None:
        with self.lock:
            self.current_index = (self.current_index + 1) % len(BADGES)
            self.rotation_deadline = time.monotonic() + int(self.config["rotation_seconds"])
            if self.paused:
                self.pause_remaining = int(self.config["rotation_seconds"])
            self.force_update = True
        self.wake_event.set()
        self._refresh_badge_ui()

    def toggle_pause(self) -> None:
        with self.lock:
            if self.paused:
                self.paused = False
                wait = self.pause_remaining if self.pause_remaining is not None else int(self.config["rotation_seconds"])
                self.rotation_deadline = time.monotonic() + max(1.0, wait)
                self.pause_remaining = None
            else:
                self.paused = True
                self.pause_remaining = max(0.0, self.rotation_deadline - time.monotonic())
            self.force_update = True
            paused = self.paused
        self.wake_event.set()
        self.pause_button.configure(text="▶  Resume" if paused else "Ⅱ  Pause")
        self._refresh_badge_ui()

    def request_reconnect(self) -> None:
        with self.lock:
            self.reconnect_requested = True
        self.events.put(("status", "Reconnecting to Discord"))
        self.wake_event.set()

    def save_settings(self) -> None:
        app_id = self.app_id_entry.get().strip()
        details = self.details_entry.get().strip()
        interval_text = self.interval_entry.get().strip()
        if not app_id.isdigit():
            self.settings_feedback.configure(text="Application ID must contain digits only.", text_color=PALETTE["red"])
            return
        if not details:
            self.settings_feedback.configure(text="Add some activity details first.", text_color=PALETTE["red"])
            return
        try:
            interval_minutes = int(interval_text)
            if not 1 <= interval_minutes <= 1440:
                raise ValueError
        except ValueError:
            self.settings_feedback.configure(text="Interval must be 1–1440 minutes.", text_color=PALETTE["red"])
            return

        old_app_id = self.config["application_id"]
        new_config = self.config.copy()
        new_config.update(
            application_id=app_id,
            details=details[:128],
            rotation_seconds=interval_minutes * 60,
            show_github_button=bool(self.github_switch.get()),
        )
        with self.lock:
            interval_changed = int(new_config["rotation_seconds"]) != int(self.config["rotation_seconds"])
            self.config = new_config
            if interval_changed:
                self.rotation_deadline = time.monotonic() + int(new_config["rotation_seconds"])
                if self.paused:
                    self.pause_remaining = int(new_config["rotation_seconds"])
            if app_id != old_app_id:
                self.reconnect_requested = True
            self.force_update = True
        self._write_config(new_config)
        self.wake_event.set()
        self.settings_feedback.configure(text="Settings saved ✓", text_color=PALETTE["green"])

    def open_art_assets(self) -> None:
        import webbrowser
        app_id = self.app_id_entry.get().strip()
        if not app_id.isdigit():
            app_id = self.config["application_id"]
        webbrowser.open(f"https://discord.com/developers/applications/{app_id}/rich-presence/assets")

    def _presence_payload(self, index: int, paused: bool, config: dict[str, Any]) -> dict[str, Any]:
        badge = BADGES[index]
        payload: dict[str, Any] = {
            "details": config["details"],
            "state": f"{'Rotation paused' if paused else 'Rotating badge art'} · {badge['name']} ({badge['milestone']})",
            "large_image": badge["key"],
            "large_text": f"{badge['name']} badge artwork · {badge['milestone']}",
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

    def _wait_for_wake(self, seconds: float) -> None:
        self.wake_event.wait(seconds)
        self.wake_event.clear()

    def _presence_worker(self) -> None:
        rpc: Presence | None = None
        self.events.put(("status", "Waiting for Discord desktop"))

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
                self.events.put(("status", "Connecting to Discord"))
                try:
                    rpc = Presence(config["application_id"])
                    rpc.connect()
                    self.log.info("Connected to Discord Rich Presence.")
                    self.events.put(("status", "Connected to Discord"))
                    should_update = True
                except Exception as exc:
                    self.log.info("Discord RPC unavailable; retrying: %s", exc)
                    self.events.put(("status", "Waiting for Discord desktop"))
                    self._wait_for_wake(5)
                    continue

            now = time.monotonic()
            with self.lock:
                if not self.paused and now >= self.rotation_deadline:
                    self.current_index = (self.current_index + 1) % len(BADGES)
                    self.rotation_deadline = now + int(self.config["rotation_seconds"])
                    index = self.current_index
                    should_update = True
                else:
                    index = self.current_index
                paused = self.paused
                config = self.config.copy()

            if should_update:
                try:
                    rpc.update(**self._presence_payload(index, paused, config))
                    self.log.info("Presence updated to %s.", BADGES[index]["name"])
                    self.events.put(("status", "Connected to Discord"))
                except Exception as exc:
                    self.log.warning("Presence update failed; will reconnect: %s", exc)
                    self.events.put(("status", "Connection lost — retrying"))
                    self._close_rpc(rpc)
                    rpc = None
                    self._wait_for_wake(2)
                    continue

            self._wait_for_wake(0.5)

        self._close_rpc(rpc)
        self.log.info("Game Time Grinder stopped.")

    def quit(self) -> None:
        if self.stop_event.is_set():
            return
        self.stop_event.set()
        self.wake_event.set()
        try:
            self.tray.stop()
        except Exception:
            pass
        self.root.after(50, self.root.destroy)

    def run(self) -> None:
        self.worker.start()
        try:
            # pystray documents run_detached for sharing a Windows event loop with Tk.
            self.tray.run_detached()
            self.root.after(200, self._process_events)
            self.root.mainloop()
        finally:
            self.stop_event.set()
            self.wake_event.set()
            try:
                self.tray.stop()
            except Exception:
                pass
            self.worker.join(timeout=3)


def main() -> None:
    GameTimeGrinder().run()


if __name__ == "__main__":
    main()
