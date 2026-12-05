from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SeenCar, SentVehicle


MILEAGE_TOLERANCE_KM = 1000
PRICE_TOLERANCE_RATIO = 0.05


def is_new_car(
    db: Session,
    filter_id: int,
    encar_id: int,
) -> bool:
    existing = db.scalar(
        select(SeenCar).where(
            SeenCar.filter_id == filter_id,
            SeenCar.encar_id == encar_id,
        )
    )
    return existing is None


def mark_car_as_seen(
    db: Session,
    filter_id: int,
    encar_id: int,
) -> None:
    db.add(SeenCar(filter_id=filter_id, encar_id=encar_id))
    db.commit()


def find_duplicate_vehicle(db: Session, car):
    """
    Match a physical vehicle across different Encar listing IDs.

    Required exact fields: normalized manufacturer/model and year/month.
    Tolerances: mileage <= 1,000 km and price <= 5%.
    Badge/trim and fuel type are deliberately ignored.
    """
    # An identical Encar ID is always a duplicate, even if some parsed
    # vehicle fields changed between scans.
    same_listing = db.scalar(
        select(SentVehicle).where(SentVehicle.encar_id == car.encar_id)
    )
    if same_listing is not None:
        return same_listing

    if (
        not car.manufacturer
        or not car.model
        or car.year is None
        or car.month is None
        or car.mileage is None
        or car.price is None
        or car.price <= 0
    ):
        return None

    manufacturer = car.manufacturer.strip().casefold()
    model = car.model.strip().casefold()

    possible_matches = db.scalars(
        select(SentVehicle).where(
            SentVehicle.manufacturer == manufacturer,
            SentVehicle.model == model,
            SentVehicle.year == car.year,
            SentVehicle.month == car.month,
        )
    ).all()

    for sent in possible_matches:
        mileage_diff = abs(sent.mileage - car.mileage)
        price_diff_ratio = abs(sent.price - car.price) / max(sent.price, car.price)

        if (
            mileage_diff <= MILEAGE_TOLERANCE_KM
            and price_diff_ratio <= PRICE_TOLERANCE_RATIO
        ):
            return sent

    return None


def mark_vehicle_as_sent(db: Session, car) -> None:
    """Persist the fingerprint after successful Telegram delivery."""
    if (
        not car.manufacturer
        or not car.model
        or car.year is None
        or car.month is None
        or car.mileage is None
        or car.price is None
        or car.price <= 0
    ):
        return

    db.add(
        SentVehicle(
            encar_id=car.encar_id,
            manufacturer=car.manufacturer.strip().casefold(),
            model=car.model.strip().casefold(),
            year=car.year,
            month=car.month,
            mileage=car.mileage,
            price=car.price,
        )
    )
