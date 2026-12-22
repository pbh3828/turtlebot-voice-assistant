import json
from datetime import datetime

import pytest

from tva_agent.kma import (KmaWeather, WeatherError, ncst_base, parse_items, summarize_now,
                           vilage_base)
from tva_agent.timeutil import KST


def t(h, m, d=23):
    return datetime(2026, 12, d, h, m, tzinfo=KST)


def test_base_times():
    assert vilage_base(t(2, 9)) == ('20261222', '2300')
    assert vilage_base(t(2, 10)) == ('20261223', '0200')
    assert vilage_base(t(13, 0)) == ('20261223', '1100')
    assert vilage_base(t(0, 5)) == ('20261222', '2300')
    assert ncst_base(t(13, 39)) == ('20261223', '1200')
    assert ncst_base(t(13, 40)) == ('20261223', '1300')
    assert ncst_base(t(0, 20)) == ('20261222', '2300')


def ok(items):
    return json.dumps({'response': {'header': {'resultCode': '00', 'resultMsg': 'NORMAL_SERVICE'},
                                    'body': {'items': {'item': items}}}})


def test_errors():
    xml = ('<OpenAPI_ServiceResponse><cmmMsgHeader><returnAuthMsg>SERVICE_KEY_IS_NOT_REGISTERED_ERROR'
           '</returnAuthMsg></cmmMsgHeader></OpenAPI_ServiceResponse>')
    with pytest.raises(WeatherError, match='등록'):
        parse_items(xml)
    with pytest.raises(WeatherError):
        parse_items(json.dumps({'response': {'header': {'resultCode': '10', 'resultMsg': 'INVALID'}}}))
    assert parse_items(json.dumps({'response': {'header': {'resultCode': '03'}}})) == []


def fc(day, hour, **cats):
    return [{'fcstDate': f'202612{day:02d}', 'fcstTime': f'{hour:02d}00', 'category': k, 'fcstValue': str(v)}
            for k, v in cats.items()]


def sample(day):
    items = []
    for h in range(0, 24):
        rain = 15 <= h < 18
        items += fc(day, h, TMP=-2 + h // 4, SKY=1 if h < 12 else 4, PTY=1 if rain else 0,
                    POP=70 if rain else 10, WSD=2)
    items += fc(day, 6, TMN=-6) + fc(day, 15, TMX=3)
    return items


def test_report_today_and_tomorrow(monkeypatch):
    monkeypatch.setenv('KMA_SERVICE_KEY', 'x' * 40)
    calls = []

    def fetch(url):
        calls.append(url)
        if 'getUltraSrtNcst' in url:
            return ok([{'category': 'T1H', 'obsrValue': '-3.2'}, {'category': 'PTY', 'obsrValue': '0'},
                       {'category': 'REH', 'obsrValue': '45'}])
        return ok(sample(23) + sample(24))
    w = KmaWeather(clock=lambda: t(8, 30), fetch=fetch)
    today = w.report(0)
    assert today.startswith('서대문구 오늘(12월 23일 수요일): 지금 기온 -3도, 습도 45%, 최저 -6도, 최고 3도')
    assert '오전 맑음' in today and '오후 비' in today and '비 예보 15시~18시' in today and '우산' in today
    tomorrow = w.report(1)
    assert tomorrow.startswith('서대문구 내일(12월 24일 목요일): 최저 -6도')
    n = len(calls)
    w.report(1)
    assert len(calls) == n  # 20분 안에는 다시 부르지 않음
    with pytest.raises(WeatherError):
        w.report(3)


def test_today_minmax_from_early_issue(monkeypatch):
    monkeypatch.setenv('KMA_SERVICE_KEY', 'x' * 40)

    def fetch(url):
        if 'getUltraSrtNcst' in url:
            return ok([])
        if 'base_time=0200' in url:
            return ok(sample(23))
        late = [i for i in sample(23) if i['category'] not in ('TMN', 'TMX') and int(i['fcstTime'][:2]) >= 15]
        return ok(late)
    w = KmaWeather(clock=lambda: t(14, 30), fetch=fetch)
    assert '최저 -6도, 최고 3도' in w.report(0)


def test_no_key(monkeypatch):
    monkeypatch.delenv('KMA_SERVICE_KEY', raising=False)
    with pytest.raises(WeatherError, match='설정'):
        KmaWeather(fetch=lambda u: '').report(0)


def test_now_with_rain():
    assert summarize_now([{'category': 'T1H', 'obsrValue': '2'}, {'category': 'PTY', 'obsrValue': '1'},
                          {'category': 'RN1', 'obsrValue': '1.5'}]) == '지금 기온 2도, 지금 비 내리는 중 (시간당 1.5mm)'
