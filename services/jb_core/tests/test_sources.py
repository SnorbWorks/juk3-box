from services.jb_core.main import Queue
from services.jb_core.sources import HELPER, LOCAL, PHONE, playable, source_of

DRIVE_SONG = {"title": "Tunnel", "item_path": "drive:6AD0/Music/Tunnel.wav"}
PHONE_SONG = {"title": "Animal", "item_path": "/org/bluez/hci0/dev_X/player0/Filesystem/item7"}


def test_drive_songs_go_to_the_local_source_and_the_rest_to_the_phone():
    assert source_of(DRIVE_SONG) == LOCAL
    assert source_of(PHONE_SONG) == PHONE
    assert source_of(None) == PHONE


def test_drive_songs_play_without_a_phone():
    assert playable(DRIVE_SONG, phone_ready=False)
    assert not playable(PHONE_SONG, phone_ready=False)
    assert playable(PHONE_SONG, phone_ready=True)


def test_shuffle_without_a_phone_picks_only_drive_songs():
    q = Queue()
    q.library_tracks = [DRIVE_SONG, PHONE_SONG]
    q.shuffle_active = True
    q.refill_shuffle()
    assert q.shuffle_buffer and all(t is DRIVE_SONG for t in q.shuffle_buffer)


def test_shuffle_with_one_song_doesnt_hang():
    q = Queue()
    q.library_tracks = [DRIVE_SONG]
    q.shuffle_active = True
    q.refill_shuffle()
    assert len(q.shuffle_buffer) == 20


def test_a_phone_song_waiting_for_the_phone_doesnt_hold_up_drive_songs():
    q = Queue()
    q.manual = [PHONE_SONG, DRIVE_SONG]
    assert q.pop_next() is DRIVE_SONG
    assert q.manual == [PHONE_SONG]          # keeps its place for when the phone is back
    assert q.pop_next() is None
    q.phone_connected = True
    assert q.pop_next() is PHONE_SONG


def test_shuffle_drops_phone_picks_when_the_phone_goes():
    q = Queue()
    q.library_tracks = [DRIVE_SONG, PHONE_SONG]
    q.shuffle_active, q.phone_connected = True, True
    q.shuffle_buffer = [PHONE_SONG] * 20
    q.phone_connected = False
    assert q.pop_next() is DRIVE_SONG


HELPER_SONG = {"title": "Moon River", "item_path": "helper:dev-1/i.1"}


def test_helper_app_songs_go_to_the_helper_source_and_need_it_reachable():
    assert source_of(HELPER_SONG) == HELPER
    assert not playable(HELPER_SONG, phone_ready=True)
    assert playable(HELPER_SONG, phone_ready=False, helper_ready=True)
    q = Queue()
    q.manual = [HELPER_SONG, DRIVE_SONG]
    assert q.pop_next() is DRIVE_SONG
    q.helper_connected, q.helper_sync = True, "syncing"
    assert q.pop_next() is None                    # its library is still being read
    q.helper_sync = "ready"
    assert q.pop_next() is HELPER_SONG


def _drive(title):
    return {"title": title, "item_path": f"drive:6AD0/Music/{title}.wav"}


def test_shuffle_plays_the_song_boards_list_not_the_library():
    q = Queue()
    q.library_tracks = [_drive(f"Lib {i}") for i in range(30)]
    board = [_drive("Board A"), _drive("Board B"), _drive("Board C")]
    q.shuffle_on(board, key="catalog|playlist|pl.1|Rock Hits", source="Apple Music · Rock Hits")
    assert q.shuffle_buffer and all(t in board for t in q.shuffle_buffer)
    assert q.shuffle_from == "Apple Music · Rock Hits"


def test_shuffle_switches_lists_and_off_goes_back_to_the_library():
    q = Queue()
    q.library_tracks = [_drive(f"Lib {i}") for i in range(30)]
    q.shuffle_on([_drive("Old 1"), _drive("Old 2")], key="a", source="A")
    new = [_drive("New 1"), _drive("New 2")]
    q.shuffle_on(new, key="b", source="B")
    assert all(t in new for t in q.shuffle_buffer)   # old list's picks gone
    q.shuffle_off()
    assert not q.shuffle_active and q.shuffle_pool is None and q.shuffle_key is None
    q.shuffle_on()                                     # no list: whole library
    assert all(t in q.library_tracks for t in q.shuffle_buffer)
    assert q.shuffle_from is None


def _down(track):
    return {**track, "thumbs_down": True}


def test_shuffle_leaves_out_thumbs_down_songs():
    q = Queue()
    keep, skip = _drive("Keep"), _drive("Skip")
    q.library_tracks = [keep, _down(skip)]
    q.shuffle_on()
    assert q.shuffle_buffer and all(t is keep for t in q.shuffle_buffer)
    q.shuffle_on([keep, skip], key="a", source="A")   # the song board's copy has no mark
    assert all(t is keep for t in q.shuffle_buffer)


def test_a_thumbs_down_takes_the_song_out_of_shuffle_and_albums_but_not_a_pick():
    q = Queue()
    a, b = _drive("A"), _drive("B")
    q.library_tracks = [a, b]
    q.shuffle_on()
    q.manual = [{**b, "via": "album"}, dict(b)]
    q.library_tracks = [a, _down(b)]
    assert q.drop_thumbs_down()
    assert q.manual == [b]                            # picked on purpose: still plays
    assert all(t["title"] == "A" for t in q.shuffle_buffer)
    assert len(q.shuffle_buffer) == 20
    assert not q.drop_thumbs_down()                   # nothing more to drop


def test_thumbs_down_matches_the_artist_when_the_song_has_one():
    q = Queue()
    q.library_tracks = [{"title": "Animal", "artist": "KATSEYE", "thumbs_down": True},
                        {"title": "Animal", "artist": "Maroon 5"}]
    assert q.thumbs_down({"title": "Animal", "artist": "katseye"})
    assert not q.thumbs_down({"title": "Animal", "artist": "Maroon 5"})
    assert q.thumbs_down({"title": "Animal"})          # no artist: any copy
    assert not q.thumbs_down(None)
