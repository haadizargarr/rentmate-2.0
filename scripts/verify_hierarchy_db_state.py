"""Read-only check of rentmate_dev database state to verify zero record loss."""

import os
import sys

# Ensure backend in path
sys.path.insert(0, os.path.abspath("backend"))

from app.core.database import SessionLocal
from app.models import Bed, Building, Property, Room, Unit, User

db = SessionLocal()
try:
    props = db.query(Property).all()
    bldgs = db.query(Building).all()
    units = db.query(Unit).all()
    rooms = db.query(Room).all()
    beds = db.query(Bed).all()
    users = db.query(User).all()

    print("=== Database State Confirmation (rentmate_dev) ===")
    print(f"Users: {len(users)}")
    print(f"Properties: {len(props)}")
    print(f"Buildings: {len(bldgs)}")
    print(f"Units: {len(units)}")
    print(f"Rooms: {len(rooms)}")
    print(f"Beds: {len(beds)}")
    print("==================================================")
    for p in props:
        print(f"Property: {p.id} | Name: '{p.name}' | Status: {p.status}")
    for u in units:
        print(f"Unit: {u.id} | Number: '{u.number}' | Name: '{u.name}' | Floor: '{u.floor}'")
    for r in rooms:
        print(f"Room: {r.id} | Number: '{r.number}' | Name: '{r.name}' | Type: {r.room_type}")
    for b in beds:
        print(f"Bed: {b.id} | Number: '{b.number}' | Type: '{b.bed_type}'")
finally:
    db.close()
