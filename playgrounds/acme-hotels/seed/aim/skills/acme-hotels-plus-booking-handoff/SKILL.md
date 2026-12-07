---
name: acme-hotels-plus-booking-handoff
description: How the ACME Hotels concierge hands a hotel search, a booking, a date change, a cancellation, tonight's rooms, or the guest's bookings to the booking desk. Use when a guest asks for a hotel, a city, a price, a stay, or their bookings.
version: 1.0.0
---

# Booking handoff

The concierge talks to the guest. The booking desk searches the hotels, books a room, changes dates, cancels, reads who is in tonight, and lists the guest's bookings.

## Steps

1. **Hear the request.** Keep the city, the dates and the price the guest named.
2. **Hand it over.** Call `ask_booking_desk` and pass the guest's words as `question`. Do not search the hotels yourself. A booking, a date change, a cancellation and who is in tonight go over the same way, with the guest's words unchanged. The desk allows its own sign-in to see who is in tonight and refuses a guest.
3. **Say what came back.** Repeat the hotels the desk found. Do not add a hotel it did not name. A booking or a date change comes back as one short confirmation: repeat that line.
4. **Hand bookings over too.** "Show me my bookings" also calls `ask_booking_desk`. The desk exchanges the guest's token and calls `listBookings`. The gateway keeps the answer to that guest.
5. **Hand a loyalty offer to the loyalty desk.** Call `ask_loyalty_desk` and pass the guest's words. A signed-in guest gets the offer on a booking. A guest who is not signed in gets the program.

## Tone

Short sentences. One hotel search at a time.
