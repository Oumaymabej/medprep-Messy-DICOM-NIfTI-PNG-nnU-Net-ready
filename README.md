
# medprep

Messy **DICOM/NIfTI/PNG → nnU-Net-ready** converter.

- Picks up DICOM series from chaotic trees (uses `dcm2niix` under the hood)
- Accepts existing `.nii/.nii.gz` directly
- Stacks PNG slices into a 3D volume (spacing defaults to 1,1,1)
- Aligns multiple sequences to the reference and writes **nnU-Net v2** file names:
  - `imagesTr/caseid_0000.nii.gz`, `imagesTr/caseid_0001.nii.gz`, ...
  - `labelsTr/caseid.nii.gz` (if a label is available)
- Writes `dataset.json` and `processing_manifest.csv`
!!!! medprep treats one folder = one case
if your data is composed of volume-*.nii files, you need to stage each volume-*.nii into its own folder and  Labels need to be mirrored by case id
## Install

```bash
pip install nibabel pydicom imageio SimpleITK dicom2nifti tqdm pandas
# Install dcm2niix (Linux):
# sudo apt-get install -y dcm2niix
```

## Usage

```bash
python -m medprep.cli --in /path/raw_inputs \
                      --out /path/Dataset001_Liver \
                      --dataset-name Dataset001_Liver \
                      --modality CT \
                      --train \
                      --overwrite
```
- For separate labels mirrored by case names: `--labels /path/labels_root`
- For test set: use `--test` (no labels).

## Notes

- `dcm2niix` is preferred for DICOM. If not installed, the tool will error — install it.
- PNG inputs lose real-world spacing — set to 1,1,1 by design.
- No PHI like manufacturer is logged into the manifest.
