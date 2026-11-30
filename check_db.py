import sqlite3
conn = sqlite3.connect('database.db')
c = conn.cursor()
print('Total films:', c.execute('SELECT COUNT(*) FROM imdb_movies').fetchone()[0])
print('\nSample rows:')
for row in c.execute('SELECT imdb_id, title, genre, year, rating, votes FROM imdb_movies LIMIT 5').fetchall():
    print(' ', row)

print('\nGodfather search:')
for row in c.execute("SELECT title, year FROM imdb_movies WHERE title LIKE '%godfather%' LIMIT 5").fetchall():
    print(' ', row)

print('\nDrishyam search:')
for row in c.execute("SELECT title, year FROM imdb_movies WHERE title LIKE '%Drishyam%' LIMIT 5").fetchall():
    print(' ', row)

print('\nDrama genre sample:')
for row in c.execute("SELECT title, genre, rating FROM imdb_movies WHERE genre LIKE '%Drama%' AND votes > 1000 ORDER BY rating DESC LIMIT 5").fetchall():
    print(' ', row)

conn.close()
