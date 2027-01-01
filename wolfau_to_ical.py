"""Export a Gemeinde Wolfau calendar page as an all-day iCalendar file.

Usage: python wolfau_to_ical.py CALENDAR_URL [--output termine.ics]
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from http.cookiejar import CookieJar
from pathlib import Path


MONTHS = {
    "jänner": 1,
    "januar": 1,
    "februar": 2,
    "märz": 3,
    "maerz": 3,
    "april": 4,
    "mai": 5,
    "juni": 6,
    "juli": 7,
    "august": 8,
    "september": 9,
    "oktober": 10,
    "november": 11,
    "dezember": 12,
}

DATE_RE = re.compile(
    r"(?:Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag)"
    r"\s*,?\s*(\d{1,2})\.\s*([A-Za-zÄÖÜäöü]+)\s+(\d{4})"
    r"(?:\s+(\d{1,2}:\d{2})\s*Uhr"
    r"(?:\s*-\s*(\d{1,2}:\d{2})\s*Uhr)?)?",
    re.IGNORECASE,
)
SCHEDULE_ONLY_RE = re.compile(
    r"(?:(?:Montag|Dienstag|Mittwoch|Donnerstag|Freitag|Samstag|Sonntag)"
    r"\s*,?\s*)?\d{1,2}\.\s*[A-Za-zÄÖÜäöü]+\s+\d{4}"
    r"(?:\s*,?\s*\d{1,2}:\d{2}\s*Uhr"
    r"(?:\s*(?:-|bis)\s*\d{1,2}:\d{2}\s*Uhr)?)?",
    re.IGNORECASE,
)


@dataclass
class Event:
    event_date: date
    title: str
    url: str
    start_time: str | None = None
    end_time: str | None = None
    description: str = ""


class EventListParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.events: list[Event] = []
        self.parse_errors: list[str] = []
        self._item: dict[str, str] | None = None
        self._item_depth = 0
        self._in_link = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag == "li" and self._item is None and "ev_td_li" in classes:
            self._item = {"text": "", "title": "", "url": ""}
            self._item_depth = 1
            return

        if self._item is None:
            return
        if tag == "li":
            self._item_depth += 1
        if tag == "a" and "ev_link_row" in classes:
            self._item["url"] = attributes.get("href") or ""
            self._item["title"] = ""
            self._in_link = True
        elif tag == "br":
            self._item["text"] += " "

    def handle_endtag(self, tag: str) -> None:
        if self._item is None:
            return
        if tag == "a":
            self._in_link = False
        elif tag == "li":
            self._item_depth -= 1
            if self._item_depth == 0:
                self._finish_item()

    def handle_data(self, data: str) -> None:
        if self._item is None:
            return
        self._item["text"] += data
        if self._in_link:
            self._item["title"] += data

    def _finish_item(self) -> None:
        assert self._item is not None
        text = " ".join(self._item["text"].split())
        match = DATE_RE.search(text)
        title = " ".join(self._item["title"].split())
        event_url = self._item["url"]
        self._item = None
        self._in_link = False
        if not match or not title or not event_url:
            self.parse_errors.append(text)
            return

        day, month_name, year, start_time, end_time = match.groups()
        month = MONTHS.get(month_name.casefold())
        if month is None:
            self.parse_errors.append(text)
            return
        self.events.append(
            Event(
                event_date=date(int(year), month, int(day)),
                title=title,
                url=event_url,
                start_time=start_time,
                end_time=end_time,
            )
        )


class EventDescriptionParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.description_parts: list[str] = []
        self._in_title = False
        self._description_depth = 0
        self._ignored_tag: str | None = None

    @property
    def description(self) -> str:
        return " ".join(" ".join(self.description_parts).split())

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style"}:
            self._ignored_tag = tag
            return
        if self._ignored_tag:
            return

        attributes = dict(attrs)
        classes = (attributes.get("class") or "").split()
        if tag == "div":
            if self._description_depth:
                self._description_depth += 1
            elif "jev_evdt_desc" in classes:
                self._description_depth = 1
            if "jev_evdt_title" in classes:
                self._in_title = True
        elif self._description_depth and tag in {"br", "p", "li"}:
            self.description_parts.append(" ")

    def handle_endtag(self, tag: str) -> None:
        if self._ignored_tag:
            if tag == self._ignored_tag:
                self._ignored_tag = None
            return
        if tag == "div":
            if self._description_depth:
                self._description_depth -= 1
            if self._in_title:
                self._in_title = False
        elif self._description_depth and tag in {"p", "li"}:
            self.description_parts.append(" ")

    def handle_data(self, data: str) -> None:
        if self._ignored_tag:
            return
        if self._in_title:
            self.title += data
        if self._description_depth:
            self.description_parts.append(data)


def fetch_html(
    opener: urllib.request.OpenerDirector,
    url: str,
    data: bytes | None = None,
) -> str:
    headers = {
        "User-Agent": "WolfauCalendarToIcal/1.0",
        "Accept": "text/html",
    }
    if data is not None:
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    request = urllib.request.Request(url, data=data, headers=headers)
    with opener.open(request, timeout=30) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return response.read().decode(charset, errors="replace")


def get_calendar_events(url: str) -> list[Event]:
    parsed_url = urllib.parse.urlparse(url)
    if parsed_url.scheme not in {"http", "https"} or not parsed_url.netloc:
        raise ValueError("Bitte eine gültige Kalender-URL mit http:// oder https:// angeben.")

    opener = urllib.request.build_opener(
        urllib.request.HTTPCookieProcessor(CookieJar())
    )
    page = fetch_html(opener, url)
    form_data = urllib.parse.urlencode({"limit": "0", "limitstart": "0"}).encode()
    page = fetch_html(opener, url, form_data)

    parser = EventListParser()
    parser.feed(page)
    if parser.parse_errors:
        raise ValueError(
            f"{len(parser.parse_errors)} Kalendereinträge konnten nicht gelesen werden."
        )
    if not parser.events:
        raise ValueError("Auf der Kalenderseite wurden keine Termine gefunden.")
    for event in parser.events:
        event.url = urllib.parse.urljoin(url, event.url)
    return parser.events


def add_event_description(event: Event) -> Event:
    request = urllib.request.Request(
        event.url,
        headers={"User-Agent": "WolfauCalendarToIcal/1.0", "Accept": "text/html"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        page = response.read().decode(charset, errors="replace")

    parser = EventDescriptionParser()
    parser.feed(page)
    event.description = parser.description
    if parser.title.strip():
        event.title = " ".join(parser.title.split())
    return event


def escape_ical_text(value: str) -> str:
    value = value.replace("\r\n", "\n").replace("\r", "\n")
    return (
        value.replace("\\", "\\\\")
        .replace("\n", "\\n")
        .replace(",", "\\,")
        .replace(";", "\\;")
    )


def fold_ical_line(line: str) -> list[str]:
    folded: list[str] = []
    current = ""
    byte_count = 0
    for character in line:
        encoded_length = len(character.encode("utf-8"))
        if byte_count + encoded_length > 75:
            if current.endswith(" "):
                current = current[:-1]
                folded.append(current)
                current = "  " + character
                byte_count = 2 + encoded_length
                continue
            folded.append(current)
            current = " " + character
            byte_count = 1 + encoded_length
        else:
            current += character
            byte_count += encoded_length
    folded.append(current)
    return folded


def build_ical(events: list[Event]) -> str:
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//WolfauTermineToIcloud//DE",
        "CALSCALE:GREGORIAN",
    ]

    for event in sorted(events, key=lambda item: (item.event_date, item.title)):
        event_id_match = re.search(r"/Eventdetail/(\d+)", event.url)
        event_id = event_id_match.group(1) if event_id_match else hashlib.sha256(
            event.url.encode("utf-8")
        ).hexdigest()
        description_parts = []
        if event.start_time:
            time_note = f"Uhrzeit: {event.start_time}"
            if event.end_time:
                time_note += f" bis {event.end_time}"
            time_note += " Uhr"
            description_parts.append(time_note)
        if event.description and not SCHEDULE_ONLY_RE.fullmatch(
            " ".join(event.description.split())
        ):
            description_parts.append(event.description)

        start = event.event_date.strftime("%Y%m%d")
        end = (event.event_date + timedelta(days=1)).strftime("%Y%m%d")
        lines.extend(
            [
                "BEGIN:VEVENT",
                f"UID:{event_id}-{start}@gemeinde-wolfau.at",
                f"DTSTAMP:{now}",
                f"DTSTART;VALUE=DATE:{start}",
                f"DTEND;VALUE=DATE:{end}",
                f"SUMMARY:{escape_ical_text(event.title)}",
                f"DESCRIPTION:{escape_ical_text(chr(10).join(description_parts))}",
                f"URL:{event.url}",
                "END:VEVENT",
            ]
        )

    lines.append("END:VCALENDAR")
    return "\r\n".join(
        folded_line
        for line in lines
        for folded_line in fold_ical_line(line)
    ) + "\r\n"


def default_output_path(url: str) -> Path:
    year_match = re.search(r"/(\d{4})/", urllib.parse.urlparse(url).path)
    suffix = f"-{year_match.group(1)}" if year_match else ""
    return Path(f"wolfau-termine{suffix}.ics")


def main() -> int:
    argument_parser = argparse.ArgumentParser(
        description="Erstellt aus einer Gemeinde-Wolfau-Kalenderseite eine "
        "ganztägige iCalendar-Datei für iCloud und Google Kalender."
    )
    argument_parser.add_argument("calendar_url", help="Link zur Kalenderseite")
    argument_parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="Ausgabedatei (Standard: wolfau-termine-JAHR.ics)",
    )
    args = argument_parser.parse_args()

    try:
        events = get_calendar_events(args.calendar_url)
        with ThreadPoolExecutor(max_workers=4) as executor:
            events = list(executor.map(add_event_description, events))
        output_path = args.output or default_output_path(args.calendar_url)
        output_path.write_text(build_ical(events), encoding="utf-8", newline="")
    except (OSError, ValueError, urllib.error.URLError) as error:
        print(f"Fehler: {error}", file=sys.stderr)
        return 1

    print(f"{len(events)} Termine gespeichert: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
