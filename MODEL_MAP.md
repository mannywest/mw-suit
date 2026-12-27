# MW Tailleur suit models: which file is which (19 Nov 2026)

Status words: LIVE = shipped on the website. BASE = lapel-free jacket, the future foundation.
LATEST = newest of its kind. OLD = earlier step, safe to ignore. UNSURE = I could not confirm.

Checked with `python3 scripts/check_all.py FILE.glb [PREVIOUS.glb]` (neck holes from 6 angles, shirt poke-through, validator).
A low count is necessary, not sufficient. Close-up renders have not been compared yet.

## Newest base (27 Dec 2026)
**PEAK_plug_v1** (MW_Tailleur_suit_v4_PEAK_plug_v1.glb, scripts/lapel_peak.py, input stepL_backfaired): first plug-in peak lapel and collar (primitive Jacket_Lapel_Peak) on the clean base. Validator 0 errors. Neck hole pixels 82 (limit 50). Not yet seen by Manny. stepL remains the base without lapel.
- MW_Tailleur_suit_v4_PEAK_plug_v2.glb: Older. v1 reshaped to reference_peak_lapel.png (wider upper lapel, collar point further out, peak tip slightly lower, buttonhole). Script: scripts/lapel_peak.py on stepL. Still differs from photo: jacket fronts open below the lapels (base).
- MW_Tailleur_suit_v4_BASE_stepM_closedfront.glb: stepL with the front closed below the lapels (overlap flap) and the upper button moved up. Script: scripts/base_closefront.py.
- MW_Tailleur_suit_v4_PEAK_plug_v3.glb: Older, on stepM. Collar is its own part, material Jacket_Lapel_Peak_Collar, in jacket cloth; only Jacket_Lapel_Peak takes satin. The app (src/main.ts) must show the collar part with the peak lapel (not yet done).
- MW_Tailleur_suit_v4_PEAK_plug_v4.glb: Older. v3 with the satin taken up to the collar end, leaving a hairline slit at the notch as in the photo (on stepM).
- MW_Tailleur_suit_v4_BASE_stepN_onebutton.glb: stepM without the lower jacket button and its buttonhole. Script: scripts/base_onebutton.py.
- MW_Tailleur_suit_v4_PEAK_plug_v5.glb: Older peak lapel, on stepN. Inner edge overlaps the jacket edge near the neck (see-through 24 px, limit 50).
- MW_Tailleur_suit_v4_PEAK_plug_v7.glb: CURRENT peak lapel. The two lapels now cross and close down onto the button, smoother inner edge, sits above the front closure. Validator 0 errors, see-through 22 px. peak_plug.glb in the builder is built from this.
- MW_Tailleur_suit_v4_PEAK_plug_v6.glb: Older. Same shape as v5; only the collar weave (TEXCOORD_1) changed so checks run straighter (twisted 25% to 8%). Validator 0 errors, see-through 24 px. Check-pattern test only, not real fabric.
- configurator/public/models/peak_plug.glb: web copy of v6 without the modelled buttonhole (the builder draws its own). `?model=peak` loads it on branch base-new-neck; not merged, so not live. Old peak.glb kept.

**stepL_backfaired** (MW_Tailleur_suit_v4_BASE_stepL_backfaired.glb, scripts/base_backsmooth.py, input stepK): upper back and shoulder dents faired onto one smooth surface, crease along the old join closed, long stitching triangles on the back cut shorter (body 40,336 tris). Validator 0 errors.

**stepK_threads** (MW_Tailleur_suit_v4_BASE_stepK_threads.glb, scripts/base_threads.py, input stepJ): two loose threads in front of the chest removed, inside-out pieces beside and behind the sleeves turned outward, one missing side-wall triangle patched. Validator 0 errors.


stepJ (`..._BASE_stepJ_sides.glb`, script `scripts/base_turnsides.py` run on stepI): inside-out cloth down both sides (between back and sleeve) turned outward, no shape change. Not yet approved by Manny. A few thin red slivers remain there.

stepI (`..._BASE_stepI_redpatches.glb`, script `scripts/base_turnfaces.py` run on stepH): inward-facing pieces at hip pockets, underarms and lower sides turned outward (no shape change). Not yet approved by Manny. A jagged sliver remains low on each side behind the sleeve.

stepH (`..._BASE_stepH_frontlower.glb`, script `scripts/base_frontlower.py` run on stepG): lower front edges (y 1.03 to 1.21) rebuilt, loose scraps gone. Not yet approved by Manny. Small jog at the bottom by the button remains; neck holes 39.

stepG (`..._BASE_stepG_frontjoin.glb`, script `scripts/base_frontjoin.py` run on stepF): speckled line on the front join pressed flat. Not yet approved by Manny. Small barb near the button remains; neck holes 39.

stepF (`..._BASE_stepF_frontedge.glb`, script `scripts/base_frontedge.py`): smoother front edge on top of stepE. Not yet approved by Manny. A speckled line remains along the new join; neck holes 37.

`MW_Tailleur_suit_v4_BASE_stepE_newneck.glb`: neck and shoulders rebuilt by `scripts/base_newneck.py` from stepD. Neck holes 27, shirt poke 0, validator 0 errors.
Still open: a small dent each side, a crease lower on the back, ragged front edge, double-sided material. Seam points: `MW_seam_points.json`.

## 1. What the website uses now (configurator/public/models, matched by triangle counts)

| Website file | Built from | Neck holes | Shirt poke | Note |
|---|---|---|---|---|
| notch.glb | MW_Tailleur_suit_v4_blender_collarfix4_notch_only.glb | 1067 | 424 mm2 | Whole-jacket route. High-angle neck gap. Worst of the three. |
| peak.glb  | MW_Tailleur_suit_v4_blender_collarfix4_peak_step2d_shoulders.glb | 27 | 0 | Whole-jacket route. Best of the three. |
| shawl.glb | MW_Tailleur_suit_v4_SHAWL_step1.glb | 62 | 1.5 mm2 | Modified copy of the base body plus shawl lapel. |

None of the three website models uses the BASE files.

## 2. Lapel-free base (the plan in LAPEL_BASE_PLAN.md)

| File | Status | Neck holes | Shirt poke |
|---|---|---|---|
| MW_Tailleur_suit_v4_BASE_stepD_shardfree.glb | BASE, LATEST (jacket body only differs from stepC: 259 fewer triangles, probably stray shards removed; not confirmed) | 142 | 276 mm2 |
| MW_Tailleur_suit_v4_BASE_stepC_neck.glb | OLD (stepD supersedes it) | 142 | 276 mm2 |
| MW_Tailleur_suit_v4_BASE_stepB_cleanrim.glb | OLD | not run | not run |
| MW_Tailleur_suit_v4_BASE_stepA_neckrim.glb | OLD | 857 | 132 mm2 |

Base is not finished: open flaws are in HANDOFF_2026-11-15.md (neck side gaps, back-centre slit, notches, shoulder corners, lapel seam points).

## 3. Whole-jacket files (lapel built in)

| File | Status |
|---|---|
| ..._collarfix4_notch_only.glb | LIVE notch |
| ..._collarfix4_peak_step2d_shoulders.glb | LIVE peak, LATEST peak |
| MW_Tailleur_suit_v4_SHAWL_step1.glb | LIVE shawl, LATEST shawl |
| ..._collarfix4_peak_step2b.glb | OLD (1165 holes) |
| ..._collarfix4_peak_step2.glb, _peak_step2c_onepiece.glb, _peak_step2c_onepiece_v2.glb, _peak_only.glb | OLD, UNSURE (steps between or beside 2b and 2d; not checked) |
| ..._collarfix4.glb, ..._collarfix2.glb | OLD, UNSURE (earlier collar repairs) |
| MW_Tailleur_suit_repaired_v2.glb | OLD, UNSURE (earliest repair) |

## 4. Where things are going

Build one clean base, then plug notch, peak and shawl onto it. Today only the base exists (unfinished) and the shawl is a partial start.
