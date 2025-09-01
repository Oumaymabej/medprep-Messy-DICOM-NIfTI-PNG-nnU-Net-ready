
import os, re, shutil, subprocess
from pathlib import Path
from typing import List, Tuple, Optional

def which(cmd: str) -> Optional[str]:
    return shutil.which(cmd)

def natural_sort_key(s: str):
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', s)]

def is_dicom_file(path: Path) -> bool:
    try:
        with open(path, 'rb') as f:
            head = f.read(132 + 4)
        return head[128:132] == b'DICM' or path.suffix.lower() in {'.dcm', '.ima'}
    except Exception:
        return False

def scan_for(path: Path, exts: Tuple[str, ...]) -> List[Path]:
    return [p for p in path.rglob('*') if p.is_file() and p.suffix.lower() in exts]

def find_first_dicom_dir(case_dir: Path) -> Optional[Path]:
    best = None
    best_count = 0
    for d, _, files in os.walk(case_dir):
        files = [Path(d) / f for f in files]
        dicoms = [f for f in files if is_dicom_file(f)]
        if len(dicoms) > best_count:
            best_count = len(dicoms)
            best = Path(d)
    return best if best_count > 0 else None

def run_dcm2niix(src_dir: Path, out_dir: Path) -> list:
    out_dir.mkdir(parents=True, exist_ok=True)
    exe = which("dcm2niix")
    if not exe:
        raise RuntimeError("dcm2niix not found in PATH. Install it or add to PATH.")
    cmd = [exe, "-z", "y", "-m", "y", "-b", "y", "-i", "y", "-v", "1", "-f", "%p_%t_%s", "-o", str(out_dir), str(src_dir)]
    subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return list(out_dir.glob("*.nii*"))

def sanitize_case_id(name: str) -> str:
    name = re.sub(r'[^A-Za-z0-9_-]+', '_', name)
    return name.strip('_').lower()

def pick_largest_nifti(niftis: list) -> Path:
    return sorted(niftis, key=lambda p: p.stat().st_size, reverse=True)[0]

def ensure_dir(p: Path):
    p.mkdir(parents=True, exist_ok=True)

def log(msg: str):
    print(msg, flush=True)
