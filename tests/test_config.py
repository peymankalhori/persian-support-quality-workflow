
import pytest

from src.core.config import (
    Settings,
    validate_settings,
)


def create_test_settings(**overrides):
    values = {
        "openrouter_api_key": "",
        "openrouter_base_url": "https://openrouter.ai/api/v1",
        "openrouter_model": "",
        "database_path": "data/test.db",
        "quality_threshold": 80,
        "max_revisions": 2,
        "request_timeout": 30,
    }

    values.update(overrides)

    return Settings(**values)


def test_valid_settings():
    settings = create_test_settings()

    validate_settings(settings)


@pytest.mark.parametrize(
    "threshold",
    [-1, 101],
)
def test_invalid_quality_threshold(threshold):
    settings = create_test_settings(
        quality_threshold=threshold
    )

    with pytest.raises(ValueError):
        validate_settings(settings)


def test_negative_max_revisions():
    settings = create_test_settings(
        max_revisions=-1
    )

    with pytest.raises(ValueError):
        validate_settings(settings)


def test_invalid_timeout():
    settings = create_test_settings(
        request_timeout=0
    )

    with pytest.raises(ValueError):
        validate_settings(settings)


def test_http_base_url_is_rejected():
    settings = create_test_settings(
        openrouter_base_url="http://example.com"
    )

    with pytest.raises(ValueError):
        validate_settings(settings)


def test_empty_database_path():
    settings = create_test_settings(
        database_path=""
    )

    with pytest.raises(ValueError):
        validate_settings(settings)
