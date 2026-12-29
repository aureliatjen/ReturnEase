from pathlib import Path
import urllib.request,hashlib
folder=Path(__file__).resolve().parent/'encoder'
folder.mkdir(exist_ok=True)
for rel,digest in [('tokenizer.json','da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0'),('onnx/model_quantized.onnx','afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1')]:
    path=folder/Path(rel).name
    if not path.exists():
        urllib.request.urlretrieve('https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main/'+rel,path)
    if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
        raise ValueError(f'Check upstream revision of {rel}')
