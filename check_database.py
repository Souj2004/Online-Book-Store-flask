
import sqlite3
import os
import database

print("Database file:", database.__file__)

# Create all database tables
database.create_tables()

# Connect to the database
conn = sqlite3.connect("bookstore.db")

# Display all available tables
tables = conn.execute(
    "SELECT name FROM sqlite_master WHERE type='table'"
).fetchall()

print("Available tables:")
for table in tables:
    print(table[0])

conn.close()
