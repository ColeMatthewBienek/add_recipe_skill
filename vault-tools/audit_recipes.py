"""
Recipe Vault Tag Audit
======================
Reads every recipe .md file in an Obsidian vault, audits its frontmatter tags
against rules derived from the actual recipe content, and produces:

  1. _AUDIT_REPORT.md  — human-readable, grouped by severity, with wikilinks
  2. _AUDIT_FIXES.json — structured fix plan (path, current_tags, proposed_tags, issues)

This script is READ-ONLY against your vault. It only writes the two report files.
A separate apply-fixes script (Phase 2) consumes _AUDIT_FIXES.json.

Run from the vault root:
    python audit_recipes.py .

Or from anywhere:
    python audit_recipes.py "$RECIPE_VAULT_ROOT"

Design philosophy
-----------------
- Multi-signal detection: a tag is suggested only when ≥2 supporting keywords
  appear (or 1 strong signal in the title), to avoid the substring-match disasters
  that produced the current vault state.
- Anti-rules: explicit list of "looks like X but isn't" patterns
  (e.g., "french fries" does not imply cuisine/french).
- Title-weighted: signals in the title count for more than signals in the body.
- Folder-aware: the folder strongly implies method (Air Fryer → method/air-fryer).
- Conservative on remove, aggressive on flag: we never remove a tag we're not sure
  about — we just flag it for human review.
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

# ============================================================================
# RULES
# ============================================================================

CUISINE_RULES: dict[str, dict] = {
    "american": {
        "keywords": [
            ("bbq", 2), ("buffalo sauce", 3), ("buffalo wing", 3), ("ranch dressing", 2),
            ("cornbread", 3), ("chick-fil-a", 3), ("chick fil a", 3), ("kfc", 3),
            ("popeyes", 3), ("mcdonald", 3), ("philly cheesesteak", 3),
            ("mac and cheese", 3), ("macaroni and cheese", 3), ("smashburger", 3),
            ("smash burger", 3), ("sloppy joe", 3), ("meatloaf", 3),
            ("red lobster", 3), ("cheddar bay", 3), ("copycat", 1),
        ],
        "anti_phrases": [],
    },
    "chinese": {
        "keywords": [
            ("chinese", 3), ("cantonese", 3), ("taiwanese", 3), ("szechuan", 3),
            ("sichuan", 3), ("char siu", 3), ("char-siu", 3), ("lo mein", 3),
            ("chow mein", 3), ("kung pao", 3), ("sweet and sour", 2),
            ("general tso", 3), ("orange chicken", 3), ("sesame chicken", 3),
            ("egg roll", 3), ("wonton", 3), ("dim sum", 3), ("hong kong", 3),
            ("black bean sauce", 3), ("shaoxing", 3), ("five spice", 2),
            ("five-spice", 2), ("hot and sour", 3), ("lu rou", 3),
            ("popcorn chicken", 3), ("panda express", 3), ("beijing beef", 3),
            ("san choy bow", 3), ("oyster sauce", 1),
        ],
        "anti_phrases": [],
    },
    "japanese": {
        "keywords": [
            ("japanese", 3), ("teriyaki", 3), ("udon", 3), ("ramen", 3),
            ("tonkatsu", 3), ("yaki", 2), ("miso", 3), ("dashi", 3), ("katsu", 3),
            ("sushi", 3), ("kakuni", 3), ("matcha", 3), ("yaki udon", 3),
        ],
        "anti_phrases": [],
    },
    "thai": {
        "keywords": [
            ("thai", 3), ("pad thai", 3), ("pad see ew", 3), ("pad kra pao", 3),
            ("pad kee mao", 3), ("drunken noodles", 3), ("kra pao", 3),
            ("som tum", 3), ("papaya salad", 3), ("thai basil", 3),
            ("holy basil", 3), ("thai peanut", 3), ("thai green", 3),
            ("thai yellow", 3), ("thai red", 3), ("thai chili", 2),
            ("nam pla", 3), ("galangal", 3), ("kaffir lime", 3),
        ],
        "anti_phrases": [],
    },
    "indian": {
        "keywords": [
            ("indian", 3), ("tikka", 3), ("masala", 3), ("vindaloo", 3),
            ("naan", 3), ("tandoori", 3), ("biryani", 3), ("paneer", 3),
            ("korma", 3), ("saag", 3), ("chana", 3), ("roti", 3),
            ("ghee", 2), ("garam masala", 3),
        ],
        "anti_phrases": [],
    },
    "korean": {
        "keywords": [
            ("korean", 3), ("bulgogi", 3), ("kimchi", 3), ("gochujang", 3),
            ("galbi", 3), ("kbbq", 3), ("k-bbq", 3), ("korean bbq", 3),
            ("tteok", 3),
        ],
        "anti_phrases": [],
    },
    "vietnamese": {
        "keywords": [
            ("vietnamese", 3), ("pho", 3), ("phở", 3), ("banh mi", 3),
            ("bun cha", 3), ("nuoc cham", 3), ("bo luc lac", 3),
            ("shaking beef", 3),
        ],
        "anti_phrases": [],
    },
    "filipino": {
        "keywords": [
            ("filipino", 3), ("adobo chicken", 3), ("chicken adobo", 3),
            ("inasal", 3), ("lumpia", 3), ("pancit", 3), ("sinigang", 3),
            ("calamansi", 3), ("annatto", 2),
        ],
        "anti_phrases": [],
    },
    "mexican": {
        "keywords": [
            ("mexican", 3), ("taco", 3), ("enchilada", 3), ("carnitas", 3),
            ("salsa", 2), ("guacamole", 3), ("burrito", 3), ("fajita", 3),
            ("pozole", 3), ("chimichanga", 3), ("queso", 2), ("chipotle", 2),
            ("tortilla", 1),
        ],
        "anti_phrases": [],
    },
    "italian": {
        "keywords": [
            ("italian", 1),
            ("pasta", 2), ("marinara", 3), ("pesto", 3), ("tuscan", 3),
            ("spaghetti", 3), ("lasagna", 3), ("risotto", 3), ("gnocchi", 3),
            ("bolognese", 3), ("carbonara", 3), ("alfredo", 3), ("penne", 3),
            ("fettuccine", 3), ("meatball", 2), ("cacio e pepe", 3),
            ("mozzarella", 2), ("ricotta", 2), ("tortellini", 3),
            ("italian sausage", 3), ("ciabatta", 2), ("rustica", 2),
            ("macaroni grill", 3), ("parmigiano", 2),
        ],
        "anti_phrases": [
            "italian-style breadcrumb", "italian style breadcrumb",
            "italian dressing",
        ],
    },
    "cajun": {
        "keywords": [
            ("cajun", 3), ("gumbo", 3), ("jambalaya", 3), ("creole", 3),
            ("etouffee", 3), ("andouille", 3), ("new orleans", 3),
        ],
        "anti_phrases": [],
    },
    "mediterranean": {
        "keywords": [
            ("mediterranean", 3), ("greek", 3), ("falafel", 3), ("tzatziki", 3),
            ("shawarma", 3), ("hummus", 3), ("pita", 2), ("tabbouleh", 3),
            ("souvlaki", 3),
        ],
        "anti_phrases": [
            "greek yogurt",
        ],
    },
    "french": {
        "keywords": [
            ("french onion soup", 3), ("croissant", 3), ("souffle", 3),
            ("ratatouille", 3), ("coq au vin", 3), ("beef bourguignon", 3),
            ("crepe", 3), ("quiche", 3), ("bechamel", 3), ("hollandaise", 3),
            ("boeuf bourguignon", 3), ("french toast", 3), ("beignet", 3),
            ("pommes frites", 3), ("dauphinois", 3), ("crème fraîche", 2),
            ("creme fraiche", 2),
        ],
        "anti_phrases": [
            "french fries",
            "french bread",
            "french-fried",
            "french-style",
        ],
    },
    "spanish": {
        "keywords": [
            ("paella", 3), ("spanish", 3), ("tapas", 3), ("romesco", 3),
            ("sangria", 3), ("chorizo", 2), ("saffron", 1),
        ],
        "anti_phrases": [],
    },
    "jamaican": {
        "keywords": [
            ("jamaican", 3), ("jerk chicken", 3), ("jerk pork", 3),
            ("jerk seasoning", 3), ("jerk paste", 3), ("ackee", 3),
        ],
        "anti_phrases": [],
    },
    "fusion": {
        "keywords": [
            ("crunchwrap", 3), ("korean taco", 3), ("kbbq taco", 3),
            ("k-bbq taco", 3), ("bulgogi fries", 3), ("kimchi fries", 3),
        ],
        "anti_phrases": [],
    },
    "british": {
        "keywords": [
            ("british", 3), ("fish and chips", 3), ("fish & chips", 3),
            ("shepherd's pie", 3), ("shepherds pie", 3),
        ],
        "anti_phrases": [],
    },
    "singaporean": {
        "keywords": [("singapore noodles", 3), ("singaporean", 3)],
        "anti_phrases": [],
    },
    "moroccan": {
        "keywords": [("moroccan", 3), ("tagine", 3), ("harissa", 3)],
        "anti_phrases": [],
    },
    "german": {
        "keywords": [
            ("german", 3), ("schnitzel", 3), ("spaetzle", 3),
            ("sauerbraten", 3),
        ],
        "anti_phrases": [],
    },
    "hawaiian": {
        "keywords": [
            ("hawaiian", 3), ("spam musubi", 3), ("kalua pork", 3),
            ("poke bowl", 3),
        ],
        "anti_phrases": [],
    },
}

PROTEIN_RULES: dict[str, dict] = {
    "chicken": {
        "keywords": [
            "chicken", "drumstick", "chicken thigh", "chicken breast",
            "chicken wing", "drumette", "rotisserie chicken",
        ],
        "anti_phrases": [
            "chicken stock", "chicken broth", "chicken bouillon",
            "chicken-flavored", "chicken flavor",
            "chicken fat", "chicken oil",
            "with chicken", "or chicken", "and chicken",
            "good with chicken", "great with chicken", "serve with chicken",
            "goes well with chicken", "pairs with chicken", "alongside chicken",
            "roast chicken",
            ", chicken,",
            "melted chicken",
        ],
    },
    "beef": {
        "keywords": [
            "beef", "steak", "ribeye", "sirloin", "flank steak", "skirt steak",
            "brisket", "ground beef", "chuck roast", "stew meat", "short rib",
        ],
        "anti_phrases": [
            "beef stock", "beef broth", "beef bouillon",
        ],
    },
    "pork": {
        "keywords": [
            "pork", "bacon", "prosciutto", "pancetta", "italian sausage",
            "ribs", "pork belly", "char siu", "char-siu", "carnitas",
            "kakuni", "lu rou fan", "ground pork",
        ],
        "anti_phrases": [
            "with pork", "or pork", "and pork",
            "great with pork", "serve with pork",
            ", pork,", ", pork ", "roast pork",
        ],
    },
    "shrimp": {
        "keywords": ["shrimp", "prawn"],
        "anti_phrases": [],
    },
    "fish": {
        "keywords": [
            "salmon", "tilapia", "halibut", "mahi", "trout", "sea bass",
            "snapper", "tuna", "white fish", "fish fillet", "fish loin",
            "cod fillet", "cod loin", "flounder", "haddock", "swordfish",
            "fish, ", "tilapia,",
            # Bare-title-only matches handled separately in detect_proteins()
        ],
        "anti_phrases": [
            "fish sauce", "fish stock", "fish broth", "fish ball",
            "fishy",
        ],
    },
    "seafood": {
        "keywords": [
            "scallop", "lobster", "crab", "clam", "mussel", "oyster ",
            "calamari", "squid", "octopus", "crawfish", "crabmeat",
        ],
        "anti_phrases": [
            "oyster sauce",
        ],
    },
    "tofu": {
        "keywords": ["tofu", "soybean curd"],
        "anti_phrases": [],
    },
    "lamb": {
        "keywords": ["lamb", "mutton"],
        "anti_phrases": [],
    },
    "duck": {
        "keywords": ["duck breast", "duck leg", "duck confit", "duck fat"],
        "anti_phrases": [],
    },
    "turkey": {
        "keywords": ["turkey", "ground turkey"],
        "anti_phrases": [
            "with turkey", "or turkey", "and turkey",
            "great with turkey", "serve with turkey",
            "chicken, turkey", "chicken,turkey",
            ", turkey,", ", turkey ", "roast turkey",
        ],
    },
}

# Bare protein words in titles are strong signals on their own.
# (Body matches for these need the more specific keyword phrases above.)
TITLE_ONLY_PROTEIN_KEYWORDS: dict[str, list] = {
    "chicken": ["chicken"],
    "beef":    ["beef", "steak"],
    "pork":    ["pork", "bacon"],
    "fish":    ["fish", "cod", "salmon", "tuna"],
    "shrimp":  ["shrimp", "prawn"],
    "seafood": ["seafood", "scallop", "lobster", "crab", "clam", "mussel"],
    "tofu":    ["tofu"],
    "lamb":    ["lamb"],
    "duck":    ["duck"],
    "turkey":  ["turkey"],
}

DIET_RULES: dict[str, dict] = {
    "spicy": {
        "keywords": [
            "chili", "chilli", "chile ", "jalapeño", "jalapeno", "hot sauce",
            "spicy", "sriracha", "gochujang", "cayenne", "habanero", "serrano",
            "red pepper flake", "thai chili", "chili crisp", "chili oil",
            "scotch bonnet", "ghost pepper", "buffalo sauce", "fresno",
        ],
        "anti_phrases": [
            "chili powder",
            "non-spicy",
        ],
    },
    "creamy": {
        "keywords": [
            "heavy cream", "cream cheese", "creamy", "coconut cream",
            "evaporated milk", "half and half", "alfredo",
            "crème fraîche", "creme fraiche", "whipping cream",
        ],
        "anti_phrases": [],
    },
    "citrus": {
        "keywords": [
            "lemon", "lime", "yuzu", "orange zest", "orange peel", "key lime",
            "calamansi",
        ],
        "anti_phrases": [
            "lemon pepper seasoning",
        ],
    },
    "garlic": {
        "keywords": ["garlic"],
        "anti_phrases": [],
    },
}

METHOD_RULES: dict[str, dict] = {
    "air-fryer": {
        "keywords": ["air fry", "air-fry", "airfryer", "air fryer"],
        "anti_phrases": [],
    },
    "instant-pot": {
        "keywords": ["instant pot", "pressure cooker", "pressure cook", "instapot"],
        "anti_phrases": [],
    },
    "slow-cooker": {
        "keywords": ["slow cooker", "crock pot", "crockpot", "slow-cook"],
        "anti_phrases": [],
    },
    "wok": {
        "keywords": ["wok"],
        "anti_phrases": [],
    },
    "stir-fry": {
        "keywords": ["stir fry", "stir-fry", "stirfry"],
        "anti_phrases": [],
    },
    "stovetop": {
        "keywords": ["skillet", "saucepan", "stovetop", "stove top", "frying pan"],
        "anti_phrases": [],
    },
    "baked": {
        "keywords": [
            "preheat the oven", "preheat oven", "bake at", "bake in the oven",
            "bake for", "sheet pan", "baking sheet", "casserole dish",
            "preheat to", "into the oven",
        ],
        "anti_phrases": [],
    },
    "fried": {
        "keywords": [
            "deep fry", "deep-fry", "deep fried", "deep-fried", "fryer basket",
            "vegetable oil for frying", "oil for deep fry",
        ],
        "anti_phrases": [],
    },
    "cast-iron": {
        "keywords": ["cast iron", "cast-iron"],
        "anti_phrases": [],
    },
    "rice-cooker": {
        "keywords": ["rice cooker"],
        "anti_phrases": [],
    },
    "blender": {
        "keywords": ["blender", "vitamix"],
        "anti_phrases": [],
    },
    "fermented": {
        "keywords": ["fermentation", "ferment for", "ferment at"],
        "anti_phrases": [],
    },
    "grilled": {
        "keywords": ["grill", "grilled", "barbecue", "charcoal grill"],
        "anti_phrases": [
            "grill cheese", "grilled cheese",
        ],
    },
}

TYPE_RULES: dict[str, dict] = {
    "soup": {
        "keywords": ["soup", "chowder", "bisque", "broth-based"],
        "anti_phrases": [],
    },
    "curry": {"keywords": ["curry"], "anti_phrases": []},
    "noodles": {
        "keywords": [
            "noodle", "udon", "ramen", "spaghetti", "fettuccine", "lo mein",
            "pad thai", "pad see ew", "linguine", "vermicelli",
        ],
        "anti_phrases": [],
    },
    "rice": {
        "keywords": ["fried rice", "biryani", "paella", "lu rou fan", "rice bowl"],
        "anti_phrases": [],
    },
    "appetizer": {
        "keywords": ["appetizer", "fritter", "wings", "fries", "snack"],
        "anti_phrases": [],
    },
    "dessert": {
        "keywords": [
            "dessert", "cookie", "cake", "donut", "doughnut", "cobbler",
            " pie", "tart", "brownie", "sorbet", "ice cream", "pastry",
            "danish", "puff pastry", "muffin",
        ],
        "anti_phrases": [
            "shepherd's pie", "shepherds pie", "pot pie",
            "savory pie",
        ],
    },
    "sauce": {
        "keywords": [
            "sauce recipe", "paste recipe", "dipping sauce", "condiment",
            "dressing recipe", "curry paste", "spice blend",
        ],
        "anti_phrases": [],
    },
    "salad": {"keywords": ["salad"], "anti_phrases": []},
    "wrap": {"keywords": ["wrap"], "anti_phrases": []},
    "sandwich": {
        "keywords": ["sandwich", "grinder sub", "grinder sandwich",
                     "panini", "burger"],
        "anti_phrases": [],
    },
    "bread": {
        "keywords": [
            "naan", "roti", "biscuit", "garlic bread", "cornbread",
            "ciabatta",
        ],
        "anti_phrases": [],
    },
    "pizza": {"keywords": ["pizza"], "anti_phrases": []},
    "beverage": {"keywords": ["smoothie", "lemonade", " soda"], "anti_phrases": []},
    "side-dish": {"keywords": ["side dish", "accompaniment"], "anti_phrases": []},
}

FOLDER_METHOD: dict[str, str] = {
    "Air Fryer": "air-fryer",
    "Instant Pot": "instant-pot",
    "Wok": "wok",
    "Cast Iron Pan": "cast-iron",
    "Rice Cooker": "rice-cooker",
    "Vitamix": "blender",
    "Sodamaker": "blender",
    "Fermented": "fermented",
    "Fried foods": "fried",
    "Baked Food": "baked",
    "Stovetop": "stovetop",
    "Deserts": None,
    "Noodles": None,
    "Spices and Sauces": None,
}

TITLE_SCORE_FLOOR = 2
COMBINED_SCORE_FLOOR = 3

# ============================================================================
# CORE DETECTION
# ============================================================================

@dataclass
class FileAudit:
    path: str
    title: str | None
    folder: str
    current_tags: set = field(default_factory=set)
    proposed_tags: set = field(default_factory=set)
    issues: list = field(default_factory=list)
    debug: dict = field(default_factory=dict)


FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n?(.*)", re.DOTALL)

# Known frontmatter keys that can hold YAML block-style lists (one `- item`
# per line under the key). The parser already handles `tags:` specially; this
# set lets us swallow the child `- ...` lines under other list-typed keys so
# we don't accidentally read them as new top-level keys.
LIST_TYPED_KEYS = {"tags", "extraction_issues"}


def parse_frontmatter(text: str):
    m = FRONTMATTER_RE.match(text)
    if not m:
        return {"title": None, "tags": [], "extras": {}}, text
    fm_text, body = m.group(1), m.group(2)
    fm = {"title": None, "tags": [], "extras": {}}
    in_tags = False
    in_other_list = False  # swallowing child `- ...` lines under a list-typed extra
    for line in fm_text.splitlines():
        stripped = line.strip()
        if line.startswith("title:"):
            fm["title"] = line.split(":", 1)[1].strip().strip('"').strip("'")
            in_tags = False
            in_other_list = False
        elif line.startswith("tags:"):
            after = line.split(":", 1)[1].strip()
            if after:
                for part in after.strip("[]").split(","):
                    p = part.strip().strip('"').strip("'")
                    if p:
                        fm["tags"].append(p)
                in_tags = False
            else:
                in_tags = True
            in_other_list = False
        elif in_tags and stripped.startswith("-"):
            fm["tags"].append(stripped[1:].strip().strip('"').strip("'"))
        elif in_other_list and stripped.startswith("-"):
            # Silently swallow child items under non-tags list-typed keys.
            # We only record the scalar form (or empty) of the parent key.
            continue
        elif stripped and not line.startswith(" ") and not line.startswith("\t") \
                and not line.startswith("-"):
            in_tags = False
            in_other_list = False
            if ":" in line:
                k, v = line.split(":", 1)
                key = k.strip()
                val = v.strip().strip('"').strip("'")
                fm["extras"][key] = val
                # If this key is a known list-typed extra and the value is
                # empty, the following indented `- ...` lines are list items;
                # swallow them rather than misreading them as new keys.
                if key in LIST_TYPED_KEYS and key != "tags" and not val:
                    in_other_list = True
    return fm, body


def strip_anti_phrases(text: str, anti_phrases: list) -> str:
    out = text
    for phrase in anti_phrases:
        out = out.replace(phrase, " ")
    return out


def score_keywords(title_lower, body_lower, keywords, anti_phrases):
    cleaned_title = strip_anti_phrases(title_lower, anti_phrases)
    cleaned_body = strip_anti_phrases(body_lower, anti_phrases)
    title_score = 0
    body_score = 0
    matched = []
    for entry in keywords:
        if isinstance(entry, tuple):
            kw, weight = entry
        else:
            kw, weight = entry, 2
        if kw in cleaned_title:
            title_score += weight
            matched.append(f"{kw}!T")
        elif kw in cleaned_body:
            body_score += weight
            matched.append(kw)
    return title_score, title_score + body_score, matched


def detect_cuisines(title_lower, body_lower):
    detected = {}
    for cuisine, rule in CUISINE_RULES.items():
        title_score, total_score, matched = score_keywords(
            title_lower, body_lower, rule["keywords"], rule["anti_phrases"]
        )
        if title_score >= TITLE_SCORE_FLOOR or total_score >= COMBINED_SCORE_FLOOR:
            detected[cuisine] = {
                "title_score": title_score,
                "total_score": total_score,
                "matched": matched,
            }
    return detected


def detect_proteins(title_lower, body_lower):
    detected = {}
    for protein, rule in PROTEIN_RULES.items():
        cleaned_title = strip_anti_phrases(title_lower, rule["anti_phrases"])
        cleaned_body = strip_anti_phrases(body_lower, rule["anti_phrases"])
        matched = []
        in_title = False
        for kw in rule["keywords"]:
            if kw in cleaned_title:
                matched.append(f"{kw}!T")
                in_title = True
            elif kw in cleaned_body:
                matched.append(kw)
        # Title-only fallback: bare protein words in title are strong signals
        # (e.g., "Fish with Black Bean Sauce", "Coconut Fish Curry").
        # Only fires if anti-phrase scrubbing leaves the bare word intact.
        if not matched:
            bare_kws = TITLE_ONLY_PROTEIN_KEYWORDS.get(protein, [])
            for kw in bare_kws:
                if kw in cleaned_title:
                    matched.append(f"{kw}!T-bare")
                    in_title = True
                    break
        if matched:
            detected[protein] = {"matched": matched, "in_title": in_title}
    return detected


def is_truly_vegetarian(detected_proteins):
    meat = {"chicken", "beef", "pork", "shrimp", "fish", "seafood",
            "lamb", "duck", "turkey"}
    return not (set(detected_proteins.keys()) & meat)


def detect_methods(title_lower, body_lower, folder):
    methods = set()
    for method, rule in METHOD_RULES.items():
        cleaned_body = strip_anti_phrases(body_lower, rule["anti_phrases"])
        cleaned_title = strip_anti_phrases(title_lower, rule["anti_phrases"])
        for kw in rule["keywords"]:
            if kw in cleaned_title or kw in cleaned_body:
                methods.add(method)
                break
    folder_method = FOLDER_METHOD.get(folder)
    if folder_method:
        methods.add(folder_method)
    if "wok" in methods:
        methods.add("stir-fry")
    return methods


def detect_diets(title_lower, body_lower):
    diets = set()
    for diet, rule in DIET_RULES.items():
        if diet == "garlic":
            # Garlic is detected if ANY of:
            #  - 'garlic' in title
            #  - garlic powder/granules/paste mentioned in seasoning lists (very common)
            #  - >= 2 mentions of 'garlic' anywhere in body
            #  - explicit clove count >= 2
            if "garlic" in title_lower:
                diets.add(diet)
                continue
            garlic_forms = ["garlic powder", "garlic granule", "garlic paste",
                            "minced garlic", "chopped garlic", "crushed garlic",
                            "grated garlic", "garlic salt", "roasted garlic",
                            "fried garlic", "garlic butter"]
            if any(form in body_lower for form in garlic_forms):
                diets.add(diet)
                continue
            if body_lower.count("garlic") >= 2:
                diets.add(diet)
                continue
            m = re.search(r"(\d+)\s*(?:-\s*\d+)?\s+cloves?\s+(?:of\s+)?garlic", body_lower)
            if m and int(m.group(1)) >= 2:
                diets.add(diet)
            continue
        cleaned_title = strip_anti_phrases(title_lower, rule["anti_phrases"])
        cleaned_body = strip_anti_phrases(body_lower, rule["anti_phrases"])
        for kw in rule["keywords"]:
            if kw in cleaned_title or kw in cleaned_body:
                diets.add(diet)
                break
    return diets


def detect_types(title_lower, body_lower, folder):
    types = set()
    for ttype, rule in TYPE_RULES.items():
        cleaned_title = strip_anti_phrases(title_lower, rule["anti_phrases"])
        for kw in rule["keywords"]:
            if kw in cleaned_title:
                types.add(ttype)
                break
    if folder == "Deserts":
        types.add("dessert")
    return types

# ============================================================================
# AUDIT LOGIC
# ============================================================================

VALID_METHODS = set(METHOD_RULES.keys())
VALID_TYPES = set(TYPE_RULES.keys()) | {"main-dish", "side-dish"}
VALID_CUISINES = set(CUISINE_RULES.keys())
VALID_PROTEINS = set(PROTEIN_RULES.keys()) | {"vegetarian"}
VALID_DIETS = set(DIET_RULES.keys()) | {"sweet"}
# Prep tags describe how a recipe fits into the user's cooking practice
# (meal-prep, batch-cook, etc.). Added via manual shorthand or auto-detection
# from keyword signals. See add-recipe skill's tagging-rules.md for criteria.
VALID_PREPS = {"meal-prep"}

VALID_NAMESPACES = {
    "cuisine": VALID_CUISINES,
    "protein": VALID_PROTEINS,
    "method": VALID_METHODS,
    "diet": VALID_DIETS,
    "type": VALID_TYPES,
    "prep": VALID_PREPS,
}

# Image-related frontmatter (added by the add-recipe skill's image extraction).
# These are recognized as valid extras — not flagged as unknown — and are
# subject to the consistency checks in audit_image_fields().
VALID_IMAGE_SOURCES = {"scraped", "user-provided", "generated", "none"}
IMAGE_PATH_RE = re.compile(r"^attachments/[^/\\]+\.[A-Za-z0-9]+$")

# Reel-source frontmatter (added by the add-recipe skill's reel-workflow.md).
# Validates the three new fields on short-form social video imports.
VALID_SOURCE_PLATFORMS = {"instagram", "tiktok", "facebook", "vimeo"}
VALID_EXTRACTION_CONFIDENCE = {"high", "medium", "low"}
REEL_URL_PATTERNS = (
    "instagram.com/reel/", "instagram.com/p/", "instagram.com/tv/",
    "tiktok.com/", "vm.tiktok.com/",
    "facebook.com/reel/", "facebook.com/share/r/", "fb.watch/",
    "facebook.com/",  # broader fallback for facebook.com/*/videos/
    "vimeo.com/",
)


def audit_reel_fields(fm_extras: dict) -> list:
    """Validate source_platform:, extraction_confidence:, extraction_issues:
    frontmatter fields added by the reel-workflow in the add-recipe skill.
    Returns a list of issue dicts (same shape as the tag issues).
    """
    issues = []
    platform = (fm_extras.get("source_platform") or "").strip().strip('"').strip("'").lower()
    confidence = (fm_extras.get("extraction_confidence") or "").strip().strip('"').strip("'").lower()
    issues_raw = (fm_extras.get("extraction_issues") or "").strip()
    video_url = (fm_extras.get("video_url") or "").strip().strip('"').strip("'").lower()

    # source_platform: vocabulary
    if platform and platform not in VALID_SOURCE_PLATFORMS:
        issues.append({
            "severity": "medium",
            "kind": "source_platform_invalid",
            "msg": f"source_platform: {platform!r} not in {sorted(VALID_SOURCE_PLATFORMS)}",
            "fix": {},
        })

    # source_platform should only appear when video_url is a reel URL
    if platform in VALID_SOURCE_PLATFORMS:
        if not video_url:
            issues.append({
                "severity": "medium",
                "kind": "source_platform_without_video_url",
                "msg": f"source_platform: {platform} set but no video_url present",
                "fix": {},
            })
        elif not any(pat in video_url for pat in REEL_URL_PATTERNS):
            issues.append({
                "severity": "low",
                "kind": "source_platform_url_mismatch",
                "msg": f"source_platform: {platform} but video_url ({video_url[:80]}) doesn't match any known reel URL pattern",
                "fix": {},
            })

    # extraction_confidence: vocabulary
    if confidence and confidence not in VALID_EXTRACTION_CONFIDENCE:
        issues.append({
            "severity": "medium",
            "kind": "extraction_confidence_invalid",
            "msg": f"extraction_confidence: {confidence!r} not in {sorted(VALID_EXTRACTION_CONFIDENCE)}",
            "fix": {},
        })

    # Consistency: confidence vs issues list
    # `issues_raw` is empty string when extraction_issues: is a multi-line YAML list
    # (the parser doesn't read child lines). It's the literal scalar when written
    # inline as `extraction_issues: []` or `extraction_issues: "foo"`. The most
    # reliable signal of "non-empty issues list" is the literal scalar `[]` vs
    # anything else, OR an empty value with a multi-line follow-up (which we
    # can't see here). Be conservative: only flag the high-confidence case where
    # the field is explicitly the empty inline list.
    issues_explicitly_empty = issues_raw in ("[]", "")
    if confidence == "low" and issues_explicitly_empty and "extraction_issues" in fm_extras and issues_raw == "[]":
        issues.append({
            "severity": "low",
            "kind": "low_confidence_no_issues",
            "msg": "extraction_confidence: low but extraction_issues: [] — if confidence is low, the reasons should be recorded in the issues list",
            "fix": {},
        })

    return issues



def audit_image_fields(fm_extras: dict, vault_root: Path) -> list:
    """Validate image:, image_source:, image_missing: frontmatter fields.
    Returns a list of issue dicts (same shape as the tag issues).
    """
    issues = []
    image_val = fm_extras.get("image")
    src_val = (fm_extras.get("image_source") or "").strip().strip('"').strip("'")
    missing_raw = (fm_extras.get("image_missing") or "").strip().lower()
    missing = missing_raw in ("true", "yes", "1")

    # Mutual exclusion: image: and image_missing: true cannot coexist
    if image_val and missing:
        issues.append({
            "severity": "critical",
            "kind": "image_state_conflict",
            "msg": "Has both image: and image_missing: true — these are mutually exclusive",
            "fix": {},
        })

    # Path shape + existence
    if image_val:
        normalized = image_val.strip().strip('"').strip("'")
        if not IMAGE_PATH_RE.match(normalized):
            issues.append({
                "severity": "high",
                "kind": "image_path_malformed",
                "msg": f"image: value should match 'attachments/<filename>.<ext>' (got: {normalized!r})",
                "fix": {},
            })
        else:
            target = vault_root / Path(normalized)
            if not target.exists():
                issues.append({
                    "severity": "high",
                    "kind": "image_file_missing",
                    "msg": f"image: points to {normalized} but file does not exist in attachments/",
                    "fix": {},
                })

    # image_source: vocabulary
    if src_val and src_val not in VALID_IMAGE_SOURCES:
        issues.append({
            "severity": "medium",
            "kind": "image_source_invalid",
            "msg": f"image_source: {src_val!r} not in {sorted(VALID_IMAGE_SOURCES)}",
            "fix": {},
        })

    # When image_missing: true, image_source: must be 'none' or absent
    if missing and src_val and src_val != "none":
        issues.append({
            "severity": "medium",
            "kind": "image_source_inconsistent_with_missing",
            "msg": f"image_missing: true but image_source: {src_val!r} (expected 'none' or absent)",
            "fix": {},
        })

    return issues


def audit_file(file_path: Path, vault_root: Path) -> FileAudit:
    text = file_path.read_text(encoding="utf-8", errors="replace")
    fm, body = parse_frontmatter(text)
    title = fm.get("title") or file_path.stem
    folder = file_path.parent.name if file_path.parent != vault_root else "(root)"

    title_lower = title.lower()
    body_lower = body.lower()

    audit = FileAudit(
        path=str(file_path.relative_to(vault_root)).replace("\\", "/"),
        title=title,
        folder=folder,
        current_tags=set(fm["tags"]),
    )

    detected_cuisines = detect_cuisines(title_lower, body_lower)
    detected_proteins = detect_proteins(title_lower, body_lower)
    is_veg = is_truly_vegetarian(detected_proteins)
    detected_methods = detect_methods(title_lower, body_lower, folder)
    detected_diets = detect_diets(title_lower, body_lower)
    detected_types = detect_types(title_lower, body_lower, folder)

    proposed = set()
    for c in detected_cuisines:
        proposed.add(f"cuisine/{c}")
    for p in detected_proteins:
        proposed.add(f"protein/{p}")
    if is_veg and not detected_proteins:
        proposed.add("protein/vegetarian")
    for m in detected_methods:
        proposed.add(f"method/{m}")
    for d in detected_diets:
        proposed.add(f"diet/{d}")
    for t in detected_types:
        proposed.add(f"type/{t}")

    audit.proposed_tags = proposed
    audit.debug = {
        "cuisine_evidence": detected_cuisines,
        "protein_evidence": detected_proteins,
        "is_vegetarian": is_veg,
    }

    current = audit.current_tags
    cur_cuisines = {t.split("/", 1)[1] for t in current if t.startswith("cuisine/")}
    cur_proteins = {t.split("/", 1)[1] for t in current if t.startswith("protein/")}
    cur_methods = {t.split("/", 1)[1] for t in current if t.startswith("method/")}
    cur_diets = {t.split("/", 1)[1] for t in current if t.startswith("diet/")}
    cur_types = {t.split("/", 1)[1] for t in current if t.startswith("type/")}

    if "vegetarian" in cur_proteins and not is_veg:
        meats = set(detected_proteins) & {"chicken", "beef", "pork", "shrimp",
                                          "fish", "seafood", "lamb", "duck", "turkey"}
        audit.issues.append({
            "severity": "critical",
            "kind": "vegetarian_with_meat",
            "msg": f"Tagged protein/vegetarian but contains meat/seafood: {sorted(meats)}",
            "fix": {"remove": ["protein/vegetarian"]},
        })

    for m in cur_methods:
        if m not in VALID_METHODS:
            audit.issues.append({
                "severity": "critical",
                "kind": "invalid_method",
                "msg": f"method/{m} is not a recognized cooking method",
                "fix": {"remove": [f"method/{m}"]},
            })

    for c in cur_cuisines:
        if c not in VALID_CUISINES:
            audit.issues.append({
                "severity": "low",
                "kind": "unknown_cuisine",
                "msg": f"cuisine/{c} is not in the known cuisine list — review",
            })

    italian_weak_signals = [
        "italian seasoning", "italian herb", "italian-style", "italian style",
        "parmesan", "parmigiano",
    ]
    for c in cur_cuisines & VALID_CUISINES:
        if c not in detected_cuisines:
            if c == "italian":
                has_weak_italian = any(sig in body_lower or sig in title_lower
                                       for sig in italian_weak_signals)
                if has_weak_italian:
                    audit.issues.append({
                        "severity": "low",
                        "kind": "borderline_cuisine",
                        "msg": "cuisine/italian only weakly supported — Italian flavor profile (parmesan/herbs) but not Italian cuisine. Review.",
                    })
                    continue
            audit.issues.append({
                "severity": "high",
                "kind": "unsupported_cuisine",
                "msg": f"cuisine/{c} has no supporting content evidence",
                "fix": {"remove": [f"cuisine/{c}"]},
            })

    for p in cur_proteins:
        if p == "vegetarian":
            continue
        if p not in detected_proteins:
            audit.issues.append({
                "severity": "high",
                "kind": "unsupported_protein",
                "msg": f"protein/{p} has no supporting content evidence",
                "fix": {"remove": [f"protein/{p}"]},
            })

    for p in detected_proteins:
        if p not in cur_proteins:
            in_title = detected_proteins[p].get("in_title", False)
            audit.issues.append({
                "severity": "medium" if in_title else "low",
                "kind": "missing_protein",
                "msg": f"Should add protein/{p} ({'in title' if in_title else 'in body'})",
                "fix": {"add": [f"protein/{p}"]},
            })

    for c, ev in detected_cuisines.items():
        if c not in cur_cuisines:
            sev = "medium" if ev["title_score"] >= TITLE_SCORE_FLOOR else "low"
            audit.issues.append({
                "severity": sev,
                "kind": "missing_cuisine",
                "msg": f"Should add cuisine/{c} (evidence: {ev['matched'][:3]})",
                "fix": {"add": [f"cuisine/{c}"]},
            })

    for d in cur_diets:
        if d in VALID_DIETS and d not in detected_diets and d != "sweet":
            audit.issues.append({
                "severity": "high",
                "kind": "unsupported_diet",
                "msg": f"diet/{d} has no supporting content evidence",
                "fix": {"remove": [f"diet/{d}"]},
            })

    for t in cur_types:
        if t in VALID_TYPES and t != "main-dish" and t not in detected_types:
            audit.issues.append({
                "severity": "medium",
                "kind": "unsupported_type",
                "msg": f"type/{t} has no supporting content evidence",
                "fix": {"remove": [f"type/{t}"]},
            })

    # Image-related frontmatter validation (added by add-recipe skill).
    audit.issues.extend(audit_image_fields(fm.get("extras", {}), vault_root))

    # Reel-source frontmatter validation (added by add-recipe skill's reel-workflow.md).
    audit.issues.extend(audit_reel_fields(fm.get("extras", {})))

    # LOW: missing method — only flag the folder-implied method.
    # Don't suggest secondary methods just because a tool is mentioned in passing
    # (e.g., a wing recipe in Air Fryer that references a 'skillet' for sauce).
    folder_implied_method = FOLDER_METHOD.get(folder)
    if folder_implied_method and folder_implied_method not in cur_methods:
        audit.issues.append({
            "severity": "low",
            "kind": "missing_method",
            "msg": f"Should add method/{folder_implied_method} (folder-implied)",
            "fix": {"add": [f"method/{folder_implied_method}"]},
        })
    # Also flag a method named in the title (e.g., 'Slow Cooker Thai Peanut Chicken')
    for m in detected_methods:
        if m == folder_implied_method:
            continue
        if m in cur_methods:
            continue
        # Only if the method's keyword is in the title — body matches are noise
        method_rule = METHOD_RULES.get(m, {})
        method_keywords = method_rule.get("keywords", [])
        if any(kw in title_lower for kw in method_keywords):
            audit.issues.append({
                "severity": "low",
                "kind": "missing_method",
                "msg": f"Should add method/{m} (in title)",
                "fix": {"add": [f"method/{m}"]},
            })

    return audit


# ============================================================================
# REPORT WRITER
# ============================================================================

SEVERITY_RANK = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def render_report(audits):
    total = len(audits)
    files_with_issues = [a for a in audits if a.issues]

    severity_counts = Counter()
    issue_kind_counts = Counter()
    for a in files_with_issues:
        for iss in a.issues:
            severity_counts[iss["severity"]] += 1
            issue_kind_counts[iss["kind"]] += 1

    lines = []
    lines.append("# Recipe Vault Tag Audit Report")
    lines.append("")
    lines.append(f"**Audited:** {total} files")
    lines.append(f"**Files with issues:** {len(files_with_issues)} "
                 f"({len(files_with_issues) * 100 // max(total, 1)}%)")
    lines.append(f"**Total issues:** {sum(severity_counts.values())}")
    lines.append("")
    lines.append("## Severity breakdown")
    lines.append("")
    for sev in ("critical", "high", "medium", "low"):
        if severity_counts[sev]:
            lines.append(f"- **{sev}:** {severity_counts[sev]}")
    lines.append("")
    lines.append("## Issue kinds")
    lines.append("")
    for kind, count in issue_kind_counts.most_common():
        lines.append(f"- `{kind}`: {count}")
    lines.append("")
    lines.append("---")
    lines.append("")
    lines.append("## How to read this report")
    lines.append("")
    lines.append("Each file has a wikilink so you can click into it. ")
    lines.append("Issues are sorted critical → low. The **fix plan** at the bottom of each ")
    lines.append("file shows the exact tag changes proposed.")
    lines.append("")
    lines.append("- **critical** — definitely wrong (vegetarian on meat, invalid method)")
    lines.append("- **high** — tag has zero supporting evidence in the recipe")
    lines.append("- **medium** — likely missing tag, or type tag without evidence")
    lines.append("- **low** — minor / borderline / folder-implied additions")
    lines.append("")
    lines.append("---")
    lines.append("")

    by_folder = {}
    for a in files_with_issues:
        by_folder.setdefault(a.folder, []).append(a)

    for folder in sorted(by_folder):
        lines.append(f"## {folder}")
        lines.append("")
        def max_sev(audit):
            return min(SEVERITY_RANK[iss["severity"]] for iss in audit.issues)
        for audit in sorted(by_folder[folder], key=max_sev):
            wikilink = f"[[{audit.title}]]"
            lines.append(f"### {wikilink}")
            lines.append(f"`{audit.path}`")
            lines.append("")
            sorted_issues = sorted(audit.issues,
                                   key=lambda i: SEVERITY_RANK[i["severity"]])
            for iss in sorted_issues:
                badge = {"critical": "🔴", "high": "🟠",
                         "medium": "🟡", "low": "🔵"}[iss["severity"]]
                lines.append(f"- {badge} **{iss['severity']}** — {iss['msg']}")
            lines.append("")
            adds = sorted({tag for iss in audit.issues
                          for tag in iss.get("fix", {}).get("add", [])})
            removes = sorted({tag for iss in audit.issues
                             for tag in iss.get("fix", {}).get("remove", [])})
            if adds or removes:
                lines.append("**Proposed changes:**")
                lines.append("")
                if removes:
                    lines.append(f"- ❌ Remove: `{'`, `'.join(removes)}`")
                if adds:
                    lines.append(f"- ✅ Add: `{'`, `'.join(adds)}`")
                lines.append("")
            lines.append(f"**Current tags:** `{'`, `'.join(sorted(audit.current_tags)) or '(none)'}`")
            lines.append("")
            lines.append("---")
            lines.append("")

    clean = [a for a in audits if not a.issues]
    if clean:
        lines.append(f"## Clean files ({len(clean)})")
        lines.append("")
        lines.append("These files passed all checks:")
        lines.append("")
        for a in sorted(clean, key=lambda x: x.path):
            lines.append(f"- [[{a.title}]] (`{a.path}`)")
        lines.append("")

    return "\n".join(lines)


def render_fix_plan(audits):
    out = {"version": 1, "files": []}
    for a in audits:
        if not a.issues:
            continue
        adds = sorted({tag for iss in a.issues
                      for tag in iss.get("fix", {}).get("add", [])})
        removes = sorted({tag for iss in a.issues
                         for tag in iss.get("fix", {}).get("remove", [])})
        max_severity = min(
            (SEVERITY_RANK[iss["severity"]] for iss in a.issues),
            default=99
        )
        rev = {v: k for k, v in SEVERITY_RANK.items()}
        out["files"].append({
            "path": a.path,
            "title": a.title,
            "folder": a.folder,
            "max_severity": rev.get(max_severity, "unknown"),
            "current_tags": sorted(a.current_tags),
            "remove_tags": removes,
            "add_tags": adds,
            "issues": a.issues,
        })
    return out


# ============================================================================
# CLI
# ============================================================================

SKIP_FILES = {
    "README.md", "Recipe Template.md", "HOW TO ADD NEW RECIPES.md",
    "By Cuisine.md", "🏠 Recipe Home.md", "add-recipe-SKILL.md",
    "_AUDIT_REPORT.md", "_FIX_LOG.md", "_audit_README.md",
    "_debug_count.py",
}

# Skip these directories entirely — backups, plugin folders, etc.
SKIP_DIRS = {
    "_AUDIT_BACKUPS",
    ".obsidian",
    "attachments",
}


def main():
    if len(sys.argv) < 2:
        print("Usage: python _audit_recipes.py /path/to/Recipes-v2 [output_dir]")
        print("       python _audit_recipes.py .   (run from inside the vault)")
        sys.exit(1)

    vault = Path(sys.argv[1]).resolve()
    out_dir = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else vault

    if not vault.exists():
        print(f"Vault not found: {vault}")
        sys.exit(1)

    audits = []
    for md_path in sorted(vault.rglob("*.md")):
        if md_path.name in SKIP_FILES:
            continue
        # Skip files inside any skip-dir (e.g., backups, .obsidian)
        if any(part in SKIP_DIRS for part in md_path.parts):
            continue
        if "Ink.svg" in md_path.name:
            continue
        try:
            audit = audit_file(md_path, vault)
            audits.append(audit)
        except Exception as e:
            print(f"  ERROR auditing {md_path}: {e}", file=sys.stderr)

    print(f"Audited {len(audits)} files.")

    report_path = out_dir / "_AUDIT_REPORT.md"
    fix_plan_path = out_dir / "_AUDIT_FIXES.json"
    report_path.write_text(render_report(audits), encoding="utf-8")
    fix_plan_path.write_text(
        json.dumps(render_fix_plan(audits), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(f"Report:   {report_path}")
    print(f"Fix plan: {fix_plan_path}")


if __name__ == "__main__":
    main()
