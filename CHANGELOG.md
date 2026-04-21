# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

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
