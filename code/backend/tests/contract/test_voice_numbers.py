"""How the agents in a call are told to read the numbers that a caller says (feature 705)."""

from tests.contract.test_voice_endpoint import DEFAULT_AND_OWN_TEXTS, first_agent_step
from tests.contract.test_voice_endpoint import endpoint as endpoint
from tests.integration.test_conversation import reviewed_runtime_options as reviewed_runtime_options
from tests.unit.test_admission import admission_case as admission_case
from tests.unit.test_admission import authority_store as authority_store
from tests.unit.test_admission import live_case as live_case
from tests.unit.test_admission import signed_test_permit as signed_test_permit
from tests.unit.test_conversation import text_execution_case as text_execution_case


@DEFAULT_AND_OWN_TEXTS
def test_agents_in_a_call_read_a_number_that_is_said_twice_as_one(endpoint):
    assert (
        'A number said in full and then digit by digit is one number: "fifty, five zero" is 50, '
        "not 550. If the two don't match, first ask once which is meant; after a correction, only "
        "the corrected number counts."
    ) in first_agent_step(endpoint)
