"""
Make ear.int8.onnx, the model of app/pronunciation.py, from facebook/wav2vec2-xlsr-53-espeak-cv-ft (Apache-2.0).
Run once, in an environment of its own (README.md beside this file): python export_model.py
"""

import os
import tempfile

import torch
from onnxruntime.quantization import QuantType, quantize_dynamic
from transformers import Wav2Vec2ForCTC

HERE = os.path.dirname(os.path.abspath(__file__))
REPO, REVISION = "facebook/wav2vec2-xlsr-53-espeak-cv-ft", "2c733782da5604684829819a5eb744c193fe9398"


class Ear(torch.nn.Module):
    def __init__(self, model):
        super().__init__()
        self.model = model

    def forward(self, audio):
        return torch.log_softmax(self.model(audio).logits, -1)


model = Wav2Vec2ForCTC.from_pretrained(REPO, revision=REVISION, attn_implementation="eager").eval()
with tempfile.TemporaryDirectory() as folder:
    full = os.path.join(folder, "ear.onnx")
    torch.onnx.export(Ear(model), (torch.randn(1, 32000),), full, input_names=["audio"], output_names=["log_probs"],
                      dynamic_axes={"audio": {1: "t"}, "log_probs": {1: "f"}}, opset_version=17, dynamo=False)
    quantize_dynamic(full, os.path.join(HERE, "ear.int8.onnx"), weight_type=QuantType.QInt8, op_types_to_quantize=["MatMul"])
