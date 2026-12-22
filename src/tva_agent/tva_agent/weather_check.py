"""날씨 키 확인용: ros2 run tva_agent weather_check  (ROS 없이도 python3 -m tva_agent.weather_check)"""
from .env import load_env
from .kma import KmaWeather, WeatherError


def main() -> None:
    load_env()
    w = KmaWeather()
    for offset in (0, 1):
        try:
            print(w.report(offset))
        except WeatherError as e:
            print(f'실패: {e}')
            break


if __name__ == '__main__':
    main()
