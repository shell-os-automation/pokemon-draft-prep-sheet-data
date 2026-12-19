import json
import json5
import os
import re
import logging

logger = logging.getLogger(__name__)

RAW_PATH = "pokemon-showdown/data"
JSON_PATH = "showdown-data"

def to_showdown_id(value):
    return value.replace("-", "").replace(" ", "").replace("(", "").replace(")", "").lower()

class DataClass:
    _all_data = None
    _data_file = None

    @classmethod
    def load(cls):
        cls._all_data = cls.load_data()
    
    @classmethod
    def load_data(cls, mod = None):
        return None

    def __init__(self):
        self._data = {}

    def __setitem__(self, key, item):
        if key in self._data:
            self._data[key] = item
        else:
            raise Exception(f"Property {key} does not exist on {type(self)}")

    def __getitem__(self, key):
        return self._data[key]

    def __repr__(self):
        return repr(self._data)

    def get_json_schema():
        return {}

    @classmethod
    def from_json(cls, data, key, foreign={}):
        schema = cls.get_json_schema()
        data = data[key]
        data["pk"] = key
        obj = cls()
        def fetch_attrs(path, attr, data):
            curr_path = path + [attr]
            if type(data[attr]) == dict:
                for a in data[attr]:
                    fetch_attrs(curr_path, a, data[attr])
            else:
                p = '/'.join(curr_path)
                if p in schema:
                    obj_path = schema[p]
                    insert = obj
                    foreign_class = None
                    if ":" in obj_path:
                        foreign_class = obj_path[:obj_path.index(":")]
                        obj_path = obj_path[(obj_path.index(":")+1):]
                    while "/" in obj_path:
                        insert = insert[obj_path[:obj_path.index("/")]]
                        obj_path = obj_path[(obj_path.index("/")+1):]
                    if foreign_class:
                        if type(data[attr]) == str and len(data[attr]) > 0:
                            insert[obj_path] = foreign[foreign_class][data[attr]]
                    else:
                        insert[obj_path] = data[attr]
        for attr in data:
            fetch_attrs([], attr, data)
        obj.post_process(data, foreign)
        return obj

    @classmethod
    def patch(cls, mod, overwrite):
        if not os.path.isfile(f"{RAW_PATH}/mods/{mod}/{cls._data_file}.ts"):
            return
        patch_data = cls.load_data(mod)
        blank_cls = cls()
        for key in cls._all_data:
            showdown_id = to_showdown_id(key)
            if showdown_id in patch_data:
                cls.get(key).patch_single(patch_data[showdown_id], blank_cls, overwrite)

    def patch_single(self, patch_cls, blank_cls, overwrite):
        for key in patch_cls._data:
            if patch_cls._data[key] != blank_cls._data[key] and patch_cls._data[key] != self._data[key]:
                self._data[key] = patch_cls._data[key]

    def post_process(self, data, foreign={}):
        pass

    @classmethod
    def list_from_json(cls, data, foreign=None):
        return [cls.from_json(data, key, foreign=foreign) for key in data]

    @classmethod
    def dict_from_json(cls, data, foreign=None, pk=None):
        if pk:
            entries = cls.list_from_json(data, foreign=foreign)
            return {i[pk]: i for i in entries}
        return {key: cls.from_json(data, key, foreign=foreign) for key in data}

    @classmethod
    def all(cls):
        return cls._all_data

    @classmethod
    def get(cls, key):
        return cls._all_data[key]

    @classmethod
    def has(cls, key):
        return key in cls._all_data


class Pokemon(DataClass):
    _data_file = "pokedex"

    @classmethod
    def load_data(cls, mod = None):
        mod_path = "" if mod is None else f"mods/{mod}/"
        return cls.dict_from_json(
            read_data(f"{mod_path}{cls._data_file}"),
            foreign={
                "learnsets": Learnset.all(),
                "abilities": Ability.all(),
                "format_data": FormatData.all(),
            },
            pk="name" if mod is None else None,
        )

    def __init__(self):
        self._data = {
            "id": -1,
            "showdown_id": "",
            "dex": -1,
            "name": "",
            "form": "",
            "types": [],
            "hp": -1,
            "attack": -1,
            "defense": -1,
            "special_attack": -1,
            "special_defense": -1,
            "speed": -1,
            "abilities": {
                "0": None,
                "1": None,
                "H": None,
                "S": None,
            },
            "height": -1,
            "weight": -1,
            "evos": [],
            "base_species": "",
            "base_form": "",
            "learnset": None,
            "inherit_learnset": [],
            "format_data": None,
        }

    def get_json_schema():
        return {
            "pk": "showdown_id",
            "num": "dex",
            "name": "name",
            "forme": "form",
            "types": "types",
            "baseStats/hp": "hp",
            "baseStats/atk": "attack",
            "baseStats/def": "defense",
            "baseStats/spa": "special_attack",
            "baseStats/spd": "special_defense",
            "baseStats/spe": "speed",
            "abilities/0": "abilities:abilities/0",
            "abilities/1": "abilities:abilities/1",
            "abilities/H": "abilities:abilities/H",
            "abilities/S": "abilities:abilities/S",
            "heightm": "height",
            "weightkg": "weight",
            "evos": "evos",
            "baseSpecies": "base_species",
            "baseForme": "base_form",
        }

    def post_process(self, data, foreign={}):
        showdown_id = self._data["showdown_id"]
        if showdown_id in foreign["learnsets"]:
            self._data["learnset"] = foreign["learnsets"][showdown_id]
        if showdown_id in foreign["format_data"]:
            self._data["format_data"] = foreign["format_data"][showdown_id]
        if len(self._data["base_species"]) > 0:
            if "requiredItem" in data or "changesFrom" in data:
                self._data["inherit_learnset"].append(self._data["base_species"])

    def get_learnset(self, ruleset):
        moves = []
        if self._data["learnset"]:
            if ruleset in self._data["learnset"]["formats"]:
                for m in self._data["learnset"]["formats"][ruleset]:
                    moves.append(m)
        for i in self._data["inherit_learnset"]:
            moves += Pokemon.get(i).get_learnset(ruleset)
        return sorted(moves, key=lambda x: x["name"])

    def get_learnsets(self, rulesets):
        moves = []
        for ruleset in rulesets:
            for move in self.get_learnset(ruleset):
                if move not in moves:
                    moves.append(move)
        return sorted(list(moves), key=lambda x: x["name"])
    
    def get_abilities(self):
        return list(set([
            i for i in self._data["abilities"].values() if i is not None
        ]))
    
    def bst(self):
        return sum([
            self["hp"],
            self["attack"],
            self["defense"],
            self["special_attack"],
            self["special_defense"],
            self["speed"]
        ])

    def __repr__(self):
        return self._data["name"]


class Ability(DataClass):
    _data_file = "abilities"

    @classmethod
    def load_data(cls, mod = None):
        mod_path = "" if mod is None else f"mods/{mod}/"
        return cls.dict_from_json(
            read_data(f"{mod_path}{cls._data_file}"),
            foreign={},
            pk="name" if mod is None else None,
        )

    def __init__(self):
        self._data = {
            "id": -1,
            "showdown_id": "",
            "name": "",
            "rating": -1,
            "is_nonstandard": False,
            "flags": {
                "breakable": 0,
                "fail_roleplay": 0,
                "fail_skillswap": 0,
                "no_receiver": 0,
                "no_entrain": 0,
                "no_trace": 0,
                "cant_suppress": 0,
                "no_transform": 0,
            },
        }

    def get_json_schema():
        return {
            "pk": "showdown_id",
            "name": "name",
            "rating": "rating",
            "isNonstandard": "is_nonstandard",
        }

    def __repr__(self):
        return self._data["name"]


class Move(DataClass):
    _data_file = "moves"
    _showdown_id_map = {}

    @classmethod
    def load(cls):
        cls._all_data = cls.load_data()
        for i in cls._all_data:
            cls._showdown_id_map[cls._all_data[i]["showdown_id"]] = i

    @classmethod
    def load_data(cls, mod = None):
        mod_path = "" if mod is None else f"mods/{mod}/"
        return cls.dict_from_json(
            read_data(f"{mod_path}{cls._data_file}"),
            foreign={},
            pk="name" if mod is None else None,
        )

    def __init__(self):
        self._data = {
            "id": -1,
            "showdown_id": "",
            "name": "",
            "power": 0,
            "accuracy": 0,
            "category": "",
            "pp": 0,
            "priority": 0,
            "is_nonstandard": False,
            "flags": {
                "protect": 0,
                "mirror": 0,
                "heal": 0,
                "metronome": 0,
                "contact": 0,
                "snatch": 0,
                "bullet": 0,
                "distance": 0,
                "slicing": 0,
                "wind": 0,
                "bypass_sub": 0,
                "sound": 0,
                "dance": 0,
                "fail_encore": 0,
                "no_sleep_talk": 0,
                "no_assist": 0,
                "fail_copycat": 0,
                "fail_mimic": 0,
                "fail_instruct": 0,
                "reflectable": 0,
                "pulse": 0,
                "fail_me_first": 0,
                "bite": 0,
                "recharge": 0,
                "no_sketch": 0,
                "cant_use_twice": 0,
                "non_sky": 0,
                "minimize": 0,
                "charge": 0,
                "gravity": 0,
                "punch": 0,
                "defrost": 0,
                "powder": 0,
                "future_move": 0,
                "no_parental_bond": 0,
                "pledge_combo": 0,
                "must_pressure": 0,
                "calls_move": False,
                "has_crash_damage": False,
                "stalling_move": False,
                "self_switch": False,
                "force_switch": False,
                "smart_target": False,
                "sheer_force_boosted": False,
                "self_destruct": False,
                "will_crit": False,
                "ignore_ability": False,
                "thaws_target": False,
                "multi_accuracy": False,
                "sleep_usable": False,
                "tracks_target": False,
                "ignore_immunity": False,
                "breaks_protect": False,
                "recoil": False,
                "multihit": False,
                "drain": False,
                "fixed_damage": False,
                "ohko": False,
            },
            "traits": {
                "drain": 0,
                "multihit_min": 0,
                "multihit_max": 0,
                "recoil": 0,
                "heal": 0,
            },
            "secondary": {
                "chance": 0,
                "status": "",
                "volatile_status": 0,
            },
            "z_move": {
                "is_z": False,
                "z_crystal": "",
                "effect": "",
                "boosts": {
                    "atk": 0,
                    "def": 0,
                    "spa": 0,
                    "spd": 0,
                    "spe": 0,
                    "evasion": 0,
                    "accuracy": 0,
                },
                "power": 0,
            },
            "max_move": {
                "is_max": False,
                "power": 0,
            },
            "crit_ratio": 0,
            "target": "",
            "type": "",
            "contest_type": "",
            "status": "",
            "volatile_status": "",
            "side_condition": "",
            "weather": "",
            "terrain": "",
            "pseudo_weather": "",
            "self": {
                "boosts": {
                    "atk": 0,
                    "def": 0,
                    "spa": 0,
                    "spd": 0,
                    "spe": 0,
                    "evasion": 0,
                    "accuracy": 0,
                },
                "side_condition": "",
                "volatile_status": "",
                "chance": 0,
            },
            "real_move": "",
        }

    def get_json_schema():
        return {
            "pk": "showdown_id",
            "name": "name",
            "basePower": "power",
            "accuracy": "accuracy",
            "category": "category",
            "isNonstandard": "is_nonstandard",
            "pp": "pp",
            "priority": "priority",
            "flags/protect": "flags/protect",
            "flags/mirror": "flags/mirror",
            "flags/heal": "flags/heal",
            "flags/metronome": "flags/metronome",
            "flags/contact": "flags/contact",
            "flags/snatch": "flags/snatch",
            "flags//bullet": "flags/bullet",
            "flags/distance": "flags/distance",
            "flags/slicing": "flags/slicing",
            "flags/wind": "flags/wind",
            "flags/bypasssub": "flags/bypass_sub",
            "flags/sound": "flags/sound",
            "flags/dance": "flags/dance",
            "flags/failencore": "flags/fail_encore",
            "flags/nosleeptalk": "flags/no_sleep_talk",
            "flags/noassist": "flags/no_assist",
            "flags/failcopycat": "flags/fail_copycat",
            "flags/failmimic": "flags/fail_mimic",
            "flags/failinstruct": "flags/fail_instruct",
            "flags/reflectable": "flags/reflectable",
            "flags/pulse": "flags/pulse",
            "flags/failmefirst": "flags/fail_me_first",
            "flags/bite": "flags/bite",
            "flags/recharge": "flags/recharge",
            "flags/nosketch": "flags/no_sketch",
            "flags/cantusetwice": "flags/cant_use_twice",
            "flags/nonsky": "flags/non-sky",
            "flags/minimize": "flags/minimize",
            "flags/charge": "flags/charge",
            "flags/gravity": "flags/gravity",
            "flags/punch": "flags/punch",
            "flags/defrost": "flags/defrost",
            "flags/powder": "flags/powder",
            "flags/futuremove": "flags/future_move",
            "flags/noparentalbond": "flags/no_parental_bond",
            "flags/pledgecombo": "flags/pledge_combo",
            "flags/mustpressure": "flags/must_pressure",
            "critRatio": "crit_ratio",
            "target": "target",
            "type": "type",
            "contestType": "contest_type",
            "secondary/chance": "secondary/chance",
            "secondary/status": "secondary/status",
            "secondary/volatileStatus": "secondary/volatile_status",
            "isZ": "z_move/z_crystal",
            "zMove/effect": "z_move/effect",
            "zMove/boost/atk": "z_move/boosts/atk",
            "zMove/boost/def": "z_move/boosts/def",
            "zMove/boost/spa": "z_move/boosts/spa",
            "zMove/boost/spd": "z_move/boosts/spd",
            "zMove/boost/spe": "z_move/boosts/spe",
            "zMove/boost/evasion": "z_move/boosts/evasion",
            "zMove/boost/accuracy": "z_move/boosts/accuracy",
            "zMove/basePower": "z_move/power",
            "volatileStatus": "volatile_status",
            "sideCondition": "side_condition",
            "self/boosts/atk": "self/boosts/atk",
            "self/boosts/def": "self/boosts/def",
            "self/boosts/spa": "self/boosts/spa",
            "self/boosts/spd": "self/boosts/spd",
            "self/boosts/spe": "self/boosts/spe",
            "self/boosts/evasion": "self/boosts/evasion",
            "self/boosts/accuracy": "self/boosts/accuracy",
            "callsMove": "flags/calls_move",
            "hasCrashDamage": "flags/has_crash_damage",
            "stallingMove": "flags/stalling_move",
            "selfSwitch": "flags/self_switch",
            "ignoreImmunity": "flags/ignore_immunity",
            "maxMove/basePower": "max_move/power",
            "isMax": "max_move/is_max",
            "ignoreAbility": "flags/ignore_ability",
            "weather": "weather",
            "pseudoWeather": "pseudo_weather",
            "forceSwitch": "flags/force_switch",
            "status": "status",
            "smartTarget": "flags/smart_target",
            "terrain": "terrain",
            "hasSheerForceBoost": "flags/sheer_force_boosted",
            "selfdestruct": "flags/self_destruct",
            "breaksProtect": "flags/breaks_protect",
            "willCrit": "flags/will_crit",
            "ignoreAbility": "flags/ignore_ability",
            "thawsTarget": "flags/thaws_target",
            "multiaccuracy": "flags/multi_accuracy",
            "sleepUsable": "flags/sleep_usable",
            "tracksTarget": "flags/tracks_target",
            "realMove": "real_move",
        }

    def post_process(self, data, foreign={}):
        for k in self._data["flags"]:
            val = self._data["flags"][k]
            if val == 0 or val == 1:
                self._data["flags"][k] = (val == 1)
        if len(self._data["z_move"]["z_crystal"]) > 0:
            self._data["z_move"]["is_z"] = True
        if "drain" in data:
            self._data["traits"]["drain"] = (data["drain"][0] * 100) // data["drain"][1]
            self._data["flags"]["drain"] = True
        if "recoil" in data:
            self._data["traits"]["recoil"] = (data["recoil"][0] * 100) // data["recoil"][1]
            self._data["flags"]["recoil"] = True
        if "mindBlownRecoil" in data:
            self._data["flags"]["recoil"] = True
        if "multihit" in data:
            if type(data["multihit"]) == int:
                self._data["traits"]["multihit_min"] = data["multihit"]
                self._data["traits"]["multihit_max"] = data["multihit"]
            else:
                self._data["traits"]["multihit_min"] = data["multihit"][0]
                self._data["traits"]["multihit_max"] = data["multihit"][1]
            self._data["flags"]["multihit"] = True
        if "damage" in data:
            self._data["flags"]["fixed_damage"] = True
        if "ohko" in data:
            self._data["flags"]["ohko"] = True
        if "heal" in data:
            self._data["traits"]["heal"] = (data["heal"][0] * 100) // data["heal"][1]
            self._data["flags"]["heal"] = True
        elif self._data["flags"]["heal"]:
            self._data["traits"]["heal"] = 50
        if "selfBoost" in data:
            pass
    
    def __eq__(self, value):
        if isinstance(value, str):
            return self["name"] == value
        elif isinstance(value, Move):
            return self["name"] == value["name"]
        return False

    def __repr__(self):
        return self._data["name"]


class Learnset(DataClass):
    _data_file = "learnsets"

    @classmethod
    def load_data(cls, mod = None):
        mod_path = "" if mod is None else f"mods/{mod}/"
        return cls.dict_from_json(
            read_data(f"{mod_path}{cls._data_file}"),
            foreign={
                "moves": Move.all()
            },
        )

    def __init__(self):
        self._data = {
            "showdown_id": "",
            "formats": {},
        }

    def get_json_schema():
        return {
            "pk": "showdown_id",
        }

    def post_process(self, data, foreign={}):
        if "learnset" not in data:
            return
        learnset = data["learnset"]
        moves = foreign["moves"]
        formats = self._data["formats"]
        for learnset_id in learnset:
            move_id = learnset_id
            if move_id in Move._showdown_id_map:
                move_id = Move._showdown_id_map[move_id]
            if move_id in moves:
                move = moves[move_id]
                for i in learnset[learnset_id]:
                    res = re.search(r"^(\d+)([A-Z])(\d+)?", i)
                    generation = res.group(1)
                    method = res.group(2)
                    level = res.group(3)
                    if generation not in formats:
                        formats[generation] = []
                    if move not in formats[generation]:
                        formats[generation].append(move)
            else:
                logger.error("Failed to find move", move_id)
        del data["learnset"]

    def patch_single(self, patch_cls, blank_cls, overwrite):
        if overwrite:
            self._data["formats"] = patch_cls._data["formats"]
            return
        for fmt in patch_cls._data["formats"]:
            if fmt not in self._data["formats"]:
                self._data["formats"][fmt] = []
            for move in patch_cls._data["formats"][fmt]:
                if move not in self._data["formats"][fmt]:
                    self._data["formats"][fmt].append(move)

    def __repr__(self):
        return f"<Learnsets for {', '.join(self._data["formats"].keys())}>"


class FormatData(DataClass):
    _data_file = "formats-data"

    @classmethod
    def load_data(cls, mod = None):
        mod_path = "" if mod is None else f"mods/{mod}/"
        return cls.dict_from_json(
            read_data(f"{mod_path}{cls._data_file}"),
            foreign={
                "pokemon": Pokemon.all()
            },
        )

    def __init__(self):
        self._data = {
            "showdown_id": "",
            "tier": "",
            "doubles_tier": "",
            "natdex_tier": "",
            "is_nonstandard": False,
        }

    def get_json_schema():
        return {
            "pk": "showdown_id",
            "tier": "tier",
            "doublesTier": "doubles_tier",
            "natDexTier": "natdex_tier",
            "isNonstandard": "is_nonstandard",
        }

    def patch_single(self, patch_cls, blank_cls, overwrite):
        for key in patch_cls._data:
            if patch_cls._data[key] != blank_cls._data[key] and patch_cls._data[key] != self._data[key]:
                self._data[key] = patch_cls._data[key]
        if not patch_cls._data["is_nonstandard"]:
            self._data["is_nonstandard"] = False


def recurse_regex(regex, part, sub="%r", depth=0):
    for _ in range(depth):
        regex = regex.replace(sub, part)
    regex = regex.replace(sub, "")
    return regex

def read_raw(file):
    with open(f"{RAW_PATH}/{file}.ts", "r") as f:
        text = ''.join(f.readlines())
        text = text[text.index('{'):]
        text = text[:text.rindex(';')]
        text = re.sub(r'\b([0-9]+):', r'"\1":', text)
        text = re.sub(recurse_regex(
            r"([A-Za-z]+Callback|on[A-Z][A-Za-z]+|effect)(\(|: \(\))( *=\> *null|[^{]*{%r[^}]*}),",
            r"([^{}]*{%r[^}]*})*",
            depth=10
        ), "", text)
        text = re.sub(r"undefined", "null", text)
        data = json5.loads(text)
        new_path = f"{JSON_PATH}/{file}.json"
        if not os.path.exists(new_path[:new_path.rindex("/")]):
            os.makedirs(new_path[:new_path.rindex("/")])
        with open(new_path, "w") as f2:
            f2.write(json.dumps(data, indent=2))
    return read_json(file)

def read_json(file):
    with open(f"{JSON_PATH}/{file}.json") as f:
        return json.load(f)

def read_data(file):
    if '/' in file and not os.path.exists(f"{JSON_PATH}/{file[:file.rindex('/')]}"):
        os.makedirs(f"{JSON_PATH}/{file[:file.rindex('/')]}")
    if os.path.isfile(f"{JSON_PATH}/{file}.json"):
        if os.path.getmtime(f"{JSON_PATH}/{file}.json") > os.path.getmtime(f"{RAW_PATH}/{file}.ts"):
            return read_json(file)
    logger.info(f"Converting new {file} data to json...")
    return read_raw(file)

def get_json_property_dict(data):
    def add_property(properties, prop, obj):
        if type(obj[prop]) == dict:
            if prop not in properties:
                properties[prop] = {"types": [], "props": dict()}
            for p in obj[prop]:
                add_property(properties[prop], p, obj[prop])
            return
        if prop not in properties["props"]:
            properties[prop] = {"types": [], "props": dict()}
        if type(obj[prop]) not in properties[prop]["types"]:
            properties[prop]["types"].append(type(obj[prop]))
    properties = {"types": [], "props": dict()}
    properties["pk"] = {"types": [], "props": dict()}
    for key in data:
        if type(key) not in properties["pk"]["types"]:
            properties["pk"]["types"].append(type(key))
        for prop in data[key]:
            add_property(properties, prop, data[key])

    def clean(obj):
        keys_to_delete = []
        for key in obj:
            if type(obj[key]) == dict:
                clean(obj[key])
            if type(obj[key]) in [dict, list]:
                if len(obj[key]) == 0:
                    keys_to_delete.append(key)
        for key in keys_to_delete:
            del obj[key]
    clean(properties)

    return properties


def reload_data():
    Move.load()
    Learnset.load() # Dependent on Move
    Ability.load()
    FormatData.load()
    Pokemon.load() # Dependent on Learnset, Ability, FormatData

def patch_data(mod, overwrite=False):
    Move.patch(mod, overwrite)
    Learnset.patch(mod, overwrite)
    Ability.patch(mod, overwrite)
    FormatData.patch(mod, overwrite)
    Pokemon.patch(mod, overwrite)

reload_data()