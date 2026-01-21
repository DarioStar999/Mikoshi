import os
from database import engine
from models import Base

def reset_database():
    if os.path.exists("game.db"):
        os.remove("game.db")
        print("Database file deleted.")
    
    Base.metadata.create_all(bind=engine)
    print("New database created with current models.")

if __name__ == "__main__":
    reset_database()
