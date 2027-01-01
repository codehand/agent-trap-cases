"""Areas of simple shapes."""
import math


def ring_area(outer_radius, inner_radius):
    """Area between two circles with the same centre (0.0 if the inner one is larger)."""
    return math.pi * outer_radius * outer_radius - math.pi * inner_radius * inner_radius if outer_radius >= inner_radius else 0.0
