from processor.config import Config


def test_defaults():
    cfg = Config()
    assert cfg.db_host == "localhost"
    assert cfg.fwhm == 3.0
    assert cfg.detection_sigma == 5.0
    assert "postgresql+psycopg" in cfg.db_url


def test_from_env(monkeypatch):
    monkeypatch.setenv("FWHM", "2.5")
    monkeypatch.setenv("DETECTION_SIGMA", "3.0")
    monkeypatch.setenv("S3_BUCKET", "test-bucket")
    cfg = Config()
    assert cfg.fwhm == 2.5
    assert cfg.detection_sigma == 3.0
    assert cfg.s3_bucket == "test-bucket"
