import urllib.request, json

def test(url, label):
    try:
        r = urllib.request.urlopen(url, timeout=10)
        data = json.loads(r.read())
        results = data.get('results', [])
        print(f"\n[{label}] {len(results)} results:")
        for m in results[:5]:
            print(f"  {m['title']} ({m.get('year','?')}) | {m.get('genre','?')} | IMDb: {m.get('rating','?')}")
    except Exception as e:
        print(f"\n[{label}] ERROR: {e}")

test("http://127.0.0.1:5000/api/imdb/search?q=godfather&limit=5", "IMDb Search: godfather")
test("http://127.0.0.1:5000/api/imdb/search?q=Drishyam&limit=5",  "IMDb Search: Drishyam")
test("http://127.0.0.1:5000/api/imdb/recommend?genre=Drama&limit=5", "IMDb Recommend: Drama")
test("http://127.0.0.1:5000/api/search?q=Naran", "Main Search: Naran (TMDB+fallback)")
