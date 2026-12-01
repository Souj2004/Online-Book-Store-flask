
from database import get_connection

conn = get_connection()

books = [
    ("Python Programming", "Reema Thareja", "Programming", 450, 10, "python.jpg"),
    ("Clean Code", "Robert C. Martin", "Programming", 650, 8, "clean_code.jpg"),
    ("The Alchemist", "Paulo Coelho", "Fiction", 300, 15, "alchemist.jpg"),
    ("Atomic Habits", "James Clear", "Self Help", 399, 12, "atomic_habits.jpg"),
    ("Deep Work", "Cal Newport", "Productivity", 350, 7, "deep_work.jpg")
]

conn.executemany("""
    INSERT INTO books (title, author, category, price, stock, image)
    VALUES (?, ?, ?, ?, ?, ?)
""", books)

conn.commit()
conn.close()

print("Books inserted successfully!")
