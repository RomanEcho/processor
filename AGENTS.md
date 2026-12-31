# Processor Development Guidelines

## Language and Tools

- Python 3.12+
- asdf for Roman data format
- astropy for WCS, photometry, coordinates
- photutils for source detection
- numpy, scipy for numerical work
- pytest for testing

## Architecture

- Runs as a Docker container
- Picks jobs from PostgreSQL queue
- Reads ASDF files from local spool
- Writes results to PostgreSQL
- Writes previews to S3 via boto3

## Code Style

- Format with black (line length 88)
- Type hints on all public functions
- Lint with ruff

## Testing

- Use small synthetic ASDF test files
- Never depend on live MAST data in tests
- Verify photometry against known sources

## Commits

- English commit messages
- No Co-Authored-By trailers
- Work on feature branches, PR to main
