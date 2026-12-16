# The pronunciation check's model

`ear.int8.onnx` (355 MB) is not committed. To make it again (about 3 GB of free disk, 1.3 GB downloaded), in an
environment outside the project:

    python3 -m venv /tmp/ear && /tmp/ear/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu
    /tmp/ear/bin/pip install transformers onnx onnxscript onnxruntime
    /tmp/ear/bin/python app/assets/pronunciation/export_model.py

`vocab.json`: the sounds the model writes (from the same repository, Apache-2.0).
