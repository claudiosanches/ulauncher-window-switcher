"""
Ulauncher extension for switching between open GNOME windows on X11 and Wayland.
"""

import json
import logging
import os
import shutil
import subprocess
from abc import ABC, abstractmethod
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gio", "2.0")
from gi.repository import Gio, Gtk
from ulauncher.api.client.EventListener import EventListener
from ulauncher.api.client.Extension import Extension
from ulauncher.api.shared.action.RenderResultListAction import RenderResultListAction
from ulauncher.api.shared.action.RunScriptAction import RunScriptAction
from ulauncher.api.shared.event import KeywordQueryEvent
from ulauncher.api.shared.item.ExtensionResultItem import ExtensionResultItem

logger = logging.getLogger(__name__)


class WindowProvider(ABC):
    """
    Base class for window management providers.
    """

    @abstractmethod
    def get_windows(self) -> list[dict[str, str]]:
        """Get list of open windows."""

    @abstractmethod
    def get_workspaces(self) -> dict[str, str]:
        """Get mapping of workspace IDs to names."""

    @abstractmethod
    def activate_window(self, window_id: str) -> str:
        """Get the command to activate a window."""

    @abstractmethod
    def is_available(self) -> bool:
        """Check if the provider is available in the current environment."""


class X11Provider(WindowProvider):
    """
    Window provider for X11 using wmctrl.
    """

    def is_available(self) -> bool:
        return bool(shutil.which("wmctrl")) and os.environ.get("XDG_SESSION_TYPE") != "wayland"

    def get_workspaces(self) -> dict[str, str]:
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

    def activate_window(self, window_id: str) -> str:
        return f"wmctrl -ia {window_id}"


class GnomeWaylandProvider(WindowProvider):
    """
    Window provider for GNOME Wayland using window-calls extension.
    """

    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        self.proxy = Gio.DBusProxy.new_sync(
            self.bus,
            Gio.DBusProxyFlags.NONE,
            None,
            "org.gnome.Shell",
            "/org/gnome/Shell/Extensions/Windows",
            "org.gnome.Shell.Extensions.Windows",
            None,
        )

    def is_available(self) -> bool:
        session_type = os.environ.get("XDG_SESSION_TYPE", "").lower()
        if session_type != "wayland":
            logger.debug(f"WaylandProvider not available: session_type is {session_type}")
            return False

        desktop = os.environ.get("XDG_CURRENT_DESKTOP", "").upper()
        if "GNOME" not in desktop:
            logger.debug(f"WaylandProvider not available: desktop is {desktop}")
            return False

        try:
            # We check if the name is owned first (fast)
            if not self.proxy.get_name_owner():
                logger.debug("WaylandProvider not available: org.gnome.Shell name not owned")
                return False
            
            # Then we try a lightweight call to verify the extension is active
            # If the extension is not installed/enabled, this will throw an error
            self.proxy.call_sync(
                "List",
                None,
                Gio.DBusCallFlags.NONE,
                500, # 500ms timeout
                None,
            )
            return True
        except Exception as e:
            logger.debug(f"WaylandProvider not available: {e}")
            return False

    def get_workspaces(self) -> dict[str, str]:
        return {}

    def get_windows(self) -> list[dict[str, str]]:
        try:
            # Call List method
            result = self.proxy.call_sync(
                "List",
                None,
                Gio.DBusCallFlags.NONE,
                -1,
                None,
            )
            # result is a GVariant tuple (json_string,)
            raw_json = result.get_child_value(0).get_string()
            data = json.loads(raw_json)
            windows = []
            for w in data:
                # Increment workspace by 1 to match X11/Human readable numbering (1-based)
                try:
                    ws_val = int(w.get("workspace", 0)) + 1
                except (ValueError, TypeError):
                    ws_val = 1

                windows.append(
                    {
                        "id": str(w["id"]),
                        "ws": str(ws_val),
                        "class": w.get("wm_class", "N/A"),
                        "title": w.get("title", "Unknown"),
                    }
                )
            return windows
        except Exception as e:
            logger.error(f"Failed to list windows via GNOME D-Bus: {e}")
            return []

    def activate_window(self, window_id: str) -> str:
        # We return a shell command that uses gdbus because RunScriptAction 
        # is easier than implementing a custom D-Bus action for now.
        return (
            f"gdbus call --session --dest org.gnome.Shell "
            f"--object-path /org/gnome/Shell/Extensions/Windows "
            f"--method org.gnome.Shell.Extensions.Windows.Activate {window_id}"
        )


class WindowSwitcherExtension(Extension):
    """
    Main extension class for GNOME Window Switcher.
    """

    def __init__(self):
        super().__init__()

        self.gnome_wayland = GnomeWaylandProvider()
        self.x11 = X11Provider()

        self.subscribe(KeywordQueryEvent, KeywordQueryEventListener())
        self.icon_theme = Gtk.IconTheme.get_default()
        self.icon_cache: dict[str, str] = {}
        self.extension_dir = Path(__file__).parent.resolve()
        self.fallback_icon = str(self.extension_dir / "images" / "icon.svg")

    def get_provider(self) -> WindowProvider:
        """
        Get the appropriate window provider for the current environment.
        """
        if self.gnome_wayland.is_available():
            return self.gnome_wayland
        return self.x11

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


class KeywordQueryEventListener(EventListener):
    """
    Handles keyword queries from the user.
    """

    def on_event(
        self, event: KeywordQueryEvent, extension: WindowSwitcherExtension
    ) -> RenderResultListAction:
        search = (event.get_argument() or "").lower().strip()

        provider = extension.get_provider()

        # If on Wayland but GNOME provider is not available, show help message
        if (
            os.environ.get("XDG_SESSION_TYPE") == "wayland"
            and not extension.gnome_wayland.is_available()
        ):
            return RenderResultListAction(
                [
                    ExtensionResultItem(
                        icon=extension.fallback_icon,
                        name="Wayland support requires an extension",
                        description="Please install 'window-calls' GNOME Shell extension.",
                        highlightable=False,
                        on_enter=RunScriptAction(
                            "xdg-open https://extensions.gnome.org/extension/4724/window-calls/"
                        ),
                    )
                ]
            )

        if not provider.is_available():
            return RenderResultListAction(
                [
                    ExtensionResultItem(
                        icon=extension.fallback_icon,
                        name="No window provider available",
                        description="Ensure wmctrl is installed (X11) or window-calls extension (Wayland).",
                        highlightable=False,
                    )
                ]
            )

        workspaces = provider.get_workspaces()
        windows = provider.get_windows()

        logger.debug(f"Provider: {provider.__class__.__name__}")
        logger.debug(f"Total windows: {len(windows)}")

        if not windows:
            return RenderResultListAction(
                [
                    ExtensionResultItem(
                        icon=extension.fallback_icon,
                        name="No windows detected",
                        description="Ensure windows are open and the provider is working.",
                        highlightable=False,
                    )
                ]
            )

        # Filter out system windows (workspace -1) and Ulauncher itself
        filtered_windows = []
        for w in windows:
            ws = w.get("ws", "0")
            wm_class = (w.get("class") or "N/A").lower()
            
            if ws != "-1" and "ulauncher" not in wm_class:
                filtered_windows.append(w)

        logger.debug(f"Filtered windows: {len(filtered_windows)}")

        # Sort by workspace then by title
        try:
            filtered_windows.sort(key=lambda x: (int(x.get("ws", 0)), (x.get("title") or "").lower()))
        except (ValueError, KeyError):
            filtered_windows.sort(key=lambda x: (x.get("title") or "").lower())

        items = []
        for window in filtered_windows:
            # Extract a clean app name from the class (e.g., Navigator.zen -> Zen)
            wm_class = window.get("class") or "N/A"
            app_name = wm_class.split(".")[-1].replace("-", " ").replace("_", " ").title()
            if not app_name or app_name == "N/A":
                app_name = "Unknown App"

            title = window.get("title") or "Unknown Title"

            # Match search against title OR app name
            if (
                not search
                or search in title.lower()
                or search in app_name.lower()
            ):
                ws_id = window.get("ws", "0")
                ws_name = workspaces.get(ws_id, f"Workspace {ws_id}")
                description = f"{app_name} | {ws_name}"

                items.append(
                    ExtensionResultItem(
                        icon=extension.resolve_icon(wm_class),
                        # Escape ampersands for Ulauncher's XML renderer
                        name=title.replace("&", "&amp;"),
                        description=description,
                        on_enter=RunScriptAction(provider.activate_window(window.get("id", ""))),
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
