"""
Build the Witcher III dataset directly from the cloned repo images.
No running API or .NET SDK required.

What it does
────────────
• Reads images from  _witcher_repo/image/{category}/
• Deduplicates armor/weapon duplicates (spaced vs underscore filenames)
• Copies every unique image to  images/{category}/
• Writes four CSVs in the project root:
    characters.csv  |  monsters.csv  |  weapons.csv  |  armors.csv

Run:
    python build_dataset.py
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

import pandas as pd

# ── Paths ─────────────────────────────────────────────────────────────────────

REPO_IMAGES = Path("_witcher_repo") / "image"
OUT_IMAGES  = Path("images")
GITHUB_RAW  = "https://raw.githubusercontent.com/diwashrestha/WitcherAPI/master/image"

# ── Name helpers ──────────────────────────────────────────────────────────────

# Hand-crafted corrections for squashed CamelCase / concat filenames
NAME_CORRECTIONS: dict[str, str] = {
    "anna_henrietta":        "Anna Henrietta",
    "anna":                  "Anna",
    "blueboylugos":          "Blueboy Lugos",
    "bloody_baron":          "Bloody Baron",
    "caranthir":             "Calanthe",   # override below if needed
    "dijkstra":              "Sigismund Dijkstra",
    "dudu":                  "Dudu Biberveldt",
    "elihal":                "Elihal",
    "emhyr_var_emreis":      "Emhyr var Emreis",
    "fringilla":             "Fringilla Vigo",
    "geralt_of_rivia":       "Geralt of Rivia",
    "hjalmar":               "Hjalmar an Craite",
    "jonny_godling":         "Johnny (Godling)",
    "keira":                 "Keira Metz",
    "kingbran":              "King Bran",
    "mirrorman":             "Gaunter O'Dimm",
    "morvran_voorhis":       "Morvran Voorhis",
    "mousesack":             "Mousesack",
    "philippa":              "Philippa Eilhart",
    "radovid":               "Radovid V",
    "roach":                 "Roach",
    "roche":                 "Vernon Roche",
    "uma":                   "Uma",
    "vesemir":               "Vesemir",
    "vivaldi":               "Vimme Vivaldi",
    "weavess":               "Weavess",
    "whispess":              "Whispess",
    "whoresonjr":            "Whoreson Junior",
    "yennefer_of_vengerberg":"Yennefer of Vengerberg",
    "zoltan":                "Zoltan Chivay",
    # monsters
    "armoredarachas":        "Armored Arachas",
    "beast_beauclair":       "Beast of Beauclair",
    "botchling":             "Botchling",
    "cloud_giant":           "Cloud Giant",
    "dettlaff_vampire":      "Dettlaff van der Eretein",
    "devilbythewell":        "Devil by the Well",
    "earthelemental":        "Earth Elemental",
    "ekhidna":               "Ekhidna",
    "endregadrone":          "Endrega Drone",
    "endregawarrior":        "Endrega Warrior",
    "endregaworker":         "Endrega Worker",
    "fireelemental":         "Fire Elemental",
    "forktail":              "Forktail",
    "gravehag":              "Grave Hag",
    "griffin":               "Griffin",
    "hagubman":              "Hagubman",
    "harrisi":               "Harrisi",
    "highervampire":         "Higher Vampire",
    "houndofthewildhunt":    "Hound of the Wild Hunt",
    "howler":                "Howler",
    "icegiant":              "Ice Giant",
    "icetroll":              "Ice Troll",
    "jennyothewoods":        "Jenny o' the Woods",
    "katakan":               "Katakan",
    "leshen":                "Leshen",
    "nightwraith":           "Night Wraith",
    "noonwraith":            "Noon Wraith",
    "protofleder":           "Protofleder",
    "rocktroll":             "Rock Troll",
    "rotfiend":              "Rotfiend",
    "royalwyvern":           "Royal Wyvern",
    "succubus":              "Succubus",
    "sylvan":                "Sylvan",
    "theapiarianphantom":    "The Apiarian Phantom",
    "thedragonoffyresdal":   "The Dragon of Fyresdal",
    "therazane":             "Therazane",
    "thewhitelady":          "The White Lady",
    "toad_prince":           "Toad Prince",
    "ulfhedinn":             "Ulfhedinn",
    "venomousarachas":       "Venomous Arachas",
    "waterhag":              "Water Hag",
    "werewolf":              "Werewolf",
    "whamawham":             "Wham-a-Wham",
    "wild_boar":             "Wild Boar",
    # weapons
    "addan_deith":           "Addan Deith",
    "aerondight":            "Aerondight",
    "blade_from_the_bits":   "Blade from the Bits",
    "blade_of_ys":           "Blade of Ys",
    "breath_of_the_north":   "Breath of the North",
    "bremervoord_blade":     "Bremervoord Blade",
    "clan_hindar_sword":     "Clan Hindar Sword",
    "crossbow_feline":       "Feline Crossbow",
    "crossbow_feline_legend":"Legendary Feline Crossbow",
    "crossbow_geralt":       "Geralt's Crossbow",
    "crossbow_magic":        "Magic Crossbow",
    "crossbow_master":       "Master Crossbow",
    "crossbow_ravix":        "Ravix Crossbow",
    "crossbow_relic":        "Relic Crossbow",
    "crossbow_skellige":     "Skellige Crossbow",
    "crossbow_toussaint":    "Toussaint Crossbow",
    "crossbow_ursine":       "Ursine Crossbow",
    "death_from_above":      "Death from Above",
    "dorian_sword":          "Dorian Sword",
    "dwarven_blade":         "Dwarven Blade",
    "elven_crossbow":        "Elven Crossbow",
    "elven_steel_sword":     "Elven Steel Sword",
    "faroe_blade":           "Faroe Blade",
    "feline_silver":         "Feline Silver Sword",
    "flaming_rose_sword":    "Flaming Rose Sword",
    "forged_in_fire":        "Forged in Fire",
    "gemmerian_steel_sword": "Gemmerian Steel Sword",
    "gildorf_sword":         "Gildorf Sword",
    "gnomish_gwyhyr":        "Gnomish Gwyhyr",
    "grandmaster_feline_steel_sword":   "Grandmaster Feline Steel Sword",
    "grandmaster_griffin_steel_sword":  "Grandmaster Griffin Steel Sword",
    "grandmaster_legend_wolven_silver": "Grandmaster Legendary Wolven Silver Sword",
    "grandmaster_ursine_steel_sword":   "Grandmaster Ursine Steel Sword",
    "koviri_cutlass":        "Koviri Cutlass",
    "mahakaman_steel_sword": "Mahakaman Steel Sword",
    "maribor_sword":         "Maribor Sword",
    "mastercrafted_silver_sword": "Mastercrafted Silver Sword",
    "ofieri_crossbow":       "Ofieri Crossbow",
    "ofieri_decorated_saber":"Ofieri Decorated Saber",
    "princess_xenthia_sword":"Princess Xenthia's Sword",
    "red_meteorite_steel_sword": "Red Meteorite Steel Sword",
    "scoiataels_steel_sword":"Scoia'tael Steel Sword",
    "skellige_longsword":    "Skellige Longsword",
    "striga_sword":          "Striga Sword",
    "sword_geralt_of_rivia": "Sword of Geralt of Rivia",
    "toussaint_knight_steel_sword": "Toussaint Knight Steel Sword",
    "viper_silver":          "Viper Silver Sword",
    "viper_steel_sword":     "Viper Steel Sword",
    "wolven_silver_sword":   "Wolven Silver Sword",
    # armors
    "alder_folk_boots":      "Alder Folk Boots",
    "angrenian_cuirass":     "Angrenian Cuirass",
    "ard_skellige_aketon":   "Ard Skellige Aketon",
    "assassin_gauntlets":    "Assassin Gauntlets",
    "assassins_trousers":    "Assassin's Trousers",
    "assault_gauntlets":     "Assault Gauntlets",
    "axeman_boot":           "Axeman Boot",
    "axemans_trousers":      "Axeman's Trousers",
    "axemen_gauntlets":      "Axemen Gauntlets",
    "bath_towel":            "Bath Towel",
    "belhaven_brigandine":   "Belhaven Brigandine",
    "bounty_hunter_gambeson":"Bounty Hunter's Gambeson",
    "campaigner_boot":       "Campaigner Boot",
    "cavalry_boot":          "Cavalry Boot",
    "cavalry_gauntlets":     "Cavalry Gauntlets",
    "cavalry_trousers":      "Cavalry Trousers",
    "cavalry_trousers_master":"Master Cavalry Trousers",
    "cidarian_gambeson":     "Cidarian Gambeson",
    "elegant_nilfgaardian_shoes": "Elegant Nilfgaardian Shoes",
    "elegant_skellige_shirt":"Elegant Skellige Shirt",
    "enhanced_feline_armor": "Enhanced Feline Armor",
    "enhanced_feline_gauntlets": "Enhanced Feline Gauntlets",
    "enhanced_legendary_griffin_gauntlets": "Enhanced Legendary Griffin Gauntlets",
    "enhanced_legendary_ursine_armor":      "Enhanced Legendary Ursine Armor",
    "enhanced_ursine_armor": "Enhanced Ursine Armor",
    "eternal_fire_executioner_armor": "Eternal Fire Executioner's Armor",
    "feline_trousers":       "Feline Trousers",
    "freya_warriors_armor":  "Freya's Warriors' Armor",
    "freyas_warriors_armor": "Freya's Warriors' Armor",
    "great_sun_armor":       "Great Sun Armor",
    "griffin_armor":         "Griffin Armor",
    "griffin_boots":         "Griffin Boots",
    "griffin_trousers":      "Griffin Trousers",
    "guardsman_boots":       "Guardsman's Boots",
    "hunting_boots":         "Hunting Boots",
    "hunting_gauntlets":     "Hunting Gauntlets",
    "hunting_trousers":      "Hunting Trousers",
    "impera_brigade_armor":  "Impera Brigade Armor",
    "knight_gauntlets":      "Knight Gauntlets",
    "legendary_griffin_armor":    "Legendary Griffin Armor",
    "legendary_griffin_gauntlets":"Legendary Griffin Gauntlets",
    "lyrian_hardened_leather_trousers": "Lyrian Hardened Leather Trousers",
    "mag_deira_cuirass":     "Mag Deira Cuirass",
    "mahakaman_heavy_armor": "Mahakaman Heavy Armor",
    "mahakaman_trousers":    "Mahakaman Trousers",
    "mastercrafted_griffin_trousers": "Mastercrafted Griffin Trousers",
    "nekker_hide_boots":     "Nekker Hide Boots",
    "nilfgaardian_gauntlets":"Nilfgaardian Gauntlets",
    "nilfgaardian_gaurdsmen_gauntlets": "Nilfgaardian Guardsmen Gauntlets",
    "nilfgaardian_trousers": "Nilfgaardian Trousers",
    "nilfgaardian_trousers_fancy": "Nilfgaardian Fancy Trousers",
    "oathbreaker_armor":     "Oathbreaker Armor",
    "radovid_slippers":      "Radovid's Slippers",
    "reaver_boots":          "Reaver's Boots",
    "salmian_brigandine":    "Salmian Brigandine",
    "sapper_trousers":       "Sapper Trousers",
    "shiadhal_armor":        "Shiadhal's Armor",
    "skellige_breeches":     "Skellige Breeches",
    "spikeroog_aketon":      "Spikeroog Aketon",
    "superior_feline_boots": "Superior Feline Boots",
    "superior_feline_gauntlets": "Superior Feline Gauntlets",
    "superior_legendary_ursine_armor": "Superior Legendary Ursine Armor",
    "superior_ursine_armor": "Superior Ursine Armor",
    "temerian_armor":        "Temerian Armor",
    "temerian_boot":         "Temerian Boot",
    "temerian_gauntlets":    "Temerian Gauntlets",
    "temerian_jacket":       "Temerian Jacket",
    "thyssen_armor":         "Thyssen Armor",
    "toussaint_knights":     "Toussaint Knight's Armor",
    "tracker_boot":          "Tracker's Boot",
    "trackers_gauntlets":    "Tracker's Gauntlets",
    "trackers_trousers":     "Tracker's Trousers",
    "undvik_armor":          "Undvik Armor",
    "undvik_boots":          "Undvik Boots",
    "undvik_chest":          "Undvik Chest",
    "undvik_gloves":         "Undvik Gloves",
    "undvik_trousers":       "Undvik Trousers",
    "ursine_gauntlets":      "Ursine Gauntlets",
    "ursine_trousers":       "Ursine Trousers",
    "verden_archer_gambeson":"Verden Archer's Gambeson",
    "warrior_leather_jacket":"Warrior's Leather Jacket",
    "warriors_leather_jacket":"Warrior's Leather Jacket",
    "witch_hunter_armor":    "Witch Hunter's Armor",
    "wolf_armor":            "Wolf Armor",
    "wolf_gauntlets_enhanced":"Enhanced Wolf Gauntlets",
    "wolf_trousers_enhanced":"Enhanced Wolf Trousers",
    "wolf_trousers_superior":"Superior Wolf Trousers",
    "wolven_armor":          "Wolven Armor",
    "wolven_boots":          "Wolven Boots",
    "yennefers_dress":       "Yennefer's Dress",
    "zireael_armor":         "Zireael Armor",
}

# ── Rich metadata ─────────────────────────────────────────────────────────────

CHARACTER_META: dict[str, dict] = {
    "Geralt of Rivia":       {"Alias":"White Wolf","HairColor":"Milk White","EyeColor":"Amber","Race":"Human (Witcher)","Gender":"Male","Nationality":"Kaedwen","Titles":"Knight of Rivia","Abilities":"Swordsmanship, Alchemy, Signs, Witcher mutations","Profession":"Witcher","Description":"Geralt of Rivia is a legendary witcher of the School of the Wolf. Subjected to additional mutations beyond the standard Trial of the Grasses, he emerged with white hair and extraordinary abilities. He is deeply entangled with the sorceress Yennefer and acts as adoptive father to Ciri."},
    "Yennefer of Vengerberg":{"Alias":"Yen","HairColor":"Black","EyeColor":"Violet","Race":"Half-Elf","Gender":"Female","Nationality":"Vengerberg","Titles":"Mage","Abilities":"Magic, Illusion, Teleportation, Portals","Profession":"Sorceress","Description":"Yennefer of Vengerberg is one of the most powerful sorceresses in the world. Born a hunchback, she was transformed by magic and served on the Chapter of the Gift and the Art. She is Geralt's great love and Ciri's magical mother."},
    "Ciri":                  {"Alias":"Swallow, Lion Cub of Cintra","HairColor":"Ash Blonde","EyeColor":"Green","Race":"Human (Elder Blood)","Gender":"Female","Nationality":"Cintra","Titles":"Princess of Cintra","Abilities":"Elder Blood powers, Swordsmanship, Space-time manipulation","Profession":"Witcher in training","Description":"Cirilla Fiona Elen Riannon, known as Ciri, is the ashen-haired princess of Cintra and Geralt's destiny-linked adoptive daughter. She carries Elder Blood and the power to control space and time."},
    "Triss":                 {"Alias":"Fourteenth of the Hill, Merigold","HairColor":"Chestnut","EyeColor":"Blue","Race":"Human","Gender":"Female","Nationality":"Maribor","Titles":"Mage","Abilities":"Magic, Healing, Portals","Profession":"Sorceress","Description":"Triss Merigold is a powerful sorceress and close friend of Geralt and Yennefer. She is known for her warm personality and her efforts to aid non-humans during the Witch Hunters' persecution."},
    "Dandelion":             {"Alias":"Jaskier","HairColor":"Blonde","EyeColor":"Blue","Race":"Human","Gender":"Male","Nationality":"Redania","Titles":"Poet Laureate","Abilities":"Poetry, Lute, Diplomacy, Charm","Profession":"Bard","Description":"Dandelion, also known as Jaskier in the original Polish, is Geralt's best friend and a famous poet and bard. He chronicles Geralt's adventures and frequently gets both of them into trouble."},
    "Vesemir":               {"Alias":"Old man","HairColor":"White","EyeColor":"Yellow","Race":"Human (Witcher)","Gender":"Male","Nationality":"Kaedwen","Titles":"Master Witcher","Abilities":"Swordsmanship, Alchemy, Teaching","Profession":"Witcher","Description":"Vesemir is the oldest and most experienced witcher alive, serving as a father figure and mentor to Geralt and the other wolves of Kaer Morhen. He takes great pride in the witchers' traditions."},
    "Lambert":               {"Alias":"","HairColor":"Dark Brown","EyeColor":"Yellow","Race":"Human (Witcher)","Gender":"Male","Nationality":"Kaedwen","Titles":"Witcher","Abilities":"Swordsmanship, Alchemy, Signs","Profession":"Witcher","Description":"Lambert is a witcher of the School of the Wolf and one of the few remaining members of the brotherhood. Known for his sharp tongue and sarcastic humor, he is fiercely loyal beneath his abrasive exterior."},
    "Eskel":                 {"Alias":"","HairColor":"Dark","EyeColor":"Yellow","Race":"Human (Witcher)","Gender":"Male","Nationality":"Kaedwen","Titles":"Witcher","Abilities":"Swordsmanship, Alchemy, Signs","Profession":"Witcher","Description":"Eskel is a witcher of the School of the Wolf and one of Geralt's closest friends. Calm and dependable, he bears a scar on his face from a childhood accident with Geralt."},
    "Zoltan Chivay":         {"Alias":"","HairColor":"Red","EyeColor":"Brown","Race":"Dwarf","Gender":"Male","Nationality":"Mahakam","Titles":"","Abilities":"Combat, Smithing, Loyalty","Profession":"Mercenary","Description":"Zoltan Chivay is a dwarf mercenary and one of Geralt's most loyal friends. Direct and good-hearted, he is never afraid to speak his mind or fight for those he cares about."},
    "Sigismund Dijkstra":    {"Alias":"","HairColor":"Blonde (balding)","EyeColor":"Blue","Race":"Human","Gender":"Male","Nationality":"Redania","Titles":"Head of Redanian Intelligence","Abilities":"Espionage, Strategy, Combat","Profession":"Spymaster","Description":"Sigismund Dijkstra is the cunning head of Redanian Intelligence. Despite his bulk and seemingly slow manner, he is one of the sharpest minds in the political game of the Northern Kingdoms."},
    "Emhyr var Emreis":      {"Alias":"White Flame Dancing on the Barrows of his Enemies","HairColor":"Dark","EyeColor":"Dark","Race":"Human","Gender":"Male","Nationality":"Nilfgaard","Titles":"Emperor of Nilfgaard","Abilities":"Leadership, Strategy, Politics","Profession":"Emperor","Description":"Emhyr var Emreis is the Emperor of the Nilfgaardian Empire. Cold and calculating, he orchestrates vast political machinations and seeks Ciri for reasons both political and deeply personal."},
    "Eredin":                {"Alias":"King of the Wild Hunt","HairColor":"None","EyeColor":"Red","Race":"Elf (Aen Elle)","Gender":"Male","Nationality":"Aen Elle","Titles":"King of the Wild Hunt","Abilities":"Magic, Combat, Dimension travel","Profession":"King","Description":"Eredin Bréacc Glas is the terrifying commander of the Wild Hunt, a spectral force that haunts the worlds. He relentlessly pursues Ciri for her Elder Blood powers."},
    "Gaunter O'Dimm":        {"Alias":"Master Mirror, Man of Glass","HairColor":"Dark","EyeColor":"Black","Race":"Unknown","Gender":"Male","Nationality":"Unknown","Titles":"Master Mirror","Abilities":"Omnipotence, Time manipulation, Wish granting","Profession":"Merchant of Mirrors","Description":"Gaunter O'Dimm, also known as Master Mirror or Man of Glass, is an enigmatic and supremely powerful entity. He appears as a simple merchant but his true nature is far more sinister and unfathomable."},
    "Cerys":                 {"Alias":"Cerys an Craite, Sparrowhawk","HairColor":"Red","EyeColor":"Blue","Race":"Human","Gender":"Female","Nationality":"Skellige","Titles":"Queen of Skellige","Abilities":"Combat, Leadership, Strategy","Profession":"Queen","Description":"Cerys an Craite is the brave and intelligent daughter of Jarl Crach an Craite. She competed with her brother Hjalmar for the throne of Skellige and is known as Sparrowhawk for her cunning."},
    "Hjalmar an Craite":     {"Alias":"","HairColor":"Red","EyeColor":"Blue","Race":"Human","Gender":"Male","Nationality":"Skellige","Titles":"Jarl","Abilities":"Combat, Leadership","Profession":"Warrior","Description":"Hjalmar an Craite is the bold and brash son of Crach an Craite and brother to Cerys. He aspires to become King of Skellige through glory in battle rather than political cunning."},
    "Philippa Eilhart":      {"Alias":"","HairColor":"Dark","EyeColor":"Brown","Race":"Human","Gender":"Female","Nationality":"Redania","Titles":"Mage","Abilities":"Polymorph (owl), Magic, Politics","Profession":"Sorceress","Description":"Philippa Eilhart is one of the most politically savvy and ruthless sorceresses. A founding member of the Lodge of Sorceresses, she uses her magical abilities and sharp intellect to manipulate events across the Northern Kingdoms."},
    "Keira Metz":            {"Alias":"","HairColor":"Blonde","EyeColor":"Green","Race":"Human","Gender":"Female","Nationality":"Kaedwen","Titles":"Mage","Abilities":"Magic, Alchemy, Healing","Profession":"Sorceress","Description":"Keira Metz is a sorceress and former royal advisor to King Foltest. Pragmatic and independent, she maintains a hideout in Midcopse, Velen, practicing magic away from political intrigues."},
    "Bloody Baron":          {"Alias":"The Bloody Baron","HairColor":"Dark Brown","EyeColor":"Brown","Race":"Human","Gender":"Male","Nationality":"Temeria","Titles":"Baron","Abilities":"Combat, Command","Profession":"Baron","Description":"Philip Strenger, known as the Bloody Baron, is the self-proclaimed ruler of Crow's Perch in Velen. A complex man with a troubled past and family, his story is one of The Witcher 3's most memorable questlines."},
    "Radovid V":             {"Alias":"Radovid the Stern","HairColor":"Blonde","EyeColor":"Blue","Race":"Human","Gender":"Male","Nationality":"Redania","Titles":"King of Redania","Abilities":"Strategy, Leadership, Magic resistance","Profession":"King","Description":"Radovid V, known as the Stern, is the King of Redania. Once intelligent and charismatic, he descended into paranoid madness, ruthlessly persecuting mages and non-humans throughout his kingdom."},
    "Letho":                 {"Alias":"The Kingslayer","HairColor":"None (bald)","EyeColor":"Yellow","Race":"Human (Witcher)","Gender":"Male","Nationality":"Kovir","Titles":"Witcher","Abilities":"Swordsmanship, Alchemy, Signs","Profession":"Witcher","Description":"Letho of Gulet is a massive witcher from the School of the Viper. He served as a kingslayer for the Nilfgaardian Empire, assassinating rulers to destabilize the Northern Kingdoms."},
    "Anna Henrietta":        {"Alias":"Duchess Stregobor","HairColor":"Dark Brown","EyeColor":"Brown","Race":"Human","Gender":"Female","Nationality":"Toussaint","Titles":"Duchess of Toussaint","Abilities":"Leadership, Sword fighting","Profession":"Duchess","Description":"Anna Henrietta is the proud and passionate Duchess of Toussaint, ruler of the vineyard duchy in Blood and Wine. Her fierce temper is matched only by her deep love for her homeland."},
    "Morvran Voorhis":       {"Alias":"","HairColor":"Dark","EyeColor":"Dark","Race":"Human","Gender":"Male","Nationality":"Nilfgaard","Titles":"General","Abilities":"Military command, Combat","Profession":"General","Description":"Morvran Voorhis is a high-ranking Nilfgaardian general and a skilled gwent player. He is known for his cold efficiency on and off the battlefield."},
    "Crach":                 {"Alias":"Crach an Craite","HairColor":"Red","EyeColor":"Blue","Race":"Human","Gender":"Male","Nationality":"Skellige","Titles":"Jarl of Ard Skellig","Abilities":"Combat, Seafaring, Leadership","Profession":"Jarl","Description":"Crach an Craite is the powerful Jarl of Ard Skellig and an old friend of Geralt. A formidable warrior, he is respected across all of Skellige for his strength and honor."},
    "Fringilla Vigo":        {"Alias":"","HairColor":"Black","EyeColor":"Dark","Race":"Human","Gender":"Female","Nationality":"Nilfgaard","Titles":"Mage","Abilities":"Magic, Political manipulation","Profession":"Sorceress","Description":"Fringilla Vigo is a Nilfgaardian sorceress and a rival of Yennefer. She serves the Empire with her considerable magical talents."},
    "Avallach":              {"Alias":"The Sage","HairColor":"White","EyeColor":"Dark","Race":"Elf (Aen Elle)","Gender":"Male","Nationality":"Aen Elle","Titles":"The Sage","Abilities":"Magic, Prophecy, Medicine","Profession":"Sage","Description":"Avallach is an ancient Aen Elle elf and powerful mage known as The Sage. He is deeply connected to Ciri and her Elder Blood lineage."},
    "Caranthir":             {"Alias":"","HairColor":"None","EyeColor":"Red","Race":"Elf (Aen Elle)","Gender":"Male","Nationality":"Aen Elle","Titles":"Navigator","Abilities":"Navigation magic, Combat, Portal creation","Profession":"Wild Hunt Navigator","Description":"Caranthir is the navigator of the Wild Hunt, capable of opening portals between worlds. He serves directly under Eredin and acts as the fleet's guide through the multiverse."},
    "Priscilla":             {"Alias":"Callonetta","HairColor":"Blonde","EyeColor":"Blue","Race":"Human","Gender":"Female","Nationality":"Novigrad","Titles":"","Abilities":"Singing, Acting, Lute","Profession":"Actress/Singer","Description":"Priscilla is a talented actress and singer in Novigrad, closely associated with Dandelion. Her sweet voice and kind nature make her beloved by the city's population."},
    "Roach":                 {"Alias":"","HairColor":"Brown (Mare)","EyeColor":"Brown","Race":"Horse","Gender":"Female","Nationality":"N/A","Titles":"Geralt's Horse","Abilities":"Speed, Loyalty, Navigation","Profession":"Witcher's Mount","Description":"Roach is the name Geralt gives to all his horses throughout his life. The current Roach is a chestnut mare who serves as his loyal and spirited companion across the Continent."},
    "Vernon Roche":          {"Alias":"","HairColor":"Brown","EyeColor":"Brown","Race":"Human","Gender":"Male","Nationality":"Temeria","Titles":"Commander","Abilities":"Combat, Leadership, Intelligence","Profession":"Commander of the Blue Stripes","Description":"Vernon Roche is the former commander of the Blue Stripes, Temeria's special forces. Fiercely loyal to Temeria, he fights to restore the kingdom even after its fall to Nilfgaard."},
    "Uma":                   {"Alias":"The Ugliest Man Alive","HairColor":"None","EyeColor":"Brown","Race":"Human (cursed)","Gender":"Male","Nationality":"Unknown","Titles":"","Abilities":"None (while cursed)","Profession":"Servant","Description":"Uma is a small, ugly creature living at Crow's Perch. In reality he is a powerful individual cursed into this form, whose identity is central to the main quest of The Witcher 3."},
}

MONSTER_META: dict[str, dict] = {
    "Alghoul":      {"Class":"Necrophage","VulnerableTo":"Necrophage Oil, Igni","Occurrence":"Velen, Skellige, graveyards","Description":"Alghouls are more powerful variants of ghouls that have fed on enough corpses to grow bony protrusions. Unlike ghouls they can fight in daylight and are significantly more aggressive."},
    "Arachas":      {"Class":"Insectoid","VulnerableTo":"Insectoid Oil, Igni","Occurrence":"Swamps of Velen, White Orchard","Description":"Arachas are giant spider-like creatures that lurk in swamps and dense forests. They ambush prey by hiding under the ground and bursting upward to drag victims into their burrows."},
    "Armored Arachas":{"Class":"Insectoid","VulnerableTo":"Insectoid Oil, Igni","Occurrence":"Swamps of Velen","Description":"Armored Arachas are larger, hardier variants of regular arachas covered in thick bony plates. Their armor makes them highly resistant to physical damage."},
    "Bear":         {"Class":"Beast","VulnerableTo":"Beast Oil, Igni","Occurrence":"Skellige, forests","Description":"Bears are large predatory beasts found mainly in Skellige. Despite being natural animals, their ferocity and size make them dangerous opponents even for witchers."},
    "Beast of Beauclair":{"Class":"Vampire","VulnerableTo":"Vampire Oil, Yrden","Occurrence":"Toussaint","Description":"The Beast of Beauclair terrorized the duchy of Toussaint for years. This ancient creature is revealed to be a higher vampire of immense power with a complex and tragic story."},
    "Berserker":    {"Class":"Cursed","VulnerableTo":"Cursed Oil, Moon Dust","Occurrence":"Skellige","Description":"Berserkers are warriors from Skellige who can transform into bears due to a powerful curse. They appear human by day but become savage bear-like creatures when battle-rage takes them."},
    "Botchling":    {"Class":"Cursed","VulnerableTo":"Cursed Oil, Yrden","Occurrence":"Velen, farmsteads","Description":"A botchling is a small, malevolent creature born from improperly buried miscarried fetuses or murdered infants. It feeds on pregnant women's blood and is notoriously difficult to destroy permanently."},
    "Bruxa":        {"Class":"Vampire","VulnerableTo":"Vampire Oil, Yrden","Occurrence":"Toussaint, Velen","Description":"A bruxa is a higher vampire that can take the form of a beautiful woman. In combat she transforms into a bat-like monster capable of powerful sonic attacks and extreme speed."},
    "Caretaker":    {"Class":"Relict","VulnerableTo":"Relict Oil, Dimeritium Bomb","Occurrence":"Hearts of Stone (Olgierd's manor)","Description":"The Caretaker is a unique ghostly entity serving Gaunter O'Dimm, residing in the twisted version of Olgierd's manor. It silently sweeps with a scythe that can absorb the life force of its victims."},
    "Chort":        {"Class":"Relict","VulnerableTo":"Relict Oil, Devil's Puffball","Occurrence":"Velen forests","Description":"Chorts are relicts that live in deep forests and cursed grounds. They resemble demonic bulls with tremendous physical power and thick hides that resist most attacks."},
    "Cloud Giant":  {"Class":"Elementa","VulnerableTo":"Elementa Oil, Dimeritium Bomb","Occurrence":"Skellige","Description":"Cloud Giants are enormous elemental beings of air and storm. Found in the high peaks of Skellige, they command lightning and wind and can only be permanently felled with elemental-focused attacks."},
    "Crones":       {"Class":"Relict","VulnerableTo":"Relict Oil, Dimeritium Bomb","Occurrence":"Velen (Crookback Bog)","Description":"The Crones of Crookback Bog — Weavess, Brewess, and Whispess — are three ancient, hideous relicts who pose as gods to the people of Velen and feed on their offerings of children."},
    "Cyclops":      {"Class":"Ogroid","VulnerableTo":"Ogroid Oil, Quen","Occurrence":"Skellige islands","Description":"Cyclopes are massive one-eyed ogroids found in Skellige. They have enormous strength and can hurl boulders at their enemies from a distance."},
    "Dagonet":      {"Class":"Relict","VulnerableTo":"Relict Oil","Occurrence":"Velen","Description":"Dagonet is a unique relict creature encountered during specific quests in Velen. Its exact nature is mysterious and tied to ancient magic."},
    "Dettlaff van der Eretein":{"Class":"Vampire","VulnerableTo":"Vampire Oil, Yrden","Occurrence":"Toussaint","Description":"Dettlaff is an immensely powerful higher vampire and the primary antagonist of Blood and Wine. Emotionally driven and fiercely loyal, his betrayal sets catastrophic events in motion in Toussaint."},
    "Devil by the Well":{"Class":"Specter","VulnerableTo":"Specter Oil, Yrden","Occurrence":"White Orchard (Hovel)","Description":"The Devil by the Well is the ghost of Claer, a young woman drowned in a well by fearful villagers. She haunts the well in White Orchard, cursed to repeat her tragic end forever."},
    "Drowner":      {"Class":"Necrophage","VulnerableTo":"Necrophage Oil, Igni","Occurrence":"Rivers, lakes, swamps","Description":"Drowners are aquatic necrophages — corpses of drowned men reanimated by dark energy. They lurk near water sources and drag prey beneath the surface to drown and feed upon them."},
    "Earth Elemental":{"Class":"Elementa","VulnerableTo":"Elementa Oil, Dimeritium Bomb","Occurrence":"Ruins, treasure vaults","Description":"Earth Elementals are massive constructs of animated stone and soil. They are incredibly durable and can regenerate health by drawing minerals from the ground around them."},
    "Ekhidna":      {"Class":"Hybrid","VulnerableTo":"Hybrid Oil, Thunderbolt","Occurrence":"Skellige coastline","Description":"Ekhidnas are large, predatory sea-birds encountered in the coastal cliffs of Skellige. They are extremely aggressive and swoop down at terrifying speed to strike at prey."},
    "Ekimmara":     {"Class":"Vampire","VulnerableTo":"Vampire Oil, Yrden","Occurrence":"Caves, ruins","Description":"Ekimmaras are lesser vampires that sustain themselves by drinking blood. They are fast and aggressive, relying on repeated bites to overwhelm their prey."},
    "Endrega Drone":{"Class":"Insectoid","VulnerableTo":"Insectoid Oil, Igni","Occurrence":"Velen, Kaedwen forests","Description":"Endrega Drones are the smallest members of the endrega insectoid species. They guard their nests in coordinated swarms, using numbers to overwhelm larger threats."},
    "Endrega Warrior":{"Class":"Insectoid","VulnerableTo":"Insectoid Oil, Igni","Occurrence":"Velen, Kaedwen forests","Description":"Endrega Warriors are the combat caste of endrega colonies, larger and more dangerous than drones. They protect queens and territory with their powerful mandibles."},
    "Endrega Worker":{"Class":"Insectoid","VulnerableTo":"Insectoid Oil, Igni","Occurrence":"Velen, Kaedwen forests","Description":"Endrega Workers maintain and build endrega nests. Although not primarily fighters, they will swarm and attack any intruder threatening their colony."},
    "Erynia":       {"Class":"Hybrid","VulnerableTo":"Hybrid Oil, Thunderbolt","Occurrence":"Skellige cliffs","Description":"Erynias are flying hybrid creatures found in Skellige. Similar to harpies, they are attracted to shiny objects and the smell of blood."},
    "Fiend":        {"Class":"Relict","VulnerableTo":"Relict Oil, Dimeritium Bomb","Occurrence":"Velen (Crookback Bog)","Description":"Fiends are enormous bull-like relicts with a third eye on their foreheads capable of hypnotizing prey. They are among the most fearsome creatures in Velen."},
    "Fire Elemental":{"Class":"Elementa","VulnerableTo":"Elementa Oil, Aard, Dimeritium Bomb","Occurrence":"Ruins, laboratories","Description":"Fire Elementals are constructs of living flame created by powerful magic. Immune to fire-based attacks, they can only be subdued with frost, dimeritium, or pure elemental oils."},
    "Foglet":       {"Class":"Necrophage","VulnerableTo":"Necrophage Oil, Yrden","Occurrence":"Swamps, foggy areas","Description":"Foglets are necrophages that generate a magical mist to conceal themselves and confuse prey. They are highly dangerous because they can become invisible and strike from unexpected angles."},
    "Forktail":     {"Class":"Hybrid","VulnerableTo":"Hybrid Oil, Thunderbolt","Occurrence":"Mountains, Skellige","Description":"Forktails are smaller cousins of wyverns distinguished by their forked tails used to deflect blows. They are fast and aggressive aerial predators."},
    "Fugas":        {"Class":"Relict","VulnerableTo":"Relict Oil","Occurrence":"Hearts of Stone","Description":"Fugas is a unique relict creature encountered in the Hearts of Stone expansion. It has an unusual appearance combining features of several different monsters."},
    "Gael":         {"Class":"Specter","VulnerableTo":"Specter Oil, Yrden","Occurrence":"Skellige","Description":"Gael is a spectral creature with origins tied to ancient Skellige mythology. It is encountered during specific quest content related to the islands' dark history."},
    "Gargoyle":     {"Class":"Elementa","VulnerableTo":"Elementa Oil, Dimeritium Bomb","Occurrence":"Novigrad, ruins","Description":"Gargoyles are stone elemental constructs often placed as guardians of important buildings or treasure vaults. They were crafted by mages to serve as eternal sentinels."},
    "Ghoul":        {"Class":"Necrophage","VulnerableTo":"Necrophage Oil, Igni","Occurrence":"Battlefields, cemeteries, crossroads","Description":"Ghouls are undead necrophages that feed on corpses. They are among the most common monsters on the Continent, always found near places of mass death."},
    "Godling":      {"Class":"Relict","VulnerableTo":"Relict Oil","Occurrence":"Velen","Description":"Godlings are small relict creatures, mischievous tricksters who live near humans and feed off their emotions and offerings. Johnny the Godling is a notable example in Velen."},
    "Golem":        {"Class":"Elementa","VulnerableTo":"Elementa Oil, Dimeritium Bomb","Occurrence":"Ruins, mage towers","Description":"Golems are artificial constructs animated by powerful magic, typically created to serve as guardians or laborers. Their stone bodies make them almost impervious to physical attacks."},
    "Grave Hag":    {"Class":"Necrophage","VulnerableTo":"Necrophage Oil, Igni","Occurrence":"Graveyards, old battlefields","Description":"Grave Hags are powerful necrophages that feast on the flesh of the recently dead. They are more intelligent and dangerous than ghouls, capable of setting ambushes."},
    "Griffin":      {"Class":"Hybrid","VulnerableTo":"Hybrid Oil, Thunderbolt","Occurrence":"White Orchard, Velen, Skellige","Description":"Griffins are majestic predators with the body of a lion and wings of an eagle. They are fiercely territorial and will attack anything that encroaches on their hunting grounds."},
    "Hagubman":     {"Class":"Ogroid","VulnerableTo":"Ogroid Oil, Quen","Occurrence":"Velen","Description":"Hagubman is a powerful ogroid creature encountered in Velen. It uses brute strength and thick hide to overwhelm its opponents."},
    "Harpy":        {"Class":"Hybrid","VulnerableTo":"Hybrid Oil, Thunderbolt","Occurrence":"Mountains, open areas","Description":"Harpies are flying hybrid creatures with the upper body of a woman and the lower body of a bird. They are extremely aggressive, attacking in groups and targeting the face and eyes."},
    "Harrisi":      {"Class":"Hybrid","VulnerableTo":"Hybrid Oil","Occurrence":"Toussaint","Description":"Harrisi is a large and unique hybrid creature found in Toussaint during the Blood and Wine expansion. Its unusual anatomy makes it a formidable aerial predator."},
    "Higher Vampire":{"Class":"Vampire","VulnerableTo":"Vampire Oil, Yrden","Occurrence":"Toussaint, scattered","Description":"Higher Vampires are the most powerful members of the vampire race. They can change their form freely, are immune to most damage, and cannot be killed permanently — only forced to flee."},
    "Hound of the Wild Hunt":{"Class":"Specter","VulnerableTo":"Specter Oil, Yrden","Occurrence":"Anywhere Wild Hunt appears","Description":"Hounds of the Wild Hunt are spectral, frost-breathing hound creatures that accompany the Wild Hunt. They can phase in and out of reality, making them extremely difficult to fight."},
    "Howler":       {"Class":"Beast","VulnerableTo":"Beast Oil","Occurrence":"Velen, Novigrad outskirts","Description":"Howlers are large, wolf-like pack hunters that coordinate attacks with terrifying efficiency. Their haunting calls can disorient prey before the pack closes in."},
    "Hym":          {"Class":"Specter","VulnerableTo":"Specter Oil, Yrden","Occurrence":"Skellige","Description":"A Hym is a specter that attaches itself to a person who has committed a terrible act of betrayal. It feeds on guilt, slowly driving its victim to madness."},
    "Ice Giant":    {"Class":"Ogroid","VulnerableTo":"Ogroid Oil, Igni","Occurrence":"Skellige (Undvik island)","Description":"Ice Giants are colossal ogroid beings found on Undvik in Skellige. The Ice Giant on Undvik, called the Giant of Undvik, terrorized the entire island into abandonment."},
    "Ice Troll":    {"Class":"Ogroid","VulnerableTo":"Ogroid Oil, Igni","Occurrence":"Skellige","Description":"Ice Trolls are large ogroid creatures adapted to cold climates. Unlike their stone counterparts, they are covered in frost and can regenerate in cold conditions."},
    "Jenny o' the Woods":{"Class":"Cursed","VulnerableTo":"Cursed Oil, Yrden","Occurrence":"Midcopse, Velen","Description":"Jenny o' the Woods is the ghost of a young woman named Zula whose faithless lover caused her death. She haunts the fields of Midcopse, attacking travelers who venture there at night."},
    "Katakan":      {"Class":"Vampire","VulnerableTo":"Vampire Oil, Yrden","Occurrence":"Novigrad outskirts, caves","Description":"Katakans are vampires that can turn invisible and create illusions. They are methodical hunters who stalk prey over days before finally striking."},
    "Leshen":       {"Class":"Relict","VulnerableTo":"Relict Oil, Dimeritium Bomb","Occurrence":"Ancient forests of Velen","Description":"Leshens are ancient and highly territorial relict creatures that bond with the forests they inhabit. They command animals and can merge with trees, making them extraordinarily difficult to face."},
    "Nekker":       {"Class":"Necrophage","VulnerableTo":"Necrophage Oil, Igni","Occurrence":"Everywhere (very common)","Description":"Nekkers are small, aggressive necrophages that attack in large swarms from underground burrows. Individually weak, their numbers and burrowing ambushes make them collectively dangerous."},
    "Night Wraith": {"Class":"Cursed","VulnerableTo":"Cursed Oil, Yrden","Occurrence":"Fields, ruins (nighttime)","Description":"Night Wraiths are spirits of women who died violently, condemned to haunt specific areas after dark. They can phase through solid objects and create illusions of themselves."},
    "Noon Wraith":  {"Class":"Cursed","VulnerableTo":"Cursed Oil, Yrden","Occurrence":"Fields (midday)","Description":"Noon Wraiths appear only at high noon, manifesting as the ghosts of young women who died before their wedding. They blind and disorient opponents with intense light."},
    "Panther":      {"Class":"Beast","VulnerableTo":"Beast Oil","Occurrence":"Toussaint","Description":"Panthers are large predatory cats found in the sun-drenched duchy of Toussaint. Fast and stealthy, they ambush prey from tall grass or rocky outcroppings."},
    "Protofleder":  {"Class":"Vampire","VulnerableTo":"Vampire Oil, Yrden","Occurrence":"Caves, Toussaint","Description":"Protofleders are large bat-like lesser vampires that hunt in dark caves. They are considered one of the more primitive forms of vampire."},
    "Rock Troll":   {"Class":"Ogroid","VulnerableTo":"Ogroid Oil, Quen","Occurrence":"Mountains, ruins","Description":"Rock Trolls are huge stone-covered ogroids with surprisingly good-natured temperaments unless provoked. They can regenerate by consuming rocks and minerals."},
    "Rotfiend":     {"Class":"Necrophage","VulnerableTo":"Necrophage Oil, Igni","Occurrence":"Swamps, battlefields","Description":"Rotfiends are bloated necrophages that explode violently when killed, releasing toxic gas. Players must step back when defeating them to avoid the deadly detonation."},
    "Royal Wyvern": {"Class":"Hybrid","VulnerableTo":"Hybrid Oil, Thunderbolt","Occurrence":"Skellige","Description":"Royal Wyverns are the largest and most powerful variety of wyvern. Their sheer size and strength, combined with venomous tail attacks, make them extremely dangerous prey."},
    "Siren":        {"Class":"Hybrid","VulnerableTo":"Hybrid Oil, Aard","Occurrence":"Skellige coastal waters","Description":"Sirens are flying aquatic hybrids that lure sailors with their song before attacking. They are found in large numbers around Skellige's island chains."},
    "Succubus":     {"Class":"Vampire","VulnerableTo":"Vampire Oil, Yrden","Occurrence":"Novigrad, Velen","Description":"Succubi are vampire-like creatures that feed on life energy through seduction. Contrary to common belief, they do not necessarily kill their victims — many leading long lives as companions."},
    "Sylvan":       {"Class":"Relict","VulnerableTo":"Relict Oil, Dimeritium Bomb","Occurrence":"Velen pastures","Description":"Sylvans (also called Pesta or Willowers) are goat-like relict creatures. Despite their fearsome appearances, they are highly intelligent, philosophical, and surprisingly reasonable."},
    "The Apiarian Phantom":{"Class":"Specter","VulnerableTo":"Specter Oil, Yrden","Occurrence":"Velen (Honeyfill Meadworks)","Description":"The Apiarian Phantom is a ghostly specter haunting an apiary in Velen. It has a disturbing connection to a young boy found in the area."},
    "The Dragon of Fyresdal":{"Class":"Draconid","VulnerableTo":"Draconid Oil, Grapeshot","Occurrence":"Skellige (Fyresdal)","Description":"The Dragon of Fyresdal is an ice-breathing draconid terrorizing the village of Fyresdal in Skellige. Encountered during a questline in Hearts of Stone content."},
    "Therazane":    {"Class":"Elementa","VulnerableTo":"Elementa Oil, Dimeritium Bomb","Occurrence":"Skellige (Undvik)","Description":"Therazane is a massive earth elemental found on the island of Undvik in Skellige. She is a powerful entity of living stone that guards ancient paths."},
    "The White Lady":{"Class":"Cursed","VulnerableTo":"Cursed Oil, Yrden","Occurrence":"Velen","Description":"The White Lady is the spirit of a woman who committed suicide after her lover's death on the battlefield. She haunts the location of her death, attacking those who disturb her."},
    "Toad Prince":  {"Class":"Cursed","VulnerableTo":"Cursed Oil, Yrden","Occurrence":"Oxenfurt (Hearts of Stone)","Description":"The Toad Prince is a powerful cursed entity residing beneath Oxenfurt's sewers. It is the main boss of the opening quest in Hearts of Stone and has connections to the Ofieri mages."},
    "Ulfhedinn":    {"Class":"Cursed","VulnerableTo":"Cursed Oil, Moon Dust","Occurrence":"Skellige","Description":"Ulfhedinn are berserkers who have lost all control of their transformations, permanently trapped in bear-form. They are among the most feared enemies on the Skellige islands."},
    "Venomous Arachas":{"Class":"Insectoid","VulnerableTo":"Insectoid Oil, Igni, Golden Oriole","Occurrence":"Swamps of Velen","Description":"Venomous Arachas are arachas variants that inflict a deadly, persistent venom with their attacks. The poison is potent enough to kill unprepared witchers within minutes."},
    "Water Hag":    {"Class":"Necrophage","VulnerableTo":"Necrophage Oil, Igni","Occurrence":"Rivers, lakes, swamps","Description":"Water Hags are necrophages that dwell in marshes and river banks. They gain great strength when standing in water and will try to drag opponents into the shallows."},
    "Werewolf":     {"Class":"Cursed","VulnerableTo":"Cursed Oil, Moon Dust","Occurrence":"Velen, Skellige","Description":"Werewolves are humans cursed to transform into wolf-like creatures, typically on nights of the full moon. The curse can come from a bite, a spell, or even a bargain with a dark force."},
    "Wham-a-Wham":  {"Class":"Ogroid","VulnerableTo":"Ogroid Oil, Quen","Occurrence":"Skellige","Description":"Wham-a-Whams are massive ogroid giants with enormous stone clubs. They are slow but devastatingly powerful, capable of leveling trees and structures with a single swing."},
    "Wild Boar":    {"Class":"Beast","VulnerableTo":"Beast Oil","Occurrence":"Forests everywhere","Description":"Wild Boars are aggressive animals found throughout the Continent's forests. While not supernatural, the largest specimens are powerful enough to seriously injure unprepared travelers."},
    "Wolf":         {"Class":"Beast","VulnerableTo":"Beast Oil","Occurrence":"Forests, mountains","Description":"Wolves are natural predators that hunt in coordinated packs. While individually manageable for a witcher, a large pack can overwhelm even experienced fighters."},
    "Wyvern":       {"Class":"Hybrid","VulnerableTo":"Hybrid Oil, Thunderbolt","Occurrence":"Mountains, open plains","Description":"Wyverns are large winged reptilians — lesser relatives of true dragons. They are territorial predators that strike from above, using their venomous tails to weaken prey."},
}

WEAPON_META: dict[str, dict] = {
    "Aerondight":                       {"Category":"Relic","Type":"Silver Sword","Damage":"330-340","Effects":"Charge on kill, +5% damage per charge (max 10)","Weight":1.67,"Price":7300},
    "Zireael":                          {"Category":"Relic","Type":"Steel Sword","Damage":"249-305","Effects":"+10% critical hit chance","Weight":1.67,"Price":6800},
    "Addan Deith":                      {"Category":"Relic","Type":"Silver Sword","Damage":"260-318","Effects":"Poison on hit","Weight":1.67,"Price":4200},
    "Viper Steel Sword":                {"Category":"Relic","Type":"Steel Sword","Damage":"107-131","Effects":"+10% critical hit chance, +25% critical hit damage","Weight":1.59,"Price":882},
    "Viper Silver Sword":               {"Category":"Relic","Type":"Silver Sword","Damage":"107-131","Effects":"+10% critical hit chance, +25% critical hit damage","Weight":1.59,"Price":882},
    "Blade of Ys":                      {"Category":"Relic","Type":"Steel Sword","Damage":"269-329","Effects":"+2% Adrenaline point gain","Weight":1.67,"Price":5100},
    "Aerondight":                       {"Category":"Relic","Type":"Silver Sword","Damage":"330-340","Effects":"Charges on kill; each charge increases damage","Weight":1.67,"Price":7300},
    "Gnomish Gwyhyr":                   {"Category":"Relic","Type":"Steel Sword","Damage":"165-202","Effects":"+10% experience from humans and nonhumans","Weight":1.67,"Price":3100},
    "Toussaint Knight Steel Sword":     {"Category":"Crafted","Type":"Steel Sword","Damage":"240-294","Effects":"+10% bonus experience from humans","Weight":1.67,"Price":2760},
    "Grandmaster Feline Steel Sword":   {"Category":"Crafted","Type":"Steel Sword","Damage":"253-309","Effects":"+100% critical hit damage, Poison on hit","Weight":1.67,"Price":3800},
    "Grandmaster Griffin Steel Sword":  {"Category":"Crafted","Type":"Steel Sword","Damage":"244-298","Effects":"+200 sign intensity","Weight":1.67,"Price":3800},
    "Grandmaster Ursine Steel Sword":   {"Category":"Crafted","Type":"Steel Sword","Damage":"280-342","Effects":"+5% attack power per active Witcher set piece","Weight":1.67,"Price":3800},
    "Grandmaster Legendary Wolven Silver Sword":{"Category":"Crafted","Type":"Silver Sword","Damage":"274-335","Effects":"+50 armor penetration, +50% critical hit damage","Weight":1.67,"Price":3800},
    "Feline Silver Sword":              {"Category":"Crafted","Type":"Silver Sword","Damage":"138-168","Effects":"+10% critical hit chance, Poison on hit","Weight":1.50,"Price":1800},
    "Wolven Silver Sword":              {"Category":"Crafted","Type":"Silver Sword","Damage":"160-196","Effects":"+5% attack power per active Witcher set piece","Weight":1.60,"Price":2400},
    "Mastercrafted Silver Sword":       {"Category":"Crafted","Type":"Silver Sword","Damage":"176-215","Effects":"+35 armor penetration","Weight":1.67,"Price":2940},
    "Skellige Longsword":               {"Category":"Common","Type":"Steel Sword","Damage":"132-161","Effects":"","Weight":1.70,"Price":1100},
    "Mahakaman Steel Sword":            {"Category":"Common","Type":"Steel Sword","Damage":"95-116","Effects":"","Weight":1.65,"Price":890},
    "Crossbow":                         {"Category":"Common","Type":"Crossbow","Damage":"15","Effects":"","Weight":1.00,"Price":120},
    "Feline Crossbow":                  {"Category":"Crafted","Type":"Crossbow","Damage":"40","Effects":"+15% critical hit chance","Weight":0.90,"Price":800},
    "Ursine Crossbow":                  {"Category":"Crafted","Type":"Crossbow","Damage":"60","Effects":"+50 armor penetration","Weight":1.00,"Price":1200},
    "Elven Crossbow":                   {"Category":"Relic","Type":"Crossbow","Damage":"80","Effects":"+20% critical hit chance","Weight":0.85,"Price":2800},
    "Ofieri Crossbow":                  {"Category":"Relic","Type":"Crossbow","Damage":"75","Effects":"+25% damage to humans","Weight":0.90,"Price":2200},
}

ARMOR_META: dict[str, dict] = {
    "Wolven Armor":                     {"Type":"Chest","Category":"Crafted","Protection":"120-147","Effects":"+5% attack power per active Witcher set piece","Weight":10.0,"Price":2400},
    "Wolven Boots":                     {"Type":"Boots","Category":"Crafted","Protection":"45-55","Effects":"+5% attack power per active Witcher set piece","Weight":3.5,"Price":900},
    "Griffin Armor":                    {"Type":"Chest","Category":"Crafted","Protection":"110-134","Effects":"+20% sign intensity per active Griffin set piece","Weight":9.5,"Price":2200},
    "Griffin Boots":                    {"Type":"Boots","Category":"Crafted","Protection":"40-49","Effects":"+10% sign intensity per active Griffin set piece","Weight":3.0,"Price":830},
    "Ursine Gauntlets":                 {"Type":"Gauntlets","Category":"Crafted","Protection":"50-61","Effects":"+5% attack power per active Witcher set piece","Weight":2.5,"Price":850},
    "Ursine Trousers":                  {"Type":"Trousers","Category":"Crafted","Protection":"70-85","Effects":"+5% attack power per active Witcher set piece","Weight":5.0,"Price":1200},
    "Enhanced Feline Armor":            {"Type":"Chest","Category":"Crafted","Protection":"95-116","Effects":"+10% critical hit chance, +25% critical hit damage","Weight":8.0,"Price":1900},
    "Enhanced Ursine Armor":            {"Type":"Chest","Category":"Crafted","Protection":"130-159","Effects":"+5% attack power per active Ursine piece","Weight":11.0,"Price":2600},
    "Legendary Griffin Armor":          {"Type":"Chest","Category":"Crafted","Protection":"125-153","Effects":"+20% sign intensity per active Griffin set piece","Weight":9.5,"Price":3000},
    "Superior Legendary Ursine Armor":  {"Type":"Chest","Category":"Crafted","Protection":"195-238","Effects":"+5% attack power, +5 armor per Ursine piece","Weight":12.0,"Price":4200},
    "Temerian Armor":                   {"Type":"Chest","Category":"Common","Protection":"75-91","Effects":"","Weight":8.5,"Price":600},
    "Temerian Boot":                    {"Type":"Boots","Category":"Common","Protection":"30-36","Effects":"","Weight":2.5,"Price":200},
    "Impera Brigade Armor":             {"Type":"Chest","Category":"Common","Protection":"90-110","Effects":"","Weight":9.0,"Price":800},
    "Thyssen Armor":                    {"Type":"Chest","Category":"Common","Protection":"100-122","Effects":"","Weight":9.5,"Price":1000},
    "Undvik Armor":                     {"Type":"Chest","Category":"Common","Protection":"85-104","Effects":"","Weight":9.0,"Price":750},
    "Undvik Boots":                     {"Type":"Boots","Category":"Common","Protection":"35-42","Effects":"","Weight":3.0,"Price":280},
    "Oathbreaker Armor":                {"Type":"Chest","Category":"Common","Protection":"80-98","Effects":"","Weight":8.5,"Price":700},
    "Zireael Armor":                    {"Type":"Chest","Category":"Relic","Protection":"145-177","Effects":"+10% critical hit chance, +25% critical hit damage","Weight":7.5,"Price":4500},
    "Salmian Brigandine":               {"Type":"Chest","Category":"Common","Protection":"65-79","Effects":"","Weight":7.5,"Price":520},
    "Belhaven Brigandine":              {"Type":"Chest","Category":"Common","Protection":"60-73","Effects":"","Weight":7.0,"Price":480},
    "Cidarian Gambeson":                {"Type":"Chest","Category":"Common","Protection":"55-67","Effects":"","Weight":7.0,"Price":400},
    "Mahakaman Heavy Armor":            {"Type":"Chest","Category":"Common","Protection":"105-128","Effects":"","Weight":12.0,"Price":1100},
    "Shiadhal's Armor":                 {"Type":"Chest","Category":"Relic","Protection":"110-134","Effects":"+10% sign intensity","Weight":8.0,"Price":2800},
    "Witch Hunter's Armor":             {"Type":"Chest","Category":"Common","Protection":"70-85","Effects":"","Weight":8.0,"Price":600},
    "Freya's Warriors' Armor":          {"Type":"Chest","Category":"Common","Protection":"80-98","Effects":"","Weight":9.0,"Price":700},
    "Bath Towel":                       {"Type":"Chest","Category":"Special","Protection":"1","Effects":"No protection whatsoever","Weight":0.5,"Price":1},
    "Yennefer's Dress":                 {"Type":"Chest","Category":"Special","Protection":"5","Effects":"Suitable for elegant occasions","Weight":1.5,"Price":50},
}

CHARACTER_BASE = {
    "Alias":"", "HairColor":"", "EyeColor":"", "Race":"Human",
    "Gender":"", "Nationality":"", "Titles":"",
    "Abilities":"", "Profession":"", "Description":"",
}
MONSTER_BASE  = {"Class":"","VulnerableTo":"","Occurrence":"","Description":""}
WEAPON_BASE   = {"Category":"","Type":"","Damage":"","Effects":"","Weight":0.0,"Price":0}
ARMOR_BASE    = {"Type":"","Category":"","Protection":"","Effects":"","Weight":0.0,"Price":0}

# ── Core builder ──────────────────────────────────────────────────────────────

def to_key(stem: str) -> str:
    """Normalise a filename stem to a lookup key."""
    return re.sub(r"[-\s]+", "_", stem.lower())


def to_display_name(stem: str) -> str:
    key = to_key(stem)
    if key in NAME_CORRECTIONS:
        return NAME_CORRECTIONS[key]
    # Generic: replace _ with space, title-case each word
    return re.sub(r"_+", " ", stem).title()


def github_url(category_folder: str, filename: str) -> str:
    return f"{GITHUB_RAW}/{category_folder}/{filename}"


def build_resource(
    repo_folder: str,
    out_folder: str,
    meta_map: dict[str, dict],
    base_fields: dict,
) -> list[dict]:
    src_dir = REPO_IMAGES / repo_folder
    dst_dir = OUT_IMAGES / out_folder
    dst_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict] = []
    seen_names: set[str] = set()

    for img_path in sorted(src_dir.iterdir()):
        if not img_path.is_file():
            continue

        stem = img_path.stem
        ext  = img_path.suffix.lower()
        name = to_display_name(stem)

        # Deduplicate: skip if we've already added this display name
        if name in seen_names:
            continue
        seen_names.add(name)

        # Copy to output images folder
        dst_path = dst_dir / (to_key(stem) + ext)
        shutil.copy2(img_path, dst_path)

        rec: dict = {
            "id":               len(records) + 1,
            "name":             name,
            "imageUrl":         github_url(repo_folder, img_path.name),
            "local_image_path": str(dst_path),
        }

        # Merge rich metadata if available
        meta = meta_map.get(name, {})
        for field, default in base_fields.items():
            rec[field] = meta.get(field, default)

        records.append(rec)

    return records


def save_csv(records: list[dict], path: Path) -> None:
    df = pd.DataFrame(records)
    df.to_csv(path, index=False, encoding="utf-8")
    print(f"  {path}  ({len(df)} rows × {len(df.columns)} cols)")


# ── Main ──────────────────────────────────────────────────────────────────────

def main() -> None:
    print("Building Witcher III dataset from local repo images...\n")

    configs = [
        ("character", "characters", CHARACTER_META, CHARACTER_BASE, "characters.csv"),
        ("monsters",  "monsters",   MONSTER_META,   MONSTER_BASE,   "monsters.csv"),
        ("weapons",   "weapons",    WEAPON_META,    WEAPON_BASE,    "weapons.csv"),
        ("armor",     "armors",     ARMOR_META,     ARMOR_BASE,     "armors.csv"),
    ]

    for repo_folder, out_folder, meta_map, base_fields, csv_name in configs:
        print(f"Processing {out_folder}...")
        records = build_resource(repo_folder, out_folder, meta_map, base_fields)
        save_csv(records, Path(csv_name))

    print("\nDone.")
    print(f"Images: {OUT_IMAGES.resolve()}")
    print(f"CSVs  : {Path('.').resolve()}")


if __name__ == "__main__":
    main()
