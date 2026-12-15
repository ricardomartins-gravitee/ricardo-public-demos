"""The stay stories the guide walks through, answered before the booking desk's model.

The guest books a room, changes those dates, and cancels, and the desk
reads who is in which room tonight. Each of those is one short line. Hotel search
and look_up_hotel stay on the model. A booking list stays on the model when the
guest may see it. Without that permission the desk says so and asks the guest to
sign in. A card number is not handled here: the LLM proxy blocks it before this
process is asked.
"""

import json
import os
import re
from base64 import urlsafe_b64decode
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

MISSING_BOOKING_PREFIX = "No booking "

HOTELS_API = os.environ.get("HOTELS_API_URL", "http://apim-gateway:8082/hotels").rstrip("/")
AUTHZ_URL = os.environ.get(
    "AUTHZ_URL", "http://apim-gateway:8082/hotels-authz/access/v1/evaluation")
TONIGHT_FILE = Path(__file__).with_name("tonight.yaml")
GUEST_REFUSED = "A guest cannot see who is in tonight."

# The part before @ is the id Authorization Management uses. John is the guest. The desk is not a guest.
GUESTS = {
    "john.doe@gravitee.io": "John Doe",
}
HOTELS = (
    (("paris", "chateau"), "chateau-paris", "Le Château Paris"),
    (("london",), "grand-london", "The Grand London"),
    (("tokyo", "imperial"), "imperial-tokyo", "Imperial Palace Hotel Tokyo"),
)
BOOK = re.compile(
    r"^Book the (standard|deluxe|suite) room at (.+?) from (\d{4}-\d{2}-\d{2}) to (\d{4}-\d{2}-\d{2})\.?$",
    re.IGNORECASE,
)
CHANGE = re.compile(
    r"^Change the stay at (.+?) to (\d{4}-\d{2}-\d{2}) through (\d{4}-\d{2}-\d{2})\.?$",
    re.IGNORECASE,
)
CANCEL = re.compile(r"^Cancel the stay at (.+?)\.?$", re.IGNORECASE)
TONIGHT = re.compile(r"^Who is in which room tonight\??$", re.IGNORECASE)
BOOKINGS = re.compile(r"^(?:show|list)(?: me)? my bookings\b", re.IGNORECASE)
NO_PERMISSION = "You don't have permission. Sign in to see your bookings."
# The stay this process just booked, by hotel id. Change and cancel name the hotel, not a booking id.
STAYS = {}


def fold(text):
    """A hotel phrase the guide can write with or without accents."""
    return text.casefold().replace("â", "a").replace("é", "e").replace("è", "e")


def hotel_of(phrase):
    """(id, display name) for a hotel the sentence names, or none."""
    text = fold(phrase)
    for keys, hotel_id, name in HOTELS:
        if any(key in text for key in keys):
            return hotel_id, name
    return None


def day(value):
    """The calendar date an API field comes back as."""
    return str(value)[:10]


def guest_of(token):
    """(name, email) from the exchanged token, or none when it names no guest."""
    if not token or token.count(".") < 2:
        return None
    payload = token.split(".")[1]
    try:
        claims = json.loads(urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except ValueError:
        return None
    email = claims.get("email")
    if not isinstance(email, str) or "@" not in email:
        return None
    return GUESTS.get(email.lower(), email.split("@", 1)[0]), email


def load_rooms(path=TONIGHT_FILE):
    """The in-house list. One room is a mapping with room, hotel and guest."""
    rooms, current = [], None
    for raw in Path(path).read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("- "):
            if current:
                rooms.append(current)
            current = {}
            line = line[2:].strip()
        if current is None or ":" not in line:
            continue
        key, _, value = line.partition(":")
        current[key.strip()] = value.strip().strip('"')
    if current:
        rooms.append(current)
    return rooms


def room_line(room):
    return f"{room['guest']} is in room {room['room']} at {room['hotel']}"


def tonight_text(rooms):
    """The one line the desk says for who is in tonight."""
    return "Tonight: " + ". ".join(room_line(room) for room in rooms) + "."


def subject_id(token):
    """The Authorization Management id of the signed-in user, the part of the email before @."""
    guest = guest_of(token)
    if guest is None:
        return None
    return guest[1].split("@", 1)[0]


def may_see_tonight(token, opener, authz_url):
    """Whether Authorization Management permits this sign-in to see who is in tonight.

    A missing sign-in, a refused decision, and a call that does not answer are a refusal.
    """
    user_id = subject_id(token)
    if user_id is None:
        return False
    try:
        status, payload = call("POST", authz_url, token, {
            "subject": {"type": "User", "id": user_id},
            "resource": {"type": "InHouse", "id": "tonight"},
            "action": {"name": "see_tonight"},
            "context": {},
        }, opener)
    except OSError:
        return False
    return status == 200 and isinstance(payload, dict) and payload.get("decision") is True


def tonight(token, opener, authz_url, rooms):
    """The in-house line when the desk is signed in, or the refusal a guest gets."""
    if not may_see_tonight(token, opener, authz_url):
        return GUEST_REFUSED
    return tonight_text(rooms)


def call(method, url, token, body, opener):
    """(status, JSON) from the hotels API on the gateway. A transport error is raised."""
    data = None if body is None else json.dumps(body).encode()
    headers = {"Accept": "application/json", "Authorization": f"Bearer {token}"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = Request(url, data=data, headers=headers, method=method)
    try:
        with opener(request, timeout=30) as response:
            raw = response.read().decode()
            return response.status, json.loads(raw) if raw else {}
    except HTTPError as error:
        raw = error.read().decode()
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            payload = {"detail": raw[:180]}
        return error.code, payload if isinstance(payload, dict) else {"detail": str(payload)}


def failure(status, payload, signed_out):
    """The line a refused write shows, or none when the call succeeded."""
    if status in (401, 403):
        return signed_out
    if status == 404:
        return MISSING_BOOKING_PREFIX + str(payload.get("detail") or "was found") + "."
    if status >= 400:
        detail = payload.get("detail") or payload.get("message") or "the hotels service refused it"
        return str(detail)
    return None


def book(token, room_type, hotel_phrase, check_in, check_out, opener, hotels_url):
    guest = guest_of(token)
    if guest is None:
        return "Sign in to book a room."
    found = hotel_of(hotel_phrase)
    if found is None:
        return "Name Le Château Paris, The Grand London, or Imperial Palace Hotel Tokyo."
    if check_out <= check_in:
        return "The check-out date has to be after the check-in date."
    name, email = guest
    status, payload = call("POST", f"{hotels_url}/bookings", token, {
        "hotel_id": found[0],
        "guest_name": name,
        "guest_email": email,
        "room_type": room_type.lower(),
        "check_in": check_in,
        "check_out": check_out,
        "guests": 1,
    }, opener)
    refused = failure(status, payload, "Sign in to book a room.")
    if refused:
        return refused
    STAYS[found[0]] = payload["id"]
    return (f"Booked: {payload['room_type']} at {payload['hotel_name']}, "
            f"{day(payload['check_in'])} to {day(payload['check_out'])}.")


def stay_for(hotel_phrase):
    """(hotel id, display name, booking id) for the stay just booked at that hotel, or an error line."""
    found = hotel_of(hotel_phrase)
    if found is None:
        return None, "Name Le Château Paris, The Grand London, or Imperial Palace Hotel Tokyo."
    booking_id = STAYS.get(found[0])
    if not booking_id:
        return None, "Book a room there first."
    return (found[0], found[1], booking_id), None


def change(token, hotel_phrase, check_in, check_out, opener, hotels_url):
    if guest_of(token) is None:
        return "Sign in to change a booking."
    if check_out <= check_in:
        return "The check-out date has to be after the check-in date."
    stay, missing = stay_for(hotel_phrase)
    if missing:
        return missing
    hotel_id, hotel_name, booking_id = stay
    status, payload = call("PATCH", f"{hotels_url}/bookings/{booking_id}", token, {
        "check_in": check_in,
        "check_out": check_out,
    }, opener)
    refused = failure(status, payload, "Sign in to change a booking.")
    if refused:
        if refused.startswith(MISSING_BOOKING_PREFIX):
            STAYS.pop(hotel_id, None)
            return f"No stay at {hotel_name}."
        return refused
    return (f"Changed: {payload['room_type']} at {payload['hotel_name']}, "
            f"{day(payload['check_in'])} to {day(payload['check_out'])}.")


def cancel(token, hotel_phrase, opener, hotels_url):
    if guest_of(token) is None:
        return "Sign in to cancel a booking."
    stay, missing = stay_for(hotel_phrase)
    if missing:
        return missing
    hotel_id, hotel_name, booking_id = stay
    status, payload = call("DELETE", f"{hotels_url}/bookings/{booking_id}", token, None, opener)
    refused = failure(status, payload, "Sign in to cancel a booking.")
    if refused:
        if refused.startswith(MISSING_BOOKING_PREFIX):
            STAYS.pop(hotel_id, None)
            return f"No stay at {hotel_name}."
        return refused
    STAYS.pop(hotel_id, None)
    return f"Cancelled the stay at {payload.get('hotel_name') or hotel_name}."


def list_bookings(token, opener, hotels_url):
    """The permission line, or none when the guest may see the list and the model should write it."""
    if guest_of(token) is None:
        return NO_PERMISSION
    status, _payload = call("GET", f"{hotels_url}/bookings", token, None, opener)
    if status in (401, 403):
        return NO_PERMISSION
    return None


def answer(message, token, opener=urlopen, hotels_url=None, authz_url=None, rooms=None):
    """The one line for a story sentence, or none when the model should answer."""
    text = " ".join((message or "").split())
    base = (hotels_url or HOTELS_API).rstrip("/")
    decision = authz_url or AUTHZ_URL
    if BOOKINGS.match(text):
        return list_bookings(token, opener, base)
    booked = BOOK.match(text)
    if booked:
        return book(token, booked.group(1), booked.group(2), booked.group(3), booked.group(4), opener, base)
    changed = CHANGE.match(text)
    if changed:
        return change(token, changed.group(1), changed.group(2), changed.group(3), opener, base)
    cancelled = CANCEL.match(text)
    if cancelled:
        return cancel(token, cancelled.group(1), opener, base)
    if TONIGHT.match(text):
        return tonight(token, opener, decision, rooms if rooms is not None else load_rooms())
    return None


def install():
    """Story sentences are answered here. Every other sentence stays on the booking desk's model."""
    import agent.main as agent_main

    original = agent_main.MCPAgent.process

    async def answered(self, message, token=None, transaction_id=None):
        text = answer(message, token)
        if text is not None:
            return text, []
        return await original(self, message, token, transaction_id)

    agent_main.MCPAgent.process = answered


if __name__ == "__main__":
    import sys

    from agent.main import main

    install()
    sys.argv[0] = sys.argv[0].removesuffix(".exe")
    raise SystemExit(main())
