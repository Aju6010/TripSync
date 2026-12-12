from sqlalchemy.orm import Session
from .models import (User, TravelGroup, GroupMember, Trip, TripMember, ItineraryItem,
                     Poll, Expense, Destination, Review, Partner, Property, Offer,
                     Notification)
from .security import hash_password
from .auth_db import AuthUser

DEMO_PASSWORD = "TripSync2026!"
DEMO_ACCOUNTS = [
    {"email": "maya@tripsync.demo", "name": "Maya Kapoor", "role": "traveller", "password": DEMO_PASSWORD,
     "preferences": {"budget": "₹15k–₹25k", "interests": ["Nature", "Food", "Culture"]}},
    {"email": "rohan@tripsync.demo", "name": "Rohan Mehta", "role": "traveller", "password": "RohanTrip2026!",
     "preferences": {"interests": ["Adventure", "Food"]}},
    {"email": "aisha@tripsync.demo", "name": "Aisha Thomas", "role": "traveller", "password": "AishaTrip2026!",
     "preferences": {"interests": ["Nature", "Culture"]}},
    {"email": "kabir@tripsync.demo", "name": "Kabir Shah", "role": "traveller", "password": "KabirTrip2026!",
     "preferences": {"interests": ["Culture", "Food"]}},
    {"email": "stay@tripsync.demo", "name": "Arjun Nair", "role": "partner", "password": DEMO_PASSWORD, "preferences": {}},
    {"email": "admin@tripsync.demo", "name": "TripSync Admin", "role": "admin", "password": DEMO_PASSWORD, "preferences": {}},
]


def seed(db: Session, auth_db: Session):
    fresh_product_data = db.query(Destination).count() == 0
    demo_users = {}
    for account in DEMO_ACCOUNTS:
        user = db.query(User).filter_by(email=account["email"]).first()
        if user is None:
            user = User(email=account["email"], name=account["name"], role=account["role"],
                        email_verified=True, preferences=account["preferences"])
            db.add(user)
        demo_users[account["email"]] = user
        if auth_db.get(AuthUser, account["email"]) is None:
            auth_db.add(AuthUser(email=account["email"], password_hash=hash_password(account["password"])))
    db.flush(); auth_db.commit()

    # Upgrade older seeded workspaces: turn the visible placeholder members into
    # separate sign-in accounts without duplicating group/trip membership rows.
    sample_emails = {"rohan@example.com": "rohan@tripsync.demo", "aisha@example.com": "aisha@tripsync.demo",
                     "kabir@example.com": "kabir@tripsync.demo"}
    for member_model in (GroupMember, TripMember):
        for old_email, new_email in sample_emails.items():
            for member in db.query(member_model).filter_by(email=old_email).all():
                member.email = new_email
                member.user_id = demo_users[new_email].id

    if not fresh_product_data:
        db.commit()
        return

    traveller = demo_users["maya@tripsync.demo"]
    partner_user = demo_users["stay@tripsync.demo"]
    destinations = [
        Destination(slug="munnar", name="Munnar", state="Kerala", category="Hill station", description="Tea gardens, mountain viewpoints and winding roads through the Western Ghats.", best_season="October – March", budget_range="₹8,000–₹18,000 · 3 days", image="https://images.unsplash.com/photo-1593693411515-c20261bcad6e?auto=format&fit=crop&w=1100&q=85", tags=["Nature", "Tea", "Hiking"]),
        Destination(slug="goa", name="South Goa", state="Goa", category="Beach", description="Quiet coves, Portuguese-era lanes and slow evenings along the Konkan coast.", best_season="November – February", budget_range="₹12,000–₹28,000 · 3 days", image="https://images.unsplash.com/photo-1512343879784-a960bf40e7f2?auto=format&fit=crop&w=1100&q=85", tags=["Beach", "Food", "Culture"]),
        Destination(slug="coorg", name="Coorg", state="Karnataka", category="Nature", description="Coffee estates, forest trails and waterfalls in the Kodagu highlands.", best_season="October – May", budget_range="₹7,000–₹16,000 · 3 days", image="https://images.unsplash.com/photo-1511497584788-876760111969?auto=format&fit=crop&w=1100&q=85", tags=["Nature", "Coffee", "Adventure"]),
        Destination(slug="jaipur", name="Jaipur", state="Rajasthan", category="Heritage", description="Pink sandstone architecture, craft markets and the layered history of Rajasthan.", best_season="October – March", budget_range="₹9,000–₹20,000 · 3 days", image="https://images.unsplash.com/photo-1603262110263-fb0112e7cc33?auto=format&fit=crop&w=1100&q=85", tags=["History", "Culture", "Food"]),
        Destination(slug="meghalaya", name="Meghalaya", state="Meghalaya", category="Adventure", description="Living root bridges, misty plateaus and rain-fed waterfalls across the Khasi Hills.", best_season="October – April", budget_range="₹14,000–₹30,000 · 4 days", image="https://images.unsplash.com/photo-1589307357647-3d3e9bcf198c?auto=format&fit=crop&w=1100&q=85", tags=["Nature", "Adventure", "Waterfalls"]),
        Destination(slug="alleppey", name="Alappuzha", state="Kerala", category="Waterfront", description="Backwater villages, canal-side walks and long sunsets over Vembanad Lake.", best_season="October – March", budget_range="₹8,000–₹20,000 · 3 days", image="https://images.unsplash.com/photo-1602216056096-3b40cc0c9944?auto=format&fit=crop&w=1100&q=85", tags=["Water", "Relaxation", "Food"]),
    ]
    db.add_all(destinations); db.flush()
    group = TravelGroup(name="The Weekend Collective", description="Low-planning, high-scenery weekends.", category="Friends", owner_id=traveller.id)
    db.add(group); db.flush()
    rohan = demo_users["rohan@tripsync.demo"]
    aisha = demo_users["aisha@tripsync.demo"]
    kabir = demo_users["kabir@tripsync.demo"]
    db.add_all([GroupMember(group_id=group.id, user_id=traveller.id, name=traveller.name, email=traveller.email, role="admin", status="active"),
                GroupMember(group_id=group.id, user_id=rohan.id, name=rohan.name, email=rohan.email, role="member", status="active"),
                GroupMember(group_id=group.id, user_id=aisha.id, name=aisha.name, email=aisha.email, role="member", status="active"),
                GroupMember(group_id=group.id, user_id=kabir.id, name=kabir.name, email=kabir.email, role="member", status="pending")])
    trip = Trip(name="Monsoon in Munnar", destination="Munnar", departure="Bengaluru", start_date="2027-01-22", end_date="2027-01-25", budget_pp=16500, expected_size=5, minimum_size=3, deadline="2027-01-05", accommodation="Homestay", interests=["Nature", "Food"], description="A long weekend of tea trails, slow breakfasts and one good sunrise.", group_id=group.id, owner_id=traveller.id, status="interest")
    db.add(trip); db.flush()
    db.add_all([TripMember(trip_id=trip.id,user_id=traveller.id,name=traveller.name,email=traveller.email,role="organizer",interest="interested"),
                TripMember(trip_id=trip.id,user_id=rohan.id,name=rohan.name,email=rohan.email,interest="interested"),
                TripMember(trip_id=trip.id,user_id=aisha.id,name=aisha.name,email=aisha.email,interest="maybe"),
                TripMember(trip_id=trip.id,user_id=kabir.id,name=kabir.name,email=kabir.email,interest="invited")])
    db.add_all([ItineraryItem(trip_id=trip.id,day=1,time="14:00",title="Arrive and settle in",location="Munnar town",description="Check in, stretch your legs and find a tea shop.",cost=0,created_by=traveller.id),
                ItineraryItem(trip_id=trip.id,day=2,time="06:30",title="Kolukkumalai sunrise drive",location="Kolukkumalai",description="Local jeep transfer; confirm the road and weather with the operator.",cost=2200,created_by=traveller.id),
                Poll(trip_id=trip.id,question="Which afternoon should we keep free?",choices=["Saturday", "Sunday"],deadline="2027-01-10",created_by=traveller.id,votes={}),
                Expense(trip_id=trip.id,title="Shared cab deposit",category="Transport",amount=2400,currency="INR",payer_id=traveller.id,participants=[traveller.id],shares={str(traveller.id):2400}),
                Review(destination_id=destinations[0].id,user_id=traveller.id,author=traveller.name,rating=5,title="Take the early trail",body="The first light over the tea slopes was worth the early start. Roads get busy after breakfast.",dimensions={"cleanliness":4,"accessibility":3,"value":5,"safety":5,"crowds":4},verified_visit=True,status="approved"),
                Notification(user_id=traveller.id,kind="trip",title="Rohan is interested",body="Rohan Mehta is in for the Munnar weekend.",link="/trips"),
                Notification(user_id=traveller.id,kind="group",title="A new group invite is waiting",body="Kabir Shah was invited to The Weekend Collective.",link="/groups")])
    partner = Partner(user_id=partner_user.id,business_name="Cloudline Stays",representative="Arjun Nair",phone="+91 98765 43210",address="Mattupetty Road, Munnar",business_type="Homestay",status="approved")
    db.add(partner); db.flush()
    property1 = Property(partner_id=partner.id,name="Cloudline Tea Estate Villa",destination="Munnar",state="Kerala",property_type="Villa",description="A quiet, independently managed hillside villa beside a small tea estate. Contact the host for current availability and a written quote.",amenities=["Wi-Fi","Kitchen","Parking","Mountain view","Private pool"],capacity=8,rooms=3,price_from=7200,private_pool=True,booking_url="https://example.com/cloudline-stays",phone=partner.phone,whatsapp="+919876543210",status="approved",verified=True,image="https://images.unsplash.com/photo-1613490493576-7fde63acd811?auto=format&fit=crop&w=1100&q=85")
    db.add(property1); db.flush()
    db.add(Offer(property_id=property1.id,title="Stay 3 nights, save 10%",kind="percent",value=10,valid_until="2027-03-31",terms="Quote must be requested directly. Subject to host confirmation.",status="active"))
    db.commit()
