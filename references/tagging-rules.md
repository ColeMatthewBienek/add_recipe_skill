# Tagging Rules

This file contains the tag-detection rules for the `add-recipe` skill. Read this whenever you're about to write a recipe to the vault — every recipe gets tagged using these rules, regardless of whether the source was a web URL or a video.

## Why tags matter (and why over-tagging is the bigger risk)

Tags drive every search, filter, and dynamic query in the Obsidian vault. A wrong tag is worse than a missing tag because the user can add a missing tag manually when they look at the recipe, but they won't notice an extra one until they're filtering by `cuisine/italian` and find an unrelated dish polluting the results. **When in doubt, leave the tag off.** The user has 191+ recipes and no patience for cleanup.

There's also a periodic vault audit (`_audit_recipes.py` at the vault root) that compares every recipe's tags against these rules. If you add an unjustified tag, the next audit will flag it and the user will have to triage. Make the audit's job easy by being conservative.

## Universal tagging principles

These apply across every category below. They exist because previous versions of the skill made these mistakes and polluted the vault.

1. **Title beats body.** A keyword in the recipe title is a much stronger signal than the same keyword in the body. When in doubt, prefer title-based detection. "Pad Thai" in the title is decisive; "pad thai" mentioned once in a Notes section is not.

2. **Substring is not signal.** "italian seasoning" does not mean Italian cuisine. "fish sauce" does not mean fish protein. "french fries" does not mean French cuisine. "chicken stock" does not mean chicken protein. Always check whether the keyword refers to the actual dish or just a generic ingredient.

3. **Mutual exclusion holds for proteins.** `protein/vegetarian` and any meat or seafood protein tag cannot co-occur. If you tag any of `chicken/beef/pork/shrimp/fish/seafood/lamb/duck/turkey`, do not also tag `vegetarian`.

4. **Folder authoritatively implies method.** If the recipe is going into the `Air Fryer` folder, the method tag is `method/air-fryer`. Don't add other method tags unless the title explicitly names them (e.g., "Slow Cooker Pulled Pork" placed in the Instant Pot folder warrants both `method/instant-pot` and `method/slow-cooker`).

5. **One mention isn't enough for a flavor profile.** `diet/spicy` requires actual heat (chili, sriracha, etc.) — not just "chili powder" used as a mild seasoning. `diet/garlic` requires garlic to be prominent (in the title, or featured as a primary ingredient with multiple cloves), not one clove buried in a marinade.

6. **Avoid weak cuisine signals.** "Parmesan" alone does not make a dish Italian. "Tortilla" alone does not make it Mexican. "Greek yogurt" does not make it Mediterranean. Require at least one strong signal — a named dish, a distinctive technique, or an unmistakable ingredient combination — before tagging a cuisine.

## Cuisine tags (`cuisine/`)

Apply ONLY if at least one strong signal is present in the title or body. Strong signals are bolded.

| Cuisine | Strong signals (any one suffices) | Weak signals to avoid |
|---|---|---|
| `american` | **BBQ, buffalo sauce, cornbread, mac and cheese, copycat (Red Lobster, KFC, etc.), philly cheesesteak, sloppy joe, meatloaf, smashburger** | none |
| `chinese` | **chinese, cantonese, taiwanese, szechuan/sichuan, char siu, lo mein, chow mein, kung pao, sweet and sour, general tso, orange chicken, sesame chicken, hong kong, hot and sour, lu rou, popcorn chicken, panda express, beijing beef, san choy bow, shaoxing wine, five spice** | "oyster sauce" alone is too weak (used across many Asian cuisines) |
| `japanese` | **japanese, teriyaki, udon, ramen, tonkatsu, miso, dashi, katsu, sushi, kakuni, matcha** | "yaki" alone — only counts when prefixed (yaki udon, yakisoba) |
| `thai` | **thai, pad thai, pad see ew, pad kra pao, pad kee mao, drunken noodles, som tum, papaya salad, thai basil, holy basil, thai peanut, thai green/yellow/red curry, galangal, kaffir lime** | none |
| `indian` | **indian, tikka, masala, vindaloo, naan, tandoori, biryani, paneer, korma, saag, roti, garam masala** | "ghee" alone is weak (used outside Indian cuisine) |
| `korean` | **korean, bulgogi, kimchi, gochujang, galbi, kbbq/k-bbq, korean bbq, tteok** | none |
| `vietnamese` | **vietnamese, pho, banh mi, bun cha, nuoc cham, bo luc lac, shaking beef** | none |
| `filipino` | **filipino, chicken adobo / adobo chicken, inasal, lumpia, pancit, sinigang, calamansi, annatto** | none |
| `mexican` | **mexican, taco, enchilada, carnitas, guacamole, burrito, fajita, pozole, chimichanga** | "tortilla" alone is weak (used widely outside Mexican cuisine) |
| `italian` | **pasta, marinara, pesto, tuscan, spaghetti, lasagna, risotto, gnocchi, bolognese, carbonara, alfredo, penne, fettuccine, cacio e pepe, tortellini, italian sausage, ciabatta, parmigiano (parmesan reggiano)** | "italian seasoning", "italian herbs", "parmesan" alone, "italian-style" — these are flavor-profile cues, NOT cuisine signals. Don't tag italian for these. |
| `cajun` | **cajun, gumbo, jambalaya, creole, etouffee, andouille, new orleans** | none |
| `mediterranean` | **mediterranean, greek, falafel, tzatziki, shawarma, hummus, tabbouleh, souvlaki** | "greek yogurt" — globally available ingredient, NOT a Mediterranean signal |
| `french` | **french onion soup, croissant, souffle, ratatouille, coq au vin, beef bourguignon / boeuf bourguignon, crepe, quiche, bechamel, hollandaise, beignet, pommes frites, dauphinois, crème fraîche** | "french fries", "french bread", "french-style" — these are NOT French cuisine signals. Tagging cuisine/french for "french fries" is a known historical bug from earlier versions of this skill. |
| `spanish` | **paella, spanish, tapas, romesco, sangria, chorizo** | "saffron" alone is weak |
| `jamaican` | **jamaican, jerk chicken/pork/seasoning/paste, ackee** | none |
| `fusion` | **crunchwrap, korean taco, kbbq taco, bulgogi fries, kimchi fries** | only tag explicit fusion dishes |
| `british` | **british, fish and chips, shepherd's pie** | none |
| `singaporean` | **singapore noodles, singaporean** | none |
| `moroccan` | **moroccan, tagine, harissa** | none |
| `german` | **german, schnitzel, spaetzle, sauerbraten** | none |
| `hawaiian` | **hawaiian, spam musubi, kalua pork, poke bowl** | none |

## Protein tags (`protein/`)

A protein tag means the recipe contains that protein as a primary ingredient.

### Anti-signals — do NOT tag the protein when these appear

| Tag | Anti-signals |
|---|---|
| `chicken` | "chicken stock", "chicken broth", "chicken bouillon", "chicken-flavored", "chicken fat", "with chicken" / "or chicken" (serving pairings), "roast chicken" referenced as serving suggestion |
| `beef` | "beef stock", "beef broth", "beef bouillon" |
| `pork` | "with pork" / "or pork" / "great with pork" (serving pairings) |
| `fish` | "fish sauce", "fish stock", "fish broth", "fish ball", "fishy" |
| `seafood` | "oyster sauce" never implies seafood as protein |
| `turkey` | pairing-list mentions like "great with chili, chicken, turkey, pork" |

### `protein/vegetarian` — strict mutual exclusion

Tag this ONLY if the recipe contains zero meat or seafood. NEVER co-occurs with chicken, beef, pork, shrimp, fish, seafood, lamb, duck, or turkey. The vegetarian tag is for genuinely meatless dishes.

### Tagging strategy

1. Look at the title first. Bare protein words in the title (e.g., "Coconut Fish Curry", "Bang Bang Shrimp") are strong signals.
2. Look at the ingredients list. The protein should be in the actual ingredients, not in serving suggestions or descriptive prose.
3. If a recipe genuinely has multiple proteins (e.g., paella with chicken + chorizo + shrimp), tag all of them.

### Available proteins

`chicken`, `beef`, `pork`, `shrimp`, `fish`, `seafood`, `tofu`, `lamb`, `duck`, `turkey`, `vegetarian`

## Diet tags (`diet/`)

| Tag | When to apply | When NOT to apply |
|---|---|---|
| `spicy` | Recipe contains chili, jalapeño, sriracha, gochujang, cayenne, habanero, serrano, red pepper flakes, thai chili, chili crisp/oil, scotch bonnet, ghost pepper, buffalo sauce, fresno | Just "chili powder" used as mild seasoning. "non-spicy" anywhere in body. |
| `creamy` | Heavy cream, cream cheese, coconut cream, evaporated milk, half and half, alfredo, crème fraîche, whipping cream | Plain milk alone, "creamy texture" descriptions, mozzarella |
| `citrus` | Lemon, lime, yuzu, orange zest/peel, key lime, calamansi as actual ingredients | "lemon pepper seasoning" is borderline — tag only if citrus is featured |
| `garlic` | Garlic in title, OR a featured ingredient (e.g., "garlic butter", "minced garlic" with 3+ cloves, "garlic-forward" dish) | One clove in a marinade among many ingredients. Garlic in serving suggestion. |

## Method tags (`method/`)

The folder placement of the recipe authoritatively implies its method tag. Apply that tag, plus any methods explicitly named in the title.

| Folder | Implied method tag |
|---|---|
| `Air Fryer` | `air-fryer` |
| `Instant Pot` | `instant-pot` |
| `Wok` | `wok` (also add `stir-fry`) |
| `Cast Iron Pan` | `cast-iron` |
| `Rice Cooker` | `rice-cooker` |
| `Vitamix` / `Sodamaker` | `blender` |
| `Fermented` | `fermented` |
| `Fried foods` | `fried` |
| `Baked Food` | `baked` |
| `Stovetop` | `stovetop` |
| `Deserts` | (no method tag — these are dessert-by-type) |
| `Spices and Sauces` | (no method tag) |
| `Noodles` | (no method tag) |

### Don't add secondary methods just because a tool is mentioned in passing

A wing recipe in the Air Fryer that uses a skillet to make the sauce should NOT get `method/stovetop` added — the primary method is air fryer. The secondary tool is incidental.

### Multi-method exceptions (when a second method tag IS warranted)

- "Slow Cooker [X]" recipe placed in the Instant Pot folder → add `method/slow-cooker` alongside `method/instant-pot`
- Recipes where the title explicitly names a second method
- Recipes that describe both a stovetop sear AND oven finish (e.g., "Sear and Bake Steak") → both `method/stovetop` and `method/baked`

## Type tags (`type/`)

Type tags describe what the dish IS structurally. Detect from the title, not from buried body mentions.

| Tag | Apply when title mentions |
|---|---|
| `main-dish` | (default for entrées; doesn't need explicit keyword) |
| `soup` | soup, chowder, bisque, broth-based |
| `curry` | curry |
| `noodles` | noodle, udon, ramen, spaghetti, fettuccine, lo mein, pad thai, pad see ew, linguine, vermicelli |
| `rice` | fried rice, biryani, paella, lu rou fan, rice bowl |
| `appetizer` | appetizer, fritter, wings, fries, snack |
| `dessert` | dessert, cookie, cake, donut, doughnut, cobbler, pie (NOT shepherd's/pot pie), tart, brownie, sorbet, ice cream, pastry, danish, puff pastry, muffin |
| `sauce` | sauce, paste, dipping sauce, condiment, dressing, curry paste, spice blend |
| `salad` | salad |
| `wrap` | wrap |
| `sandwich` | sandwich, grinder, panini, burger |
| `bread` | naan, roti, biscuit, garlic bread, cornbread, ciabatta |
| `pizza` | pizza |
| `beverage` | smoothie, lemonade, soda |
| `side-dish` | side dish, accompaniment |

### Mutual exclusion rules for type tags

- Don't tag both `noodles` and `soup` for a soup with noodles in it (ramen, pho) — these are noodle dishes that happen to be soups. Pick `noodles` and let the cuisine tag (cuisine/japanese for ramen, cuisine/vietnamese for pho) carry the soup-shape implication.
- Don't tag both `curry` and `soup` for a curry — the curry tag is specific enough.
- Don't tag `main-dish` AND `appetizer` simultaneously — pick one based on portion size and intent.

## Prep tags (`prep/`)

Prep tags describe HOW a recipe fits into the user's cooking practice, independent of cuisine/protein/method. They are typically opt-in via manual shorthand on the `/add-recipe` command (see `references/tag-vocabulary.md`), but auto-detection should still apply them when the evidence is strong enough.

### `prep/meal-prep`

Apply when the recipe meets **3 or more** of these criteria:

1. Source/title explicitly labels it as meal-prep, make-ahead, batch-cook, or freezer-friendly
2. Yields 4 or more servings
3. Source states (or recipe structure implies) it refrigerates well for 3+ days
4. Reheats well — i.e., not texture-dependent on being made-to-order (don't tag a crispy fried dish that goes soggy)
5. Batch-cookable — single-pan / single-pot / sheet-pan dishes where doubling is trivial

**Keyword signals** (in title, description, or notes — at least one strong signal in title or two in body):

- "meal prep" / "meal-prep" / "mealprep"
- "make ahead" / "make-ahead"
- "batch cook" / "batch-cook" / "batch cooking"
- "freezer-friendly" / "freezer friendly" / "freezes well"
- "stores well" / "keeps in the fridge"
- "weekly prep" / "Sunday prep"
- "leftovers" (when discussed as a feature, not a warning)

**Anti-signals — do NOT tag `prep/meal-prep` when:**

- Recipe yields 1–2 servings with no scale-up note
- Texture is the whole point and won't survive reheating (crispy fried foods, fresh salads with dressing pre-applied, soufflés, anything served immediately)
- Recipe is explicitly a "quick weeknight" 15-minute dish with no batch framing

### Manual override

When the user passes `meal-prep` as a shorthand token on the command line (e.g., `/add-recipe meal-prep https://...`), apply `prep/meal-prep` regardless of auto-detection. Manual tags are the user's deliberate signal — don't second-guess them. The auto-detected tags are merged with manual tags (deduped).

## Self-check before saving

Before writing the file, verify:

1. ✓ If `protein/vegetarian` is tagged, no other protein is tagged.
2. ✓ Every cuisine tag has at least one strong signal in title or body.
3. ✓ Every protein tag corresponds to an actual ingredient, not a stock/sauce/pairing mention.
4. ✓ The method tag matches the folder placement (with documented exceptions only).
5. ✓ No false-friend cuisine traps: `french` is NOT triggered by "french fries"; `italian` is NOT triggered by "italian seasoning" alone; `mediterranean` is NOT triggered by "greek yogurt".
6. ✓ Diet tags reflect the actual flavor profile, not casual mentions ("chili powder" alone ≠ spicy).
7. ✓ Type tags reflect what the dish IS, not what it contains (a recipe with pasta in it isn't necessarily `type/noodles` if the dish is, say, a casserole).
8. ✓ `prep/meal-prep` only applied when 3+ criteria are met (or the user manually requested it via shorthand). Not applied to single-serving or texture-dependent dishes.

If any check fails, fix the tags before writing. The user-facing confirmation (Step 5 in SKILL.md) should mention any borderline calls so the user can override during the same conversation if needed.
