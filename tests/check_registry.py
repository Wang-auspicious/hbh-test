"""Task 1.9.7: independently validate the frozen 29-requirement registry."""

import sys

sys.dont_write_bytecode = True

import copy
import hashlib
import json
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
REGISTRY_PATH = "tests/registry.json"
VIEWPORTS = ("1440x900", "1100x800")
VIEWPORT_SET = set(VIEWPORTS)
BROWSER_SUITE = "tests/browser_suite.py:run_views"
ENTRY_FIELDS = (
    "check_id",
    "req_id",
    "prd_id",
    "ac_id",
    "owner",
    "function",
    "inputs",
    "expected",
    "dependencies",
    "viewport",
    "kind",
)
TOP_FIELDS = {
    "schema_version",
    "project",
    "task",
    "generated_by",
    "viewports",
    "browser_suite",
    "entries",
}
SOURCE_IDS = {
    1: ("S1.5",),
    2: ("S1.5",),
    3: ("S1.8", "S1.9", "S1.307"),
    4: ("S1.12", "S1.13", "S1.14", "S1.15", "S1.307", "S2.6"),
    5: ("S1.21", "S1.307", "S2.6"),
    6: ("S1.24", "S1.25", "S1.26", "S1.27", "S1.28", "S1.29",
        "S1.30", "S1.307", "S2.6"),
    7: ("S1.33", "S1.34", "S1.35", "S1.36", "S1.37", "S1.38"),
    8: ("S1.41", "S1.42", "S1.43", "S1.44", "S1.46", "S1.47",
        "S1.48", "S1.50", "S1.51"),
    9: ("S1.54", "S1.55", "S1.56", "S1.57", "S1.58", "S1.59", "S1.60"),
    10: ("S1.64", "S1.66", "S1.67", "S1.68", "S1.69", "S1.70",
         "S1.71", "S1.72", "S1.73"),
    11: ("S1.76", "S1.77", "S1.79", "S1.80", "S1.81", "S1.82",
         "S1.83", "S2.6"),
    12: ("S1.102", "S1.109"),
    13: ("S1.91", "S1.92", "S1.93", "S1.95", "S1.96", "S1.97",
         "S1.98", "S1.99", "S2.4"),
    14: ("S1.102", "S1.103", "S1.104", "S1.105", "S1.106", "S1.107",
         "S1.108", "S1.109", "S1.110", "S1.111", "S1.112", "S3.1"),
    15: ("S1.277",),
    16: ("S1.119", "S1.120", "S1.121", "S1.122", "S1.123", "S1.124",
         "S1.125", "S1.126", "S1.127", "S1.128", "S1.129", "S2.4"),
    17: ("S1.132", "S1.134", "S1.135", "S1.136", "S1.137", "S1.138",
         "S1.141", "S1.142", "S1.144", "S1.145", "S1.148", "S1.150",
         "S1.151", "S1.153", "S1.154", "S1.157", "S1.158", "S1.159",
         "S1.160", "S1.163", "S1.165", "S1.166", "S1.167", "S1.168"),
    18: ("S1.170", "S1.171", "S1.173", "S1.174", "S1.175", "S1.177",
         "S1.178", "S1.179", "S1.181", "S1.182", "S1.183"),
    19: ("S1.186", "S1.188", "S1.189", "S1.190", "S1.191", "S1.192",
         "S1.194", "S1.195", "S1.197", "S1.198", "S1.199"),
    20: ("S1.202", "S1.204", "S1.205", "S1.206", "S1.207", "S1.208",
         "S1.209", "S1.210", "S1.211", "S1.212", "S1.213", "S2.4"),
    21: ("S1.220", "S1.223"),
    22: ("S1.220", "S1.221", "S1.222", "S1.223"),
    23: ("S1.226", "S1.227", "S1.228", "S1.229", "S1.230", "S1.231"),
    24: ("S1.237",),
    25: ("S1.239", "S1.241", "S1.242", "S1.243", "S1.244", "S1.245",
         "S1.246", "S1.247", "S1.248", "S1.249", "S1.250", "S2.3", "S2.6"),
    26: ("S1.252", "S1.253", "S1.254", "S1.255", "S1.256", "S1.257",
         "S1.258", "S1.260", "S1.261", "S1.262", "S1.264", "S1.265",
         "S1.266", "S2.6"),
    27: ("S1.270", "S1.271", "S1.272", "S1.273", "S1.274"),
    28: ("S1.277", "S1.278", "S1.279", "S1.281", "S1.282", "S1.283",
         "S1.284", "S1.285", "S1.286", "S1.287", "S1.289", "S1.290",
         "S1.291", "S1.292", "S3.1"),
    29: ("S1.295", "S1.296", "S1.298", "S1.299", "S1.300", "S1.301",
         "S1.302", "S2.4"),
}
BROWSER_ACS = {12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 28, 29}
DUAL_VIEWPORT_ACS = BROWSER_ACS | {24}
BROWSER_FUNCTIONS = {
    "tests/browser_suite.py:W.shell",
    "tests/browser_suite.py:W.tokens",
    "tests/browser_suite.py:W.navigation",
    "tests/browser_suite.py:W.screens",
    "tests/browser_suite.py:W.prologue",
    "tests/browser_suite.py:W.map",
    "tests/browser_suite.py:W.atlas",
    "tests/browser_suite.py:W.river",
    "tests/browser_suite.py:W.brush",
    "tests/browser_suite.py:W.offline",
    "tests/browser_suite.py:W.assistant",
    "tests/browser_suite.py:W.run_views",
    "tests/browser_suite.py:W.assert_visual_coverage",
    "tests/browser_suite.py:W.assert_rendered",
}
BROWSER_SCENARIOS = tuple(f"B{i:02d}" for i in range(1, 10))
SCREENS = ("prologue", "map", "atlas", "river", "brush")
VISUAL_IDS = tuple(f"V{i:02d}" for i in range(1, 11))
EXPECTED_DIGESTS = {
    "AC-01": "aa30f6809809776582131ef9bf374547ce53b3d4e4042308a28c0b9739fa45ac",
    "AC-02": "3e2db87dea5f1bbe1a78dd373b2061a30f35717eaf2b4606fb0181fbef86f6a6",
    "AC-03": "dbc5883dca869eb34554f2da28307ec468828e686014d494595288bb2ecace78",
    "AC-04": "f3f7b0b3fd2f1a1fb3f81e2058ff59734f7e0789e6e781ded864a84b70caae37",
    "AC-05": "c2370c2726631295d9c7e75060938fb7a5e2ffd17a4cc774e9dc80fac05d4384",
    "AC-06": "a5d4f2479383b9eafd29e95adbdf0a4fffe911c48e04b3197a3c38e3e1caf0fe",
    "AC-07": "bf09bdada427b9a35e6cf23d50802bd2e1e266e2a2f4c2ba8bb3b87e394e86ed",
    "AC-08": "fa514e85169b35c4b4e326d81cd31ba3d829060d3cf25516269fd73b793bbe89",
    "AC-09": "7f0dd9c53612410132db42458834bf31419cb188c2e4975dce070b289062ac24",
    "AC-10": "31008aee4394d4377a6c180557803ea954490878216b1f05469f6b021876c863",
    "AC-11": "8e55eb09d5d5323f9e2e8ea4249853dbcaaf91fb379c8f6fb482f421f36a8275",
    "AC-12": "2efea8bbb820475237aaa84029a08272a5bf6b0fac5588552dc09e30ca0342cd",
    "AC-13": "c05f54f96cb2d64af37ebcda49ce3e5ab621f67c84740a27114f59e06bc4e154",
    "AC-14": "6b6125a02d60cdcd73d772cee27f05b5d1801c75af09f904579dfed1cd4c3e6b",
    "AC-15": "f7f53e320a12a783cb41541e16bd41a25c574f7d94954276426f45ec77ce05ec",
    "AC-16": "e64be37995b86aba1d876adf581b309d53e912fc4e55199d109c12bade18d31a",
    "AC-17": "270403e2fe6d5131290f187087677d30eaa3c432e1047293569879cd9f4bed65",
    "AC-18": "8928578b30ca9e9a305b63e9c97743c637b57efbeb117886e71368487c432f92",
    "AC-19": "76b29dbd810f39fb7093c1c4e28beaac3aacb2b83c89cbbb444bdca8f65eae31",
    "AC-20": "48d00b6a18edeb769dddc368aed7416917906086a4dcdd6d53f4c163f6a5af92",
    "AC-21": "03e09d73e18577af3071ebf49a3417113017e76ad7548ff640e9fe27969a5e45",
    "AC-22": "bde55b7e877b5fe7bbe0c35cbc9bfd82f1474ec8332a342bada40c551d6a6077",
    "AC-23": "3eabb7060cbaf85817638f445cc0bf40624d0dd0472704b55a8d68d938ee388c",
    "AC-24": "ba1876d98a66ff1f391b34ec5878d81b5c46691d2a318de740925a1b8420b60a",
    "AC-25": "accd6ec327ca4d84b888b6eba3debbdc92d18402f96b179bf66156d2269a580c",
    "AC-26": "f60d6e66d21c1b528745771875dca3294491bd6ad59aca57dbef972fed12201d",
    "AC-27": "07137b42d1f248aec2155e804b411f400d72d8b6ce08c4b9cb4335989c352780",
    "AC-28": "d090d30bb2518715656cc02faa34b55a7139e85bc9093977a844475764c4a091",
    "AC-29": "1c26c161e231be125a1483c180903113016919152ca00a80686ae0abdc8ebf70",
    "G01": "b1b3afc32072a631d131dadb143b625bf8ea12e6b93bb3cd2d6d9bbdabf8cb95",
    "G02": "09d488fcf687272b92f949ec52faf10aeb4767a0ef3e12edaf2c75bbb589e556",
    "G03": "51f3c48fa2a8a341e7b3d710f588d20582d3c1f8cddb6d3d409ab0a93f4d4d8a",
    "G04": "c8ba4ed92f5a54782271203ca61629b7b3e54ffc056897ac9b5ff0327e821cec",
    "G05": "aad7d2a442c28447e076573253655e3e2b48147a6f5e706db17109286c1dc7a2",
    "G06": "879ca200d62c1f0cac087bba6905a2a2332513a2a655633c1f85368ccf698d5b",
    "G07": "69ae784be05bd2faf919e8c3890aa766e37fa657bb02b6df66a653308dda9dff",
    "G08": "6c6b662081a621d6e658c8cedd36e9a1831a0f92b8253f0da4c4450a4233cd80",
    "G09": "7b93eb6cdb1bd83da14e9471557bcfbf4d762ef806a66c8c64332c1eb7ae43b5",
    "G10": "3432a7529cdae60faa14978578d520f285216a9bdcfa4c477e566bcd44b4675a",
    "B01@1440x900": "cdca8f07c5f4a137598d77a1225c9b9177f301ab507bc8a6bafbd1701cd3bd19",
    "B02@1440x900": "28a39c3efa77391347642790e10fc566e1f4be638588b5097ff0a161d9f39fe8",
    "B03@1440x900": "c00d2af604f4bd303a1022af32fbd5c91fff25d9ec16211a1e88f23014d6d22a",
    "B04@1440x900": "f06de599c3cd192083e0424881e80ff4f38e4779467a5198a1b3d6ae418513c1",
    "B05@1440x900": "de52a28d6439e4d815001e4ef6636a3834854105f805d3fc86e28bb74e5c08dd",
    "B06@1440x900": "3edb85c6be4add3fbc870fd72bb3a16f63575b272485aad9eff99465a97268e8",
    "B07@1440x900": "e38e3e5031c029624c658c8f5eddc90f884c777df18819fc9562be0443be4c96",
    "B08@1440x900": "97c9bf4845f831372abfea77d2c4ebf7d71fd9796f1039656747ba9bf059daa0",
    "B09@1440x900": "6a36a11d6c4b8d40d23b689f83b72a9e7934c717cd6bc02860103a30ade60a23",
    "SCREEN-prologue@1440x900": "2d24fec2f6dfae3db1c702c0858bb4510b8cf08c176d853f94eae126aef5b647",
    "SCREEN-map@1440x900": "f71a1f470bd2a232cc1b339f51454cbfcc3ed7542a58ac715de0759214c40ad7",
    "SCREEN-atlas@1440x900": "acd60e6ea5578ab7e22828ff989b1691968785c650540424550ad13a2f9dec5d",
    "SCREEN-river@1440x900": "569ce0159c3f2558495b394769ec0496c32b1234c49917e9a6db3dbddc6ecf9c",
    "SCREEN-brush@1440x900": "a2ac76ec2eb254976b9da9bfa000336b1574865925ae9fc63c39cc1a0f4772a4",
    "V01@1440x900": "6bf043a49ef7484e132869cf765098fe46376e37f20290032bb9386d4997f109",
    "V02@1440x900": "c5a9a0ea839c32816dbcb28837c8cfecf78e8e01158bf9366dc2cc442310be35",
    "V03@1440x900": "97e3217bc079b1f0affeb7f7f3918a1074107a4608282932e11e9fbfa34b1df2",
    "V04@1440x900": "b4aeb4aef1d5f6676fc66b46846c8d43d63686fbb4b67aa04c0447977b0ad9f5",
    "V05@1440x900": "af8430bebd27ae970bd248d51198ae650eb9d500663ae55cf5707f448474e057",
    "V06@1440x900": "e86f8739e54f7ee198794d2f0a1c37464d7c63b2f432907616bec87a5b0702c5",
    "V07@1440x900": "d3b7185ab567b49ed5e1048d4997edd7f0d223a243938826a78b4cdca2dc389c",
    "V08@1440x900": "b27998ba4bcfe4f2e75e86b5873f7b1a32f79ab35c0c4045787ebc47c0696aea",
    "V09@1440x900": "74e0f43a06b9bf46927b2d2986c41f85b417280f5f24221e2793b8eb8db83921",
    "V10@1440x900": "ea6835e5c61c2468b71ac591e0eb162f58d3c3f448014419d7fbe477672c513c",
    "B01@1100x800": "55b2c552d73a3a102549d8d49ceebc4399747fa71c555f8c80f37c9c1bbf6285",
    "B02@1100x800": "bf2eaeb697f11776b3ea83620159d690cedb4abdec401825cd3d08ace0ba909a",
    "B03@1100x800": "e36396f24da3afaa4e1081529890859ab87837bae8cc8aefd2ab0f82fad61ce4",
    "B04@1100x800": "db671783b4037ab23690e3526a6a25f4234f12f722bb62a6174faf0308c7114f",
    "B05@1100x800": "dc685c579d585eae481f7b166fe08e7ff6d8766ad1e10b415415732b6a494bb7",
    "B06@1100x800": "6a8c807e2420cf4ec047bbbeec825260bc7402a3cc1bc1981fa16d6ccc5ec0e1",
    "B07@1100x800": "c440315009884308bc95591ef99aa0924557d78b4b30a1b14c6f4f6dc533cd59",
    "B08@1100x800": "ae158074ea3c04382353358ea44eaaa2851f1d58de6972abdaca98b0023ae1d7",
    "B09@1100x800": "3ce2574263d0fa844042f8915b785cae1dd32d94b56d4fbf07eb755053e55884",
    "SCREEN-prologue@1100x800": "83548d7263c2de5b6f50c45af27e88a586ef6d223b7287550d47c846ed96795f",
    "SCREEN-map@1100x800": "3a9524784f2241a139d620232a2ebd21e818c2cf02ee93070ad211c7984d2825",
    "SCREEN-atlas@1100x800": "4266a282d75df78b4ee19380a72efc3083bba7ab5932ab0390d20984b00f5e0c",
    "SCREEN-river@1100x800": "53908580b41c26f0f2ba1a9d96c560323b0ee5ee4694d9ac96252c5732ba642a",
    "SCREEN-brush@1100x800": "4f25e2519bbb0d778d7a07e7b9a89879588d53d212cf3d920f0c48a0d6e22705",
    "V01@1100x800": "46d2dd5f53797a497fef2976e40b43e1798d0b58b3b8452e93e3b76369885e61",
    "V02@1100x800": "669e68386fcf5879f32021665ebcbb4af0d509ca954a40f49b87938ceee1f7dc",
    "V03@1100x800": "72174eb77427290a896b966b1d3a68a8a5eb7369f26edfa21b320c3e6854edb2",
    "V04@1100x800": "db47e6d0d2900250638c12fb91a1d291785e1c748b75f1308b3a57f506a56b27",
    "V05@1100x800": "50e9a2509cfe8f9f74afd7a7a2163024c18a013bbcaec1a11d057f42efab3f5a",
    "V06@1100x800": "94016fcf8ce6d937056cfa20d6eceec1de663c2499f323544a3328f3779212a9",
    "V07@1100x800": "5bdec64669c434ccae32af483a865b68f5c7ae261deccb246c538a376b1f036c",
    "V08@1100x800": "7dafb8b1c36b3ffd76c9b0e346b55eff4742d1e6e017d08899716b815499a093",
    "V09@1100x800": "a186fde2297ea9534bf9525cfeed516400db4c095a42da314e3fead8a73e5fb4",
    "V10@1100x800": "36297fe658daa349437db5cf6c3a5986e8ee18be97e73aa1fa52fca11759f146",
}
EXPECTED_KEYS = tuple(EXPECTED_DIGESTS)


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def canonical_digest(entry):
    text = json.dumps(entry, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_registry(path):
    path = Path(path)
    require(path.is_file(), f"missing registry file: {path}")
    raw = path.read_bytes()
    require(not raw.startswith(b"\xef\xbb\xbf"), "registry must not contain BOM")
    text = raw.decode("utf-8")
    require("\ufffd" not in text, "registry contains replacement character")

    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            require(key not in result, f"duplicate JSON key: {key}")
            result[key] = value
        return result

    return json.loads(text, object_pairs_hook=unique_pairs)


def _number(identifier, prefix):
    require(isinstance(identifier, str), f"invalid {prefix} id: {identifier!r}")
    require(identifier.startswith(prefix) and len(identifier) == len(prefix) + 2
            and identifier[len(prefix):].isdigit(),
            f"invalid {prefix} id: {identifier!r}")
    return int(identifier[len(prefix):])


def _check_cycle(entries_by_id):
    state = {}

    def visit(node):
        if state.get(node) == 1:
            raise AssertionError(f"dependency cycle at {node}")
        if state.get(node) == 2:
            return
        state[node] = 1
        for dependency in entries_by_id[node]["dependencies"]:
            visit(dependency)
        state[node] = 2

    for node in entries_by_id:
        visit(node)


def validate_registry(registry, root=ROOT):
    require(isinstance(registry, dict), "registry top-level must be an object")
    require(set(registry) == TOP_FIELDS,
            "registry top-level keys differ from frozen schema")
    require(registry["schema_version"] == 1, "schema_version must be 1")
    require(registry["project"] == "digital-huangbinhong", "project mismatch")
    require(registry["task"] == "1.9.7", "task mismatch")
    require(registry["generated_by"] == "scripts/build_registry.py",
            "generated_by mismatch")
    require(registry["viewports"] == list(VIEWPORTS), "dual viewport list mismatch")
    require(registry["browser_suite"] == BROWSER_SUITE,
            "browser suite registration mismatch")
    entries = registry["entries"]
    require(isinstance(entries, list) and entries, "entries must be a nonempty list")
    require(len(entries) == len(EXPECTED_KEYS),
            f"expected {len(EXPECTED_KEYS)} result keys, got {len(entries)}")

    by_id = {}
    for index, entry in enumerate(entries):
        require(isinstance(entry, dict), f"entry {index} must be an object")
        require(set(entry) == set(ENTRY_FIELDS),
                f"entry {index} fields differ from frozen schema")
        check_id = entry["check_id"]
        require(isinstance(check_id, str) and check_id,
                f"invalid check_id at entry {index}")
        require(check_id not in by_id, f"duplicate result key: {check_id}")
        for field in ("owner", "function", "expected", "kind"):
            require(isinstance(entry[field], str) and entry[field].strip(),
                    f"{check_id}: missing {field}")
        inputs = entry["inputs"]
        require(isinstance(inputs, list) and inputs and
                all(isinstance(item, str) and item.strip() for item in inputs),
                f"{check_id}: inputs must be nonempty strings")
        require(len(inputs) == len(set(inputs)),
                f"{check_id}: duplicate input token")
        dependencies = entry["dependencies"]
        require(isinstance(dependencies, list) and
                all(isinstance(item, str) and item for item in dependencies),
                f"{check_id}: dependencies must be strings")
        require(len(dependencies) == len(set(dependencies)),
                f"{check_id}: duplicate dependency")
        viewport = entry["viewport"]
        require(isinstance(viewport, list) and
                all(isinstance(item, str) for item in viewport),
                f"{check_id}: viewport must be a list")
        require(len(viewport) == len(set(viewport)),
                f"{check_id}: duplicate viewport")
        require(set(viewport) <= VIEWPORT_SET,
                f"{check_id}: invalid viewport {viewport!r}")
        ac_num = _number(entry["ac_id"], "AC-")
        req_num = _number(entry["req_id"], "REQ-")
        prd_num = _number(entry["prd_id"], "P-")
        require(ac_num == req_num == prd_num and 1 <= ac_num <= 29,
                f"{check_id}: REQ/P/AC binding mismatch")
        require(all(source in inputs for source in SOURCE_IDS[ac_num]),
                f"{check_id}: missing frozen input source for AC-{ac_num:02d}")
        by_id[check_id] = entry

    require(set(by_id) == set(EXPECTED_KEYS),
            "result key set differs from frozen 29 requirements, G, B, screen and V keys")
    primary_ids = {f"AC-{number:02d}" for number in range(1, 30)}
    for number in range(1, 30):
        check_id = f"AC-{number:02d}"
        entry = by_id[check_id]
        require(entry["req_id"] == f"REQ-{number:02d}" and
                entry["prd_id"] == f"P-{number:02d}" and
                entry["ac_id"] == check_id,
                f"{check_id}: primary same-number binding mismatch")
        expected_viewports = (list(VIEWPORTS) if number in DUAL_VIEWPORT_ACS else [])
        require(entry["viewport"] == expected_viewports,
                f"{check_id}: primary viewport mismatch")

    for check_id in primary_ids:
        for dependency in by_id[check_id]["dependencies"]:
            require(dependency in by_id, f"{check_id}: unknown dependency {dependency}")

    for check_id, entry in by_id.items():
        for dependency in entry["dependencies"]:
            require(dependency in by_id,
                    f"{check_id}: unknown dependency {dependency}")
            require(dependency != check_id, f"{check_id}: self dependency")
    _check_cycle(by_id)

    for check_id, entry in by_id.items():
        ac_num = _number(entry["ac_id"], "AC-")
        is_browser = ac_num in BROWSER_ACS or check_id.startswith(("B", "SCREEN-", "V"))
        if is_browser:
            require(entry["function"] in BROWSER_FUNCTIONS,
                    f"{check_id}: browser function must belong to the single suite")
            require(entry["function"].split(":", 1)[0] == "tests/browser_suite.py",
                    f"{check_id}: duplicate browser suite registration")
        if check_id.startswith(("B", "SCREEN-", "V")):
            require(len(entry["viewport"]) == 1 and entry["viewport"][0] in VIEWPORT_SET,
                    f"{check_id}: result key must bind one frozen viewport")
            require(check_id.endswith("@" + entry["viewport"][0]),
                    f"{check_id}: result key and viewport mismatch")

    run_views_entries = [check_id for check_id, entry in by_id.items()
                         if entry["function"] in {
                             BROWSER_SUITE,
                             "tests/browser_suite.py:W.run_views",
                         }]
    require(run_views_entries == ["AC-28"],
            f"browser suite must be registered exactly once at AC-28: {run_views_entries}")
    browser_files = {entry["function"].split(":", 1)[0]
                     for entry in entries
                     if entry["function"].split(":", 1)[0].startswith("tests/browser")}
    require(browser_files == {"tests/browser_suite.py"},
            f"duplicate browser suite files: {sorted(browser_files)}")

    root = Path(root)
    for check_id, entry in by_id.items():
        module_path, _, _ = entry["function"].partition(":")
        require(module_path and module_path.endswith(".py"),
                f"{check_id}: invalid function reference")
        if module_path != "tests/batch.py":
            require((root / module_path).is_file(),
                    f"{check_id}: missing function module {module_path}")

    for check_id, entry in by_id.items():
        require(canonical_digest(entry) == EXPECTED_DIGESTS[check_id],
                f"{check_id}: entry differs from frozen registry binding")

    return {
        "passed": True,
        "requirements": len({row["req_id"] for row in entries}),
        "entries": len(entries),
        "browser_suite": BROWSER_SUITE,
        "viewports": list(VIEWPORTS),
    }


def check_registry(target=None, root=ROOT, probes=True):
    root = Path(root)
    if target is None:
        registry = load_registry(root / REGISTRY_PATH)
    elif isinstance(target, dict):
        registry = target
    else:
        registry = load_registry(target)
    report = validate_registry(registry, root=root)
    report["negative_probes"] = len(run_negative_probes(registry, root=root)) if probes else 0
    report["path"] = REGISTRY_PATH
    return report


def _expect_rejected(registry, label, root):
    try:
        validate_registry(registry, root=root)
    except AssertionError:
        return label
    raise AssertionError(f"negative registry probe was accepted: {label}")


def run_negative_probes(registry, root=ROOT):
    rejected = []
    valid = copy.deepcopy(registry)
    by_id = {entry["check_id"]: entry for entry in valid["entries"]}

    missing = copy.deepcopy(valid)
    missing["entries"] = [entry for entry in missing["entries"]
                          if entry["check_id"] != "AC-07"]
    rejected.append(_expect_rejected(missing, "missing binding AC-07", root))

    wrong_binding = copy.deepcopy(valid)
    target = next(entry for entry in wrong_binding["entries"]
                  if entry["check_id"] == "AC-07")
    target["ac_id"] = "AC-08"
    rejected.append(_expect_rejected(wrong_binding, "wrong REQ/P/AC binding", root))

    duplicate = copy.deepcopy(valid)
    duplicate["entries"].append(copy.deepcopy(by_id["AC-07"]))
    rejected.append(_expect_rejected(duplicate, "duplicate result key", root))

    duplicate_key_text = '{"a": 1, "a": 2}'
    with tempfile.TemporaryDirectory(prefix="hbh-registry-check-") as temp_dir:
        probe_path = Path(temp_dir) / "duplicate.json"
        probe_path.write_text(duplicate_key_text, encoding="utf-8")
        try:
            load_registry(probe_path)
        except AssertionError:
            rejected.append("duplicate JSON key")
        else:
            raise AssertionError("negative registry probe was accepted: duplicate JSON key")

    bad_dependency = copy.deepcopy(valid)
    target = next(entry for entry in bad_dependency["entries"]
                  if entry["check_id"] == "AC-07")
    target["dependencies"] = ["AC-99"]
    rejected.append(_expect_rejected(bad_dependency, "unknown dependency", root))

    cycle = copy.deepcopy(valid)
    target = next(entry for entry in cycle["entries"]
                  if entry["check_id"] == "AC-05")
    target["dependencies"] = ["AC-07"]
    rejected.append(_expect_rejected(cycle, "dependency cycle", root))

    bad_viewport = copy.deepcopy(valid)
    target = next(entry for entry in bad_viewport["entries"]
                  if entry["check_id"] == "AC-12")
    target["viewport"] = ["1280x720"]
    rejected.append(_expect_rejected(bad_viewport, "wrong primary viewport", root))

    split_viewport = copy.deepcopy(valid)
    target = next(entry for entry in split_viewport["entries"]
                  if entry["check_id"] == "V08@1100x800")
    target["viewport"] = ["1440x900"]
    rejected.append(_expect_rejected(split_viewport, "result key viewport mismatch", root))

    missing_result = copy.deepcopy(valid)
    missing_result["entries"] = [entry for entry in missing_result["entries"]
                                 if entry["check_id"] != "V08@1100x800"]
    rejected.append(_expect_rejected(missing_result, "missing visual result key", root))

    bad_result = copy.deepcopy(valid)
    target = next(entry for entry in bad_result["entries"]
                  if entry["check_id"] == "B01@1440x900")
    target["check_id"] = "B01"
    rejected.append(_expect_rejected(bad_result, "unexpected result key", root))

    missing_input = copy.deepcopy(valid)
    target = next(entry for entry in missing_input["entries"]
                  if entry["check_id"] == "AC-12")
    target["inputs"] = [item for item in target["inputs"] if item != "S1.109"]
    rejected.append(_expect_rejected(missing_input, "missing input source", root))

    duplicate_suite = copy.deepcopy(valid)
    target = next(entry for entry in duplicate_suite["entries"]
                  if entry["check_id"] == "AC-12")
    target["function"] = "tests/browser_shell.py:shell"
    rejected.append(_expect_rejected(duplicate_suite, "second browser suite", root))

    second_run = copy.deepcopy(valid)
    target = next(entry for entry in second_run["entries"]
                  if entry["check_id"] == "AC-01")
    target["function"] = BROWSER_SUITE
    rejected.append(_expect_rejected(second_run, "duplicate run_views suite", root))

    wrong_owner = copy.deepcopy(valid)
    target = next(entry for entry in wrong_owner["entries"]
                  if entry["check_id"] == "AC-17")
    target["owner"] = "项目负责人"
    rejected.append(_expect_rejected(wrong_owner, "wrong owner", root))

    bad_expected = copy.deepcopy(valid)
    target = next(entry for entry in bad_expected["entries"]
                  if entry["check_id"] == "AC-17")
    target["expected"] = ""
    rejected.append(_expect_rejected(bad_expected, "missing expected assertion", root))

    return rejected


def run_contract_tests(root=ROOT):
    registry = load_registry(Path(root) / REGISTRY_PATH)
    report = validate_registry(registry, root=root)
    assert report["passed"] is True
    assert report["requirements"] == 29
    assert report["entries"] == len(EXPECTED_KEYS)
    assert report["browser_suite"] == BROWSER_SUITE
    assert report["viewports"] == list(VIEWPORTS)
    assert set(EXPECTED_KEYS) == {
        entry["check_id"] for entry in registry["entries"]
    }

    rejected = run_negative_probes(registry, root=root)
    assert len(rejected) == 15
    assert "missing binding AC-07" in rejected
    assert "duplicate result key" in rejected
    assert "wrong primary viewport" in rejected
    assert "second browser suite" in rejected

    mutated = copy.deepcopy(registry)
    mutated["entries"][0]["check_id"] = mutated["entries"][1]["check_id"]
    caught = None
    try:
        validate_registry(mutated, root=root)
    except AssertionError as error:
        caught = error
    assert caught is not None
    assert "duplicate result key" in str(caught)

    mutated_suite = copy.deepcopy(registry)
    mutated_suite["browser_suite"] = "tests/browser_shell.py:shell"
    caught = None
    try:
        validate_registry(mutated_suite, root=root)
    except AssertionError as error:
        caught = error
    assert caught is not None
    assert "browser suite registration mismatch" in str(caught)

    with tempfile.TemporaryDirectory(prefix="hbh-registry-contract-") as temp_dir:
        probe_path = Path(temp_dir) / "duplicate.json"
        probe_path.write_text('{"a": 1, "a": 2}', encoding="utf-8")
        caught = None
        try:
            load_registry(probe_path)
        except AssertionError as error:
            caught = error
        assert caught is not None
        assert "duplicate JSON key" in str(caught)
    return len(rejected) + 3


if __name__ == "__main__":
    run_contract_tests(ROOT)


def main():
    try:
        report = check_registry(ROOT / REGISTRY_PATH, root=ROOT, probes=True)
    except AssertionError as error:
        print(f"REGISTRY_INVALID: {error}", file=sys.stderr)
        return 1
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
