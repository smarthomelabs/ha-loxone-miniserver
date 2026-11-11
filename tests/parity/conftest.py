"""The parity house on the fake Miniserver (``tests/parity/house.py``)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from tests.parity.house import parity_house, parity_states

if TYPE_CHECKING:
    from aioloxone.testing import FakeMiniserverConfig
    from tests.conftest import FakeConfigFactory


@pytest.fixture
def loxone_fake_config(loxone_fake_config_factory: FakeConfigFactory) -> FakeMiniserverConfig:
    """The fake serves the parity house with its mood list and scene list as text."""
    document = parity_house()
    return loxone_fake_config_factory(document, states=parity_states(document))
