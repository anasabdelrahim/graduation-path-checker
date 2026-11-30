"""Study periods, written as P/YYYY (for example 3/2027)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Period:
    number: int  # 1-4
    year: int  # calendar year

    @classmethod
    def parse(cls, text):
        """Turn text like "3/2027" into a Period. Bad text raises ValueError."""
        number_text, year_text = text.split("/")
        number = int(number_text)
        if number not in (1, 2, 3, 4):
            raise ValueError(f"period number must be 1-4, got {text!r}")
        return cls(number, int(year_text))

    def sort_key(self):
        """(academic year start, period number), for chronological sorting."""
        # Periods 3-4 are in spring, so their academic year began the year before.
        start_year = self.year if self.number <= 2 else self.year - 1
        return (start_year, self.number)

    def semester_label(self):
        """For example "autumn 2026" or "spring 2027"."""
        season = "autumn" if self.number <= 2 else "spring"
        return f"{season} {self.year}"


def parse_periods(field):
    """Turn a CSV periods field into a list of Periods. "" gives []."""
    return [Period.parse(text) for text in field.split()]
