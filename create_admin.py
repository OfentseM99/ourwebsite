
from getpass import getpass
from db import get_db_connection
from werkzeug.security import generate_password_hash
import mysql.connector

name = input("Admin full name: ").strip()
email = input("Admin email: ").strip().lower()
password = input("Admin password: ")
confirm_password = input("Confirm admin password: ")

if not name or not email or not password:
    print("All fields are required.")

elif password != confirm_password:
    print("Passwords do not match.")

else:
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        password_hash = generate_password_hash(password)

        cursor.execute(
            """
            INSERT INTO users
            (full_name, email, password_hash, role)
            VALUES (%s, %s, %s, 'admin')
            """,
            (name, email, password_hash)
        )

        connection.commit()
        print("Administrator account created successfully!")

    except mysql.connector.IntegrityError:
        print("That email is already registered.")

    except mysql.connector.Error:
        print("Database error. Please check your connection.")

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()

