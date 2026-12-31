# RomanEcho Processor

Scientific image processing and photometry for Roman WFI observations.

## Overview

The Processor reads calibrated Roman WFI data products (ASDF format), applies data quality masks, detects astronomical sources, and performs photometric measurements.

## Features

- ASDF file reading and WCS extraction
- Data quality flag handling
- Source detection and deblending
- Aperture and PSF photometry
- Measurement uncertainties
- Preview image generation

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT
