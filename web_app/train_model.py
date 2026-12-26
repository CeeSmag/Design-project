#!/usr/bin/env python3
"""Trains the small part of the model again, with the photos that you named on the web page. Stop the web app first:

  python3 web_app/train_model.py

It first shows how many of your photos the model gets right without having learned from them. Then it saves the new
small part, which the web app uses when you start it again.
"""
import os
import sys

import numpy
from PIL import Image

import history
import model

FEWEST_PHOTOS = 5     # of each kind, before training makes sense
HEAVIEST_PHOTO = 20   # one photo of yours counts at most as much as this many of the photos from the internet
PARTS = 5             # your photos are split in this many parts, and each part is judged by a model that never saw it
STEPS = 400
STEP_SIZE = 0.005
PULL_TO_ZERO = 0.1    # keeps the weights small, so that the model does not learn the photos by heart
LEARNED_PHOTOS = model.HERE / "waste_model" / "internet_photos.npz"


def balance(answers):
    """Every kind counts the same together, also when there are more photos of one kind."""
    counts = numpy.bincount(answers, minlength=len(model.CONTAINERS))
    return (len(answers) / len(model.CONTAINERS) / numpy.maximum(counts, 1))[answers]


def train(numbers, answers, importance):
    """Returns the weights and offsets that turn CLIP's numbers into metal, paper or plastic."""
    middle, spread = numbers.mean(0), numbers.std(0) + 1e-6
    inputs, importance = (numbers - middle) / spread, (importance / importance.mean())[:, None]
    wanted = numpy.eye(len(model.CONTAINERS))[answers]
    values = [numpy.zeros((inputs.shape[1], wanted.shape[1])), numpy.zeros(wanted.shape[1])]  # weights and offsets
    speeds, sizes = [numpy.zeros_like(v) for v in values], [numpy.zeros_like(v) for v in values]
    for step in range(1, STEPS + 1):  # the Adam method
        wrong = (model.shares(inputs, *values) - wanted) * importance
        for i, slope in enumerate((inputs.T @ wrong / len(wrong) + PULL_TO_ZERO * values[0], wrong.mean(0))):
            speeds[i] = 0.9 * speeds[i] + 0.1 * slope
            sizes[i] = 0.999 * sizes[i] + 0.001 * slope ** 2
            values[i] = values[i] - STEP_SIZE * speeds[i] / (1 - 0.9 ** step) / (numpy.sqrt(sizes[i] / (1 - 0.999 ** step)) + 1e-8)
    weights = values[0] / spread[:, None]
    return weights, values[1] - middle @ weights


def internet_photos():
    with numpy.load(LEARNED_PHOTOS) as photos:
        return photos["numbers"].astype("float64"), photos["answers"].astype(int), photos["importance"].astype("float64")


def train_with(numbers, answers):
    """Trains with the photos from the internet and yours together."""
    base, base_answers, base_importance = internet_photos()
    each = min(HEAVIEST_PHOTO, len(base) / max(len(numbers), 1))
    return train(numpy.vstack([base, numbers]), numpy.concatenate([base_answers, answers]),
                 numpy.concatenate([base_importance / base_importance.mean(), balance(answers) * each]))


def your_photos():
    numbers, answers = [], []
    for item in history.named_items():
        try:
            with Image.open(history.PHOTOS / f"{item['id']}.png") as photo:
                numbers.append(model.describe(photo))
        except OSError as error:
            print(f"Photo {item['id']} cannot be read, so it is left out: {error}")
            continue
        answers.append(model.CONTAINERS.index(item["label"]))
    return numpy.array(numbers, dtype="float64").reshape(len(numbers), 512), numpy.array(answers, dtype=int)


def right(parts, numbers, answers):
    return int((model.shares(numbers, *parts).argmax(1) == answers).sum())


def main():
    if not model.CLIP.exists():
        sys.exit(model.PROBLEM)
    print("Looking at your photos")
    numbers, answers = your_photos()
    counts = numpy.bincount(answers, minlength=len(model.CONTAINERS))
    print("You named " + ", ".join(f"{count} {name}" for name, count in zip(model.CONTAINERS, counts)))
    if counts.min() < FEWEST_PHOTOS:
        sys.exit(f"That is not enough yet: take at least {FEWEST_PHOTOS} photos of each kind. Nothing was changed.")

    part_of = numpy.zeros(len(answers), dtype=int)
    for kind in range(len(model.CONTAINERS)):  # photos of the same item are usually taken after each other: keep them together
        places = numpy.flatnonzero(answers == kind)
        part_of[places] = numpy.arange(len(places)) * PARTS // len(places)
    unseen = 0
    for part in range(PARTS):
        test = part_of == part
        unseen += right(train_with(numbers[~test], answers[~test]), numbers[test], answers[test])
    without = right(train_with(numbers[:0], answers[:0]), numbers, answers)
    total = len(answers)
    print(f"Without your photos:  {without} of {total} right ({without / total:.0%})")
    print(f"With your photos:     {unseen} of {total} right ({unseen / total:.0%}), each judged before the model learned from it")
    if unseen < without:
        sys.exit("Your photos did not help yet, so nothing was changed. Take more photos, of many different items.")

    weights, offsets = train_with(numbers, answers)
    new = model.TRAINED_PART.with_suffix(".new.npz")
    numpy.savez(new, weights=weights.astype("float32"), offsets=offsets.astype("float32"))
    os.replace(new, model.TRAINED_PART)
    print("Saved. Start the web app again to use it.")


if __name__ == "__main__":
    main()
