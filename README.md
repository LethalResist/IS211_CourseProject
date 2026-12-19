# IS211 Course Project: Book Catalogue

A Flask web application that keeps track of the books a user owns. After logging in, the user searches Google Books by ISBN or by title, and the app saves the book's title, author, page count, average rating, and cover thumbnail to a SQLite database. The main screen lists the books the user has saved, and any book can be deleted from the list.

## Running the project

1. Install Flask: `python -m pip install -r requirements.txt`
2. No setup is needed for the Google Books API. The repository includes a key in `api_key.txt`, and the app sends it with every request. To use your own key instead, follow the next section.
3. Start the app: `python app.py`
4. Open http://127.0.0.1:5000 in a browser and log in with one of the demo accounts.

| Username | Password |
| --- | --- |
| admin | password |
| reader | books |

The first run creates `catalogue.db` with both accounts and an empty book list. Running `python init_db.py` deletes everything and starts over with the same two accounts. To add another account, add a username and password to `DEMO_USERS` in `init_db.py` and run it. Searching needs an internet connection because every search goes to the Google Books API.

## Using your own API key

1. Sign in to the Google Cloud Console at https://console.cloud.google.com and create a project.
2. Go to APIs & Services, then Library, search for Books API, and click Enable.
3. Go to APIs & Services, then Credentials, and choose Create credentials > API key.
4. Replace everything in `api_key.txt` with the new key.

## How it works

`app.py` holds the Flask routes. When a user logs in, the app looks up the username in the `users` table and checks the password against the stored hash. If they match, the user's ID goes into Flask's session. A `login_required` decorator protects every page except the login page, and a `before_request` function loads the logged-in user so every query can filter on that user's ID. That filter keeps each account's books separate.

The main screen, `/dashboard`, shows the user's saved books with the newest first, along with a search form. A search goes to `google_books.py`, which builds the Google Books API URL with `urllib`, adds the API key and `country=US` (Google Books can reject a request when it cannot tell which country the request comes from), reads the JSON response, and pulls out the fields the app needs. An ISBN search uses `isbn:` in the query, and a title search puts `intitle:` in front of each word so every word has to appear in the title. Authors come back as a list, so they are joined into one line. Page count, rating, and thumbnail are often missing, so those are saved as empty values and shown as "Not listed", "No rating", or "No cover".

If an ISBN search returns one book, the app saves it right away. If it returns several, or if the user searched by title, the app shows a results page with each match's cover, author, publish date, page count, and rating, and the user picks the one to add. The Add button sends that book's Google volume ID, and the app requests that one volume from Google before saving it. A book that is already in the user's list shows as "Already saved" on the results page.

Problems during a search turn into a message on the page. The app checks that an ISBN has 10 or 13 digits before contacting Google. It also catches connection failures, HTTP errors from Google (including the rate limit and a rejected API key), responses that are not valid JSON, and results that are missing a title. Deleting a book only works for the user who saved it, so changing the ID in a delete request cannot remove another user's book.

## The model

The database has two tables, defined in `schema.sql`. One user can own many books, and each row in `books` belongs to one user.

**users**

| Column | Type | Notes |
| --- | --- | --- |
| id | INTEGER | Primary key |
| username | TEXT | Required and unique |
| password_hash | TEXT | A salted PBKDF2 hash made by Werkzeug |

**books**

| Column | Type | Notes |
| --- | --- | --- |
| id | INTEGER | Primary key |
| user_id | INTEGER | Foreign key to `users.id`, removed along with its user |
| google_id | TEXT | Google's ID for the volume |
| isbn | TEXT | ISBN-13 when Google lists one, otherwise ISBN-10 |
| title | TEXT | Required |
| authors | TEXT | All authors joined with commas |
| page_count | INTEGER | Must be above 0 when present |
| average_rating | REAL | Must be from 0 to 5 when present |
| thumbnail_url | TEXT | Link to the cover image |

The pair `user_id` and `google_id` is unique, so a user cannot save the same Google volume twice, and two users can still each save the same book. Each saved copy is its own row with its own details. A personal catalogue only needs to list what each user saved, so this keeps the queries short and makes deleting a book a single-row delete. Passwords are stored as hashes.

## Files

| File | Purpose |
| --- | --- |
| `app.py` | Flask routes, login, and database access |
| `google_books.py` | Google Books API requests and JSON parsing |
| `init_db.py` | Creates `catalogue.db` with the demo accounts |
| `schema.sql` | Table definitions |
| `templates/` | Jinja templates for each page |
| `requirements.txt` | Python packages to install |
| `api_key.txt` | The Google Books API key |

## Troubleshooting

- If a search says Google Books is limiting searches that do not use an API key, `api_key.txt` is missing or empty. If it says Google did not accept the request, the message ends with Google's own reason. Check that the key was copied correctly and that the Books API is enabled in the same Google Cloud project.
- If port 5000 is already in use, start the app with `python -m flask --app app run --port 5001` from the project folder and open http://127.0.0.1:5001 instead.
