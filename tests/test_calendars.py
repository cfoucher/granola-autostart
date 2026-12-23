from dataclasses import replace
from datetime import datetime, timedelta, timezone

from granola_autostart.calendar_feed import CalendarEvent, meetings_next_day, merge_events
from granola_autostart.settings import Calendar, Settings


def test_calendar_urls_drops_blanks_and_repeats():
    settings = Settings(
        calendars=(
            Calendar(" https://calendar.example/primary.ics"),
            Calendar("https://calendar.example/watch.ics", enabled=False),
            Calendar("https://calendar.example/primary.ics", enabled=False),
            Calendar(""),
        ),
    )
    assert settings.calendar_urls() == [
        "https://calendar.example/primary.ics",
        "https://calendar.example/watch.ics",
    ]
    assert [(calendar.url, calendar.enabled) for calendar in settings.distinct_calendars()] == [
        ("https://calendar.example/primary.ics", True),  # the first entry for an address wins
        ("https://calendar.example/watch.ics", False),
    ]


def test_enabled_urls_leaves_out_the_calendars_that_are_off():
    settings = Settings(calendars=(Calendar("https://calendar.example/primary.ics"), Calendar("https://calendar.example/watch.ics", enabled=False)))
    assert settings.enabled_urls() == ["https://calendar.example/primary.ics"]
    assert Settings().enabled_urls() == []


def test_the_same_meeting_on_two_feeds_is_one_prompt():
    start = datetime(2026, 10, 29, 17, 0, tzinfo=timezone.utc)
    shared = CalendarEvent(id="abc", summary="Launcher", start=start, end=start + timedelta(minutes=30))
    other = CalendarEvent(id="def", summary="Office hours", start=start, end=start + timedelta(minutes=30))
    merged = merge_events([shared], [shared, other])
    assert [event.id for event in merged] == ["abc", "def"]


def test_the_first_copy_of_a_meeting_is_kept_and_the_same_series_at_another_time_is_another_meeting():
    start = datetime(2026, 10, 29, 17, 0, tzinfo=timezone.utc)
    end = start + timedelta(minutes=30)
    first = CalendarEvent(id="abc", summary="Launcher", start=start, end=end)
    copy = CalendarEvent(id="abc", summary="Launcher (copy)", start=start, end=end)
    later = CalendarEvent(id="abc", summary="Launcher", start=start + timedelta(days=7), end=end + timedelta(days=7))
    assert merge_events([first], [copy]) == [first]
    assert merge_events([copy], [first], [copy]) == [copy]
    assert merge_events([later, first], [copy]) == [first, later]  # in the order they start
    assert merge_events() == [] and merge_events([], []) == []


def test_the_copy_on_the_calendar_higher_in_the_list_is_the_one_kept_with_its_rank_and_name():
    start = datetime(2026, 10, 29, 17, 0, tzinfo=timezone.utc)
    top = CalendarEvent(id="abc", summary="Launcher", start=start, end=start + timedelta(minutes=30), guests=3, calendar_rank=0, calendar_name="you@shift.com")
    lower = replace(top, calendar_rank=1, calendar_name="Personal")
    assert merge_events([top], [lower]) == [top]  # the groups come in the order of the list
    [kept] = merge_events([lower], [top])
    assert (kept.calendar_rank, kept.calendar_name) == (1, "Personal")  # which is what the order is for


def test_the_meetings_a_calendar_has_in_the_next_day_leave_out_skipped_ones():
    now = datetime(2026, 10, 29, 9, 0, tzinfo=timezone.utc)
    soon = now + timedelta(hours=1)

    def event(event_id, **marks):
        return CalendarEvent(id=event_id, summary=event_id, start=soon, end=soon + timedelta(minutes=30), **marks)

    assert meetings_next_day([event("a"), event("b", skipped=True)], now) == 1


def test_a_solo_copy_of_a_meeting_gives_way_to_one_that_is_not_skipped():
    start = datetime(2026, 10, 29, 17, 0, tzinfo=timezone.utc)
    kept = CalendarEvent(id="abc", summary="Launcher", start=start, end=start + timedelta(minutes=30), calendar_rank=1)
    solo = replace(kept, skipped=True, solo=True, calendar_rank=0)
    assert merge_events([solo], [kept]) == [kept]
    assert merge_events([kept], [solo]) == [kept]
    assert merge_events([solo], [replace(solo, calendar_rank=1)]) == [solo]
    worded = replace(kept, skipped=True)
    assert merge_events([worded], [kept]) == [worded]  # a skip word isn't a matter of which calendar
