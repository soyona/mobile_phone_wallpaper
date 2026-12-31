"""Adapt the pinned bpawnzZ/Real-ESRGAN-x2plus-NCNN export for Upscayl."""
from pathlib import Path
import hashlib
import numpy as np

folder = Path(__file__).resolve().parents[2] / ".runtime/sr2x"

def read(ext, digest):
    data = (folder / ("raw." + ext)).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError("Unexpected model file: " + ext)
    return data

if __name__ == "__main__":
    layers = read("param", "79cb4938c0465a3b7d66aa21e9dc0e595a2ab2015b453831426f37a536b925b5").decode().splitlines()[41:]
    weights = read("bin", "119cbbcf701a976a016d03fc5c457157e52a94f5e3e929e562e9ec87596d782b")
    # Replace dynamic pixel_unshuffle with a fixed stride-2 selector in C,Y,X order.
    layers[:0] = ["Input input 0 1 data", "Convolution select2 1 1 data /Reshape_1_output_0 0=12 1=2 3=2 5=0 6=144"]
    blobs = sum(int(line.split()[3]) for line in layers)
    (folder/"models").mkdir(exist_ok=True)
    header = f"7767517\n{len(layers)} {blobs}\n"
    (folder/"models"/"real-esrgan-2x.param").write_text(header+"\n".join(layers)+"\n",encoding="ascii")
    # Skip five int64 shape constants. NCNN float weights start with a zero tag.
    (folder/"models"/"real-esrgan-2x.bin").write_bytes(bytes(4)+np.eye(12,dtype="<f4").tobytes()+weights[40:])

