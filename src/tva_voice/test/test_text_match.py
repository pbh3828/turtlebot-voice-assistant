from tva_voice.text_match import find_wake, has_stop, normalize


def test_normalize():
    assert normalize(' 터틀아, 지금 몇 시야? ') == '터틀아지금몇시야'


def test_wake_only():
    assert find_wake('터틀아') == (True, '')


def test_wake_with_command():
    found, rest = find_wake('터틀아, 지금 몇 시야?')
    assert found
    assert rest == '지금 몇 시야'


def test_wake_variant():
    assert find_wake('터들아 이리 와')[0]


def test_no_wake_in_middle():
    assert not find_wake('오늘 날씨 어때 터틀아')[0]


def test_stop_short():
    assert has_stop('멈춰!')
    assert has_stop('그만')


def test_stop_ignored_in_long_sentence():
    assert not has_stop('그만 말하고 메모 읽어줘')
