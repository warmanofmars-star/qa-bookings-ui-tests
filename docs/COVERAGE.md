# UI test coverage map

What the UI tests check, and what is still missing.
Expected behaviour comes from `REQUIREMENTS.md` and `openapi.yaml` of QA Bookings, never from the app itself.
Rules that cannot be seen on the screen are checked by the API project:
[qa-bookings-api-tests](https://github.com/warmanofmars-star/qa-bookings-api-tests).

**Status:** ✅ covered · ⚠️ partly covered · ❌ not covered yet

All file names below are in `tests/`.

## Results by build

Results on 31 December 2026: `python -m pytest -n 6`, then `python -m pytest -m serial`.

| Build | Tests | Passed | xfailed | Failed |
|---|---|---|---|---|
| 3.0.0 | 315 | 282 | 33 | 0 |
| 3.1.0-rc | 315 | 254 | 61 | 0 |

`xfailed` means that the test failed because of a [known defect](#known-defects). With `--no-known-defects`
these tests are reported as failed. No known UI defect is fixed in 3.1.0-rc.

Dependabot proposes new versions of the test tools every month, and each of its pull requests runs all tests on both builds: [development.md](development.md#dependabot).

## Business rules

| Rule | Status | Covered by | Missing |
|---|---|---|---|
| BR-01 Room exists | ✅ | `test_booking_price.py`: the list has exactly rooms 1–50. The form cannot send any other room; wrong values are checked in the API project. `test_booking_table.py`: rooms 0 and 51 in the filter. `test_rooms.py`: the “Номера” section shows exactly rooms 1–50 | — |
| BR-02 Valid dates | ✅ | `test_booking_create.py`: 1 and 30 nights, check-in today. `test_booking_errors.py`: 0 and 31 nights, check-out before check-in, check-in yesterday, empty dates. `test_booking_edit.py`: 0 and 31 nights, check-in yesterday when editing. `test_rooms.py`: search for 1 and 30 nights; no dates, 0 and 31 nights, check-out before check-in and check-in yesterday are rejected | Known defect of 3.1.0-rc: 0 nights are accepted ([api#3](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/3)) |
| BR-03 Number of guests | ✅ | `test_booking_create.py`: maximum for each category. `test_booking_errors.py`: maximum + 1, zero, empty. `test_booking_edit.py`: 4 guests moved from a suite to a standard room. `test_rooms.py`: search for 1–4 guests | — |
| BR-04 No overlap | ✅ | `test_booking_overlap.py`: dates taken by another user, check-in on the check-out day, place of a cancelled booking. `test_booking_edit.py`: move to the same and to partly occupied dates of another user; new dates may overlap the old dates of the same booking. `test_booking_actions.py`: place of a deleted booking. `test_rooms.py`: a room with a `pending` or `confirmed` booking, also of another user, is not shown as free; a cancelled booking does not hide it; two partial overlaps and both touching dates; all suites booked; a room taken after the search. All overlap combinations are in the API project. Simultaneous requests can take the same room ([#34](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/34)): checked in the API project, no UI test | Known defect of 3.1.0-rc: partly occupied dates are accepted ([api#10](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/10)) |
| BR-05 Price | ✅ | `test_booking_price.py`: price in the form and in the table for rooms 1, 30, 31, 45, 46, 50 with 1 and 30 nights; new price after a change of room or dates; no price when nights cannot be counted. `test_booking_create.py`: status `pending`. `test_booking_edit.py`: new price in the form, in the table and on the server after a change of room and dates. `test_rooms.py`: price for the whole stay on all 50 cards for 1 and 30 nights; the same price in the form opened from a card. Ignored client values are in the API project | — |
| BR-06 Status changes | ✅ | `test_booking_actions.py`: buttons for each status; all three allowed changes; declined cancellation. `test_booking_edit.py`: a confirmed booking stays confirmed after editing. `test_booking_stale.py`: a cancelled booking cannot be confirmed. `test_booking_table.py`: a cancelled booking leaves the `pending` filter. All forbidden changes are in the API project. Two simultaneous requests can both change the status ([#36](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/36)): checked in the API project, no UI test | — |
| BR-07 Cancelled booking is frozen | ✅ | `test_booking_actions.py`: no edit, confirm or cancel buttons for a cancelled booking. `test_booking_stale.py`: a form opened before the cancellation is not saved | — |
| BR-08 Access to data | ⚠️ | `test_booking_access.py`: a user does not see a booking of another user; admin sees both, and edits, confirms and cancels a user's booking without changing its owner. `test_session.py`: the text about whose bookings are shown. `test_booking_create.py`: user and admin see the booking they created. `test_booking_table.py`: search and the counter include a booking of another user only for admin. `test_rooms.py`: a room booked by another user is not free, although the user does not see the booking. `test_statistics.py`: a booking of another user is counted only for admin. `test_reports.py`: the file of a user has no booking of another user, the file of admin has both. `test_user_switch.py`: after another user logs in in the same tab, the bookings table, the booking form and the statistics have no data of the previous user. `test_guest.py`: a guest sees no bookings, statistics or reports; a page reload and the Back button after logout do not return them. `test_expired_login.py`: with an expired login the sections and rows of the user are hidden. `test_user_switch.py`: the same after a failed request for the statistics or the table. `test_user_switch.py`: “Изменить” in a row left by the previous user does not open the booking. `test_expired_login.py`: a late list of bookings of the previous login does not replace the new one. `test_user_switch.py`: other late answers of the previous login: the statistics, “Изменить”, a new, saved or confirmed booking, a report order; a late answer to an earlier login. Access by id is in the API project | After a change of user in the same tab: the list of reports, the screen before the server answers, the numbers after a failed request and the guest name in the search are a known defect ([#11](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/11)); the other filters are not checked (question 32). Late successful answers of the previous login show data of the previous user: [#33](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/33), known defect. A late answer to an earlier login replaces the user: [#34](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/34), known defect (question 54). An expired login leaves the booking window with guest data open: [#16](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/16), known defect. On 3.1.0-rc “Изменить” in a row of the previous user opens the booking: [api#12](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/12), known defect |
| BR-09 Delete | ✅ | `test_booking_actions.py`: the button is only for admin; the window names the booking id; declined and accepted deletion; the dates are free again. `test_booking_stale.py`: actions on a deleted booking. `test_statistics.py`: a deleted confirmed booking is not counted for admin and for its owner. `test_reports.py`: a deleted booking is not in the file | Known defect of 3.1.0-rc: a deleted booking stays in the statistics ([api#20](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/20)) |
| BR-10 Statistics | ✅ | `test_statistics.py`: the total is the sum by status and by category for user and admin; a new booking of each category; revenue after all three status changes; deletion, for admin and for the owner; a booking of another user. The tests compare the numbers before and after an action. Exact numbers are in the API project | Deletion on 3.1.0-rc: [api#20](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/20), known defect |
| BR-11 Errors | ⚠️ | `test_booking_errors.py`: the form names and highlights the wrong fields, keeps the input, and the error goes away after the fix; before that the test checks that the server created nothing. `test_booking_edit.py`: the same when editing, and the booking is not changed. `test_booking_stale.py`: errors 409 and 404 for a booking that was cancelled or deleted. `test_booking_table.py`: wrong room in the filter. `test_rooms.py`: wrong dates in the room search; a room taken after the search. `test_login.py`: login errors, a malformed e-mail is named. `test_registration.py`: each wrong field and a taken e-mail. `test_expired_login.py`: the message about an expired login. `test_failed_loading.py`: a server error, a lost connection, HTML instead of JSON and no answer when data is loaded and when the app is opened; a retry shows real data. `test_failed_saving.py`: the same for login, registration, saving a booking and the row actions: no false success, the input is kept, a retry saves once. `test_reports.py`: an error when a report is ordered, checked or downloaded. Response format is in the API project | Known defects after a failed request: no message ([#18](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/18), [#20](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/20)), the booking window does not open ([#19](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/19)), numbers of the previous user ([#11](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/11)), a report that stays `processing` ([#12](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/12)). A malformed e-mail in the login form is not named ([api#26](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/26)). On 3.1.0-rc a rejected new booking has no list of fields and no highlighting ([api#2](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/2)) |

## Other sections of the requirements

| Section | Status | Covered by | Missing |
|---|---|---|---|
| §2 Roles | ⚠️ | `test_session.py`, `test_booking_create.py`, `test_booking_access.py`: user and admin. `test_booking_actions.py`: buttons for each role. `test_guest.py`, `test_registration.py`: a guest can open the login and registration forms, register and log in; a new user has the role `user` | Rooms without login: [#9](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/9), known defect |
| §3 Rooms | ✅ | `test_booking_price.py`: category, capacity and price of all 50 rooms in the form. `test_rooms.py`: the same on the room cards; search by guests, by category and by both | — |
| §4 Booking fields | ✅ | `test_booking_create.py`: name of 2 and 100 characters, empty, short and 500-character notes, no 501st character. `test_booking_errors.py`: name of 0, 1 and 101 characters or only spaces; empty and wrong e-mail. `test_booking_edit.py`: each field changed alone and all together, notes cleared, wrong name and e-mail. `test_booking_create.py`: creation time in the row | Creation time on 3.1.0-rc: [api#13](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/13), known defect |
| §5 Business rules | — | See the table above | — |
| §6 Search, filters, sorting, pages | ✅ | `test_booking_table.py`: search by part of a name, in another case, in Cyrillic, with `&`, `+`, `%`, `#`; nothing found; each filter and all filters together; reset; default order and sorting by four columns in both directions, also with a filter; pages of 5, 10, 20 and 50; return to the first page; refresh; a late response. The full search matrix is in the API project | — |
| §7 Reports | ✅ | `test_reports.py`: `processing`, then `ready`; the download and the file name; the header and all columns; names with a comma, quotes and Cyrillic; the number of rows; the filter by each status; a report prepared while another section is open; the `failed` status; ordering and downloading again after a `500`. A download before the report is ready (`409`) is in the API project | A report stays `processing` after one `500` answer to a status check: [#12](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/12), known defect |
| §8 Login | ⚠️ | `test_login.py`: login, wrong data, an e-mail of a wrong format, logout. `test_session.py`: the user stays logged in after a page reload. `test_user_switch.py`: logout and login of another user in the same tab. `test_registration.py`: a new user logs in with the password from the registration; the password is hidden. `test_expired_login.py`: expired login when a section is opened, a report is ordered, a booking is saved, confirmed, cancelled or deleted; a broken token in the saved login; a late answer to a request of the previous login, after an expired login and after a logout, for the same and for another user. `test_failed_loading.py`: the saved login is kept when it cannot be checked. `test_failed_saving.py`: login after an error | The empty page while the check of the saved login has no answer (question 45). No message after a failed check ([#18](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/18)), a double click on “Зарегистрироваться” ([#15](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/15)), the booking window after an expired login ([#16](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/16)), a late `401` that closes the new login ([#31](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/31)) and a late answer to an earlier login that replaces the new one ([#34](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/34)) are known defects, and so is the error for an e-mail of a wrong format ([api#26](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/26)) |

## Screens

| Screen | Status | Covered by | Missing |
|---|---|---|---|
| Login | ✅ | `test_login.py`, `test_smoke.py`. `test_failed_saving.py`: a failed login | The error for an e-mail of a wrong format does not name the field: [api#26](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/26), known defect |
| Registration | ⚠️ | `test_registration.py`: registration, login and the first booking; name of 2 and 100 characters, password of 8 and 64; name of 0, 1 and 101 characters, password of 0, 7 and 65, empty and wrong e-mail; correction after an error; taken e-mail; double click; hidden password; HTML in the name. `test_failed_saving.py`: a failed registration | A double click sends two requests and can create two users: [#15](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/15), known defect. The cause on the server is [#35](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/35) of the API project |
| Header | ✅ | `test_session.py`, `test_login.py`: name, role, logout. `test_rooms.py`: the menu opens each of the four sections | — |
| Bookings table | ⚠️ | `test_booking_create.py`, `test_booking_edit.py`: every value of a new and of a changed row; creation time of a new booking in UTC. `test_booking_actions.py`: buttons in the row. `test_booking_table.py`: search, filters, sorting, pages, refresh, HTML in a guest name. `test_failed_loading.py`, `test_failed_saving.py`: failed loading and failed row actions | Creation time in another time zone (question 21). On 3.1.0-rc there is a dash instead of the time: [api#13](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/13), known defect |
| New booking window | ✅ | `test_booking_create.py`, `test_booking_errors.py`, `test_booking_overlap.py`, `test_booking_price.py`. `test_booking_window.py`: Cancel, cross and Escape; a clean form when opened again; double click creates one booking. `test_booking_edit.py`: its own initial values after editing. `test_failed_saving.py`: failed saving, HTML instead of JSON, a lost answer | The window does not open after a `500` answer to `GET /api/info` ([#19](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/19)) or while `GET /api/rooms` fails ([#20](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/20)): known defects |
| Edit booking window | ✅ | `test_booking_edit.py`: booking data in the form, saving, rejection, Cancel, cross and Escape. `test_booking_stale.py`: saving after the booking was cancelled or deleted. `test_expired_login.py`: saving with an expired login. `test_failed_saving.py`: failed saving | The new and the edit window stay open over the login form: [#16](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/16), known defect |
| Rooms | ⚠️ | `test_rooms.py`: list of all rooms, search, filters, nothing found, errors, return to the full list, booking from a card with and without a search, closed form. `test_failed_loading.py`: failed list and failed search | A late response replaces a newer result, also when the full list is late: [#8](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/8), known defect |
| Statistics | ✅ | `test_statistics.py`: all numbers, the text about whose bookings are counted, “Обновить”. `test_user_switch.py`: another user in the same tab. `test_failed_loading.py`: failed loading | Before the server answers or after an error when the user was changed: [#11](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/11), known defect. Late statistics of the previous user: [#33](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/33), known defect |
| Reports | ⚠️ | `test_reports.py`: order, waiting, filter, number of rows, download, failure; a `500` answer to the order, the status check and the download | Creation time in the row. A change of user ([#11](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/11)) and a logout or one `500` answer during the preparation ([#12](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/12)) are known defects, and so is a report of the previous user added by a late answer ([#33](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/33)) |

## Known defects

The tests below expect the right behaviour and fail because of a defect in the app. The register
`tests/known_defects.yaml` marks them as `xfailed` on the listed builds. How it works: [development.md](development.md)
(in Russian).

`ui#N` is an issue of this project, `api#N` is an issue of the
[API project](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues): the cause is on the server,
and the UI test shows what the user sees.

| Issue | Defect | Builds | Tests |
|---|---|---|---|
| [ui#6](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/6) | The table is empty after the only booking on the last page is deleted | 3.0.0, 3.1.0-rc | `test_booking_table.py`: `test_only_booking_on_last_page_is_deleted` |
| [ui#8](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/8) | A late response to an old room search, or a late full list, replaces the new result | 3.0.0, 3.1.0-rc | `test_rooms.py`: `test_late_search_response_does_not_replace_newer_one`, 2 cases; `test_slow_full_list_does_not_replace_search_result` |
| [ui#9](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/9) | An anonymous visitor cannot see rooms (§2) | 3.0.0, 3.1.0-rc | `test_rooms.py`: `test_anonymous_visitor_sees_rooms` |
| [ui#11](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/11) | Data of the previous user stays in the tab after logout (BR-08) | 3.0.0, 3.1.0-rc | `test_reports.py`: `test_next_user_does_not_see_reports_of_previous_one`; `test_user_switch.py`: `test_previous_bookings_are_not_shown_before_response`, `test_previous_statistics_are_not_shown_before_response`, `test_previous_statistics_are_not_shown_after_error`, `test_previous_counter_is_not_shown_after_error`, `test_guest_name_in_search_is_cleared` |
| [ui#12](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/12) | A report stays in `processing` after one failed status check: after a logout during the preparation or a `500` answer | 3.0.0, 3.1.0-rc | `test_reports.py`: `test_report_becomes_ready_after_new_login`, `test_report_becomes_ready_after_failed_check` |
| [ui#15](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/15) | A double click on “Зарегистрироваться” sends two requests and can create two users with the same e-mail | 3.0.0, 3.1.0-rc | `test_registration.py`: `test_double_click_creates_one_user`, 2 cases |
| [ui#16](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/16) | The booking window with guest data stays open over the login form after the login expires | 3.0.0, 3.1.0-rc | `test_expired_login.py`: `test_booking_window_is_closed`, 2 cases |
| [ui#18](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/18) | No message when the saved login cannot be checked because of a server or network error | 3.0.0, 3.1.0-rc | `test_failed_loading.py`: `test_failed_check_of_saved_login_shows_error`, 2 cases |
| [ui#19](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/19) | “Новое бронирование” does nothing after one `500` answer of `GET /api/info` until the page is reloaded | 3.0.0, 3.1.0-rc | `test_failed_loading.py`: `test_new_booking_opens_after_failed_info[500]` |
| [ui#20](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/20) | “Новое бронирование” does nothing and shows no error when the list of rooms cannot be loaded | 3.0.0, 3.1.0-rc | `test_failed_loading.py`: `test_new_booking_without_rooms_shows_error` |
| [ui#31](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/31) | A late `401` for a request of the previous login closes the new login | 3.0.0, 3.1.0-rc | `test_expired_login.py`: `test_late_401_does_not_close_new_login`; `test_late_401_after_logout_does_not_close_new_login`, 2 cases |
| [ui#33](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/33) | A late successful answer of the previous login shows data of the previous user to the next one (BR-08) | 3.0.0, 3.1.0-rc | `test_user_switch.py`: `test_late_statistics_do_not_replace_new_ones`, `test_late_booking_does_not_open_for_next_user`, `test_late_booking_does_not_open_over_login_form`, `test_late_success_does_not_name_previous_guest`, 3 cases; `test_late_report_is_not_added_for_next_user` |
| [ui#34](https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/34) | A late answer to an earlier login replaces the user who has already logged in (BR-08) | 3.0.0, 3.1.0-rc | `test_user_switch.py`: `test_late_login_does_not_replace_newer_one` |
| [api#2](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/2) | A rejected new booking: the form shows only a bare text, the wrong fields are not listed and not highlighted (BR-11) | 3.1.0-rc | `test_booking_errors.py`: `test_invalid_booking_is_rejected`, 18 cases (all except `0_nights`); `test_check_in_yesterday_is_rejected`, `test_errors_disappear_as_fields_are_fixed` |
| [api#3](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/3) | A booking for 0 nights and $0 is saved instead of an error, new or edited (BR-02) | 3.1.0-rc | `test_booking_errors.py`: `test_invalid_booking_is_rejected[0_nights]`; `test_booking_edit.py`: `test_invalid_change_is_rejected[0_nights]` |
| [api#10](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/10) | A booking for partly occupied dates is saved, new or moved (BR-04) | 3.1.0-rc | `test_booking_overlap.py`: `test_occupied_dates_are_rejected`; `test_booking_edit.py`: `test_booking_cannot_be_moved_to_occupied_dates[partly_occupied]` |
| [api#12](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/12) | “Изменить” in a row of the previous user opens the booking with guest data (BR-08). The row itself is ui#11 | 3.1.0-rc | `test_user_switch.py`: `test_edit_in_previous_row_does_not_open_booking` |
| [api#13](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/13) | The column “Создано” shows a dash instead of the creation time | 3.1.0-rc | `test_booking_create.py`: `test_creation_time_is_shown` |
| [api#20](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/20) | A deleted booking is still counted in the statistics (BR-09, BR-10) | 3.1.0-rc | `test_statistics.py`: `test_deleted_booking_is_not_counted`, `test_deleted_booking_is_not_counted_for_owner` |
| [api#26](https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/26) | Login with a malformed e-mail says “Email or password is incorrect” and does not name the e-mail field | 3.0.0, 3.1.0-rc | `test_login.py`: `test_wrong_email_format_is_named_in_error` |

On 3.1.0-rc `test_invalid_booking_is_rejected[0_nights]` belongs to two entries: now the booking is accepted (api#3);
when that is fixed, the error will still be shown in the wrong form (api#2).

## Open questions

The requirements do not describe this behaviour, or do not describe it fully.
Some tests still rely on it. Such a test is an **assumption**: it follows the test task or what the app
does now, not a requirement. If the answer is different, the test must be changed.

1. **Language of errors.** The screen is in Russian, but messages from the server are in English
   (“Request validation failed”, “checkOut must be later than checkIn”). Is this intended?
   *Assumption:* the English text is expected by `test_booking_errors.py` (“Request validation failed”),
   `test_occupied_dates_are_rejected` and `test_booking_cannot_be_moved_to_occupied_dates`
   (“Room N is already booked”), `test_login_is_rejected`, `test_wrong_email_format_is_named_in_error`, the rejection tests in `test_booking_edit.py`
   (“Request validation failed”), `test_wrong_value_is_rejected_and_can_be_fixed` (“Request validation failed”),
   `test_taken_email_is_rejected` (“… already exists”), `test_cancelled_booking_cannot_be_saved`
   (“A cancelled booking cannot be modified”), `test_deleted_booking_cannot_be_saved` (“Booking … not found”),
   `test_wrong_room_in_filter_shows_error` (“roomNumber must be an integer between 1 and 50”)
   and `test_room_taken_after_search_cannot_be_booked` (“Room N is already booked”).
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
   No test relies on this: `test_occupied_dates_are_rejected`, `test_booking_cannot_be_moved_to_occupied_dates`
   and `test_room_taken_after_search_cannot_be_booked` do not check the field.
5. **Values in a new form.** The app fills in the name and e-mail of the current user, room 1, 1 guest and
   a stay of 2 nights that starts in a week. Is this the right set of values?
   *Assumption:* `test_closed_window_forgets_input` expects a reopened form to have the same values
   as the first time, and `test_new_booking_after_edit` expects the same after editing another booking.
   `test_next_user_does_not_see_data_of_previous_one` expects the name and e-mail of the current user.
   No test checks the other values.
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
    “Назад” can be clicked. This looks like a defect: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/6.
    Should the previous page be opened? `test_only_booking_on_last_page_is_deleted` expects the bookings that are left,
    no such message and a correct counter. It does not check the page number.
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
    Which time zone is right? `test_creation_time_is_shown` opens the browser in UTC, where both answers give the same
    text, so it passes with either answer. *Assumption:* the format is `DD.MM.YYYY, HH:MM`, as the app does now.
    No test checks another time zone.
22. **Delay in the search and room filters.** The request is sent about 0.3 seconds after typing. If the user clicks
    “Вперёд” during this time, page 2 opens and then the table goes back to page 1. Is this acceptable?
    No test checks this: the tests wait until the request of the filter is sent.
23. **A late response in the room search.** If the response to an old search comes after the response to a new one,
    the old result replaces the new one: the fields say `deluxe`, but the cards are suites. The same happens if
    “Все номера” is clicked, or the section is opened again, before the search is answered. In the same way a slow
    full list replaces the result of a quick search. The bookings table ignores late responses (question 16).
    This looks like a defect: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/8.
    `test_late_search_response_does_not_replace_newer_one` checks a second search and “Все номера”,
    `test_slow_full_list_does_not_replace_search_result` checks a slow full list.
24. **How the room search works.** `openapi.yaml` describes the request, not the screen.
    *Assumption:* the tests in `test_rooms.py` expect the following, as set in the test task or as the app does now:
    - the menu has four sections, only one is shown, and its item is highlighted (`test_menu_opens_section`);
    - without dates all rooms are listed with the price per night, also after “Все номера”
      (`test_all_rooms_are_listed`, `test_all_rooms_are_shown_again_after_search`);
    - the summary shows the number of rooms, the dates and the nights, and the cards show the price for the whole stay
      (`test_search_shows_price_for_whole_stay` and all tests that check the result of a search);
    - the text “Нет свободных номеров по заданным условиям” for an empty result
      (`test_no_rooms_for_impossible_filters`, `test_no_rooms_when_whole_category_is_booked`);
    - an error appears as a notification with the code and the field names (`test_search_without_dates_is_rejected`,
      `test_search_for_wrong_period_is_rejected`, `test_search_from_yesterday_is_rejected`);
    - the form opened from a card has its room, and after a search also the dates and the guests
      (`test_form_without_search_has_room_from_card`, `test_booking_from_card_after_search`);
    - after a booking is created the “Бронирования” section opens (`test_booking_from_card_after_search`,
      `test_room_booked_from_card_is_not_free_anymore`); after the form is closed “Номера” stays open
      (`test_closed_form_creates_nothing`).
25. **The screen after a search error.** The cards and the summary of the previous search stay, next to the new wrong
    dates in the fields. The fields are not highlighted, unlike in the booking form. Should the old result be cleared?
    The tests of search errors check only the notification.
26. **“Все номера” and return to the section.** Both show the full list, but the dates, guests and category stay
    in the fields, so the filled fields do not match the list. Should the fields be cleared, or the search repeated?
    `test_all_rooms_are_shown_again_after_search` checks only the list.
27. **What the form takes from the search.** “Забронировать” uses the current values of the fields, not of the search
    whose result is shown. Example: search for 2 nights, change the dates to 5 nights without a new search. The card says
    $280, the form opens with the new dates and $700. In the full list the form can also get 4 guests for a standard
    room. Which values are right? `test_booking_from_card_after_search` does not change the fields after the search.
    Without dates the form keeps its usual values (question 5): `test_form_without_search_has_room_from_card`
    checks only the room.
28. **Cards after a booking.** The cards are not refreshed after a rejection because the room is taken: the room is still
    shown as free. After a successful booking the user is in another section, and a return shows the full list.
    Should the cards be refreshed? `test_room_booked_from_card_is_not_free_anymore` starts a new search,
    `test_room_taken_after_search_cannot_be_booked` does not check the cards.
    A double click on “Забронировать” opens one form with the right values; no test checks this.
29. **Rooms without login.** §2 lets an anonymous visitor see rooms and their availability, and the API allows it.
    The app shows only the login screen, without the menu. Should the section be open to everyone?
    Reported: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/9.
    `test_anonymous_visitor_sees_rooms` expects the menu item “Номера”, the full list and the search.
    *Assumption:* the section is opened from the same menu as after login.
30. **Reports of the previous user.** After logout and login of another user in the same tab, “Отчёты” still shows
    the reports of the previous user: the id, the filter, the creation time and the number of rows. The file cannot
    be downloaded: the server answers `404`, and the user sees “Не удалось скачать отчёт”. This contradicts BR-08 and
    looks like a defect: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/11.
    Checked by `test_next_user_does_not_see_reports_of_previous_one`.
31. **The screen before the server answers.** After a change of user in the same tab, the bookings table and the statistics
    show the data of the previous user until the server answers. “Изменить” in such a row must not open the booking:
    `test_edit_in_previous_row_does_not_open_booking`. On 3.1.0-rc it does (https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/12).
    When the row is gone (ui#11 is fixed), this test is skipped: there is nothing to click. With a slow server this is easy to see. After a failed
    request the statistics and the counter of the bookings table (“Показано 1–10 из 11”) keep the numbers of the previous
    user until a request succeeds. This contradicts BR-08 and looks like a defect:
    https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/11.
    Checked by `test_previous_bookings_are_not_shown_before_response` and
    `test_previous_statistics_are_not_shown_before_response`. `test_next_user_does_not_see_data_of_previous_one` checks
    the screen after the answer, `test_previous_statistics_are_not_shown_after_error` and
    `test_previous_counter_is_not_shown_after_error` check a failed request.
32. **Filters after a change of user.** The filters, sorting and page size of the bookings table stay for the next user,
    with the guest name typed by the previous one. The new user can see an empty table although they have bookings.
    The login form also keeps the previous e-mail. Should all of this be cleared on logout? The guest name is
    part of https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/11 and is checked by
    `test_guest_name_in_search_is_cleared`. No test checks the other filters, the sorting, the page size and the e-mail.
33. **How long the list of reports is kept.** A page reload clears the list, also when a report is being prepared.
    `openapi.yaml` has no request for a list of reports, so the user cannot find an old report again.
    Is this intended? No test checks this.
34. **A report whose status check failed.** After one error the app never asks for the status again, and the row stays
    `processing`. This happens after a `500`, and also after a logout during the preparation: the login screen shows
    “401 UNAUTHORIZED”, and when the same user logs in again, the report never becomes ready. If another user logs in,
    they see “404 NOT_FOUND” with the id of a report that is not theirs. This looks like a defect: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/12.
    `test_report_becomes_ready_after_new_login` checks the logout, `test_report_becomes_ready_after_failed_check`
    checks one `500` answer. No test checks the login of another user.
35. **Double click on “Сформировать CSV”.** The button is not blocked: two requests are sent and two equal reports appear.
    A double click in the booking form creates one booking (question 9). Should it be the same here? No test checks this.
    Two reports with different filters ordered one after another both become ready with the right number of rows.
36. **How the statistics and reports screens work.** The requirements describe the requests, not the screens.
    *Assumption:* the tests expect the following, as set in the test task or as the app does now:
    - the texts “По вашим бронированиям.” and “По всем бронированиям гостиницы (admin).” (`test_total_is_sum_of_parts`);
    - “Обновить” loads new numbers (`test_refresh_counts_new_booking`, `test_deleted_booking_is_not_counted`,
      `test_booking_of_other_user_is_counted_only_for_admin`), and so does opening the section again
      (`test_revenue_counts_only_confirmed`, `test_deleted_booking_is_not_counted`);
    - the row of a report shows the filter, the status and the number of rows, and the download button appears only for
      `ready` (`test_user_downloads_report`, `test_report_with_status_filter`, `test_failed_report_cannot_be_downloaded`);
    - the file name contains the id of the report, as in the example in `openapi.yaml` (all tests that download a file);
    - a report becomes ready while another section is open
      (`test_admin_report_is_prepared_while_other_section_is_open`).
37. **How long “a few seconds” is.** §7 gives no limit. *Assumption:* the tests in `test_reports.py` wait up to 15 seconds.
38. **Encoding of the file.** The file is in UTF-8 without a BOM. Excel may show Cyrillic names incorrectly.
    Should there be a BOM? `test_user_downloads_report` passes with either answer.
39. **After registration.** The app does not log the new user in: the login form opens with the e-mail filled in and
    the message “Регистрация успешна”. The requirements do not describe this step.
    *Assumption:* all tests in `test_registration.py` that register a user expect this title and the login form.
    If the app logs the user in at once, they must be changed.
40. **Registration form after an error and after success.** The wrong field is named in the text but not highlighted,
    unlike in the booking form. After a successful registration the name, the e-mail and the password stay in the hidden
    form, also after login and logout. The next person at the same computer can open “Регистрация” and see them (the
    password as dots), until the page is reloaded. Should the form be cleared and the field highlighted?
    No test checks this.
41. **What an expired login looks like.** §8 sets only the answer `401`.
    *Assumption:* the tests in `test_expired_login.py` expect the following, as set in the test task or as the app does now:
    - the login form opens, and a notification says “… войдите снова” (`expect_asked_to_log_in`);
    - an open booking window is closed (`test_booking_window_is_closed`). Now it stays open over the login form with
      the guest data, and the next user can see it, which contradicts BR-08. Reported: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/16.
      If the window is closed, the entered data is lost. Should it be kept for the same user after the new login?
      No test checks this;
    - the broken token in the saved login opens the login form (`test_saved_broken_token_opens_login_form` does not
      check the message).

    A second notification repeats the error in English (“401 UNAUTHORIZED, Access token is invalid”). Is it needed?
42. **Expired login in “Номера” and “Отчёты”.** These sections send no protected request when they are opened, so the
    header still shows the user, and the reports ordered earlier stay on the screen. The user learns about the expired
    login only after the next action. Is this acceptable? `test_rooms_are_shown_with_expired_login` expects the rooms
    because §2 gives them to everyone. `test_report_order_asks_to_log_in` orders a report. No test checks that the
    list of reports is hidden before that.
43. **Logout in another tab.** After a logout in one tab, the second tab of the same browser keeps working as the user:
    it opens the statistics and the bookings and creates a new booking. Only a page reload shows the login form. The
    requirements have no logout request, and the token is valid until it expires (§8). Should a logout close all tabs?
    No test checks this.
44. **Second click on “Зарегистрироваться” while the answer is on its way.** The requirements do not say directly how many
    requests the form sends. *Assumption:* a double click sends one request (`test_double_click_creates_one_user`).
    Now it sends two every time: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/15.
    The second user does not appear every time: it is a race on the server, and both requests must arrive almost
    together (https://github.com/warmanofmars-star/qa-bookings-api-tests/issues/35).
    That is why the test checks the number of requests first, and then the users and the notifications.

    If the server has already created the user,
    the second request gets `409`: the user sees the success, and the hidden registration form keeps the error
    “already exists”. `test_second_click_while_waiting_creates_one_user` expects one user and one notification,
    it does not check the hidden error.
45. **Opening the app when the saved login cannot be checked.** If `GET /api/auth/me` gets a `500` or the connection is
    lost, the app opens the login form without a message, as if the user had logged out. The saved login is kept:
    after a page reload the user is logged in again. §8 describes only the answer `401`. This looks like a defect:
    https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/18.
    *Assumption:* there is some error message (`test_failed_check_of_saved_login_shows_error`), and the saved login
    is kept (`test_saved_login_is_kept_after_failed_check`).
    If there is no answer, only the header and the footer are shown (see the Note in the same issue). The requirements do
    not describe this case. What should the user see: the login form, “Загрузка…” or an error with a retry?
    No test checks the empty page.
46. **The app after a failed `GET /api/info`.** After a `500` answer the header shows “vundefined · undefined”, and
    the button “Новое бронирование” and the buttons on the room cards do nothing until the page is reloaded, also after a new
    login. After a lost connection or a `502` with HTML the header says “сервер недоступен” and the form opens.
    This looks like a defect: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/19.
    *Assumption:* the form opens as soon as the server works again (`test_new_booking_opens_after_failed_info`).
    No test checks the text in the header.
47. **The booking form without the list of rooms.** If `GET /api/rooms` fails when the app is opened, the table shows
    “Ошибка загрузки бронирований”, although the bookings were not requested. Then “Новое бронирование” asks for the rooms again, and if it
    fails, nothing happens on the screen. This looks like a defect:
    https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/20.
    *Assumption:* either the form or an error appears
    (`test_new_booking_without_rooms_shows_error`).
48. **What a server error looks like.** BR-11 sets the answer of the server, not the screen. Now errors of loading and
    of row actions are notifications that disappear after 8 seconds; errors of login, registration and the booking form
    are shown in the form. A failed request is not repeated by the app, and there is no button “Повторить”. Messages are partly technical:
    “Сервер недоступен: Failed to fetch”, “Bad Gateway”, “HTTP 500”. After the notification disappears, the statistics and
    rooms sections are empty without an explanation. Should there be a permanent message, a retry button or
    an automatic retry?
    *Assumption:* the tests in `test_failed_loading.py`, `test_failed_saving.py` and `test_reports.py` expect any visible
    error with words in it and without HTML or “undefined”, and a retry in the usual way.
49. **Old data after an error.** After a failed “Обновить” the statistics keep the old numbers, after a failed search the
    cards of the previous list stay (see also question 25), and the table keeps the counter (see also question 18). Should they be
    cleared or marked as old? No test checks this for the same user.
50. **A request without an answer.** The app has no time limit. The table and the statistics show no error, the buttons
    of the booking form stay disabled, and the user does not know what happened. How long should the app wait?
    `test_unanswered_request_does_not_block_app` checks only that other sections work and that the section can be opened again.
51. **A lost answer after the booking was created.** The server creates the booking, but the user sees “Сервер недоступен”.
    A second click gives “Room N is already booked”, with the id of the user’s own booking, and the table behind the window
    does not show the booking until it is refreshed. The user may think that somebody else has taken the room.
    BR-04 prevents a second booking for the same room and dates, but not if the user picks another room. Should the app check
    whether the booking was saved, or refresh the table?
    *Assumption:* `test_lost_answer_does_not_create_second_booking` expects an error after the second click, not a success.
52. **The password after a failed login or registration.** Now it stays in the field. Should it?
    `test_login` and `test_registration` in `test_failed_saving.py` type it again and pass with either answer.
53. **A late `401` for a request of the previous login.** The user has logged in again, and then the server answers `401`
    to a request sent before that. The app removes the new token and opens the login form, although the new token works;
    after a page reload the user is still logged out. This also happens without an expired token: after a logout the app
    can still send a request, now without a token (the table after the list of rooms, the search typed just before the logout).
    §8 describes only the answer `401`, not what the screen does with a late one. This looks like a defect: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/31.
    *Assumption:* only an answer to a request with the current token may close the login
    (`test_late_401_does_not_close_new_login`, `test_late_401_after_logout_does_not_close_new_login`).
    If nobody has logged in again, the late `401` after a logout shows an error on the login form. Should it?
    No test checks this.
54. **A late successful answer of the previous login.** A request sent before the logout has a working token and gets `200`.
    The bookings table ignores such an answer (`test_late_bookings_after_logout_do_not_replace_new_ones`), other parts of the
    app do not. If another user has logged in by then, they see:
    - the statistics of the previous user instead of their own (`test_late_statistics_do_not_replace_new_ones`);
    - the edit window with the booking of the previous user (`test_late_booking_does_not_open_for_next_user`). The window
      also opens over the login form if nobody has logged in (`test_late_booking_does_not_open_over_login_form`);
    - a notification with the guest name of the previous user after a new, saved, confirmed or cancelled booking
      (`test_late_success_does_not_name_previous_guest`; cancelling sends the same request as confirming and is not tested);
    - a new row with the report of the previous user (`test_late_report_is_not_added_for_next_user`).

    This contradicts BR-08 and looks like a defect: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/33.
    *Assumption:* the app ignores an answer to a request of the previous login.

    Not checked by tests, seen in an experiment on both builds: a late deletion shows only the booking id; a late status of a
    report changes the row left by ui#11 to `ready` and shows the number of rows; a late registration shows
    “Регистрация успешна” with the new e-mail; a late room search replaces the full list, but rooms are not personal data (ui#8).
    A late download saves the CSV of the previous user after the next user has logged in. The previous user asked for this file:
    should the download be cancelled on logout?

    **A late answer to a login.** If the first login has no answer yet, the button “Войти” still works, and another user can
    log in. When the first answer comes, the app switches to the first user: name, role, bookings and token. Reported: https://github.com/warmanofmars-star/qa-bookings-ui-tests/issues/34.
    *Assumption:* the last login wins, or the second login is not possible until the first answer
    (`test_late_login_does_not_replace_newer_one` passes with either).
