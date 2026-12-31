"""Arithmetic behind the calculators and the guides that quote them.

static/js/calculators.js holds the same formulas for use in the browser.
generate.py renders every calculator's opening result with this module, and
scripts/check_calculators.js compares the two over a grid of inputs, so the
page a visitor sees before touching a field and the page the script redraws
cannot disagree. Change both files together.
"""

import math

STEEL_W = 10.69            # ASME B36.10: w = 10.69 t (D - t), lb/ft
LBFT_TO_KGM = 1.48816
WATER_LB_GAL = 8.3454
GPM_PER_INSQ_FTS = 12 * 60 / 231.0
G_FTS2 = 32.174
CP_TO_LBFTS = 6.7197e-4    # centipoise to lb/(ft s)

# Water at atmospheric pressure, from the IAPWS-IF97 formulation:
# deg F -> (density lb/ft3, dynamic viscosity cP).
WATER = {40: (62.43, 1.545), 60: (62.37, 1.121), 100: (61.99, 0.681),
         140: (61.38, 0.466), 180: (60.58, 0.344)}

# Absolute roughness, in inches (Hydraulic Institute data tool: 0.00015,
# 0.0005 and 0.00005 ft).
ROUGHNESS = {"steel": 0.0018, "galvanized": 0.006, "stainless": 0.0006}


def weight(od, t, factor=1.0):
    return STEEL_W * t * (od - t) * factor


def bore(od, t):
    return od - 2 * t


def area(d):
    return math.pi / 4 * d * d


def gallons_per_ft(d):
    return area(d) * 12 / 231.0


def velocity(gpm, d):
    """ft/s, for a flow in US gpm through a bore in inches."""
    return gpm / (GPM_PER_INSQ_FTS * area(d))


def friction_factor(re_, rel):
    """Darcy friction factor: 64/Re below 2,000, Colebrook above."""
    if re_ < 2000:
        return 64.0 / re_
    x = -2 * math.log10(rel / 3.7 + 5.74 / re_ ** 0.9)
    for _ in range(40):
        x = -2 * math.log10(rel / 3.7 + 2.51 * x / re_)
    return 1.0 / (x * x)


def friction(gpm, d, rho, cp, eps):
    """(velocity ft/s, Reynolds number, friction factor, psi per 100 ft)."""
    v = velocity(gpm, d)
    d_ft = d / 12.0
    re_ = rho * v * d_ft / (cp * CP_TO_LBFTS)
    f = friction_factor(re_, eps / d)
    dp = f * (100.0 / d_ft) * rho * v * v / (2 * G_FTS2) / 144.0
    return v, re_, f, dp


def wall_required(od, p, s, e, w, y, allowance, tol):
    """(pressure design thickness, minimum with allowance, nominal to order).

    None where ASME B31.3 eq. (3a) does not apply: t >= D/6 or P/SE > 0.385.
    """
    t = p * od / (2 * (s * e * w + p * y))
    if t >= od / 6.0 or p / (s * e) > 0.385:
        return None
    return t, t + allowance, (t + allowance) / (1 - tol)


def pressure_allowed(od, t, s, e, w, y, allowance, tol):
    """Pressure a nominal wall holds once tolerance and allowance are gone.

    0.0 if nothing is left; None where the wall left is D/6 or more.
    """
    left = t * (1 - tol) - allowance
    if left <= 0:
        return 0.0
    if left >= od / 6.0:
        return None
    return 2 * s * e * w * left / (od - 2 * y * left)


# ---- support spans ----

E_STEEL = 29.5e6           # psi, carbon steel at ambient


def section(od, t):
    """(moment of inertia in4, section modulus in3)."""
    i = math.pi / 64 * (od ** 4 - bore(od, t) ** 4)
    return i, i / (od / 2)


def span_stress(od, t, w, s=2300.0):
    """ft, from M = wL^2/10 and bending stress s."""
    return math.sqrt(s * section(od, t)[1] / (1.2 * w))


def span_sag(od, t, w, sag=0.1):
    """ft, from a simply supported span: y = 5wL^4 / 384EI."""
    return (sag * E_STEEL * section(od, t)[0] / (22.5 * w)) ** 0.25
