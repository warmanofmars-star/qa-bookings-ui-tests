# UI test coverage map

What the UI tests check, and what is still missing.
Expected behaviour comes from `REQUIREMENTS.md` and `openapi.yaml` of QA Bookings, never from the app itself.
Rules that cannot be seen on the screen are checked by the API project:
[qa-bookings-api-tests](https://github.com/warmanofmars-star/qa-bookings-api-tests).

**Status:** ✅ covered · ⚠️ partly covered · ❌ not covered yet

All file names below are in `tests/`.

## Business rules

| Rule | Status | Covered by | Missing |
|---|---|---|---|
| BR-01 Room exists | ✅ | `test_booking_price.py`: the list has exactly rooms 1–50. The form cannot send any other room; wrong values are checked in the API project | — |
| BR-02 Valid dates | ⚠️ | `test_booking_create.py`: 1 and 30 nights, check-in today. `test_booking_errors.py`: 0 and 31 nights, check-out before check-in, check-in yesterday, empty dates | Editing a booking |
| BR-03 Number of guests | ⚠️ | `test_booking_create.py`: maximum for each category. `test_booking_errors.py`: maximum + 1, zero, empty | Editing a booking |
| BR-04 No overlap | ⚠️ | `test_booking_overlap.py`: dates taken by another user, check-in on the check-out day, place of a cancelled booking. All overlap combinations are in the API project | Editing a booking |
| BR-05 Price | ⚠️ | `test_booking_price.py`: price in the form and in the table for rooms 1, 30, 31, 45, 46, 50 with 1 and 30 nights; new price after a change of room or dates; no price when nights cannot be counted. `test_booking_create.py`: status `pending`. Ignored client values are in the API project | Editing a booking |
| BR-06 Status changes | ❌ | Rules are in the API project | Confirm and cancel buttons |
| BR-07 Cancelled booking is frozen | ❌ | Rule is in the API project | What the table offers for a cancelled booking |
| BR-08 Access to data | ⚠️ | `test_session.py`: the text about whose bookings are shown. `test_booking_create.py`: user and admin see the booking they created. Access by id is in the API project | A user does not see other people's bookings in the table; admin sees all |
| BR-09 Delete | ❌ | Rule is in the API project | Delete button: only for admin; the row disappears |
| BR-10 Statistics | ❌ | Numbers are in the API project | Statistics screen |
| BR-11 Errors | ⚠️ | `test_booking_errors.py`: the form names and highlights the wrong fields, keeps the input, creates nothing, and the error goes away after the fix. `test_login.py`: login errors. Response format is in the API project | Errors on other screens |

## Other sections of the requirements

| Section | Status | Covered by | Missing |
|---|---|---|---|
| §2 Roles | ⚠️ | `test_session.py`, `test_booking_create.py`: user and admin | What an anonymous visitor can see; actions only for admin |
| §3 Rooms | ✅ | `test_booking_price.py`: category, capacity and price of all 50 rooms in the form | — |
| §4 Booking fields | ⚠️ | `test_booking_create.py`: name of 2 and 100 characters, empty, short and 500-character notes, no 501st character. `test_booking_errors.py`: name of 0, 1 and 101 characters or only spaces; empty and wrong e-mail | Editing a booking |
| §5 Business rules | — | See the table above | — |
| §6 Search, filters, sorting, pages | ❌ | Rules are in the API project | Filters, sorting and pages on the screen |
| §7 Reports | ❌ | Rules are in the API project | Reports screen |
| §8 Login | ⚠️ | `test_login.py`: login, wrong data, logout. `test_session.py`: the user stays logged in after a page reload | Expired token on the screen |

## Screens

| Screen | Status | Covered by | Missing |
|---|---|---|---|
| Login | ✅ | `test_login.py`, `test_smoke.py` | — |
| Registration | ❌ | — | Everything |
| Header | ⚠️ | `test_session.py`, `test_login.py`: name, role, logout | Navigation between sections |
| Bookings table | ⚠️ | `test_booking_create.py`: every value of a new row except ID and creation time | Filters, sorting, pages, buttons in the row |
| New booking window | ✅ | All `test_booking_*.py`. `test_booking_window.py`: Cancel, cross and Escape; a clean form when opened again; double click creates one booking | — |
| Edit booking window | ❌ | — | Everything |
| Rooms | ❌ | — | Search for free rooms, booking from a room card |
| Statistics | ❌ | — | Everything |
| Reports | ❌ | — | Everything |

## Open questions

The requirements do not describe this behaviour, or do not describe it fully.
Some tests still rely on it. Such a test is an **assumption**: it follows the test task or what the app
does now, not a requirement. If the answer is different, the test must be changed.

1. **Language of errors.** The screen is in Russian, but messages from the server are in English
   (“Request validation failed”, “checkOut must be later than checkIn”). Is this intended?
   *Assumption:* the English text is expected by `test_booking_errors.py` (“Request validation failed”),
   `test_occupied_dates_are_rejected` (“Room N is already booked”) and `test_login_is_rejected`.
   If the messages are translated, these tests will fail.
2. **Price for dates that will be rejected.** The form hides the price when nights cannot be counted
   (empty dates, 0 nights, check-out before check-in). But it shows a price for 31 nights
   (room 7: $2,480) and for check-in in the past. Should the price be hidden there too?
   *Assumption:* `test_price_is_hidden_for_wrong_dates` expects no price when nights cannot be counted.
   No test checks the price for 31 nights or for check-in in the past.
3. **Several wrong fields.** Errors come in two steps. Example: name of 1 character, wrong e-mail,
   9 guests and 0 nights. The first answer names only `name` and `email`. `guests` and `checkOut`
   can be reported only after these two are fixed. Should all of them be named at once?
   *Assumption:* `test_invalid_booking_is_rejected[several_fields]` (name, both dates, guests) and
   `test_errors_disappear_as_fields_are_fixed` (name, e-mail) expect all their wrong fields at once.
   No test checks the mixed example above.
4. **Taken dates: which field is wrong?** The app highlights only check-in. `openapi.yaml` has one example
   with `checkIn` and one without any field.
   No test relies on this: `test_occupied_dates_are_rejected` does not check the field.
5. **Values in a new form.** The app fills in the name and e-mail of the current user, room 1, 1 guest and
   a stay of 2 nights that starts in a week. Is this the right set of values?
   *Assumption:* `test_closed_window_forgets_input` expects a reopened form to have the same values
   as the first time. No test checks the values themselves.
6. **Error after editing.** The old error and highlighting stay until the form is sent again.
   Should they disappear as soon as the field is changed?
   *Assumption:* `test_errors_disappear_as_fields_are_fixed` expects them to be gone after the form is
   sent again. It will pass with either answer.
7. **Spaces in the name.** The app removes spaces around the name, so a name of 5 spaces is rejected as empty.
   §4 only says “2–100 characters”.
   *Assumption:* `test_invalid_booking_is_rejected[name_of_spaces]` expects the rejection.
   No test checks spaces around a normal name.
8. **Notes longer than 500 characters.** §4 sets the limit, but not how the form applies it. The extra text
   is cut without a message when it is typed or pasted. Should the user see a message?
   *Assumption:* `test_notes_do_not_accept_501st_character` expects that the extra character cannot be typed.
   No test checks pasting or a message.
9. **How the booking window works.** The requirements say nothing about the window itself.
   *Assumption:* the tests expect the following, as set in the test task:
   - Cancel, the cross and Escape close the window, and the input is forgotten
     (`test_closed_window_forgets_input`);
   - a double click creates one booking (`test_double_click_creates_one_booking`);
   - after a rejection the window stays open, keeps the input and highlights the wrong fields
     (`test_booking_errors.py`; `test_occupied_dates_are_rejected` without the highlighting);
   - after success the window closes (all tests that create a booking) and a notification appears
     (`test_created_booking_is_shown`, `test_double_click_creates_one_booking`);
   - the price is shown before the booking is created (`test_booking_price.py`).
