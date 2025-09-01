
import json, csv
from pathlib import Path
from typing import Dict
import nibabel as nib

def write_dataset_json(out_dir: Path, dataset_name: str, channel_names: Dict[str,str], labels: Dict[str,int]):
    out = {
        "name": dataset_name,
        "description": "",
        "reference": "",
        "licence": "",
        "release": "0.1",
        "tensorImageSize": "3D",
        "modality": channel_names,
        "labels": labels,
        "numTraining": len(list((out_dir / "imagesTr").glob("*.nii*"))) ,
        "numTest": len(list((out_dir / "imagesTs").glob("*.nii*"))) if (out_dir / "imagesTs").exists() else 0,
        "file_ending": ".nii.gz"
    }
    with open(out_dir / "dataset.json", "w") as f:
        json.dump(out, f, indent=2)

def append_manifest_row(manifest_csv: Path, row: Dict):
    header = ["case_id","channels","label","spacing","shape","source_type","notes"]
    exists = manifest_csv.exists()
    with open(manifest_csv, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=header)
        if not exists:
            w.writeheader()
        w.writerow({k: row.get(k, "") for k in header})

def nii_spacing_shape(path: Path):
    img = nib.load(str(path))
    hdr = img.header
    pixdim = tuple(float(x) for x in hdr.get_zooms()[:3])
    shape = "x".join(str(s) for s in img.shape)
    return pixdim, shape
