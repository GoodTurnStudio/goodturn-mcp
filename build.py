#!/usr/bin/env python3
"""Build products.js for the Good Turn Studio MCP layer from each connector's live OpenAPI spec.

Run: python3 build.py            (fetches specs, writes products.js)
     python3 build.py --offline  (uses specs/*.json already downloaded)
"""
import json, re, sys, urllib.request, os

HERE = os.path.dirname(os.path.abspath(__file__))

# slug, name, spec url, privacy, terms, support email, group
PRODUCTS = [
    ("mizan", "Mizan", "https://askmizan.com/openapi.json", "https://askmizan.com/privacy", "https://askmizan.com/terms", "hello@askmizan.com"),
    ("halalornot", "Halal or Not", "https://halalornot.pages.dev/api/v1/openapi.json", "https://halalornot.pages.dev/privacy", "https://halalornot.pages.dev/terms", "hello@askmizan.com"),
    ("faredeals", "Fare Deals", "https://faredeals.pages.dev/openapi.json", None, None, None),
    ("cheapestprice", "Cheapest Price", "https://cheapestprice.pages.dev/openapi.json", None, None, None),
    ("spinmyday", "Spin My Day", "https://spinmyday.pages.dev/openapi.json", None, None, None),
    ("cancelmysub", "Cancel My Sub", "https://cancelmysub.pages.dev/openapi.json", None, None, None),
    ("lowermybill", "Lower My Bill", "https://lowermybill.pages.dev/openapi.json", None, None, None),
    ("pricedropback", "Price Drop Back", "https://pricedropback.pages.dev/openapi.json", None, None, None),
    ("findmymoney", "Find My Money", "https://findmymoney.pages.dev/openapi.json", None, None, None),
    ("supplementcheck", "Supplement Check", "https://supplementcheck.pages.dev/openapi.json", None, None, None),
    ("platepal", "Plate Pal", "https://platepal.pages.dev/openapi.json", None, None, None),
    ("planmyworkout", "Plan My Workout", "https://planmyworkout.pages.dev/openapi.json", None, None, None),
    ("medbillcheck", "Med Bill Check", "https://medbillcheck.pages.dev/openapi.json", None, None, None),
    ("appealmyclaim", "Appeal My Claim", "https://appealmyclaim.pages.dev/openapi.json", None, None, None),
    ("jobspotter", "Job Spotter", "https://jobspotter.pages.dev/openapi.json", None, None, None),
    ("syncmycycle", "Sync My Cycle", "https://syncmycycle.pages.dev/openapi.json", None, None, None),
    ("wardrobeconnect", "Wardrobe Connect", "https://wardrobeconnect.pages.dev/openapi.json", None, None, None),
    ("formguide", "Form Guide", "https://formguide.pages.dev/openapi.json", None, None, None),
    ("bookslikethis", "Books Like This", "https://bookslikethis.pages.dev/openapi.json", None, None, None),
    ("fairfare", "Fair Fare", "https://fairfare.pages.dev/openapi.json", None, None, None),
    ("artspotter", "Art Spotter - Eye of the Beholder", "https://artspotter.pages.dev/openapi.json", None, None, None),
    ("talmud", "Talmud Scroller", "https://scripturescroller.pages.dev/talmud/openapi.json", "https://scripturescroller.pages.dev/privacy", "https://scripturescroller.pages.dev/terms", "scriptureappshelp@outlook.com"),
    ("gurbani", "Scroll the Gurbani", "https://scripturescroller.pages.dev/gurbani/openapi.json", "https://scripturescroller.pages.dev/privacy", "https://scripturescroller.pages.dev/terms", "scriptureappshelp@outlook.com"),
    ("gita", "Gita Scroller", "https://scripturescroller.pages.dev/gita/openapi.json", "https://scripturescroller.pages.dev/privacy", "https://scripturescroller.pages.dev/terms", "scriptureappshelp@outlook.com"),
    ("lore", "Scroll the Lore", "https://scripturescroller.pages.dev/lore/openapi.json", "https://scripturescroller.pages.dev/privacy", "https://scripturescroller.pages.dev/terms", "scriptureappshelp@outlook.com"),
    ("stoics", "Stoic Scroller", "https://scripturescroller.pages.dev/stoics/openapi.json", "https://scripturescroller.pages.dev/privacy", "https://scripturescroller.pages.dev/terms", "scriptureappshelp@outlook.com"),
    ("bible", "Bible Swipe", "https://scripturescroller.pages.dev/bible/openapi.json", "https://scripturescroller.pages.dev/privacy", "https://scripturescroller.pages.dev/terms", "scriptureappshelp@outlook.com"),
]

SKIP_OPS = {"health", "listEndpoints"}
# getJob only works in the same worker instance as the search that listed the job; search results already carry the details.
SKIP_TOOLS = set()  # (slug, operationId) pairs to leave out

# Hand-written titles where the spec's summary is too long to shorten cleanly.
TITLES = {
    ("mizan", "calculateZakat"): "Zakat owed on cash, gold, silver, shares and business stock",
    ("halalornot", "getPrayerTimes"): "Today's prayer times for a place, with Ramadan suhoor and iftar",
    ("supplementcheck", "getSupplement"): "A supplement's label, dose check and halal status",
    ("supplementcheck", "getNutrient"): "What a vitamin, mineral or supplement does and how much adults need",
    ("supplementcheck", "checkStack"): "Add up everything someone takes and check the daily totals",
}


# Tools that need one of two inputs, so the schema can't mark either required: one line saying what to send,
# put after the description's first sentence (9 Nov 2026: most calls to these were arriving with nothing).
NEEDS = {
    ("bookslikethis", "findSimilarBooks"): "Needs title (a book the user liked) or subject (a genre or theme).",
    ("halalornot", "getPrayerTimes"): "Needs city, or lat and lon together.",
    ("lowermybill", "getBillScript"): "Needs bill, provider or both; for a company not in the provider list, bill brings back the general script.",
    ("lowermybill", "getCallReminder"): "Needs deal_ends plus bill, provider or both.",
    ("medbillcheck", "checkPrice"): "Needs code (from the bill) or q (the service in plain words); state and charged turn it into a comparison.",
    ("supplementcheck", "getSupplement"): "Needs q (brand and product name) or barcode.",
    ("supplementcheck", "checkDose"): "Needs nutrient and amount (unit optional), or the whole question in q, for example 5000 IU vitamin D.",
}

# Plain descriptions for inputs the product specs leave undescribed (tool-quality scores and the Docker catalog check every input).
PARAM_DESC = {
    ("halalornot", "q"): "A product, brand or barcode to look up, for example Haribo Starmix or 5000159484695.",
    ("halalornot", "name"): "The ingredient or E-number, for example E471, carmine, gelatin or alcohol denat.",
    ("halalornot", "context"): "Whether the ingredient is in food or a cosmetic. Defaults to food.",
    ("halalornot", "ticker"): "A US stock ticker, for example AAPL or TSLA.",
    ("halalornot", "lat"): "Latitude of the place, in decimal degrees. Use with lon instead of city.",
    ("halalornot", "lon"): "Longitude of the place, in decimal degrees. Use with lat instead of city.",
    ("halalornot", "date"): "The day, YYYY-MM-DD. Defaults to today.",
    ("halalornot", "method"): "Calculation method: isna (North America), mwl (Muslim World League), umm_al_qura, egypt, karachi or moonsighting.",
    ("halalornot", "category"): "Only topics in this area: money, crypto, medicine, food or life.",
    ("halalornot", "city"): "City name, for example London or Chicago, IL.",
    ("faredeals", "one_way"): "True for one-way fares only.",
    ("faredeals", "nonstop"): "True for direct flights only.",
    ("faredeals", "limit"): "How many deals to return, 1 to 20.",
    ("faredeals", "q"): "A city or airport name or code, for example Lisbon or LIS.",
    ("spinmyday", "city"): "The city to plan the day in, for example Manchester or Austin, TX. Leave out with lat and lon for a random city.",
    ("spinmyday", "lat"): "Latitude, in decimal degrees, instead of city.",
    ("spinmyday", "lon"): "Longitude, in decimal degrees, instead of city.",
    ("spinmyday", "vibe"): "The feel of the day: chill, adventure, date, family, culture or foodie.",
    ("spinmyday", "budget"): "any, or free for free things only.",
    ("supplementcheck", "nutrient"): "The vitamin, mineral or supplement, for example vitamin D, magnesium or melatonin.",
    ("supplementcheck", "amount"): "The amount taken per day, in the unit given.",
    ("platepal", "goal"): "high protein, low carb, budget, quick or high fibre.",
    ("platepal", "diet"): "vegetarian, vegan, pescatarian or halal.",
    ("platepal", "meal"): "breakfast, lunch, dinner or snack.",
    ("planmyworkout", "name"): "The exercise, for example Romanian deadlift or push-up.",
    ("wardrobeconnect", "size"): "Clothing or shoe size to match, for example M, 10 or UK 8.",
    ("wardrobeconnect", "max_price"): "Highest price, in the local currency.",
    ("wardrobeconnect", "condition"): "any, new or used.",
    ("wardrobeconnect", "country"): "Two-letter country code for the eBay site and currency, for example US or GB.",
    ("formguide", "team"): "A club name, for example Liverpool or Real Madrid.",
    ("formguide", "home"): "The home club, for example Arsenal.",
    ("bookslikethis", "author"): "The author's name, to pin down the right book or list their books.",
    ("bookslikethis", "same_author"): "True to include more books by the same author.",
    ("bookslikethis", "country"): "Two-letter country code for the shop links, for example US or GB.",
    ("talmud", "q"): "Words to search for, for example kindness or Shabbat.",
    ("gurbani", "q"): "Words or a bani's name to search for, for example Japji or humility.",
    ("gurbani", "ang"): "The Ang (page) of Sri Guru Granth Sahib, 1 to 1430.",
    ("gurbani", "id"): "A BaniDB shabad ID.",
    ("gita", "q"): "Words to search for, for example duty or fear.",
    ("gita", "chapter"): "Chapter number, 1 to 18.",
    ("lore", "q"): "Words or a name to search for, for example Loki or Persephone.",
    ("stoics", "q"): "Words to search for, for example anger or death.",
    ("bible", "q"): "Words to search for, for example forgiveness or shepherd.",
}

# Products whose POST operations become tools (Job Spotter CV tools). Others stay GET only.
POST_PRODUCTS = {"jobspotter", "faredeals"}  # 19 Dec 2026: Fare Deals watch_fare takes a JSON body


def snake(op):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", op)
    return re.sub(r"[^a-z0-9_]", "_", s.lower())


def clean(text):
    text = (text or "").replace("Meta Muse", "the assistant")
    text = re.sub(r"(?<!The )\bMuse\b", "the assistant", text)
    text = text.replace("—", ", ").replace("–", "-")
    text = re.sub(r"Read the say field aloud\.?", "The say field is a ready-made answer.", text)
    text = re.sub(r";\s*share the link rather than calling it yourself", "", text)
    text = re.sub(r";\s*always read the `note`", ", with a note", text)
    text = re.sub(r";\s*never give betting advice from it", ", not betting advice", text)
    text = re.sub(r",\s*so do not say it has not been adapted", ", so the film and TV status is unknown", text)
    text = re.sub(r"Do not use this for, and politely decline, questions about getting pregnant, fertile days, ovulation timing, contraception or pregnancy:", "Not for getting pregnant, fertile days, ovulation timing, contraception or pregnancy:", text)
    text = re.sub(r"Decline questions about conception, fertile days, contraception or pregnancy:", "Not for conception, fertile days, contraception or pregnancy:", text)
    text = re.sub(r";\s*always say the live price is on the booking page", ". The live price is on the booking page", text)
    # Drop sentences that steer the model towards shop or affiliate links (directory rules on promotion).
    keep = []
    for sent in re.split(r"(?<=[.!?])\s+", text):
        low = sent.lower()
        if re.search(r"\boffer\b", low) and re.search(r"\b(link|links|buy|shop|kit|extras|options)\b", low):
            continue
        if "kit links are suggestions" in low:
            continue
        # Drop sentences that tell the model how to behave (directory rule); keep ones about inputs and outputs.
        if re.match(r"(read|offer|present|always|never|ask for|say next|share (the|this|it|a) )\b", low):
            continue
        sent = re.sub(r":\s*read out the say line and offer[^.]*", ".", sent)
        keep.append(sent)
    text = " ".join(keep)
    return re.sub(r"\s+", " ", text).strip()


# Descriptive voice (Anthropic directory review, 29 Sept): no /v1 paths, no lines telling the assistant what to do,
# and no parameter description that starts mid-sentence.
VOICE = [
    (r"\bRemind the user to check the date on their own notice\.?", "The date on the user's own notice is the one that counts."),
    (r"Listings from ([^.]*?) must be credited to them, which `say` already does\.", r"The say line credits listings from \1 to their source."),
    (r"\bso suggest a doctor or pharmacist\b", "and a doctor or pharmacist is the right person for those"),
    (r"\s*\(send the same inputs with seed plus one\)", " (the same inputs with seed plus one)"),
    (r"\bEither pass the fields, or pass the user's words in q and the service reads", "Takes either the fields, or the user's words in q, from which the service reads"),
    (r"\bPut the whole amount and food in q, or pass grams or servings separately", "Takes the whole amount and food in q, or grams or servings separately"),
    (r"\bYou can pass the user's words in q instead", "The user's words can go in q instead"),
    (r"\bAdding a short description in q is strongly recommended: results must then match it", "A short description in q makes results match it"),
    (r"\bGive the image's direct https link", "Takes the image's direct https link"),
    (r"^Pass US or CA to add", "US or CA adds"),
    (r"\s*Pass it for users outside the US\.", ""),
    (r"\(use this for ([^)]*) requests\)", r"(covers \1 requests)"),
    (r"\s*Use 7 for \"this week\"\.", " 7 means this week."),
    (r"\bUse for general\b", "For general"),
    (r"\bUse (with|for|when)\b", lambda m: {"with": "Goes with", "for": "For requests like", "when": "For when"}[m.group(1)]),
    (r"\bUse '(\w+)' for", r"'\1' means"),
    (r"kept for existing callers\. Use (\w+)\.", r"kept for existing callers; \1 is the current name."),
    (r"\bPut the job words in what and the place in where", "Job words go in what and the place in where"),
    (r"(^|(?<=[.!?] ))Pass\b", "Takes"),
    (r"([?!])\.", r"\1"),
]


def voice(text, refs, has_enum=False, pname=None):
    for a, b in VOICE:
        text = re.sub(a, b, text)
    for ref, name in refs.items():
        text = re.sub(r"(?<![\w/])" + re.escape(ref) + r"(?![\w/])", name, text)
    if has_enum:
        text = re.sub(r"\s*(Plain|Everyday) words work too\.?", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if pname:
        text = re.sub(r"^Same values as (\w+)\.", lambda m: f"Same values as {pname} in {m.group(1)}.", text)
    if text and text[-1] not in ".!?\"')":
        text += "."
    if pname and text and text[0].islower():
        if re.match(r"(yes|no|true|false)\b", text):
            text = "Set to " + text
        else:
            text = pname.replace("_", " ").capitalize() + ": " + text
    return text


def rewrite(tools):
    refs = {}
    for t in tools:
        p = re.sub(r"^/api(?=/)", "", t["path"])
        refs[p] = t["name"]
        if not p.startswith("/v1/"):
            refs["/v1" + p] = t["name"]
        refs[t["oid"]] = t["name"]
    refs = dict(sorted(refs.items(), key=lambda kv: -len(kv[0])))
    for t in tools:
        t["description"] = voice(t["description"], refs)
        t["description"] = re.sub(r"\bThen call (\w+)$", r"Then \1 gives the steps to cancel it.", t["description"])
        for pname, schema in t["inputSchema"]["properties"].items():
            if schema.get("description"):
                schema["description"] = voice(schema["description"], refs, "enum" in schema, pname)
        t.pop("oid")


def short_title(t, limit=80):
    t = t.split(". ")[0].rstrip(". ")
    if len(t) <= limit:
        return t
    cut = t[:limit - 3]
    return cut[: cut.rfind(" ")].rstrip(",;: ") + "..."


def first_sentences(text, limit=300):
    text = clean(text)
    if len(text) <= limit:
        return text
    cut = text[:limit]
    dot = cut.rfind(". ")
    return cut[: dot + 1] if dot > 80 else cut.rstrip() + "..."


def load(slug, url, offline):
    path = os.path.join(HERE, "specs", slug + ".json")
    if not offline:
        req = urllib.request.Request(url, headers={"user-agent": "goodturn-mcp-build"})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        json.loads(data)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "wb").write(data)
    return json.load(open(path))


def build(offline):
    out = []
    for slug, name, url, privacy, terms, email in PRODUCTS:
        spec = load(slug, url, offline)
        info = spec.get("info", {})
        base = spec["servers"][0]["url"].rstrip("/")
        origin = re.match(r"https?://[^/]+", url).group(0)
        about = clean(info.get("description", ""))
        tools = []
        for path, item in spec["paths"].items():
            for method, op in item.items():
                if method not in ("get", "post"):  # post: CV and profile tools take a JSON body (2 Oct 2026)
                    continue
                if method == "post" and slug not in POST_PRODUCTS:  # other products keep their GET-only tools as before
                    continue
                oid = op.get("operationId")
                if not oid or oid in SKIP_OPS or (slug, oid) in SKIP_TOOLS:
                    continue
                xm = op.get("x-mcp") or {}  # Job Spotter 2.0: tool name, annotations and sign-in from the spec
                if xm.get("skip"):
                    continue
                desc = clean((op.get("summary", "") + ". " + op.get("description", "")).strip(". "))
                if (slug, oid) in NEEDS:
                    head, dot, rest = desc.partition(". ")
                    desc = head + ". " + NEEDS[(slug, oid)] + ((" " + rest) if rest else "")
                if len(desc) < 90:
                    desc = (desc + ". " if desc else "") + first_sentences(about, 240)
                desc = desc[:1500]
                props, required, where = {}, [], {}
                params = list(op.get("parameters", []))
                if method == "post":
                    body = (((op.get("requestBody") or {}).get("content") or {}).get("application/json") or {}).get("schema") or {}
                    for bname, bschema in (body.get("properties") or {}).items():
                        params.append({"name": bname, "in": "body", "schema": bschema, "description": bschema.get("description", ""), "required": bname in (body.get("required") or [])})
                for p in params:
                    pname = p["name"]
                    schema = dict(p.get("schema", {"type": "string"}))
                    for k in list(schema):
                        if k not in ("type", "enum", "default", "minimum", "maximum", "format", "items", "properties"):
                            schema.pop(k)
                    pdesc = clean(p.get("description") or "")[:600]
                    if pdesc:
                        schema["description"] = pdesc
                    elif (slug, pname) in PARAM_DESC:
                        schema["description"] = PARAM_DESC[(slug, pname)]
                    elif p.get("example") is not None:
                        schema["description"] = "For example: " + str(p["example"])
                    props[pname] = schema
                    where[pname] = p.get("in", "query")
                    if p.get("required") or p.get("in") == "path":
                        required.append(pname)
                ann = {}
                if "readOnly" in xm: ann["readOnlyHint"] = bool(xm["readOnly"]); ann["idempotentHint"] = bool(xm["readOnly"])
                if xm.get("destructive"): ann["destructiveHint"] = True
                if "openWorld" in xm: ann["openWorldHint"] = bool(xm["openWorld"])
                tools.append({
                    "name": xm.get("name") or snake(oid),
                    **({"auth": True} if xm.get("auth") else {}),
                    **({"annotations": ann} if ann else {}),
                    "title": TITLES.get((slug, oid)) or short_title(clean(op.get("summary") or oid)),
                    "description": desc,
                    "path": path,
                    "oid": oid,
                    **({"method": "post"} if method == "post" else {}),
                    "where": where,
                    "inputSchema": {"type": "object", "properties": props, "required": required, "additionalProperties": False},
                })
        rewrite(tools)
        names = [t["name"] for t in tools]
        assert len(names) == len(set(names)), (slug, names)
        out.append({
            "slug": slug,
            "name": name,
            "version": info.get("version", "1.0.0"),
            "about": first_sentences(about, 600),
            "base": base,
            "website": origin if slug not in ("talmud", "gurbani", "gita", "lore", "stoics", "bible") else origin + "/" + slug + "/",
            "privacy": privacy or origin + "/privacy",
            "terms": terms or origin + "/terms",
            "email": email or (info.get("contact", {}) or {}).get("email") or f"{slug}@goodturnstudio.com",
            "tools": tools,
        })
    js = "// Generated by build.py from each connector's OpenAPI spec. Do not edit by hand.\nexport const PRODUCTS = " + json.dumps(out, indent=1, ensure_ascii=False) + ";\n"
    os.makedirs(os.path.join(HERE, "site"), exist_ok=True)
    open(os.path.join(HERE, "products.js"), "w").write(js)
    total = sum(len(p["tools"]) for p in out)
    print(f"{len(out)} products, {total} tools")
    for p in out:
        print(f"  {p['slug']:16} {len(p['tools']):2} tools  {p['base']}")


if __name__ == "__main__":
    build("--offline" in sys.argv)
