import sqlite3

def create_sqlite_database():
    
    connection=sqlite3.connect("company.db")
    
    cursor=connection.cursor()
    
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS employees (
            employee_id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            department TEXT,
            salary INTEGER,
            age INTEGER
        )
    """)
    
    cursor.execute("SELECT COUNT(*) FROM employees")
    
    if cursor.fetchone()[0]==0:
        
        employees = [
            ("Ali", "IT", 50000, 24),
            ("John", "HR", 40000, 26),
            ("David", "IT", 70000, 28),
            ("Sarah", "Finance", 60000, 25),
            ("Rahul", "Marketing", 35000, 23),
            ("Aman", "IT", 80000, 30),
            ("Priya", "HR", 45000, 27)
        ]

        cursor.executemany("""
            INSERT INTO employees (name, department, salary, age)
            VALUES (?, ?, ?, ?)
        """, employees)
        
    connection.commit()
    connection.close()
    
    
if __name__=="__main__":
    create_sqlite_database()
    print("SQLite database created successfully!")
        