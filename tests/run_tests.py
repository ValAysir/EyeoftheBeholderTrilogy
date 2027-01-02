"""Run the whole test suite:  python tests/run_tests.py  [names...]

Needs the original game's files: set EOB_DATA to their folder (or let it
find them as the launcher does). No pygame needed - the tests use the
stand-ins in tests/stubs. Pictures and sounds they make go to tests/_out
(look at them when changing drawing or sound code).
"""
import os
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
SUITE = ["test_rules", "test_actions", "test_combat", "test_combat2", "test_magic", "test_camp", "test_camp2",
         "test_chargen", "test_menus", "test_saveload", "test_xdeath", "test_npc", "test_intro",
         "test_launcher", "test_launcher_art", "test_launcher_options", "test_launcher_nav", "test_launcher_ui", "test_launcher_run", "test_segacd_music", "test_segacd_faces", "test_portraits", "test_segaseq", "test_segavdp", "test_segaplayer", "test_segaviewer", "test_segaending", "test_statusicons", "test_start_and_rest", "test_spell_changes", "test_speech", "test_speech_levels", "test_wall_templates", "test_wallview", "test_eob3_spell_changes", "test_npc_sega", "test_npc_picture", "test_display", "test_returning", "test_automap", "test_hires", "test_hires_main", "test_hires_pygame", "test_gamepad", "test_pad_swap", "test_eob2_fixes", "test_pad_menus", "test_journal", "test_quests", "test_others", "test_gambits", "test_hires_screens", "test_music", "test_cooldown", "test_widescreen", "test_items_limit", "test_force_door", "test_camp_quit", "test_intro_hires", "test_dpt", "test_lockpick", "test_rear_flank", "test_combat_log", "test_rules_fixes", "test_step43", "test_portrait_variants", "test_step48", "test_identify", "test_finale_reach", "test_games", "test_save_dirs", "test_hires_dirs", "test_launcher_games", "test_launcher_eob3", "test_eob3_faces", "test_aesop_transfer", "test_eob3_party", "test_aesop_party_play", "test_aesop_gff", "test_aesop_acf", "test_aesop_cine", "test_aesop_film_play", "test_eob3_pad", "test_eob3_pad_play", "test_widescreen_eob3", "test_aesop_messages", "test_aesop_wide", "test_eob3_wide_play", "test_eob3_launch_play", "test_aesop_hires", "test_eob2_floor_spots", "test_eob3_party_state", "test_eob3_acts", "test_eob3_gambits", "test_eob3_gambits_page", "test_eob3_gambits_save", "test_eob2_rest_bits", "test_enhanced_ui", "test_eob2_thrown_names", "test_monster_step_range", "test_eob3_reach", "test_eob3_gambits_panel", "test_eob3_chat", "test_eob3_slides", "test_eob3_automap", "test_eob3_common_ui", "test_eob3_pointer", "test_eob3_icons", "test_eob3_icon_overlay", "test_eob3_quicksave", "test_eob3_thrown_stone", "test_eob3_rest", "test_eob3_story", "test_eob3_hands_book", "test_eob3_stone_pages", "test_eob3_journal", "test_eob3_tracks", "test_eob3_play_fixes", "test_eob3_camp_pages", "test_eob3_gambit_casts", "test_eob3_log_items", "test_eob3_status", "test_eob3_rules", "test_eob3_todo", "test_eob3_chargen", "test_hitfx", "test_eob3_hitfx", "test_eob3_organise", "test_eob3_flicks", "test_export_dialogue_eob3", "test_eob3_summon_pick", "test_eob3_summon_play", "test_eob3_text", "test_ending_movie", "test_adf", "test_amiga_gfx", "test_council", "test_council_flow", "test_xanathar_endings", "test_eob2_levels", "test_eob2_maps", "test_view_refs", "test_edge_wrap", "test_eob2_scripts", "test_turned_flights", "test_eob2_stress", "test_eob2_monsters", "test_eob2_fight", "test_eob2_spells", "test_eob2_reflect", "test_eob2_levelnames", "test_eob2_marks", "test_eob2_magic", "test_eob2_npcs", "test_eob2_chargen", "test_faces", "test_transfer", "test_eob2_sequences", "test_eob2_saves", "test_eob2_sound", "test_eob2_amiga", "test_eob2_additions", "test_eob2_journal", "test_eob2_playable", "test_eob2_export", "test_export_eob3", "test_movies", "test_chat_box", "test_eob2_hunt", "test_eob2_dec1", "test_eob2_melodies", "test_amiga_folder", "test_eob2_sound_prep", "test_hires_prepare", "test_eob2_dec2", "test_dec3", "test_transitions", "test_view_layers",
         "test_quick", "test_main",
         "test_move", "test_web", "test_amiga", "test_amiga_audio", "test_frozen", "stress", "test_aesop_res", "test_aesop_decode", "test_aesop_vm", "test_aesop_boot", "test_aesop_bench", "test_aesop_screen", "test_aesop_events", "test_aesop_menu", "test_aesop_host", "test_aesop_savefiles", "test_aesop_eye", "test_aesop_play", "test_aesop_levels", "test_aesop_save", "test_aesop_save_play", "test_aesop_sound", "test_aesop_music", "test_aesop_music_play"]
ARGS = {"test_frozen": ["portable"]}


def main():
    names = sys.argv[1:] or SUITE
    out = HERE / "_out"
    for sub in ('amiga', 'cg', 'launch', 'npc', 'seq', 'sl', 'saves'):
        (out / sub).mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PYTHONPATH=str(HERE), EOB_SAVE_DIR=str(out / "saves"))
    failed = []
    for name in names:
        t = time.time()
        r = subprocess.run([sys.executable, str(HERE / f"{name}.py")] + ARGS.get(name, []), cwd=HERE,
                           env=env, capture_output=True, text=True, timeout=1800)
        ok = r.returncode == 0 and "Traceback" not in r.stderr
        tail = [l for l in (r.stdout + r.stderr).splitlines() if "spells not implemented" not in l][-1:]
        print(f"{'ok  ' if ok else 'FAIL'} {name:18s} {time.time() - t:6.1f}s  {tail[0][:90] if tail else ''}")
        if not ok:
            failed.append(name)
            print("\n".join((r.stdout + r.stderr).splitlines()[-15:]))
    # every module imports with only a minimal pygame stand-in
    if not sys.argv[1:]:
        mods = [p.stem for p in HERE.parent.glob("*.py") if p.stem not in ("viewer", "export_assets")]
        mods += ["games", "games.eob1", "games.eob2"]       # (the trilogy build's game packages)
        code = "import " + ", ".join(sorted(mods)) + "; print('all modules import')"
        r = subprocess.run([sys.executable, "-c", code], cwd=HERE.parent, capture_output=True, text=True,
                           env=dict(env, PYTHONPATH=str(HERE / "stubs" / "importcheck") + os.pathsep + str(HERE.parent)))
        print(("ok   " if r.returncode == 0 else "FAIL ") + "imports            " + (r.stdout + r.stderr).strip()[-90:])
        if r.returncode:
            failed.append("imports")
    print(f"\n{len(failed)} failed" + (": " + ", ".join(failed) if failed else ""))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
