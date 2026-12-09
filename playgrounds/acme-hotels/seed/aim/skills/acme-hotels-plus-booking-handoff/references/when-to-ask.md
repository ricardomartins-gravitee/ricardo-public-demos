# When to ask the desk

Ask the booking desk when the guest names a city, a date, a price, a rating or an amenity, when the guest asks to book, change dates or cancel, when the guest asks who is in which room tonight, and when the guest asks for their own bookings. Who is in tonight is passed unchanged: the desk allows its own sign-in and refuses a guest.

The desk exchanges the guest's token and calls `listBookings`. A guest who is not signed in gets the sign-in answer from that call. A booking or a date change is one short confirmation.
