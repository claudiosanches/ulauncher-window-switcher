# Ulauncher Window Switcher

Simple [Ulauncher](https://ulauncher.io) extension for finding and switching between open windows on Linux/X11, with support for application icons.

![screenshot](images/screenshot.png)

*Recommendation: If you like the icons in the screenshot, I'm using the [Tela-circle-icon-theme](https://github.com/vinceliuice/Tela-circle-icon-theme) on my machine!*

## Installation


### Dependencies

This extension requires `wmctrl` to function. `python3-gi` (GObject Introspection) is also required, but it is already installed as a dependency of Ulauncher.

On Ubuntu/Debian:
```bash
sudo apt install wmctrl
```

On Fedora:
```bash
sudo dnf install wmctrl
```

On Arch Linux:
```bash
sudo pacman -S wmctrl
```

### Via Ulauncher Interface
1. Open Ulauncher Settings -> Extensions -> Add extension.
2. Paste the following URL:
   `https://github.com/claudiosanches/ulauncher-window-switcher`
3. Click **Add**.

### Manual Installation (Developer Version)
1. Open a terminal.
2. Create the Ulauncher extensions directory if it doesn't exist:
   ```bash
   mkdir -p ~/.local/share/ulauncher/extensions
   ```
3. Clone this repository into the extensions folder:
   ```bash
   git clone https://github.com/claudiosanches/ulauncher-window-switcher ~/.local/share/ulauncher/extensions/com.github.claudiosanches.ulauncher-window-switcher
   ```
4. Restart Ulauncher.

## Features

- **Intuitive Search**: Find windows by searching for their **title** or the **application name**.
- **Smart Icons**: Automatically resolves and displays the correct application icon using your system GTK icon theme.
- **Workspace Awareness**: Shows exactly which workspace each window is on, with windows grouped by workspace.
- **Clean Interface**: Automatically filters out system windows (like desktop icons or panels) and Ulauncher itself.
- **Fast and Lightweight**: Uses `wmctrl` for high-performance window management.

## Usage

Open Ulauncher and type the set up keyword (defaults to `w`).

- Type the name of a window or application.
- Press **Enter** to focus and switch to the selected window.

## Credits

This project is based on and inspired by the [ulauncher-window-switcher](https://github.com/dflock/ulauncher-window-switcher) by dflock.

## License

This project is licensed under the terms of the GPLv3 license. See the [LICENSE](LICENSE) file for details.
