import unittest
from datetime import date

from wolfau_to_ical import (
    Event,
    EventDescriptionParser,
    EventListParser,
    build_ical,
    fold_ical_line,
)


class EventParsingTests(unittest.TestCase):
    def test_calendar_entry_keeps_date_and_times(self):
        parser = EventListParser()
        parser.feed(
            '<ul><li class="ev_td_li">Samstag, 02. Januar 2027 '
            '07:00 Uhr - 17:00 Uhr<br/>'
            '<a class="ev_link_row" href="/Eventdetail/1580">Plastikabfuhr</a>'
            '</li></ul>'
        )

        self.assertEqual(len(parser.events), 1)
        event = parser.events[0]
        self.assertEqual(event.event_date, date(2027, 1, 2))
        self.assertEqual(event.title, "Plastikabfuhr")
        self.assertEqual(event.start_time, "07:00")
        self.assertEqual(event.end_time, "17:00")

    def test_event_details_capture_only_description_content(self):
        parser = EventDescriptionParser()
        parser.feed(
            '<div class="jev_evdt_title">Fest</div>'
            '<div class="jev_evdt_desc"><p>Einladung, alle sind willkommen.</p></div>'
            '<div class="sidebar">Nicht Teil der Beschreibung</div>'
        )

        self.assertEqual(parser.title, "Fest")
        self.assertEqual(parser.description, "Einladung, alle sind willkommen.")

    def test_export_is_all_day_and_puts_time_in_description(self):
        event = Event(
            event_date=date(2027, 1, 2),
            title="Fest",
            url="https://example.test/Eventdetail/42",
            start_time="09:30",
            end_time="11:00",
            description="Einladung; Details",
        )

        output = build_ical([event])

        self.assertIn("DTSTART;VALUE=DATE:20270102", output)
        self.assertIn("DTEND;VALUE=DATE:20270103", output)
        self.assertIn("DESCRIPTION:Uhrzeit: 09:30 bis 11:00 Uhr\\nEinladung\\; Details", output)
        self.assertNotIn("VALARM", output)

    def test_schedule_only_detail_does_not_duplicate_time_note(self):
        event = Event(
            event_date=date(2027, 1, 2),
            title="Plastikabfuhr",
            url="https://example.test/Eventdetail/42",
            start_time="07:00",
            end_time="17:00",
            description="Samstag, 02. Jänner 2027, 07:00 Uhr bis 17:00 Uhr",
        )

        output = build_ical([event])

        self.assertIn("DESCRIPTION:Uhrzeit: 07:00 bis 17:00 Uhr", output)
        self.assertNotIn("Samstag", output)

    def test_fold_does_not_leave_trailing_whitespace(self):
        folded = fold_ical_line("A" * 74 + " B")

        self.assertEqual(folded, ["A" * 74, "  B"])
        self.assertTrue(all(line == line.rstrip() for line in folded))


if __name__ == "__main__":
    unittest.main()
