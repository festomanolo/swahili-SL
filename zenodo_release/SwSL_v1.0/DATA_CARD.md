# Data card: SwSL landmark dataset v1.0

## Summary
Pose and hand landmark sequences for 837 clips of seven isolated Swahili Sign Language
(SwSL) gestures performed by two signers. The dataset supports isolated-sign
recognition research and comes with a fixed benchmark partition and protocol.

## Collection
- **Signers.** Two university students, aged 21 and 22, each with more than four years of
  SwSL experience. Pseudonymized as S1 and S2.
- **Vocabulary.** nenda (go), njema (good), mama (mother), hedhi (menstruation), kula (eat),
  baba (father), habari (hi).
- **Design.** 60 repetitions per gesture per signer (840 planned). Three files could not be
  read and were excluded, leaving 837.
- **Recording.** Smartphone rear cameras, one device per signer, indoors against a plain
  wall, about 1.2–1.5 m from the signer. One session per signer. 835 clips at 30 fps and
  2 at 60 fps; resolutions 1024×680 (588 clips) and 1920×1080 (249 clips).
- **Validation.** Reciprocal cross-signer validation: each signer checked the other's
  recordings, and rejected takes were re-recorded.

## Processing
- MediaPipe Holistic 0.10.21, model complexity 1, detection and tracking confidence 0.5,
  landmark smoothing on.
- Per frame: 33 pose landmarks (x, y, z, visibility), 21 left-hand and 21 right-hand
  landmarks (x, y, z), giving 258 values. Missing hands are zeros. The face mesh was
  extracted but is **not** released.
- The `.npz` file holds the 60-frame standardized version (zero padding or truncation).
  The per-clip `.npy` files keep the original length.

## Consent and privacy
Both signers took part voluntarily and consented to the use of their recordings for
research and to the open release of the derived landmark data. Raw video is not released
because it shows the signers' faces. Names are replaced by S1 and S2. Landmark
trajectories of body and hands can still carry individual movement characteristics.
Users must not attempt to re-identify the signers.

## Intended use
Benchmarking isolated-sign recognition on a small vocabulary; studying data-efficient and
cross-signer methods for low-resource sign languages.

## Limitations
- Two signers, one session each: the signer-dependent split is not signer-independent, and
  the two-fold LOSO result (mean 55.80%) is a measurement of the gap, not a general
  estimate of signer-independent accuracy.
- Seven isolated glosses: no continuous signing, no sentence structure.
- No non-manual (face) channel, so grammatical non-manual marking is not represented.
- Not evaluated for real-time use.

## Maintenance
Version 1.0. Corrections are released as new Zenodo versions under the same concept DOI.
