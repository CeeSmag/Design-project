"""Looks at a photo and says how much it looks like metal, paper or plastic.

The model is in the folder waste_model, and SOURCE.md there says where it comes from. To use another model, change only
this file.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.append(str(HERE / "packages"))  # onnxruntime is installed here, see README.md

NAME = "MobileNetV2, TrashNet"
CONTAINER_OF = {"metal": "metal", "paper": "paper", "cardboard": "paper", "plastic": "plastic"}  # glass and trash: none

try:
    import numpy
    import onnxruntime
    from PIL import Image
    _about = json.loads((HERE / "waste_model" / "config.json").read_text())
    _model = onnxruntime.InferenceSession(str(HERE / "waste_model" / "model.onnx"), providers=["CPUExecutionProvider"])
    READY, PROBLEM = True, None
except Exception as error:  # without the model, the rest of the web app keeps working
    READY, PROBLEM = False, f"{type(error).__name__}: {error}"


def predict(photo):
    """photo is a PIL image. Returns for example {"metal": 0.02, "paper": 0.90, "plastic": 0.05}.

    The numbers add up to less than 1 when the photo also looks like glass or other trash.
    """
    small = photo.convert("RGB").resize(tuple(_about["input_size"]), Image.BILINEAR)
    colours = (numpy.asarray(small, dtype="float32") / 255 - _about["mean"]) / _about["std"]
    picture = colours.transpose(2, 0, 1)[None].astype("float32")  # first colour, then line, then dot
    answers = _model.run(None, {_model.get_inputs()[0].name: picture})[0][0]
    shares = numpy.exp(answers - answers.max())
    shares /= shares.sum()
    scores = {"metal": 0.0, "paper": 0.0, "plastic": 0.0}
    for label, share in zip(_about["labels"], shares):
        if label in CONTAINER_OF:
            scores[CONTAINER_OF[label]] += float(share)
    return scores
