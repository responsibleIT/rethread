"""The big screen's temperature, shown as weather: quiet is calm, heat comes from flagged
messages sent anyway, and it fades."""

from datetime import UTC, datetime, timedelta

from app.domain.temperature import COOL_STEP_S, HEAT_HALF_LIFE_S, Level, Thermometer, rougher

T0 = datetime(2026, 10, 1, 14, 0, tzinfo=UTC)


def later(seconds: float) -> datetime:
    return T0 + timedelta(seconds=seconds)


def test_a_quiet_session_is_calm():
    assert Thermometer().level(T0, headcount=6) == Level.CALM
    t = Thermometer()
    t.posted(T0)
    assert t.level(T0, headcount=2) == Level.CALM  # A single hello, even in a room of two.
    t.posted(later(1))
    t.posted(later(2))
    assert t.level(later(3), headcount=6) == Level.CALM  # Three messages among six people.


def test_a_lively_clean_session_is_windy():
    t = Thermometer()
    for i in range(4):
        t.posted(later(i))
    assert t.level(later(5), headcount=6) == Level.WINDY


def test_flagged_messages_sent_anyway_heat_it_up():
    t = Thermometer()
    for i in range(3):
        t.posted(later(i))
    t.posted(later(3), "person")
    t.posted(later(4), "person")
    assert t.level(later(5), headcount=6) == Level.RAIN
    t.posted(later(6), "argument")
    t.posted(later(7), "person")
    assert t.level(later(8), headcount=6) == Level.STORM


def test_two_cards_in_a_small_room_bring_rain_not_a_storm():
    t = Thermometer()
    t.posted(T0)
    t.posted(later(1), "person")
    t.posted(later(2), "argument")
    assert t.level(later(3), headcount=3) == Level.RAIN


def test_one_flag_alone_is_not_rain():
    t = Thermometer()
    t.posted(T0, "person")
    assert t.level(T0, headcount=2) == Level.WINDY


def test_unsupported_counts_for_less():
    person, unsupported = Thermometer(), Thermometer()
    for t in (person, unsupported):
        t.posted(T0)
    person.posted(T0, "person")
    person.posted(T0, "person")
    unsupported.posted(T0, "unsupported")
    unsupported.posted(T0, "unsupported")
    assert person.level(T0, headcount=4) == Level.RAIN
    assert unsupported.level(T0, headcount=4) == Level.WINDY
    unsupported.posted(T0, "unsupported")
    assert unsupported.level(T0, headcount=4) == Level.RAIN


def test_heat_fades():
    t = Thermometer()
    for _ in range(4):
        t.posted(T0, "person")
    assert t.level(T0, headcount=4) == Level.STORM
    assert t.level(later(HEAT_HALF_LIFE_S), headcount=4) == Level.RAIN
    assert t.level(later(10 * HEAT_HALF_LIFE_S), headcount=4) == Level.CALM


def test_the_peak_only_goes_up():
    assert rougher(Level.RAIN, Level.WINDY) == Level.RAIN
    assert rougher(Level.CALM, Level.STORM) == Level.STORM


def test_clean_messages_dilute_the_heat():
    t = Thermometer()
    t.posted(T0, "person")
    t.posted(T0, "person")
    assert t.level(T0, headcount=6) == Level.RAIN
    for i in range(8):
        t.posted(later(i))
    assert t.level(later(8), headcount=6) == Level.WINDY


def test_after_a_row_it_does_not_go_straight_to_calm():
    t = Thermometer()
    for i in range(5):
        t.posted(later(i), "person")
    assert t.level(later(5), headcount=4) == Level.STORM
    # Three minutes on, nobody has spoken: some heat is left, so still windy, not calm.
    assert t.level(later(180), headcount=4) == Level.WINDY


def test_it_worsens_at_once_and_clears_one_step_at_a_time():
    t = Thermometer()
    for i in range(5):
        t.posted(later(i), "person")
    assert t.read(later(5), headcount=4) == Level.STORM
    long_after = 20 * HEAT_HALF_LIFE_S
    assert t.level(later(long_after), headcount=4) == Level.CALM
    assert t.read(later(long_after), headcount=4) == Level.RAIN
    assert t.read(later(long_after + 1), headcount=4) == Level.RAIN
    assert t.read(later(long_after + COOL_STEP_S), headcount=4) == Level.WINDY
    assert t.read(later(long_after + 2 * COOL_STEP_S), headcount=4) == Level.CALM
