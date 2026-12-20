import os
import subprocess
import shutil
import pandas as pd
import logging

logger = logging.getLogger(__name__)

logging.basicConfig(level=logging.INFO)

from showdown_importer import Move, Learnset, Ability, Pokemon, reload_data, patch_data


SHOWDOWN_REPO = "https://github.com/smogon/pokemon-showdown.git"

FORMATS = [
#   {
#       "name": "Example",          # The format name
#       "generation": 9             # The generation the format is for
#       "learnsets": ["1", "2"],    # What learnsets to combine for full learnsets
#       "mods": ["champions"],      # What mods to patch the data with
#       "overwrite": True,          # Whether or not mods should overwrite instead of append data
#       "level": 100,               # The level each Pokemon is expected to be in the format
#       "ivs": "Fixed",             # Whether or not the format has configurable IVs (default: "Any")
#       "include_cap": True,        # Include create-a-pokemon (default: False)
#       # Additionally, "NatDex" being in the name legalizes pokemon where isNonstandard is "Past"
#   }
    {
        "name": "Champions",
        "generation": 9,
        "learnsets": ["9"],
        "mods": ["champions"],
        "overwrite": True,
        "level": 50,
        "ivs": "Fixed",
    },
    {
        "name": "Champions NatDex",
        "generation": 9,
        "learnsets": ["1", "2", "3", "4", "5", "6", "7", "8", "9"],
        "mods": ["champions"],
        "level": 50,
        "ivs": "Fixed",
    },
    {
        "name": "Paldea",
        "generation": 9,
        "learnsets": ["9"],
        "level": 100,
    },
    {
        "name": "Gen 9 NatDex",
        "generation": 9,
        "learnsets": ["1", "2", "3", "4", "5", "6", "7", "8", "9"],
        "level": 100,
    },
]

def read_moves_to_get():
    categories = {}
    moves = []
    excluded = []
    with open("moves_to_get.tsv", "r") as f:
        for i in f.readlines():
            row = i.split("\t")
            move = row[0]
            if len(move) == 0:
                continue
            moves.append(move)
            if row[1].strip() == "X":
                excluded.append(move)
            for j in range(2, 6):
                if len(row) <= j or len(row[j]) <= 1:
                    break
                val = row[j].strip()
                if val not in categories:
                    categories[val] = []
                categories[val].append(move)
    return moves, categories, excluded

def generate_format_data(fmt, moves_to_get, move_categories, excluded_moves):
    # Load defaults
    if "mods" not in fmt:
        fmt["mods"] = []
    if "ivs" not in fmt:
        fmt["ivs"] = "Any"
    if "level" not in fmt:
        fmt["level"] = 100
    if "include_cap" not in fmt:
        fmt["include_cap"] = False

    for mod in fmt["mods"]:
        patch_data(mod, "overwrite" in fmt and fmt["overwrite"])

    # Ensure directory exists
    if not os.path.exists(f"data/{fmt['name']}"):
        os.makedirs(f"data/{fmt['name']}")


    def skip_pokemon(pokemon):
        if pokemon["dex"] == 0 or pokemon["dex"] <= -5000:
            # Skip missingno. and pokestar studios pokemon
            return True
        if pokemon["dex"] < 0 and not fmt["include_cap"]:
            return True
        format_data = pokemon["format_data"]
        if format_data is None:
            format_data = Pokemon.get(pokemon["base_species"])["format_data"]
        if format_data["is_nonstandard"]:
            if not "NatDex" in fmt["name"] or format_data["is_nonstandard"] != "Past":
                return True
        return False


    moves = {
        "Move": [],
        "Type": [],
        "Category": [],
        "Power": [],
        "Accuracy": [],
        "PP": [],
        "Priority": [],
    }


    for move_name in Move.all():
        move = Move.get(move_name)
        moves["Move"].append(move["name"])
        moves["Type"].append(move["type"])
        moves["Category"].append(move["category"])
        moves["Power"].append(move["power"])
        moves["Accuracy"].append(move["accuracy"])
        moves["PP"].append(move["pp"])
        moves["Priority"].append(move["priority"])
    
    # Save moves to csv
    df = pd.DataFrame(moves)
    df.to_csv(f"data/{fmt['name']}/moves.csv", sep=",", index=False)


    # Get all general statistics
    statistics = {
        "Pokemon": [],
        "Type1": [],
        "Type2": [],
        "HP": [],
        "ATK": [],
        "DEF": [],
        "SPA": [],
        "SPD": [],
        "SPE": [],
        "BST": [],
        "Ability1": [],
        "Ability2": [],
        "Hidden Ability": [],
    }
    for pokemon_name in Pokemon.all():
        pokemon = Pokemon.get(pokemon_name)
        if skip_pokemon(pokemon):
            continue
        types = pokemon["types"]
        statistics["Pokemon"].append(pokemon["name"])
        statistics["Type1"].append(types[0] if len(types) > 0 else None)
        statistics["Type2"].append(types[1] if len(types) > 1 else None)
        statistics["HP"].append(pokemon["hp"])
        statistics["ATK"].append(pokemon["attack"])
        statistics["DEF"].append(pokemon["defense"])
        statistics["SPA"].append(pokemon["special_attack"])
        statistics["SPD"].append(pokemon["special_defense"])
        statistics["SPE"].append(pokemon["speed"])
        statistics["BST"].append(pokemon.bst())
        statistics["Ability1"].append(pokemon["abilities"]["0"])
        statistics["Ability2"].append(pokemon["abilities"]["1"])
        statistics["Hidden Ability"].append(pokemon["abilities"]["H"])
    
    # Save statistics to csv
    df = pd.DataFrame(statistics)
    df.to_csv(f"data/{fmt['name']}/pokedex.csv", sep=",", index=False)


    # Get all important moves (also used for abilities)
    important_moves = {move: [] for move in moves_to_get if move not in excluded_moves}
    for category in move_categories:
        important_moves[category] = []

    for pokemon_name in Pokemon.all():
        pokemon = Pokemon.get(pokemon_name)
        if skip_pokemon(pokemon):
            continue
        learnset = pokemon.get_learnsets(fmt["learnsets"])
        for move in learnset:
            if move["name"] in important_moves:
                important_moves[move["name"]].append(pokemon["name"])
            for category in move_categories:
                if move["name"] in move_categories[category] and pokemon["name"] not in important_moves[category]:
                    important_moves[category].append(pokemon["name"])
        for ability in pokemon.get_abilities():
            if ability["name"] in important_moves:
                important_moves[ability["name"]].append(pokemon["name"])
            for category in move_categories:
                if ability["name"] in move_categories[category] and pokemon["name"] not in important_moves[category]:
                    important_moves[category].append(pokemon["name"])

    # Sort Pokemon and Moves alphabetically
    for i in important_moves:
        important_moves[i] = sorted(important_moves[i])
    important_moves = dict(sorted(important_moves.items()))

    # Append so all lists are the same length for DataFrame conversion
    max_length = max([len(important_moves[i]) for i in important_moves])
    for i in important_moves:
        while len(important_moves[i]) < max_length:
            important_moves[i].append(None)

    # Save important moves to csv
    df = pd.DataFrame(important_moves)
    df.to_csv(f"data/{fmt['name']}/important_moves.csv", sep=",", index=False)


    # Get best move for each type for each category
    best_physical_moves = {}
    best_special_moves = {}

    all_types = ["Normal", "Fire", "Water", "Electric", "Grass", "Ice",
                "Fighting", "Poison", "Ground", "Flying", "Psychic", "Bug",
                "Rock", "Ghost", "Dragon", "Dark", "Steel", "Fairy"]

    excluded_coverage_moves = [
        "Hyper Beam", "Giga Impact", "Frenzy Plant", "Hydro Cannon",
        "Blast Burn", "Last Resort", "Focus Punch", "Rock Wrecker",
        "Self-Destruct", "Explosion", "Misty Explosion"
    ]

    for pokemon_name in Pokemon.all():
        pokemon = Pokemon.get(pokemon_name)
        if skip_pokemon(pokemon):
            continue
        best_physical_moves[pokemon["name"]] = {}
        best_special_moves[pokemon["name"]] = {}
        for i in all_types:
            best_physical_moves[pokemon["name"]][i] = None
            best_special_moves[pokemon["name"]][i] = None
        learnset = pokemon.get_learnsets(fmt["learnsets"])
        for move in learnset:
            if move["name"] in excluded_coverage_moves:
                continue
            if move["category"] == "Status":
                continue
            power = move["power"]
            if move["category"] == "Physical":
                best_move = best_physical_moves[pokemon["name"]][move["type"]]
                if best_move is None or best_move["power"] < power:
                    best_physical_moves[pokemon["name"]][move["type"]] = move
            elif move["category"] == "Special":
                best_move = best_special_moves[pokemon["name"]][move["type"]]
                if best_move is None or best_move["power"] < power:
                    best_special_moves[pokemon["name"]][move["type"]] = move

    move_data = {
        "Pokemon": []
    }

    for pokemon_id in best_physical_moves:
        move_data["Pokemon"].append(pokemon_id)

    for i in all_types:
        phys_data = []
        spec_data = []
        for pokemon_id in best_physical_moves:
            phys_move = best_physical_moves[pokemon_id][i]
            if phys_move is None:
                phys_data.append("-")
            else:
                phys_data.append(f"{phys_move['power']}")
            spec_move = best_special_moves[pokemon_id][i]
            if spec_move is None:
                spec_data.append("-")
            else:
                spec_data.append(f"{spec_move['power']}")
        move_data[f"{i} P"] = phys_data
        move_data[f"{i} S"] = spec_data

    df = pd.DataFrame(move_data)
    df.to_csv(f"data/{fmt['name']}/move_coverage_data.csv", sep=",", index=False)


    # Get broad move categories for the Matchup Center
    broad_move_categories = {
        "Hazard Setting": [],
        "Hazard Removal": [
            Move.get("Rapid Spin"),
            Move.get("Defog"),
            Move.get("Court Change"),
            Move.get("Mortal Spin"),
            Move.get("Tidy Up"),
        ],
        "Field Effects": [],
        "Field Removal": [
            Move.get("Defog"),
            Move.get("Ice Spinner"),
            Move.get("Steel Roller"),
        ],
        "Healing": [
            Move.get("Pain Split"),
        ],
        "Momentum": [],
        "Item Removal": [
            Move.get("Knock Off"),
            Move.get("Trick"),
            Move.get("Switcheroo"),
            Move.get("Corrosive Gas")
        ],
        "Status": [
            Move.get("Psycho Shift"),
            Move.get("Yawn"),
        ],
        "Team Support": [
            Move.get("Heal Bell"),
            Move.get("Aromatherapy"),
            Move.get("Healing Wish"),
            Move.get("Lunar Dance"),
            Move.get("Heal Pulse"),
            Move.get("Pollen Puff"),
        ],
        "Priority": [],
        "Disruption": [
            Move.get("Topsy-Turvy"),
            Move.get("Clear Smog"),
            Move.get("Haze"),
            Move.get("Spectral Thief"),
            Move.get("Brick Break"),
            Move.get("Psychic Fangs"),
            Move.get("Raging Bull"),
            Move.get("Magic Coat"),
            Move.get("Snatch"),
        ],
        "Doubles": [
            Move.get("Helping Hand"),
            Move.get("Wide Guard"),
            Move.get("Quick Guard"),
            Move.get("Crafty Shield"),
            Move.get("Dragon Cheer"),
            Move.get("After You"),
            Move.get("Follow Me"),
            Move.get("Rage Powder"),
        ],
    }

    for move_name in Move.all():
        move = Move.get(move_name)
        if move["side_condition"] in ["stealthrock", "stickyweb", "spikes", "toxicspikes"]:
            broad_move_categories["Hazard Setting"].append(move)
        if move["priority"] > 0 and move["category"] != "Status" and move["power"] > 0:
            broad_move_categories["Priority"].append(move)
        if move["flags"]["heal"] != 0 and not move["flags"]["drain"] and move["name"] != "Rest":
            broad_move_categories["Healing"].append(move)
        if move["flags"]["self_switch"]:
            broad_move_categories["Momentum"].append(move)
        if move["flags"]["force_switch"]:
            broad_move_categories["Disruption"].append(move)
        if move["side_condition"] in ["auroraveil", "reflect", "lightscreen", "matblock", "tailwind"]:
            broad_move_categories["Team Support"].append(move)
        if move["status"] != "":
            broad_move_categories["Status"].append(move)
        if move["weather"] != "":
            broad_move_categories["Field Effects"].append(move)
        elif move["terrain"] != "":
            broad_move_categories["Field Effects"].append(move)
        elif move["pseudo_weather"] in ["gravity", "trickroom"]:
            broad_move_categories["Field Effects"].append(move)
    
    broad_move_data = {i: [] for i in broad_move_categories}

    for pokemon_name in Pokemon.all():
        pokemon = Pokemon.get(pokemon_name)
        if skip_pokemon(pokemon):
            continue
        learnset = pokemon.get_learnsets(fmt["learnsets"])
        for category in broad_move_categories:
            for move in learnset:
                if move in broad_move_categories[category]:
                    broad_move_data[category].append((pokemon, move))

    longest_category = max([len(broad_move_data[i]) for i in broad_move_data])
    broad_move_full_data = {}

    for i in broad_move_data:
        broad_move_full_data[i] = []
        broad_move_full_data[f"{i} Move"] = []

        for pokemon, move in broad_move_data[i]:
            broad_move_full_data[i].append(pokemon["name"])
            broad_move_full_data[f"{i} Move"].append(move["name"])
        
        while len(broad_move_full_data[i]) < longest_category:
            broad_move_full_data[i].append(None)
            broad_move_full_data[f"{i} Move"].append(None)

    df = pd.DataFrame(broad_move_full_data)
    df.to_csv(f"data/{fmt['name']}/important_categories.csv", sep=",", index=False)


    # Make a file with all data at once
    combined_data = {}
    max_length = 0
    for i in statistics:
        combined_data[i] = []
        for j in statistics[i]:
            combined_data[i].append(j)
        if len(statistics[i]) > max_length:
            max_length = len(statistics[i])
    combined_data["A"] = []
    for i in moves:
        key = i
        while key in combined_data:
            key = f"{key}_"
        combined_data[key] = []
        for j in moves[i]:
            combined_data[key].append(j)
        if len(moves[i]) > max_length:
            max_length = len(moves[i])
    combined_data["B"] = []
    for i in move_data:
        key = i
        while key in combined_data:
            key = f"{key}_"
        combined_data[key] = []
        for j in move_data[i]:
            combined_data[key].append(j)
        if len(move_data[i]) > max_length:
            max_length = len(move_data[i])
    combined_data["C"] = []
    for i in broad_move_full_data:
        key = i
        while key in combined_data:
            key = f"{key}_"
        combined_data[key] = []
        for j in broad_move_full_data[i]:
            combined_data[key].append(j)
        if len(broad_move_full_data[i]) > max_length:
            max_length = len(broad_move_full_data[i])
    combined_data["D"] = []
    for i in important_moves:
        key = i
        while key in combined_data:
            key = f"{key}_"
        combined_data[key] = []
        for j in important_moves[i]:
            combined_data[key].append(j)
        if len(important_moves[i]) > max_length:
            max_length = len(important_moves[i])
    
    for i in combined_data:
        while len(combined_data[i]) < max_length:
            combined_data[i].append(None)

    df = pd.DataFrame(combined_data)
    rename = {}
    for col in df.columns:
        new_name = col.replace("_", "")
        if new_name != col:
            rename[col] = new_name
    if len(rename.items()) > 0:
        df = df.rename(columns=rename)
    df.to_csv(f"data/{fmt['name']}/all_data.csv", sep=",", index=False)


    return {
        "Format": fmt["name"],
        "Generation": fmt["generation"],
        "Pokemon": len(statistics["Pokemon"]),
        "Moves": len(moves["Move"]),
        "Important Moves": len(important_moves.items()),
        "Max Category Length": longest_category,
        "IVs": fmt["ivs"],
        "Level": fmt["level"],
        "Pokedex": [Pokemon.get(i) for i in Pokemon.all()],
    }

def main():
    # Cloning is now handled in github actions
    # if not os.path.exists("pokemon-showdown"):
    #     logger.info("Cloning pokemon-showdown...")
    #     subprocess.run(["git", "clone", SHOWDOWN_REPO], check=True)

    moves_to_get, move_categories, excluded_moves = read_moves_to_get()

    formats_data = {
        "Format": [],
        "Generation": [],
        "Pokemon": [],
        "Moves": [],
        "Important Moves": [],
        "IVs": [],
        "Level": [],
        "Max Category Length": [],
    }

    full_pokedex = {
        "Pokemon": [],
        "Dex": [],
        "Type 1": [],
        "Type 2": [],
        "Image Link": [],
    }

    for fmt in FORMATS:
        logger.info(f"Generating '{fmt['name']}'...")
        reload_data()
        format_data = generate_format_data(fmt, moves_to_get, move_categories, excluded_moves)
        for key in format_data:
            if key == "Pokedex":
                continue
            formats_data[key].append(format_data[key])
        for pokemon in format_data["Pokedex"]:
            if pokemon["name"] in full_pokedex["Pokemon"] or pokemon["dex"] <= 0:
                continue
            full_pokedex["Pokemon"].append(pokemon["name"])
            full_pokedex["Dex"].append(pokemon["dex"])
            full_pokedex["Type 1"].append(pokemon["types"][0] if len(pokemon["types"]) > 0 else None)
            full_pokedex["Type 2"].append(pokemon["types"][1] if len(pokemon["types"]) > 1 else None)
            url_name = pokemon["name"]
            url_name = url_name.replace("'", "%27")
            url_name = url_name.replace("’", "%27")
            url_name = url_name.replace(" ", "%20")
            url_name = url_name.replace("é", "e")
            full_pokedex["Image Link"].append(f"{url_name}")

    df = pd.DataFrame(full_pokedex)
    df.sort_values(by=["Dex", "Pokemon"])
    df.to_csv(f"data/pokedex.csv", sep=",", index=False)

    df = pd.DataFrame(formats_data)
    df.to_csv(f"data/formats.csv", sep=",", index=False)

if __name__ == "__main__":
    main()