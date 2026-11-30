"""
CineMatch — IMDb Full Film, Web Series & Directors Database Builder
Downloads official IMDb datasets and indexes them into the local SQLite database.

Files used from https://datasets.imdbws.com/:
  - title.basics.tsv.gz   : Movies & Web Series (tvSeries, tvMiniSeries)
  - title.ratings.tsv.gz  : IMDb ratings and vote counts
  - name.basics.tsv.gz    : Directors & their known-for titles

Resulting tables inside database.db:
  - imdb_movies     : All movies & TV movies
  - imdb_series     : All web series & mini-series
  - imdb_directors  : All directors
"""

import os
import sqlite3
import urllib.request
import pandas as pd
import time

DB_PATH = 'database.db'
MIN_VOTES = 0  # Include all titles (even low-vote / unrated)

IMDB_FILES = {
    "title.basics.tsv.gz":  "https://datasets.imdbws.com/title.basics.tsv.gz",
    "title.ratings.tsv.gz": "https://datasets.imdbws.com/title.ratings.tsv.gz",
    "name.basics.tsv.gz":   "https://datasets.imdbws.com/name.basics.tsv.gz",
    "title.episode.tsv.gz": "https://datasets.imdbws.com/title.episode.tsv.gz",
}

def download_file(filename, url):
    if os.path.exists(filename):
        size_mb = os.path.getsize(filename) / (1024 * 1024)
        print(f"      Already downloaded: {filename} ({size_mb:.1f} MB) - skipping.")
        return
    print(f"      Downloading {filename} from IMDb ...")
    def reporthook(count, block_size, total_size):
        pct = count * block_size * 100 // total_size if total_size > 0 else 0
        if count % 500 == 0:
            print(f"        {pct}% done ...", end='\r')
    urllib.request.urlretrieve(url, filename, reporthook)
    print(f"      Downloaded: {filename} ({os.path.getsize(filename) / (1024*1024):.1f} MB)  ")


def write_titles_table(conn, table_name, df_final):
    cursor = conn.cursor()
    cursor.execute(f'DROP TABLE IF EXISTS {table_name}')
    cursor.execute(f'''
        CREATE TABLE {table_name} (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            imdb_id        TEXT UNIQUE,
            title          TEXT,
            original_title TEXT,
            year           TEXT,
            genre          TEXT,
            rating         REAL,
            votes          INTEGER,
            poster_url     TEXT DEFAULT ''
        )
    ''')
    conn.commit()

    BATCH = 500
    records = list(df_final.itertuples(index=False, name=None))
    total_rows = len(records)
    inserted = 0
    sql = f'''INSERT OR IGNORE INTO {table_name}
              (imdb_id, title, original_title, year, genre, rating, votes, poster_url)
              VALUES (?,?,?,?,?,?,?,?)'''

    for i in range(0, total_rows, BATCH):
        batch = records[i:i+BATCH]
        cursor.executemany(sql, batch)
        inserted += len(batch)
        if i % 50000 == 0:
            conn.commit()
            pct = inserted * 100 // total_rows if total_rows else 100
            print(f"      [{table_name}] Inserted {inserted:,} / {total_rows:,} ({pct}%) ...", end='\r')
    conn.commit()

    cursor.execute(f'CREATE UNIQUE INDEX IF NOT EXISTS idx_{table_name}_id    ON {table_name}(imdb_id)')
    cursor.execute(f'CREATE INDEX IF NOT EXISTS idx_{table_name}_title ON {table_name}(title COLLATE NOCASE)')
    cursor.execute(f'CREATE INDEX IF NOT EXISTS idx_{table_name}_genre ON {table_name}(genre)')
    cursor.execute(f'CREATE INDEX IF NOT EXISTS idx_{table_name}_year  ON {table_name}(year)')
    conn.commit()
    total = cursor.execute(f'SELECT COUNT(*) FROM {table_name}').fetchone()[0]
    print(f"      [{table_name}] Indexed {total:,} records.                    ")
    return total


def build_imdb_database():
    print("=" * 60)
    print("   CineMatch — Movies, Web Series & Directors Builder")
    print("=" * 60)
    t_start = time.time()

    # --- STEP 1: Download datasets ---
    print("\n[1/6] Downloading IMDb official datasets...")
    for filename, url in IMDB_FILES.items():
        download_file(filename, url)

    # --- STEP 2: Load ratings ---
    print("\n[2/6] Loading IMDb ratings...")
    df_ratings = pd.read_csv(
        "title.ratings.tsv.gz",
        sep='\t',
        compression='gzip',
        usecols=['tconst', 'averageRating', 'numVotes'],
        dtype={'tconst': str, 'numVotes': 'Int64'}
    )
    if MIN_VOTES > 0:
        df_ratings = df_ratings[df_ratings['numVotes'] >= MIN_VOTES]
    print(f"      Ratings loaded: {len(df_ratings):,}")

    # --- STEP 3: Load movies AND web series from title.basics ---
    print("\n[3/6] Loading movies & web series from title.basics.tsv.gz...")
    movie_chunks = []
    series_chunks = []
    for chunk in pd.read_csv(
        "title.basics.tsv.gz",
        sep='\t',
        compression='gzip',
        chunksize=200_000,
        dtype=str,
        na_values=['\\N']
    ):
        non_adult = chunk[chunk['isAdult'] == '0']
        m_filt = non_adult[non_adult['titleType'].isin(['movie', 'tvMovie'])]
        s_filt = non_adult[non_adult['titleType'].isin(['tvSeries', 'tvMiniSeries'])]
        movie_chunks.append(m_filt[['tconst', 'primaryTitle', 'originalTitle', 'startYear', 'genres']])
        series_chunks.append(s_filt[['tconst', 'primaryTitle', 'originalTitle', 'startYear', 'genres']])

    df_movies_raw = pd.concat(movie_chunks, ignore_index=True)
    df_series_raw = pd.concat(series_chunks, ignore_index=True)
    print(f"      Found {len(df_movies_raw):,} movies and {len(df_series_raw):,} web series.")

    def prepare_titles(df_raw, default_genre):
        df = pd.merge(df_raw, df_ratings, on='tconst', how='left')
        df['startYear'] = pd.to_numeric(df['startYear'], errors='coerce').fillna(0).astype(int)
        df['genres'] = df['genres'].fillna(default_genre)
        df['averageRating'] = pd.to_numeric(df['averageRating'], errors='coerce').fillna(0.0)
        df['numVotes'] = pd.to_numeric(df['numVotes'], errors='coerce').fillna(0).astype(int)
        return pd.DataFrame({
            'imdb_id':        df['tconst'],
            'title':          df['primaryTitle'].fillna('Unknown'),
            'original_title': df['originalTitle'].fillna(''),
            'year':           df['startYear'].astype(str).replace('0', ''),
            'genre':          df['genres'],
            'rating':         df['averageRating'],
            'votes':          df['numVotes'],
            'poster_url':     ''
        })

    # --- STEP 4: Write movies & series to SQLite ---
    print("\n[4/6] Writing imdb_movies & imdb_series to database.db...")
    conn = sqlite3.connect(DB_PATH)
    movies_count = write_titles_table(conn, 'imdb_movies', prepare_titles(df_movies_raw, 'Movie'))
    series_count = write_titles_table(conn, 'imdb_series', prepare_titles(df_series_raw, 'Series'))

    # --- STEP 5: Load & index Directors from name.basics.tsv.gz ---
    print("\n[5/6] Loading & filtering directors from name.basics.tsv.gz...")
    dir_chunks = []
    for chunk in pd.read_csv(
        "name.basics.tsv.gz",
        sep='\t',
        compression='gzip',
        chunksize=250_000,
        usecols=['nconst', 'primaryName', 'birthYear', 'primaryProfession', 'knownForTitles'],
        dtype=str,
        na_values=['\\N']
    ):
        prof = chunk['primaryProfession'].fillna('')
        d_filt = chunk[prof.str.contains('director', case=False, na=False) & chunk['knownForTitles'].notna()]
        dir_chunks.append(d_filt[['nconst', 'primaryName', 'birthYear', 'knownForTitles']])

    df_dirs = pd.concat(dir_chunks, ignore_index=True)
    df_dirs['birthYear'] = df_dirs['birthYear'].fillna('')
    df_dirs['primaryName'] = df_dirs['primaryName'].fillna('Unknown')
    df_dirs['knownForTitles'] = df_dirs['knownForTitles'].fillna('')
    print(f"      Total directors found: {len(df_dirs):,}")

    # --- STEP 6: Write directors to SQLite ---
    print("\n[6/6] Writing imdb_directors to database.db...")
    cursor = conn.cursor()
    cursor.execute('DROP TABLE IF EXISTS imdb_directors')
    cursor.execute('''
        CREATE TABLE imdb_directors (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            imdb_id     TEXT UNIQUE,
            name        TEXT,
            birth_year  TEXT,
            known_for   TEXT,
            photo_url   TEXT DEFAULT ''
        )
    ''')
    conn.commit()

    BATCH = 500
    dir_records = [(r[0], r[1], r[2], r[3], '') for r in df_dirs.itertuples(index=False, name=None)]
    total_dirs = len(dir_records)
    for i in range(0, total_dirs, BATCH):
        cursor.executemany(
            'INSERT OR IGNORE INTO imdb_directors (imdb_id, name, birth_year, known_for, photo_url) VALUES (?,?,?,?,?)',
            dir_records[i:i+BATCH]
        )
        if i % 50000 == 0:
            conn.commit()
            print(f"      [imdb_directors] Inserted {i:,} / {total_dirs:,} ...", end='\r')
    conn.commit()

    cursor.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_imdb_directors_id   ON imdb_directors(imdb_id)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_imdb_directors_name ON imdb_directors(name COLLATE NOCASE)')
    conn.commit()

    dirs_count = cursor.execute('SELECT COUNT(*) FROM imdb_directors').fetchone()[0]

    # --- STEP 7: Load & index Series Seasons & Episode Counts ---
    print("\n[7/7] Indexing series seasons & episode counts from title.episode.tsv.gz...")
    ep_chunks = []
    for chunk in pd.read_csv(
        "title.episode.tsv.gz",
        sep='\t',
        compression='gzip',
        chunksize=300_000,
        usecols=['parentTconst', 'seasonNumber', 'episodeNumber'],
        dtype=str,
        na_values=['\\N']
    ):
        chunk = chunk.dropna(subset=['parentTconst', 'seasonNumber'])
        chunk['seasonNumber'] = pd.to_numeric(chunk['seasonNumber'], errors='coerce')
        chunk = chunk[(chunk['seasonNumber'].notna()) & (chunk['seasonNumber'] > 0)]
        ep_chunks.append(chunk[['parentTconst', 'seasonNumber']])

    df_eps = pd.concat(ep_chunks, ignore_index=True)
    df_eps['seasonNumber'] = df_eps['seasonNumber'].astype(int)
    df_seasons = df_eps.groupby(['parentTconst', 'seasonNumber']).size().reset_index(name='episode_count')
    print(f"      Total series-season rows: {len(df_seasons):,}")

    cursor.execute('DROP TABLE IF EXISTS imdb_series_seasons')
    cursor.execute('''
        CREATE TABLE imdb_series_seasons (
            parent_imdb_id TEXT NOT NULL,
            season_number  INTEGER NOT NULL,
            episode_count  INTEGER NOT NULL,
            PRIMARY KEY (parent_imdb_id, season_number)
        )
    ''')
    conn.commit()

    season_records = list(df_seasons.itertuples(index=False, name=None))
    for i in range(0, len(season_records), BATCH):
        cursor.executemany(
            'INSERT OR REPLACE INTO imdb_series_seasons (parent_imdb_id, season_number, episode_count) VALUES (?,?,?)',
            season_records[i:i+BATCH]
        )
        if i % 50000 == 0:
            conn.commit()
    conn.commit()
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_series_seasons_parent ON imdb_series_seasons(parent_imdb_id)')
    conn.commit()
    seasons_count = cursor.execute('SELECT COUNT(*) FROM imdb_series_seasons').fetchone()[0]
    conn.close()

    elapsed = time.time() - t_start
    print(f"\n{'='*60}")
    print(f"  SUCCESS in {elapsed:.1f}s!")
    print(f"    Movies         : {movies_count:,}")
    print(f"    Web Series     : {series_count:,}")
    print(f"    Series Seasons : {seasons_count:,}")
    print(f"    Directors      : {dirs_count:,}")
    print(f"{'='*60}")

if __name__ == '__main__':
    build_imdb_database()
