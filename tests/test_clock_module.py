from unittest.mock import AsyncMock

import pytest

from app.modules.clock_module import ClockModule


@pytest.mark.asyncio
async def test_run_once_updates_last_name():
    mock_client = AsyncMock()
    module = ClockModule(
        client=mock_client,
        account_id="acc-1",
        config={"target": "last_name", "timezone": "UTC", "format": "%H:%M", "base_last_name": "Ali"},
    )

    await module.run_once()

    assert mock_client.await_count == 1
    call_args = mock_client.call_args[0][0]
    assert call_args.last_name.startswith("Ali ")


@pytest.mark.asyncio
async def test_run_once_falls_back_to_utc_on_bad_timezone():
    mock_client = AsyncMock()
    module = ClockModule(
        client=mock_client,
        account_id="acc-1",
        config={"target": "bio", "timezone": "Not/AZone", "base_bio": "hi"},
    )

    await module.run_once()  # should not raise

    call_args = mock_client.call_args[0][0]
    assert call_args.about.startswith("hi")


@pytest.mark.asyncio
async def test_on_disable_restores_base_last_name():
    mock_client = AsyncMock()
    module = ClockModule(
        client=mock_client,
        account_id="acc-1",
        config={"target": "last_name", "base_last_name": "Original"},
    )

    await module.on_disable()

    call_args = mock_client.call_args[0][0]
    assert call_args.last_name == "Original"
