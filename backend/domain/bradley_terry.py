"""Fit a ridge-regularized Bradley–Terry model with the anchor fixed at zero."""

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

RIDGE = 0.25


def fit(edges, anchor, target):
    route_ids = sorted({route for a, b, _, _ in edges for route in (a, b)} - {anchor})
    index = {route: column for column, route in enumerate(route_ids)}
    outcomes = np.array([outcome for _, _, _, outcome in edges], dtype=float)
    a_index = np.array([index.get(a, len(index)) for a, _, _, _ in edges])
    b_index = np.array([index.get(b, len(index)) for _, b, _, _ in edges])

    def objective(scores):
        with_anchor = np.append(scores, 0.0)
        differences = with_anchor[a_index] - with_anchor[b_index]
        residuals = expit(differences) - outcomes
        loss = np.sum(np.logaddexp(0, differences) - outcomes * differences)
        gradient = (
            np.bincount(a_index, weights=residuals, minlength=len(with_anchor))
            - np.bincount(b_index, weights=residuals, minlength=len(with_anchor))
        )[:-1]
        return loss + 0.5 * RIDGE * (scores @ scores), gradient + RIDGE * scores

    model = minimize(objective, np.zeros(len(index)), jac=True, method="L-BFGS-B")
    if not model.success or not np.all(np.isfinite(model.x)):
        raise RuntimeError("Bradley–Terry 难度模型未收敛")
    score = float(model.x[index[target]])
    return score, float(expit(score))
