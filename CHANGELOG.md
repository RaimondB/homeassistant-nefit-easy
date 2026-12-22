# Changelog

## [1.2.4](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v1.2.3...homeassistant-nefit-easy-v1.2.4) (2026-12-22)


### Bug Fixes

* boiler problem false positive on EMS2 boilers (Nefit TrendLine) ([4c04555](https://github.com/RaimondB/homeassistant-nefit-easy/commit/4c04555df8c3cc3f81fd72890e4d9eb214214815))
* boiler problem false positive on EMS2 boilers (Nefit TrendLine) ([328bcee](https://github.com/RaimondB/homeassistant-nefit-easy/commit/328bcee4064ed132ef64e1870de0695ef39bc3c5)), refs [#62](https://github.com/RaimondB/homeassistant-nefit-easy/issues/62)

## [1.2.3](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v1.2.2...homeassistant-nefit-easy-v1.2.3) (2026-12-18)


### Bug Fixes

* verify the Bosch TLS certificate, mask secrets, reauth on login refusal ([b4539d2](https://github.com/RaimondB/homeassistant-nefit-easy/commit/b4539d24a74d7e306d63e97dffd88f0b0af2ba96))
* verify the Bosch TLS certificate, mask secrets, reauth on login refusal ([a9aeb1b](https://github.com/RaimondB/homeassistant-nefit-easy/commit/a9aeb1bd4c1534b51434e2c83e957c6d374b243c))

## [1.2.2](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v1.2.1...homeassistant-nefit-easy-v1.2.2) (2026-12-14)


### Bug Fixes

* add the reauth flow that ConfigEntryAuthFailed starts ([46990ca](https://github.com/RaimondB/homeassistant-nefit-easy/commit/46990ca1f393baf375d286ef7c018b3c6b75079e))
* add the reauth flow that ConfigEntryAuthFailed starts ([a565415](https://github.com/RaimondB/homeassistant-nefit-easy/commit/a5654151b7fe904846199599598dae78d289d9cb))

## [1.2.1](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v1.2.0...homeassistant-nefit-easy-v1.2.1) (2026-12-05)


### Bug Fixes

* ship each release as a nefit_easy.zip asset to count installs ([91fc275](https://github.com/RaimondB/homeassistant-nefit-easy/commit/91fc2756bec305c433aa0274ace6e46dc8e631d5))
* ship each release as a nefit_easy.zip asset to count installs ([f70267d](https://github.com/RaimondB/homeassistant-nefit-easy/commit/f70267d77c9103c2b501171a6f7f36613ef1e66d))

## [1.2.0](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v1.1.0...homeassistant-nefit-easy-v1.2.0) (2026-12-05)


### Features

* add Marketplace categories and connectivity to the manifest ([ae50eb3](https://github.com/RaimondB/homeassistant-nefit-easy/commit/ae50eb30ffdff980ac71c9576f2c51eb22c78bee))

## [1.1.0](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v1.0.1...homeassistant-nefit-easy-v1.1.0) (2026-12-05)


### Features

* ship brand images in the integration for HA and the Marketplace ([a6d5d64](https://github.com/RaimondB/homeassistant-nefit-easy/commit/a6d5d64c3310ea8440918fc76498c4c36267a788))
* ship brand images in the integration for HA and the Marketplace ([cb01560](https://github.com/RaimondB/homeassistant-nefit-easy/commit/cb015600be5c15263f8c3893e69b15eab685759d))

## [1.0.1](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v1.0.0...homeassistant-nefit-easy-v1.0.1) (2026-12-05)


### Bug Fixes

* **climate:** use the native temperature API of HA 2026.12 ([491847f](https://github.com/RaimondB/homeassistant-nefit-easy/commit/491847f9fd135d2a45c28f17dba933431844ab53))
* **climate:** use the native temperature API of HA 2026.12 ([64ea037](https://github.com/RaimondB/homeassistant-nefit-easy/commit/64ea037f02cbc4a822e3775f3b01e9503e21fa4c))

## [1.0.0](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v0.3.1...homeassistant-nefit-easy-v1.0.0) (2026-12-03)


### ⚠ BREAKING CHANGES

* Requires Home Assistant 2025.12.0 or later.

### Bug Fixes

* require Home Assistant 2025.12.0 or later ([3092940](https://github.com/RaimondB/homeassistant-nefit-easy/commit/3092940d73001ea5552dba5cdda8fbcb67b81ae7))

## [0.3.1](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v0.3.0...homeassistant-nefit-easy-v0.3.1) (2026-11-08)


### Bug Fixes

* **client:** keep the session when only the thermostat is silent ([624db83](https://github.com/RaimondB/homeassistant-nefit-easy/commit/624db83761c90a3b30a67ccb03a790133ad92d6b))
* **client:** log reconnects and failed attempts at WARNING ([2be4fd3](https://github.com/RaimondB/homeassistant-nefit-easy/commit/2be4fd31c65caa37d55bcb48b81181c49d59d870))
* **codes:** 0Y/0A are waiting states, not boiler faults ([ac47c55](https://github.com/RaimondB/homeassistant-nefit-easy/commit/ac47c55e5d2bd5f4f84856b001719828763a9a5c))
* **codes:** 0Y/0A are waiting states, not boiler faults ([8befdb4](https://github.com/RaimondB/homeassistant-nefit-easy/commit/8befdb4d5f517f6c22a046918bfca2a69a58dc67))
* **codes:** name 0Y/0A for what they are — the anti-short-cycle program ([0a0ae6e](https://github.com/RaimondB/homeassistant-nefit-easy/commit/0a0ae6eab4556f704e50cfb60ccbe76bd0fcfe5c))
* **deps:** Bump slixmpp from 1.15.0 to 1.16.0 ([#27](https://github.com/RaimondB/homeassistant-nefit-easy/issues/27)) ([fa2332d](https://github.com/RaimondB/homeassistant-nefit-easy/commit/fa2332da3dbad481afa86b53ada4cd8441aa8f2a))
* **deps:** relax the slixmpp pin and drop cryptography from the manifest ([c5f8985](https://github.com/RaimondB/homeassistant-nefit-easy/commit/c5f8985f6d8ba1e1991132e771fead18651b8e6d))
* **deps:** relax the slixmpp pin and drop cryptography from the manifest ([f1c00e7](https://github.com/RaimondB/homeassistant-nefit-easy/commit/f1c00e7f3ece133726a8ad1724da7aa9281032f3))
* **sensor:** drop the no-sensor pressure marker instead of reporting 25.5 bar ([0cd6d03](https://github.com/RaimondB/homeassistant-nefit-easy/commit/0cd6d033300c580bf4349ca6961cf27425b3c170))
* **statistics:** pass unit_class to async_add_external_statistics ([bf4c7cd](https://github.com/RaimondB/homeassistant-nefit-easy/commit/bf4c7cd7b0d9fdc2f5806d35fc402624eaba5c15))
* **statistics:** pass unit_class to async_add_external_statistics ([10f9561](https://github.com/RaimondB/homeassistant-nefit-easy/commit/10f9561aecf6bdfccb0303dd2883183aad65d5fd))
* **xmpp:** reconnect when the session drops or stops answering ([a335e5f](https://github.com/RaimondB/homeassistant-nefit-easy/commit/a335e5fea9a065e5e2bdc9427c525335280b2328))
* **xmpp:** reconnect when the session drops or stops answering ([325aec7](https://github.com/RaimondB/homeassistant-nefit-easy/commit/325aec71524eeb01967341f851bf207d77315ecf))
* **xmpp:** stop failed connects and space reconnects ([94388cd](https://github.com/RaimondB/homeassistant-nefit-easy/commit/94388cd4af12f38118a9be3c149a2c0277125bcf))


### Performance Improvements

* **coordinator:** poll uiStatus + display code, the rest on slow clocks ([244d407](https://github.com/RaimondB/homeassistant-nefit-easy/commit/244d4070236fca6c6962130f69e3b73aa544568d))

## [0.3.0](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v0.2.0...homeassistant-nefit-easy-v0.3.0) (2026-06-27)


### Features

* **gas:** defer gas-usage import to after-start; gap-fill missed days on restart ([4574173](https://github.com/RaimondB/homeassistant-nefit-easy/commit/4574173be45d59efd144c30f035c1b914b9bc530))

## [0.2.0](https://github.com/RaimondB/homeassistant-nefit-easy/compare/homeassistant-nefit-easy-v0.1.0...homeassistant-nefit-easy-v0.2.0) (2026-05-17)


### Features

* add app icon + refresh README status ([#25](https://github.com/RaimondB/homeassistant-nefit-easy/issues/25)) ([798d39e](https://github.com/RaimondB/homeassistant-nefit-easy/commit/798d39e4b8cda8d6df746beea69e5690335d2763))
* boiler status + problem from display code; drop block/lock/maint ([#19](https://github.com/RaimondB/homeassistant-nefit-easy/issues/19)) ([b1a69e0](https://github.com/RaimondB/homeassistant-nefit-easy/commit/b1a69e062950550e111406b074c8efc5f2456709))
* brands-compatible icon + logo assets ([#26](https://github.com/RaimondB/homeassistant-nefit-easy/issues/26)) ([cb0d1e9](https://github.com/RaimondB/homeassistant-nefit-easy/commit/cb0d1e978d4d3611407d526eb22d62fa867b1187))
* connection diagnostics + actionable error logging ([#11](https://github.com/RaimondB/homeassistant-nefit-easy/issues/11)) ([75c3147](https://github.com/RaimondB/homeassistant-nefit-easy/commit/75c3147ad5974809d2f70fbb5a7bfd0dc65f61ef))
* initial native Home Assistant Nefit/Bosch Easy integration ([9886432](https://github.com/RaimondB/homeassistant-nefit-easy/commit/9886432ac6938dbbe88464aa1d9f00311c13b80a))
* Phase 2 — switches, binary sensors, diagnostics ([#18](https://github.com/RaimondB/homeassistant-nefit-easy/issues/18)) ([44ea850](https://github.com/RaimondB/homeassistant-nefit-easy/commit/44ea850baafe2d545b77c3864ea228b5f7654929))
* Phase 3 — gas-usage history to HA long-term statistics ([#21](https://github.com/RaimondB/homeassistant-nefit-easy/issues/21)) ([4446014](https://github.com/RaimondB/homeassistant-nefit-easy/commit/44460146fed2ada94d51473a445ca30b53eac07b))
* separate program mode (manual/auto) from boiler indicator ([#16](https://github.com/RaimondB/homeassistant-nefit-easy/issues/16)) ([f32e62b](https://github.com/RaimondB/homeassistant-nefit-easy/commit/f32e62ba86ec658680364df84d024362ab7a7a85))


### Bug Fixes

* add debug logging to gas-usage import flow ([#23](https://github.com/RaimondB/homeassistant-nefit-easy/issues/23)) ([42cf153](https://github.com/RaimondB/homeassistant-nefit-easy/commit/42cf15377b24c4d67c9d3cc0ec7a60498359feac))
* add mean_type to StatisticMetaData for HA 2025+ compatibility ([#22](https://github.com/RaimondB/homeassistant-nefit-easy/issues/22)) ([044120e](https://github.com/RaimondB/homeassistant-nefit-easy/commit/044120e828d26299d2f1df0d9bf1658c4f4e6f71))
* align manifest slixmpp pin to 1.15.0 (matches requirements_test) ([9ea9bad](https://github.com/RaimondB/homeassistant-nefit-easy/commit/9ea9bade13adad6c23d5ae96ea1dbcaa632df652))
* bind slixmpp to HA's event loop (explicit loop injection) ([#13](https://github.com/RaimondB/homeassistant-nefit-easy/issues/13)) ([8f0cadf](https://github.com/RaimondB/homeassistant-nefit-easy/commit/8f0cadf8275f85eeafc03d8407d57b2be259998c))
* construct NefitClient off the event loop ([#10](https://github.com/RaimondB/homeassistant-nefit-easy/issues/10)) ([8f61f3d](https://github.com/RaimondB/homeassistant-nefit-easy/commit/8f61f3de6789a4774a8d39fad7dfe31a94b93c15))
* correct DeviceInfo import; add module import smoke test ([#9](https://github.com/RaimondB/homeassistant-nefit-easy/issues/9)) ([49ef746](https://github.com/RaimondB/homeassistant-nefit-easy/commit/49ef746c093ea74f49d781ead2d847083e1e14b5))
* **deps:** Bump slixmpp from 1.8.5 to 1.15.0 ([#4](https://github.com/RaimondB/homeassistant-nefit-easy/issues/4)) ([69ef624](https://github.com/RaimondB/homeassistant-nefit-easy/commit/69ef624876c938ca8e5695f6d9fd3b3547f2d0e4))
* force STARTTLS-only (slixmpp 1.15 direct-TLS regression) ([#14](https://github.com/RaimondB/homeassistant-nefit-easy/issues/14)) ([cd005ee](https://github.com/RaimondB/homeassistant-nefit-easy/commit/cd005eeccb0f14dc0b0c7fb894289995922ac0a6))
* gas import service works regardless of the config option ([#24](https://github.com/RaimondB/homeassistant-nefit-easy/issues/24)) ([af75f2b](https://github.com/RaimondB/homeassistant-nefit-easy/commit/af75f2bad02134dd9ec1c14f49e3980e2ef385d3))
* hassfest manifest key order and HACS validation ([40a641f](https://github.com/RaimondB/homeassistant-nefit-easy/commit/40a641f32585507be75db5bd580460542808a524))
* pin pytest-homeassistant-custom-component; drop cryptography pin ([#7](https://github.com/RaimondB/homeassistant-nefit-easy/issues/7)) ([c55413b](https://github.com/RaimondB/homeassistant-nefit-easy/commit/c55413baaef56aa58f4ab5134b3c17d7166ddcc0))
* working climate presets + cause_code-driven boiler_problem ([#20](https://github.com/RaimondB/homeassistant-nefit-easy/issues/20)) ([907ea63](https://github.com/RaimondB/homeassistant-nefit-easy/commit/907ea63b4ecea0f58ad1292bc61b36b341b2bc0b))
* working Nefit protocol client + standalone device probe ([#8](https://github.com/RaimondB/homeassistant-nefit-easy/issues/8)) ([a55d8b7](https://github.com/RaimondB/homeassistant-nefit-easy/commit/a55d8b750d2be6aadd932bea785f5a4a8a91ba7b))
* writes (PUT) — byte-identical bare stanza + set_temperature seq ([#15](https://github.com/RaimondB/homeassistant-nefit-easy/issues/15)) ([f994499](https://github.com/RaimondB/homeassistant-nefit-easy/commit/f9944999731c07ee016b6397178903ed4d39db5b))
