from app.models import Attraction, AttractionSync, Document, Expense, ItineraryItem, Reminder, TripMember, User
from app.auth_db import AuthUser
from conftest import sign_in


def test_travellers_have_separate_logins_and_credentials_live_in_auth_store(client,db,auth_db):
    from sqlalchemy import inspect

    profile_columns={column["name"] for column in inspect(db.get_bind()).get_columns("users")}
    assert "password_hash" in profile_columns  # retained empty for older SQLite schema compatibility
    assert db.execute(__import__('sqlalchemy').text("SELECT COUNT(*) FROM users WHERE password_hash != ''")).scalar_one()==0
    assert {row.email for row in auth_db.query(AuthUser).all()} >= {
        "maya@tripsync.demo","rohan@tripsync.demo","aisha@tripsync.demo","kabir@tripsync.demo"
    }
    assert db.query(User).filter_by(role="traveller").count()==4

    for first,password in (("Rohan","RohanTrip2026!"),("Aisha","AishaTrip2026!"),("Kabir","KabirTrip2026!")):
        account=next(row for row in auth_db.query(AuthUser).all() if row.email.startswith(first.lower()))
        assert account.password_hash != password
        assert client.post("/api/v1/auth/login",json={"email":account.email,"password":"wrong-password"}).status_code==401
        headers=sign_in(client,first.lower())
        dashboard=client.get("/api/v1/dashboard",headers=headers).json()
        assert dashboard["user"]["email"]==account.email
        assert any(trip["name"]=="Monsoon in Munnar" for trip in dashboard["trips"])


def test_password_reset_updates_only_the_separate_auth_database(client,auth_db):
    old_password="TripSync2026!"
    assert client.post("/api/v1/auth/login",json={"email":"maya@tripsync.demo","password":old_password}).status_code==200
    reset=client.post("/api/v1/auth/password-reset/request",json={"email":"maya@tripsync.demo"})
    token=reset.json()["development_reset_token"]
    confirmed=client.post("/api/v1/auth/password-reset/confirm",json={"token":token,"password":"MayaNewPass2027!"})
    assert confirmed.status_code==200
    assert client.post("/api/v1/auth/login",json={"email":"maya@tripsync.demo","password":old_password}).status_code==401
    assert client.post("/api/v1/auth/login",json={"email":"maya@tripsync.demo","password":"MayaNewPass2027!"}).status_code==200
    assert client.post("/api/v1/auth/password-reset/confirm",json={"token":token,"password":"MayaOtherPass2027!"}).status_code==400
    assert auth_db.get(AuthUser,"maya@tripsync.demo").password_hash != old_password


def test_split_decision_compares_budget_time_votes_and_access(client):
    traveller=sign_in(client)
    payload={
        "place_a":"Waterfall viewpoint","place_b":"Tea museum",
        "budget_pp":18000,"other_spend_pp":10000,
        "cost_a_pp":1000,"cost_b_pp":1500,
        "transport_a_pp":500,"transport_b_pp":600,"transport_both_pp":800,
        "minutes_a":25,"minutes_b":45,"minutes_between":30,
        "hours_a":2,"hours_b":2,"days":3,"hours_per_day":8,
    }
    compared=client.post("/api/v1/trips/1/compromise-plan",headers=traveller,json=payload)
    assert compared.status_code==200,compared.text
    result=compared.json()
    assert result["vote_options"]==["a","b","both"]
    assert result["candidates"]["both"]["feasible"] is True
    assert result["candidates"]["both"]["schedule"]=="one outing"
    assert result["candidates"]["both"]["total_per_person"]==13300

    under_budget={**payload,"budget_pp":13000}
    budget_result=client.post("/api/v1/trips/1/compromise-plan",headers=traveller,json=under_budget).json()
    assert budget_result["vote_options"]==["a","b"]
    assert budget_result["candidates"]["both"]["within_budget"] is False

    split_day={**payload,"minutes_a":120,"minutes_b":120,"minutes_between":180,"hours_a":3,"hours_b":3,"days":2}
    time_result=client.post("/api/v1/trips/1/compromise-plan",headers=traveller,json=split_day).json()
    assert time_result["candidates"]["both"]["schedule"]=="two outings"
    assert time_result["candidates"]["both"]["feasible"] is True
    long_trip_short_days={**split_day,"days":30,"hours_per_day":1}
    per_day_limit=client.post("/api/v1/trips/1/compromise-plan",headers=traveller,json=long_trip_short_days).json()
    assert per_day_limit["candidates"]["both"]["schedule"] is None
    assert per_day_limit["candidates"]["both"]["within_time"] is False

    impossible_day={**split_day,"days":1}
    time_limited=client.post("/api/v1/trips/1/compromise-plan",headers=traveller,json=impossible_day).json()
    assert time_limited["vote_options"]==["a","b"]
    assert time_limited["candidates"]["both"]["within_time"] is False

    outsider_data=client.post("/api/v1/auth/register",json={"name":"Outside User","email":"outside.split@example.com","password":"StrongPass123!"}).json()
    outsider={"Authorization":f"Bearer {outsider_data['access_token']}"}
    assert client.post("/api/v1/trips/1/compromise-plan",headers=outsider,json=payload).status_code==403
    assert client.post("/api/v1/trips/1/compromise-plan",headers=traveller,json={**payload,"place_b":"Waterfall viewpoint"}).status_code==422
    assert client.post("/api/v1/trips/1/compromise-plan",headers=traveller,json={**payload,"budget_pp":0}).status_code==422
    assert client.post("/api/v1/trips/1/compromise-plan",headers=traveller,json={**payload,"hours_per_day":0}).status_code==422


def test_concierge_imports_caches_attributes_and_shortlists_real_catalogue_places(client,db,monkeypatch):
    from app import recommendations

    monkeypatch.setenv("OPENTRIPMAP_API_KEY","test-catalogue-key")
    monkeypatch.delenv("OPENAI_API_KEY",raising=False)
    calls=[]
    def fake_get_json(url,timeout=5):
        calls.append(url)
        if "/geoname?" in url:return {"status":"OK","name":"Munnar","lat":10.08,"lon":77.06,"country":"IN"}
        if "/radius?" in url:return [{"xid":"Q5711","name":"Echo Waterfall","kinds":"natural,waterfalls,interesting_places","dist":1200,"point":{"lat":10.09,"lon":77.07},"wikidata":"Q5711","osm":"node/5711"}]
        if "/xid/" in url:return {"wikipedia_extracts":{"text":"A waterfall in the Munnar region."},"otm":"https://opentripmap.com/en/card/Q5711","preview":{"source":"https://images.example.org/echo.jpg"}}
        raise AssertionError(f"Unexpected catalogue request: {url}")
    monkeypatch.setattr(recommendations,"_get_json",fake_get_json)
    traveller=sign_in(client)
    first=client.post("/api/v1/ai/concierge",headers=traveller,json={"message":"Suggest nearby cultural and nature places in Munnar"})
    assert first.status_code==200,first.text
    result=first.json()
    assert result["catalogue_status"]=="live"
    assert result["catalogue_record_count"]==1
    assert result["attractions"][0]["name"]=="Echo Waterfall"
    assert result["attractions"][0]["distance_km"]==1.2
    assert "A waterfall" in result["attractions"][0]["description"]
    assert db.query(Attraction).count()==1
    assert db.query(AttractionSync).one().record_count==1

    second=client.post("/api/v1/ai/concierge",headers=traveller,json={"message":"Recommend nearby places in Munnar"})
    assert second.status_code==200 and second.json()["catalogue_status"]=="cached"
    assert len(calls)==3

    item=client.post("/api/v1/ai/shortlist",headers=traveller,json={"trip_id":1,"entity_type":"attraction","entity_id":result["attractions"][0]["id"]})
    assert item.status_code==201 and item.json()["title"]=="Place to explore: Echo Waterfall"


def test_model_explanation_cannot_replace_catalogue_evidence_or_ranking(client,monkeypatch):
    from app import main

    monkeypatch.setenv("OPENAI_API_KEY","test-only-key")
    monkeypatch.delenv("OPENTRIPMAP_API_KEY",raising=False)
    def grounded(requirements,candidates):
        assert requirements["interests"]==["hiking","nature"]
        known={candidate["id"] for candidate in candidates}
        assert "destination:coorg" in known
        return {"model":"test-model","summary":"Consider Coorg's forest trails and coffee estates.","recommendations":[
            {"id":"destination:coorg","reason":"Coffee estates and forest trails are listed.","caveat":"The budget is a sample range."},
            {"id":"destination:not-in-database","reason":"Invented candidate","caveat":"Not allowed"},
        ]}
    monkeypatch.setattr(main,"generate_grounded_explanation",grounded)
    traveller=sign_in(client)
    response=client.post("/api/v1/ai/concierge",headers=traveller,json={"message":"Suggest a nature hiking trip for two people"})
    assert response.status_code==200,response.text
    result=response.json()
    assert result["provider"].startswith("LLM · test-model")
    assert result["recommendations"][0]["slug"]=="munnar"
    coorg = next(item for item in result["recommendations"] if item.get("slug") == "coorg")
    assert coorg["match_reasons"][-2:] == ["Coffee estates and forest trails are listed.", "The budget is a sample range."]
    assert any("Nature destination" in reason for reason in coorg["match_reasons"])
    assert all(item["recommendation_id"]!="destination:not-in-database" for item in result["recommendations"])


def test_auth_profile_and_review_moderation(client):
    traveller = sign_in(client)
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/api/v1/auth/me", headers=traveller).json()["role"] == "traveller"
    assert client.get("/api/v1/destinations?category=Hill%20station", headers=traveller).json()[0]["slug"] == "munnar"
    created = client.post("/api/v1/destinations/munnar/reviews", headers=traveller, json={"rating":4,"title":"Good walking routes","body":"Start early for quieter trails and carry water along the ridge.","visited":True})
    assert created.status_code == 201
    assert created.json()["status"] == "pending"
    admin = sign_in(client,"admin")
    reviewed = client.post(f"/api/v1/admin/reviews/{created.json()['id']}/decision",headers=admin,json={"decision":"approved"})
    assert reviewed.status_code == 200 and reviewed.json()["status"] == "approved"
    detail = client.get("/api/v1/destinations/munnar",headers=traveller).json()
    assert any(row["title"] == "Good walking routes" for row in detail["reviews"])


def test_group_invite_trip_lifecycle_and_object_access(client,auth_db):
    traveller = sign_in(client)
    group = client.post("/api/v1/groups",headers=traveller,json={"name":"Test explorers","category":"Friends"}).json()
    invitation = client.post(f"/api/v1/groups/{group['id']}/invitations",headers=traveller,json={"email":"stay@tripsync.demo","name":"Arjun"})
    assert invitation.status_code == 201
    token = invitation.json()["share_url"].split("/")[-1]
    assert client.get(f"/api/v1/groups/invitations/{token}").status_code == 200
    partner = sign_in(client,"partner")
    accepted = client.post(f"/api/v1/groups/invitations/{token}/respond",headers=partner,json={"action":"accept"})
    assert accepted.status_code == 200 and accepted.json()["status"] == "active"
    trip = client.post("/api/v1/trips",headers=traveller,json={"name":"Long weekend","destination":"Munnar","group_id":group["id"],"expected_size":3,"minimum_size":2,"budget_pp":12000,"privacy":"invite"})
    assert trip.status_code == 201
    trip_id=trip.json()["id"]
    invitee=next(member for member in trip.json()["members"] if member["user_id"] is not None and member["user_id"] != trip.json()["owner_id"])
    assert invitee["interest"] == "invited" and invitee["share_url"].startswith("/invite/trip/")
    assert client.post(f"/api/v1/trips/{trip_id}/interest",headers=partner,json={"interest":"interested"}).status_code == 200
    assert client.post(f"/api/v1/trips/{trip_id}/confirm",headers=traveller,json={}).status_code == 200
    assert client.post(f"/api/v1/trips/{trip_id}/transition",headers=traveller,json={"status":"planning"}).json()["status"] == "planning"
    outsider=client.post("/api/v1/auth/register",json={"name":"Outside User","email":"outside@example.com","password":"StrongPass123!"}).json()
    assert auth_db.get(AuthUser,"outside@example.com") is not None
    denied=client.get(f"/api/v1/trips/{trip_id}",headers={"Authorization":f"Bearer {outsider['access_token']}"})
    assert denied.status_code == 403
    dropped=client.post(f"/api/v1/trips/{trip_id}/drop",headers=traveller,json={"reason":"Changed plans"})
    assert dropped.status_code == 200 and dropped.json()["status"] == "dropped"
    partner_notices=client.get("/api/v1/notifications",headers=partner).json()
    assert any("does not cancel bookings" in notice["body"] for notice in partner_notices)


def test_poll_itinerary_custom_expense_and_settlement(client,db):
    traveller=sign_in(client)
    partner_user=db.query(__import__('app.models',fromlist=['User']).User).filter_by(email="stay@tripsync.demo").first()
    db.add(TripMember(trip_id=1,user_id=partner_user.id,name=partner_user.name,email=partner_user.email,interest="interested"));db.commit()
    poll_id=1
    first=client.post(f"/api/v1/trips/1/polls/{poll_id}/vote",headers=traveller,json={"choice":"Saturday"})
    second=client.post(f"/api/v1/trips/1/polls/{poll_id}/vote",headers=traveller,json={"choice":"Sunday"})
    assert first.status_code == second.status_code == 200
    assert second.json()["votes"][str(db.query(__import__('app.models',fromlist=['User']).User).filter_by(email="maya@tripsync.demo").first().id)] == ["Sunday"]
    multi=client.post("/api/v1/trips/1/polls",headers=traveller,json={"question":"Which activities sound good?","choices":["Tea museum","Waterfall walk","Market"],"multi_select":True})
    assert multi.status_code == 201
    multi_vote=client.post(f"/api/v1/trips/1/polls/{multi.json()['id']}/vote",headers=traveller,json={"choices":["Tea museum","Market"]})
    assert multi_vote.status_code == 200
    voter_id=db.query(__import__('app.models',fromlist=['User']).User).filter_by(email="maya@tripsync.demo").first().id
    assert multi_vote.json()["votes"][str(voter_id)] == ["Tea museum","Market"]
    invalid_multi=client.post(f"/api/v1/trips/1/polls/{multi.json()['id']}/vote",headers=traveller,json={"choices":["Not an option"]})
    assert invalid_multi.status_code == 422
    item=client.post("/api/v1/trips/1/itinerary",headers=traveller,json={"title":"Tea museum","day":2,"cost":500})
    assert item.status_code == 201
    voted=client.post(f"/api/v1/trips/1/itinerary/{item.json()['id']}/vote",headers=traveller)
    assert len(voted.json()["votes"]) == 1
    traveler_id=db.query(__import__('app.models',fromlist=['User']).User).filter_by(email="maya@tripsync.demo").first().id
    expense=client.post("/api/v1/trips/1/expenses",headers=traveller,json={"title":"Shared snacks","amount":1000,"payer_id":traveler_id,"participants":[traveler_id,partner_user.id],"shares":{str(traveler_id):400,str(partner_user.id):600}})
    assert expense.status_code == 201 and expense.json()["shares"][str(partner_user.id)] == 600
    invalid=client.post("/api/v1/trips/1/expenses",headers=traveller,json={"title":"Bad split","amount":1000,"participants":[traveler_id,partner_user.id],"shares":{str(traveler_id):400,str(partner_user.id):500}})
    assert invalid.status_code == 422
    partner=sign_in(client,"partner")
    settle=client.post("/api/v1/trips/1/settlements",headers=traveller,json={"from_user_id":partner_user.id,"to_user_id":traveler_id,"amount":100,"note":"Lunch split"})
    assert settle.status_code == 201
    assert client.post(f"/api/v1/trips/1/settlements/{settle.json()['id']}/decision",headers=partner,json={"decision":"paid"}).json()["status"] == "paid"
    assert client.post(f"/api/v1/trips/1/settlements/{settle.json()['id']}/decision",headers=traveller,json={"decision":"received"}).json()["status"] == "received"
    summary=client.get("/api/v1/trips/1/expenses/balances",headers=traveller)
    assert summary.status_code == 200 and summary.json()["settlements"][0]["status"] == "received"
    assert client.get("/api/v1/trips/1/settlements",headers=traveller).json()[0]["from_name"] == partner_user.name


def test_partner_listing_constraints_admin_approval_offers_and_filters(client):
    partner=sign_in(client,"partner")
    invalid=client.post("/api/v1/partner/properties",headers=partner,json={"name":"Bad draft","destination":"Munnar","property_type":"Villa","description":"A listing with an unsafe booking route.","price_from":1000,"capacity":2,"rooms":1,"amenities":[],"booking_url":"javascript:alert(1)"})
    assert invalid.status_code == 422
    pending=client.post("/api/v1/partner/properties",headers=partner,json={"name":"Garden stay","destination":"Munnar","state":"Kerala","property_type":"Homestay","description":"A small garden homestay. Contact the host for written availability and a current rate.","price_from":4200,"capacity":4,"rooms":2,"amenities":["Wi-Fi"],"phone":"+919999999999"})
    assert pending.status_code == 201 and pending.json()["status"] == "pending"
    admin=sign_in(client,"admin")
    decision=client.post(f"/api/v1/admin/properties/{pending.json()['id']}/decision",headers=admin,json={"decision":"approved"})
    assert decision.status_code == 200
    listing=client.get("/api/v1/properties?destination=Munnar&guests=4&max_price=5000",headers=partner).json()
    assert any(x["name"]=="Garden stay" for x in listing)
    hard_filter=client.get("/api/v1/properties?destination=Munnar&guests=6&private_pool=true",headers=partner).json()
    assert all(x["capacity"]>=6 and x["private_pool"] for x in hard_filter)
    offer=client.post(f"/api/v1/partner/properties/{pending.json()['id']}/offers",headers=partner,json={"title":"Spring rate","kind":"percent","value":10,"valid_until":"2027-04-01"})
    assert offer.status_code == 201


def test_ai_budget_private_files_notifications_and_admin_report(client):
    traveller=sign_in(client)
    ai=client.post("/api/v1/ai/concierge",headers=traveller,json={"message":"Find a private pool villa in Munnar for 6 people under ₹8,000 per night"})
    assert ai.status_code == 200
    assert all(x["private_pool"] and x["capacity"]>=6 and x["price_from"]<=8000 for x in ai.json()["properties"])
    assert ai.json()["provider"] == "Deterministic local ranking"
    budget=client.post("/api/v1/ai/budget-estimate",headers=traveller,json={"destination":"Munnar","days":3,"group_size":4,"month":"January"})
    assert budget.status_code == 200 and budget.json()["per_person"]["high"]>=budget.json()["per_person"]["likely"]>=budget.json()["per_person"]["low"]
    comparison=client.post("/api/v1/ai/compare-destinations",headers=traveller,json={"destinations":["Munnar","Coorg"],"days":3,"group_size":4,"month":"January"})
    assert comparison.status_code == 200 and len(comparison.json()["results"]) == 2
    good=client.post("/api/v1/documents",headers=traveller,files={"file":("ticket.pdf",b"%PDF-1.4\nTripSync test","application/pdf")})
    assert good.status_code == 201
    outsider=sign_in(client,"partner")
    assert client.get(f"/api/v1/documents/{good.json()['id']}/download",headers=outsider).status_code == 403
    bad=client.post("/api/v1/documents",headers=traveller,files={"file":("pretend.pdf",b"not a pdf","application/pdf")})
    assert bad.status_code == 415
    assert client.delete(f"/api/v1/documents/{good.json()['id']}",headers=traveller).status_code == 200
    notices=client.get("/api/v1/notifications",headers=traveller).json()
    assert notices
    assert client.patch(f"/api/v1/notifications/{notices[0]['id']}/read",headers=traveller).status_code == 200
    report=client.post("/api/v1/reports",headers=traveller,json={"entity":"destination","entity_id":1,"reason":"Incorrect access information"})
    assert report.status_code == 201
    admin=sign_in(client,"admin")
    resolution=client.post(f"/api/v1/admin/reports/{report.json()['id']}/resolve",headers=admin,json={"status":"resolved"})
    assert resolution.status_code == 200 and resolution.json()["status"] == "resolved"


def test_shared_trip_documents_are_limited_to_participating_members(client,db):
    maya=sign_in(client)
    upload=client.post(
        "/api/v1/documents?trip_id=1",
        headers=maya,
        data={"confirm_shared":"true"},
        files={"file":("group-ticket.pdf",b"%PDF-1.4\nshared test","application/pdf")},
    )
    assert upload.status_code==201,upload.text
    document=upload.json()
    assert document["trip_id"]==1
    stored=db.get(Document,document["id"])
    assert stored.content.startswith(b"TRIPSYNC-ENC-1:")
    assert b"shared test" not in stored.content

    rohan=sign_in(client,"rohan")
    listing=client.get("/api/v1/documents",headers=rohan)
    assert listing.status_code==200
    shared=next(row for row in listing.json() if row["id"]==document["id"])
    assert shared["shared_with_trip"] is True and shared["can_delete"] is False
    downloaded=client.get(f"/api/v1/documents/{document['id']}/download",headers=rohan)
    assert downloaded.status_code==200 and downloaded.content==b"%PDF-1.4\nshared test"
    assert client.delete(f"/api/v1/documents/{document['id']}",headers=rohan).status_code==403

    kabir=sign_in(client,"kabir")
    assert client.get(f"/api/v1/documents/{document['id']}/download",headers=kabir).status_code==403
    assert all(row["id"]!=document["id"] for row in client.get("/api/v1/documents",headers=kabir).json())

    rejected=client.post(
        "/api/v1/documents?trip_id=1",
        headers=maya,
        data={"confirm_shared":"false"},
        files={"file":("no-consent.pdf",b"%PDF-1.4\nprivate test","application/pdf")},
    )
    assert rejected.status_code==422
    assert db.query(Document).count()==1


def test_foreign_currency_expenses_convert_to_inr_for_group_balances(client,db):
    maya=sign_in(client)
    maya_user=db.query(User).filter_by(email="maya@tripsync.demo").one()
    rohan_user=db.query(User).filter_by(email="rohan@tripsync.demo").one()
    payload={
        "title":"Overseas dinner","amount":100,"currency":"USD","exchange_rate_to_inr":83.5,
        "payer_id":maya_user.id,"participants":[maya_user.id,rohan_user.id],
        "shares":{str(maya_user.id):40,str(rohan_user.id):60},
    }
    response=client.post("/api/v1/trips/1/expenses",headers=maya,json=payload)
    assert response.status_code==201,response.text
    expense=response.json()
    assert expense["amount"]==100 and expense["currency"]=="USD"
    assert expense["base_amount_inr"]==8350
    assert expense["exchange_rate_to_inr"]==83.5
    assert sum(expense["shares"].values())==8350

    missing_rate=client.post("/api/v1/trips/1/expenses",headers=maya,json={**payload,"exchange_rate_to_inr":None})
    assert missing_rate.status_code==422
    invalid_currency=client.post("/api/v1/trips/1/expenses",headers=maya,json={**payload,"currency":"CAD"})
    assert invalid_currency.status_code==422
    db.add(Expense(
        trip_id=1,title="Old unconverted expense",amount=10,currency="USD",exchange_rate_to_inr=None,
        payer_id=maya_user.id,participants=[maya_user.id,rohan_user.id],
        shares={str(maya_user.id):5,str(rohan_user.id):5},
    ))
    db.commit()

    summary=client.get("/api/v1/trips/1/expenses/balances",headers=maya).json()
    assert summary["currency"]=="INR"
    assert summary["total"]==10750  # seeded INR 2,400 + receipt conversion 8,350
    assert summary["unconverted_expenses"][0]["title"]=="Old unconverted expense"
    assert summary["suggested_settlements"]==[{
        "from_user_id":rohan_user.id,"from_name":rohan_user.name,
        "to_user_id":maya_user.id,"to_name":maya_user.name,
        "amount":5010,"currency":"INR",
    }]
    balances={row["member_id"]:row["net"] for row in summary["balances"]}
    assert balances[maya_user.id]==5010
    assert balances[rohan_user.id]==-5010


def test_live_fx_reference_endpoint_is_dated_and_cached(client,monkeypatch):
    from app import main

    calls=[]
    def reference(base,quote):
        calls.append((base,quote))
        return {
            "base":base,"quote":quote,"rate":92.4,"date":"2026-12-11",
            "source":"Frankfurter reference rate (ECB data)",
            "source_url":"https://api.frankfurter.app/latest?from=USD&to=INR",
            "use_note":"Reference rate, not the actual rate or fee from your card, bank, or receipt.",
        }
    monkeypatch.setattr(main,"fetch_reference_fx",reference)
    traveller=sign_in(client)
    first=client.get("/api/v1/fx/reference?base=usd&quote_currency=inr",headers=traveller)
    second=client.get("/api/v1/fx/reference?base=USD&quote_currency=INR",headers=traveller)
    assert first.status_code==second.status_code==200
    assert first.json()["rate"]==92.4 and first.json()["date"]=="2026-12-11"
    assert first.json()["cached"] is False and second.json()["cached"] is True
    assert calls==[("USD","INR")]
    assert client.get("/api/v1/fx/reference?base=CAD&quote_currency=INR",headers=traveller).status_code==422
    payload={"title":"Reference receipt","amount":10,"currency":"USD","exchange_rate_to_inr":92.4,
             "exchange_rate_date":"2026-12-11","exchange_rate_source":first.json()["source"]}
    saved=client.post("/api/v1/trips/1/expenses",json=payload,headers=traveller)
    assert saved.status_code==201 and saved.json()["exchange_rate_date"]=="2026-12-11"
    assert client.post("/api/v1/trips/1/expenses",json={**payload,"exchange_rate_to_inr":1},headers=traveller).status_code==409


def test_fx_feed_failure_leaves_manual_input_available_and_creates_alert(client,monkeypatch):
    from app import main

    def unavailable(*_):
        raise RuntimeError("Reference exchange-rate service is unavailable.")

    monkeypatch.setattr(main,"fetch_reference_fx",unavailable)
    traveller=sign_in(client)
    response=client.get("/api/v1/fx/reference?base=EUR",headers=traveller)
    assert response.status_code==503 and "receipt" in response.json()["detail"]
    alerts=client.get("/api/v1/system/observability",headers=sign_in(client, "admin")).json()["alerts"]
    assert any(alert["id"]=="TripSyncFXFeedFailure" and alert["status"]=="firing" for alert in alerts)
    assert client.post("/api/v1/trips/1/expenses",headers=traveller,json={
        "title":"Manual FX fallback","amount":4,"currency":"EUR","exchange_rate_to_inr":94.123456,
    }).status_code==201


def test_itinerary_reminder_notifies_only_participating_members_when_due(client,db):
    from datetime import datetime,timedelta,timezone

    maya=sign_in(client)
    item=db.query(ItineraryItem).filter_by(trip_id=1).first()
    due_at=(datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()
    response=client.post(
        f"/api/v1/trips/1/itinerary/{item.id}/reminders",
        headers=maya,
        json={"remind_at":due_at},
    )
    assert response.status_code==201,response.text
    assert response.json()["recipient_count"]==3

    reminders=db.query(Reminder).filter_by(itinerary_item_id=item.id).all()
    assert len(reminders)==3 and all(row.status=="scheduled" for row in reminders)
    past=datetime.now(timezone.utc)-timedelta(seconds=1)
    for row in reminders:
        row.remind_at=past
    db.commit()

    notices=client.get("/api/v1/notifications",headers=maya).json()
    assert any(row["kind"]=="trip_reminder" for row in notices)
    db.expire_all()
    reminders=db.query(Reminder).filter_by(itinerary_item_id=item.id).all()
    assert sum(row.status=="delivered" for row in reminders)==1
    rohan=sign_in(client,"rohan")
    assert any(row["kind"]=="trip_reminder" for row in client.get("/api/v1/notifications",headers=rohan).json())
    aisha=sign_in(client,"aisha")
    assert any(row["kind"]=="trip_reminder" for row in client.get("/api/v1/notifications",headers=aisha).json())
    db.expire_all()
    reminders=db.query(Reminder).filter_by(itinerary_item_id=item.id).all()
    assert all(row.status=="delivered" for row in reminders)
    kabir=sign_in(client,"kabir")
    assert not any(row["kind"]=="trip_reminder" for row in client.get("/api/v1/notifications",headers=kabir).json())

    naive=(datetime.now()+timedelta(hours=1)).isoformat()
    invalid=client.post(
        f"/api/v1/trips/1/itinerary/{item.id}/reminders",
        headers=maya,
        json={"remind_at":naive},
    )
    assert invalid.status_code==422
