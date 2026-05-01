# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.1.1] - 2026-05-01

### Changed

- Renamed the extension to **GNOME Window Switcher** to make the supported desktop environment clear.
- Updated the README to document GNOME-only support, including GNOME on X11 and GNOME on Wayland.
- Added GTK 3/PyGObject runtime dependencies to the installation instructions.

## [1.1.0] - 2026-04-22

### Added

- Added support for **Wayland on GNOME** using the `window-calls` shell extension.
- New **Window Provider** architecture to support multiple window manager backends (X11 and Wayland).
- Robust D-Bus communication using `Gio.DBusProxy`.
- Automatic environment detection for X11 vs. Wayland.
- Helpful UI feedback and instructions when Wayland dependencies are missing.
- Refined workspace numbering to be 1-based across all environments.

### Changed

- Refactored `main.py` to use an abstract provider-based pattern.
- Improved application name extraction and window filtering robustness.

## [1.0.0] - 2026-04-21

### Added

- Initial 1.0.0 release of the modernized Window Switcher extension.
- Complete rewrite using modern Python 3.12 standards and `pathlib`.
- Smart icon resolution using system GTK icon themes.
- Support for searching by both window title and application name.
- Grouping and sorting of windows by workspace.
- Detection and friendly naming of unnamed workspaces.
- Filtering of system windows (workspace -1) and the Ulauncher window itself.
- Clean and informative "App Name | Workspace Name" formatting for window descriptions.
