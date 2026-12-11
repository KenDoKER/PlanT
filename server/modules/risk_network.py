"""A small feed-forward network with hand-written backpropagation."""

from math import exp, tanh
from random import Random

INPUTS = 8
HIDDEN = 8
THRESHOLD = 0.5


def sigmoid(value):
    return 1 / (1 + exp(-max(-60, min(60, value))))


def forward(weights, features):
    hidden = [
        tanh(bias + sum(weight * feature for weight, feature in zip(row, features)))
        for bias, row in zip(weights["hidden_bias"], weights["hidden"])
    ]
    score = sigmoid(
        weights["bias"] + sum(weight * activation for weight, activation in zip(weights["output"], hidden))
    )
    return hidden, score


def train(examples):
    rng = Random(42)
    weights = {
        "hidden": [[rng.uniform(-0.4, 0.4) for _ in range(INPUTS)] for _ in range(HIDDEN)],
        "hidden_bias": [0.0] * HIDDEN,
        "output": [rng.uniform(-0.4, 0.4) for _ in range(HIDDEN)],
        "bias": 0.0,
    }
    sequence = list(examples)
    rate = 0.04
    for _ in range(60):
        rng.shuffle(sequence)
        for features, late in sequence:
            hidden, score = forward(weights, features)
            # Derivative of binary cross-entropy combined with the sigmoid output.
            error = score - late
            for index, activation in enumerate(hidden):
                delta = error * weights["output"][index] * (1 - activation * activation)
                for column, feature in enumerate(features):
                    weights["hidden"][index][column] -= rate * delta * feature
                weights["hidden_bias"][index] -= rate * delta
                weights["output"][index] -= rate * error * activation
            weights["bias"] -= rate * error
    return weights


def evaluate(examples, predict):
    actual = predicted = correct = 0
    for features, late in examples:
        flagged = predict(features)
        actual += int(late)
        predicted += int(flagged)
        correct += int(late and flagged)
    return {
        "precision": correct / predicted if predicted else None,
        "recall": correct / actual if actual else None,
    }
