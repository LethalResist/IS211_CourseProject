import os
import sqlite3

from werkzeug.security import generate_password_hash


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, 'catalogue.db')
SCHEMA = os.path.join(BASE_DIR, 'schema.sql')
DEMO_USERS = [('admin', 'password'), ('reader', 'books')]


def create_database(path=DATABASE):
    connection = sqlite3.connect(path)
    try:
        with open(SCHEMA, encoding='utf-8') as file:
            connection.executescript(file.read())
        connection.executemany(
            'INSERT INTO users (username, password_hash) VALUES (?, ?)',
            [(username, generate_password_hash(password,
                                               method='pbkdf2:sha256'))
             for username, password in DEMO_USERS])
        connection.commit()
    finally:
        connection.close()


if __name__ == '__main__':
    create_database()
    print(f'Created {os.path.basename(DATABASE)} with the demo accounts '
          'admin and reader.')
