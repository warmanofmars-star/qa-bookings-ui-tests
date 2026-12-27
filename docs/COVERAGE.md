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
| BR-01 Room exists | ✅ | `test_booking_price.py`: the list has exactly rooms 1–50. The form cannot send any other room; wrong values are checked in the API project. `test_booking_table.py`: rooms 0 and 51 in the filter | — |
| BR-02 Valid dates | ✅ | `test_booking_create.py`: 1 and 30 nights, check-in today. `test_booking_errors.py`: 0 and 31 nights, check-out before check-in, check-in yesterday, empty dates. `test_booking_edit.py`: 0 and 31 nights, check-in yesterday when editing | — |
| BR-03 Number of guests | ✅ | `test_booking_create.py`: maximum for each category. `test_booking_errors.py`: maximum + 1, zero, empty. `test_booking_edit.py`: 4 guests moved from a suite to a standard room | — |
| BR-04 No overlap | ✅ | `test_booking_overlap.py`: dates taken by another user, check-in on the check-out day, place of a cancelled booking. `test_booking_edit.py`: move to dates taken by another user; new dates may overlap the old dates of the same booking. `test_booking_actions.py`: place of a deleted booking. All overlap combinations are in the API project. Simultaneous requests can take the same room ([#34](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/34)): checked in the API project, no UI test | — |
| BR-05 Price | ✅ | `test_booking_price.py`: price in the form and in the table for rooms 1, 30, 31, 45, 46, 50 with 1 and 30 nights; new price after a change of room or dates; no price when nights cannot be counted. `test_booking_create.py`: status `pending`. `test_booking_edit.py`: new price in the form, in the table and on the server after a change of room and dates. Ignored client values are in the API project | — |
| BR-06 Status changes | ✅ | `test_booking_actions.py`: buttons for each status; all three allowed changes; declined cancellation. `test_booking_edit.py`: a confirmed booking stays confirmed after editing. `test_booking_stale.py`: a cancelled booking cannot be confirmed. `test_booking_table.py`: a cancelled booking leaves the `pending` filter. All forbidden changes are in the API project. Two simultaneous requests can both change the status ([#36](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/36)): checked in the API project, no UI test | — |
| BR-07 Cancelled booking is frozen | ✅ | `test_booking_actions.py`: no edit, confirm or cancel buttons for a cancelled booking. `test_booking_stale.py`: a form opened before the cancellation is not saved | — |
| BR-08 Access to data | ✅ | `test_booking_access.py`: a user does not see a booking of another user; admin sees both, and edits, confirms and cancels a user's booking without changing its owner. `test_session.py`: the text about whose bookings are shown. `test_booking_create.py`: user and admin see the booking they created. `test_booking_table.py`: search and the counter include a booking of another user only for admin. Access by id is in the API project | — |
| BR-09 Delete | ✅ | `test_booking_actions.py`: the button is only for admin; the window names the booking id; declined and accepted deletion; the dates are free again. `test_booking_stale.py`: actions on a deleted booking. Statistics and reports after deletion are in the API project | — |
| BR-10 Statistics | ❌ | Numbers are in the API project | Statistics screen |
| BR-11 Errors | ⚠️ | `test_booking_errors.py`: the form names and highlights the wrong fields, keeps the input, creates nothing, and the error goes away after the fix. `test_booking_edit.py`: the same when editing, and the booking is not changed. `test_booking_stale.py`: errors 409 and 404 for a booking that was cancelled or deleted. `test_booking_table.py`: wrong room in the filter. `test_login.py`: login errors. Response format is in the API project | Errors on other screens |

## Other sections of the requirements

| Section | Status | Covered by | Missing |
|---|---|---|---|
| §2 Roles | ⚠️ | `test_session.py`, `test_booking_create.py`, `test_booking_access.py`: user and admin. `test_booking_actions.py`: buttons for each role | What an anonymous visitor can see |
| §3 Rooms | ✅ | `test_booking_price.py`: category, capacity and price of all 50 rooms in the form | — |
| §4 Booking fields | ✅ | `test_booking_create.py`: name of 2 and 100 characters, empty, short and 500-character notes, no 501st character. `test_booking_errors.py`: name of 0, 1 and 101 characters or only spaces; empty and wrong e-mail. `test_booking_edit.py`: each field changed alone and all together, notes cleared, wrong name and e-mail | — |
| §5 Business rules | — | See the table above | — |
| §6 Search, filters, sorting, pages | ✅ | `test_booking_table.py`: search by part of a name, in another case, in Cyrillic, with `&`, `+`, `%`, `#`; nothing found; each filter and all filters together; reset; default order and sorting by four columns in both directions, also with a filter; pages of 5, 10, 20 and 50; return to the first page; refresh; a late response. The full search matrix is in the API project | — |
| §7 Reports | ❌ | Rules are in the API project | Reports screen |
| §8 Login | ⚠️ | `test_login.py`: login, wrong data, logout. `test_session.py`: the user stays logged in after a page reload | Expired token on the screen |

## Screens

| Screen | Status | Covered by | Missing |
|---|---|---|---|
| Login | ✅ | `test_login.py`, `test_smoke.py` | — |
| Registration | ❌ | — | Everything |
| Header | ⚠️ | `test_session.py`, `test_login.py`: name, role, logout | Navigation between sections |
| Bookings table | ⚠️ | `test_booking_create.py`, `test_booking_edit.py`: every value of a new and of a changed row except creation time. `test_booking_actions.py`: buttons in the row. `test_booking_table.py`: search, filters, sorting, pages, refresh, HTML in a guest name | Creation time in the row (question 21) |
| New booking window | ✅ | `test_booking_create.py`, `test_booking_errors.py`, `test_booking_overlap.py`, `test_booking_price.py`. `test_booking_window.py`: Cancel, cross and Escape; a clean form when opened again; double click creates one booking. `test_booking_edit.py`: its own initial values after editing | — |
| Edit booking window | ✅ | `test_booking_edit.py`: booking data in the form, saving, rejection, Cancel, cross and Escape. `test_booking_stale.py`: saving after the booking was cancelled or deleted | — |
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
   `test_occupied_dates_are_rejected` and `test_booking_cannot_be_moved_to_occupied_dates`
   (“Room N is already booked”), `test_login_is_rejected`, the rejection tests in `test_booking_edit.py`
   (“Request validation failed”), `test_cancelled_booking_cannot_be_saved`
   (“A cancelled booking cannot be modified”), `test_deleted_booking_cannot_be_saved` (“Booking … not found”)
   and `test_wrong_room_in_filter_shows_error` (“roomNumber must be an integer between 1 and 50”).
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
   No test relies on this: `test_occupied_dates_are_rejected` and
   `test_booking_cannot_be_moved_to_occupied_dates` do not check the field.
5. **Values in a new form.** The app fills in the name and e-mail of the current user, room 1, 1 guest and
   a stay of 2 nights that starts in a week. Is this the right set of values?
   *Assumption:* `test_closed_window_forgets_input` expects a reopened form to have the same values
   as the first time, and `test_new_booking_after_edit` expects the same after editing another booking.
   No test checks the values themselves.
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
     (`test_closed_window_forgets_input`, `test_closed_edit_window_saves_nothing`);
   - a double click creates one booking (`test_double_click_creates_one_booking`);
   - after a rejection the window stays open, keeps the input and highlights the wrong fields
     (`test_booking_errors.py`, `test_booking_edit.py`; `test_occupied_dates_are_rejected` and
     `test_booking_cannot_be_moved_to_occupied_dates` without the highlighting);
   - after success the window closes (all tests that create a booking) and a notification appears
     (`test_created_booking_is_shown`, `test_double_click_creates_one_booking`, `test_booking_edit.py`);
   - the price is shown before the booking is created (`test_booking_price.py`) or changed
     (`test_edit_form_shows_booking`, `test_price_follows_new_room_and_dates`);
   - the title of the edit window contains the booking id (`test_edit_form_shows_booking`).
10. **May a user confirm their own booking?** §2 lets a user create, view, edit and cancel bookings and does not
    mention confirming. BR-06 does not limit the role. In the app a user has the button, and it works.
    *Assumption:* `test_row_offers_only_allowed_actions[user-pending]` expects the button and
    `test_status_is_changed[pending-confirmed]` expects it to work. If only admin may confirm,
    both tests must be changed.
11. **Confirmation and notifications.** The requirements do not say which actions ask for confirmation or what
    the messages say. In the app Cancel and Delete ask, Confirm does not. Escape does not close
    the confirmation window, although it closes the booking window. Is this intended?
    *Assumption:* `test_status_is_changed`, `test_declined_cancellation_changes_nothing`,
    `test_declined_deletion_keeps_booking` and `test_admin_deletes_booking` expect the window for Cancel and Delete,
    no window for Confirm, and the booking id in the window for Delete.
    `test_status_is_changed`, `test_admin_deletes_booking` and `test_booking_edit.py` expect the titles
    “Статус изменён”, “Бронирование удалено” and “Бронирование обновлено”.
    No test checks Escape in the confirmation window.
12. **The table after an error.** If a booking was cancelled or deleted elsewhere, the action shows an error,
    but the table is not refreshed: the row keeps the old status and all the old buttons.
    Should the table be refreshed? No test checks this.
13. **Edit button for a booking cancelled elsewhere.** The form opens as usual, with no message that the booking
    can no longer be changed. The error appears only after Save. Should the form open at all?
    No test checks this.
14. **The form after a failed save.** If the booking was cancelled or deleted elsewhere, the form stays open
    with the error text but without the error code; the notifications for other actions show the code.
    *Assumption:* `test_cancelled_booking_cannot_be_saved` and `test_deleted_booking_cannot_be_saved` expect
    the error inside the form. They do not check that the form stays open.
    `test_cancelled_booking_cannot_be_confirmed` and `test_action_on_deleted_booking_shows_error` expect
    the code in the notification.
15. **Double click on Confirm.** The button is not blocked, so two requests are sent. In three tries of three both got `200` and
    two success notifications appeared. When the requests were slowed down, the second got `409`, and the user saw
    a success and an error together. The booking is confirmed once in both cases. Two `200` answers contradict
    BR-06 (a change to the same status is `409`): this is a defect of the server, confirmed in the API project:
    https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/36. What the screen should do is
    not described. No test checks this. A double click on Save sends one request and shows one notification.
16. **How the table works.** §6 describes the request to the server, not the screen.
    *Assumption:* the tests in `test_booking_table.py` expect the following, as set in the test task
    or as the app does now:
    - the counter “Показано X–Y из N” and the page number “page / pages”; “Назад” is disabled on the first page
      and “Вперёд” on the last one (`test_pages_show_every_booking_once` and all tests that check the list);
    - page sizes 5, 10, 20 and 50 (`test_pages_show_every_booking_once`);
    - the text “Бронирований не найдено” and “Показано 0–0 из 0” for an empty list (`test_nothing_found`);
    - the first click on a header sorts in ascending order, the second in descending order, and an arrow shows
      the direction (`test_sorting`, `test_newest_bookings_are_first_by_default`);
    - a new filter, sorting or page size opens the first page (`test_change_returns_to_first_page`);
    - “Сбросить” clears the fields and the sorting (`test_reset_clears_filters_and_sorting`);
    - “Обновить” keeps the filters (`test_refresh_shows_new_booking_and_keeps_filters`);
    - after a cancellation the list is loaded again with the same filter
      (`test_cancelled_booking_leaves_pending_filter`);
    - a late response to an old filter is ignored (`test_late_response_does_not_replace_newer_one`);
    - HTML in a guest name is shown as text (`test_html_in_name_is_shown_as_text`).

    “Сбросить” does not change the page size. Should it go back to 10? No test checks this.
17. **The only row on the last page is deleted.** With 6 bookings and 5 per page, delete the booking on page 2.
    The table says “Бронирований не найдено”, “Показано 6–5 из 5” and “2 / 1”, although 5 bookings are left.
    “Назад” can be clicked. This looks like a defect. Should the previous page be opened? No test checks this.
18. **The table after a wrong filter.** For room 0 or 51 an error appears, and the table says “Не удалось загрузить
    список”. But the counter and the page number stay from the previous list (“Показано 6–10 из 12”, “2 / 3”), and
    “Вперёд” can still be clicked: it only repeats the error. Should they be cleared?
    `test_wrong_room_in_filter_shows_error` checks only the error.
19. **“Заезд с” later than “Заезд по”.** The list is empty, as if nothing was found, with no message about
    the wrong dates. Should there be one? No test checks this.
20. **How long filters are kept.** Filters, sorting, page size and page number stay after a booking is changed and
    after a visit to another section. A page reload clears all of them. Is this intended?
    Only the filter after a cancellation is tested (`test_cancelled_booking_leaves_pending_filter`).
21. **Time zone of “Создано”.** The time is shown in the time zone of the browser, and the zone is not named:
    `2026-12-27T17:00Z` is “28.12.2026, 02:00” in Tokyo. The server compares check-in with the date in UTC (BR-02).
    Which time zone is right? No test checks the creation time.
22. **Delay in the search and room filters.** The request is sent about 0.3 seconds after typing. If the user clicks
    “Вперёд” during this time, page 2 opens and then the table goes back to page 1. Is this acceptable?
    No test checks this: the tests wait until the request of the filter is sent.
