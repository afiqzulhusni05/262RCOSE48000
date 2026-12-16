"""The itinerary for a booking: stops, comments, approvals and progress during the trip.

The tourist and the guide of a booking can both read and edit it; anyone else gets
404, the same as a missing itinerary. A self-guided itinerary plans one city of a trip
without a booking: only its tourist sees it, and it has no payment, approval or guide check. Changing a stop withdraws both approvals,
because they only covered the plan as it was. Marking progress is not a change
to the plan, so it keeps them.
"""

import datetime as dt

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.enums import BookingStatus, EditedBy, MobilityLevel
from app.ai_draft_worker import fill_with_ai_draft
from app.itinerary_rules import HAS_ITINERARY, PLANNING, approval_problem, date_problem, status_for_approvals, time_problem
from app.models import Booking, Guide, Itinerary, ItineraryComment, ItineraryItem, Tourist, Trip, TripSegment, User, UserRole
from app.routers.bookings import get_my_booking, to_read
from app.schemas.itineraries import (
    CommentCreate,
    CommentRead,
    ItemIn,
    ItemRead,
    ItemUpdate,
    ItineraryCreate,
    ItineraryRead,
    ItinerarySummary,
    ProgressUpdate,
    SelfGuidedCreate,
)
from app.schemas.booking import TouristBrief

router = APIRouter(prefix="/api/v1/itineraries", tags=["itineraries"])


# ---------- Helpers ----------


def side(user: User) -> str:
    return "TOURIST" if user.role == UserRole.TOURIST else "GUIDE"


def plan_of(db: Session, itinerary: Itinerary) -> tuple[TripSegment, Trip, Tourist]:
    """The trip city, trip and tourist an itinerary plans, with or without a booking."""
    if itinerary.booking_id is not None:
        segment = db.get(TripSegment, db.get(Booking, itinerary.booking_id).segment_id)
    else:
        segment = db.get(TripSegment, itinerary.segment_id)
    trip = db.get(Trip, segment.trip_id)
    return segment, trip, db.get(Tourist, trip.tourist_id)


def get_my_itinerary(db: Session, user: User, itinerary_id: int) -> tuple[Itinerary, Booking | None]:
    """The itinerary and its booking (None when self-guided). 404 unless the user is part of it."""
    itinerary = db.get(Itinerary, itinerary_id)
    if itinerary is None:
        raise HTTPException(status_code=404, detail="Itinerary not found")
    if itinerary.booking_id is None:  # self-guided: only its tourist
        _, _, tourist = plan_of(db, itinerary)
        if tourist.user_id != user.id:
            raise HTTPException(status_code=404, detail="Itinerary not found")
        return itinerary, None
    booking = get_my_booking(db, user, itinerary.booking_id)  # 404 unless the user is its tourist or guide
    return itinerary, booking


def plan_dates(db: Session, itinerary: Itinerary, booking: Booking | None):
    """The days a stop must fall in: the booking's (which can be part of a city), or the city's."""
    if booking is not None:
        return booking.start_date, booking.end_date
    segment, _, _ = plan_of(db, itinerary)
    return segment.start_date, segment.end_date


def tourist_brief(db: Session, tourist: Tourist) -> TouristBrief:
    user = db.get(User, tourist.user_id)
    return TouristBrief(
        id=tourist.id, full_name=user.full_name, photo_url=user.photo_url, nationality=tourist.nationality,
        preferred_language=tourist.preferred_language, mobility_level=tourist.mobility_level,
        languages=list(tourist.languages or []), dietary=list(tourist.dietary or []), dietary_notes=tourist.dietary_notes,
        religious_needs=tourist.religious_needs, special_requests=tourist.special_requests,
    )


def get_item(db: Session, itinerary: Itinerary, item_id: int) -> ItineraryItem:
    item = db.get(ItineraryItem, item_id)
    if item is None or item.itinerary_id != itinerary.id:
        raise HTTPException(status_code=404, detail="Stop not found")
    return item


def check_editable(booking: Booking | None):
    if booking is not None and booking.status not in PLANNING:  # a self-guided plan can always change
        raise HTTPException(status_code=409, detail=f"This booking is {booking.status.value}, so its plan can't change")


def plan_changed(itinerary: Itinerary, booking: Booking | None):
    """Approvals only cover the plan as it was."""
    itinerary.approved_by_tourist = itinerary.approved_by_guide = False
    if booking is not None:
        booking.status = BookingStatus.ITINERARY_DRAFT


def read(db: Session, itinerary: Itinerary, booking: Booking | None, user: User) -> ItineraryRead:
    items = db.scalars(
        select(ItineraryItem)
        .where(ItineraryItem.itinerary_id == itinerary.id)
        .order_by(ItineraryItem.date, ItineraryItem.start_time, ItineraryItem.id)
    )
    comments = db.execute(
        select(ItineraryComment, User)
        .join(User, User.id == ItineraryComment.author_id)
        .where(ItineraryComment.itinerary_id == itinerary.id)
        .order_by(ItineraryComment.created_at, ItineraryComment.id)
    ).all()
    if booking is not None:
        b = to_read(db, booking)
        head = dict(
            booking_id=booking.id, booking_status=booking.status, paid_at=booking.paid_at, segment_id=booking.segment_id,
            trip_id=b.trip_id, region=b.region,
            start_date=b.start_date, end_date=b.end_date, group_size=b.group_size, tourist=b.tourist, guide=b.guide,
        )
    else:
        segment, trip, tourist = plan_of(db, itinerary)
        head = dict(
            booking_id=None, booking_status=None, self_guided=True, paid_at=None, segment_id=segment.id,
            trip_id=trip.id, region=segment.region,
            start_date=segment.start_date, end_date=segment.end_date, group_size=segment.group_size,
            tourist=tourist_brief(db, tourist), guide=None,
        )
    return ItineraryRead(
        id=itinerary.id, **head,
        you_are=side(user), accessibility_review=itinerary.needs_accessibility_check,
        approved_by_tourist=itinerary.approved_by_tourist, approved_by_guide=itinerary.approved_by_guide,
        created_at=itinerary.created_at,
        items=[ItemRead.model_validate(i, from_attributes=True) for i in items],
        comments=[
            CommentRead(id=c.id, item_id=c.item_id, author=side(u), author_name=u.full_name, body=c.body, created_at=c.created_at)
            for c, u in comments
        ],
    )


def read_and_release(db: Session, itinerary: Itinerary, booking: Booking | None, user: User) -> ItineraryRead:
    """Like read(), then gives the database connection back straight away.

    The AI draft runs in the background after this response, and this request's
    session would otherwise stay open (idle in a transaction) until it finishes,
    which can be minutes. Neon closes such connections, so release it now.
    (Ported from afiqzulhusni05's PR #6.)"""
    result = read(db, itinerary, booking, user)
    db.close()
    return result


# ---------- Endpoints ----------


@router.get("", response_model=list[ItinerarySummary])
def list_my_itineraries(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """A tourist's itineraries, or the itineraries of a guide's bookings."""
    query = (
        select(Itinerary, Booking)
        .join(Booking, Booking.id == Itinerary.booking_id)
        .join(TripSegment, TripSegment.id == Booking.segment_id)
        .join(Trip, Trip.id == TripSegment.trip_id)
    )
    tourist = db.scalar(select(Tourist).where(Tourist.user_id == user.id))
    guide = db.scalar(select(Guide).where(Guide.user_id == user.id))
    if tourist is not None:
        query = query.where(Trip.tourist_id == tourist.id)
    elif guide is not None:
        query = query.where(Booking.guide_id == guide.id)
    else:
        return []
    out = []
    for itinerary, booking in db.execute(query.order_by(Booking.start_date.desc())).all():
        b = to_read(db, booking)
        stops = db.query(ItineraryItem).filter(ItineraryItem.itinerary_id == itinerary.id).count()
        out.append(ItinerarySummary(
            id=itinerary.id, booking_id=booking.id, segment_id=booking.segment_id, trip_id=b.trip_id, region=b.region,
            start_date=b.start_date, end_date=b.end_date, tourist_name=b.tourist.full_name, guide_name=b.guide.full_name,
            stops=stops, approved_by_tourist=itinerary.approved_by_tourist, approved_by_guide=itinerary.approved_by_guide,
        ))
    if tourist is not None:  # and the cities the tourist plans on their own
        user_name = user.full_name
        solo = (
            select(Itinerary, TripSegment)
            .join(TripSegment, TripSegment.id == Itinerary.segment_id)
            .join(Trip, Trip.id == TripSegment.trip_id)
            .where(Trip.tourist_id == tourist.id)
        )
        for itinerary, segment in db.execute(solo).all():
            stops = db.query(ItineraryItem).filter(ItineraryItem.itinerary_id == itinerary.id).count()
            out.append(ItinerarySummary(
                id=itinerary.id, booking_id=None, self_guided=True, segment_id=segment.id, trip_id=segment.trip_id,
                region=segment.region,
                start_date=segment.start_date, end_date=segment.end_date, tourist_name=user_name, guide_name="",
                stops=stops, approved_by_tourist=itinerary.approved_by_tourist, approved_by_guide=itinerary.approved_by_guide,
            ))
        out.sort(key=lambda x: x.start_date, reverse=True)
    return out


@router.post("/self-guided", response_model=ItineraryRead)
def open_self_guided(
    data: SelfGuidedCreate, background: BackgroundTasks,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Plan one city of the tourist's trip without a guide. Created the first time it is opened, then the AI's
    first draft is added in the background, as for a booking. Refused while the city has a guide booked."""
    segment = db.get(TripSegment, data.segment_id)
    trip = db.get(Trip, segment.trip_id) if segment else None
    tourist = db.get(Tourist, trip.tourist_id) if trip else None
    if tourist is None or tourist.user_id != user.id:
        raise HTTPException(status_code=404, detail="Trip city not found")
    itinerary = db.scalar(select(Itinerary).where(Itinerary.segment_id == segment.id))
    if itinerary is None:
        booked = db.scalar(select(Booking.id).where(
            Booking.segment_id == segment.id,
            Booking.status.in_((BookingStatus.REQUESTED, *HAS_ITINERARY)),
        ).limit(1))
        if booked is not None:
            raise HTTPException(status_code=409, detail="This city already has a guide booked or asked")
        itinerary = Itinerary(segment_id=segment.id, needs_accessibility_check=False,
                              approved_by_tourist=False, approved_by_guide=False)
        db.add(itinerary)
        try:
            db.commit()
        except IntegrityError:  # opened twice at the same moment
            db.rollback()
            itinerary = db.scalar(select(Itinerary).where(Itinerary.segment_id == segment.id))
        else:
            db.refresh(itinerary)
            background.add_task(fill_with_ai_draft, itinerary.id)
    return read_and_release(db, itinerary, None, user)


@router.post("", response_model=ItineraryRead)
def open_itinerary(
    data: ItineraryCreate, background: BackgroundTasks,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """The itinerary for an accepted booking, created the first time either side opens it.
    It starts empty; the AI's first draft is added in the background a little later
    (see app/ai_draft_worker.py), so this answers straight away."""
    booking = get_my_booking(db, user, data.booking_id)
    itinerary = db.scalar(select(Itinerary).where(Itinerary.booking_id == booking.id))
    if itinerary is None:
        if booking.status not in HAS_ITINERARY:
            raise HTTPException(status_code=409, detail="The guide hasn't accepted this booking yet")
        segment = db.get(TripSegment, booking.segment_id)
        trip = db.get(Trip, segment.trip_id)
        tourist = db.get(Tourist, trip.tourist_id)
        itinerary = Itinerary(
            booking_id=booking.id,
            needs_accessibility_check=tourist.mobility_level != MobilityLevel.NORMAL,
            approved_by_tourist=False, approved_by_guide=False,
        )
        db.add(itinerary)

        if booking.status == BookingStatus.ACCEPTED:
            booking.status = BookingStatus.ITINERARY_DRAFT
        try:
            db.commit()
        except IntegrityError:
            # Both sides opened it at the same moment and the other request created it first
            db.rollback()
            itinerary = db.scalar(select(Itinerary).where(Itinerary.booking_id == booking.id))
            db.refresh(booking)
        else:
            db.refresh(itinerary)
            background.add_task(fill_with_ai_draft, itinerary.id)
    return read_and_release(db, itinerary, booking, user)


@router.post("/{itinerary_id}/ai-draft", response_model=ItineraryRead, status_code=202)
def request_ai_draft(
    itinerary_id: int, background: BackgroundTasks,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Ask the AI for a first draft again, for example after it was too busy the first time.
    Only for an itinerary that still has no stops; the stops appear a little later."""
    itinerary, booking = get_my_itinerary(db, user, itinerary_id)
    check_editable(booking)
    has_stops = db.scalar(select(ItineraryItem.id).where(ItineraryItem.itinerary_id == itinerary.id))
    if has_stops is not None:
        raise HTTPException(status_code=409, detail="This itinerary already has stops")
    background.add_task(fill_with_ai_draft, itinerary.id)
    return read_and_release(db, itinerary, booking, user)


@router.get("/{itinerary_id}", response_model=ItineraryRead)
def read_itinerary(itinerary_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    itinerary, booking = get_my_itinerary(db, user, itinerary_id)
    return read(db, itinerary, booking, user)


@router.post("/{itinerary_id}/items", response_model=ItineraryRead, status_code=201)
def add_item(itinerary_id: int, data: ItemIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    itinerary, booking = get_my_itinerary(db, user, itinerary_id)
    check_editable(booking)
    problem = date_problem(data.date, *plan_dates(db, itinerary, booking))
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    db.add(ItineraryItem(
        itinerary_id=itinerary.id, **data.model_dump(),
        edited_by=EditedBy(side(user)),
        # a stop the tourist adds needs the guide's on-site check when the tourist has mobility needs
        needs_accessibility_check=itinerary.needs_accessibility_check and user.role == UserRole.TOURIST,
    ))
    plan_changed(itinerary, booking)
    db.commit()
    return read(db, itinerary, booking, user)


@router.patch("/{itinerary_id}/items/{item_id}", response_model=ItineraryRead)
def update_item(
    itinerary_id: int, item_id: int, data: ItemUpdate,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    itinerary, booking = get_my_itinerary(db, user, itinerary_id)
    check_editable(booking)
    item = get_item(db, itinerary, item_id)
    changes = data.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(item, key, value)
    if "place_name" in changes and not {"latitude", "longitude"} & changes.keys():
        item.latitude = item.longitude = None  # renamed without a new position: the old pin would be wrong
    problem = date_problem(item.date, *plan_dates(db, itinerary, booking)) or time_problem(item.start_time, item.end_time)
    if problem:
        raise HTTPException(status_code=422, detail=problem)
    if changes:
        item.edited_by = EditedBy(side(user))
        if "place_name" in changes and itinerary.needs_accessibility_check and user.role == UserRole.TOURIST:
            item.needs_accessibility_check = True
        plan_changed(itinerary, booking)
    db.commit()
    return read(db, itinerary, booking, user)


@router.delete("/{itinerary_id}/items/{item_id}", response_model=ItineraryRead)
def delete_item(itinerary_id: int, item_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    itinerary, booking = get_my_itinerary(db, user, itinerary_id)
    check_editable(booking)
    db.delete(get_item(db, itinerary, item_id))
    plan_changed(itinerary, booking)
    db.commit()
    return read(db, itinerary, booking, user)


@router.put("/{itinerary_id}/items/{item_id}/progress", response_model=ItineraryRead)
def set_progress(
    itinerary_id: int, item_id: int, data: ProgressUpdate,
    user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """Where the tourist is with one stop. Not a change to the plan, so approvals stay."""
    itinerary, booking = get_my_itinerary(db, user, itinerary_id)
    item = get_item(db, itinerary, item_id)
    if data.progress == "ON_THE_WAY":  # you can only be heading to one place
        for other in db.scalars(select(ItineraryItem).where(
            ItineraryItem.itinerary_id == itinerary.id, ItineraryItem.progress == "ON_THE_WAY"
        )):
            other.progress = "UPCOMING"
    item.progress = data.progress
    db.commit()
    return read(db, itinerary, booking, user)


@router.post("/{itinerary_id}/items/{item_id}/check", response_model=ItineraryRead)
def confirm_accessibility(
    itinerary_id: int, item_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """The guide confirms a stop works for how the tourist gets around."""
    itinerary, booking = get_my_itinerary(db, user, itinerary_id)
    if user.role != UserRole.GUIDE or booking is None:
        raise HTTPException(status_code=403, detail="Only the guide can confirm accessibility")
    get_item(db, itinerary, item_id).needs_accessibility_check = False
    db.commit()
    return read(db, itinerary, booking, user)


@router.post("/{itinerary_id}/comments", response_model=ItineraryRead, status_code=201)
def add_comment(
    itinerary_id: int, data: CommentCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    """A comment on one stop, or (without item_id) a message about the whole itinerary."""
    itinerary, booking = get_my_itinerary(db, user, itinerary_id)
    if data.item_id is not None:
        get_item(db, itinerary, data.item_id)
    db.add(ItineraryComment(itinerary_id=itinerary.id, item_id=data.item_id, author_id=user.id, body=data.body))
    db.commit()
    return read(db, itinerary, booking, user)


@router.post("/{itinerary_id}/approve", response_model=ItineraryRead)
def approve(itinerary_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Each side approves the plan as it is. When both have, the booking is confirmed; the tourist pays first."""
    itinerary, booking = get_my_itinerary(db, user, itinerary_id)
    if booking is None:
        raise HTTPException(status_code=409, detail="A self-guided plan needs no approval")
    check_editable(booking)
    problem = approval_problem(user.role != UserRole.GUIDE, booking.paid_at is not None)
    if problem:
        raise HTTPException(status_code=409, detail=problem)
    if user.role == UserRole.GUIDE:
        open_checks = db.scalar(select(ItineraryItem.id).where(
            ItineraryItem.itinerary_id == itinerary.id, ItineraryItem.needs_accessibility_check.is_(True)
        ))
        if open_checks is not None:
            raise HTTPException(status_code=409, detail="Some stops still need your accessibility check")
        itinerary.approved_by_guide = True
    else:
        itinerary.approved_by_tourist = True
    booking.status = status_for_approvals(itinerary.approved_by_tourist, itinerary.approved_by_guide)
    db.commit()
    return read(db, itinerary, booking, user)
