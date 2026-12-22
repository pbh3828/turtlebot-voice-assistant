"""Claude 도구: get_weather (기상청 단기예보, 서대문구 nx=59 ny=127) (05 6장, 07 7장)."""
from ..kma import KmaWeather, WeatherError
from .context import ToolContext
from .registry import Tool, ToolRegistry

DAYS = {'today': 0, 'tomorrow': 1, 'day_after_tomorrow': 2,
        '오늘': 0, '내일': 1, '모레': 2}


def register(registry: ToolRegistry, ctx: ToolContext, weather: KmaWeather = None) -> None:
    weather = weather or KmaWeather(clock=ctx.clock)

    def get_weather(args: dict) -> str:
        day = str(args.get('day') or 'today').strip().lower()
        if day not in DAYS:
            return '실패: day는 today, tomorrow, day_after_tomorrow 중 하나'
        try:
            return weather.report(DAYS[day])
        except WeatherError as e:
            return f'실패: {e}'

    registry.register(Tool(
        'get_weather',
        '기상청 단기예보로 서울 서대문구 날씨를 알려준다 (오늘·내일·모레). 오늘이면 지금 기온도 포함. '
        '우산이 필요한지, 옷차림 질문에도 이 도구를 쓴다.',
        {'type': 'object',
         'properties': {'day': {'type': 'string', 'enum': ['today', 'tomorrow', 'day_after_tomorrow']}}},
        get_weather))
