from database import get_connection
from werkzeug.security import generate_password_hash
from getpass import getpass
username = "admin"

password = getpass("Enter your new admin password: ")
confirm_password = getpass("Confirm your new admin password: ")

if password != confirm_password:
    print("Passwords do not match!")
else:
    conn = get_connection()

    password_hash = generate_password_hash(password)

    result = conn.execute(
        "UPDATE admins SET password_hash = ? WHERE username = ?",
        (password_hash, username)
    )

    if result.rowcount == 0:
        conn.execute(
            "INSERT INTO admins (username, password_hash) VALUES (?, ?)",
            (username, password_hash)
        )

    conn.commit()
    conn.close()

    print("Admin password updated successfully!")
