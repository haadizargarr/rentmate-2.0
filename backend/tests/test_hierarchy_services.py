"""Unit and service layer tests for Property & Hierarchy services."""

from __future__ import annotations

import uuid

import pytest
from app.models import Property, User
from app.models.enums import PropertyType
from app.schemas.property import (
    BedCreate,
    BuildingCreate,
    PropertyCreate,
    PropertyUpdate,
    RoomCreate,
    UnitCreate,
)
from app.services import hierarchy_service, property_service
from app.services.access import (
    AccessError,
    require_bed_access,
    require_building_access,
    require_property_access,
    require_room_access,
    require_unit_access,
)
from app.services.errors import ConflictError, DomainError, NotFoundError
from sqlalchemy.orm import Session


class TestPropertyService:
    def test_create_and_get_property(self, db: Session, owner_user: User) -> None:
        create_data = PropertyCreate(
            name="Green Oasis",
            property_type=PropertyType.APARTMENT,
            city="Pune",
        )
        prop = property_service.create_property(db, owner_user, create_data)
        assert prop.id is not None
        assert prop.owner_id == owner_user.id

        fetched = property_service.get_property(db, owner_user, prop.id)
        assert fetched.id == prop.id

    def test_list_properties_paging_and_search(
        self, db: Session, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        rows, total = property_service.list_properties(
            db, owner_user, page=1, limit=10, search="Green"
        )
        assert total >= 1
        assert any(p.name == "Green View PG" for p in rows)

    def test_update_property(
        self, db: Session, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        update_data = PropertyUpdate(description="Updated description")
        updated = property_service.update_property(db, owner_user, prop.id, update_data)
        assert updated.description == "Updated description"

    def test_archive_property_prevents_new_buildings(
        self, db: Session, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        property_service.archive_property(db, owner_user, prop.id)

        # Attempt to add building under archived property raises ConflictError
        with pytest.raises(ConflictError):
            hierarchy_service.create_building(
                db, owner_user, prop.id, BuildingCreate(name="New Block")
            )

    def test_delete_property_with_children_refused(
        self, db: Session, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        hierarchy_service.create_building(
            db, owner_user, prop.id, BuildingCreate(name="Block 1")
        )
        with pytest.raises(ConflictError):
            property_service.delete_property(db, owner_user, prop.id)

    def test_manager_assignment_validation(
        self,
        db: Session,
        owner_user: User,
        manager_user: User,
        fresh_user: User,
        owner_with_property: tuple[User, Property],
    ) -> None:
        _, prop = owner_with_property

        # Non-manager role cannot be assigned as manager -> DomainError
        with pytest.raises(DomainError):
            property_service.assign_manager(db, owner_user, prop.id, fresh_user.id)

        # Non-existent user -> NotFoundError
        with pytest.raises(NotFoundError):
            property_service.assign_manager(db, owner_user, prop.id, uuid.uuid4())

        # Valid assign and list managers
        property_service.assign_manager(db, owner_user, prop.id, manager_user.id)
        managers = property_service.list_managers(db, owner_user, prop.id)
        assert len(managers) == 1

        # Remove manager
        property_service.remove_manager(db, owner_user, prop.id, manager_user.id)
        assert len(property_service.list_managers(db, owner_user, prop.id)) == 0


class TestHierarchyStructures:
    def test_apartment_hierarchy(
        self, db: Session, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        """Property → Unit → Room structure."""
        _, prop = owner_with_property

        # Create Unit 101
        unit = hierarchy_service.create_unit(
            db, owner_user, prop.id, UnitCreate(number="101", floor="1")
        )
        assert unit.property_id == prop.id

        # Create Room inside Unit 101
        room = hierarchy_service.create_room(
            db,
            owner_user,
            prop.id,
            RoomCreate(number="BedRoom 1", capacity=2),
            unit_id=unit.id,
        )
        assert room.unit_id == unit.id
        assert room.building_id is None

        # Fetch tree and verify structure
        tree = hierarchy_service.get_property_tree(db, owner_user, prop.id)
        assert len(tree["units"]) == 1
        assert len(tree["units"][0]["rooms"]) == 1

    def test_pg_hostel_hierarchy(
        self, db: Session, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        """Property → Building → Room → Bed structure."""
        _, prop = owner_with_property

        # Create Building
        bldg = hierarchy_service.create_building(
            db, owner_user, prop.id, BuildingCreate(name="Floor 1")
        )

        # Create Room under Building
        room = hierarchy_service.create_room(
            db,
            owner_user,
            prop.id,
            RoomCreate(number="101", capacity=2),
            building_id=bldg.id,
        )

        # Create Beds inside Room
        bed1 = hierarchy_service.create_bed(
            db, owner_user, room.id, BedCreate(number="B1")
        )
        bed2 = hierarchy_service.create_bed(
            db, owner_user, room.id, BedCreate(number="B2")
        )

        assert bed1.room_id == room.id
        assert bed2.room_id == room.id

        # Fetch tree
        tree = hierarchy_service.get_property_tree(db, owner_user, prop.id)
        assert len(tree["buildings"]) == 1
        assert len(tree["buildings"][0]["rooms"]) == 1
        assert len(tree["buildings"][0]["rooms"][0]["beds"]) == 2

    def test_house_hierarchy(
        self, db: Session, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        """Property → Room structure."""
        _, prop = owner_with_property

        room = hierarchy_service.create_room(
            db, owner_user, prop.id, RoomCreate(number="Hall", capacity=4)
        )
        assert room.building_id is None
        assert room.unit_id is None

        tree = hierarchy_service.get_property_tree(db, owner_user, prop.id)
        assert len(tree["rooms"]) == 1

    def test_duplicate_building_and_unit_prevention(
        self, db: Session, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property

        # Create Unit 1
        hierarchy_service.create_unit(db, owner_user, prop.id, UnitCreate(number="U1"))

        # Duplicate Unit number raises ConflictError
        with pytest.raises(ConflictError):
            hierarchy_service.create_unit(db, owner_user, prop.id, UnitCreate(number="U1"))

    def test_building_and_unit_deletion_with_children_refused(
        self, db: Session, owner_user: User, owner_with_property: tuple[User, Property]
    ) -> None:
        _, prop = owner_with_property
        bldg = hierarchy_service.create_building(
            db, owner_user, prop.id, BuildingCreate(name="B1")
        )
        hierarchy_service.create_room(
            db, owner_user, prop.id, RoomCreate(number="101"), building_id=bldg.id
        )

        with pytest.raises(ConflictError):
            hierarchy_service.delete_building(db, owner_user, bldg.id)


class TestAccessAndSecurityService:
    def test_require_access_not_found(self, db: Session, owner_user: User) -> None:
        random_id = uuid.uuid4()

        with pytest.raises(AccessError):
            require_property_access(random_id, owner_user, db)

        with pytest.raises(AccessError):
            require_building_access(random_id, owner_user, db)

        with pytest.raises(AccessError):
            require_unit_access(random_id, owner_user, db)

        with pytest.raises(AccessError):
            require_room_access(random_id, owner_user, db)

        with pytest.raises(AccessError):
            require_bed_access(random_id, owner_user, db)
