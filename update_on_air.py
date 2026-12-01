import time, datetime, requests, plexapi
from plexapi.server import PlexServer

PLEX_URL = "http://localhost:32400"
PLEX_TOKEN = "VfX29doUzykVyzJx2oL7"
TMDB_API_KEY = "007457e9cfd5ad779dc23b8eee891b55"

LIBRARY_NAME = "Sunset TV"
ON_AIR_COLLECTION = "On Air"
GENRE_COLLECTIONS = ["Action", "Cartoons", "Educational", "Sci-Fi/Fantasy", "Sitcoms", "TV-MA"]
NETWORK_COLLECTIONS = [
    "A&E", "ABC", "Adult Swim", "AMC", "BBC", "Boomerang", "Bravo", "Cartoon Network",
    "CBC", "CBS", "Channel 4", "FX", "History Channel", "IFC", "Lifetime", "MTV",
    "National Geographic", "NBC", "Nickelodeon", "PBS", "Showtime", "Sky One", "Spike",
    "Starz", "Syfy", "TBS", "TLC", "TNT", "Toonami", "TruTV", "TV Land", "UPN", "USA", "VICE", "WB"
]
STREAMING_COLLECTIONS = [
    "HBO Max", "Disney+", "Hulu", "Netflix", "Paramount+",
    "Peacock", "YouTube", "AppleTV", "Prime Video", "DC Universe",
    "Crunchyroll", "BritBox"
]
ADD_ONLY_COLLECTIONS = {"YouTube"}

NETWORK_MAP = {
    "a&e": "A&E", "abc": "ABC", "adult swim": "Adult Swim", "amc": "AMC",
    "bbc": "BBC", "bbc one": "BBC", "bbc two": "BBC", "bbc three": "BBC",
    "bbc four": "BBC", "bbc america": "BBC", "bbc world news": "BBC", "bbc news": "BBC",
    "boomerang": "Boomerang", "bravo": "Bravo", "cartoon network": "Cartoon Network",
    "cbc": "CBC", "cbc television": "CBC", "cbs": "CBS", "channel 4": "Channel 4",
    "fx": "FX", "history": "History Channel", "history channel": "History Channel",
    "ifc": "IFC", "lifetime": "Lifetime", "mtv": "MTV",
    "national geographic": "National Geographic", "national geographic channel": "National Geographic",
    "nbc": "NBC", "nickelodeon": "Nickelodeon", "pbs": "PBS", "showtime": "Showtime",
    "sky one": "Sky One", "sky1": "Sky One", "sky max": "Sky One",
    "spike": "Spike", "spike tv": "Spike", "tnn": "Spike", "starz": "Starz",
    "syfy": "Syfy", "sci-fi channel": "Syfy", "tbs": "TBS", "tlc": "TLC",
    "tnt": "TNT", "toonami": "Toonami", "trutv": "TruTV", "tv land": "TV Land",
    "upn": "UPN", "usa": "USA", "usa network": "USA",
    "vice": "VICE", "vice tv": "VICE", "viceland": "VICE", "wb": "WB", "the wb": "WB"
}
STREAMING_MAP = {
    "hbo": "HBO Max", "hbo max": "HBO Max", "max": "HBO Max",
    "disney+": "Disney+", "disney plus": "Disney+", "hulu": "Hulu",
    "netflix": "Netflix", "netflix kids": "Netflix",
    "paramount+": "Paramount+", "paramount plus": "Paramount+", "cbs all access": "Paramount+",
    "peacock": "Peacock", "peacock premium": "Peacock",
    "youtube": "YouTube", "youtube premium": "YouTube", "youtube red": "YouTube",
    "apple tv": "AppleTV", "apple tv+": "AppleTV",
    "amazon": "Prime Video", "prime video": "Prime Video", "amazon prime video": "Prime Video",
    "dc universe": "DC Universe",
    "crunchyroll": "Crunchyroll", "funimation": "Crunchyroll",
    "britbox": "BritBox", "britbox amazon channel": "BritBox"
}

TV_LAND_CUTOFF_YEAR = 1995
WINDOW_DAYS = 21
plexapi.TIMEOUT = 180

def get_tmdb_id(show):
    for guid in show.guids:
        if "tmdb://" in guid.id:
            return guid.id.replace("tmdb://", "").strip()
    return None

def fetch_tmdb_show_data(tmdb_id):
    host = ".".join(["api", "themoviedb", "org"])
    path = "/".join(["", "3", "tv", str(tmdb_id)])
    try:
        r = requests.get(f"https://{host}{path}", params={"api_key": TMDB_API_KEY, "append_to_response": "content_ratings,keywords,watch/providers"}, timeout=15)
        return r.json() if r.status_code == 200 else None
    except Exception:
        return None

def get_airing_info(data):
    today = datetime.date.today()
    min_d, max_d = today - datetime.timedelta(days=WINDOW_DAYS), today + datetime.timedelta(days=WINDOW_DAYS)
    in_win, seasons = False, set()
    for key in ("last_episode_to_air", "next_episode_to_air"):
        ep = data.get(key)
        if ep and ep.get("air_date"):
            try:
                ad = datetime.date.fromisoformat(ep["air_date"])
                if min_d <= ad <= max_d:
                    in_win = True
                    if ep.get("season_number") is not None: seasons.add(int(ep["season_number"]))
            except ValueError: pass
    return in_win, seasons

def has_local_recent_or_current_season(show, active_seasons):
    today = datetime.date.today()
    min_d = today - datetime.timedelta(days=WINDOW_DAYS)
    try: eps = show.episodes()
    except Exception: return False
    for ep in eps:
        if ep.seasonNumber is not None and int(ep.seasonNumber) in active_seasons: return True
        if ep.originallyAvailableAt and min_d <= ep.originallyAvailableAt.date() <= today: return True
    return False

def get_matching_genre_collections(data, show):
    matches = set()
    genres = {g.get("name", "").strip() for g in data.get("genres", [])}
    keywords = {k.get("name", "").strip().lower() for k in data.get("keywords", {}).get("results", [])}
    us_rating = next((e.get("rating", "").strip().upper() for e in data.get("content_ratings", {}).get("results", []) if e.get("iso_3166_1") == "US"), "")
    if not us_rating and getattr(show, "contentRating", None): us_rating = show.contentRating.strip().upper()
    runtimes = [r for r in data.get("episode_run_time", []) if isinstance(r, int) and r > 0]
    avg_rt = (sum(runtimes) / len(runtimes)) if runtimes else None

    if "Action & Adventure" in genres: matches.add("Action")
    if "Animation" in genres: matches.add("Cartoons")
    if "Documentary" in genres or bool(keywords & {"educational", "education", "science", "history", "nature", "biography", "documentary"}): matches.add("Educational")
    if "Sci-Fi & Fantasy" in genres: matches.add("Sci-Fi/Fantasy")
    if "Comedy" in genres and not (genres & {"Animation", "Talk", "Reality", "News"}):
        if "sitcom" in keywords or (avg_rt is not None and avg_rt <= 35): matches.add("Sitcoms")
    if us_rating == "TV-MA": matches.add("TV-MA")
    return matches

def get_matching_network_collections(data, is_sitcom):
    matches = set()
    for net in data.get("networks", []):
        nn = net.get("name", "").strip().lower()
        if nn in NETWORK_MAP: matches.add(NETWORK_MAP[nn])
        elif nn.startswith("bbc "): matches.add("BBC")
    if "toonami" in {k.get("name", "").strip().lower() for k in data.get("keywords", {}).get("results", [])}: matches.add("Toonami")
    origin_countries = {c.strip().upper() for c in data.get("origin_country", [])}
    first_air = data.get("first_air_date", "")
    if is_sitcom and "US" in origin_countries and len(first_air) >= 4:
        try:
            if int(first_air[:4]) <= TV_LAND_CUTOFF_YEAR: matches.add("TV Land")
        except ValueError: pass
    return matches

def get_matching_streaming_collections(data):
    matches = set()
    for net in data.get("networks", []):
        nn = net.get("name", "").strip().lower()
        if nn in STREAMING_MAP: matches.add(STREAMING_MAP[nn])
    for prov in data.get("watch/providers", {}).get("results", {}).get("US", {}).get("flatrate", []):
        pn = prov.get("provider_name", "").strip().lower()
        if pn in STREAMING_MAP: matches.add(STREAMING_MAP[pn])
    return matches

def update_collection_with_retry(show, col, action):
    for attempt in range(3):
        try:
            show.addCollection(col) if action == "add" else show.removeCollection(col)
            time.sleep(0.5)
            return True
        except Exception as e:
            if attempt < 2: time.sleep(3)
            else: print(f"  [!] Timed out updating {col} for {show.title}: {e}"); return False

def get_lightweight_show_keys(plex, section_key):
    keys, start, size = [], 0, 25
    while True:
        data = plex.query(f"/library/sections/{section_key}/all", headers={"X-Plex-Container-Start": str(start), "X-Plex-Container-Size": str(size)})
        batch = [int(d.attrib["ratingKey"]) for d in data.findall(".//Directory")]
        keys.extend(batch)
        if len(batch) < size: break
        start += size
    return keys

def main():
    print("Connecting to Plex...")
    plex = PlexServer(PLEX_URL, PLEX_TOKEN, timeout=180)
    tv = plex.library.section(LIBRARY_NAME)
    all_cols = [ON_AIR_COLLECTION] + GENRE_COLLECTIONS + NETWORK_COLLECTIONS + STREAMING_COLLECTIONS
    print("Fetching show list...")
    keys = get_lightweight_show_keys(plex, tv.key)
    print(f"Found {len(keys)} shows in {LIBRARY_NAME}. Scanning...")
    for rk in keys:
        try: show = plex.fetchItem(rk)
        except Exception: continue
        tid = get_tmdb_id(show)
        if not tid: continue
        data = fetch_tmdb_show_data(tid)
        if not data: continue
        g_matches = get_matching_genre_collections(data, show)
        n_matches = get_matching_network_collections(data, is_sitcom=("Sitcoms" in g_matches))
        s_matches = get_matching_streaming_collections(data)
        targets = g_matches | n_matches | s_matches
        in_win, seasons = get_airing_info(data)
        if in_win and has_local_recent_or_current_season(show, seasons): targets.add(ON_AIR_COLLECTION)
        curr = {c.tag for c in getattr(show, "collections", [])}
        for col in all_cols:
            if col in targets and col not in curr:
                if update_collection_with_retry(show, col, "add"): print(f"  [+ {col}] {show.title}")
            elif col not in targets and col in curr and col not in ADD_ONLY_COLLECTIONS:
                if update_collection_with_retry(show, col, "remove"): print(f"  [- {col}] {show.title}")
    print("Done updating all collections!")

if __name__ == "__main__":
    main()
