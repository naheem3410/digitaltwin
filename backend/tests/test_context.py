from datetime import datetime

import context


def test_date_is_read_on_every_prompt(monkeypatch):
    today = [datetime(2027, 1, 1)]

    class FakeDatetime:
        @staticmethod
        def now():
            return today[0]

    monkeypatch.setattr(context, "datetime", FakeDatetime)
    assert "Today's date is 2027-01-01." in context.prompt("", "Naheem", "Naheem Quadri")

    today[0] = datetime(2027, 2, 5)
    later = context.prompt("", "Naheem", "Naheem Quadri")

    assert "Today's date is 2027-02-05." in later
    assert "next 7 days from today (2027-02-05)" in later


def test_prompt_forbids_claiming_a_booking():
    text = context.prompt("", "Naheem", "Naheem Quadri")

    assert "You cannot book, reschedule or cancel meetings." in text
    assert "it is not booked yet" in text
    assert "except that you cannot book meetings" in text
