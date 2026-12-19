import functools
import os
import sqlite3

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash

import google_books
from init_db import DATABASE, create_database


app = Flask(__name__)
app.secret_key = os.urandom(16)
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

MAX_QUERY_LENGTH = 200

if not os.path.exists(DATABASE):
    create_database()
    print(f'Created {os.path.basename(DATABASE)} with the demo accounts '
          'admin and reader.')


def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db


@app.teardown_appcontext
def close_db(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()


@app.before_request
def load_user():
    g.user = None
    user_id = session.get('user_id')
    if user_id is not None:
        g.user = get_db().execute(
            'SELECT id, username FROM users WHERE id = ?',
            (user_id,)).fetchone()
        if g.user is None:
            session.clear()


def login_required(view):
    @functools.wraps(view)
    def wrapped_view(*args, **kwargs):
        if g.user is None:
            flash('Please log in first.', 'info')
            return redirect(url_for('login'))
        return view(*args, **kwargs)
    return wrapped_view


def user_books():
    return get_db().execute(
        'SELECT id, isbn, title, authors, page_count, average_rating, '
        'thumbnail_url FROM books WHERE user_id = ? ORDER BY id DESC',
        (g.user['id'],)).fetchall()


def saved_google_ids():
    rows = get_db().execute('SELECT google_id FROM books WHERE user_id = ?',
                            (g.user['id'],)).fetchall()
    return {row['google_id'] for row in rows}


def render_dashboard(form=None, error=None):
    return render_template('dashboard.html', books=user_books(),
                           form=form or {}, error=error)


def save_book(book):
    if book['google_id'] in saved_google_ids():
        flash(f'"{book["title"]}" is already in your catalogue.', 'info')
        return

    db = get_db()
    try:
        db.execute(
            'INSERT INTO books (user_id, google_id, isbn, title, authors, '
            'page_count, average_rating, thumbnail_url) '
            'VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (g.user['id'], book['google_id'], book['isbn'], book['title'],
             book['authors'], book['page_count'], book['average_rating'],
             book['thumbnail_url']))
        db.commit()
    except sqlite3.Error as error:
        db.rollback()
        flash(f'The database could not save this book: {error}', 'error')
        return
    flash(f'Added "{book["title"]}" to your catalogue.', 'success')


@app.route('/')
def index():
    return redirect(url_for('dashboard'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        if g.user is not None:
            return redirect(url_for('dashboard'))
        return render_template('login.html', username='')

    username = request.form.get('username', '').strip()
    password = request.form.get('password', '')
    user = get_db().execute(
        'SELECT id, password_hash FROM users WHERE username = ?',
        (username,)).fetchone()
    if user is None or not check_password_hash(user['password_hash'],
                                               password):
        return render_template('login.html', username=username,
                               error='Incorrect username or password.')

    session.clear()
    session['user_id'] = user['id']
    return redirect(url_for('dashboard'))


@app.route('/logout')
def logout():
    session.clear()
    flash('You have logged out.', 'info')
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    return render_dashboard()


@app.route('/search', methods=['POST'])
@login_required
def search():
    search_by = request.form.get('search_by', 'isbn')
    query = ' '.join(request.form.get('query', '').split())

    error = None
    if search_by == 'isbn':
        query = google_books.clean_isbn(query)
        if query is None:
            error = ('Please enter a valid ISBN with 10 or 13 digits. '
                     'Dashes and spaces are fine.')
    elif search_by != 'title':
        error = 'Please choose to search by ISBN or by title.'
    elif not query:
        error = 'Please enter a title to search for.'
    elif len(query) > MAX_QUERY_LENGTH:
        error = f'Please keep the title under {MAX_QUERY_LENGTH} characters.'
    if error:
        return render_dashboard(request.form, error)

    try:
        results = google_books.search(query, search_by)
    except google_books.BookSearchError as search_error:
        return render_dashboard(request.form, str(search_error))

    if not results:
        if search_by == 'isbn':
            error = f'Google Books has no match for ISBN {query}.'
        else:
            error = f'Google Books has no match for the title "{query}".'
        return render_dashboard(request.form, error)

    if search_by == 'isbn' and len(results) == 1:
        save_book(results[0])
        return redirect(url_for('dashboard'))

    return render_template('results.html', results=results,
                           search_by=search_by, query=query,
                           saved_ids=saved_google_ids())


@app.route('/books/add', methods=['POST'])
@login_required
def add_book():
    try:
        book = google_books.get_volume(request.form.get('volume_id', ''))
    except google_books.BookSearchError as error:
        flash(str(error), 'error')
    else:
        save_book(book)
    return redirect(url_for('dashboard'))


@app.route('/books/<int:book_id>/delete', methods=['POST'])
@login_required
def delete_book(book_id):
    db = get_db()
    book = db.execute('SELECT title FROM books WHERE id = ? AND user_id = ?',
                      (book_id, g.user['id'])).fetchone()
    if book is None:
        abort(404)

    db.execute('DELETE FROM books WHERE id = ? AND user_id = ?',
               (book_id, g.user['id']))
    db.commit()
    flash(f'Removed "{book["title"]}" from your catalogue.', 'success')
    return redirect(url_for('dashboard'))


if __name__ == '__main__':
    app.run()
