# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Added `cache.py` to the `zigduck-qt` package.
- Added a s search field to the TV guide in `zigduck-qt`.
- Added `tv_guide_view.py` to `zigduck-qt`. Displaying program details.
- Added metadata handlers to `zigduck`.
- `zigduck-qt` now uses `pkgs.makeDesktopItem` to include a `.desktop` entry. 

### Changed

- CLI and API now both pass metadata into the Mosquitto message. 

### Fixed

- Fixed SVG rendering in `zigduck-qt`.
- Fixed the slow startup time of `zigduck-qt`.
- Fixed EPG/Alarms viewport height in `zigduck-qt`.
- Fixed alarm creation CLI argument in `zigduck-qt`.
- Prevent metadata from triggering automations.
- Optimized `zigduck-qt` for smaller screens.


### Removed


## [0.2.18] - 2026-12-10

### Added

- Added `conditionType` type and introduce a handful of new conditions for automations.
- New package: `zigduck-qt` - Qt desktop application
- New option: `house.zigbee.livingScenes` - give it `colors`, `interval` and `devices` to make rooms come to life.
- Added New script: `joke` and grammar for `sv`, `en`, `de`.

### Changed

- Moved and split: `options/types.nix` > `types/`.
- Seed `motion_tracker.last_motion` every motion sensor with the current time. 
- `zigduck` deamon now sends `zigduck-cli --notify` on `dt_warning` and `dt_error`. 

### Fixed  

### Removed

- Removed `repeat`, `stale` from `zigduck` Rust binary.

## [0.2.17] - 2026-11-26

### Added

- Added implementation to `zigduck` Rust binary for automations using `state_changed` and `device`.
- Added chat interface to the web dashboard, chat with your devices, scripts and automations.
- Added new script: `time`, and corresponding grammar for English and Swedish.
- Added new script: `weather`, and corresponding grammar for English and Swedish.

### Changed

- Wiki page now automatically picks up new markdown files.
- Moved the inline js <script> block in `modules/dashboard.nix` into `static/js/dashboard.js`.
- `zigduck-tv` now prints the full URL to the playlist file when starting playback, so chat can read and play. 

### Fixed

- Fix bad binary name in `tv` script.

### Removed

. Renived nnedia browsing tab from the dashboard. Use chat instead.

## [0.2.16] - 2026-11-23

### Added

- Added more Spanish/German grammar.
- Added new script: `notify`.
- Added new API endpoint: `/api/do`.

### Changed

### Fixed

### Removed

## [0.2.15] - 2026-11-21

### Added

- Added option: `house.tv.<name>.aliases`
- TV devices now included in the `state.nix` for state fetching TV devices.

### Changed

- splitWords are now completely handled by the `chain` script and grammar. `yo.splitWords` are  defined as empty.
- CI grammar checks using`nix flake check` split into per-language checks.

### Fixed

- `hooks/update-readme.sh` now calculate percentage based on total scripts / defined grammars.

### Removed

- Removed grammar: `splitWords` & `negation` from `modules/grammar/words.nix`. Single usecase, better per grammar file modification.

## [0.2.14] - 2026-11-21

### Added

- Added grammar: German -> `/de/zigbee/state.nix`.
- Added grammar: `pronouns`, `splitWords`, `sorryPhrases`, `negation` --> `modules/grammar/words.nix`. 
  
### Changed

### Fixed

- Brought back `{device} is {state}` -> `scripts/zigbee/state.nix` for proper `if` alignment.

### Removed

## [0.2.13] - 2026-11-20

### Added

- Added `state_changed` automations for monitoring device property changes, with optional `from` and `to` value matching.
- Added `device` as a supported automation action type, enabling direct device operations such as `set`, `toggle`, `on`, `off`, `open`, `close`, and `read`.
- Added `deviceStateChangedType` to define device state-change automation configuration.
- Added `yo` as flake input. 
- Added new option: `house.languages` - choose your grammar (list of strings).
- Added directories: `modules/grammar/` and `modules/scripts/`.
- Added some core scripts used for natural language automation engine commands.
- Added English and Swedish grannar for `core` anb`zigbee` scripts.
- Added flake check for grammar fuzzy conflict detection.

### Changed

- Massive structural refactoring, `zigduck` modularized, and other Rust binaries cleaned-up and renamed:
  `zigduck-dashboard` -> `zigduck-apu`.
  `tv`                -> `zigduck-tv`.
  `tv-scraper`        -> `zigduck-epg`.
  `zigduck-cli`       == `zigduck-cli`.


### Fixed

- Fixed a transient `false` from `is_someone_home` firing the away action.
- Fixed door/motion rule being applied in a branch that doesn't always run.
 
### Removed

- GNOME Shell extension removed from this flake. Use https://github.com/QuackHack-McBlindy/zigduck-gnome-shell-extension

## [0.2.12] - 2026-11-09

### Added

- New option: `house.zigbee.devies.<name>.enable`, allowing users to temporarly disable Zigbee devices without requiring re-pairing when enabling them back on. Mainly an Zigbee2MQTT feature but zigduck will remove device from `state.json` and no longer track.
- New option: `house.presence.delay`.
- New option: `housse.tv.privateKeyFile` and `housse.tv.publicKey`, used as ADB RSA keypair, so that the zigduck service user can use ADB declaratively.
- `zigduck-cli` can now `--subscribe`.


### Changed

- Normalized temperature and battery state output using `zigduck-cli` (fetch_and_print_room_temps, fetch_and_print_device_battery).

### Fixed

- Debounced presence detection using `house.presence.delay` (default 30) so a single missed probe doesn't flip the house to `away`.
- Fixed bugs sometimes leading to zigduck reporting stale device data.

### Removed

## [0.2.11] - 2026-11-03

### Added


### Changed

- Changed the delay in the adb connect retry logic from 500ms to 1500ms in the `tv` binary. 
- `zigduck` now uses `adb kill-server` if it cannot connect to a TV.

### Fixed

- Fixed the `looks_disconnected` in the `tv` binary.
- `zigduck` no longer report `OFF` state when state is unknown.

### Removed

## [0.2.10] - 2026-11-01

### Added

- New option: `house.zigbee.scenes.<name>._aliases`
- Added aliases assertions for devices and scenes. 

### Changed

- Replaces process-global `std::env::set_var` for automation/MQTT env vars with per-command `extra_env` passed into shell execution helpers.
- Raises MQTT keep-alive from 5s to 60s and adjusted several log levels, (less verbose).
- Adjusted the dashboard module to handle the new aliases for devices and scenes.

### Fixed

- Fixed cross-contamination of automation env vars.

### Removed

## [0.2.9] - 2026-10-31

### Added

- Zigduck now automatically tries to remember when Zigbee davices had it's batteries replaced.
- New option: `house.presence`, enable/disable home/away awareness, default: true. 
- New option: Per-room / per-device aliases.

### Changed

### Fixed

- Removed blocking `.await` calls on automation dispatcher, which caused issues when long-running processes was executed. 
- Moved `double_click_timeout_ms` in the `zigduck` Rust binary from top-level into `dimmerConfig`. 

### Removed

## [0.2.8] - 2026-10-25

### Added

- New Starlight wiki in `wiki/`, published to GitHub Pages by `.github/workflows/wiki.yml`. Guide pages are ported from the README and the option reference is generated from `hooks/options.json` and `hooks/service.json` on every build.
- New option: `house.devices.<name>.state.refresh`, configure the state refresh-rate for a device that's fetched into `state.json`. 
- `zigduck` now tracks defined TV's power state in `state.json`.

### Changed

- `house.devices.<name>.stateEndpoint` > `house.devices.<name>.state.endpoint`.

### Fixed

- Improved retry logic in `tv` binary.

### Removed

## [0.2.7] - 2026-10-23

### Added

- New auto generated Wiki page for documenting options.
- New option: `house.zigbee.mosquitto.whitelist`, where users may define an optional list of additional JSON fields to be included in `states.json`.
- New options for `house.devices`. Create control actions for any device and include in automations/control via Zigduck. These devices will also appear in the zigduck GNOME Shell extension/dashboard. 


### Changed

### Fixed

### Removed

## [0.2.6] - 2026-10-18

### Added

- New package: `gnomeExtension` a GNOME Shell extension to get a zigduck widget in the top bar.
- `zigduck-cli` new commands: `--notify`, `--get-notify`, `--clear-notify`, `--cards`.
- `zigduck-cli` new subcommand: `hue` - handles the Philips Hue Sync Box integration. 
- `zigduck-dashboard` new endpoints: `/api/notify`, `/api/get-notify`, `/api/clear-notify`, `/api/cards`, `/api/card/{id}`.
- New room boolean option `house.rooms.<room>.entertainment` for Philips Hue Sync integration.
- New Zigbee device type: `custom`.
- New option: `house.devices`, for generic read only devices. 

### Changed

- `tv-scraper`: Changed default path for --json-out to `~/.local/share/zigduck/epg.json`.  

### Fixed

### Removed

- Removed insecure Philips Hue options.
- `hue` script removed, no longer needed. Usage now handled with `zigduck-cli`.

## [0.2.5] - 2026-09-17

### Added

- Added alarm/timer control on the dashboard.
- Added options for tv scraping. Can be configured globally or per-channel.
- Added TV-guide voice script, user can search by channel or show.

### Changed

- Consolidated all packages to use the same version for simplicity.
- Duplicate alarms set for the same time is no longer allowed.

### Fixed

- `tv-scraper` package now uses the correct JSON configuration file.
- FIxed the timers API endpoints by properly prefixing with `/api/`.

### Removed

## [0.2.4] - 2026-09-14

### Added

- Added CI workflow.
- `tv-scraper` python package that scrapes Nix defined TV-channel URLs.
- The `zigduck-cli` package now supports `--version`.

### Changed

- Changed the dashboard favicons and webmanifest.

### Fixed

- Fixed the critical issue with Rust code missing.

### Removed

## [0.2.3] - 2026-09-10


### Added
- If `house.media.root` is defined an extra media tab is added to the dashboard.

### Changed
- Alarms are now removed and toggled using time instead of id.
- To avoid mixed content issues, the dashboard is now communicating entirely via API calls instead of MQTT.

### Fixed


### Removed
- MQTT dashboard client script and connection logic.


## [0.2.2] - 2026-08-30

### Added
- `house.https.dashboard.url` and `house.https.dashboard.urlFile` options for dashboard API URL.
- `house.https.media.url` and `house.https.media.urlFile` options for media library URL.
- `house.zigbee.motion.trigger.lights.transition` option to fade lights off over duration instead of waiting.
- `house.zigbee.automations.greeting.door` and `message` options for door sensor triggered greeting.
- `url_file` support in zigduck-cli API configuration for reading API URL from a file.

### Changed
- TV controller now uses `house.https.media.url` or `house.https.media.urlFile` for webserver URL.
- Zigduck periodic no-motion check interval is now based on `house.zigbee.no.motion.after`, with a minimum of 30 seconds.
- Default state for CLI device/room/all-lights commands is now `"on"` if `--state` is not provided.
- `tv` package version bumped to 0.1.3.
- Assertions updated to validate new HTTPS options and greeting door sensor.


### Fixed
- Greeting automation now triggers on door open event (requires door sensor) instead of global motion absence.

### Removed
