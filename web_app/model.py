"""Looks at a photo and says how much it looks like metal, paper or plastic.

It works in two steps. CLIP, a ready-made model, describes the photo with 512 numbers. Then a small part that we trained
ourselves turns those numbers into metal, paper or plastic. train_model.py trains the small part again with your own
photos. Everything about the model is in the folder waste_model, see SOURCE.md there.

To use another model, change only this file.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE / "packages"))  # onnxruntime is installed here, see README.md

NAME = "CLIP with our own trained part"
CONTAINERS = ("metal", "paper", "plastic")  # the order of the answers in the trained part
CLIP = HERE / "waste_model" / "clip.onnx"
TRAINED_PART = HERE / "waste_model" / "trained_part.npz"
PHOTO_SIZE = 224                                # CLIP wants 224 x 224 dots
AVERAGE = (0.48145466, 0.4578275, 0.40821073)   # of red, green and blue in the photos that CLIP learned from
SPREAD = (0.26862954, 0.26130258, 0.27577711)

READY, PROBLEM = False, None
try:
    import numpy
    import onnxruntime
    from PIL import Image
    if not CLIP.exists():
        raise FileNotFoundError("The file waste_model/clip.onnx is missing")
    _clip = onnxruntime.InferenceSession(str(CLIP), providers=["CPUExecutionProvider"])
    with numpy.load(TRAINED_PART) as part:
        _weights, _offsets = part["weights"], part["offsets"]
    READY = True
except Exception as error:  # without the model, the rest of the web app keeps working
    PROBLEM = f"{type(error).__name__}: {error}"


def describe(photo):
    """photo is a PIL image. Returns the 512 numbers with which CLIP describes it."""
    small = photo.convert("RGB").resize((PHOTO_SIZE, PHOTO_SIZE), Image.BICUBIC)  # the whole photo, nothing is cut off
    colours = (numpy.asarray(small, dtype="float32") / 255 - AVERAGE) / SPREAD
    picture = colours.transpose(2, 0, 1)[None].astype("float32")  # first colour, then line, then dot
    numbers = _clip.run(["image_embeds"], {"pixel_values": picture})[0][0]
    return numbers / numpy.linalg.norm(numbers)


def shares(numbers, weights, offsets):
    """Turns the numbers of one or more photos into shares for metal, paper and plastic that add up to 1."""
    answers = numbers @ weights + offsets
    answers = numpy.exp(answers - answers.max(axis=-1, keepdims=True))
    return answers / answers.sum(axis=-1, keepdims=True)


def predict(photo):
    """photo is a PIL image. Returns for example {"metal": 0.02, "paper": 0.90, "plastic": 0.08}."""
    return dict(zip(CONTAINERS, map(float, shares(describe(photo), _weights, _offsets))))
