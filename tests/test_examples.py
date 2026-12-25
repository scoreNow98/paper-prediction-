"""Recalculates every numeric answer in data/ME/examples-2027.json, by a different route than its working where there is one."""
import json
import re
import unittest
from itertools import combinations, product
from math import cos, exp, log, pi, radians, sin

import numpy as np

from gate import questions
from gate.data import DATA


def ode(slope, y, x0, x1, steps=4000):
    """Runge-Kutta, for y a number or an array."""
    h, x, y = (x1 - x0) / steps, x0, np.asarray(y, float)
    for _ in range(steps):
        a = slope(x, y); b = slope(x + h / 2, y + h * a / 2); c = slope(x + h / 2, y + h * b / 2); d = slope(x + h, y + h * c)
        x, y = x + h, y + h * (a + 2 * b + 2 * c + d) / 6
    return y


def slope(f, p, i, h=1e-5):
    a, b = list(p), list(p)
    a[i] += h; b[i] -= h
    return (f(*a) - f(*b)) / (2 * h)


def binomial(n, p, wanted):
    return sum(np.prod([p if x else 1 - p for x in days]) for days in product((0, 1), repeat=n) if wanted(sum(days)))


def conjugate():
    u = lambda x, y: x**3 - 3 * x * y**2 + 4 * y  # v along (0,0)-(1,0)-(1,2): dv = -u_y dx + u_x dy
    n = 2000
    return sum(-slope(u, ((i + .5) / n, 0), 1) / n for i in range(n)) + sum(slope(u, (1, 2 * (i + .5) / n), 0) * 2 / n for i in range(n))


def contour():
    t = np.linspace(0, 2 * pi, 20001)[:-1]
    z = 2 * np.exp(1j * t)
    return ((3 * z + 5) / ((z - 1) * (z + 4)) * 1j * z).sum().imag * 2 * pi / 20000


def flux():
    n = 400
    th, ph = np.meshgrid((np.arange(n) + .5) * pi / n, (np.arange(2 * n) + .5) * pi / n)
    r = np.array([np.sin(th) * np.cos(ph), np.sin(th) * np.sin(ph), np.cos(th)])
    x, y, z = 3 * r
    return ((np.array([2 * x + y, 5 * y - z, x - 3 * z]) * r).sum(axis=0) * 9 * np.sin(th)).sum() * (pi / n) ** 2


def truss():
    A, B, C = np.array([0, 0.]), np.array([8, 0.]), np.array([3, 4.])
    u = lambda p, r: (r - p) / np.linalg.norm(r - p)
    # unknowns: AB, BC, CA in tension, Ax, Ay, By
    m = np.zeros((6, 6))
    for row, (p, ends) in enumerate(((A, {0: B, 2: C}), (B, {0: A, 1: C}), (C, {1: B, 2: A}))):
        for member, other in ends.items():
            m[2 * row:2 * row + 2, member] = u(p, other)
    m[0, 3] = m[1, 4] = m[3, 5] = 1
    return np.linalg.solve(m, [0, 0, 0, 0, 0, 20])[0]


def bvp():
    one, two = (ode(lambda x, y: np.array([y[1], -4 * y[0]]), s, 0, pi / 4)[0] for s in ((3, 0), (3, 1)))
    return ode(lambda x, y: np.array([y[1], -4 * y[0]]), (3, (5 - one) / (two - one)), 0, pi / 8)[0]


def breakeven():
    low, high = 1.0, 1000.0  # life at which the two speeds agree
    for _ in range(100):
        mid = (low + high) / 2
        low, high = (mid, high) if 200 * mid**-.4 > 100 * mid**-.2 else (low, mid)
    return 100 * low**-.2


def shear():
    phi = np.radians(np.linspace(1, 60, 2_000_001))  # chip thickness ratio is sin(phi)/cos(phi - rake)
    return np.degrees(phi[np.abs(np.sin(phi) / np.cos(phi - radians(12)) - .25 / .6).argmin()])


def cooling():
    r, dt, temp, t = .006, .01, 430.0, 0.0
    mass, area = 7800 * 4 / 3 * pi * r**3, 4 * pi * r**2
    while temp > 130:
        temp -= 50 * area * (temp - 30) / (mass * 460) * dt
        t += dt
    return t


def buckling():
    n, h = 400, 2.0 / 400  # smallest eigenvalue of -EI y'' = P y with y = 0 at both ends
    m = (2 * np.eye(n - 1) - np.eye(n - 1, k=1) - np.eye(n - 1, k=-1)) / h**2
    return 200e9 * pi * .03**4 / 64 * np.linalg.eigvalsh(m)[0] / 1000


# epicyclic: unknowns are arm and planet speed; a 30-tooth planet touches the sun and the still ring without slipping:
# 30*sun = 60*arm - 30*planet and 90*0 = 60*arm + 30*planet
CHECKS = {
    "em.complex.analytic.conjugate": conjugate,
    "em.calculus.limit.trig": lambda: (1 - cos(6e-4)) / (1e-4 * sin(3e-4)),
    "em.vector.flux.closed": flux,
    "mech.statics.truss.member": truss,
    "app.psych.humidity.specific": lambda: 1000 * 0.622 * .4 * 5.63 / (100 - .4 * 5.63),
    "em.complex.contour.pole": contour,
    "em.numerical.integration.trapezoidal": lambda: np.trapezoid(np.linspace(0, 2, 5) ** 3 + 1, dx=.5),
    "em.ode.first.separable": lambda: ode(lambda x, y: 2 * x * y**2, .25, 0, 1),
    "mfg.casting.solidification.shapes": lambda: 5 * ((200 * 200 * 50 / (2 * (200 * 200 + 2 * 200 * 50))) / (80**3 / (6 * 80**2))) ** 2,
    "em.ode.second.bvp": bvp,
    "em.probability.binomial.at-least-one": lambda: binomial(5, .1, lambda n: n >= 1),
    "em.probability.draws.no-replacement": lambda: np.mean([sum(i < 6 for i in d) == 2 for d in combinations(range(10), 3)]),
    "em.vector.divcurl.divergence": lambda: sum(slope(f, (1, 2, 1), i) for i, f in enumerate((lambda x, y, z: x * x * y, lambda x, y, z: y * z * z, lambda x, y, z: -3 * x * z))),
    "ht.radiation.view.outerself": lambda: 1 - (4 * pi * .15**2) / (4 * pi * .25**2),
    "ie.planning.forecast.smoothing": lambda: .3 * 270 + .7 * 240,
    "mach.cutting.shear.angle": shear,
    "md.clutch.shoe.torque": lambda: .3 * (400 * .9 / .3) * .15,
    "th.second.entropy.states": lambda: 2 * (.718 * log(450 / 300) + .287 * log((450 / 200) / (300 / 100))),  # by cv and volume
    "tom.gears.epicyclic.arm": lambda: np.linalg.solve([[60, -30], [60, 30]], [30 * 200, 0])[0],
    "vib.free.spring.parallel": lambda: ((800 + 1200) / 5) ** .5,
    "app.power.rankine.consumption": lambda: 3600 / (3300 - 2250 - 5),
    "em.calculus.limit.exponential": lambda: (exp(3e-4) - 1 - 3e-4) / 1e-8,
    "em.numerical.integration.simpson": lambda: (.5 / 3) * np.dot([1, 4, 2, 4, 1], 1 / (1 + np.linspace(0, 2, 5))),
    "em.numerical.root.newton": lambda: 2 - (2**3 + 2 - 12) / slope(lambda x: x**3 + x - 12, (2,), 0),
    "em.ode.first.linear": lambda: ode(lambda x, y: 4 - 2 * y, 5, 0, 1),
    "em.ode.second.euler": lambda: ode(lambda x, y: np.array([y[1], (6 * y[0] - 2 * x * y[1]) / x**2]), (3e-4, 6e-2), .01, 2)[0],
    "em.probability.binomial.at-least-k": lambda: binomial(6, .2, lambda n: n >= 2),
    "em.vector.gradient.directional": lambda: slope(lambda t: (1 + t / 3) ** 2 * (2 + 2 * t / 3) + (1 + 2 * t / 3) ** 2, (0,), 0),
    "fm.kinematics.continuity.constants": lambda: 5 - 2,
    "ht.transient.lumped.time": cooling,
    "mach.cutting.economy.breakeven": breakeven,
    "mech.dynamics.rolling.point-velocity": lambda: 3 / .4 * np.hypot(.4, .4),  # turning about the contact point
    "som.bending.stress.max": lambda: (8000 * 3000 / 4) * 60 / (60 * 120**3 / 12),
    "th.first.boundary.isothermal": lambda: sum(.5 * .287 * 350 / (.1 + .2 * (i + .5) / 10000) * .2 / 10000 for i in range(10000)),
    "th.first.flow.turbinepower": lambda: 4 * (3200 + 50**2 / 2000) - 4 * (2500 + 150**2 / 2000) - 20,
    "tom.dynamics.flywheel.fluctuation": lambda: 2 * 2500 / ((10 * pi * 1.02) ** 2 - (10 * pi * .98) ** 2),
    "tom.mechanisms.velocity.four-bar": lambda: 10 * 60 / 150,
    "mat.properties.strain.compression": lambda: -sum(1 / (30 + 20 * (i + .5) / 10000) * 20 / 10000 for i in range(10000)),
    "fm.boundary.layer.thickness": lambda: 3 * (2 / .5) ** .5,
    "md.elements.spring.scaling": lambda: 20 * 1.5**4 / 1.5**3,
    "som.columns.euler.pinned": buckling,
    "vib.free.rod.massless": lambda: (1800 * .2**2 / (2 * .6**2)) ** .5,
}
WORDS = {"ie.lp.nature.nature", "em.complex.analytic.constants", "em.ode.laplace.inverse-fractions", "cam.cnc.codes.match", "met.limits.fit.type",
         "cam.cnc.drive.interpolator", "mat.structure.crystal.name", "mfg.casting.defects.match"}


class Examples(unittest.TestCase):
    MADE = json.loads((DATA / "ME/examples-2027.json").read_text())

    def test_every_predicted_question_has_one(self):
        self.assertEqual([p["id"] for p in questions.build("ME", 2027)["questions"]], list(self.MADE))
        self.assertEqual(set(self.MADE), CHECKS.keys() | WORDS)

    def test_numeric_answers(self):
        for name, check in CHECKS.items():
            with self.subTest(name):
                said = re.match(r"-?[\d.]+", self.MADE[name]["answer"])[0]
                places = len(said.partition(".")[2])
                self.assertAlmostEqual(float(said), float(check()), delta=0.5 * 10**-places + 0.002 * abs(float(said)))

    def test_answers_that_are_not_one_number(self):
        a = 3  # u_x = v_y and u_y = -v_x for u = 3x^2 - 3y^2, v = 6xy
        for x, y in ((1, 2), (-2, 3)):
            u, v = (lambda x, y: a * x * x - 3 * y * y), (lambda x, y: 6 * x * y)
            self.assertAlmostEqual(slope(u, (x, y), 0), slope(v, (x, y), 1), 5)
            self.assertAlmostEqual(slope(u, (x, y), 1), -slope(v, (x, y), 0), 5)
        self.assertEqual(self.MADE["em.complex.analytic.constants"]["answer"], str(a + 6))
        t = np.linspace(0, 60, 600001)
        for s in (.5, 1.7):
            self.assertAlmostEqual(np.trapezoid((2 * np.exp(-t) + 3 * np.exp(-2 * t)) * np.exp(-s * t), t), (5 * s + 7) / ((s + 1) * (s + 2)), 5)
        corners = [(0, 0), (3, 0), (3, 2), (0, 4)]
        best = sorted(4 * x + 6 * y for x, y in corners)
        self.assertEqual(best[-1], best[-2])


if __name__ == "__main__":
    unittest.main()
