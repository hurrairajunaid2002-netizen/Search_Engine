import os
import time
from urllib.parse import urlencode
from dotenv import load_dotenv
import requests
from flask import Flask, request, render_template, jsonify

# ----------------------
# Load environment variables
# ----------------------
load_dotenv()
API_KEY = os.getenv("GOOGLE_API_KEY")
CX = os.getenv("GOOGLE_CX")
FLASK_ENV = os.getenv("FLASK_ENV", "development")

if not API_KEY or not CX:
    raise RuntimeError("Set GOOGLE_API_KEY and GOOGLE_CX in your .env file")

app = Flask(__name__, template_folder="templates", static_folder="static")

# ----------------------
# Constants / config
# ----------------------
GOOGLE_SEARCH_URL = "https://www.googleapis.com/customsearch/v1"
RESULTS_PER_PAGE = 10
MAX_START = 91
cache = {}

def cache_get(key):
    item = cache.get(key)
    if not item or (time.time() - item["time"] > 3600):
        return None
    return item["data"]

def cache_set(key, value):
    cache[key] = {"data": value, "time": time.time()}

# ----------------------
# Query Google CSE
# ----------------------
def query_google_raw(q, start=1, num=10, site=None, search_type="web"):
    params = {
        "key": API_KEY,
        "cx": CX,
        "q": q,
        "start": start,
        "num": num,
    }
    if site:
        params["siteSearch"] = site
    if search_type == "image":
        params["searchType"] = "image"
    elif search_type == "video":
        params["q"] = f"{q} site:youtube.com"

    resp = requests.get(GOOGLE_SEARCH_URL, params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()

def query_google_cached(q, page, site, search_type):
    start = 1 + (page - 1) * RESULTS_PER_PAGE
    start = min(start, MAX_START)
    cache_key = f"{q}|{start}|{site or ''}|{search_type}"
    
    cached = cache_get(cache_key)
    if cached:
        return cached, start

    attempts = 0
    while attempts < 3:
        attempts += 1
        try:
            data = query_google_raw(q, start=start, num=RESULTS_PER_PAGE, site=site, search_type=search_type)
            cache_set(cache_key, data)
            return data, start
        except Exception:
            time.sleep(0.5 * attempts)
            continue
    raise RuntimeError("Failed to reach Search API")

@app.route("/suggest")
def suggest():
    query = request.args.get("q", "").strip()
    if not query: return jsonify([])
    try:
        url = f"http://suggestqueries.google.com/complete/search?client=firefox&q={query}"
        r = requests.get(url, timeout=5)
        return jsonify(r.json()[1])
    except: return jsonify([])

@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    site = request.args.get("site", "").strip() or None
    search_type = request.args.get("type", "web")
    try:
        page = int(request.args.get("page", "1"))
    except:
        page = 1
    
    results, total, error = [], 0, None
    if q:
        try:
            data, _ = query_google_cached(q, page, site, search_type)
            results = data.get("items", [])
            total_str = data.get("searchInformation", {}).get("totalResults", "0")
            total = int(total_str)
        except Exception as e:
            error = str(e)

    return render_template("index.html", q=q, site=site or "", search_type=search_type, 
                           results=results, total=total, error=error, page=page)

if __name__ == "__main__":
    app.run(port=5000, debug=(FLASK_ENV == "development"))