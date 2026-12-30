"""
Motores que se ofrecen al usuario, y lo que cuesta un análisis con cada uno.
"""

from dataclasses import dataclass
from typing import Collection, Optional

from src.core.sampling import SPEEDS, Precision, first_pass, max_requests
from src.web.errors import ApiError
from src.web.settings import Settings

# Medido en una sesión real: Shazam rechaza algunas peticiones y hay que repetirlas
SHAZAM_SECONDS_PER_REQUEST = 19


@dataclass(frozen=True)
class EngineOffer:
    name: str
    label: str
    unavailable_reason: Optional[str] = None
    # Solo en los de pago
    price_per_1000: Optional[float] = None
    request_limit: Optional[int] = None
    # Tiempo real por petición, contando las esperas, para estimar cuánto falta
    seconds_per_request: Optional[float] = None

    @property
    def is_paid(self) -> bool:
        return self.price_per_1000 is not None


@dataclass(frozen=True)
class Estimate:
    """Peticiones de un análisis. Los costes, en dólares, solo si el motor es de pago."""

    engine: str
    precision: Precision
    requests: int            # pasada principal
    max_requests: int        # contando la segunda y las demás velocidades
    cost: Optional[float]
    max_cost: Optional[float]
    over_limit: bool


class EngineCatalog:
    """El primer motor de la lista es el predeterminado."""

    def __init__(self, settings: Settings, running: Collection[str]):
        self.offers = (
            EngineOffer("shazam", "Shazam",
                        seconds_per_request=max(SHAZAM_SECONDS_PER_REQUEST, settings.shazam_min_interval)),
            EngineOffer("audd", "AudD", _audd_problem(settings, running),
                        settings.audd_price_per_1000, settings.audd_max_requests),
        )

    def estimates(self, duration: float) -> list[Estimate]:
        """Con cada motor y cada precisión."""
        return [_estimate(offer, precision, duration) for offer in self.offers for precision in Precision]

    def check(self, engine: str, precision: Precision, duration: float) -> None:
        """Comprueba que se puede lanzar el análisis.

        Raises:
            ApiError: el motor no está disponible o se superaría el tope de peticiones.
        """
        offer = next((offer for offer in self.offers if offer.name == engine), None)
        if offer is None:
            raise ApiError(422, "unknown_engine", "No existe ese motor de reconocimiento")
        if offer.unavailable_reason:
            raise ApiError(422, "engine_not_available", offer.unavailable_reason)
        estimate = _estimate(offer, precision, duration)
        if estimate.over_limit:
            raise ApiError(422, "too_many_requests",
                           f"El análisis puede necesitar {estimate.max_requests} peticiones y el tope es "
                           f"{offer.request_limit}. Elige una precisión menor")


def _audd_problem(settings: Settings, running: Collection[str]) -> Optional[str]:
    if "audd" not in running:
        return "Esta versión de la aplicación todavía no incluye AudD"
    if settings.audd_api_token is None:
        return "AudD necesita una clave. Ponla en TLM_AUDD_API_TOKEN y reinicia la aplicación"
    return None


def _estimate(offer: EngineOffer, precision: Precision, duration: float) -> Estimate:
    requests = len(first_pass(duration, precision))
    maximum = max_requests(duration, precision, speeds=1 if offer.is_paid else len(SPEEDS))

    def cost(count: int) -> Optional[float]:
        return round(count * offer.price_per_1000 / 1000, 4) if offer.is_paid else None

    over_limit = offer.request_limit is not None and maximum > offer.request_limit
    return Estimate(offer.name, precision, requests, maximum, cost(requests), cost(maximum), over_limit)
