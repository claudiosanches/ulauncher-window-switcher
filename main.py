"""
Ulauncher extension for switching between open windows using wmctrl.
"""

import logging
import shutil
import subprocess
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk
from ulauncher.api.client.EventListener import EventListener
from ulauncher.api.client.Extension import Extension
from ulauncher.api.shared.action.RenderResultListAction import RenderResultListAction
from ulauncher.api.shared.action.RunScriptAction import RunScriptAction
from ulauncher.api.shared.event import KeywordQueryEvent
from ulauncher.api.shared.item.ExtensionResultItem import ExtensionResultItem

logger = logging.getLogger(__name__)


class WindowSwitcherExtension(Extension):
    """
    Main extension class for Window Switcher.
    """

    def __init__(self):
        super().__init__()

        if not shutil.which("wmctrl"):
            logger.error("wmctrl not found. Please install it to use this extension.")

        self.subscribe(KeywordQueryEvent, KeywordQueryEventListener())
        self.icon_theme = Gtk.IconTheme.get_default()
        self.icon_cache: dict[str, str] = {}
        self.extension_dir = Path(__file__).parent.resolve()
        self.fallback_icon = str(self.extension_dir / "images" / "icon.svg")

    def resolve_icon(self, wm_class: str) -> str:
        """
        Resolve an icon name based on the window class.

        Args:
            wm_class: The WM_CLASS of the window.

        Returns:
            The absolute path to the resolved icon or the fallback icon.
        """
        if not wm_class or wm_class == "N/A":
            return self.fallback_icon

        if wm_class in self.icon_cache:
            return self.icon_cache[wm_class]

        # Normalize wm_class and create candidates
        # Example: org.gnome.Nautilus.org.gnome.Nautilus -> ['org', 'gnome', 'Nautilus']
        raw_parts = wm_class.replace(".", " ").replace("_", " ").split()
        parts = []
        for p in raw_parts:
            if p not in parts:
                parts.append(p)

        candidates: list[str] = []

        # Most specific to least specific
        for p in reversed(parts):
            candidates.append(p.lower())
            candidates.append(p)

        # Common app suffixes
        for p in reversed(parts):
            lp = p.lower()
            candidates.extend([f"{lp}-browser", f"{lp}-desktop", f"{lp}-icon", lp.capitalize()])

        # Joined parts
        if len(parts) > 1:
            candidates.append("-".join(p.lower() for p in parts))

        # Filtered parts (remove common namespaces)
        for p in parts:
            if p.lower() not in {"org", "gnome", "com", "net", "io"}:
                candidates.append(p.lower())

        for cand in candidates:
            # Size 64 is a safe bet for high-quality icons in Ulauncher
            icon_info = self.icon_theme.lookup_icon(cand, 64, 0)
            if icon_info:
                icon_path = icon_info.get_filename()
                if icon_path:
                    self.icon_cache[wm_class] = icon_path
                    return icon_path

        # Cache the fallback too to avoid repeated searches
        self.icon_cache[wm_class] = self.fallback_icon
        return self.fallback_icon

    def get_workspaces(self) -> dict[str, str]:
        """
        Get a mapping of workspace IDs to names using wmctrl -d.

        Returns:
            A dictionary mapping workspace index to its name.
        """
        try:
            result = subprocess.run(
                ["wmctrl", "-d"], capture_output=True, text=True, check=True
            )
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to list workspaces: {e}")
            return {}

        workspaces = {}
        for line in result.stdout.splitlines():
            parts = line.split(None, 9)
            if not parts:
                continue

            ws_id = parts[0]
            ws_name = ""
            if len(parts) >= 10:
                ws_name = parts[9].strip()

            if not ws_name or ws_name == "N/A":
                try:
                    ws_name = f"Workspace {int(ws_id) + 1}"
                except ValueError:
                    ws_name = f"Workspace {ws_id}"

            workspaces[ws_id] = ws_name
        return workspaces

    def get_windows(self) -> list[dict[str, str]]:
        """
        Get a list of all open windows using wmctrl -lx.

        Returns:
            A list of dictionaries containing window metadata.
        """
        try:
            result = subprocess.run(
                ["wmctrl", "-lx"], capture_output=True, text=True, check=True
            )
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to list windows: {e}")
            return []

        windows = []
        for line in result.stdout.splitlines():
            parts = line.split(None, 4)
            if len(parts) < 5:
                continue

            windows.append(
                {
                    "id": parts[0],
                    "ws": parts[1],
                    "class": parts[2],
                    "host": parts[3],
                    "title": parts[4],
                }
            )
        return windows


class KeywordQueryEventListener(EventListener):
    """
    Handles keyword queries from the user.
    """

    def on_event(
        self, event: KeywordQueryEvent, extension: WindowSwitcherExtension
    ) -> RenderResultListAction:
        search = (event.get_argument() or "").lower().strip()

        workspaces = extension.get_workspaces()
        windows = extension.get_windows()

        if not windows:
            return RenderResultListAction(
                [
                    ExtensionResultItem(
                        icon=extension.fallback_icon,
                        name="No windows detected",
                        description="Ensure wmctrl is installed and windows are open.",
                        highlightable=False,
                    )
                ]
            )

        # Filter out system windows (workspace -1) and Ulauncher itself
        filtered_windows = [
            w
            for w in windows
            if w["ws"] != "-1" and "ulauncher" not in w["class"].lower()
        ]

        # Sort by workspace then by title
        filtered_windows.sort(key=lambda x: (int(x["ws"]), x["title"].lower()))

        items = []
        for window in filtered_windows:
            # Extract a clean app name from the class (e.g., Navigator.zen -> Zen)
            app_name = window["class"].split(".")[-1].replace("-", " ").title()
            if not app_name or app_name == "N/A":
                app_name = "Unknown App"

            # Match search against title OR app name
            if not search or search in window["title"].lower() or search in app_name.lower():
                ws_name = workspaces.get(window["ws"], f"Workspace {window['ws']}")
                description = f"{app_name} | {ws_name}"

                items.append(
                    ExtensionResultItem(
                        icon=extension.resolve_icon(window["class"]),
                        # Escape ampersands for Ulauncher's XML renderer
                        name=window["title"].replace("&", "&amp;"),
                        description=description,
                        on_enter=RunScriptAction(f"wmctrl -ia {window['id']}"),
                    )
                )

        if not items:
            items.append(
                ExtensionResultItem(
                    icon=extension.fallback_icon,
                    name="No matching windows",
                    description="Try a different search term.",
                    highlightable=False,
                )
            )

        return RenderResultListAction(items)


if __name__ == "__main__":
    WindowSwitcherExtension().run()
