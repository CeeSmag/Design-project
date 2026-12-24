"""Put your paper / plastic model here. The web app only uses what is in this file."""

READY = False              # change to True once predict() works
NAME = "Paper or plastic"  # shown on the web page


def predict(photo):
    """photo is a PIL image (RGB, 320 x 240). Say how sure the model is of each one.

    Return for example {"paper": 0.92, "plastic": 0.08}
    """
    raise NotImplementedError("Load your model and call it here")
