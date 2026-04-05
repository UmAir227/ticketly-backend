
# main.py
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr
from typing import Optional, List
import psycopg2
import psycopg2.extras
from datetime import date, time, datetime
from decimal import Decimal

# ─────────────────────────────────────────
#  DATABASE CONNECTION
# ─────────────────────────────────────────
def get_db():
    conn = psycopg2.connect(
        host="localhost",
        database="ticketly_database",
        user="postgres",
        password="12345"   # <-- apna password yahan likho
    )
    conn.autocommit = True
    try:
        yield conn
    finally:
        conn.close()

# ─────────────────────────────────────────
#  FASTAPI APP
# ─────────────────────────────────────────
app = FastAPI(
    title="Ticketly.pk API",
    description="""
## 🎟️ Ticketly.pk — Backend API

Pakistan ka professional events & ticketing platform.

### Features:
- 👤 User management
- 🎪 Event listing & management
- 🎫 Ticket types & issuance
- 📋 Booking system
- 💳 Payment tracking
- ⭐ Reviews & ratings
- 🔔 Notifications
- 🏟️ Venues & Organizers
- 🏷️ Promo codes
    """,
    version="1.0.0",
    contact={
        "name": "Ticketly.pk Dev Team",
        "email": "dev@ticketly.pk"
    }
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────
#  PYDANTIC MODELS
# ─────────────────────────────────────────

class UserCreate(BaseModel):
    full_name: str
    email: str
    phone: Optional[str] = None
    password_hash: str
    role: Optional[str] = "user"

class EventCreate(BaseModel):
    title: str
    description: Optional[str] = None
    category_id: Optional[int] = None
    venue_id: Optional[int] = None
    organizer_id: Optional[int] = None
    event_date: str
    start_time: str
    end_time: Optional[str] = None
    status: Optional[str] = "upcoming"

class TicketTypeCreate(BaseModel):
    event_id: int
    name: str
    price: float
    total_quantity: int
    remaining_quantity: int
    description: Optional[str] = None

class BookingCreate(BaseModel):
    user_id: int
    event_id: int
    ticket_type_id: int
    quantity: int
    total_price: float
    promo_code_id: Optional[int] = None
    status: Optional[str] = "pending"

class ReviewCreate(BaseModel):
    user_id: int
    event_id: int
    rating: int
    comment: Optional[str] = None

class NotificationCreate(BaseModel):
    user_id: int
    title: str
    message: str
    type: Optional[str] = "general"

class VenueCreate(BaseModel):
    name: str
    city: str
    address: str
    capacity: int

class OrganizerCreate(BaseModel):
    name: str
    email: str
    phone: Optional[str] = None
    company: Optional[str] = None

class PromoCodeCreate(BaseModel):
    code: str
    discount_percent: int
    max_uses: int
    event_id: Optional[int] = None
    expires_at: Optional[str] = None

class PaymentCreate(BaseModel):
    booking_id: int
    user_id: int
    amount: float
    method: str
    transaction_id: Optional[str] = None

# ─────────────────────────────────────────
#  HELPER
# ─────────────────────────────────────────
def rows_to_list(cursor):
    columns = [desc[0] for desc in cursor.description]
    results = []
    for row in cursor.fetchall():
        results.append(dict(zip(columns, [
            str(v) if isinstance(v, (Decimal, date, time, datetime)) else v
            for v in row
        ])))
    return results

# ─────────────────────────────────────────
#  ROOT
# ─────────────────────────────────────────
@app.get("/", tags=["Root"])
def root():
    return {
        "message": "🎟️ Welcome to Ticketly.pk API",
        "version": "1.0.0",
        "docs": "/docs",
        "status": "running"
    }

# ═══════════════════════════════════════════
#  USERS
# ═══════════════════════════════════════════
@app.get("/users", tags=["Users"])
def get_users(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT id, full_name, email, phone, role, is_active, created_at FROM users ORDER BY id")
    return rows_to_list(cur)

@app.get("/users/{user_id}", tags=["Users"])
def get_user(user_id: int, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT id, full_name, email, phone, role, is_active, created_at FROM users WHERE id = %s", (user_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="User not found")
    columns = [desc[0] for desc in cur.description]
    return dict(zip(columns, row))

@app.post("/users", tags=["Users"], status_code=201)
def create_user(user: UserCreate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        "INSERT INTO users (full_name, email, phone, password_hash, role) VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (user.full_name, user.email, user.phone, user.password_hash, user.role)
    )
    new_id = cur.fetchone()[0]
    return {"message": "User created", "id": new_id}

# ═══════════════════════════════════════════
#  EVENTS
# ═══════════════════════════════════════════
@app.get("/events", tags=["Events"])
def get_events(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("""
        SELECT e.id, e.title, e.description, e.event_date, e.start_time, e.end_time, e.status,
               c.name as category, v.name as venue, v.city, o.name as organizer
        FROM events e
        LEFT JOIN categories c ON e.category_id = c.id
        LEFT JOIN venues v ON e.venue_id = v.id
        LEFT JOIN organizers o ON e.organizer_id = o.id
        ORDER BY e.event_date
    """)
    return rows_to_list(cur)

@app.get("/events/{event_id}", tags=["Events"])
def get_event(event_id: int, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("""
        SELECT e.*, c.name as category, v.name as venue, v.city, o.name as organizer
        FROM events e
        LEFT JOIN categories c ON e.category_id = c.id
        LEFT JOIN venues v ON e.venue_id = v.id
        LEFT JOIN organizers o ON e.organizer_id = o.id
        WHERE e.id = %s
    """, (event_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Event not found")
    columns = [desc[0] for desc in cur.description]
    return dict(zip(columns, [str(v) if isinstance(v, (Decimal, date, time, datetime)) else v for v in row]))

@app.post("/events", tags=["Events"], status_code=201)
def create_event(event: EventCreate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        """INSERT INTO events (title, description, category_id, venue_id, organizer_id,
           event_date, start_time, end_time, status)
           VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (event.title, event.description, event.category_id, event.venue_id,
         event.organizer_id, event.event_date, event.start_time, event.end_time, event.status)
    )
    new_id = cur.fetchone()[0]
    return {"message": "Event created", "id": new_id}

# ═══════════════════════════════════════════
#  TICKET TYPES
# ═══════════════════════════════════════════
@app.get("/tickets", tags=["Tickets"])
def get_ticket_types(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("""
        SELECT tt.*, e.title as event_title
        FROM ticket_types tt
        LEFT JOIN events e ON tt.event_id = e.id
        ORDER BY tt.id
    """)
    return rows_to_list(cur)

@app.get("/tickets/{ticket_id}", tags=["Tickets"])
def get_ticket_type(ticket_id: int, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT * FROM ticket_types WHERE id = %s", (ticket_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Ticket type not found")
    columns = [desc[0] for desc in cur.description]
    return dict(zip(columns, [str(v) if isinstance(v, Decimal) else v for v in row]))

@app.post("/tickets", tags=["Tickets"], status_code=201)
def create_ticket_type(ticket: TicketTypeCreate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        """INSERT INTO ticket_types (event_id, name, price, total_quantity, remaining_quantity, description)
           VALUES (%s, %s, %s, %s, %s, %s) RETURNING id""",
        (ticket.event_id, ticket.name, ticket.price, ticket.total_quantity,
         ticket.remaining_quantity, ticket.description)
    )
    new_id = cur.fetchone()[0]
    return {"message": "Ticket type created", "id": new_id}

# ═══════════════════════════════════════════
#  BOOKINGS
# ═══════════════════════════════════════════
@app.get("/bookings", tags=["Bookings"])
def get_bookings(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("""
        SELECT b.id, b.quantity, b.total_price, b.status, b.booked_at,
               u.full_name as user_name, u.email as user_email,
               e.title as event_title,
               tt.name as ticket_type
        FROM bookings b
        LEFT JOIN users u ON b.user_id = u.id
        LEFT JOIN events e ON b.event_id = e.id
        LEFT JOIN ticket_types tt ON b.ticket_type_id = tt.id
        ORDER BY b.booked_at DESC
    """)
    return rows_to_list(cur)

@app.get("/bookings/{booking_id}", tags=["Bookings"])
def get_booking(booking_id: int, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT * FROM bookings WHERE id = %s", (booking_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Booking not found")
    columns = [desc[0] for desc in cur.description]
    return dict(zip(columns, [str(v) if isinstance(v, (Decimal, datetime)) else v for v in row]))

@app.post("/bookings", tags=["Bookings"], status_code=201)
def create_booking(booking: BookingCreate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        """INSERT INTO bookings (user_id, event_id, ticket_type_id, quantity, total_price, promo_code_id, status)
           VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id""",
        (booking.user_id, booking.event_id, booking.ticket_type_id,
         booking.quantity, booking.total_price, booking.promo_code_id, booking.status)
    )
    new_id = cur.fetchone()[0]
    return {"message": "Booking created", "id": new_id}

# ═══════════════════════════════════════════
#  PAYMENTS
# ═══════════════════════════════════════════
@app.get("/payments", tags=["Payments"])
def get_payments(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("""
        SELECT p.id, p.amount, p.method, p.status, p.transaction_id, p.paid_at,
               u.full_name as user_name,
               b.id as booking_id
        FROM payments p
        LEFT JOIN users u ON p.user_id = u.id
        LEFT JOIN bookings b ON p.booking_id = b.id
        ORDER BY p.paid_at DESC
    """)
    return rows_to_list(cur)

@app.get("/payments/{payment_id}", tags=["Payments"])
def get_payment(payment_id: int, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT * FROM payments WHERE id = %s", (payment_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Payment not found")
    columns = [desc[0] for desc in cur.description]
    return dict(zip(columns, [str(v) if isinstance(v, (Decimal, datetime)) else v for v in row]))

@app.post("/payments", tags=["Payments"], status_code=201)
def create_payment(payment: PaymentCreate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        """INSERT INTO payments (booking_id, user_id, amount, method, status, transaction_id)
           VALUES (%s, %s, %s, %s, 'pending', %s) RETURNING id""",
        (payment.booking_id, payment.user_id, payment.amount, payment.method, payment.transaction_id)
    )
    new_id = cur.fetchone()[0]
    return {"message": "Payment recorded", "id": new_id}

# ═══════════════════════════════════════════
#  REVIEWS
# ═══════════════════════════════════════════
@app.get("/reviews", tags=["Reviews"])
def get_reviews(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("""
        SELECT r.id, r.rating, r.comment, r.created_at,
               u.full_name as user_name,
               e.title as event_title
        FROM reviews r
        LEFT JOIN users u ON r.user_id = u.id
        LEFT JOIN events e ON r.event_id = e.id
        ORDER BY r.created_at DESC
    """)
    return rows_to_list(cur)

@app.get("/reviews/{review_id}", tags=["Reviews"])
def get_review(review_id: int, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT * FROM reviews WHERE id = %s", (review_id,))
    row = cur.fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Review not found")
    columns = [desc[0] for desc in cur.description]
    return dict(zip(columns, [str(v) if isinstance(v, datetime) else v for v in row]))

@app.post("/reviews", tags=["Reviews"], status_code=201)
def create_review(review: ReviewCreate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        "INSERT INTO reviews (user_id, event_id, rating, comment) VALUES (%s, %s, %s, %s) RETURNING id",
        (review.user_id, review.event_id, review.rating, review.comment)
    )
    new_id = cur.fetchone()[0]
    return {"message": "Review submitted", "id": new_id}

# ═══════════════════════════════════════════
#  NOTIFICATIONS
# ═══════════════════════════════════════════
@app.get("/notifications", tags=["Notifications"])
def get_notifications(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("""
        SELECT n.id, n.title, n.message, n.type, n.is_read, n.created_at,
               u.full_name as user_name
        FROM notifications n
        LEFT JOIN users u ON n.user_id = u.id
        ORDER BY n.created_at DESC
    """)
    return rows_to_list(cur)

@app.post("/notifications", tags=["Notifications"], status_code=201)
def create_notification(notif: NotificationCreate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        "INSERT INTO notifications (user_id, title, message, type) VALUES (%s, %s, %s, %s) RETURNING id",
        (notif.user_id, notif.title, notif.message, notif.type)
    )
    new_id = cur.fetchone()[0]
    return {"message": "Notification sent", "id": new_id}

# ═══════════════════════════════════════════
#  VENUES
# ═══════════════════════════════════════════
@app.get("/venues", tags=["Venues"])
def get_venues(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT * FROM venues ORDER BY id")
    return rows_to_list(cur)

@app.post("/venues", tags=["Venues"], status_code=201)
def create_venue(venue: VenueCreate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        "INSERT INTO venues (name, city, address, capacity) VALUES (%s, %s, %s, %s) RETURNING id",
        (venue.name, venue.city, venue.address, venue.capacity)
    )
    new_id = cur.fetchone()[0]
    return {"message": "Venue created", "id": new_id}

# ═══════════════════════════════════════════
#  ORGANIZERS
# ═══════════════════════════════════════════
@app.get("/organizers", tags=["Organizers"])
def get_organizers(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT * FROM organizers ORDER BY id")
    return rows_to_list(cur)

@app.post("/organizers", tags=["Organizers"], status_code=201)
def create_organizer(org: OrganizerCreate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        "INSERT INTO organizers (name, email, phone, company) VALUES (%s, %s, %s, %s) RETURNING id",
        (org.name, org.email, org.phone, org.company)
    )
    new_id = cur.fetchone()[0]
    return {"message": "Organizer created", "id": new_id}

# ═══════════════════════════════════════════
#  CATEGORIES
# ═══════════════════════════════════════════
@app.get("/categories", tags=["Categories"])
def get_categories(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT * FROM categories ORDER BY id")
    return rows_to_list(cur)

# ═══════════════════════════════════════════
#  PROMO CODES
# ═══════════════════════════════════════════
@app.get("/promo-codes", tags=["Promo Codes"])
def get_promo_codes(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT * FROM promo_codes ORDER BY id")
    return rows_to_list(cur)

@app.post("/promo-codes", tags=["Promo Codes"], status_code=201)
def create_promo_code(promo: PromoCodeCreate, db=Depends(get_db)):
    cur = db.cursor()
    cur.execute(
        "INSERT INTO promo_codes (code, discount_percent, max_uses, event_id, expires_at) VALUES (%s, %s, %s, %s, %s) RETURNING id",
        (promo.code, promo.discount_percent, promo.max_uses, promo.event_id, promo.expires_at)
    )
    new_id = cur.fetchone()[0]
    return {"message": "Promo code created", "id": new_id}

# ═══════════════════════════════════════════
#  STATS — BOSS KE LIYE DASHBOARD
# ═══════════════════════════════════════════
@app.get("/stats", tags=["Dashboard"])
def get_stats(db=Depends(get_db)):
    cur = db.cursor()
    cur.execute("SELECT COUNT(*) FROM users")
    total_users = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM events")
    total_events = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM bookings WHERE status = 'confirmed'")
    confirmed_bookings = cur.fetchone()[0]
    cur.execute("SELECT COALESCE(SUM(amount), 0) FROM payments WHERE status = 'completed'")
    total_revenue = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM tickets")
    total_tickets = cur.fetchone()[0]
    return {
        "total_users": total_users,
        "total_events": total_events,
        "confirmed_bookings": confirmed_bookings,
        "total_revenue_pkr": str(total_revenue),
        "total_tickets_issued": total_tickets
    }
