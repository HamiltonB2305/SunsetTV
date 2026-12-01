import re, time, datetime, requests, plexapi
from plexapi.server import PlexServer

PLEX_URL = "http://localhost:32400"
PLEX_TOKEN = "VfX29doUzykVyzJx2oL7"
TMDB_API_KEY = "007457e9cfd5ad779dc23b8eee891b55"

MOVIE_LIBRARY = "Sunset Theater"
TV_LIBRARY = "Sunset TV"
plexapi.TIMEOUT = 180

# Manual overrides by exact movie title (case-insensitive)
ALWAYS_INCLUDE = {
    "Holiday & Christmas": {"die hard", "die hard 2"},
}
NEVER_INCLUDE = {
    "Halloween & Spooky": {"brave"},
}

# Tuple format:
# (Name, Start(M,D), End(M,D), Strict_KW, Tone_KW, Tone_Genres, Excl_Genres, Min_Revenue, Release_Months)
MOVIE_SEASONS = [
    ("Sports & Championship Season", (1, 10), (1, 31),
     {"sports", "football", "american football", "baseball", "basketball", "ice hockey", "boxing", "olympics", "championship", "super bowl", "auto racing"},
     set(), set(), {"Horror"}, 0, set()),

    ("Valentine's & Rom-Coms", (2, 1), (2, 15),
     {"valentine's day", "romantic comedy"},
     {"romance", "first love", "wedding", "blind date"}, {"Romance"}, {"Horror", "Thriller", "War"}, 0, set()),

    ("Academy Award Nominees", (2, 16), (3, 9),
     {"academy award", "oscar", "best picture"},
     set(), set(), set(), 0, set()),

    ("Irish Movies", (3, 10), (3, 20),
     {"ireland", "irish", "dublin", "st. patrick's day", "irish mob", "northern ireland", "belfast"},
     set(), set(), set(), 0, set()),

    ("Spring Break & Road Trips", (4, 1), (4, 30),
     {"road trip", "spring break", "cross country", "summer vacation", "family vacation"},
     {"vacation", "camping"}, {"Comedy", "Adventure", "Family"}, {"Horror", "Thriller"}, 0, set()),

    ("Summer Blockbusters", (5, 22), (6, 25),
     {"blockbuster", "summer camp"},
     set(), {"Action", "Adventure"}, {"Horror", "Documentary"}, 100_000_000, {5, 6, 7}),

    ("Patriotic / All-American", (6, 26), (7, 7),
     {"4th of july", "independence day", "patriotism", "american history", "u.s. president", "american flag", "revolutionary war", "founding fathers"},
     set(), set(), set(), 0, set()),

    ("Summer Blockbusters", (7, 8), (7, 17),
     {"blockbuster", "summer camp"},
     set(), {"Action", "Adventure"}, {"Horror", "Documentary"}, 100_000_000, {5, 6, 7}),

    ("Monster & Shark Week", (7, 18), (8, 2),
     {"shark", "kaiju", "giant monster", "sea monster", "great white shark", "godzilla", "shark attack"},
     {"monster"}, {"Horror", "Action", "Sci-Fi", "Thriller"}, {"Animation", "Family"}, 0, set()),

    ("Summer Blockbusters", (8, 3), (8, 19),
     {"blockbuster", "summer camp"},
     set(), {"Action", "Adventure"}, {"Horror", "Documentary"}, 100_000_000, {5, 6, 7}),

    ("Back to School", (8, 20), (9, 15),
     {"high school", "college", "university", "boarding school", "campus", "prom", "fraternity", "sorority"},
     set(), set(), {"Horror"}, 0, set()),

    ("Halloween & Spooky", (10, 1), (11, 1),
     {"halloween", "trick or treat", "haunted house"},
     {"ghost", "witch", "vampire", "zombie", "slasher", "supernatural", "werewolf", "demon"}, {"Horror", "Thriller", "Mystery"}, {"Family", "Animation"}, 0, set()),

    ("Thanksgiving", (11, 15), (11, 26),
     {"thanksgiving", "turkey", "pilgrim"},
     set(), set(), {"Horror"}, 0, set()),

    ("Holiday & Christmas", (11, 27), (12, 25),
     {"christmas", "santa claus", "hanukkah", "xmas", "snowman", "north pole", "christmas eve", "christmas spirit"},
     {"holiday"}, {"Family", "Comedy", "Romance", "Animation"}, {"Horror"}, 0, set()),
]

MOVIE_FALLBACK = "Critically Acclaimed Hidden Gems"

TV_SHOW_SEASONS = [
    ("Sports & Competition Shows", (1, 10), (1, 31), {"sports", "football", "baseball", "basketball", "hockey", "competition", "olympics"}, {"Reality"}),
    ("Summer Binge Shows", (5, 22), (6, 25), {"summer", "beach", "island", "vacation", "yacht", "road trip"}, {"Adventure", "Comedy"}),
    ("Summer Binge Shows", (7, 8), (7, 17), {"summer", "beach", "island", "vacation", "yacht", "road trip"}, {"Adventure", "Comedy"}),
    ("Monster & Shark Week", (7, 18), (8, 2), {"shark", "ocean", "marine life", "sea monster"}, {"Documentary"}),
    ("Summer Binge Shows", (8, 3), (8, 19), {"summer", "beach", "island", "vacation", "yacht", "road trip"}, {"Adventure", "Comedy"}),
    ("Back to School", (8, 20), (9, 15), {"high school", "college", "university", "boarding school", "campus"}, set()),
]

# (Name, Start(M,D), End(M,D), Title_Regex, Strict_Summary_Regex)
TV_EPISODE_SEASONS = [
    ("Valentine's Episodes", (2, 1), (2, 15), r"\b(valentine|cupid|galentine|blind date|secret admirer)\b", r"\b(valentine'?s day|galentine'?s day)\b"),
    ("St. Patrick's Day Episodes", (3, 10), (3, 20), r"\b(st\.?\s*patrick|paddy'?s day|leprechaun|shamrock|irish pub)\b", r"\b(st\.?\s*patrick'?s day|paddy'?s day)\b"),
    ("4th of July & Summer Episodes", (6, 26), (7, 7), r"\b(4th of july|fourth of july|independence day|fireworks|summer camp|beach trip)\b", r"\b(4th of july|fourth of july|independence day)\b"),
    ("Halloween Episodes", (10, 1), (11, 1), r"\b(halloween|treehouse of horror|haunted|spooky|witch|zombie|vampire|trick or treat|costume party)\b", r"\b(halloween|treehouse of horror|trick or treat)\b"),
    ("Thanksgiving Episodes", (11, 15), (11, 26), r"\b(thanksgiving|turkey|gobble|pilgrim|friendsgiving)\b", r"\b(thanksgiving|friendsgiving)\b"),
    ("Christmas Episodes", (11, 27), (12, 25), r"\b(christmas|xmas|santa|hanukkah|kwanzaa|holiday special|secret santa|mistletoe|north pole|elf|scrooge|grinch)\b", r"\b(christmas|xmas|hanukkah|kwanzaa|secret santa)\b"),
    ("New Year's Episodes", (12, 26), (1, 5), r"\b(new year|countdown|midnight kiss|resolution)\b", r"\b(new year'?s eve|new year'?s day)\b"),
]

TV_FALLBACK = "Unwatched Critically Acclaimed Shows"

def is_date_in_range(today, start_md, end_md):
    y = today.year
    sm, sd = start_md
    em, ed = end_md
    s = datetime.date(y, sm, sd)
    e = datetime.date(y, em, ed)
    return (s <= today <= e) if s <= e else (today >= s or today <= e)

def get_tmdb_id(item):
    for guid in getattr(item, "guids", []):
        if "tmdb://" in guid.id:
            return guid.id.replace("tmdb://", "").strip()
    return None

def fetch_tmdb(media_type, tmdb_id):
    host = ".".join(["api", "themoviedb", "org"])
    path = "/".join(["", "3", media_type, str(tmdb_id)])
    try:
        r = requests.get(f"https://{host}{path}", params={"api_key": TMDB_API_KEY, "append_to_response": "keywords"}, timeout=15)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None

def get_lightweight_keys(plex, section_key, item_type):
    keys, start, size = [], 0, 25
    while True:
        data = plex.query(f"/library/sections/{section_key}/all?type={item_type}", headers={"X-Plex-Container-Start": str(start), "X-Plex-Container-Size": str(size)})
        tag = ".//Video" if item_type == 1 else ".//Directory"
        batch = [int(d.attrib["ratingKey"]) for d in data.findall(tag)]
        keys.extend(batch)
        if len(batch) < size: break
        start += size
    return keys

def set_collection_state(library, title, active):
    cols = {c.title: c for c in library.collections()}
    if title not in cols: return
    col = cols.get(title)
    desired_sort = f"**z - {title}" if active else f"z - {title}"
    try:
        if col.titleSort != desired_sort:
            col.editSortTitle(desired_sort, locked=True)
        vis = col.visibility()
        if active:
            vis.promoteRecommended()
            vis.promoteHome()
        else:
            vis.demoteRecommended()
            vis.demoteHome()
        time.sleep(0.4)
    except Exception as e:
        print(f"  [!] Visibility update warning for '{title}': {e}")

def sync_item_collection(item, col_name, should_have, curr_cols):
    try:
        if should_have and col_name not in curr_cols:
            item.addCollection(col_name)
            print(f"  [+ {col_name}] {item.title}")
            time.sleep(0.4)
        elif not should_have and col_name in curr_cols:
            item.removeCollection(col_name)
            print(f"  [- {col_name}] {item.title}")
            time.sleep(0.4)
    except Exception as e:
        print(f"  [!] Error syncing '{col_name}' on {item.title}: {e}")

def process_movies(plex, today):
    print(f"Scanning '{MOVIE_LIBRARY}'...")
    lib = plex.library.section(MOVIE_LIBRARY)
    active_names = {name for name, start_md, end_md, *_ in MOVIE_SEASONS if is_date_in_range(today, start_md, end_md)}
    use_fallback = len(active_names) == 0

    unique_movie_rules = {}
    for name, _, _, strict_kw, tone_kw, tone_gen, excl_gen, min_rev, rel_months in MOVIE_SEASONS:
        unique_movie_rules[name] = (strict_kw, tone_kw, tone_gen, excl_gen, min_rev, rel_months)

    for rk in get_lightweight_keys(plex, lib.key, 1):
        try: movie = plex.fetchItem(rk)
        except Exception: continue
        tid = get_tmdb_id(movie)
        if not tid: continue
        data = fetch_tmdb("movie", tid)
        if not data: continue

        title_lower = (movie.title or "").strip().lower()
        genres = {g.get("name", "").strip() for g in data.get("genres", [])}
        kw_list = data.get("keywords", {}).get("keywords", [])
        keywords = {k.get("name", "").strip().lower() for k in kw_list}
        vote_avg = float(data.get("vote_average") or 0)
        vote_cnt = int(data.get("vote_count") or 0)
        revenue = int(data.get("revenue") or 0)
        rel_date = data.get("release_date") or ""
        rel_month = int(rel_date.split("-")[1]) if len(rel_date.split("-")) >= 2 and rel_date.split("-")[1].isdigit() else 0
        curr_cols = {c.tag for c in getattr(movie, "collections", [])}

        for name, (strict_kw, tone_kw, tone_gen, excl_gen, min_rev, rel_months) in unique_movie_rules.items():
            if title_lower in NEVER_INCLUDE.get(name, set()):
                matched = False
            elif title_lower in ALWAYS_INCLUDE.get(name, set()):
                matched = True
            elif excl_gen and (genres & excl_gen):
                matched = False
            else:
                strict_hit = bool(keywords & strict_kw)
                tone_hit = bool(keywords & tone_kw) and (not tone_gen or bool(genres & tone_gen))
                box_office_hit = (min_rev > 0) and (revenue >= min_rev) and (rel_month in rel_months) and bool(genres & tone_gen)
                matched = strict_hit or tone_hit or box_office_hit
            sync_item_collection(movie, name, matched, curr_cols)

        is_gem = (not movie.isWatched) and (vote_avg >= 7.8) and (150 <= vote_cnt <= 5000)
        sync_item_collection(movie, MOVIE_FALLBACK, is_gem, curr_cols)

    for name in unique_movie_rules:
        set_collection_state(lib, name, name in active_names)
    set_collection_state(lib, MOVIE_FALLBACK, use_fallback)

def process_tv(plex, today):
    print(f"Scanning '{TV_LIBRARY}'...")
    lib = plex.library.section(TV_LIBRARY)
    active_show_names = {name for name, start_md, end_md, *_ in TV_SHOW_SEASONS if is_date_in_range(today, start_md, end_md)}
    active_ep_names = {name for name, start_md, end_md, *_ in TV_EPISODE_SEASONS if is_date_in_range(today, start_md, end_md)}
    use_fallback = (len(active_show_names) == 0) and (len(active_ep_names) == 0)

    unique_show_rules = {}
    for name, _, _, req_kw, req_gen in TV_SHOW_SEASONS:
        unique_show_rules[name] = (req_kw, req_gen)

    for rk in get_lightweight_keys(plex, lib.key, 2):
        try: show = plex.fetchItem(rk)
        except Exception: continue
        curr_cols = {c.tag for c in getattr(show, "collections", [])}

        tid = get_tmdb_id(show)
        data = fetch_tmdb("tv", tid) if tid else None
        if data:
            genres = {g.get("name", "").strip() for g in data.get("genres", [])}
            kw_list = data.get("keywords", {}).get("results", [])
            keywords = {k.get("name", "").strip().lower() for k in kw_list}
            vote_avg = float(data.get("vote_average") or 0)
            vote_cnt = int(data.get("vote_count") or 0)

            for name, (req_kw, req_gen) in unique_show_rules.items():
                matched = bool(keywords & req_kw) or (bool(req_gen) and bool(genres & req_gen) and vote_avg >= 7.5 and vote_cnt >= 200)
                sync_item_collection(show, name, matched, curr_cols)

            is_acclaimed = (not show.isWatched) and (vote_avg >= 8.0) and (vote_cnt >= 150)
            sync_item_collection(show, TV_FALLBACK, is_acclaimed, curr_cols)

        try: eps = show.episodes()
        except Exception: eps = []
        for ep in eps:
            ep_title = (ep.title or "").lower()
            ep_summary = (ep.summary or "").lower()
            curr_ep_cols = {c.tag for c in getattr(ep, "collections", [])}
            for name, _, _, title_pat, sum_pat in TV_EPISODE_SEASONS:
                matched = bool(re.search(title_pat, ep_title)) or bool(re.search(sum_pat, ep_summary))
                sync_item_collection(ep, name, matched, curr_ep_cols)

    for name in unique_show_rules:
        set_collection_state(lib, name, name in active_show_names)
    for name, _, _, *_ in TV_EPISODE_SEASONS:
        set_collection_state(lib, name, name in active_ep_names)
    set_collection_state(lib, TV_FALLBACK, use_fallback)

def main():
    today = datetime.date.today()
    print(f"Running Seasonal Updater for {today}...")
    plex = PlexServer(PLEX_URL, PLEX_TOKEN, timeout=180)
    process_movies(plex, today)
    process_tv(plex, today)
    print("Seasonal update complete!")

if __name__ == "__main__":
    main()
