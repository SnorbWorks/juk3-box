# Virtual Jukebox — Development Plan

Sep 24, 2026 · the owner · updated Oct 19, 2026

## Status (Oct 22, 2026)

The jukebox runs as an appliance on the Pi 5: an iPhone plays through it with the Juk3box Helper app (AirPlay) or over Bluetooth, the library syncs to the Neon theme, the keypad and knob pick and queue, the whole cabinet's lights put on a show from the music, and the house's AirPlay speakers can play along. A new owner sets it up from a phone (the setup wizard, over the jukebox's own Wi-Fi), and it updates itself from signed releases.

| Phase | State |
| --- | --- |
| 0 Foundation, 1 Audio | Done, with whole-home audio (Oct 18) |
| 2a Pico input | Done: program 2.0, installed and updated by the setup wizard (Oct 21). Encoder detent tuning and the coin-return retrofit open |
| 2b jb-input | Done (Oct 21): any keypad or keyboard, learn mode, knob calibration, settle times. The gesture mapping isn't wired |
| 2c LED board | Done, all three chains with audio and at their caps. **Open: the level bar's strip 19-20 joint** (working now; reflow it) |
| 3 Phone link test | Answered |
| 4 Phone source | Bluetooth and the Helper app, one phone in charge at a time (Oct 20). Open: a second phone with a library; Bluetooth reliability in the cabinet |
| 5 Library | Done: exact artists and albums from the Helper app, borrowed by Bluetooth songs it also has (Oct 22); play counts and Most Played |
| 6 Core | Done. Reset clears a half-typed pick (checked Oct 22); holding it cancels a song |
| 6b Lights | Done, on the Pi 5's PIO driver (Oct 20). Arena show, drop on its kick, keypad back in the show on a Pi 5 (Oct 30). Light platform (Phase 11) released in v0.2.0 (Oct 30). The song-aware show (Phase 12) released in v0.3.0 (Oct 30); next, tuning with real songs on the cabinet |
| 7 UI platform | Done; Neon is the default (Oct 21) |
| 7b Admin, 7c Page builder | Done: setup wizard, Setup (name, Last.fm), Updates (Oct 22), Menus (was Settings), the cabinet's one name moving its address (Oct 21) |
| 8 Appliance | Services ride out the bus restarting, and the bus can always restart (Oct 22). Read-only system drive built for image cards (Oct 22; test on a fresh card with the image). Open, later: the live netwatch test, log rotation, cold boot under a minute, pull-the-plug tests |
| 9 Hard drive | Done (Oct 14) |

### Next (Oct 22, 2026)

0. **The Rock-Ola 440 joins as a Juk3box (Dec 15; owner).** Direction and the ordered next steps are in [Record Source — Plan.md](docs/Record%20Source%20—%20Plan.md), "Direction and next steps". In short: records are ordinary songs once learned (the magazine slot is only for fetching), mixed with every other source and browsable by genre, artist, album, decade or source; jb-source-records and the Pico protections are built and installed before the 440 ever runs the setup wizard; the hybrid Pi (now a Pi 5 4 GB) is the testing ground until a merge and a clean install. Platform work it needs: sources declared in `module.json` instead of hard-coded, no-pause sources, owner-editable LED layouts, the HiFiBerry DAC+ADC Pro. **Next:** the keypad test on the hybrid Pi (PCF8575, key map).
0. **v0.4.14: thumbs up and thumbs down (Dec 24; owner: "make it a thumbs up and thumbs down, then songs with a thumbs down automatically skip or dont get added to the cue").** Owner's choices: a keypad pick of a thumbs-down song still plays; Thumbs down on the playing song skips it at once; undo on the card (press the lit thumb again) and in an admin list. The Now Playing card's Favorite became **Thumbs up** (same `favorite` mark and stop, so older themes keep working) beside a new **Thumbs down** (`thumbs-down` stop and icon); both only for library songs (`rateable`). jb-library: `disliked` column, `set_thumbs` (one or the other), command `thumbs` (`favorite` still accepted), `thumbs_down` in the tracks snapshot. jb-core: `Queue.thumbs_down()` (title + artist, title alone for picks with no artist), shuffle draws none, `select_album` leaves them out (tagged `via: album`), and a thumbs down given later drops them from the shuffle picks and queued album songs (`drop_thumbs_down`); single picks stay. The card's Thumbs down sends jb-core `skip` (`by: "thumbs-down"`). Admin: new **Thumbs Down** page (`/api/thumbs-down`, `/clear`). Tests: jb_library (2), jb_core (3), jb_admin (1). **Next:** on the cabinet, thumbs down a playing song (it skips), check it's on the admin page and never comes up in shuffle; clear it there.
0. **v0.4.13 also: real characters (Dec 20; owner: "those are way too rudamentary. we need real good graphics. reach out to gemini ... and add skiiers, cross country and downhill...even a snowmobile! that run around and tear up the snow").** Six sprite strips drawn by `gemini-3-pro-image` (key in `~/.config/gemini/key`, owner's): plow (4 frames, beacon flashing), snow blower man (8), skater (8), cross-country skier (8), downhill skier (4), snowmobile (4); `tools/snow-art/` (prompts, generate.py, cut.py: magenta keyed out with spill removed, frames lined up by width or height and centre of mass) makes `engine/snow/*.webp` + `sprites.json` (~600 KB). snow.js: the old vector drawings are gone; `Rider` rides the surface with real air time (gravity, takeoff off crests, `pop` 2.4 downhill / 2.8 sled), leans with the slope; downhill carves and the sled digs ruts (`dig`) with a rooster tail, both land in a `burst`. Visitors: skater any time, xc with some snow, downhill + sled (x2 weight) with drifts. effects.js loads the sprites (onload, not img.decode: headless virtual time never resolves decode). **Next:** watch them on the cabinet; cost while one goes by.
0. **v0.4.13 + Holiday Lights 1.3: deep snow, cleared for whoever comes (Dec 20; owner: "id like the snow to be able to REALLY pile up too. to even cover like 1/2 the screen. if the snow is that deep, while idle, and then someone touches the scroll wheel, that should trigger the snow clearing animation").** Depth 10 = half the screen (5 is still 11%); past 5 no timed clearing, only `Snow.wake()` (effects.js: the store's `activity`, knob or keypad, after 60 s quiet, snow at least 8% of the screen: plow or blower at 1.7x speed) or 8 minutes sat full. **Next:** on the cabinet, set depth 10, wait, turn the knob.
0. **v0.4.12: a real blizzard (Dec 20; owner: "id like the blizzard to REALLY be a blizzard. even at the highest settings the snow does[n't] fall very fast or very heavy").** Density is now exponential (1,600 flakes at 10, was 320), speed up to 3.75x (was 1.6x), wind past 3 blows steadily one way with gusts (was only swinging both ways), fast flakes are streaks, a white haze (the layer's background) thickens with heavy snow and gusts, heavy snow fills the ground faster (it filled slower before). More than 450 flakes: the sky is erased whole. Wind's push on the ground capped. **Next:** measure the cabinet at the blizzard settings.
0. **v0.4.10 + v0.4.11 + Holiday Lights 1.2: the snow's cost, and the owner's knobs (Dec 20).** On the cabinet the v0.4.9 snow cost the kiosk about 35% of a core (78% with it, 43% without; renderer ~50%, GPU process ~27%), not the 5% the headless timing showed: the browser hands the whole 1920x1080 canvas to the GPU every frame. v0.4.10 draws the sky at half resolution, scaled up (`SKY_SCALE` in effects.js). Owner then: "I would like to be able to turn up or down how much snow is falling, how fast its falling, how big the snowflakes are or mixed big and small, wind speed, how deep the snow can accumulate". v0.4.11: **sliders** for any module's number setting (`"slider": true`, `ends`; admin modules.js, checked in check_manifest); the snow message carries `density`, `speed`, `size`, `wind`, `depth` (`Snow.setTune`, live, no restart; `amount` kept for v0.4.9/10 cabinets); depth 0 = nothing piles up (no plow, the skater on the bottom); drifts' settling sweeps both ways and the wind no longer combs the surface (a spike and a sawtooth at depth 10). Holiday Lights 1.2.0: How much snow, How fast it falls, Snowflakes (small / big and small / big), Wind, How deep it piles up, More when it snows outside (+3). Measured on the cabinet at v0.4.11: the kiosk 63% of a core with snow, 41% without (snow about 23%, was 35%); Holiday Lights 1.2.1 (only the Pi 4 cost text) installed via the admin API, cabinet on v0.4.11. **Next:** the owner tries the sliders; if the cost matters later, 24 fps or a smaller sky.
0. **v0.4.9 + Holiday Lights 1.1: snow on the screen (Dec 20; owner: "a winter snowfall overlay on top of the kiosk ... snow accumulating on the bottom of the screen, with real gravity physics ... a snow plow could come by and get rid of it. or a guy with a snow blower ... fun ice skater animations"; "always. not just idle").** New platform piece, **screen effects** ([installed-modules.md](docs/contracts/installed-modules.md), Screen effects): the engine draws them (`engine/js/effects.js`, layer `#jb-effects` at z-index 8, over the page, under popups, no touches); a module asks in its manifest (`"screen": {"effects": ["snow"]}`, checked by `module_blocks.check_screen`, shown in the install review, passed to the kiosk as `theme.screen_effects`) and turns one on with a retained `jukebox/<id>/screen/effect`, honoured only while its heartbeat is fresh (20 s). **Snow** (`engine/js/snow.js`): flakes in three depths under gravity to a size-based terminal speed, with shifting gusty wind and sway; a ground heightmap (6 px columns) fed by landing flakes, weighted humps, angle of repose and a little wind drift make drifts, filling to 11% of the screen in about 14 minutes; every 9 to 20 minutes (or when deep) a snow plow pushes a mound off-screen or a man with a snow blower throws an arc of snow; every 3 to 8 minutes a skater glides on the drifts, with a jump or a spin. Measured in the Pi 5's Chromium: 1.6 ms a frame at 30 fps (5% of a core), 3.5 ms while the plow crosses (the sky erases only where flakes were; the ground strip is redrawn 4 times a second unless someone's going by; the first version wiped the whole screen and cost 5.6 ms). Paused while the screen sleeps. **Holiday Lights 1.1.0:** `main.py` now publishes the snow in season (day after Thanksgiving to Jan 1), all the time, not only idle; settings Snow on the screen (on), How much snow, Heavier when it snows outside (Weather's code 71-86: heavy); `boards.pi4` not suggested. Tests in `test_modules.py` (2). **Next:** Update now to v0.4.9, upload `Holiday Lights 1.1.0.zip` (Modules), watch the snow for a while on the cabinet; check top for the kiosk's real cost.
0. **v0.4.7 + Holiday Lights 1.0: Christmas light shows (Dec 20; owner: "a new christmas/winter holiday themed set of light show modules"; chose all four ideas, playing for holiday songs + idle).** Show files can only use the engine's scenes, so the set is two parts. **Engine (v0.4.7):** new scenes in `services/jb_lights/show/holiday.py`: `bulbs` (C9 string lights: twinkle / chase every third / all on stepping), `snow` (falling flakes on the panel, a drift on the floor, snow piles as the spectrum on the bar), `candycane` (slanted stripes rolling across the whole cabinet), `tree` (upper panel: tree, ornaments, the star in the top marquee bulbs, a garland in the chorus), `hearth` (floor embers, low flames and sparks on the bar, its own fire colours); keypad `bulbs` and `candycane`. **Occasion shows:** new show fields `fits.titles` and `fits.tags_only`: such a show plays only for songs with one of its tags or title words, and for those it beats every show but a pinned one (`plan.occasion`, `Library.occasion`; the director passes the title). On the cabinet 16 songs carry "christmas"/"xmas"/"holiday" tags; title words catch untagged ones. **Module `modules/jb-holiday` 1.0.0** (heartbeat-only program, 2% CPU, 48 MB): String Lights, Snowfall, Candy Cane, Fireplace & Tree, and the idle look "holiday" (tree + hearth, now and then bulbs). Checked with the preview engine (contact sheets of each show); each scene costs less than Fever to draw. Tests `test_holiday.py` (14). **Next:** after Update now, install the module (zip from `modules/jb-holiday`), choose Light Show › Idle: Holiday, play a Christmas song and a non-Christmas one. **v0.4.8 (same day; owner: "christmas lights shouldnt be on the idle durring the 4th of july ... after thanksgiving to the 1st of january"):** idle shows can have a `season` (`styles.in_season`, `Library.idle_show`); Holiday's is the day after Thanksgiving to Jan 1, so the module can stay installed all year: out of season the idle look is the city again. Christmas songs still get their holiday shows whenever they play.
0. **v0.4.6: the jukebox opens the app on the Apple TV (Dec 14; owner: "the apple tv isnt showing up as connected", then "it should take over").** The Dec 13 settings fix kept the Apple TV awake, but its app still went quiet: the cabinet's log showed the Apple TV app's last connection Dec 13 2:42 PM, and on Dec 14 the app was running on the TV (devicectl) yet made no connection attempts at all; tvOS had frozen it (its retry timer doesn't run while frozen). Tried live from the cabinet with pyatv: opening Settings on the Apple TV dropped the app at once (an Apple Music request then tried the Bluetooth wake, useless for a TV, and failed after 20 s); opening Juk3box over the Companion protocol brought it back connected in about 1 s. **Built** (`services/jb_source_helper/tv.py`): the cabinet opens the app (waking the Apple TV if asleep, taking over the screen, owner's choice) when the Apple TV becomes the source and whenever a pick, pause/resume or Apple Music request needs it (`session_for`); it never reopens it just because it closed. One-time pairing in the admin, Sources > App, "Let the jukebox open the app" (a code on the TV). A paired Apple TV always counts as reachable. pyatv 0.18.0 added to the Python packages, srptools held at 1.0.1 (2.x breaks pyatv's pairing). Contract: helper-protocol.md "Opening the app on an Apple TV"; tests `test_tv.py` (8). The cabinet was paired by hand during the test (the Apple TV lists it as "Juk3box"); its credentials were put in the helper's `apple-tv.json` so no second pairing is needed. **Next:** after Update now, choose the Apple TV as the source with the app closed on it: the app should open and sync; open another app on the TV, then pull an Apple Music list on the cabinet: Juk3box should come back to the front. Also seen Dec 14: the Apple TV app's speaker was the TV's HDMI, not Juk3box ("isn't sending AirPlay to the jukebox"): picks play on the TV until Juk3box is chosen on the Apple TV.
0. **Apple TV as an always-on source (Dec 13; owner: it only worked with the TV on, wants "an always on media hub").** Cause: turning the TV off sends HDMI-CEC standby, the Apple TV sleeps, tvOS stops the Juk3box TV app and its WebSocket closes, so picks end as `no_answer` (tvOS has no background BLE wake like the iPhone's). **Fixed by settings, confirmed by the owner:** on the Apple TV, Settings › Remotes and Devices › Control TVs and Receivers: Off, and Settings › General › Sleep After: Never, with the Juk3box app left open. Still open: if another app is opened on the Apple TV or the power blinks, the app is closed and nothing reopens it. Proposed next (not built): the cabinet wakes the Apple TV and launches the app over the network (pyatv, Companion protocol, one-time PIN pairing) when a pick needs it. Owner to decide what happens when someone is watching something else on that Apple TV (take over / ask first / wait).
0. **v0.4.4: the volume stops jumping back to 20% (Nov 25; owner: "its been randomly resetting its volume").** Cause: the owner plays from the app (AirPlay), but the iPhone stays paired over Bluetooth and iOS reconnects that link on its own, every few minutes in the cabinet (73 reconnects on Nov 23, 93 on Nov 22). jb-audio treated each one as a phone connecting and applied the 20%-on-connect rule (2eda058), because a drop cleared the remembered phone. **Fix** (`services/jb_audio`): a drop keeps the phone with a `left` time; the same phone back within `REJOIN_S` (10 min) keeps the volume; and while jb-core's source is the app ("helper") a Bluetooth connect never touches the volume. Tests: `test_phone_volume.py`. **Next:** after Update now, the owner plays from the app and turns it up; the volume should stay put. Still open: why the iPhone's Bluetooth keeps dropping in the cabinet (Wi-Fi/BT share one radio on the Pi 5). Also seen: airplay_match had been pushed to 2.3, which pins the Inside zone at 100% from a cabinet level of 43%.
0. **v0.4.3: the jukebox confirms which device sends it AirPlay (Nov 17; for the Apple TV's Speaker check; owner: "it needs to be accurate not just ok").** v0.4.2 worked end to end: the Apple TV app (Helper repo, now a polished TV Home, not just a test screen) plays picks through the cabinet over AirPlay 2, after the app moved to MusicKit's SystemMusicPlayer on tvOS (the application player's songs timed out in RemotePlayerService). But the app's Speaker check stayed orange: tvOS reports every AirPlay output as just "AirPlay" (an iPhone says "Juk3box"), so the app can't tell which speaker it's sending to. **Built:** `services/jb_source_helper/speaker.py` reads the AirPlay receiver's connections (`/proc/net/tcp{,6}`, port 7000, or 5000 for classic) and matches each app's WebSocket to them by address or by the hardware address in the neighbour table (`ip -j neigh`): the Apple TV's app connects over IPv4, its AirPlay over IPv6. The helper's `hello` adds the `speaker` feature; apps that ask get a `speaker` `{ "airplay": bool }` command after `welcome` and on every change (checked every 2 s). Contract: helper-protocol.md "The speaker check". Tried live on the cabinet before the release: the Apple TV's app (10.0.0.106) and its AirPlay connection (an IPv6 address) matched by MAC. Tests: `test_speaker.py` (8). **Next:** after Update now, the Apple TV's Speaker check goes green with Juk3box chosen, and turns orange ("another AirPlay speaker") when the TV picks something else; check that the AirPlay connection closes when it does.
0. **v0.4.2: the AirPlay receiver is AirPlay 2 (Nov 16; for the Apple TV as a source).** The owner's idea: run the Juk3box Helper on an Apple TV. A tvOS test build (`TVApp/`, target `Juk3boxTV` in the Helper repo, not for the App Store) installed on the Master Bedroom Apple TV paired, synced its library (797 songs, 2 playlists, 3 s) and played a pick on the TV's own speakers; sent to the jukebox's AirPlay speaker every pick was cancelled after ~9 s (`MPMusicPlayerControllerErrorDomain` 6). Cause: Raspberry Pi OS's `shairport-sync` is classic AirPlay only (the AirPlay 2 build was put off "for the Pi 5" and never done); an iPhone plays to classic, the Apple TV doesn't. **Built:** `deploy/airplay/` now ships Shairport Sync 5.6.3 with AirPlay 2 and NQPTP 1.2.9, built on the cabinet like `deploy/bluez` (release tarballs + `build.sh` + README); `jb-nqptp.service` (admin, `CAP_NET_BIND_SERVICE`); `jb-airplay` chooses AirPlay 2 or falls back to classic (chosen classic via `jb-setupctl airplay classic`, an AirPlay 2 failure since boot, NQPTP not running, or a missing library); `shairport-sync-ap2.conf` (v5 names: `pulseaudio` section, session_timeout ≥ 60). The admin's Updates › What's inside lists it and notes a newer Shairport Sync release (jb-update's check), which still only arrives in a tested Juk3box release (owner, Nov 16). Config checked on the cabinet (reads clean, PulseAudio output). **Not yet tested end to end** (the cabinet has no root outside an update): after v0.4.2 is on, check `journalctl -u jb-airplay | grep jb-airplay:` says AirPlay 2, an iPhone pick still plays (and whole-home still works), then the Apple TV test app plays to Juk3box. If AirPlay 2 misbehaves: `jb-setupctl airplay classic`.
0. **Four bold light shows: Flames, Strobe, Saturday Night Fever, Infinity (Nov 9; released in v0.3.9; owner: "the pallet of almost all of the light shows is very pastel and light. i want more solid bold strong colors… very strong, solid colors at 85+%").** New scenes in `show/bold.py`, drawn on every part from the shared cabinet picture so each reads as one thing across the machine; the keypad gets a new `solid` scene. **Flames** (rock, pop; follows the snare like the rock shows): the footlights a bed of fire flaring on the beat, the level bar flames rising with the music, the upper panel tongues of flame wavering up from its bottom edge, higher on the beat and in big parts; deep red to yellow, never white. **Strobe** (edm, bass): the upper panel a new solid colour each step with black between, the level bar answering on the off-step, the floor in five blocks; big parts split the panel into halves that take turns; calm parts hold solid colours. **Every area flashes at most 3 times a second** (`bold.MAX_HZ`; tested across 70-200 bpm at half/normal/double pace). **Saturday Night Fever** (soul, pop, oldies; 70s/80s): a rig at the top throws solid beams down and across, sweeping, with a soft haze at the edges (one rig of 6 beams; two rigs in big parts, like the DJ photo); where each beam lands, the footlights light a solid pool of its colour, black between, following the sweep; the level bar shows the pools up close as gobo patterns (dots of two colours inside a rim of a third). **Infinity** (oldies, soul, pop; 50s-70s): the infinity mirror of a 70s dance floor and an AMI's lower panel; rectangular rings of solid colour going in and in on the upper panel, falling toward the middle (a ring a bar when calm, every other step, every step in big parts); the floor and the bar are rows of infinity tiles, each its own colour, changing every other step. **Why the old shows look pastel (measured):** they mix colours in RGB (`along()`, `lerp`) — hot pink to cyan passes through grey lavender — and mix toward white (crash splashes, starfield, beams near the rig, big-section lift); in the preview engine 34-47% of Disco's lit pixels and 70-91% of Pop's are under 85% saturation. The bold scenes push every colour to ≥90% saturation (`vivid()`), mix by hue (`hue_mix()`), never toward white, and the four shows turn off white flashes and splashes (`strobe: 0`, `crash: none`): **98-99% average saturation, ~1% of lit pixels under 85%** (those are the keypad's white-filtered keys). `tests/test_bold.py` (65 tests: strong colour on every part in every tier even from a pastel palette, the 3 Hz cap, the keypad, the beams landing where they point); show-count/rotation tests updated. Still failing from before (v0.3.7's colour pass, not these): `test_dark_with_a_few_blue_sparkles`, `test_the_bar_idles_on_colour_stripes…`, `test_the_show_that_fits_the_song_is_chosen`, `test_a_song_keeps_one_colour_family…`, and in jb_admin three updater tests. Next: watch them on the cabinet (admin › Light Show previews all four), tune; then consider the same vivid/hue mixing for the older shows.
0. **v0.3.9: an install can never reboot-loop the cabinet, plus four bold light shows (Nov 9; owner: the cabinet "was stuck in a reboot loop trying to install. that shouldnt happen").** The night v0.3.8 came out (07:55 UTC Nov 9), GitHub was answering with timeouts and 504s (05:59-09:09 UTC, githubstatus "Increased timeouts due to surge in anonymous users"), and the cabinet looped. **Confirmed from the cabinet's journal:** 18 starts between 23:59 and 00:08 PST (Nov 8-9), each `jb-update-resume` ending "Couldn't download the update: HTTP Error 504: Gateway Time-out" with `"available": true`, each next `jb-update-boot` queuing it again; it stopped only when latest.json went back to v0.3.7 (v0.3.8 set to pre-release). The code has the loop: (1) `auto` only *checks* while protected; the download happens in `resume`, after the restart, so the unprotected start depends on the network. (2) `check()` failing keeps the old `available: true` (`state()` merges), and `_apply()`'s failed download leaves it true too. (3) `resume` re-protects and reboots, `boot_run()` sees `available: true` in the saved state and restarts to install again — around and around until GitHub answered. The same loop is there for a **release that rolls back** (`_apply` sets `available=True` on rollback, so every start retries it — forever) and for an **OS security fix apt won't install** (it stays in `os.security`, so `pending_verbs()` re-queues it every start). The docstring's "the install itself clears the queued state, so this can't loop" only holds when the install succeeds. **Built (deploy/jb-update):** (a) **staged**: on a protected system `stage()` downloads, verifies and unpacks the new version to `DIR/staged` (on /data) *before* `restart_to_install`; no download, no restart (the nightly run tries again). `_apply` on the unprotected start installs the staged copy with no network (no `check()`), and `boot`'s `pending_verbs` only queues an update that's staged. (b) **tries**: `count_restart` bumps a per-target counter (`attempts.json`: the version, or the exact set of OS security fixes); `held()` keeps `auto` and `boot` from restarting for one tried `MAX_TRIES` (2) times, and the state says "Tried to install it 2 times … on hold. Update now tries again." (c) **the brake**: at most `MAX_RESTARTS` (3) restarts to install in 30 minutes (`restarts.json`), whatever for; past it, "Updates are paused…". The owner's Update now (`jb-update apply` / `os-apply`) calls `forgive()`, clearing both. (d) every exit from `resume` still re-protects and restarts exactly once. Not covered: an OS security install still needs the network at the install start (apt), but it's bounded by (b) and (c). Tests: a 504 on every download (nightly and every start) never restarts; the start after the restart installs the staged copy with `check()` forbidden; two tries then held, Update now and a newer release try again; the brake stops a run of restarts for different things. Also fixed two stale test_rootfs tests (the kiosk notice and apt refresh calls). **Caveat (as v0.3.6):** v0.3.9 installs through v0.3.8's `resume`, so it guards the updates after it, not its own install; install it while GitHub is healthy. **Also in v0.3.9: the four bold light shows below.**
0. **v0.3.7: colour for the light show, and the first real test of v0.3.6 (Nov 8; owner: "it stays VERY blue or white, and quite pastel. i want color. the footlights especially… more 70s themed, strong color and flashy").** The footlights were the clearest miss: the Arena show (metal/edm/bass — a lot of party music) was hard-coded blue in `arena.py`, and it was the only user of the blue "arena" footlight scene. Now `arena.py` takes its colours from the song's palette (`cues.palette`) — the sparkles, the footlight bands and the drop's break-up — keeping the motion and the white drop-flash the owner liked; only the keypad stays blue (it sits behind the cabinet's blue filters). `arena.json` goes from one blue palette to four vivid ones. Two new 70s shows: **Disco** (saturated hot-pink/gold/cyan mirror-ball chase, for soul/pop/oldies) and **Funk** (warm orange/gold/magenta boogie, for soul), both fitting 70s-era, groovy, danceable songs. **Pop** loses its pastels for vivid hot-pink/electric-blue/gold. And the thing the owner asked for across the board — "while we do have a genre colour theme, maybe between songs the colour still changes up": `plan.py` now keeps at least the two warmth-closest palettes in the running (was collapsing to one for a strongly-moody or -bright song), so the song's seed varies the colour song to song while the genre theme holds. The crossfades between looks (which the owner loves) are untouched. Verified on the cabinet with the real preview engine (no hardware needed — it's the admin Light Show renderer): all 19 shows render clean; Arena dropped from ~all-blue to **4% blue**, Disco and Funk **0%**, Pop **7%** (Moody stays moody at 27%, by design, but now alternates); each show gives three distinct palettes across six songs. **This update is also the first real test of v0.3.6** — it installs through the now-fixed resume (should re-protect and come back with no freeze), and the kiosk should show the "Installing update" screen during the restart (v0.3.6's launcher is on the cabinet now). Next: the owner runs it, watches for a clean install + the kiosk screen + colourful lights, and we tune the palettes live.
0. **v0.3.6: the update that froze the cabinet, and a kiosk screen for it (Nov 8).** Installing v0.3.5 wedged the whole cabinet — the kiosk showed Chrome's "This site can't be reached" (127.0.0.1) and the admin stuck on "restart the jukebox" — for ~14 minutes until a reboot. Cause: `jb-update resume` (the unprotected boot that installs what a protected system queued) calls `apply()`, which ran a **synchronous `systemctl restart` of all the jb-* services from inside `jb-update-resume.service`**. That service is ordered before `multi-user.target`, so the boot waits on it; the restart's start jobs wait on the boot; nobody moves. v0.3.5 was the first install to run this path (v0.3.4 landed via the old updater), so it was latent until now. **Fix:** when a reboot follows (the resume path always re-protects and reboots), `apply()` skips the in-place restart and the start check — the reboot starts every service fresh on the new version. The direct path (Update now on an already-unprotected system) still restarts and rolls back in place, where it's safe. Because `/usr/local/sbin/jb-update` is the *installed* copy, the running resume is the old version's, so this fix can't save its own install — v0.3.6 goes on the cabinet through the unprotected path (protection off, install, protection on), and protects every update after. **Also in it: the kiosk shows an update screen instead of the browser error.** A local hold page (`deploy/kiosk/booting.html`, needs no server, so it rides out the restarts) that waits for jb-ui and goes there the instant it answers; `kiosk-chromium.sh` opens it when jb-ui is down, saying "Installing update" when jb-update left its marker (`kiosk.json` on the data partition, since the retained MQTT notice doesn't survive a protected reboot) or "Starting up" otherwise. Both states and the wait-then-redirect were checked in a browser. Like the Update-now button before it, the kiosk change first shows on the update *after* v0.3.6 (the launcher that runs during an install is still the old one). Next: `jb-update auto` back on once v0.3.6 is protected on the cabinet; then the next real update is the test of both.
0. **v0.3.5: Sharing — the app owns the jukebox, Bluetooth is for guests (Nov 8; owner: the Bluetooth-vs-app handover was "wonky").** The app phone is the jukebox's own path (Wi-Fi control, AirPlay audio, BLE wake); Bluetooth is how a guest plays. A **Sharing** toggle on the admin Sources page (`/api/sources/sharing` → jb-core) decides whether a guest can take the jukebox. **Off (the default): a Bluetooth guest never holds it** — only the app phones arbitrate; a guest connects and plays nothing, and is never even offered the switch. **On: a guest joins in, offered not forced** — exactly the old behaviour. jb-core owns arbitration, so it owns the setting: `phone_choice.py` gates every path through `_eligible` (a phone arriving, `_latest`, `use`, `restore`), and `set_sharing` hands a guest's jukebox to the latest app phone (or nobody) the moment Sharing goes off, and lets a waiting guest take an unheld jukebox when it goes on. jb-core persists it (`/var/lib/juk3-box/sharing.json`, `write_atomic`) and republishes retained `jukebox/jb-core/sharing`; the admin mirrors that into Sources, where a blocked guest shows "Sharing off" in place of a Use button, under the new Sharing card. 14 phone_choice tests pass (7 new: a guest locked out with Sharing off, app phones still arbitrating among themselves, `use` refusing a guest, turning Sharing off handing the jukebox to the app or clearing it, turning it on letting a waiting guest in, the same-value no-op). Next: the cabinet takes v0.3.5 — with Sharing off, connect a guest phone over Bluetooth (it should play nothing and never grab the jukebox while an app phone has it), then turn Sharing on and confirm the cabinet offers the switch.
0. **v0.3.3: the phone's songs ready at once (Nov 1; owner: the connect overlay "takes a few minutes… originally the library update took only like 20 seconds at most").** Measured cause: BlueZ (5.66 to upstream master) sends a malformed GetTotalNumberOfItems after every folder change (11 bytes declared, 7 sent, the spec's 1). An iPhone never answers it, so the next browsing step waits out BlueZ's 10 s timeout (10.15 s against 0.03 s), more than 20 s just to reach Songs. Two fixes. (1) The jukebox keeps each phone's song list (`jb_source_phone/songs.py`, `/var/lib/juk3-box/phone-songs`) and shows it at once on a reconnect: overlay up 0.8 s, live at 13:49. It checks the list behind that (5 songs spot-checked); a pick made meanwhile waits for the check. A first connect reads in chunks of 100 with "Reading your songs… N of M" (911 songs in 32.8 s; the owner liked the counter). (2) `deploy/bluez`: Raspberry Pi OS's bluetoothd, rebuilt with two AVRCP patches: the one-byte command, and no count request after ChangePath or SetBrowsedPlayer, whose responses already carry the count. Same build otherwise (strings, libraries, plugins). `jb-bluetoothd` starts it only on the BlueZ it was built from. The system's own runs instead after a failure (until the next start) or after `jb-setupctl bluez stock`. It couldn't be tried on the cabinet first: admin's sudo is locked on the v0.1.9 card, so the release is the test. Also in it: Bluetooth songs borrow the app's looked-up genre (the genre lookups now cover the Helper's songs); jb-crawl waits for queued picks; jb-core starts the pick when a phone song stops at its end; the overlay is only for the phone that has the jukebox; `tools/check_updates.py` watches Raspberry Pi OS's bluez. Next: after the update, connect the phone and check `journalctl -u bluetooth | grep jb-bluetoothd` and jb-source-phone's "browsing: into Songs … in Xs" (was about 11 s). Then report the bug upstream (the owner sends it).
0. **v0.3.2: never two updates at once (Oct 31).** On the cabinet, the nightly run's catch-up started in the middle of v0.3.1's install after the restart to install. It was harmless: it came after the new code was in. A little earlier and both would have installed over the same files. The nightly run now waits for that install (`After=jb-update-resume.service`; that start's restart cancels it). It also leaves its turn to the next night while Update now, a Raspberry Pi OS install or that install is under way. jb-setupctl's "already updating" never saw the nightly run: a oneshot unit is "activating" while it runs, which `systemctl is-active` doesn't count. It now sees it, and that install too. This takes effect from the update after v0.3.2 (the update to it runs under the old rules). Noted, not changed: a protected system forgets the timer's last run when it restarts, so the nightly run also comes within the hour after nearly every start.
0. **v0.3.1: Update now says what it's doing (Oct 30; owner: "no indication that the update is happening").** Pressed, the button becomes the step under way (Starting…, Restarting to install…, Downloading update…, Checking update…, Installing now…, Restarting…, Finishing up…), the steps tick off below it, and the page follows the update through its restarts by itself, then says "Updated to vX". jb-update dates each step (`phase_at`), says "to install" before it restarts, and ends a protected install on "protecting"; the admin takes a step from before the last restart as over, and says "starting" between the button and jb-update's first step. The Raspberry Pi OS install buttons do the same. Tried on the Mac against a simulated jb-update (protected, unprotected, nothing to install). The first update that shows it is the one *from* v0.3.1 (the update to it runs the old page). The cabinet went from v0.1.9 to v0.3.0 at 23:34 on Oct 30. It took v0.3.1 at 00:34 on Oct 31, from the nightly run's catch-up 50 minutes after its 23:42 start, and was protected again.
0. **The song-aware light show: released as v0.3.0 (Oct 30).** See [Phase 12](#phase-12-song-aware-light-show-v030): listen, understand (the feel, the song map), plan (the choreographer), perform. Next: the cabinet takes v0.3.0; play real songs and tune.
0. **The light platform, for v0.2.0 (started Oct 30; owner: all of it in one release).** See [Phase 11](#phase-11-light-platform-v020). Build order: fixtures, show files, the lights-input contract, the engine's layers and safety, the admin Light Show tab (with Preview), Weather as the first input, then release. Arena and the drop fixes (7183bd3) ship with it. Also in v0.2.0: the v0.1.9 Bluetooth-sync fix (item 1, Oct 28).
1. **The card image: fresh-card test (in progress, Oct 22 evening).** v0.1.0 tried on a 1 GB Pi 4 (named juk3box2):
   - Worked: first start made the data partition; setup ran; the name held; SSH closed; the analyzer suggestion turned it off; the knob and the video ran smoothly while unprotected.
   - **Bug (open): with protection on, /data isn't mounted.** Admin › Updates said data: false, and the log from the protected start was gone after a power cut. Without /data the overflow swap is missing too, and the 1 GB Pi 4 starved (glitchy video, dead knob, admin unreachable). overlayroot's fstab rewrite (recurse=0) should keep our lines as they are, so the cause isn't known yet. Protection was turned off again on that card.
   - Fixed (94eea5e): an unticked "background video" suggestion now gets the theme's still picture (setup only acted on modules before).
   - Added (32acdfc): Admin › Updates › Remote access (SSH), a switch plus a public key, so a test card can be looked into. On an image card the admin account has no password, so SSH gives no sudo.
   - v0.1.1 (both of the above) tagged and building. Next: flash it on the Pi 4, set up, SSH on with the dev key, protection on, restart, then read `findmnt`, `/etc/fstab`, `/media/root-ro/etc/fstab` and `journalctl -b` to find why /data doesn't mount. Then the rest of the checklist: a rename and a module install surviving a restart, an OS update restarting to install and back.
   - v0.1.1 on the Pi 4 (Oct 22 evening): the name didn't take; every step after Name pointed at juk3box.local, the Pi 5's address (the address only moved at Finish, as in v0.1.0). **Fixed for v0.1.2:** the Name step moves the address at once and the page follows it there, signed in by a one-time pass (/api/handoff); a new card names itself juk3box-XXXX from its serial at the first start (jb-rootfs), so it never takes another jukebox's address.
   - **v0.1.2 released and downloaded (Oct 22, ~19:00), not yet tested.** Image: ~/Downloads/juk3box-v0.1.2/juk3box-v0.1.2.img.xz on the Mac (sha256 38d86886…7193, matches the release). **Pick up here:** flash it on the Pi 4 and run setup. Check: (1) before naming, the hotspot and address are juk3box-XXXX (same four characters); (2) saving the name shows "Moving to NAME.local" and carries on there signed in (opened by 10.42.0.1, it stays put); (3) the Wi-Fi step's address is NAME.local; (4) the QR code test below; (5) then Admin › Updates › Remote access (SSH) on with the dev key (~/.ssh/sidecar_ed25519.pub), protection on, restart, and read `findmnt`, `/etc/fstab`, `/media/root-ro/etc/fstab`, `journalctl -b` for the /data bug. Already ruled out: overlayroot 0.18 (recurse=0) copies non-root fstab lines through unchanged.
   - **Oct 25: the /data bug found and fixed (v0.1.2 on the Pi 4, named juk3box3).** Not overlayroot at all: on the first start `sfdisk --append ',,L'` took the first free space, the 7 MiB gap *before* the boot partition (sectors 2048-16383), so jbdata was 7 MiB. mkfs and mount worked, then the 512 MiB overflow swap hit "No space left", so make-data stopped before writing the fstab lines or clearing its flag. /data stayed mounted for that session, so Finish's switch saw data: true and turned protection on; at the protected start nothing mounts /data, and make-data runs again and dies on `lsblk overlayroot`. Fix: the data partition starts right after the system's (`data_start`, 1 MiB aligned), make-data refuses a partition 3 placed before the system, and the switch refuses protection while the first-start flag is still there. Cards made from v0.1.0-v0.1.2 need flashing again. **Next:** release v0.1.3, flash the Pi 4, and check jbdata fills the card, `findmnt /data` before and after protection, then the rest of the checklist below.
   - **Oct 25: v0.1.3 on the Pi 4 (juk3box4, then juk3box5).** The partition fix works: jbdata 230 GB at the end of the card, mounted and bound under protection, and a protected restart kept a whole setup (all steps, Wi-Fi, SSH key). **Second bug found:** on the first start make-data stopped at `unlink /var/swapoverflow` with EPERM, because systemd had already turned that swap file on (swap.target runs in parallel) and Linux won't remove a swap file in use. So no fstab lines, no flag cleared, no restart: the first setup ran with /data mounted but nothing bound, and went onto the system partition. Finish's new guard rightly refused protection (System drive Off). The owner's restart re-ran make-data, which now finished but bound the folder copies taken at the very first start, so setup started over ("2 of 17 done"); the first setup is still on the system partition under the binds. Fix, three layers: jb-rootfs-data.service runs before swap.target and var-swapoverflow.swap (no race), with `swapoff` before the unlink as a backstop; make-data copies the kept folders each time it runs (rsync, skipping any already bound), so a setup done after a partial make-data carries over on the retry; and /api/wizard answers 503 ("didn't finish preparing its card… unplug it") while jb-rootfs-data.service has failed, so setup can't run with nothing kept. **Next:** v0.1.4 for a clean first start; meanwhile juk3box5 is good for the rest of the checklist (a rename and a module install surviving a restart, an OS update).
   - **Oct 26: one volume, car-stereo style (for v0.1.7).** The knob and the connected iPhone's volume are one number, both ways, and a phone connecting puts everything at 20% (services/jb_audio/phone_volume.py). Measured first on juk3box2 (PipeWire 1.4.2): the iPhone uses Bluetooth absolute volume; its slider is BlueZ's MediaTransport1.Volume (0-127, writable from the jukebox), and PipeWire turns it into the phone stream's master volume, (n/127)^3, applied in software, so the slider and the knob stacked. Setting that master volume locally doesn't go back to the phone, and a channelVolumes boost isn't applied (tried 62x: no change). So: the knob stays the volume (the DAC, as before; whole-home, the drive, the setup tone and the light bar unchanged), the knob's level goes to the phone (busctl set-property … Volume), the phone's changes come in through `pw-dump -m` and move the knob's level, and the phone stream's master volume is put back to 1.0 each time. Echoes of our own sends (1.5 s) and a jb-audio restart (same phone, same boot: {mac, boot} in jb-audio.json) don't count as changes. The link's path moves after a reconnect (…/sep1/fd3). Tried on juk3box2: phone buttons moved the cabinet (40 → 58 → 40%), the knob moved the phone's bar, no clicks. Reconnecting puts both at 20% (the link shows up ~2 s after the phone connects, at the phone's own level; the 20% is sent as soon as it's there). Not done: the Helper app's AirPlay source keeps its own volume.
   - **Oct 26: the rest of the checklist on that card.** Rename (to juk3box2) survived a restart: passed. OS update: passed. Install everything (10 packages) restarted unprotected (17:08), installed all 10, and restarted protected (17:09); the new versions are on the card (tzdata 2026e, rpi-eeprom 28.34-1), nothing left to install, /data, swap and the name intact. Juk3box self-update can't be tried while the repo is private (404 on releases/latest; decide: make it public, or a public releases-only repo). Module install surviving a restart: passed (jb-weather 1.3.0 through the admin API: staged, reviewed, installed and health-checked; unit, code and settings written through to the card and /data; after a protected restart jbmod-jb-weather started by itself and reported the weather). **The fresh-card checklist is done on v0.1.6**, all but the Juk3box self-update. Note: the Oct 25-26 runs (juk3box3 to juk3box8, then juk3box2) were all on the **Pi 5 4 GB**, not the spare Pi 4 (kernel line: ttyAMA10, PCIe/NVMe). **Next:** (1) once the build is solid, the owner erases the old stable Pi 5 card and installs the image fresh (that also replaces its cyclic swap unit); (2) one fresh-card pass on the **1 GB Pi 4**, where zram is on and the overflow swap matters most; (3) decide public repo vs a public releases-only repo, then test the Juk3box self-update.
   - **Oct 28: fresh v0.1.9 card (juk3box, Pi 5): Bluetooth library sync looks stuck. Fix in the next release (owner: must ship).** Two faults, both seen in the log:
     1. **"Connecting" never gives up.** The iPhone paired and its MediaPlayer1 appeared, but iOS never offered browsing, so jb-source-phone sat at `song list: connecting` ("phone has no browsing yet") from 20:10 to the reboot at 20:33, and jb-crawl's lease was denied every 5 min. The screen showed the "Connecting and updating library…" spinner the whole time. Fix: after about a minute with a player but no browsing, stop waiting and publish a state the screen explains (open Music on the phone and play a song), and let it clear by itself when browsing appears.
     2. **"Wrong app" says nothing until a pick fails.** After the restart the phone presented 'Messages' (`song list: wrong_app`): the spinner hides, nothing syncs, and the only hint comes from pick_doctor once a pick fails. Fix: show the same "open Music and play a song" hint as soon as the state is wrong_app (main.js only reacts to connecting/syncing/failed).
     Workaround meanwhile: play any song in Music on the phone for a few seconds.
   - **Oct 28: v0.1.8 self-update passed; v0.1.9 released.** juk3box2 took v0.1.8 on its own (Oct 27 18:01, from v0.1.7) and came back protected at 18:03: `systemctl --failed` empty, /var/swapoverflow gone, /data/swapoverflow (512 MB) and zram swapping under data-swapoverflow.swap; the 04:27 check found nothing newer. **v0.1.9** carries two cabinet fixes: the Helper pairing code stays on screen until pairing ends (the idle check closed it within ~3 s), and the knob reaches the Sources badge in reading order on Home (focus groups were walked in markup order, so the badge came after every section). **Next:** juk3box2 takes v0.1.9 by itself; check the pairing code stays up and Home's knob order (Home → Sources → See All).
   - **Oct 27: Juk3box self-update passed (v0.1.6 → v0.1.7).** The repo went public, and juk3box2's nightly timer found v0.1.7 at 03:37, installed it and came back protected at 03:39 with /data and every jb-* service up, untouched. One bug: the update reruns install.sh, which reinstalled and enabled var-swapoverflow.swap and remade a 512 MB /var/swapoverflow; the unit can't start on a protected card (swapon: Invalid argument) and showed as failed (the data swap was fine). Fixed for **v0.1.8**: with data-swapoverflow.swap present the installer skips the /var swap and removes what v0.1.7's update left. **Next:** juk3box2 takes v0.1.8 on its own the night of Oct 27-28; check `systemctl --failed` is empty and /var/swapoverflow is gone.
   - **Oct 26: v0.1.6 on the Pi 5 4 GB (juk3box8): passed, clean.** First start made the data partition and restarted on the first try; setup finished (18 answers); the protected restart kept everything; /data and the five folders bound; swap on from /data/swapoverflow; /tmp mounted; **0 "ordering cycle" lines** in either start. Only systemd-remount-fs fails on protected starts (it can't remount the overlay root from fstab; harmless; silence it later with a drop-in). **Next:** on juk3box8, the rest of the checklist: a rename and a module install surviving a restart; an OS update restarting to install and back. 
   - **Oct 26: v0.1.5 on the Pi 5 (juk3box7): passed.** First start restarted by itself; setup finished; protected restart kept everything (/data 230 GB, five folders bound, Wi-Fi, 18 answers); the overflow swap is on from /data (`/proc/swaps`: /data/swapoverflow, 512 MB, priority 10) under data-swapoverflow.swap, and the old /var/swapoverflow is gone. One fault left, in every build so far: an ordering cycle from the swap unit's own `After=local-fs.target` (tmp.mount is after swap.target, local-fs.target after tmp.mount); systemd broke it by dropping tmp.mount at the first start and a swap job at shutdown. Fixed for v0.1.6: no After= in the unit (systemd orders a swap file after its mount itself), and make-data strips it from older units. (The old development card has the same unit; it's being replaced by a fresh image card.) **Next:** v0.1.6, check `journalctl -b | grep -c "ordering cycle"` is 0; then the rest of the checklist (a rename and a module install surviving a restart, an OS update restarting to install and back).
   - **Oct 25 night: v0.1.4 on the Pi 5 4 GB (juk3box6).** Setup finished, System drive on, and a protected restart kept everything (/data 230 GB, all five folders bound, Wi-Fi, all answers). But two swap faults showed in the log: (1) the new `Before=swap.target var-swapoverflow.swap` is an ordering cycle (tmp.mount is after swap.target), and systemd broke it by dropping a job: the swap at the first start, jb-rootfs-data itself at the next one, which at a first start would mean no data partition. Removed. (2) The overflow swap has never loaded on an image card: make-data rewrote var-swapoverflow.swap to What=/data/swapoverflow, and systemd refuses a swap unit not named after its file. Now make-data writes data-swapoverflow.swap, moves the swap.target.wants link to it and removes the old unit; removing the old file is best-effort (left in place if in use), so it can't stop make-data. Also seen: Raspberry Pi OS's own zram is off on a 4 GB board by design ("too much memory"), and rpi-swap's file part fails under protection (its loop device); fine while our overflow swap works. **Next:** v0.1.5 on the Pi 4: after the first start, `cat /proc/swaps` shows /data/swapoverflow and the log has no "ordering cycle".
   - **Oct 25: setup fixes from the same run, for v0.1.3.** The hotspot's "join" QR code is gone: iOS joined from it but never opened the sign-in sheet, while joining from Settings › Wi-Fi did, so the cabinet now says "On your phone, open Settings › Wi-Fi and join" above the name and password (the setup-address QR code stays; that one works). iOS's Passwords offered to save the setup password but had no name and wouldn't save blank (it skipped the hidden "admin" field), so a visible read-only "User name: admin" sits above the password in setup, the wizard's sign-in, the admin login and Account. The controls step's "Teach the buttons" ran past its button: now "Teach buttons". System drive and Remote access (SSH) moved from Updates to a new Admin › Advanced tab. **Check on the phone:** Passwords saves under "admin" (if a read-only field is skipped too, make it editable).
   - Open: the hotspot QR code says "unable to join" while picking the network by hand works. Guess: each flash makes a new hotspot password under the same name (from the serial), and the phone still has the old one saved. To check: forget "Juk3box Setup XXXX" on the phone, scan again. The owner deleted every juk3box entry from the iPhone's Passwords app on Oct 22, so the next scan is the test. Also: the sign-in sheet (captive portal) has never opened by itself after joining. Next time wait up to a minute; if it doesn't open, open captive.apple.com in Safari while on the hotspot: the "Opening setup…" page = the portal works and iOS just didn't show the sheet (then add "or open 10.42.0.1 in Safari" under the cabinet's QR); nothing loads = the jukebox side (dnsmasq address=/#/10.42.0.1 or the port-80 server). Another way: join the hotspot from the Mac and check from there.
   - Note: jukeboxes can't see releases while the repo is private (the update check says 404).
2. ~~An Updates tab~~ *Done Oct 22*: Admin › Updates: Juk3box, Raspberry Pi OS (security fixes nightly when automatic; the rest when asked), the keypad program, the app, what's inside a release; overnight restarts when nothing plays; the dashboard says when there's news. Later: whole-system (Juk3box OS) updates.
3. Waiting on hardware or the owner: the level bar joint; an Android phone (Roadmap item 3); WMM off in setup mode (watch for it in the fresh-card test).

## Architecture

The jukebox is a Bluetooth-only appliance: an iPhone pairs like it would to a car head unit, A2DP carries audio, and AVRCP handles library browsing and control. BlueZ runs Bluetooth, PipeWire routes audio to the DAC Pro, and WiFi is used only for SSH admin. AirPlay was evaluated and dropped as a *source* because a receiver cannot query or select from the phone's library. It's back in two roles: whole-home audio sends the cabinet's sound out to an AirPlay zone (Oct 18), and the planned helper app ([docs/JUK3BOX_HELPER_BUILD_PLAN.md](docs/JUK3BOX_HELPER_BUILD_PLAN.md)) gives the jukebox the library over Wi-Fi and plays to it over AirPlay 2, as a second phone source beside Bluetooth (Bluetooth stays).

Music sources are pluggable. The phone is the first source adapter; library, core and UI talk to one source interface (browse, play item, now-playing, artwork), so Hard Drive and Spotify become new adapters, not rewrites.

```mermaid
flowchart LR
  PICO[Pico USB keyboard<br/>22 buttons + knob] --> IN[jb-input]
  PHONE[iPhone] <-->|A2DP + AVRCP| SRC[jb-source-phone]
  IN --> BUS((MQTT bus))
  SRC <--> BUS
  LIB[jb-library] <--> BUS
  CORE[jb-core] <--> BUS
  AUD[jb-audio] <--> BUS
  BUS --> LIT[jb-lights]
  BUS <-->|websockets| UI[jb-ui kiosk]
  AUD --> DAC[DAC Pro]
  LIT -->|GPIO12, 13, 10| LEDB[Power + LED board]
```

Services never call each other directly, only through the bus, so each can be built and tested alone.

| Service | Owns |
| --- | --- |
| jb-input | Pico key and encoder events to logical actions; gesture engine (click, double, hold, push-and-turn) |
| jb-audio | DAC, local mixer volume, mute |
| jb-source-phone | Pairing, phone registry, connect/disconnect/switch, AVRCP browse, transport, now-playing, artwork |
| jb-library | SQLite cache per source and per phone: crawl, change detection + diff, sort views, local play counts |
| jb-core | Current page, sort mode, letter + digit entry, selection queue, menu state |
| jb-lights | Button pixels, accent strip and volume/level bar: scenes driven by jb-core state, audio level from PipeWire, per-frame current limiter |
| jb-ui | Web song board in a Chromium kiosk, subscribed to MQTT over websockets |

Stack: Pi OS Lite 64-bit, Python 3 + asyncio, dbus-next (BlueZ), evdev, aiomqtt, SQLite, PipeWire/WirePlumber, sway + Chromium (kiosk, app mode), aiohttp (jb-ui), rpi_ws281x + spidev (jb-lights), mosquitto. The Pico runs CircuitPython.

## Hardware

A single Raspberry Pi Pico, presenting as a USB keyboard, reads every control on the Rock-Ola 435 front panel: 24 of its 26 GPIO, 2 spare.

| Part | Role | Notes |
| --- | --- | --- |
| Raspberry Pi 4 | Main computer | Owned; powered through the header from the board's Pi branch |
| Raspberry Pi DAC Pro HAT | Audio out | Uses GPIO 0–3, 18–21, 27; has a 40-pin pass-through header |
| Raspberry Pi Pico | Input controller, USB keyboard HID | **Bought.** CircuitPython; reports press/release only; keyboard only, no LEDs |
| 20 selection keys | A–K (no I) and 1–0 | 10 × 10 = 100 slots per page; momentary, non-latching |
| Reset button | Momentary switch | Gesture input |
| Coin-return button | Converted to rotary encoder + push switch; volume knob | Mechanical retrofit, see Phase 2a |
| KY-040 encoders (6-pack) | Bench prototyping | **Bought.** Power from 3.3V; SW needs internal pull-up |
| Bourns PEC11R | Optional final encoder | Same pinout, drop-in upgrade |
| 23× SK6812 RGBW pixels | One under each of the 20 keys, Single Play, Album Play and Reset | BTF 10 mm boards, natural white, GRBW, 5V, 60 mA max each. Chain order: K…A, Single, Album, 1…0, Reset |
| WS2812B accent chain, 349 px (as built, Oct 12) | Accent lighting | One chain on GPIO13: the **upper panel** (pixels 1-189), then a jumper to the **footlights panel** (190-349), 4 rows of 40 facing down onto the front grill, serpentine, front row first: 190-229 left to right, 230-269 right to left, 270-309 left to right, 310-349 right to left. 5V, GRB; up to ~21A at full white (hence the 6A cap) |
| LED board (custom PCB, Rev E) | One 5V input, five fused branches, two Adafruit Pixel Shifters for four LED data lines | Stacks on the DAC Pro; see LED and power board |
| Mean Well LRS-150F-5 | 5V supply for the Pi and all LEDs, 5V 22A (110W) | As built (the plan had the LRS-200-5); fanless; set to 5.2–5.25V; one 12 AWG pair to the board. The ~14A budget fits |
| Monitor | Song board display | Size and resolution TBD |
| USB Bluetooth dongle + extension | Fallback only | Only if in-cabinet range is weak. Being decided (Oct 19): the built-in radio drops frames in bursts; a distance test comes first |
| Volume / level bar | Volume and sound-level meter | As built: 36 vertical strips × 5 WS2812B = 180 px (the original plan was 32 × 6), in a diffused aluminum channel. Strip 1 at the left, each strip bottom → top, no serpentine |
| Fosi BT30D Pro | 2.1 amplifier (TPA3255) | Runs on its own 48V 5A brick inside the cabinet |
| IEC inlet + internal power strip | One cord, one switch for the whole cabinet | Switched inlet with 5A slow-blow fuse; feeds the Mean Well and the amp brick |

Pin budget: 21 switches + 3 encoder pins (A, B, SW) = 24 GPIO. Every switch wires GPIO to ground with the Pico's internal pull-ups, no resistors. Keep the encoder on 3.3V; the Pico is not 5V tolerant. Debounce around 20 ms in firmware to handle decades-old contacts, and clean them with DeoxIT.

The 435 keyboard does not latch: each key is a momentary press that shorts two wires.

## LED and power board

One board, stacked on the DAC Pro, takes all LED and Pi power in at a single point (J2) and splits it into fused branches: Pi, button pixels, accent strip, level bar and a spare 4th LED channel. It also lifts the LED data lines from 3.3V to 5V with two Adafruit Pixel Shifters (#6066). Current design: Rev E (schematic: `docs/jukebox-power-board-revE.png`). Rev C's 74xx125 level shifter (U1) was dropped: it passed every DC test but couldn't pass the LEDs' fast pulses. (The separate Jukebox LED Board page still shows the older Rev B and is out of date.)

### Cabinet power: one cord, one switch

- Panel-mount IEC inlet with switch and 5A slow-blow fuse, feeding a small power strip inside the cabinet.
- Mean Well LRS-150F-5 (5V 22A, fanless; the plan had the LRS-200-5), set to 5.2–5.25V, sends one short 12 AWG pair to the board's J2.
- The Fosi BT30D Pro amp stays on its own 48V 5A brick. It needs 48V; at 5V it would make under 1W.

### Branches

| Branch | Fuse (resettable PTC) | Feeds | Leaves board at | Budget |
| --- | --- | --- | --- | --- |
| Pi | F1 5A | Pi 4 + DAC Pro through header pins 2 and 4 | J1 | 3A |
| Buttons | F2 1.85A | 23 SK6812 RGBW | J3 (JST-XH 3-pin) | Well under 1A (idle is the white channel at 70%) |
| Accent chain | F3 8A | WS2812B, 349 px: upper panel 189 + footlights 160 (as built) | J4 (3-pos screw terminal) | 6A limiter |
| Level bar | F4 5A | 36 strips × 5 WS2812B = 180 px | J5 (3-pos screw terminal) | 4A limiter |
| 4th channel | F5 (size to the load) | Spare, WS2812B or SK6812 | J6 (3-pos screw terminal) | TBD |
| **Total through J2** |  |  |  | **\~14A** |

### Data

| Chain | GPIO (header pin) | Drive | Strip type | Shifter path (Rev E as built) |
| --- | --- | --- | --- | --- |
| Buttons | GPIO12 (32) | PWM0, rpi\_ws281x channel 0, DMA 10 (root) | SK6812\_STRIP\_GRBW | U1 DAT → **!D5** (inverted) → R1 330Ω → J3. Driven with `invert=True` |
| Accent strip | GPIO13 (33) | PWM1, rpi\_ws281x channel 1, DMA 10 (root) | WS2811\_STRIP\_GRB | U1 CLK → C5 → R2 330Ω → J4 |
| Level bar | GPIO10 (19) | SPI via spidev (no root) | WS2812B GRB | U2 DAT → D5 → R3 330Ω → J5 (reworked, see below) |
| 4th channel | GPIO6 (31) | SPI4 MOSI (`dtoverlay=spi4-1cs`, `/dev/spidev4.0`) | TBD | U2 CLK → C5 → R4 330Ω → J6. Untested |

**Why a level shifter.** An LED chip reads a data 1 only above about 70% of its 5V supply (3.5V). The Pi outputs 3.3V, which is why the Sidecar strip failed direct from a GPIO. Each Pixel Shifter has a 74HCT2G34 buffering both channels (DAT → D5, CLK → C5) plus an inverted copy of DAT on !D5, and a charge pump that makes 5V from its V pin, so powering V from the Pi's 3.3V is correct. A tiny WS2812B on the board's D5 output lights with the first pixel's color: a handy "is the signal arriving" check.

**Rev E lesson: the output terminal order.** On the real #6066 the output block reads, from the G end: **G, D5, !D5, C5**. The Rev E schematic drew the outputs in a different order, the board was built from the physical position, and both data lines landed on **!D5**, the inverted output. An inverted signal looks like nothing to the LEDs: they ignore every frame and sit in their power-up white. Fixes, Oct 10-11:
- Buttons: left on !D5 and inverted in software (rpi\_ws281x `invert=True`; PWM inverts in hardware, so it's reliable). With no program running the pin falls low and the line sits high, so jb-lights parks GPIO12 as an output driven high when it stops. From power-up until jb-lights starts, the buttons may show junk.
- Level bar: SPI can't invert (the kernel rejects `SPI_MOSI_IDLE_HIGH` on this controller, and a software pin-switching workaround missed frames under load), so U2 was reworked: trace cut at the !D5 pad, jumper from **D5** to R3.
- Next board revision: fix the terminal order in the schematic and footprint.

### Board rules

- The Pi is powered through header pins 2 and 4 from its own fused branch. No USB-C cable.
- After the build, run `vcgencmd get_throttled` with the lights bright; it must read `0x0`. If not, raise the supply toward 5.25V or swap F1 for a 5A blade fuse (lower voltage drop).
- Keyed XT60 input, so no reverse-polarity diode is needed.
- Software caps in jb-lights: accent strip 6A, level bar 4A. Buttons idle on the white channel at 70% (23 px, well under the 1.85A fuse). PTC fuses hold about 20% less when warm.
- C1 2200µF sits at the split point; C4 1000µF goes across the strip's input wires (off board).
- Accent strip power is injected at start, middle and end, with all three taps landing at J4.
- Order 2 oz copper; use wide pours on the input, strip and bar paths.
- Measure DAC Pro jack height against the stack gap before choosing the header height.
- Removed since Rev B: Mini560, D1 diode, JP1 jumper, pull-down resistors, power LED.

Free GPIO with the DAC Pro fitted: 4–17 and 22–26. The board uses 6, 10, 12 and 13, plus 3.3V, 5V and GND.

## Phase 0: Foundation

A bare Pi you can deploy to and a bus you can watch from your laptop.

- [x] Flash Pi OS Lite 64-bit; set hostname, SSH keys, mDNS name (`juk3-box.local`)
- [x] Repo layout: /services/\<name>, /shared (bus client, config, logging), /firmware/pico, /deploy
- [x] rsync + restart deploy script (`deploy/deploy.sh <service>`); shared systemd unit template, or a service's own unit in `deploy/systemd/` (jb-lights runs as root)
- [x] Install mosquitto with a websockets listener (1883, 9001)

Done Sep 27.

Done when: a heartbeat service is visible on the bus from your laptop.

## Phase 1: Audio out (jb-audio)

Clean audio from the DAC Pro, with volume controlled over the bus.

- [x] Enable the DAC Pro overlay; disable onboard audio (the HAT auto-detects; no overlay needed)
- [x] PipeWire + WirePlumber with the DAC as the default sink (WirePlumber runs the `main-embedded` profile, required for headless Bluetooth)
- [ ] Test with speaker-test and a WAV: both channels, no noise or clipping (clean so far, but only the right speaker is connected)
- [x] Volume is the local mixer; the phone stays at full volume
- [x] Service handles volume up/down deltas and mute from the bus; publishes the current level (retained)

Done when: a clean tone plays and volume changes by bus message.

## Phase 2a: Input hardware (Pico)

Every physical control produces a keycode.

- [x] Meter the 435 keyboard: wired as a 4×5 matrix (GP5–8 rows, GP9–13 cols), Reset NC on GP14, encoder GP2/3/4. Spec: `Keyboard Input Build Brief.md`
- [x] CircuitPython firmware (`firmware/pico-keypad/`, USB name "Jukebox JB Keypad"): all 20 keys, Reset, knob push and turn bench-verified; hold A while plugging in for the CIRCUITPY drive
- [ ] Bench-test a KY-040; tune steps per detent (works, 22 steps per turn with no lost clicks; detent tuning still open)
- [ ] Coin-return retrofit check:
  - Can the plunger rotate, or is it keyed? Remove the key if so
  - Hard stop so the plunger never bottoms out on the encoder switch
  - Zero-play coupling from plunger to the encoder's 6 mm shaft (3D-printed sleeve)
  - Keep the stock return spring
  - Turns smoothly while pressed (needed for push-and-turn)

Done when: every control shows the right keycode in evtest.

## Phase 2b: Input service (jb-input)

Raw keys become logical actions; runs in parallel with 2a using any USB keyboard.

- [x] Keycode to logical name mapping in a config file (`/etc/juk3-box/jb-input.json` overrides the defaults)
- [x] Gesture engine: click, double-click, hold, push-and-turn, with configurable thresholds. Built but OFF by default: today the knob turns and clicks, and the keys and Reset report presses
- [x] Publish logical actions: `jukebox/jb-input/key` (`{key, kind}`), `/gesture`, `/action`, `/status`; the UI takes the knob from here
- [ ] Wire up the draft gesture-to-function mapping below

Done when: every gesture fires reliably with no false triggers.

### Gesture-to-function mapping (draft)

Ideas from a 2026-09-27 design conversation, not yet implemented — captured here so Phase 2b's gesture engine and the phases that own each function (noted below) have a starting point instead of designing from scratch. All of it lives in config per the Phase 2b design, so it costs nothing to change once real use reveals what actually feels right. The 20 alphanumeric keys are deliberately excluded: their function is purely positional (which letter, which digit), so a single press each is all they should ever need.

- **Now Playing** (function owned by Phase 4/6 transport, gesture routed through jb-core's queue so it stays authoritative rather than issuing a raw "next"): click = play/pause toggle; double-click = skip to next track; hold = previous/restart current track.
- **Volume**: double-click = toggle mute (jb-audio's `toggle_mute` command already exists — see `services/jb_audio/main.py` — nothing currently triggers it), distinct from the existing single-click-to-enter-slider-adjust-mode.
- **Phone** (Phase 4): click = quick glance at who's connected (already built); hold = open the phone pairing/management screen (pair new, forget old) — keeps the common case uncluttered by the rarer, more deliberate one.
- **Reset** (built Oct 12, the user's design): click = cancel a waiting letter, or the power menu; **hold 1 s** while a song plays = cancel the song (the next queued plays; nothing queued = stopped and cleared from Now Playing); hold with nothing playing = the power menu; **keep holding to 4 s** during music = cancel, then the menu with playback paused. The menu: Reboot / Shut down / Cancel by the knob, starting on Cancel; Reset click or 20 s = cancel and resume. The Reset light is red while held and blinks twice on the cancel and again when the menu opens.
- **Up Next — decided (Oct 22)**: holding Reset cancels the playing song; holding on empties Up Next and opens the power menu. Works as the owner wants; nothing more to do.

## Phase 2c: LED board build

The lighting hardware, built and proven before any animation code. Runs in parallel with 2a and 2b.

- [ ] Measure DAC Pro jack height; fix J1 header height and standoffs
- [x] Design, lay out and order the board (now Rev E with two Pixel Shifters); built and stacked
- [ ] Set the Mean Well to 5.2–5.25V before connecting anything
- [ ] Board only, no Pi: 5V at J2, each branch output reads 5V
- [ ] Stack on the DAC Pro and power the Pi through the header; run `vcgencmd get_throttled` under load (must be `0x0`)
- [x] Pi on, audio playing: button chain on GPIO12 (SK6812\_STRIP\_GRBW), listen for clicks and watch for flicker
- [x] Accent strip on GPIO13; build the three injection taps and C4; full-white test at the 6A cap, every point ≥ 4.7V
- [x] Build the level bar (as built 36 × 5 px); run it on GPIO10 (SPI on, core\_freq=500, core\_freq\_min=500). Works through U2 after the D5 rework (Oct 11)
- [x] Run the bar with audio and both other chains running
- [x] Re-run `vcgencmd get_throttled` with all three chains at their caps
- [ ] Level bar: reflow the intermittent joint between strips 19 and 20 (working now; when it lets go, strips 20-36 freeze or go full white)
- [ ] Confirm button key caps: translucent (even glow) or opaque (halo); check clearance under each key
- [ ] Next board revision: correct the Pixel Shifter output order (G, D5, !D5, C5) so no rework or software inversion is needed

Done when: all chains run test patterns while music plays, with no audio artifacts. Waiting on the accent strip build.

## Phase 3: Phone link test (decision gate)

Throwaway test code that answers ten questions before any real phone service is built. The Pi runs as an A2DP sink and AVRCP controller; pair an iPhone and record results below.

**Intentional: A2DP + AVRCP only, never HFP/HSP.** The jukebox should only ever receive media playback audio (Music, Spotify, Podcasts, etc.), never phone calls, Siri, or system/notification sounds. iOS decides what to route to a Bluetooth device based on which profiles it advertises — A2DP-only makes it look like a plain speaker, so calls/Siri/system audio stay on the phone. Adding HFP/HSP later would make the jukebox a usable speakerphone, which is explicitly not wanted; don't add those profiles without revisiting this decision.

| # | Question | Decides | Result |
| --- | --- | --- | --- |
| 1 | Do streaming/Apple Music library items appear, or only downloads? | What the board can show | Partly answered: the whole folder tree browses (My Music → Artists/Albums/Songs/Genres…, Playlists, Radio, Audiobooks), and Songs listed all 910 library tracks. Streaming-only vs downloaded not separated yet |
| 2 | Does PlayItem (play a specific track by ID) work? | Whether selection works at all | **Yes.** `MediaItem1.Play()` plays that exact song |
| 3 | Full crawl time for the library (track count + seconds) | Sync UX | 910 tracks in one `ListItems` call, near instant. A stuck crawl now times out at 120 s |
| 4 | Are track IDs stable across reconnects; does the change counter work? | Caching strategy | **Not stable.** Item paths die whenever BlueZ recreates the player (reconnect, or the phone switching audio apps), and player names get reused. Change counter not tested |
| 5 | Negotiated codec: AAC or SBC? | Audio quality | **SBC.** Worth checking whether AAC can be preferred later |
| 6 | End of track: can the jukebox queue override iOS auto-advance? | Queue strategy | **Yes**, after the fact: iOS advances seamlessly, but a `PlayItem` sent right after cleanly overrides it every time |
| 7 | Metadata available for sorting (title, artist, album, recently added) | Sort views | **Title only** when browsing. Full metadata arrives only for the playing track |
| 8 | Does cover art arrive over AVRCP, and for which tracks? | Artwork strategy | **No.** No art in any metadata |
| 9 | Do position and duration update well enough for a progress bar? | Now-playing strip | **Yes.** Position updates; the UI interpolates between updates |
| 10 | Pi-initiated reconnect with the iPhone awake vs. asleep | Auto-reconnect and switching | **Works** when the Pi connects the A2DP profile (classic Bluetooth); a plain Device1.Connect often went to LE and hung. Reconnects at boot automatically |

Output: a findings note plus the caching, queue and artwork strategies. As decided:
- **Caching:** tracks keyed by (phone, title, duplicate index); a fresh sync on every new BlueZ player, navigating by folder contents; a failed pick re-syncs and replays the same song (self-heals in about 2.6 s).
- **Queue:** jb-core watches now-playing; a title it didn't command means iOS auto-advanced, so it plays the next queued song over it. With an empty queue, it accepts iOS's pick.
- **Artwork and artist/album:** looked up by title from the iTunes Search API. These are guesses (e.g. duplicate titles share one artist). Planned fix: read real artists from the phone's My Music → Artists folder. During development WiFi is busy (deploys, apt), so suspect WiFi/Bluetooth coexistence before BlueZ if audio drops.

## Phase 4: Phone source (jb-source-phone)

Pairing, multiple phones, and switching between them, built on the Phase 3 findings.

- [x] Pairing mode from the menu: discoverable for 2 minutes under a fixed name, 6-digit code on screen, confirm on the jukebox; invisible otherwise (Oct 14; pairing.py, our own BlueZ agent; tested with a MacBook, confirmed from the admin)
- [x] Phone registry: name, last seen; connect, disconnect, forget (Oct 14; forget also deletes the phone's library; tested with a MacBook)
- [x] Switch sequence: pause current phone, disconnect, connect new phone, load its cached library (Oct 14; Mac -> iPhone in 5.5 s, its 910 songs back at once)
- [x] Connection policy: locked (Oct 14, phones.py): a mid-song drop holds the place for the reconnect window, an idle drop frees it, switching from the jukebox always works. Tested: pairing the Mac turned the iPhone away. A device connected for audio only (a laptop) counts as connected, with no song list
- [ ] Still to test: a second phone with its own library (pair, switch both ways, forget with a real library); Android (roadmap item 3)
- [x] Auto-reconnect on boot: last active phone, then others by most recent use (Oct 12; `reconnect.py`). Policy (user's option C): at boot try for 10 min; after a drop **mid-song** try for 3 min; a drop while idle is left alone (it may have been the owner's choice, and calling the phone would pull its audio away). Connects the A2DP profile, which forces classic Bluetooth -- a plain Connect let BlueZ wait for the iPhone on LE forever. Verified: reconnected 25 s into boot, first try
- [x] Publish the connected phone's name (`jukebox/jb-source-phone/connected`, retained: `{connected, name, mac}`)
- [ ] Implement the common source interface: browse, play item, transport, now-playing, artwork. Built for the phone (crawl, `play_item`, play/pause/next/previous, now-playing; artwork comes from jb-library), but not yet as a shared interface other sources plug into
- [x] Reconnect hardening: retries while BlueZ finishes building the player; library sync waits for browsing to appear; a failed pick re-syncs and replays
- [x] Sync hardening (Oct 11): waits until the phone lists items, waits out BlueZ "busy" (it fetches whole folders in the background), retries, and resets the browse session with a reconnect when lost or out of retries (never while playing, at most every 5 min)
- [x] Browse lease: jb-crawl's deep crawl takes turns with the library sync; a pick always wins
- [ ] Phone button hold gesture opens the pairing/management screen, distinct from a plain click's quick-glance status (see the gesture-to-function mapping in Phase 2b)

Done when: the phone reconnects on boot, two phones switch from the command line, and a track ID on the bus plays that song.

## Phase 5: Library (jb-library)

A per-phone cache so the board appears instantly.

- [x] SQLite keyed per phone (`/var/lib/juk3-box/library.db`): tracks (with duplicate titles), last played, added, favorites, iTunes artwork/artist/album/genre. Play counts too
- [x] Sync: jb-source-phone drives it (a fresh crawl per new BlueZ player, since IDs aren't stable); jb-library stores, prunes songs gone from the phone (skipped if a sync looks short) and republishes only on change
- [x] Fallback for unstable IDs: the cached board shows instantly; IDs refresh on sync, and a dead ID self-heals on pick
- [x] Sort views: title, artist, album, recent, popular (Top 100 from Last.fm, Most Played from this jukebox's counts)
- [x] Deep crawl (jb-crawl, separate capped service): Playlists live (a Home module and a board sort). Artists/Albums/Genres work but take ~19 s per folder over Bluetooth, so they're disabled on the Pi (`/etc/juk3-box/jb-crawl.json`). Findings and tools: `tools/avrcp/`
- [x] Real artist/album: the Juk3box Helper app sends the iPhone's own tags over Wi-Fi (exact, seconds). A Bluetooth phone's songs borrow them where the app has the same song (Oct 22: 893 of 910, 518 guesses corrected); without the app they stay iTunes guesses
- [x] Serve pages of 100 slots (the UI pages the snapshot; 10–100 per page, owner setting)

Done when: switching back to a known phone shows its library instantly and every sort view is correct.

## Phase 6: Jukebox core (jb-core)

The jukebox behavior, working end to end with no UI.

- [x] Slot labels A1–K0: each screen column holds two letters (A/B, C/D, E/F, G/H, J/K); digits run 1–9, then 0
- [x] Entry state machine: letter highlights its 10-slot block, digit completes; cancel or timeout clears (`jukebox/jb-core/entry`, `/selection`). A digit first is rejected. Reset's click cancels (checked Oct 22)
- [x] Paging and sorting (in the UI engine); menu state comes with the Settings and phone screens
- [x] Selection queue using the Phase 3 end-of-track strategy; shuffle (picks go ahead of shuffle's own; turning shuffle on starts playback). Clearing the queue on phone switch comes with Phase 4 switching
- [x] Record plays for the popular view: a play counts after 30 s, from every source (Most Played)
- [ ] Now Playing double-click (skip to next) and hold (previous/restart) drive through this same queue mechanism, not a raw transport command (see the gesture-to-function mapping in Phase 2b)
- [x] Up Next: holding Reset cancels the song; holding on empties Up Next and opens the power menu

Done when: select, queue three songs, they play in order, and paging and sorting change what each key selects.

## Phase 6b: Lights (jb-lights)

The buttons and cabinet respond to what the jukebox is doing. Runs as `jb-lights.service` (root, starts at boot): buttons in the main thread, the level bar in its own thread. Code in `services/jb_lights/`.

**Buttons: buttons-theme1** (the user's design, Oct 10; replaced the original red/amber table):

| State | Selection keys | Reset button |
| --- | --- | --- |
| Idle | All white (white channel, 70%) | White |
| Letter chosen | That letter green; another letter moves the green | Red (can cancel) |
| Digit chosen after a letter | That digit green too, then a rainbow comet runs A…K, 1…0 twice, then back to idle | Off during the comet |
| Digit with no letter | That digit blinks red 3× (not a valid start) | White |
| Reset while a letter is held | Back to idle | White |
| Menu open, pairing | To design | To design |

- [x] Pixel-index to button map (`buttons.py`; chain order K…A, Single, Album, 1…0, Reset)
- [x] buttons-theme1 (`themes/buttons_theme1.py`), currently driven straight from jb-input key presses
- [x] Drive the button lights from jb-core's entry state instead of raw keys, so the lights, the board and the 10 s timeout always agree. Every key typed so far lights, so a numbers-only jukebox shows its digits too (Oct 22)
- [ ] Menu and pairing scenes; accent-strip scenes (idle, playing, selection)
- [x] Per-frame current limiter for the level bar (4A); estimate draw from pixel values and scale the frame
- [ ] Limiter for the accent strip (6A)
- [ ] Optional: warm the natural white slightly with a touch of red

**Level bar** (the user's design, Oct 11; replaced the fill/meter modes):
- At idle: colour stripes beside the city (Oct 19: each strip its own colour, red, green, blue, amber, cyan, magenta, at 20%, ~0.7A, cooler than white), and the flowing ribbon during the idle waves. The old idle (all white at the 4A cap, about 37%) is still theme 0.
- While the knob turns: the volume fill (white columns, left to right = volume) crossfades in, holds 3 s after the last change, then fades back.
- While music plays: its part of the light show (Oct 18), from jb-analyzer's stream; see [docs/Light Show Styles.md](docs/Light%20Show%20Styles.md).

- [x] Volume from jb-audio (`jukebox/jb-audio/state`); volume fill overlay (`themes/volume_bar_theme4.py`, `levelbar.py`)
- [x] Matrix layout 36 × 5 (`matrix.py`, index = column × 5 + row)
- [x] Idle look in the service: colour stripes (`themes/volume_bar_stripes.py`); all-white (`themes/volume_bar_idle.py`) kept as theme 0
- [x] Sound and mood from jb-analyzer, which listens inside the Pi (Oct 18)
- [x] The light show picks the bar's scenes to fit the music (Oct 18)

Done when: a full select, confirm and reset sequence plays on the keys within about 20 ms of each press.

## Phase 7: UI platform (jb-ui)

**Goal: the UI is a platform, not a theme, built the way WordPress is.** Juk3box is meant for public release. Anyone can install it, apply a theme to change the look and the layout, and later add plugins for new abilities. The aim is to be a big step above fruitbox: easy install, easy modification, and the Bluetooth phone link.

The first build (Sep 27–Oct 6) proved the behavior on real hardware: song board, Now Playing, Up Next, sort drill-down, knob navigation and keypad selection. That page has its look and logic mixed together and is replaced by this design. The behavior carries over.

Mockups for the default theme are in `Images/Theme/` ("home mockup", "browse all mockup"). Their labels, song counts and logo are placeholders.

### Three layers

| Layer | What it is | Who makes it |
| --- | --- | --- |
| Platform | The services, plus a UI engine in the kiosk that owns all behavior: bus data, the knob highlight and focus order, letter + digit selection, screen changes, popups, the return-to-Home timer | The project |
| Theme | A folder with no code: layouts per screen, block templates, colors, fonts, images, background. Changes the look and the arrangement | Anyone |
| Plugin | Adds abilities: quick sorts, blocks, sources, light shows. Code, so it gets an API and a trust model | Later |

A theme never talks to the bus or reads the knob. It places blocks; the engine fills them with live data and makes them selectable.

### Rules

- Themes can rearrange screens, not just restyle them.
- Responsive: one theme fits any monitor size and aspect ratio. Size with relative units and grid, never fixed pixels for the screen.
- Themes are data only (JSON layouts, HTML block templates, CSS, images, a manifest), so installing one can't run code. Plugins come later with their own rules.
- Layouts are structured data (a JSON tree of containers and blocks), not free-form HTML, so a drag-and-drop page builder can open and save them (Phase 7c). The owner's edits are saved separately from the theme; resetting brings back the theme's default.
- Three parties, like WordPress: the engine decides behavior, the theme decides look and arrangement, the owner decides what's switched on (nav buttons, songs per page, active theme) and each module's settings. Home rows are modules in the layout with their own settings (Browse categories, card count, See All, shown or hidden), like page builder modules; See All opens the row's full page, like a WordPress archive.
- Not gatekept: the theme format is documented, and the default theme is the worked example to copy.
- The knob's focus order comes from the layout's reading order (left to right, top to bottom), computed by the engine. No hand-kept order lists.
- Every block copes with missing data: no cover, no artist, no length, no phone connected.
- Lean: plain HTML/CSS/JS, no framework and no build step. Chromium runs on a 1 GB Pi.
- Public-ready: no personal details in code (network, names, keys live in config), a theme format version number. License: GPL-3.0 (decided 2026-10-08), so distributed copies stay open source.

### Blocks (first set)

Nav bar, Now Playing, Up Next, song board (10 to 100 slots per page, owner setting; codes always match the keypad), Home sections (New, Recents, Featured Artist, Browse), song card, popup. Full spec: `docs/theme-format.md`.

Home cards are knob stops. Song cards (New, Recents) pick the song like the keypad does. Link cards (Browse sorts, Featured Artist, which the engine picks at random) open the board in that sort or filter.

### Picking a song (keypad or card)

- Nothing playing: it plays now.
- Something playing: it joins the queue.
- Shuffle on: it goes to the front, ahead of shuffle's own picks.
- Owner setting, off by default: a pick interrupts and plays immediately.

### Default theme (the mockups)

- Left sidebar: logo, Home / Volume / All Songs / Settings, Now Playing (cover, title, artist, album + year, progress), Up Next list.
- Home: New (featured cards), Browse (four quick-sort cards, which sorts TBD), Recents (row of cards).
- All Songs: the 100-slot board as dark cards (code, cover, title, artist, length).
- Neon tunnel background.

### Navigation

- Home is the resting point (replaces Volume). After idle, focus returns to Home.
- From Home, clockwise moves into the Home page's cards, scanning left to right, top to bottom. Counter-clockwise moves down through the nav bar.
- Click is the only knob gesture for now. Letter + digit selects a board slot.
- The highlight returns to Home after a short idle (12s); the screen stays where it is (a sorted board stays sorted). Only when nothing is playing and the jukebox has been idle for the owner's set time (`idle_home_minutes`, default 5, 0 = never) does the screen go back to Home.
- A keypad letter brings up the board if it isn't showing.

### Backend additions

- [x] Recents: songs played 30s or more, most recent first (jb-library's last_played_at)
- [x] New: songs that appear on a later sync than the phone's first (jb-library's added_at), newest first, then alphabetical
- [ ] Song length and album year from the iTunes lookup
- [x] Featured Artist: a random artist with a cover, at startup and every 30 minutes
- [x] Favorites: marked from the Now Playing overlay (jb-library `favorite`, `jukebox/jb-library/cmd`); since v0.4.14 Thumbs up / Thumbs down (`thumbs`), thumbs-down songs kept out of shuffle and albums
- [ ] Favorites as a Home section and a sort. Check whether the phone's Playlists folder over AVRCP exposes iOS's Favorite Songs to seed it
- [ ] Owner setting: a pick interrupts the current song (off by default)

### Build order

- [x] Theme format spec: manifest, layouts, block templates, style variables, format version (draft, `docs/theme-format.md`)
- [x] UI engine: bus data, focus/knob, selection, screens, popups (jb-ui serves it on 127.0.0.1:8090)
- [x] Blocks above, unstyled but working
- [x] Default theme from the mockups ("Neon", rebuilt from the Oct 9 mockups)
- [ ] Prove it: a second, deliberately different test theme rearranges the screens with no engine changes; test at two monitor sizes
- [x] Now Playing overlay (full-screen glass; Favorite, Close), See All views, header with Back, EQ Now Playing icon, Lucide icons (Iconify format, bundled), art-sampled card glows
- [ ] Phone badge (top right): manage phones from it -- connect, switch, forget. Stubbed for now (shows who's connected); built with the phone connection manager
- [ ] When a pick fails because another app (audiobook, video) has the phone's audio, the screen says to open Music. Better: detect it before the pick
- [ ] Screens from the old plan, still needed: phones (list/connect/disconnect/forget), pairing (code + countdown), no phone, syncing (progress)
- [ ] Cabinet Settings screen (knob-friendly quick toggles): theme switcher, Home rows on/off (edits the module's `show` setting), nav buttons, songs per page, and the jb-admin address with a QR code
- [x] Background videos optimized by the platform (jb-ui media.py): re-encoded once to H.264 <=1280x720 at 30 fps, cached in /var/lib/juk3-box/cache/video, remade when the original changes; the kiosk plays it with Chromium's zero-copy hardware decoding
- [ ] Glass effects over the video must not use backdrop-filter (halves the frame rate on the Pi); add this to the theme guide
- [ ] Later: plugin API

Done when: the default theme matches the mockups on the real monitor, and a second theme can rearrange it without touching the engine.

## Phase 7b: Admin (jb-admin)

Setup and management from a phone or laptop browser, like Sidecar's admin page. A separate service from jb-ui: the kiosk server only listens on the Pi itself, while jb-admin is reachable on the network behind a login. If jb-admin crashes, the jukebox keeps playing.

- [x] Login; the service listens on the network, the kiosk server doesn't (jb-admin on :8080, one owner password set on first visit, Oct 13 2026)
- [ ] First-time setup wizard over a Wi-Fi hotspot: name the jukebox, join Wi-Fi, pair the first phone. Reuse Sidecar's lessons (WMM off for this Wi-Fi chip in AP mode; phones reset captive-portal pages, so progress is kept on the Pi)
- [x] Themes: upload as a zip, check the format, strip scripts, preview, activate, delete
- [ ] Settings: everything on the cabinet's Settings screen, plus sources, Browse card sorts, idle timeout, volume limits, New ordering, the pick-interrupts setting, API keys
- [x] Phones: pair, forget, switch (Oct 14, the admin's Bluetooth page); re-sync from the admin still open
- [ ] Maintenance: software updates, logs, restart, reboot
- [ ] Later: an installer, so anyone can set up Juk3box on their own Pi

Built so far (Oct 13 2026): Dashboard (now playing, phone, volume, theme, module health), Themes, Media library, Settings (nav buttons with drag to reorder, songs per page, idle time), Modules (the platform registry), Account. Settings has only the owner settings that exist so far; the rest of the list above comes as each setting is built.

Done when: a fresh Pi can be set up, themed and configured from a phone without SSH.

## Phase 7c: Page builder

Drag-and-drop layout editing in jb-admin, like WordPress's page builder: start from a blank page or the theme's layout, add, remove and reorder blocks, preview live with the real engine, save. Possible because layouts are JSON (Phase 7). Start simple (rows of blocks, reorder, add/remove) and grow.

- [x] Edit Home first, then any screen and the frame
- [x] Live preview using the kiosk engine
- [x] Owner layouts saved apart from the theme; reset to the theme default
- [x] Drag and drop from the palette or the structure tree, onto the tree or straight onto the preview; click the preview to select; undo/redo; drafts autosave, Publish reloads the cabinet; revisions (last 20); patterns; heading, text, image and spacer blocks; media library; layout helpers (row, column, grid). Works on a phone (Oct 13 2026)
- [ ] Pages of the owner's own, reachable from the nav

Done when: an owner can rebuild the Home screen on a phone and see it on the cabinet without editing a file.

## Phase 8: Appliance behavior

It behaves like a machine, not a computer.

- [ ] Boot order, auto-restart, watchdog. Partly there: every service restarts on failure, publish-only services exit when a task dies, and a clock jump at boot is survived (mosquitto drops clients when NTP jumps the clock; the kiosk uses native timers). The hardware watchdog is the Pi OS default (1 min)
- [ ] Phone leaves range mid-song; power cut during a sync
- [x] Power-loss-safe writes (Oct 14): every state file goes through shared/files.py (temp file, fsync, rename, fsync of the folder): phone book, Bluetooth on/off, crawl progress, jb-netwatch history, mood-tag cache, Weather Mix names; the optimized background video is synced before it counts as done. The admin's files already were; the library is SQLite (journaled, power-safe by default)
- [ ] Log rotation (later)
- [x] Read-only system drive (Oct 22, deploy/jb-rootfs): image cards get a fixed 8 GB system partition and, at the first start, a data partition ("jbdata", /data) for the library and settings, Bluetooth pairings, Wi-Fi, the home folder (the screen's browser profile) and the logs, bound into place. The setup wizard's Finish turns on Raspberry Pi OS's overlay (overlayroot=tmpfs:recurse=0): the system reads from the card and writes to memory. The root helpers write the owner's system changes (name, time zone, modules) through to the drive underneath; updates restart without protection to install, then restart protected (jb-update resume); apt's lists stay on /data. Admin › Advanced › System drive shows it, with the switch (moved from Updates Oct 25). **Not yet tried on a card**: test with the card image. The development cabinet stays writable (one partition; it refuses the switch)
- [ ] Cold boot to a working jukebox in under a minute
- [x] Stays online on its own: jb-netwatch (Oct 14) reconnects the Wi-Fi, turns it off and on, and as a last resort reboots (at once for the Pi 4's hung brcmfmac driver, seen Oct 8, 13/14 and 14). Spaced-out reboots, never in a loop, waits for the song
- [ ] **Test to do: jb-netwatch live, end to end.** Turn the Pi's Wi-Fi off on purpose (`sudo nmcli radio wifi off`, from the Pi's own screen or a delayed command, since SSH goes with it) and watch it recover by itself in ~2 min: `offline`, `reconnect` at 1 min, `wifi-off-on` at 2 min, `back-online` in /var/lib/juk3-box/netwatch/events.jsonl. Then, ideally, a real driver hang should end in one `reboot` and a working jukebox
- [x] Reset hold opens a Reboot / Shut down menu (4 s during music, 1 s when idle) -- the physical recovery path (Oct 12; jb-core power.py, polkit rule deploy/polkit/)

Done when: 10 pull-the-plug tests pass in a row.

## Phase 9: Hard Drive source (jb-source-local)

A second adapter: local files on USB or SD with tags and embedded art, played through the same PipeWire output. Cheap to build, exact metadata and play counts, and a fallback if iOS disappoints in Phase 3.

**Decided Oct 14, 2026 (with the owner):**

- **Always merged, not either/or.** A drive isn't a device you switch to: its songs join whatever phone's library is showing (and are there with no phone at all).
- **Music plays from the drive; nothing is copied.** The Pi keeps only the index (tags, durations, play counts) and small cover thumbnails, capped. A USB stick reads far faster than audio needs, and decoding costs the same wherever the file is, so the SD card stays free for other things. The drive is mounted read-only. Unplugged, its songs leave the screen; plugged back in, they return, rescanning only new or changed files.
- **Pictures and videos are imported** into the admin's media library (resized / re-encoded for the Pi as uploads are), under a size cap for what one drive may import.
- **Formats:** MP3, AAC/M4A (incl. iTunes purchases), ALAC, FLAC, WAV; Apple Music subscription downloads are DRM-locked and are skipped with a note. Tags via tinytag (MIT), not mutagen (GPL) — see docs/extensions-inventory.md.
- **First step is the shared source interface** (core, library and UI talk to "a source", not jb-source-phone), then jb-source-local.
- **Built Oct 14, 2026** (8b67678, 5c2d2a8, 8590d8e and the Drives page commit): jb-drive mounts read-only on plug-in; jb-source-local scans and plays (mpv); jb-library merges; jb-core routes by item_path; pictures/videos imported (2 GB media cap). Drive albums join Browse > Albums with their songs in tag order (an album on the phone too is listed once and plays the drive's copies). A new drive puts only its 20 newest songs in New. Songs with no artist tag get no online guess. Admin **Drives** page: each drive (space, counts, skipped with reasons, Eject / Mount again, Forget for ones not plugged in), import settings, a **New** tab (songs by when they were found) and a **Songs** tab with "needs info" filter and editing. Edits live on the jukebox (drive_edits), on top of the tags; the drive is never written. The cabinet shows "Music drive connected" when one is plugged in.
- Open: write edits back into the files (would need a read-write mount); a drive's own cover art (embedded pictures or cover.jpg) instead of the online lookup.

## Phase 10+: Features

- Spotify source: Web API for browsing, librespot for playback, requires Premium
- Attract mode / screen saver (after long idle, beyond the return to Home)
- Credit/coin logic
- Playlist views
- Admin settings screen

## Phase 11: Light platform (v0.2.0)

Agreed with the owner Oct 30, 2026. The lights become a platform inside the platform, on the same split as the screen: **the engine owns the hardware, shows are data, modules talk over the bus**. Like WordPress: cues are its actions (something happened; whoever listens reacts), signals its filters (they adjust what's shown), overlays a plugin's own widget; the core keeps the order and the rules.

**Four layers, one owner of the LEDs (jb-lights):**

1. **Fixtures**: what's wired. A fixture file lists the chains (driver, pin, length, colour order, current cap) and the fixtures on them (a strip, a grid, or a camera-mapped shape), each pixel's place in the shared cabinet picture, and each fixture's **role**: `storyteller` (the upper panel), `rhythm` (the footlights), `meter` (the level bar), `keys` (the keypad). Shows target roles and positions, never pixel numbers. v0.2.0 writes the format and describes this cabinet in it; the admin's LED wizard that edits it comes later.
2. **Shows** are files (`show.json`): palettes, the effect each role plays per tier (calm / main / peak), triggers, timing, flash policy, which module signals and cues it uses. Recipes from the engine's effect library, no code, so uploading one is safe (checked like a theme). The 13 styles, arena included, become built-in show files; genre rotations, a pinned show and the idle look become owner settings. Uploaded shows live in `/var/lib/juk3-box/lights/shows/`; a module can bring shows in its zip.
3. **Inputs from modules**, under the module's own topics (`jukebox/<id>/lights/…`, so the broker proves who sent it): **signals** (palette, mood, intensity: continuous), **cues** (named one-offs with a strength: `lightning`, `doorbell`), **overlays** (take part of the cabinet for a while, with a priority: a doorbell flash, a timer bar). The manifest asks for them (`"lights": {...}`), the owner approves at install, and can turn each module's input off or down in the Light Show tab.
4. **Layers and safety** in the engine, every frame: the base look (idle or the music show), then signals, then cues, then overlays, then system feedback (keypad selection, the setup checks) which always wins; then the safety pass: current budgets, at most 3 flashes a second, the owner's brightness cap, low-flash mode, quiet hours. Nothing gets past it. **The keypad** can be lit by modules, but never stops its own functions: a pick in progress, Reset and the power menu always show as they do now.

Not in v0.2.0: effects written as code by others (needs sandboxed per-pixel code); the LED wizard's UI.

**Admin › Light Show:** Now (the look running, its tier and moments, the modules feeding it), Shows (library: built-in, uploaded, from modules; rotations per genre; idle look; pin; upload, delete), Preview (the engine's own code renders a show against a built-in demo song with a build and a drop, drawn on a picture of the cabinet), Inputs (each module: on/off, strength), Safety (brightness, low-flash, quiet hours), Hardware (the chains; the wizard later).

**Weather, first input (module update):** its palette follows the conditions; rain and storm cues; a Weather idle show.

- [x] Fixture file format, this cabinet described, the engine reads it (`docs/contracts/lights.md`)
- [x] Show file format; the 13 styles as built-in show files; owner settings (rotations, pin, idle look)
- [x] Lights-input contract (signals, cues, overlays); manifest `lights` permission and `shows`; review text
- [x] Engine layers and safety in all three chains (accent, level bar, keypad)
- [x] Admin › Light Show (Now, Shows, Preview, Inputs, Safety, Hardware)
- [x] Weather 1.4: lights signals, cues and an idle show
- [x] Release v0.2.0 (with the Bluetooth-sync fix): released Oct 30 after the owner checked it on the cabinet

## Phase 12: Song-aware light show (v0.3.0)

Agreed with the owner Oct 30, 2026, after v0.2.0: the show "just cycles through the handful of themes" (a style per genre, scenes rotating every 16 bars, a new palette at every novelty). The owner wants a system that **truly analyzes a song and builds a show to fit it**: it knows the parts (verse, chorus, bridge, drop), keeps one choreographed feel for the whole song, and follows the rhythm (a slow song never gets fast lights). Their examples: moody = deep blue and smooth; rock = bright, with splashes on the cymbal crashes; alternative = dark, then bright on the silence and the bass drop; love song = flowing reds and pinks; 70s, 80s and alternative = stars flying from the centre out; vocals = the EQ look; big drum moments = a rock show. Decisions: learn every song (save its map after the first play); a **pinned show is the look** (its colours and moves) while the song still sets the speed, the sections and the big moments; Google's YAMNet sound model (Apache 2.0) runs in plain numpy on the cabinet; all of it in one release.

**Listen → understand → plan → perform.** The analyzer describes, the lights decide (the split stays).

1. **Listen (jb-analyzer).** Beside the fast layer: the stereo picture (the capture is stereo; today it's averaged away), the harmony (chroma, from a longer FFT, 10 a second), the timbre (MFCC), the crash cymbal and its ring (a big broadband high-band attack, decaying as the cymbal does), the key and mode. **Ears**: YAMNet (521 sound classes, 0.96 s windows, ~1 a second) hears singing, rapping and speech, drums and cymbals, guitars, synths, piano, strings, brass, music's moods (happy, sad, tender, exciting, angry, scary) and genres.
2. **Understand.** **The feel**, once a song, settling over its first ~10 s: tags (mood words, decades, genres), the phone's genre, the tempo (and half-time feel), the key, the energy, the ears -> energy, valence, tenderness, aggression, groove, an era, a genre family and words for the owner ("moody, slow, vocals"). **The song map**: live, a section detector on the bar grid (harmony, timbre, loudness, voice) labels each new section and spots one coming back ("the chorus again"); after the song, the **study** (offline, numpy, low priority) runs the whole recording: beat and downbeat tracking, a self-similarity matrix, boundaries snapped to bars, sections clustered into labels, roles (intro, verse, pre-chorus, chorus, bridge, solo, breakdown, build, drop, outro), each section's energy, voice and drums, and every gap, hit, drop and crash. Saved per song in `/var/lib/juk3-box/songs/`. **Replays**: the map is loaded, the position comes from the source and is locked by matching the live sound to the recording, and the show can see ahead. USB-drive songs can be studied from the file before they play.
3. **Plan (jb-lights' choreographer, replacing the rotation).** One plan per song: the show that fits the feel best (each show file says what it suits; a pin overrides only this), one colour family, one way of moving, one speed from the tempo and the feel. A look per section by its character (quiet, vocal, drive, big, build, break, solo): the same label always gets the same look, repeats grow, the song's biggest section gets the peak. Accents by feel: crash splashes, blackout-then-slam, swells instead of flashes for ballads. With a map: builds begin before the chorus, blackouts land on the gap, the drop on its beat.
4. **Perform.** Every scene takes its pace and smoothness from the plan (the "slow songs at double" rule goes). New moves: starfield (stars from the centre out), flow, beams, splash. The safety pass stays last.

**Show files, format 2:** what a show suits (`fits`), its palettes, motion, accents, and scenes per section character; format 1 files still load (converted). New built-ins: Moody, Love, Starfield, Rock Show; the 13 get `fits`.

**Admin › Light Show:** Now shows the song's map as a timeline (where it is, what's coming), the feel it heard and why it chose the show; Songs lists the learned songs (re-learn, preview); Preview plays a demo song as different feels, or any learned song.

- [x] YAMNet in numpy (ears): weights converted, inference checked
- [x] Listening: stereo, chroma, timbre, crash and ring, key and mode
- [x] Song memory: recorder, the study (beats, sections, labels, roles, moments), maps saved
- [x] Live sections with labels; replays locked to the map
- [x] The feel
- [x] Contract: audio-analysis additions (fast, slow, events, map)
- [x] Show format 2, the new built-ins, `fits` for the 13
- [x] The choreographer and the scenes' pace; starfield, flow, beams, splash
- [x] Admin: the map timeline, Songs, Preview feels. Not built: previewing a learned song (the previews use the demo song); re-learning a song is Forget, then a whole play
- [ ] Tuned on real songs offline (Walking On a Dream, Boom Boom Pow: sections, labels, the map and its sync; 24 sketched songs choose the right show) and on the cabinet
- [x] Release v0.3.0 (Oct 30, the owner's go-ahead; the real-song tuning on the cabinet follows, on the released version)

Not in this release: studying USB-drive songs from the file before they play.

**Built Oct 30 (on the Mac, not yet on the cabinet).** The analyzer: `ears.py`, `feel.py`, `sections.py`, `listening.py`, `memory.py`, `study.py`, `sync.py`, `songs.py`, and `tools/learn_song.py`. The lights: `show/plan.py` (the choreographer), the director rewritten around it, `show/moves.py`, show format 2 and four new shows (Moody, Love, Starfield, Rock Show), the EQ and ribbon drawn in the song's colours. The admin: Now (the plan, why, the look, the map as a timeline), Songs, Preview by kind of song. Docs: [Light Show Styles.md](docs/Light%20Show%20Styles.md) (rewritten), the lights contract (format 2), the audio-analysis contract, the analyzer architecture (Oct 30 status). Tests pass on the Mac. On the cabinet (Pi 5, a test install): the services ran clean; learning a 198 s song offline took 21 s (~11% of a core) and the study 0.2 s; a replay locked to the map put each section change within ~50 ms of its start. **Released as v0.3.0 Oct 30.** **Next:** the cabinet takes v0.3.0 (Admin › Updates, or the nightly update); play real songs (the first play live, the second from the map) and tune.

## Roadmap (agreed Oct 14, 2026)

One at a time, in this order. Each item points at the phase that holds its detail.

1. **Phone management** (Phase 4, Phase 7 screens, Phase 7b Phones): pairing mode with a code on screen, the phone list (connect, forget), switching phones, the phone badge and the pairing / no-phone / syncing screens. *Built Oct 14: Settings > Bluetooth on the cabinet (on/off, phones, pairing; the user's design), the badge as a quick switcher, the admin's Bluetooth page. Tested with the MacBook: pairing, the lock, switching, forgetting. Left: a second phone with a library.*
2. **Pi 5 move**, when the board arrives. *Prepared Oct 14: [docs/pi5-move.md](docs/pi5-move.md) (move this SD card: it already has the Pi 5 kernel), `shared/hardware.py` board detection, jb-lights idles on a Pi 5 until its PIO LED driver is in.* The hardware is **chosen in setup** (detected from the board, confirmed by the owner) and the matching drivers and settings follow from it: LEDs (rpi_ws281x doesn't run on the Pi 5; an SPI or PIO driver instead), background video (the Pi 5 decodes HEVC in hardware, not H.264), Wi-Fi power settings, memory limits.
3. **Android go/no-go**, when an Android phone is at hand: the Phase 3 ten questions again (browse tree, play by item, metadata, art, reconnect). Android's AVRCP browsing differs from iOS's.
4. **Security before anyone else uses it**: change the owner password from its placeholder (Account → Change password already exists); the core services onto bus logins and anonymous bus access closed (Phase 8 hardening). *Done Oct 22 another way: the broker's open listeners answer the jukebox only (127.0.0.1 and ::1), so nothing on the network reaches the bus; the page builder's preview comes through the admin (`/bus`, behind the login, from its own pages, listening only). Installed modules keep their own logins on the private socket.*
5. **First-boot setup wizard** (Phase 7b): over a Wi-Fi hotspot (Sidecar's lessons); name, Wi-Fi, time and region, hardware (item 2), sources, inputs (buttons, encoder, touch: calibrate and map keys) and the first phone, in one ordered flow. The plan: [docs/Setup Wizard — Plan.md](docs/Setup%20Wizard%20—%20Plan.md) (Oct 20).
   - **Hardware is self-serve (decided Oct 14).** Once the Pi 5 runs Juk3box, the image carries everything for both boards (both LED drivers, the `[pi4]`/`[pi5]` boot settings, both video profiles). The wizard detects the board, the owner confirms it, and it applies that board's settings by itself, with no hand edits and no outside help: a new owner won't have someone to walk them through config.txt or driver installs. Anything learned while moving to the Pi 5 goes into the wizard's code, not just docs/pi5-move.md.
6. **Extensions inventory** *(done Oct 14: deploy/extensions.json, the admin's Extensions page, docs/extensions-inventory.md with what to settle before selling)*: everything Juk3box runs that isn't our code (Chromium, BlueZ, PipeWire, Mosquitto, Python packages, fonts, the bundled MQTT.js, web APIs), each with its license and what that obliges. Shown in the admin as **Extensions**, separate from modules. Web services' terms count too: Last.fm's API is non-commercial without an agreement (Weather Mix), Open-Meteo's free plan is non-commercial and needs attribution (Weather).
7. **Hard drive / USB source** (Phase 9): found and sorted automatically, shown only while a drive is attached.
8. **Software updates and installer** (Phase 7b Maintenance): one-click updates from the admin; an SD image or installer for anyone's Pi.

**Displays** (built Oct 18, 2026): jb-display owns the screen through sway. Picture area (each edge pulled in so the screen's contents fit the window in the cabinet's glass; the background still fills the panel, and the page places #jb-root and the popups inside the edges, scaled with CSS zoom so vh-sized themes still fit), rotation (edges stay on the same part of the glass; the cabinet asks to keep it or goes back in 15 s), and screen sleep (off after idle with nothing playing; the first knob gesture only wakes it). Cabinet: Settings > Displays, with an edge guide while adjusting. Admin: the Displays page. Brightness over DDC/CI is a possible next tool (the Dell supports it; needs ddcutil and i2c access).

Also on the list: the jb-netwatch live test (Phase 8), power-loss safety (settings and library writes that survive a pulled plug; read-only root), volume at boot and a maximum (admin Settings).

**Parked: knowing where it's used.** The aim is to catch commercial use by someone without the right to it. Not a hidden report (anyone can watch a Pi's traffic, and undisclosed location data is a legal problem). When it's time: license terms, a disclosed activation key at setup, optional opt-in usage stats, and value tied to an activated account (updates, the module catalog, support).

## Open decisions

| Decision | Needed by | Current thinking |
| --- | --- | --- |
| Button and gesture mapping | Phase 2b config | Deferred. Draft: knob turn = volume, push + turn = paging, Reset = cancel/back, plus the click/double-click/hold mapping in Phase 2b's "Gesture-to-function mapping" section. Lives in config, costs nothing to change |
| Up Next: removing a queued item | Phase 6/7 | Decided Oct 22: holding Reset cancels the song; holding on empties Up Next and opens the power menu |
| Connection policy: takeover vs. locked | Phase 4 | Locked: switching only from the jukebox menu |
| Monitor size, resolution, aspect | Phase 7 | Decided: the UI is responsive, so any monitor works; the default theme mockups are 16:10 |
| Coin-return retrofit feasibility | Phase 2a | Fallback: separate panel knob, still fits the pin budget |
| Queue, artwork, "recent" strategies | Phase 4–6 | Come out of the Phase 3 findings |
| LED board header height | Phase 2c | Depends on DAC Pro jack height; measure first |
| Level bar on GPIO10 (SPI) alongside the two PWM chains | Phase 2c | Works on the bench with the buttons running (Oct 11); still to test with audio and the accent strip. Fallback if GPIO10 conflicts with audio: chain the bar onto the end of the accent strip (\~65 fps max) |
| Pixel Shifter output order | Next board revision | Decided: fix the footprint to G, D5, !D5, C5. Rev E works today via the U2 rework and the buttons' software inversion |
| LED supply size | Phase 2c | Decided and built: LRS-150F-5 (5V 22A) powers the Pi and all LEDs through the board (the plan had the LRS-200-5); amp on its own 48V brick |
| Key cap translucency | Phase 2c | Translucent = one pixel per key; opaque may need two or a light pipe |
| Level bar display mode | Phase 6b | Decided (Oct 19): idle colour stripes (and the ribbon during the idle waves); volume fill while the knob turns; the light show while music plays |
| Pi branch fuse: PTC or blade | Phase 2c | 5A PTC; switch to a 5A blade fuse if the Pi reports undervoltage |
