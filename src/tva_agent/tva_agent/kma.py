"""기상청 단기예보 조회 (07 8.3, SR-16). ROS에 의존하지 않는다.

- 초단기실황(getUltraSrtNcst): 지금 기온·강수 (매시 정시 자료, 40분 뒤부터 조회)
- 단기예보(getVilageFcst): 오늘~모레 시간별 예보 (02·05·08·11·14·17·20·23시 발표, 10분 뒤부터 조회)
같은 요청은 20분 동안 다시 부르지 않는다 (개발 계정 하루 10,000번).
"""
import json
import os
import re
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Callable, Dict, List, Optional, Tuple

from .timeutil import KST

BASE = 'https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0'
ISSUE_HOURS = (2, 5, 8, 11, 14, 17, 20, 23)
SKY = {'1': '맑음', '3': '구름 많음', '4': '흐림'}
PTY = {'0': '', '1': '비', '2': '비나 눈', '3': '눈', '4': '소나기', '5': '빗방울', '6': '빗방울과 눈날림', '7': '눈날림'}
CACHE_SECONDS = 20 * 60
WEEKDAYS = '월화수목금토일'


class WeatherError(RuntimeError):
    pass


# ------------------------------------------------------------------ 발표 시각
def vilage_base(now: datetime) -> Tuple[str, str]:
    """지금 조회할 수 있는 가장 최근 단기예보 발표 (base_date, base_time)."""
    t = now - timedelta(minutes=10)
    hours = [h for h in ISSUE_HOURS if h <= t.hour]
    if hours:
        return t.strftime('%Y%m%d'), f'{hours[-1]:02d}00'
    return (t - timedelta(days=1)).strftime('%Y%m%d'), '2300'


def ncst_base(now: datetime) -> Tuple[str, str]:
    """초단기실황 (base_date, base_time). 매시 정시 자료가 40분 뒤에 나온다."""
    t = now - timedelta(minutes=40)
    return t.strftime('%Y%m%d'), f'{t.hour:02d}00'


# ------------------------------------------------------------------ 요청
def _service_key() -> str:
    key = os.environ.get('KMA_SERVICE_KEY', '').strip()
    if not key or '공공데이터' in key or len(key) < 20:
        raise WeatherError('날씨 키가 아직 설정되지 않았어요')
    return urllib.parse.unquote(key)  # Encoding 키를 넣었어도 동작하게


def http_get(url: str, timeout: float = 5.0) -> str:
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return r.read().decode('utf-8', errors='replace')


def parse_items(text: str) -> List[dict]:
    """응답에서 item 목록을 꺼낸다. 오류면 WeatherError (키 미등록은 XML로 온다)."""
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r'<returnAuthMsg>([^<]+)</returnAuthMsg>', text) or \
            re.search(r'<resultMsg>([^<]+)</resultMsg>', text)
        msg = m.group(1) if m else text[:120]
        if 'NOT_REGISTERED' in msg or 'SERVICE_KEY' in msg:
            raise WeatherError('날씨 키가 아직 등록되지 않았어요. 신청 후 1시간쯤 기다려야 할 수 있어요')
        raise WeatherError(f'기상청 응답 오류: {msg}')
    header = data.get('response', {}).get('header', {})
    code = header.get('resultCode')
    if code != '00':
        if code == '03':
            return []  # NO_DATA
        raise WeatherError(f'기상청 응답 오류 {code}: {header.get("resultMsg")}')
    items = data['response'].get('body', {}).get('items', {})
    return items.get('item', []) if isinstance(items, dict) else []


# ------------------------------------------------------------------ 요약
@dataclass
class DayForecast:
    day: date
    tmn: Optional[float] = None
    tmx: Optional[float] = None
    hourly: Dict[str, Dict[str, str]] = field(default_factory=dict)  # 'HHMM' -> {cat: value}


def group_forecast(items: List[dict]) -> Dict[date, DayForecast]:
    days: Dict[date, DayForecast] = {}
    for it in items:
        d = datetime.strptime(it['fcstDate'], '%Y%m%d').date()
        df = days.setdefault(d, DayForecast(d))
        cat, val = it['category'], str(it['fcstValue'])
        if cat == 'TMN':
            df.tmn = float(val)
        elif cat == 'TMX':
            df.tmx = float(val)
        else:
            df.hourly.setdefault(it['fcstTime'], {})[cat] = val
    return days


def _num(v: Optional[float]) -> str:
    return f'{v:.0f}' if v is not None else '?'


def _sky_word(hours: List[Dict[str, str]]) -> str:
    if not hours:
        return ''
    pty = [PTY.get(h.get('PTY', '0'), '') for h in hours if h.get('PTY', '0') != '0']
    if pty:
        return Counter(pty).most_common(1)[0][0]
    return SKY.get(Counter(h.get('SKY', '1') for h in hours).most_common(1)[0][0], '')


def summarize_day(df: DayForecast, from_hour: int = 0) -> str:
    """하루 예보를 한 줄로. from_hour 이후 시간만 본다 (오늘이면 지금부터)."""
    hours = {k: v for k, v in sorted(df.hourly.items()) if int(k[:2]) >= from_hour}
    temps = [float(v['TMP']) for v in hours.values() if 'TMP' in v]
    tmn = df.tmn if df.tmn is not None else (min(temps) if temps else None)
    tmx = df.tmx if df.tmx is not None else (max(temps) if temps else None)
    parts = [f'최저 {_num(tmn)}도, 최고 {_num(tmx)}도']

    am = [v for k, v in hours.items() if 6 <= int(k[:2]) < 12]
    pm = [v for k, v in hours.items() if 12 <= int(k[:2]) < 18]
    ev = [v for k, v in hours.items() if 18 <= int(k[:2]) <= 23]
    sky = [f'{name} {w}' for name, hs in (('오전', am), ('오후', pm), ('저녁', ev)) if (w := _sky_word(hs))]
    if sky:
        parts.append('하늘: ' + ', '.join(sky))

    pops = [int(v['POP']) for v in hours.values() if v.get('POP', '').isdigit()]
    wet = [(k, PTY.get(v.get('PTY', '0'), '')) for k, v in hours.items() if v.get('PTY', '0') != '0']
    if wet:
        first, last = int(wet[0][0][:2]), int(wet[-1][0][:2])
        kind = Counter(w for _, w in wet).most_common(1)[0][0]
        parts.append(f'{kind} 예보 {first}시~{last + 1}시, 강수확률 최대 {max(pops) if pops else "?"}% (우산 필요)')
    elif pops:
        parts.append(f'비·눈 소식 없음, 강수확률 최대 {max(pops)}%')
    winds = [float(v['WSD']) for v in hours.values() if 'WSD' in v]
    if winds and max(winds) >= 7:
        parts.append(f'바람 강함 (최대 {max(winds):.0f}m/s)')
    return ', '.join(parts)


def summarize_now(items: List[dict]) -> str:
    obs = {it['category']: str(it['obsrValue']) for it in items}
    if 'T1H' not in obs:
        return ''
    out = f'지금 기온 {float(obs["T1H"]):.0f}도'
    pty = PTY.get(obs.get('PTY', '0'), '')
    if pty:
        rn = obs.get('RN1', '0')
        out += f', 지금 {pty} 내리는 중' + (f' (시간당 {rn}mm)' if rn not in ('0', '강수없음') else '')
    if 'REH' in obs:
        out += f', 습도 {obs["REH"]}%'
    return out


# ------------------------------------------------------------------ 조회기
class KmaWeather:
    def __init__(self, nx: int = 59, ny: int = 127, area: str = '서대문구',
                 clock: Callable[[], datetime] = lambda: datetime.now(KST),
                 fetch: Callable[[str], str] = http_get) -> None:
        self.nx, self.ny, self.area = nx, ny, area
        self.clock = clock
        self.fetch = fetch
        self._cache: Dict[str, Tuple[float, List[dict]]] = {}

    def _call(self, op: str, base: Tuple[str, str], rows: int) -> List[dict]:
        url = f'{BASE}/{op}?' + urllib.parse.urlencode({
            'serviceKey': _service_key(), 'pageNo': 1, 'numOfRows': rows, 'dataType': 'JSON',
            'base_date': base[0], 'base_time': base[1], 'nx': self.nx, 'ny': self.ny})
        key = f'{op}:{base[0]}{base[1]}'
        now = self.clock().timestamp()
        if key in self._cache and now - self._cache[key][0] < CACHE_SECONDS:
            return self._cache[key][1]
        try:
            items = parse_items(self.fetch(url))
        except WeatherError:
            raise
        except Exception as e:  # 네트워크
            raise WeatherError(f'기상청에 연결하지 못했어요 ({type(e).__name__})') from e
        self._cache[key] = (now, items)
        return items

    def report(self, offset: int = 0) -> str:
        """offset 0=오늘, 1=내일, 2=모레."""
        if not 0 <= offset <= 2:
            raise WeatherError('날씨는 오늘, 내일, 모레만 알 수 있어요')
        now = self.clock()
        target = now.date() + timedelta(days=offset)
        days = group_forecast(self._call('getVilageFcst', vilage_base(now), 1000))
        if offset == 0 and (target not in days or days[target].tmn is None) and now.hour >= 3:
            early = group_forecast(self._call('getVilageFcst', (now.strftime('%Y%m%d'), '0200'), 1000))
            if target in early:  # 오늘 최저·최고는 새벽 발표에만 들어 있다
                base = days.get(target, DayForecast(target))
                base.tmn = early[target].tmn if base.tmn is None else base.tmn
                base.tmx = early[target].tmx if base.tmx is None else base.tmx
                days[target] = base
        if target not in days:
            raise WeatherError('그날 예보가 아직 없어요')
        label = ['오늘', '내일', '모레'][offset]
        head = f'{self.area} {label}({target.month}월 {target.day}일 {WEEKDAYS[target.weekday()]}요일)'
        body = summarize_day(days[target], from_hour=now.hour if offset == 0 else 0)
        if offset == 0:
            try:
                cur = summarize_now(self._call('getUltraSrtNcst', ncst_base(now), 10))
            except WeatherError:
                cur = ''
            if cur:
                body = f'{cur}, {body}'
        return f'{head}: {body}'
