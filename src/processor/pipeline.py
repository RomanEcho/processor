"""Process a single Roman WFI observation: source extraction, photometry, preview."""

from __future__ import annotations

import hashlib
import json
import logging
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

import asdf
import boto3
import numpy as np
from astropy.stats import mad_std
from astropy.visualization import ZScaleInterval
from photutils.detection import DAOStarFinder
from PIL import Image

from processor.db import Job, Observation, ProcessingHistory, Source

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from processor.config import Config

log = logging.getLogger("processor.pipeline")


def process_observation(session: Session, config: Config, job: Job) -> int:
    """Process one observation end-to-end. Returns source count."""
    params = job.parameters or {}
    obs_id = params["obs_id"]
    file_path = Path(params["file_path"])

    obs = session.query(Observation).filter(Observation.obs_id == obs_id).first()
    if obs is None:
        raise ValueError(f"Observation {obs_id} not found")

    total_start = time.time()

    f = asdf.open(str(file_path), lazy_load=True)
    roman = f.tree["roman"]
    meta = roman.meta
    wcs = meta.wcs

    center = wcs(2048, 2048)
    corners = [wcs(0, 0), wcs(4087, 0), wcs(0, 4087), wcs(4087, 4087)]
    ras = [c[0] for c in corners]
    decs = [c[1] for c in corners]

    obs.filter = meta.instrument.optical_element
    obs.target_name = str(getattr(meta.program, "title", "FIELD"))
    obs.ra_center = float(center[0])
    obs.dec_center = float(center[1])
    obs.ra_min = float(min(ras))
    obs.ra_max = float(max(ras))
    obs.dec_min = float(min(decs))
    obs.dec_max = float(max(decs))
    obs.cal_software_version = str(meta.calibration_software_version)

    data = np.array(roman.data)
    dq = np.array(roman.dq)

    mask = np.isnan(data) | (dq != 0)
    median_val = np.nanmedian(data)
    clean = np.where(mask, median_val, data)
    bkg_sigma = mad_std(clean)

    finder = DAOStarFinder(
        fwhm=config.fwhm, threshold=config.detection_sigma * bkg_sigma
    )
    table = finder(clean - median_val)

    source_count = 0
    if table is not None:
        xcol = next(
            c
            for c in table.colnames
            if "x_centroid" in c or "xcentroid" in c or c == "x_0"
        )
        ycol = next(
            c
            for c in table.colnames
            if "y_centroid" in c or "ycentroid" in c or c == "y_0"
        )
        rcol = next((c for c in table.colnames if "roundness1" in c), "roundness")

        for row in table:
            ra, dec = wcs(float(row[xcol]), float(row[ycol]))
            flux = float(row["flux"])
            mag = -2.5 * np.log10(abs(flux)) + 25.0 if flux > 0 else None

            src = Source(
                observation_id=obs.id,
                x_pixel=float(row[xcol]),
                y_pixel=float(row[ycol]),
                ra=float(ra),
                dec_=float(dec),
                flux=flux,
                peak=float(row["peak"]),
                fwhm=config.fwhm,
                sharpness=float(row["sharpness"]),
                roundness=float(row[rcol]) if rcol in table.colnames else 0.0,
                mag=mag,
            )
            session.add(src)
            source_count += 1

    _generate_and_upload_preview(data, dq, obs_id, config)

    with open(file_path, "rb") as fh:
        input_hash = hashlib.sha256(fh.read(1024 * 1024)).hexdigest()[:16]
    total_time = time.time() - total_start

    history = ProcessingHistory(
        observation_id=obs.id,
        step="full_pipeline",
        software_version="0.1.0",
        parameters=json.loads(
            json.dumps(
                {
                    "fwhm": config.fwhm,
                    "threshold_sigma": config.detection_sigma,
                    "sources_found": source_count,
                }
            )
        ),
        input_hash=input_hash,
        duration_seconds=total_time,
    )
    session.add(history)

    obs.status = "processed"
    obs.process_date = datetime.now(UTC)
    session.commit()
    f.close()

    import shutil

    obs_dir = file_path.parent
    shutil.rmtree(obs_dir, ignore_errors=True)
    log.info("Cleaned spool dir %s", obs_dir)

    log.info(
        "Processed %s: %d sources in %.1fs",
        obs_id,
        source_count,
        total_time,
    )
    return source_count


def _generate_and_upload_preview(
    data: np.ndarray, dq: np.ndarray, obs_id: str, config: Config
) -> None:
    display = data.copy()
    display[dq != 0] = np.nan

    interval = ZScaleInterval()
    vmin, vmax = interval.get_limits(display[~np.isnan(display)])
    normed = np.clip((display - vmin) / (vmax - vmin), 0, 1)
    normed = np.where(np.isnan(normed), 0, normed)

    img_data = (normed * 255).astype(np.uint8)
    img = Image.fromarray(img_data, mode="L")
    img = img.transpose(Image.FLIP_TOP_BOTTOM)

    thumb = img.resize((512, 512), Image.LANCZOS)

    s3 = boto3.client(
        "s3",
        endpoint_url=config.s3_endpoint,
        aws_access_key_id=config.s3_access_key,
        aws_secret_access_key=config.s3_secret_key,
        region_name="eu-central",
    )

    import io

    for suffix, image in [("", img), ("_thumb", thumb)]:
        buf = io.BytesIO()
        image.save(buf, format="PNG", optimize=True)
        buf.seek(0)
        key = f"observations/previews/{obs_id}{suffix}.png"
        s3.upload_fileobj(buf, config.s3_bucket, key)
        log.info("Uploaded %s", key)
