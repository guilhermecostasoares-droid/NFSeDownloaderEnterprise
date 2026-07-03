from app.database import Database

db1 = Database()

db2 = Database()

print(id(db1))

print(id(db2))

print(db1 is db2)