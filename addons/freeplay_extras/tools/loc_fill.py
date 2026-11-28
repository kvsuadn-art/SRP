#!/usr/bin/env python3
# Freeplay extras: writes gamedata/configs/text/<lang>/fp_names.xml with the names the spawn list lacks.
# Only what loc_check.py reports is added (never touches the original tables):
#   * ids that are real string ids (a-z 0-9 _ . -) are defined under their own id, so the inventory shows
#     the name too;
#   * inv_name values that are not usable ids ("dead rat" in quotes, Document, Mounted Weapon) and entries
#     without inv_name get a spawner-only override: string id  fp_n_<section>  (ui_cheat_main looks it up first).
# The text lives in the tables below. Names marked "guess" are derived from the section/visual, not from the game.
# Usage: python3 -I tools/loc_fill.py     (rerun loc_check.py afterwards: exit code 0 = nothing missing)
import os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import loc_check as L

OUT = os.path.join(L.ADDON_CFG, "text")
OTHER = ("cz", "fra", "ger", "hg", "ita", "pol", "spa")   # these folders carry a copy of the English file

# --- real ids: id -> (rus, eng).  rus None = the game already has it
IDS = {
    "st_af_mica_name": (None, "Mica"), "st_af_slug_name": (None, "Slug"),
    "st_af_ball_name": (None, "Ball"), "st_af_thorn_name": (None, "Thorn"),
    "st_addon_silencer_rifle": ("Глушитель для винтовки", "Rifle silencer"),            # guess
    "wpn-addon-scope_4x": ("4-кратный оптический прицел", "4x scope"),                  # guess
    "st_ammo_223_fmj": ("Патроны .223 FMJ", ".223 FMJ rounds"),                          # guess
    "ammo-9x39-sp5": ("Патроны 9х39 мм СП-5", "9x39 mm SP-5 rounds"),
    "ammo-vog-25p": ("Граната ВОГ-25П", "VOG-25P grenade"),
    "st_device_torch": ("Фонарик", "Flashlight"),
    "device_flare": ("Фальшфейер", "Flare"),
    "binocular": ("Бинокль", "Binoculars"),
    "mutant_flesh_eye": ("Глаз плоти", "Flesh eye"), "mutant_boar_leg": ("Нога кабана", "Boar leg"),
    "mutant_dog_tail": ("Хвост слепого пса", "Blind dog tail"),
    "mutant_psevdodog_tail": ("Хвост псевдособаки", "Pseudodog tail"),
    "mutant_krovosos_jaw": ("Челюсть кровососа", "Bloodsucker jaw"),
    "mutant_burer_hand": ("Рука бюрера", "Burer hand"), "mutant_zombie_hand": ("Рука зомби", "Zombie hand"),
    "mutant_snork_leg": ("Нога снорка", "Snork leg"),
    "mutant_tushkano_head": (None, "Tushkano head"), "mutant_izlom_hand": (None, "Fracture hand"),
    "mutant_cat_tail": (None, "Cat tail"), "mutant_poltergeist_hand": (None, "Poltergeist hand"),
    "mutant_chimera_nail": (None, "Chimera claw"), "mutant_controller_hand": (None, "Controller hand"),
    "mutant_pseudogigant_nail": (None, "Pseudogiant claw"),
    "st_fp_dev_console_name": (None, "Developer console: spawn"),
    "st_fp_dev_tools_name": (None, "Developer console: tools"),
    "st_ammo_package_name": (None, "Ammo backpack"), "st_products_package_name": (None, "Food backpack"),
    "wpn-ak74u_m1": ("АКС-74У (M1)", "AKS-74U (M1)"),                                    # guess
    "st_wpn_223_pistol": ("Пистолет USP .223", ".223 USP pistol"),                         # guess
    "st_wpn_bozar": ("Бозар", "Bozar"),                                                    # guess
    "st_wpn_m1891": (None, "Mosin rifle"), "st_wpn_aek971": (None, "AEK-971"),
    "st_wpn_vepr": (None, "Vepr-12 Molot"), "st_wpn_ak74u_up": (None, "AKS-74U M1"),
    "killer_outfit_name": (None, "Mercenary suit"),
    "monolit_scientific_outfit_name": (None, "Monolith scientific suit"),
    "red_ecolog_outfit_name": (None, "SSP-99 “Ecologist” suit"),
    "green_ecolog_outfit_name": (None, "SSP-99M “VEGA” suit"),
    "csky_standart_outfit_name": (None, "CS-2 armored suit"),
    "bandit_heavy_outfit_name": (None, "Bandit armored suit"),
    "dolg_scientific_outfit_name": (None, "PSZ-9Md “Universal Protection”"),
    "dolg_skat_light_outfit_name": (None, "SKAT-9 “Duty”"),
    "dolg_black_exoskeleton_name": (None, "“Duty” exoskeleton"),
    "svoboda_light2_outfit_name": (None, "Reinforced “Wind of Freedom” suit"),
    "svoboda_scientific_outfit_name": (None, "“Freedom” scientific suit"),
    "outfit_soldier_name": (None, "Army body armor"), "outfit2_soldier_name": (None, "Improved army body armor"),
    "military_skat_name": (None, "SKAT-9M armored suit"),
    "st_shilov_rukzak": (None, "Furgon's backpack"), "st_fp_mil_rpg7": (None, "RPG-7 “Resonance”"),
    "st_fp_impounded_goods": (None, "Belongings of a dead Freedom member"),
    "st_fp_master_outfit": (None, "“Wind of Freedom” (spare set)"), "st_fp_outpost_pda": (None, "Outpost PDA"),
    "st_pda_for_quests_name": (None, "Missing stalker's PDA"), "st_fp_dnk_sample": (None, "DNA sample"),
    "sleeping_bag_title": (None, "Sleeping bag"),
    "dolg_holeman_case_title": (None, "Sergeant Nalivaiko's flash drive"),
    "freedom_boss_case_title": (None, "Chekhov's flash drive"),
    "army_driver_case_title": (None, "Driver Khaletsky's flash drive"),
    "stalker_messenger_case_title": (None, "Vasyan's flash drive"),
    "bandit_boss_case_title": (None, "Yoga's flash drive"),
    "stalker_avoska_case_title": (None, "Smuggler Avoska's flash drive"),
    "stalker_wild_napr_case_title": (None, "Wild Napr's flash drive"),
    "renegade_baron_case_title": (None, "Baron's flash drive"),
    "army_sviridov_case_title": (None, "Colonel Sviridov's flash drive"),
}
for rank, e in ((100, "Rookie"), (200, "Pathfinder"), (400, "Stalker"), (600, "Experienced"),
                (800, "Veteran"), (1000, "Master"), (1100, "Elite"), (1200, "Hero of the Zone")):
    IDS["st_medal_%d_title" % rank] = (None, "“%s” rank medal" % e)

# --- spawner-only names: section -> (rus, eng)
SECT = {
    "m_rat_e": ("Мёртвая крыса", "Dead rat"),
    "stationary_mgun": ("Стационарный пулемёт", "Mounted machine gun"),
    "harmonica_a": ("Губная гармошка", "Harmonica"),
    "hand_radio": ("Ручная рация", "Hand radio"),
    "document": ("Документ", "Document"),
    "wpn_rpg7_missile": ("Граната ОГ-7В (РПГ-7)", "OG-7V grenade (RPG-7)"),
    "helicopter_missile": ("Ракета вертолёта (ВОГ-25)", "Helicopter missile (VOG-25)"),
    "ammo_9x18_pbp": ("Патроны 9х18 мм ПБП", "9x18 mm PBP rounds"),
}


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def realid(i):
    return re.match(r"^[a-z0-9_.\-]+$", i) is not None


def main():
    layers = [L.ORIG_CFG, L.CORE_CFG, L.ADDON_CFG]
    secs = {}
    for b in layers:
        L.read_ltx(b, secs)
    # our own generated file is skipped so the output is rebuilt from scratch, not from itself
    rus, eng = L.read_strings("rus", layers, ("fp_names.xml",)), L.read_strings("eng", layers, ("fp_names.xml",))

    # skill books: "Combat tactics: «<weapon eng name>»" built from the weapon section
    for s in list(secs):
        m = re.match(r"^skill_book_(.+)$", s)
        if not m or s == "skill_book":
            continue
        tid = L.resolve(secs, s, "inv_name")
        wn = None
        for w in ("wpn_" + m.group(1), "wpn_" + m.group(1).replace("-", "")):
            wn = L.resolve(secs, w, "inv_name")
            if wn:
                break
        if tid and wn and eng.get(wn):
            IDS.setdefault(tid, (None, "Combat tactics: “%s”" % eng[wn]))

    rows_r, rows_e = {}, {}
    for i, (r, e) in IDS.items():
        if r and i not in rus:
            rows_r[i] = r
        if e and i not in eng:
            rows_e[i] = e
    for s, (r, e) in SECT.items():
        rows_r["fp_n_" + s] = r
        rows_e["fp_n_" + s] = e

    unknown = []
    # anything the check still reports and no table covers
    for line in open(os.path.join(L.ADDON_CFG, "spawn_list.ltx"), encoding="latin1"):
        n = line.strip()
        if not n or n.startswith("[") or n not in secs:
            continue
        nm = L.resolve(secs, n, "inv_name")
        if not nm or n in SECT:
            continue
        if not realid(nm) and not (nm in rus and nm in eng):
            unknown.append((n, nm))
        elif realid(nm) and nm not in rows_r and nm not in rus:
            unknown.append((n, nm))
        elif realid(nm) and nm not in rows_e and nm not in eng:
            unknown.append((n, nm))
    for n, nm in unknown:
        print("no text for:", n, nm)

    def dump(path, rows, enc_comment):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        body = ['<?xml version="1.0" encoding="windows-1251" ?>', "<string_table>", ""]
        body.append("\t<!-- generated by tools/loc_fill.py; do not edit by hand -->")
        for i in sorted(rows):
            body.append('\t<string id="%s">' % esc(i))
            body.append("\t\t<text>%s</text>" % esc(rows[i]))
            body.append("\t</string>")
        body.append("</string_table>")
        data = "\r\n".join(body) + "\r\n"
        open(path, "wb").write(data.encode("cp1251", "replace"))

    dump(os.path.join(OUT, "rus", "fp_names.xml"), rows_r, "")
    dump(os.path.join(OUT, "eng", "fp_names.xml"), rows_e, "")
    for l in OTHER:
        dump(os.path.join(OUT, l, "fp_names.xml"), rows_e, "")
    print("rus:", len(rows_r), "eng:", len(rows_e), "unknown:", len(unknown))
    return 1 if unknown else 0


if __name__ == "__main__":
    sys.exit(main())
