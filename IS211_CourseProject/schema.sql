DROP TABLE IF EXISTS books;
DROP TABLE IF EXISTS users;

CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL
);

CREATE TABLE books (
    id INTEGER PRIMARY KEY,
    user_id INTEGER NOT NULL,
    google_id TEXT NOT NULL,
    isbn TEXT,
    title TEXT NOT NULL,
    authors TEXT,
    page_count INTEGER CHECK (page_count > 0),
    average_rating REAL CHECK (average_rating BETWEEN 0 AND 5),
    thumbnail_url TEXT,
    UNIQUE (user_id, google_id),
    FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
);
