"""shelf_track.py

Bookstore inventory CLI application for the capstone project.
- Uses SQLite (ebookstore.db)
- Creates and populates `book` and `author` tables (if not present)
- Provides menu to add, update, delete, search books, and view details
- Modular functions, input validation, prepared statements, error handling
- Foreign key constraints enabled
"""

import sqlite3
import sys
from typing import Optional, Tuple, List

DB_FILENAME = "ebookstore.db"


# ---------------------------
# Validation functions
# ---------------------------
def valid_id_format(value):
    """Makes sure ID is numeric and exactly 4 digits.
    value: The ID string to validate.
    Returns True if valid, False otherwise.
    """

    if value.isdigit() and len(value) == 4:
        return True
    else:
        return False

def get_int_input(prompt: str, allow_empty: bool = False) -> Optional[int]:
    """Prompt user for integer input. Returns None if allow_empty and input is empty.
    prompt: The input prompt string.
    allow_empty: If True, allows empty input to return None.
    Returns an integer or None.
    """
    while True:
        raw = input(prompt).strip()
        if raw == "" and allow_empty:
            return None
        if raw.isdigit():
            return int(raw)
        print("Invalid input. Please enter digits only.")


def confirm(prompt: str) -> bool:
    """Simple yes/no confirmation.
    prompt: The input prompt string.
    Return True for yes, False for no.
    """
    ans = input(prompt + " (y/n): ").strip().lower()
    return ans in ("y", "yes")


# ---------------------------
# Database resource helpers
# ---------------------------
def get_connection():
    """Return a sqlite3 connection with foreign keys enabled to 
    access the ebookstore database.
    """
    conn = sqlite3.connect(DB_FILENAME)
    conn.execute("PRAGMA foreign_keys = ON;") # Enable foreign key constraints
    return conn


def initialize_database() -> None:
    """Create tables and populate with initial data if they don't exist."""
    books_initial = [
        ("3001", "A Tale of Two Cities", "1290", 30),
        ("3002", "Harry Potter and the Philosopher's Stone", "8937", 40),
        ("3003", "The Lion, the Witch and the Wardrobe", "2356", 25),
        ("3004", "The Lord of the Rings", "6380", 37),
        ("3005", "Alice’s Adventures in Wonderland", "5620", 12),
    ]

    authors_initial = [
        ("1290", "Charles Dickens", "England"),
        ("8937", "J.K. Rowling", "England"),
        ("2356", "C.S. Lewis", "Ireland"),
        ("6380", "J.R.R. Tolkien", "South Africa"),
        ("5620", "Lewis Carroll", "England"),
    ]

    with get_connection() as conn:
        cur = conn.cursor()
        # Create author table
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS author (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                country TEXT NOT NULL
            )
            """
        )
        # Create book table with authorID as foreign key
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS book (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                authorID INTEGER NOT NULL,
                qty INTEGER NOT NULL CHECK(qty >= 0),
                FOREIGN KEY(authorID) REFERENCES author(id) ON DELETE CASCADE ON UPDATE CASCADE
            )
            """
        )
        conn.commit()

        # Insert authors (ignore if already present)
        cur.executemany(
            "INSERT OR IGNORE INTO author(id, name, country) VALUES(?, ?, ?);",
            authors_initial,
        )

        # Insert books (ignore if already present)
        cur.executemany(
            "INSERT OR IGNORE INTO book(id, title, authorID, qty) VALUES(?, ?, ?, ?);",
            books_initial,
        )
        conn.commit()


# ---------------------------
# Core functions
# ---------------------------
def add_book() -> None:
    """Add a new book to the database.
    1. Prompt for book details: id, title, authorID, qty.
    2. Validate inputs (ID format, non-empty title, qty as integer).
    3. Check if authorID exists in author table; if not, 
    prompt to create author record.
    4. Insert new book using prepared statement.
    5. Handle any database errors gracefully.
    6. Confirm successful addition.
    """
    print("\n-- Add New Book --")
    while True:
        book_id = input("Enter book ID (4 digits): ").strip()
        if not valid_id_format(book_id):
            print("Book ID must be numeric and exactly 4 digits.")
            continue
        break

    title = input("Enter book title: ").strip()
    if not title:
        print("Title cannot be empty.")
        return

    while True:
        author_id = input("Enter author ID (4 digits): ").strip()
        if not valid_id_format(author_id):
            print("Author ID must be numeric and exactly 4 digits.")
            continue
        break

    qty = get_int_input("Enter quantity (integer): ")
    if qty is None:
        print("Quantity is required.")
        return

    with get_connection() as conn:
        cur = conn.cursor()
        # Ensure author exists; if not, prompt to create author record
        cur.execute("SELECT name FROM author WHERE id = ?;", (author_id,))
        author_row = cur.fetchone()
        if not author_row:
            print(f"Author ID {author_id} not found.")
            if confirm("Would you like to add this author now?"):
                name = input("Enter author's name: ").strip()
                country = input("Enter author's country: ").strip()
                if not name or not country:
                    print("Author name & country required. Aborting add.")
                    return
                try:
                    cur.execute(
                        "INSERT INTO author(id, name, country) VALUES(?, ?, ?);",
                        (author_id, name, country),
                    )
                    conn.commit()
                    print("Author added.")
                except sqlite3.IntegrityError as e:
                    print("Could not add author:", e)
                    return
            else:
                print("Cannot add book without an existing author. Aborting.")
                return

        # Check if book already exists
        cur.execute("SELECT id FROM book WHERE id = ?;", (book_id,))
        if cur.fetchone():
            print("A book with that ID already exists. Use update instead.")
            return

        try:
            cur.execute(
                "INSERT INTO book(id, title, authorID, qty) VALUES(?, ?, ?, ?);",
                (book_id, title, author_id, qty),
            )
            conn.commit()
            print("Book added successfully.")
        except sqlite3.Error as e:
            print("Error adding book:", e)


def update_book() -> None:
    """Update book info. Default update is quantity; can change title or authorID.
       Also allows updating author name/country when requested (Part 2 requirement).
       
       1. Prompt for book ID to update.
       2. Fetch and display current details.
       3. Ask what to update: qty (default), title, or authorID.
       4. For authorID change, check if new author exists; if not, offer to create.
       5. After changing authorID, offer to update author details (name/country).
       6. Use prepared statements and handle DB errors.
       7. Confirm successful updates.
       """
    print("\n-- Update Book --")
    book_id = input("Enter the book ID to update (4 digits): ").strip()
    if not valid_id_format(book_id):
        print("Invalid book ID format.")
        return

    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute(
            """SELECT b.id, b.title, b.authorID, b.qty, a.name, a.country
               FROM book b
               LEFT JOIN author a ON b.authorID = a.id
               WHERE b.id = ?;""",
            (book_id,),
        )
        row = cur.fetchone()
        if not row:
            print("Book not found.")
            return

        # Unpack row
        b_id, title, author_id, qty, author_name, author_country = row
        print(f"\nCurrent details for book {b_id}:")
        print(f"Title: {title}")
        print(f"Author ID: {author_id}")
        print(f"Author Name: {author_name}")
        print(f"Author Country: {author_country}")
        print(f"Quantity: {qty}\n")

        # Ask what to update
        print("What would you like to update?")
        print("1. Quantity (default)")
        print("2. Title")
        print("3. AuthorID (and optionally update author details)")
        choice = input("Choose 1/2/3 (press Enter for default 1): ").strip() or "1"

        try:
            if choice == "1":
                new_qty = get_int_input("Enter new quantity: ")
                if new_qty is None:
                    print("Quantity required.")
                    return
                cur.execute("UPDATE book SET qty = ? WHERE id = ?;", (new_qty, book_id))
                conn.commit()
                print("Quantity updated.")

            elif choice == "2":
                new_title = input("Enter new title: ").strip()
                if not new_title:
                    print("Title cannot be empty.")
                    return
                cur.execute("UPDATE book SET title = ? WHERE id = ?;", (new_title, book_id))
                conn.commit()
                print("Title updated.")

            elif choice == "3":
                new_author_id = input("Enter new author ID (4 digits): ").strip()
                if not valid_id_format(new_author_id):
                    print("Invalid author ID format.")
                    return

                # If the new author doesn't exist, allow creating them
                cur.execute("SELECT id FROM author WHERE id = ?;", (new_author_id,))
                if not cur.fetchone():
                    print("Author not found in author table.")
                    if confirm("Would you like to create the new author now?"):
                        name = input("Author name: ").strip()
                        country = input("Author country: ").strip()
                        if not name or not country:
                            print("Author name & country required. Aborting author creation.")
                            return
                        cur.execute(
                            "INSERT INTO author(id, name, country) VALUES(?, ?, ?);",
                            (new_author_id, name, country),
                        )
                        conn.commit()
                        print("Author created.")
                    else:
                        print("Aborting author change.")
                        return

                # Update book's authorID
                cur.execute("UPDATE book SET authorID = ? WHERE id = ?;", (new_author_id, book_id))
                conn.commit()
                print("Book's authorID updated.")

                # Offer to update the author record (name/country) after linking
                if confirm("Would you like to update the linked author's name/country now?"):
                    cur.execute("SELECT name, country FROM author WHERE id = ?;", (new_author_id,))
                    arow = cur.fetchone()
                    curr_name, curr_country = (arow if arow else ("", ""))
                    print(f"Current author name: {curr_name}")
                    print(f"Current author country: {curr_country}")

                    new_name = input("New author name (press Enter to keep current): ").strip()
                    new_country = input("New author country (press Enter to keep current): ").strip()

                    if new_name == "" and new_country == "":
                        print("No changes to author details.")
                    else:
                        if new_name == "":
                            new_name = curr_name
                        if new_country == "":
                            new_country = curr_country
                        cur.execute(
                            "UPDATE author SET name = ?, country = ? WHERE id = ?;",
                            (new_name, new_country, new_author_id),
                        )
                        conn.commit()
                        print("Author details updated.")
            else:
                print("Invalid choice.")
        except sqlite3.Error as e:
            conn.rollback()
            print("Database error while updating:", e)


def delete_book() -> None:
    """Delete a book by ID.
    Confirm before deletion.
    Check if book exists before attempting deletion.
    use a cursor to execute the delete statement.
    Handle any database errors gracefully.
    """
    print("\n-- Delete Book --")
    book_id = input("Enter book ID to delete (4 digits): ").strip()
    if not valid_id_format(book_id):
        print("Invalid ID format.")
        return

    if not confirm(f"Are you sure you want to delete book {book_id}?"):
        print("Deletion cancelled.")
        return

    with get_connection() as conn:
        cur = conn.cursor()
        cur.execute("SELECT title FROM book WHERE id = ?;", (book_id,))
        row = cur.fetchone()
        if not row:
            print("Book not found.")
            return
        try:
            cur.execute("DELETE FROM book WHERE id = ?;", (book_id,))
            conn.commit()
            print(f"Book {book_id} deleted.")
        except sqlite3.Error as e:
            conn.rollback()
            print("Failed to delete book:", e)


def search_books() -> None:
    """Search books by ID or part of the title.
    Show different options for searching.
    Create a cursor and executes the appropriate query based on user input.
    Check for valid input.
    Join book and author tables to get author details.
    Loop through results and
    Display results in a user-friendly format.
    """
    print("\n-- Search Books --")
    print("Search by:")
    print("1. Book ID")
    print("2. Title (partial match)")
    choice = input("Choose 1 or 2: ").strip()
    with get_connection() as conn:
        cur = conn.cursor()
        if choice == "1":
            book_id = input("Enter book ID (4 digits): ").strip()
            if not valid_id_format(book_id):
                print("Invalid ID format.")
                return
            cur.execute(
                """SELECT b.id, b.title, b.qty, a.name, a.country
                   FROM book b LEFT JOIN author a ON b.authorID = a.id
                   WHERE b.id = ?;""",
                (book_id,),
            )
            row = cur.fetchone()
            if not row:
                print("Book not found.")
                return
            print("\nFound:")
            print(f"ID: {row[0]}")
            print(f"Title: {row[1]}")
            print(f"Quantity: {row[2]}")
            print(f"Author: {row[3]}")
            print(f"Country: {row[4]}")

        elif choice == "2":
            fragment = input("Enter part of the title to search for: ").strip()
            if not fragment:
                print("Search text required.")
                return
            cur.execute(
                """SELECT b.id, b.title, b.qty, a.name, a.country
                   FROM book b LEFT JOIN author a ON b.authorID = a.id
                   WHERE b.title LIKE ?;""",
                (f"%{fragment}%",),
            )
            rows = cur.fetchall()
            if not rows:
                print("No books matched your search.")
                return
            print(f"\nFound {len(rows)} result(s):")
            for r in rows:
                print("---------")
                print(f"ID: {r[0]}")
                print(f"Title: {r[1]}")
                print(f"Quantity: {r[2]}")
                print(f"Author: {r[3]} ({r[4]})")
            print("---------")
        else:
            print("Invalid choice.")


def view_details_all_books() -> None:
    """
    Display book title, author's name and country in a user-friendly way.

    The instructions suggested using zip(); to demonstrate that, we will:
    - Query the titles, author names and countries as separate lists
    - Zip them and print in the required format
    """
    print("\n-- Details of All Books --")
    with get_connection() as conn:
        cur = conn.cursor()
        # Titles
        cur.execute("SELECT title FROM book ORDER BY title;")
        titles = [t[0] for t in cur.fetchall()]

        # Author names via join to preserve correspondence to books ordered by title
        cur.execute(
            """
            SELECT a.name
            FROM book b
            JOIN author a ON b.authorID = a.id
            ORDER BY b.title;
            """
        )
        author_names = [t[0] for t in cur.fetchall()]

        cur.execute(
            """
            SELECT a.country
            FROM book b
            JOIN author a ON b.authorID = a.id
            ORDER BY b.title;
            """
        )
        author_countries = [t[0] for t in cur.fetchall()]

        # If counts differ, fallback to proper join and display.
        if not (len(titles) == len(author_names) == len(author_countries)):
            # Fallback: single JOIN result
            cur.execute(
                """
                SELECT b.title, a.name, a.country
                FROM book b
                JOIN author a ON b.authorID = a.id
                ORDER BY b.title;
                """
            )
            rows = cur.fetchall()
            if not rows:
                print("No books to display.")
                return
            for title, aname, acountry in rows:
                print("--------------------------------------------------")
                print(f"Title: {title}")
                print(f"Author's Name: {aname}")
                print(f"Author's Country: {acountry}")
            print("--------------------------------------------------")
            return

        # Use zip to combine lists as requested
        if not titles:
            print("No books to display.")
            return

        for title, aname, acountry in zip(titles, author_names, author_countries):
            print("--------------------------------------------------")
            print(f"Title: {title}")
            print(f"Author's Name: {aname}")
            print(f"Author's Country: {acountry}")
        print("--------------------------------------------------")


# ---------------------------
# Main menu and program loop
# ---------------------------
def print_menu():
    print("\n--- Shelf Track: Bookstore Inventory ---")
    print("1. Enter book")
    print("2. Update book")
    print("3. Delete book")
    print("4. Search books")
    print("5. View details of all books")
    print("0. Exit")


def main_loop():
    """Main program loop.
    Initializes database and shows menu until user exits.
    1. Initialize database (create tables, populate initial data).
    2. Show menu and prompt for user choice.
    3. Call appropriate function based on user choice.
    4. Loop until user chooses to exit.
    """
    initialize_database()
    while True:
        print_menu()
        choice = input("Select an option: ").strip()
        if choice == "1":
            add_book()
        elif choice == "2":
            update_book()
        elif choice == "3":
            delete_book()
        elif choice == "4":
            search_books()
        elif choice == "5":
            view_details_all_books()
        elif choice == "0":
            print("Exiting. Goodbye!")
            break
        else:
            print("Invalid selection. Please choose a valid option.")



try:
    main_loop()
except KeyboardInterrupt:
    print("\nInterrupted by user. Exiting.")
    sys.exit(0)
except Exception as e:
    print("An unexpected error occurred:", e)
    sys.exit(1)