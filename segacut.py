"""(our addition) The Sega CD cutscenes in the game (EOB1, Movies: Sega CD / Enhanced Sega CD).

The disc's scenes are played by segaplayer.py. Where they go (ScummVM's EoBEngine): the intro is scene 53
(which runs on into 54); the ending is 55 when Xanathar was crushed in the trap (his death sequence ran)
and 56 when he was killed any other way; and in an NPC conversation the scene whose number is the
conversation's text number takes the place of that text (so scene 14 is Shindia's first speech)."""
from __future__ import annotations

SEGA = ("segacd", "enhanced_segacd")
ENDING = "<Sega CD ending>"            # what Game.ending_movie holds when the ending is the disc's

mode = "original"                      # the Movies setting as it applies (see configure)
cue = None
muted = False


def configure(movies, game_id: str, disc, mute: bool = False) -> str:
    """Set what applies for this run and return the Movies value to go by: the Sega CD choices need
    EOB1 and its disc, else they are Original (Sega CD) or Enhanced (Enhanced Sega CD)."""
    global mode, cue, muted
    muted = bool(mute)
    if movies in SEGA and game_id == "eob1" and disc is not None:
        mode, cue = movies, disc
    else:
        mode, cue = {"segacd": "original", "enhanced_segacd": "enhanced"}.get(movies, movies or "original"), None
    return mode


def on() -> bool:
    return mode in SEGA and cue is not None


def prefers_enhanced() -> bool:
    return mode == "enhanced_segacd"


def play_intro(clock):
    """The intro (53, then 54): True ended or skipped, False the window closed, None couldn't be played."""
    import segaplayer
    return segaplayer.play(clock, cue, 53, muted=muted)


def play_ending(clock, crushed: bool, game=None):
    """The ending scene (55 the trap, 56 any other death), then the credits and the search statistics."""
    import segaplayer
    r = segaplayer.play(clock, cue, 55 if crushed else 56, muted=muted)
    if r:
        import segaending
        r = segaending.play(clock, cue, game, muted=muted)
    return r


SILENT = (11, 44)                      # the cleric's and Armun's idle blinks (no words): the PC text is used instead (the user, 2026-12-20)


def has_scene(n: int) -> bool:
    return on() and 1 <= n <= 52 and n not in SILENT


_numbered: dict = {}
_tracks: dict = {}
_voice = None
_frames = 0


def numbered_picture(n: int):
    """The redrawn picture for text/scene `n` - hires/<game>/screens/<n>-<name>.* (14-Shindia.webp: Shindia's first
    speech; 15-Shindia.webp when she goes on) - as a key (screens/14-Shindia), or None. Only with an enhanced View."""
    try:
        import renderer
        if not str(renderer.GRAPHICS).startswith("enhanced"):
            return None
        dirs = tuple(str(d) for d in renderer.EnhancedRenderer.HIRES_DIRS)
    except Exception:                  # noqa: BLE001
        return None
    key = (n, dirs)
    if key not in _numbered:
        found = None
        import os
        prefix = f"{n}-"
        for d in dirs:
            try:
                names = sorted(os.listdir(os.path.join(d, "screens")))
            except OSError:
                continue
            for name in names:
                stem, ext = os.path.splitext(name)
                if stem.startswith(prefix) and ext.lower() in (".webp", ".png", ".jpg", ".jpeg"):
                    found = f"screens/{stem}"
                    break
            if found:
                break
        _numbered[key] = found
    return _numbered[key]


def scene_track(n: int):
    """The CD track scene `n` plays (the voice: each of scenes 1-52 starts one), or None."""
    if n not in _tracks:
        import random
        import segaplayer
        import segaseq
        got = None
        data = segaplayer.load(cue)
        if data is not None:
            class Rec:
                def __init__(self): self.tracks = []
                def busy(self): return False
                def play_track(self, t): self.tracks.append(t)
                def __getattr__(self, name): return lambda *a, **k: None
            rec = Rec()
            it = segaseq.Interpreter(segaseq.load_scene(data[1], n), rec, random.Random(1))
            for _ in range(100000):
                if not it.tick(0, True):
                    break
            got = rec.tracks[0] if rec.tracks else None
        _tracks[n] = got
    return _tracks[n]


def play_voice(n: int) -> None:
    """Scene `n`'s sound alone (the disc's voice over a redrawn picture: Enhanced Sega CD)."""
    global _voice
    import pygame
    import audio
    import segaplayer
    track = scene_track(n)
    data = segaplayer.load(cue)
    if track is None or data is None or muted or pygame.mixer.get_init() is None:
        return
    audio.stop_music()
    _voice = segaplayer.Music(pygame, data[0], False)
    _voice.play_track(track)


def voice_active() -> bool:
    """A conversation's voice is playing: the level's music waits (Game.update_music, audio.party_moved)."""
    return _voice is not None


def end_voice(game) -> None:
    """The conversation is over: the voice stops, the level's music comes back."""
    global _voice
    if _voice is None:
        return
    _voice.stop_track()
    _voice = None
    try:
        game.update_music()
    except Exception:                  # noqa: BLE001
        pass


def last_frame():
    import segaplayer
    return segaplayer.last_frame


def frame_key(surface):
    """A scene's last picture as a redrawn picture for the view (hires.DYNAMIC): its key; None unless the View is enhanced."""
    global _frames
    try:
        import renderer
        if not str(renderer.GRAPHICS).startswith("enhanced"):
            return None
        import hires
        import paths
        import pygame
        folder = paths.save_dir() / "segacd_scenes"
        folder.mkdir(parents=True, exist_ok=True)
        _frames += 1
        name = f"scene_{_frames}"
        path = folder / (name + ".png")
        pygame.image.save(surface, str(path))
        old = folder / f"scene_{_frames - 3}.png"        # (a few are kept: the compositor has them by path)
        if old.is_file():
            try:
                old.unlink()
            except OSError:
                pass
        key = f"screens/segacd_{name}"
        hires.DYNAMIC[key.lower()] = path
        return key
    except Exception as e:             # noqa: BLE001
        print(f"[sega] can't hold the scene's picture: {e}")
        return None


def play_scene(game, n: int, clock=None) -> bool | None:
    """A conversation's scene over the game, then the level's music again. True/None as segaplayer.play;
    False if the window was closed (the game is told to quit)."""
    import pygame
    import segaplayer
    import audio
    audio.stop_music()
    try:
        got = segaplayer.play(clock or pygame.time.Clock(), cue, n, muted=muted, lockout=0.5)
    finally:
        try:
            game.update_music()
        except Exception:              # noqa: BLE001
            pass
    if got is False:
        pygame.event.post(pygame.event.Event(pygame.QUIT))
    return got
