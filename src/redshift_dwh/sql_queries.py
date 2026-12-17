"""Redshift DDL and ELT SQL.

Design notes
- ``songplays`` and ``songs`` are distributed on ``song_id`` so the most common join is co-located;
  ``songplays`` is sorted by ``start_time`` for time-range scans.
- ``users``, ``artists`` and ``time`` are small dimensions and use ``DISTSTYLE ALL``.
- Column encodings are left to Redshift (ENCODE AUTO) instead of being hard-coded.
- Primary keys are informational in Redshift; uniqueness is enforced by the load SQL.
"""

from __future__ import annotations

from .config import Settings

staging_events_table_drop = "DROP TABLE IF EXISTS staging_events;"
staging_songs_table_drop = "DROP TABLE IF EXISTS staging_songs;"
songplay_table_drop = "DROP TABLE IF EXISTS songplays;"
user_table_drop = "DROP TABLE IF EXISTS users;"
song_table_drop = "DROP TABLE IF EXISTS songs;"
artist_table_drop = "DROP TABLE IF EXISTS artists;"
time_table_drop = "DROP TABLE IF EXISTS time;"

staging_events_table_create = """
CREATE TABLE IF NOT EXISTS staging_events (
    artist VARCHAR(512), auth VARCHAR, firstName VARCHAR(50), gender CHAR(1),
    itemInSession INTEGER, lastName VARCHAR(50), length FLOAT, level VARCHAR,
    location VARCHAR(512), method VARCHAR, page VARCHAR, registration FLOAT,
    sessionId INTEGER, song VARCHAR(512), status INTEGER, ts BIGINT,
    userAgent VARCHAR(1024), userId INTEGER
);"""

staging_songs_table_create = """
CREATE TABLE IF NOT EXISTS staging_songs (
    num_songs INTEGER, artist_id VARCHAR, artist_latitude FLOAT, artist_longitude FLOAT,
    artist_location VARCHAR(512), artist_name VARCHAR(512), song_id VARCHAR,
    title VARCHAR(512), duration FLOAT, year INTEGER
);"""

songplay_table_create = """
CREATE TABLE IF NOT EXISTS songplays (
    songplay_id INTEGER IDENTITY(1,1) PRIMARY KEY,
    start_time TIMESTAMP NOT NULL SORTKEY,
    user_id INTEGER NOT NULL,
    level VARCHAR,
    song_id VARCHAR DISTKEY,
    artist_id VARCHAR,
    session_id INTEGER,
    location VARCHAR(512),
    user_agent VARCHAR(1024)
);"""

user_table_create = """
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY SORTKEY,
    first_name VARCHAR(50),
    last_name VARCHAR(50),
    gender CHAR(1),
    level VARCHAR
) DISTSTYLE ALL;"""

song_table_create = """
CREATE TABLE IF NOT EXISTS songs (
    song_id VARCHAR PRIMARY KEY DISTKEY SORTKEY,
    title VARCHAR(512),
    artist_id VARCHAR,
    year INTEGER,
    duration FLOAT
);"""

artist_table_create = """
CREATE TABLE IF NOT EXISTS artists (
    artist_id VARCHAR PRIMARY KEY SORTKEY,
    name VARCHAR(512),
    location VARCHAR(512),
    latitude FLOAT,
    longitude FLOAT
) DISTSTYLE ALL;"""

time_table_create = """
CREATE TABLE IF NOT EXISTS time (
    start_time TIMESTAMP PRIMARY KEY SORTKEY,
    hour INTEGER, day INTEGER, week INTEGER, month INTEGER, year INTEGER,
    weekday VARCHAR(9)
) DISTSTYLE ALL;"""

# FINAL TABLES. Each INSERT only adds rows that are not already present, so a failed or
# repeated run does not create duplicates in the dimensions.
songplay_table_insert = """
INSERT INTO songplays (start_time, user_id, level, song_id, artist_id, session_id, location, user_agent)
SELECT DISTINCT
    TIMESTAMP 'epoch' + se.ts / 1000 * INTERVAL '1 second',
    se.userId, se.level, ss.song_id, ss.artist_id, se.sessionId, se.location, se.userAgent
FROM staging_events se
LEFT JOIN staging_songs ss
  ON se.song = ss.title AND se.artist = ss.artist_name AND ABS(se.length - ss.duration) < 1
WHERE se.page = 'NextSong' AND se.userId IS NOT NULL;"""

user_table_insert = """
INSERT INTO users (user_id, first_name, last_name, gender, level)
SELECT userId, firstName, lastName, gender, level
FROM (
    SELECT userId, firstName, lastName, gender, level,
           ROW_NUMBER() OVER (PARTITION BY userId ORDER BY ts DESC) AS rn
    FROM staging_events
    WHERE page = 'NextSong' AND userId IS NOT NULL
) latest
WHERE rn = 1 AND userId NOT IN (SELECT user_id FROM users);"""

song_table_insert = """
INSERT INTO songs (song_id, title, artist_id, year, duration)
SELECT DISTINCT song_id, title, artist_id, year, duration
FROM staging_songs
WHERE song_id IS NOT NULL AND song_id NOT IN (SELECT song_id FROM songs);"""

artist_table_insert = """
INSERT INTO artists (artist_id, name, location, latitude, longitude)
SELECT artist_id, artist_name, artist_location, artist_latitude, artist_longitude
FROM (
    SELECT artist_id, artist_name, artist_location, artist_latitude, artist_longitude,
           ROW_NUMBER() OVER (PARTITION BY artist_id ORDER BY song_id) AS rn
    FROM staging_songs WHERE artist_id IS NOT NULL
) a
WHERE rn = 1 AND artist_id NOT IN (SELECT artist_id FROM artists);"""

time_table_insert = """
INSERT INTO time (start_time, hour, day, week, month, year, weekday)
SELECT start_time,
       EXTRACT(hour FROM start_time), EXTRACT(day FROM start_time),
       EXTRACT(week FROM start_time), EXTRACT(month FROM start_time),
       EXTRACT(year FROM start_time), TRIM(TO_CHAR(start_time, 'Day'))
FROM (
    SELECT DISTINCT TIMESTAMP 'epoch' + ts / 1000 * INTERVAL '1 second' AS start_time
    FROM staging_events WHERE page = 'NextSong'
) t
WHERE start_time NOT IN (SELECT start_time FROM time);"""

create_table_queries = [
    staging_events_table_create, staging_songs_table_create, songplay_table_create,
    user_table_create, song_table_create, artist_table_create, time_table_create,
]
drop_table_queries = [
    staging_events_table_drop, staging_songs_table_drop, songplay_table_drop,
    user_table_drop, song_table_drop, artist_table_drop, time_table_drop,
]
# Dimensions first, then the fact table, so dimension keys exist before facts reference them.
insert_table_queries = [
    user_table_insert, song_table_insert, artist_table_insert, time_table_insert,
    songplay_table_insert,
]


def copy_table_queries(cfg: Settings) -> list[str]:
    """COPY statements are built from settings at run time; nothing is read at import."""
    events = (
        f"COPY staging_events FROM '{cfg.log_data}' IAM_ROLE '{cfg.iam_role_arn}' "
        f"FORMAT AS JSON '{cfg.log_jsonpath}' REGION '{cfg.region}';"
    )
    songs = (
        f"COPY staging_songs FROM '{cfg.song_data}' IAM_ROLE '{cfg.iam_role_arn}' "
        f"FORMAT AS JSON 'auto' REGION '{cfg.region}';"
    )
    return [events, songs]
