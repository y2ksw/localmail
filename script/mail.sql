CREATE TABLE users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                pwd_hash BLOB NOT NULL
            );

CREATE TABLE mails (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                sender TEXT NOT NULL,
                subject TEXT,
                received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                data BLOB NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(id)
            );
