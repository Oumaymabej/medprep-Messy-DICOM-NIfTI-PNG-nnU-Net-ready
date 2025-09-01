
from pathlib import Path
from typing import List, Optional, Tuple
import numpy as np

from .utils import natural_sort_key, find_first_dicom_dir, run_dcm2niix, pick_largest_nifti, ensure_dir, log

def load_nifti(path: Path):
    import nibabel as nib
    return nib.load(str(path))

def save_nifti_like(img, data: np.ndarray, out_path: Path):
    import nibabel as nib
    new_img = nib.Nifti1Image(data, img.affine, img.header)
    new_img.to_filename(str(out_path))

def save_nifti_new(data: np.ndarray, out_path: Path, spacing=(1.0,1.0,1.0)):
    import nibabel as nib
    affine = np.diag(list(spacing) + [1.0])
    img = nib.Nifti1Image(data, affine)
    img.to_filename(str(out_path))

def stack_png_dir(png_dir: Path) -> np.ndarray:
    import imageio.v2 as iio
    pngs = sorted([p for p in png_dir.glob("*.png")], key=lambda p: natural_sort_key(p.name))
    if not pngs:
        raise RuntimeError(f"No PNG files in {png_dir}")
    arrs = [iio.imread(p) for p in pngs]
    vol = np.stack(arrs, axis=-1)  # H W D
    return vol

def resample_like_sitk(moving_path: Path, fixed_path: Path, out_path: Path, is_label=False):
    import SimpleITK as sitk
    fixed = sitk.ReadImage(str(fixed_path))
    moving = sitk.ReadImage(str(moving_path))
    interp = sitk.sitkNearestNeighbor if is_label else sitk.sitkLinear
    res = sitk.Resample(moving, fixed, sitk.Transform(), interp, 0.0, moving.GetPixelID())
    sitk.WriteImage(res, str(out_path))

def convert_case(case_dir: Path, tmp_dir: Path) -> List[Path]:
    """
    Convert a 'case_dir' that may contain DICOM, NIfTI, or PNG slices.
    Returns a list of NIfTI files for this case (possibly multiple sequences).
    """
    ensure_dir(tmp_dir)
    niftis = list(case_dir.rglob("*.nii")) + list(case_dir.rglob("*.nii.gz"))
    if niftis:
        return niftis

    dicom_dir = find_first_dicom_dir(case_dir)
    if dicom_dir is not None:
        out = tmp_dir / "dcm2niix"
        ensure_dir(out)
        niis = run_dcm2niix(dicom_dir, out)
        if niis:
            return niis

    # try PNG slices
    png_dirs = [d for d in case_dir.rglob("*") if d.is_dir() and any(p.suffix.lower()==".png" for p in d.iterdir())]
    if png_dirs:
        out = tmp_dir / "from_png"
        ensure_dir(out)
        for idx, d in enumerate(png_dirs):
            vol = stack_png_dir(d)  # H W D
            vol = np.asarray(vol)
            save_nifti_new(vol, out / f"series_{idx:02d}.nii.gz", spacing=(1.0,1.0,1.0))
        return list(out.glob("*.nii*"))

    raise RuntimeError(f"Could not find DICOM/NIfTI/PNG content under {case_dir}")

def align_and_split_channels(niftis: List[Path], out_prefix: Path) -> Tuple[List[Path], Optional[Path]]:
    """
    Given a set of NIfTIs (possibly different sequences), align to the largest one and
    write nnU-Net style channel files: out_prefix_0000.nii.gz, _0001.nii.gz, ...
    Returns (channel_paths, label_path_if_found)
    """
    import nibabel as nib

    label_candidates = [p for p in niftis if any(k in p.name.lower() for k in ["label","mask","seg"])]
    image_candidates = [p for p in niftis if p not in label_candidates]

    if not image_candidates:
        raise RuntimeError("No image NIfTIs to use as channels")

    ref = pick_largest_nifti(image_candidates)
    ref_img = nib.load(str(ref))

    out_paths = []
    out0 = Path(str(out_prefix) + "_0000.nii.gz")
    data = ref_img.get_fdata(dtype=np.float32)
    nib.Nifti1Image(data, ref_img.affine, ref_img.header).to_filename(str(out0))
    out_paths.append(out0)

    ch = 1
    for p in image_candidates:
        if p == ref:
            continue
        outp = Path(str(out_prefix) + f"_{ch:04d}.nii.gz")
        try:
            if nib.load(str(p)).shape != ref_img.shape:
                resample_like_sitk(p, out0, outp, is_label=False)
            else:
                data = nib.load(str(p)).get_fdata(dtype=np.float32)
                nib.Nifti1Image(data, ref_img.affine, ref_img.header).to_filename(str(outp))
        except Exception:
            resample_like_sitk(p, out0, outp, is_label=False)
        out_paths.append(outp)
        ch += 1

    label_path = None
    if label_candidates:
        lab = pick_largest_nifti(label_candidates)
        lab_out = Path(str(out_prefix) + ".nii.gz")
        try:
            if nib.load(str(lab)).shape != ref_img.shape:
                resample_like_sitk(lab, out0, lab_out, is_label=True)
            else:
                data = nib.load(str(lab)).get_fdata()
                data = np.rint(data).astype(np.int16)
                nib.Nifti1Image(data, ref_img.affine, ref_img.header).to_filename(str(lab_out))
        except Exception:
            resample_like_sitk(lab, out0, lab_out, is_label=True)
        label_path = lab_out

    return out_paths, label_path
