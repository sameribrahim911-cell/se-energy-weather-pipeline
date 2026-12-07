from dataclasses import dataclass


@dataclass(frozen=True)
class WeatherCity:
    name: str
    region: str
    latitude: float
    longitude: float


REFERENCE_CITIES: list[WeatherCity] = [
    # SE1
    WeatherCity(name="Lulea", region="SE1", latitude=65.5848, longitude=22.1547),
    WeatherCity(name="Kiruna", region="SE1", latitude=67.8558, longitude=20.2253),
    # SE2
    WeatherCity(name="Sundsvall", region="SE2", latitude=62.3908, longitude=17.3069),
    WeatherCity(name="Ostersund", region="SE2", latitude=63.1792, longitude=14.6357),
    # SE3
    WeatherCity(name="Stockholm", region="SE3", latitude=59.3293, longitude=18.0686),
    WeatherCity(name="Jonkoping", region="SE3", latitude=57.7826, longitude=14.1618),
    WeatherCity(name="Karlstad", region="SE3", latitude=59.4022, longitude=13.5115),
    # SE4
    WeatherCity(name="Malmo", region="SE4", latitude=55.6050, longitude=13.0038),
    WeatherCity(name="Vaxjo", region="SE4", latitude=56.8777, longitude=14.8091),
]