# Save Garage - Copyright (C) 2026 NotHGM - GNU GPL v3 with the additional terms in NOTICE; see LICENSE.
#
# The cheat mapping below (61 of the 62 rows: each cheat's name, its id in the save's unlock lists, its challenge
# tracker and its button sequence) is from EizoVoid's GTA-VI-61-CheatCodes-Unlocker (formerly GTA-VI-Early-Cheats),
# https://github.com/Eizovoid/GTA-VI-61-CheatCodes-Unlocker (GPL-3.0),
# cheats.csv at commit 69df6155. Its author tested the unlock it makes on a real PS5: GTA VI PPSA38500, game version
# 01.002.001, PS5 firmware 13.60. Thanks to EizoVoid for finding and testing it. The 62nd cheat, Super Jump
# (tracker 0c7d4ae2), uses unlock_cheat_player_jump_super (0x5469bc9c), recovered from Rockstar's unlock_cheat_* JOAAT
# naming convention and present in section 7f587594 of every save checked (not tested on a PS5 yet).
"""GTA VI's 62 story-mode cheats (data for challenges.read_cheats and challenges.apply_cheats).

Each row is (name, unlock id, tracker id, buttons):
  * unlock id: the cheat's entry in the save's unlock lists. Those are the CodeSaveBlocks sections that hold an
    UnlockItemHashArray (int_array of ids, $0xc17a88eb) and an UnlockItemPackedDataArray (char_array, $0xd681b464, one
    state per id): 6df5d2cf and 7f587594 in every save (36 and 26 of the cheats), 038b7dfc and 84ca8078 empty. The game
    unlocks a cheat by setting bit 2 of its state (0 -> 2): in every save checked a cheat's state has bit 2 exactly when
    its tracker is complete.
  * tracker id: the cheat's record in challenge set d6d53427 (challenges.py, CHEATS).
  * buttons: the D-pad sequence. In the game: press up to take out the phone, hold L1 + R1 and press the sequence (the
    game's own help text: 'press ~INPUT_GAME_MENU_UP~ to use your phone, then hold ~INPUT_OPEN_WHEEL_MENU~ and
    ~INPUT_COVER~ and press: ...'). The game's 62 cheat help texts give these same 62 sequences, each with the effect
    that goes with the name.

STORY_MARKER is the story unlock marker in the same lists (state 0 before the story ends, 15 after): bit 2 of it lets
the cheats be used before the story ends, and as it is shared, it can also show menus the game keeps for after the
story.
"""

UNLOCKED = 2                    # the state bit of an unlocked cheat
STORY_MARKER = 0xca39875f

CHEATS = (
    ('$250,000', 0x7f287fc1, 0x93c167e8, ('UP', 'RIGHT', 'DOWN', 'LEFT', 'UP', 'LEFT', 'DOWN', 'RIGHT')),
    ('Drunk', 0x1dbf68a3, 0x731194da, ('UP', 'LEFT', 'RIGHT', 'UP', 'UP', 'LEFT', 'RIGHT', 'UP', 'LEFT', 'RIGHT')),
    ('Raise Heat Level', 0x008ed056, 0xeb403ceb, ('LEFT', 'DOWN', 'RIGHT', 'DOWN', 'UP', 'DOWN', 'UP')),
    ('Raise Wanted Level', 0xb4d6e48e, 0x6ea8045f, ('LEFT', 'DOWN', 'RIGHT', 'DOWN', 'UP', 'RIGHT', 'UP')),
    ('Super Jump', 0x5469bc9c, 0x0c7d4ae2, ('DOWN', 'UP', 'UP', 'DOWN', 'UP', 'DOWN', 'UP', 'DOWN', 'UP', 'UP')),
    ('Unlimited Focus', 0xc8ebd173, 0x1c461386, ('DOWN', 'UP', 'UP', 'DOWN', 'UP', 'DOWN', 'UP', 'DOWN', 'UP', 'RIGHT')),
    ('No Fall Damage', 0x19129ec4, 0x91a70a6b, ('DOWN', 'UP', 'UP', 'UP', 'UP', 'UP', 'UP', 'UP', 'DOWN')),
    ('Parachute', 0x469e81ec, 0xe29bc6d2, ('RIGHT', 'UP', 'LEFT', 'UP', 'RIGHT', 'UP', 'LEFT', 'UP', 'RIGHT')),
    ('Body Armor', 0xaa4633e9, 0x33ac72c7, ('DOWN', 'UP', 'LEFT', 'UP', 'UP', 'UP', 'UP', 'UP', 'DOWN', 'DOWN')),
    ('Repair Vehicle', 0xd0a22d4c, 0x9a79a2b4, ('RIGHT', 'DOWN', 'DOWN', 'RIGHT', 'DOWN', 'RIGHT', 'RIGHT', 'DOWN')),
    ('Unlimited Nitrous', 0xfde0f9ee, 0x25f5ca4f, ('RIGHT', 'DOWN', 'DOWN', 'RIGHT', 'DOWN', 'RIGHT', 'RIGHT', 'LEFT')),
    ('Max Ammo', 0x9dee5781, 0x69ea7515, ('DOWN', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'LEFT', 'UP', 'UP', 'DOWN', 'LEFT')),
    ('Infinite Ammo', 0x3adb11e6, 0xab40ebc9, ('DOWN', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'LEFT', 'UP', 'DOWN', 'DOWN', 'DOWN')),
    ('No Reload', 0x813bb5b8, 0x45114a22, ('DOWN', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'LEFT', 'UP', 'DOWN', 'DOWN', 'UP')),
    ('All Explosive Weapons', 0x6f326b08, 0xe7fb8d9d, ('RIGHT', 'UP', 'LEFT', 'UP', 'RIGHT', 'UP', 'LEFT', 'UP', 'LEFT')),
    ('Incendiary Ammo', 0x65f55e03, 0xb47e7a74, ('DOWN', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'DOWN', 'UP', 'RIGHT', 'DOWN', 'DOWN')),
    ('Exploding Bottles', 0x92817186, 0x3ad12871, ('DOWN', 'UP', 'LEFT', 'LEFT', 'RIGHT', 'DOWN', 'DOWN', 'UP', 'LEFT')),
    ('Explosive Shotgun', 0x64957d65, 0x4d256389, ('DOWN', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'DOWN', 'UP', 'RIGHT', 'DOWN', 'LEFT')),
    ('Hauners H-AT', 0xf57f51bf, 0x2185857e, ('RIGHT', 'UP', 'LEFT', 'UP', 'RIGHT', 'UP', 'LEFT', 'UP', 'UP')),
    ('Attack Force', 0x6c8e9cd4, 0x7251a43b, ('DOWN', 'UP', 'LEFT', 'LEFT', 'RIGHT', 'DOWN', 'DOWN', 'UP', 'DOWN')),
    ('Exploding Balls', 0x56bb6e7c, 0x357874b7, ('DOWN', 'UP', 'LEFT', 'LEFT', 'RIGHT', 'DOWN', 'DOWN', 'UP', 'RIGHT')),
    ('Vehicle Force', 0x1e0527b4, 0x9b29a915, ('DOWN', 'UP', 'LEFT', 'LEFT', 'RIGHT', 'DOWN', 'LEFT', 'UP', 'DOWN')),
    ('Interstate Ambulance', 0x8d026b8a, 0x03ace5ed, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'RIGHT', 'RIGHT', 'RIGHT')),
    ('Airboat 09', 0x139e9b12, 0xf01756a3, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'DOWN', 'UP', 'RIGHT')),
    ('Bravado Banshee', 0xb92c5887, 0xd40c07aa, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'RIGHT', 'UP', 'LEFT')),
    ('Tuff BMX', 0xf0623e2a, 0x69d73f42, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'LEFT', 'UP', 'RIGHT')),
    ('Maibatsu Boomazoom', 0x2891bfcc, 0xfb6c7959, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'LEFT', 'UP', 'LEFT')),
    ('Nagasaki Carbon RS', 0xafbb1143, 0x73049a44, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'LEFT', 'UP', 'UP')),
    ("'65 Vapid Dominator", 0x17f89863, 0x95e3faca, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'RIGHT', 'LEFT', 'RIGHT')),
    ('Progen Emerus', 0xd6b40416, 0x81b4c218, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'RIGHT', 'UP', 'RIGHT')),
    ('Inflatable Flamingo', 0x298f1645, 0xcc6427bc, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'DOWN', 'UP', 'DOWN')),
    ('MTL Pumper', 0x04d370a8, 0xce2b3393, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'RIGHT', 'RIGHT', 'UP')),
    ('Vapid Stanier G2 Taxi', 0x2429a411, 0xccda9645, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'RIGHT', 'RIGHT', 'LEFT')),
    ('Hauners P-996 LAZER', 0x9cd9ebef, 0xa976680f, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'UP', 'UP', 'DOWN')),
    ('HVY Bulldozer', 0x474db6d9, 0x869e9aa8, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'RIGHT', 'RIGHT', 'DOWN')),
    ('Lapwing Mallard', 0x26404ec9, 0x71d02e27, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'UP', 'UP', 'UP')),
    ('Brimstone Golfer', 0xe13de1d8, 0x5d5dc42e, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'RIGHT', 'UP', 'DOWN')),
    ('Hauners Rhino Tank', 0x6a5de5c5, 0xfbd6b7fe, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'RIGHT', 'LEFT', 'UP')),
    ('Maibatsu Sanchez', 0xa7ad0fda, 0xd67c8051, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'LEFT', 'RIGHT', 'UP')),
    ('Nagasaki Sea Sparrow', 0xc6d9590b, 0x6ca2e622, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'UP', 'UP', 'RIGHT')),
    ('Speeder 700 GT', 0xbb1b89c4, 0xc2737d73, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'DOWN', 'UP', 'UP')),
    ('Truffade Thrax', 0x0e0ac767, 0xe9902a97, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'RIGHT', 'UP', 'UP')),
    ('Western Zombie Bobber', 0x2f1e4968, 0x9896d0e2, ('LEFT', 'UP', 'RIGHT', 'DOWN', 'LEFT', 'LEFT', 'UP', 'DOWN')),
    ('Move Time Forward', 0xe117791c, 0xd7c77713, ('DOWN', 'RIGHT', 'UP', 'DOWN', 'RIGHT', 'UP', 'UP')),
    ('Pause Time of Day', 0xd5998d92, 0x6ae016a0, ('DOWN', 'RIGHT', 'UP', 'DOWN', 'RIGHT', 'UP', 'LEFT')),
    ('Cycle Weather', 0x9b194b6f, 0x676be3fa, ('DOWN', 'RIGHT', 'UP', 'DOWN', 'RIGHT', 'UP', 'RIGHT')),
    ('Golden Hour', 0xd32171b5, 0x95f34935, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'UP', 'UP')),
    ('Powdered Sugar', 0xa43f93f2, 0xc77c2c46, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'UP', 'RIGHT')),
    ('Pinhole', 0xb5fe376f, 0xb0f97f25, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'UP', 'DOWN')),
    ('Neon Jungle', 0x7ec5c8ff, 0x9f3bdbaa, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'UP', 'LEFT')),
    ('Yesteryear', 0x90676c42, 0x8194a05c, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'RIGHT', 'UP')),
    ('Cataclysm', 0x5b080184, 0x7f9c9c6c, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'RIGHT', 'RIGHT')),
    ('Videotape', 0x6cd2a519, 0x6683ea3b, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'RIGHT', 'DOWN')),
    ('Dark Mirror', 0x8053cbf3, 0x5428c585, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'RIGHT', 'LEFT')),
    ('Migraine', 0x91e96f1e, 0x1bb8d4be, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'DOWN', 'UP')),
    ('Dollhouse', 0x5b9e0288, 0x38d30eda, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'DOWN', 'RIGHT')),
    ('Bubblegum', 0xbb75eddf, 0x54a75aa0, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'DOWN', 'DOWN')),
    ('Fast Forward', 0xa8d04890, 0x5ae6671e, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'DOWN', 'LEFT')),
    ('Fisheye', 0xbb7eeded, 0x303291b7, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'LEFT', 'UP')),
    ('Faded Glory', 0x853f816f, 0x4664be1b, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'LEFT', 'RIGHT')),
    ('Pixel Art', 0x980126f2, 0xfe29adb2, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'LEFT', 'DOWN')),
    ('Hellscape', 0xf1bbda66, 0x0bfc4957, ('DOWN', 'DOWN', 'UP', 'RIGHT', 'RIGHT', 'UP', 'LEFT', 'LEFT', 'LEFT', 'LEFT')),
)
