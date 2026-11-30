"""Fix votes column from Int64 blob to plain INTEGER in imdb_movies."""
import sqlite3

conn = sqlite3.connect('database.db')
c = conn.cursor()

print("Fixing votes column types...")
# Read all rows, convert votes blobs to int, write back
c.execute("SELECT imdb_id, votes FROM imdb_movies")
rows = c.fetchall()

fixed = 0
for imdb_id, votes in rows:
    if isinstance(votes, (bytes, bytearray)):
        v = int.from_bytes(votes, 'little')
        c.execute("UPDATE imdb_movies SET votes = ? WHERE imdb_id = ?", (v, imdb_id))
        fixed += 1

conn.commit()
conn.close()
print(f"Fixed {fixed:,} rows. Done!")

# Verify
conn = sqlite3.connect('database.db')
c = conn.cursor()
print("\nVerification - top Drama films by rating:")
for r in c.execute("SELECT title, year, rating, votes FROM imdb_movies WHERE genre LIKE '%Drama%' AND votes > 1000 AND rating >= 7.0 ORDER BY rating DESC, votes DESC LIMIT 5").fetchall():
    print(f"  {r[0]} ({r[1]}) | Rating: {r[2]} | Votes: {r[3]:,}")
print("\nGodfather check:")
for r in c.execute("SELECT title, year, rating, votes FROM imdb_movies WHERE title LIKE '%Godfather%' ORDER BY votes DESC LIMIT 3").fetchall():
    print(f"  {r[0]} ({r[1]}) | Rating: {r[2]} | Votes: {r[3]:,}")
conn.close()
