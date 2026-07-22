import sqlite3

DATABASE = "database/chat.db"


def connect():
    return sqlite3.connect(DATABASE)


def create_tables():

    conn = connect()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS conversations(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            title TEXT,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chat_history(

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            conversation_id INTEGER,

            user_message TEXT NOT NULL,

            ai_message TEXT NOT NULL,

            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

        )
    """)

    conn.commit()

    # Migration: older databases won't have conversation_id yet.
    try:
        cursor.execute("ALTER TABLE chat_history ADD COLUMN conversation_id INTEGER")
        conn.commit()
    except sqlite3.OperationalError:
        # Column already exists, nothing to do.
        pass

    # Backfill: group any orphan rows (no conversation_id) into one
    # "Previous chats" conversation so old history isn't lost.
    cursor.execute("SELECT COUNT(*) FROM chat_history WHERE conversation_id IS NULL")
    orphan_count = cursor.fetchone()[0]

    if orphan_count > 0:

        cursor.execute("""
            INSERT INTO conversations(title) VALUES ('Previous chats')
        """)

        legacy_id = cursor.lastrowid

        cursor.execute("""
            UPDATE chat_history
            SET conversation_id = ?
            WHERE conversation_id IS NULL
        """, (legacy_id,))

        conn.commit()

    conn.close()


def create_conversation(first_message=None):

    title = (first_message[:40] + "…") if first_message and len(first_message) > 40 else first_message
    title = title or "New chat"

    conn = connect()
    cursor = conn.cursor()

    cursor.execute("""
        INSERT INTO conversations(title) VALUES (?)
    """, (title,))

    conn.commit()

    new_id = cursor.lastrowid

    conn.close()

    return new_id


def save_chat(conversation_id, user_message, ai_message):

    conn = connect()
    cursor = conn.cursor()

    cursor.execute("""

        INSERT INTO chat_history(conversation_id, user_message, ai_message)

        VALUES (?,?,?)

    """, (conversation_id, user_message, ai_message))

    cursor.execute("""

        UPDATE conversations

        SET updated_at = CURRENT_TIMESTAMP

        WHERE id = ?

    """, (conversation_id,))

    conn.commit()

    new_id = cursor.lastrowid

    conn.close()

    return new_id


def get_conversations():
    """
    Used by the sidebar. One row per conversation, most recently
    active first.
    """

    conn = connect()
    cursor = conn.cursor()

    cursor.execute("""

        SELECT id, title, updated_at

        FROM conversations

        ORDER BY updated_at DESC

    """)

    rows = cursor.fetchall()

    conn.close()

    return [
        {"id": row[0], "title": row[1] or "New chat", "updated_at": row[2]}
        for row in rows
    ]


def get_conversation_messages(conversation_id, limit=None):
    """
    All user/ai message pairs for one conversation, oldest first.
    Used both to reopen a chat in the UI and to build LLM memory.
    """

    conn = connect()
    cursor = conn.cursor()

    query = """
        SELECT user_message, ai_message, created_at
        FROM chat_history
        WHERE conversation_id = ?
        ORDER BY id ASC
    """

    if limit:
        cursor.execute(query + " LIMIT ?", (conversation_id, limit))
    else:
        cursor.execute(query, (conversation_id,))

    rows = cursor.fetchall()

    conn.close()

    return [
        {"user_message": row[0], "ai_message": row[1], "created_at": row[2]}
        for row in rows
    ]


def delete_conversation(conversation_id):

    conn = connect()
    cursor = conn.cursor()

    cursor.execute("DELETE FROM chat_history WHERE conversation_id = ?", (conversation_id,))
    cursor.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))

    conn.commit()
    conn.close()