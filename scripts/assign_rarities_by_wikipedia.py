#!/usr/bin/env python3
import argparse
import json
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COUNTRIES_JSON = ROOT / "countries.json"
FLAGS_DIR = ROOT / "flags"
RARITIES = ("common", "rare", "epic", "legendary")
OVERRIDES_JSON = ROOT / "rarity_overrides.json"

# Roll rates
LEGENDARY_FRACTION = 0.064
EPIC_FRACTION = 0.096
RARE_FRACTION = 0.24
# rest common

# Manual Wikipedia article title overrides for ambiguous or mismatched names
WIKI_TITLE_OVERRIDES: dict[str, str] = {
    "us": "United_States",
    "gb": "United_Kingdom",
    "ru": "Russia",
    "kr": "South_Korea",
    "kp": "North_Korea",
    "cg": "Republic_of_the_Congo",
    "cd": "Democratic_Republic_of_the_Congo",
    "ci": "Ivory_Coast",
    "va": "Vatican_City",
    "fm": "Federated_States_of_Micronesia",
    "mk": "North_Macedonia",
    "sy": "Syria",
    "tw": "Taiwan",
    "ps": "Palestine",
    "ge": "Georgia_(country)",
    "ie": "Republic_of_Ireland",
    "gm": "The_Gambia",
    "bs": "The_Bahamas",
    "do": "Dominican_Republic",
    "cf": "Central_African_Republic",
    "cz": "Czech_Republic",
    "ae": "United_Arab_Emirates",
    "gb-eng": "England",
    "gb-sct": "Scotland",
    "gb-wls": "Wales",
    "gb-nir": "Northern_Ireland",
    "sz": "Eswatini",
    "tl": "Timor-Leste",
    "cv": "Cape_Verde",
    "la": "Laos",
    "ir": "Iran",
    "md": "Moldova",
    "bo": "Bolivia",
    "tz": "Tanzania",
    "ve": "Venezuela",
    "vn": "Vietnam",
    "bn": "Brunei",
    "kg": "Kyrgyzstan",
    "fk": "Falkland_Islands",
    "re": "Réunion",
    "mf": "Collectivity_of_Saint_Martin",
    "bl": "Saint_Barthélemy",
    "bq": "Caribbean_Netherlands",
    "sx": "Sint_Maarten",
    "cw": "Curaçao",
    "ss": "South_Sudan",
    "xk": "Kosovo",
    "eh": "Western_Sahara",
    "aq": "Antarctica",
    "io": "British_Indian_Ocean_Territory",
    "um": "United_States_Minor_Outlying_Islands",
    "vg": "British_Virgin_Islands",
    "vi": "United_States_Virgin_Islands",
    "cc": "Cocos_(Keeling)_Islands",
    "hm": "Heard_Island_and_McDonald_Islands",
    "sj": "Svalbard_and_Jan_Mayen",
    "tf": "French_Southern_and_Antarctic_Lands",
    "an": "Netherlands_Antilles",
    "pn": "Pitcairn_Islands",
    "gs": "South_Georgia_and_the_South_Sandwich_Islands",
    "sh": "Saint_Helena,_Ascension_and_Tristan_da_Cunha",
    "ax": "Åland",
    "st": "São_Tomé_and_Príncipe",
    "pm": "Saint_Pierre_and_Miquelon",
    "wf": "Wallis_and_Futuna",
    "kn": "Saint_Kitts_and_Nevis",
    "lc": "Saint_Lucia",
    "vc": "Saint_Vincent_and_the_Grenadines",
    "tt": "Trinidad_and_Tobago",
    "ag": "Antigua_and_Barbuda",
    "ba": "Bosnia_and_Herzegovina",
    "gw": "Guinea-Bissau",
    "pg": "Papua_New_Guinea",
    "sb": "Solomon_Islands",
    "ph": "Philippines",
    "mv": "Maldives",
    "mh": "Marshall_Islands",
    "km": "Comoros",
    "sc": "Seychelles",
    "mu": "Mauritius",
    "bv": "Bouvet_Island",
    "cx": "Christmas_Island",
    "nf": "Norfolk_Island",
    "nc": "New_Caledonia",
    "pf": "French_Polynesia",
    "gg": "Bailiwick_of_Guernsey",
    "je": "Jersey",
    "im": "Isle_of_Man",
    "fo": "Faroe_Islands",
    "gi": "Gibraltar",
    "hk": "Hong_Kong",
    "mo": "Macau",
    "aw": "Aruba",
    "ai": "Anguilla",
    "ms": "Montserrat",
    "tc": "Turks_and_Caicos_Islands",
    "ky": "Cayman_Islands",
    "bm": "Bermuda",
    "gl": "Greenland",
    "pr": "Puerto_Rico",
    "gu": "Guam",
    "as": "American_Samoa",
    "mp": "Northern_Mariana_Islands",
    "yt": "Mayotte",
    "gp": "Guadeloupe",
    "mq": "Martinique",
    "gf": "French_Guiana",
    "mm": "Myanmar",
    "nr": "Nauru",
    "nu": "Niue",
    "tk": "Tokelau",
    "ws": "Samoa",
    "to": "Tonga",
    "tv": "Tuvalu",
    "vu": "Vanuatu",
    "ki": "Kiribati",
    "pw": "Palau",
    "ck": "Cook_Islands",
    "dj": "Djibouti",
    "er": "Eritrea",
    "ls": "Lesotho",
    "lr": "Liberia",
    "ly": "Libya",
    "mw": "Malawi",
    "sl": "Sierra_Leone",
    "so": "Somalia",
    "sr": "Suriname",
    "gq": "Equatorial_Guinea",
    "bj": "Benin",
    "bf": "Burkina_Faso",
    "bi": "Burundi",
    "cm": "Cameroon",
    "td": "Chad",
    "ga": "Gabon",
    "gh": "Ghana",
    "ke": "Kenya",
    "mg": "Madagascar",
    "ml": "Mali",
    "mr": "Mauritania",
    "ma": "Morocco",
    "mz": "Mozambique",
    "na": "Namibia",
    "ne": "Niger",
    "ng": "Nigeria",
    "rw": "Rwanda",
    "sn": "Senegal",
    "za": "South_Africa",
    "tg": "Togo",
    "tn": "Tunisia",
    "ug": "Uganda",
    "zm": "Zambia",
    "zw": "Zimbabwe",
    "br": "Brazil",
    "ca": "Canada",
    "mx": "Mexico",
    "ar": "Argentina",
    "co": "Colombia",
    "cl": "Chile",
    "pe": "Peru",
    "ec": "Ecuador",
    "uy": "Uruguay",
    "py": "Paraguay",
    "gy": "Guyana",
    "hn": "Honduras",
    "gt": "Guatemala",
    "sv": "El_Salvador",
    "ni": "Nicaragua",
    "cr": "Costa_Rica",
    "pa": "Panama",
    "bz": "Belize",
    "jm": "Jamaica",
    "ht": "Haiti",
    "cu": "Cuba",
    "cn": "China",
    "jp": "Japan",
    "in": "India",
    "id": "Indonesia",
    "pk": "Pakistan",
    "bd": "Bangladesh",
    "th": "Thailand",
    "my": "Malaysia",
    "sg": "Singapore",
    "sa": "Saudi_Arabia",
    "il": "Israel",
    "tr": "Turkey",
    "ua": "Ukraine",
    "pl": "Poland",
    "nl": "Netherlands",
    "be": "Belgium",
    "se": "Sweden",
    "no": "Norway",
    "dk": "Denmark",
    "fi": "Finland",
    "ch": "Switzerland",
    "at": "Austria",
    "gr": "Greece",
    "pt": "Portugal",
    "es": "Spain",
    "it": "Italy",
    "fr": "France",
    "de": "Germany",
    "au": "Australia",
    "nz": "New_Zealand",
    "eg": "Egypt",
    "et": "Ethiopia",
    "iq": "Iraq",
    "af": "Afghanistan",
    "np": "Nepal",
    "lk": "Sri_Lanka",
    "kh": "Cambodia",
    "jo": "Jordan",
    "lb": "Lebanon",
    "qa": "Qatar",
    "kw": "Kuwait",
    "om": "Oman",
    "bh": "Bahrain",
    "is": "Iceland",
    "mc": "Monaco",
    "li": "Liechtenstein",
    "sm": "San_Marino",
    "ad": "Andorra",
    "mt": "Malta",
    "lu": "Luxembourg",
    "al": "Albania",
    "rs": "Serbia",
    "hr": "Croatia",
    "si": "Slovenia",
    "sk": "Slovakia",
    "hu": "Hungary",
    "ro": "Romania",
    "bg": "Bulgaria",
    "ee": "Estonia",
    "lv": "Latvia",
    "lt": "Lithuania",
    "by": "Belarus",
    "me": "Montenegro",
    "am": "Armenia",
    "az": "Azerbaijan",
    "kz": "Kazakhstan",
    "uz": "Uzbekistan",
    "tm": "Turkmenistan",
    "tj": "Tajikistan",
    "mn": "Mongolia",
    "bt": "Bhutan",
    "fj": "Fiji",
    "dm": "Dominica",
    "gd": "Grenada",
    "bb": "Barbados",
    "bw": "Botswana",
    "ao": "Angola",
    "sd": "Sudan",
    "ye": "Yemen",
    "cy": "Cyprus",
    "bzh": "Brittany"
}

USER_AGENT = "flagbrary-rarity-assigner/1.0 (https://github.com/flagbrary; contact: local-script)"


def wiki_title_for(code: str, name_en: str) -> str:
    code_l = code.lower()
    if code_l in WIKI_TITLE_OVERRIDES:
        return WIKI_TITLE_OVERRIDES[code_l]
    # Default: use English name with spaces -> underscores; MediaWiki handles most
    # Keep unicode (urllib will percent-encode)
    return name_en.strip().replace(" ", "_")


def month_range(months: int) -> tuple[str, str]:
    # Use last N full months, ending at previous month
    today = datetime.now(timezone.utc).date().replace(day=1)
    end_month = today - timedelta(days=1)  # last day of previous month
    # start = first day of month N-1 months before end_month's month
    year = end_month.year
    month = end_month.month
    # go back months-1
    total = year * 12 + (month - 1) - (months - 1)
    start_year = total // 12
    start_month = total % 12 + 1
    start = f"{start_year:04d}{start_month:02d}0100"
    end = f"{end_month.year:04d}{end_month.month:02d}{end_month.day:02d}00"
    return start, end


def fetch_views(title: str, start: str, end: str, timeout: int = 30) -> int | None:
    # Wikimedia Pageviews API: per-article, monthly granularity
    # https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/{article}/monthly/{start}/{end}
    encoded = urllib.parse.quote(title, safe="")
    url = (
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
        f"en.wikipedia/all-access/user/{encoded}/monthly/{start}/{end}"
    )
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        items = data.get("items", [])
        if not items:
            return 0
        return sum(int(it.get("views", 0)) for it in items)
    except Exception as e:
        print(f"[warn] {title}: {e}", file=sys.stderr)
        return None


def assign_rarity(rank_index: int, total: int) -> str:
    # rank_index 0-based from most popular
    frac = (rank_index + 1) / total
    if frac <= LEGENDARY_FRACTION:
        return "legendary"
    if frac <= LEGENDARY_FRACTION + EPIC_FRACTION:
        return "epic"
    if frac <= LEGENDARY_FRACTION + EPIC_FRACTION + RARE_FRACTION:
        return "rare"
    return "common"


def find_existing_flag_file(code: str) -> Path | None:
    # Look for code.png or code.webp in any rarity folder
    for r in RARITIES:
        for ext in (".png", ".webp"):
            p = FLAGS_DIR / r / f"{code}{ext}"
            if p.is_file():
                return p
    # also check root flags dir just in case
    for ext in (".png", ".webp"):
        p = FLAGS_DIR / f"{code}{ext}"
        if p.is_file():
            return p
    return None


def apply_assignment(assignments: list[dict]) -> None:
    for r in RARITIES:
        (FLAGS_DIR / r).mkdir(parents=True, exist_ok=True)
    moved = 0
    for a in assignments:
        code = a["code"]
        target_rarity = a["rarity"]
        src = find_existing_flag_file(code)
        if not src:
            continue
        dest = FLAGS_DIR / target_rarity / src.name
        if src.resolve() == dest.resolve():
            continue
        # avoid overwriting different file
        if dest.exists():
            # if same name exists in target, just remove src if duplicate
            if src.resolve() != dest.resolve():
                src.unlink()
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            src.rename(dest)
        moved += 1
    print(f"moved/normalized {moved} flag files")


def load_overrides() -> dict[str, str]:
    """Optional manual rarity overrides: { "fr": "legendary", ... }."""
    if not OVERRIDES_JSON.exists():
        return {}
    try:
        data = json.loads(OVERRIDES_JSON.read_text(encoding="utf-8"))
        raw = data.get("overrides", data) if isinstance(data, dict) else {}
        out: dict[str, str] = {}
        for code, rarity in raw.items():
            code = str(code).strip().lower()
            rarity = str(rarity).strip().lower()
            if code and rarity in RARITIES:
                out[code] = rarity
        return out
    except Exception as e:
        print(f"[warn] could not read {OVERRIDES_JSON}: {e}", file=sys.stderr)
        return {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--months", type=int, default=12, help="Number of recent full months to average")
    ap.add_argument("--apply", action="store_true", help="Move flag files into assigned rarity folders")
    ap.add_argument("--output", default=str(ROOT / "rarity_assignment.json"))
    ap.add_argument("--dry-run", action="store_true", help="Print summary only")
    ap.add_argument("--limit", type=int, default=0, help="Limit number of countries (for testing)")
    args = ap.parse_args()

    countries = json.loads(COUNTRIES_JSON.read_text(encoding="utf-8"))
    if args.limit > 0:
        countries = countries[: args.limit]

    start, end = month_range(args.months)
    print(f"Fetching Wikipedia pageviews: {start}..{end} ({args.months} months)")

    results: list[dict] = []
    for i, entry in enumerate(countries, 1):
        code = (entry.get("code") or "").strip().lower()
        name_en = (entry.get("name_en") or "").strip()
        name_fr = (entry.get("name_fr") or "").strip()
        if not code or not name_en:
            continue
        title = wiki_title_for(code, name_en)
        views = fetch_views(title, start, end)
        results.append({
            "code": code,
            "name_en": name_en,
            "name_fr": name_fr,
            "wiki_title": title,
            "views": views if views is not None else -1,
        })
        if i % 25 == 0:
            print(f"  {i}/{len(countries)} fetched...")
        time.sleep(0.05)  # be polite

    # Sort by views desc; missing (-1) go to end
    results.sort(key=lambda r: (r["views"], r["name_en"]), reverse=True)

    total = len(results)
    for idx, r in enumerate(results):
        r["rank"] = idx + 1
        r["rarity"] = assign_rarity(idx, total) if r["views"] >= 0 else "common"
        if r["views"] < 0:
            r["note"] = "pageview fetch failed; defaulted to common"

    overrides = load_overrides()
    if overrides:
        for r in results:
            o = overrides.get(r["code"])
            if o:
                r["rarity"] = o
                r["note"] = (r.get("note") + "; " if r.get("note") else "") + "manual override"
        print(f"Applied {len(overrides)} manual overrides from {OVERRIDES_JSON.name}")

    # Summary
    counts = {k: 0 for k in RARITIES}
    for r in results:
        counts[r["rarity"]] += 1
    print("\nAssignment summary:")
    for k in RARITIES:
        pct = (counts[k] / total * 100) if total else 0
        print(f"  {k:10s}: {counts[k]:3d} ({pct:4.1f}%)")
    print(f"  total    : {total}")

    print("\nTop 20 (legendary candidates):")
    for r in results[:20]:
        print(f"  {r['rank']:3d}. {r['code']:6s} {r['name_en']:<30s} views={r['views']:,} -> {r['rarity']}")

    print("\nBottom 10:")
    for r in results[-10:]:
        print(f"  {r['rank']:3d}. {r['code']:6s} {r['name_en']:<30s} views={r['views']:,} -> {r['rarity']}")

    out = Path(args.output)
    out.write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "months": args.months,
        "range": {"start": start, "end": end},
        "counts": counts,
        "total": total,
        "assignments": results,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nWrote {out}")

    if args.apply:
        apply_assignment(results)
        print("Applied assignments to flags/ folders.")
    else:
        print("Dry run (no files moved). Use --apply to move flag files into rarity folders.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
