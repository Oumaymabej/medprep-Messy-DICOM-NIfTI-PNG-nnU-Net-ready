
import argparse
from pathlib import Path

from .utils import sanitize_case_id, ensure_dir, log
from .converters import convert_case, align_and_split_channels
from .nnunet_writer import write_dataset_json, append_manifest_row, nii_spacing_shape

def collect_cases(in_root: Path):
    subs = [p for p in in_root.iterdir() if p.is_dir()]
    return subs if subs else [in_root]

def main():
    p = argparse.ArgumentParser(description="Messy DICOM/NIfTI/PNG -> nnU-Net-ready dataset builder")
    p.add_argument("--in", dest="in_root", required=True, help="Root folder containing messy inputs")
    p.add_argument("--out", dest="out_root", required=True, help="Output dataset folder (e.g., Dataset001_Liver)")
    p.add_argument("--dataset-name", default="Dataset", help="Name for dataset.json")
    p.add_argument("--modality", default="CT", help="CT or MRI (only for dataset.json modality label)")
    p.add_argument("--train", action="store_true", help="Place outputs into imagesTr/labelsTr (default)")
    p.add_argument("--test", action="store_true", help="Place outputs into imagesTs (no labels)")
    p.add_argument("--labels", dest="label_dir", default=None, help="Optional separate label root mirroring cases")
    p.add_argument("--overwrite", action="store_true", help="Overwrite output folder if exists")
    args = p.parse_args()

    in_root = Path(args.in_root).resolve()
    out_root = Path(args.out_root).resolve()

    if out_root.exists() and args.overwrite:
        import shutil; shutil.rmtree(out_root)
    ensure_dir(out_root)

    images_dir = out_root / ("imagesTs" if args.test else "imagesTr")
    labels_dir = None if args.test else out_root / "labelsTr"
    ensure_dir(images_dir)
    if labels_dir: ensure_dir(labels_dir)
    ensure_dir(out_root / "qc")
    tmp_dir = out_root / "tmp"
    ensure_dir(tmp_dir)

    cases = collect_cases(in_root)
    log(f"[medprep] Found {len(cases)} case folder(s) under {in_root}")

    manifest = out_root / "processing_manifest.csv"

    for case in cases:
        case_id = sanitize_case_id(case.name)
        case_tmp = tmp_dir / case_id
        try:
            niftis = convert_case(case, case_tmp)
            if args.label_dir:
                lab_root = Path(args.label_dir) / case.name
                nii = list(lab_root.rglob("*.nii*"))
                if nii:
                    niftis.extend(nii)
            out_prefix = images_dir / case_id
            channels, label_path = align_and_split_channels(niftis, out_prefix)

            if label_path and labels_dir:
                label_out = labels_dir / label_path.name
                label_path.replace(label_out)
                label_path = label_out

            try:
                spacing, shape = nii_spacing_shape(channels[0])
            except Exception:
                spacing, shape = ("?", "?")
            append_manifest_row(manifest, {
                "case_id": case_id,
                "channels": ";".join(str(p.name) for p in channels),
                "label": str(label_path.name) if label_path else "",
                "spacing": spacing,
                "shape": shape,
                "source_type": "auto",
                "notes": ""
            })
            log(f"[OK] {case_id} -> {len(channels)} channel(s){' + label' if label_path else ''}")
        except Exception as e:
            log(f"[FAIL] {case.name}: {e}")

    channel_names = {"0": args.modality}
    write_dataset_json(out_root, args.dataset_name, channel_names, {"background": 0, "organ": 1})

    log(f"[medprep] Done. Dataset at: {out_root}")

if __name__ == "__main__":
    main()
