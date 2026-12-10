import pytest

from ibgenp import profiles as pr
from ibgenp.profiles import BUILT_IN_PROFILES, Profile, ProfileBook, ProfileStore, merge
from ibgenp.protocol import MAX_BURST_PULSES


def test_yf_s201_factors():
    k = pr.YF_S201_HZ_PER_LPM
    assert pr.flow_frequency_hz(1.0, k) == 7.5
    assert pr.flow_frequency_hz(30.0, k) == 225.0
    assert pr.pulses_per_litre(k) == 450.0
    assert pr.flow_pulses(1.0, k) == 450
    assert pr.flow_pulses(0.25, k) == 113   # 112,5 rounds up, as on the phone
    assert pr.burst_seconds(450, 75.0) == 6.0


def test_built_in_profiles():
    [litre] = [p for p in BUILT_IN_PROFILES if p.pulses is not None]
    assert litre.pulses == 450
    assert litre.frequency_hz == 75.0
    assert all(p.built_in and p.problem() is None for p in BUILT_IN_PROFILES)


def test_descriptions():
    assert Profile("a", 7.5, 50.0).description() == "7,50000 Hz · 50,00 % · continua"
    assert Profile("b", 75.0, 50.0, 450).description() == "450 pulsos a 75,0000 Hz · 50,00 % · 6 s"
    assert Profile("c", 0.1, 50.0, 1).description() == "1 pulso a 0,10000 Hz · 50,00 % · 10 s"


def test_settings_the_generator_refuses():
    assert pr.check_setting(0.1, 0.0, None) is None
    assert pr.check_setting(40000.0, 100.0, None) is None
    assert pr.check_setting(0.05, 50.0, None) is not None
    assert pr.check_setting(40001.0, 50.0, None) is not None
    assert pr.check_setting(float("nan"), 50.0, None) is not None
    assert pr.check_setting(10.0, 101.0, None) is not None
    assert pr.check_setting(10.0, 50.0, 0) is not None
    assert pr.check_setting(10.0, 50.0, MAX_BURST_PULSES + 1) is not None
    assert pr.check_setting(10.0, 50.0, MAX_BURST_PULSES) is None
    # A burst needs pulses to count: never at 0 or 100 %.
    assert pr.check_setting(10.0, 0.0, 10) is not None
    assert pr.check_setting(10.0, 100.0, 10) is not None


def test_only_the_user_profiles_are_stored():
    mine = [Profile("Mío", 12.5, 30.0), Profile("Ráfaga", 75.0, 50.0, 900)]
    text = pr.encode(list(BUILT_IN_PROFILES) + mine)
    assert pr.decode(text) == mine


def test_broken_storage_does_not_lose_the_rest():
    assert pr.decode(None) == []
    assert pr.decode("no es json") == []
    assert pr.decode('{"name": "no es una lista"}') == []
    text = '[{"name":"Bueno","frequencyHz":5,"dutyPercent":50},{"name":"Roto"},7]'
    assert pr.decode(text) == [Profile("Bueno", 5.0, 50.0)]


def test_the_phone_json_reads_the_same():
    # What the phone writes (org.json): no spaces, whole doubles without decimals.
    phone = '[{"name":"Mío","frequencyHz":12.5,"dutyPercent":30},' \
            '{"name":"Ráfaga","frequencyHz":75,"dutyPercent":50,"pulses":900}]'
    assert pr.decode(phone) == [Profile("Mío", 12.5, 30.0), Profile("Ráfaga", 75.0, 50.0, 900)]


def test_the_store_survives_a_round_trip(tmp_path):
    store = ProfileStore(tmp_path / "ibgenp" / "perfiles.json")
    assert store.load() == []
    mine = [Profile("Caudal", 37.5, 50.0), Profile("Medio litro", 75.0, 50.0, 225)]
    store.save(mine)
    assert ProfileStore(store.path).load() == mine
    assert not store.path.with_suffix(".tmp").exists()


def test_the_book_keeps_built_in_ones_safe(tmp_path):
    from ibgenp.profiles import ProfileBook
    book = ProfileBook(ProfileStore(tmp_path / "perfiles.json"))
    assert book.all == list(BUILT_IN_PROFILES)
    try:
        book.save(Profile(BUILT_IN_PROFILES[0].name, 1.0, 50.0))
        raise AssertionError("a built-in name had to be refused")
    except ValueError as e:
        assert "de serie" in str(e)
    assert "guardado" in book.save(Profile("Mío", 12.5, 30.0))
    book.save(Profile("Mío", 20.0, 30.0))            # same name: replaced
    assert book.user == [Profile("Mío", 20.0, 30.0)]
    assert ProfileBook(book.store).user == book.user  # and stored
    book.delete("Mío")
    assert ProfileBook(book.store).user == []


def test_merge_the_newest_change_wins():
    local = [Profile("a", 1.0, 50.0, modified=5), Profile("b", 2.0, 50.0, modified=1),
             Profile("solo mío", 3.0, 50.0), Profile("borrado", 4.0, 50.0, modified=9, deleted=True),
             Profile("nunca subido", 4.0, 50.0, modified=9, deleted=True)]
    board = [Profile("a", 10.0, 50.0, modified=4), Profile("b", 20.0, 50.0, modified=2),
             Profile("borrado", 4.0, 50.0, modified=3), Profile("del móvil", 5.0, 50.0, 7, modified=1)]
    merged, push = merge(local, board)
    got = {p.name: p for p in merged}
    assert got["a"].frequency_hz == 1.0 and got["b"].frequency_hz == 20.0
    assert got["borrado"].deleted and got["del móvil"].pulses == 7
    assert [p.name for p in push] == ["a", "solo mío", "borrado"]


def test_merge_a_tie_goes_to_the_board():
    merged, push = merge([Profile("a", 1.0, 50.0)], [Profile("a", 2.0, 50.0)])
    assert merged[0].frequency_hz == 2.0 and push == []


def test_a_deleted_profile_stays_as_a_mark(tmp_path):
    book = ProfileBook(ProfileStore(tmp_path / "p.json"), clock_ms=lambda: 100)
    book.save(Profile(" Mío ", 5.0, 50.0))
    book.delete("Mío")
    assert book.user == []
    again = ProfileBook(ProfileStore(tmp_path / "p.json"))
    assert again.entries[0].deleted and again.entries[0].modified == 101


def test_names_too_long_for_the_board(tmp_path):
    book = ProfileBook(ProfileStore(tmp_path / "p.json"))
    with pytest.raises(ValueError):
        book.save(Profile("ñ" * 33, 5.0, 50.0))
