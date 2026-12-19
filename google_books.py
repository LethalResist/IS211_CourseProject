import http.client
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request


API_URL = 'https://www.googleapis.com/books/v1/volumes'
KEY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        'api_key.txt')
COUNTRY = 'US'
MAX_RESULTS = 10
MAX_PAGES = 100000
TIMEOUT = 10
UNREADABLE = ('Google Books sent back data the app could not read. '
              'Please try again.')


class BookSearchError(Exception):
    pass


def clean_isbn(text):
    if not isinstance(text, str):
        return None
    isbn = re.sub(r'[\s-]', '', text).upper()
    if re.fullmatch(r'[0-9]{13}|[0-9]{9}[0-9X]', isbn):
        return isbn
    return None


def build_query(text, search_by):
    if search_by == 'isbn':
        return 'isbn:' + text
    words = [word for word in re.sub(r'[":]', ' ', text).split()
             if any(character.isalnum() for character in word)]
    if not words:
        raise BookSearchError('Please enter a title to search for.')
    return ' '.join('intitle:' + word for word in words)


def api_key():
    key = os.environ.get('GOOGLE_BOOKS_API_KEY', '').strip()
    if not key and os.path.exists(KEY_FILE):
        try:
            with open(KEY_FILE, encoding='utf-8-sig') as file:
                key = file.read().strip()
        except (OSError, UnicodeDecodeError) as error:
            raise BookSearchError('The app could not read api_key.txt. Save '
                                  'it as plain text with only the key '
                                  'inside.') from error
    return key or None


def build_url(path='', params=None):
    params = dict(params or {})
    params['country'] = COUNTRY
    key = api_key()
    if key:
        params['key'] = key
    return f'{API_URL}{path}?{urllib.parse.urlencode(params)}'


def search(text, search_by='isbn'):
    data = fetch_json(build_url(params={'q': build_query(text, search_by),
                                        'printType': 'books',
                                        'maxResults': MAX_RESULTS}))
    if isinstance(data, dict) and 'error' in data:
        raise BookSearchError('Google Books reported a problem with this '
                              'search. Please try again later.')
    if not isinstance(data, dict) or not isinstance(data.get('items', []),
                                                    list):
        raise BookSearchError(UNREADABLE)

    items = data.get('items', [])
    books = []
    for item in items:
        try:
            books.append(parse_volume(item))
        except BookSearchError:
            continue
    if items and not books:
        raise BookSearchError(UNREADABLE)
    return books


def get_volume(volume_id):
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,40}', volume_id or ''):
        raise BookSearchError('That book could not be found. '
                              'Please search for it again.')
    return parse_volume(fetch_json(build_url('/' + volume_id)))


def google_reason(error):
    try:
        reason = json.loads(error.read().decode('utf-8'))['error']['message']
    except (http.client.HTTPException, OSError, ValueError, KeyError,
            TypeError, AttributeError):
        return None
    reason = clean_text(reason)
    return reason[:200] if reason else None


def http_error_message(code, reason=None):
    has_key = api_key() is not None
    if code in (403, 429) and not has_key:
        message = ('Google Books is limiting searches that do not use an API '
                   'key. Add a free API key as the README explains, then try '
                   'again.')
    elif code == 429:
        message = ('This API key has reached its Google Books limit for now. '
                   'Please try again later.')
    elif code in (400, 403) and has_key:
        message = ('Google Books did not accept the request. Check that the '
                   'API key was copied correctly and that the Books API is '
                   'enabled for it.')
    else:
        message = (f'Google Books returned an error (HTTP {code}). '
                   'Please try again later.')
    if reason:
        message += f' Google said: "{reason}"'
    return message


def fetch_json(url):
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as response:
            body = response.read()
    except urllib.error.HTTPError as error:
        message = http_error_message(error.code, google_reason(error))
        raise BookSearchError(message) from error
    except (urllib.error.URLError, http.client.HTTPException,
            OSError) as error:
        raise BookSearchError('Could not reach Google Books. Check your '
                              'internet connection and try again.') from error

    try:
        return json.loads(body.decode('utf-8'))
    except ValueError as error:
        raise BookSearchError(UNREADABLE) from error


def parse_volume(item):
    if not isinstance(item, dict) or not isinstance(item.get('volumeInfo'),
                                                    dict):
        raise BookSearchError(UNREADABLE)
    volume_id = clean_text(item.get('id'))
    if volume_id is None:
        raise BookSearchError(UNREADABLE)

    info = item['volumeInfo']
    title = clean_text(info.get('title'))
    if title is None:
        raise BookSearchError('Google Books found a match but did not '
                              'include its title.')

    return {
        'google_id': volume_id,
        'isbn': find_isbn(info.get('industryIdentifiers')),
        'title': title,
        'authors': join_authors(info.get('authors')),
        'page_count': valid_page_count(info.get('pageCount')),
        'average_rating': valid_rating(info.get('averageRating')),
        'thumbnail_url': secure_thumbnail(info.get('imageLinks')),
        'published': clean_text(info.get('publishedDate')),
    }


def clean_text(value):
    if isinstance(value, str) and value.strip():
        return ' '.join(value.split())
    return None


def find_isbn(identifiers):
    if not isinstance(identifiers, list):
        return None
    for wanted in ('ISBN_13', 'ISBN_10'):
        for identifier in identifiers:
            if (isinstance(identifier, dict)
                    and identifier.get('type') == wanted):
                isbn = clean_isbn(identifier.get('identifier'))
                if isbn:
                    return isbn
    return None


def join_authors(authors):
    if not isinstance(authors, list):
        return None
    names = [clean_text(name) for name in authors]
    return ', '.join(name for name in names if name) or None


def valid_page_count(value):
    if (isinstance(value, int) and not isinstance(value, bool)
            and 0 < value < MAX_PAGES):
        return value
    return None


def valid_rating(value):
    if (isinstance(value, (int, float)) and not isinstance(value, bool)
            and 0 <= value <= 5):
        return float(value)
    return None


def secure_thumbnail(image_links):
    if not isinstance(image_links, dict):
        return None
    url = image_links.get('thumbnail') or image_links.get('smallThumbnail')
    if not isinstance(url, str):
        return None
    if url.startswith('http://'):
        url = 'https://' + url[len('http://'):]
    if url.startswith('https://'):
        return url
    return None
