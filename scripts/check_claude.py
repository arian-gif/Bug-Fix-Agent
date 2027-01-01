"""Check that we can reach Claude, first through LiteLLM and then through the Agents SDK.

Each run makes about three small, billed requests.
"""

import asyncio
import os
import random
import sys

import litellm
from agents import Agent, ModelSettings, Runner, function_tool, set_tracing_disabled
from agents.extensions.models.litellm_model import LitellmModel

MODEL = "anthropic/claude-haiku-5-5"
SETTINGS = (
    "ANTHROPIC_FEDERATION_RULE_ID",
    "ANTHROPIC_ORGANIZATION_ID",
    "ANTHROPIC_SERVICE_ACCOUNT_ID",
    "ANTHROPIC_FEDERATION_WORKSPACE_ID",
    "ANTHROPIC_IDENTITY_TOKEN",
)


def check_litellm() -> None:
    response = litellm.completion(
        model=MODEL,
        messages=[{"role": "user", "content": "Reply with the word ready."}],
        max_tokens=1024,
        timeout=60,
    )
    print(f"1. LiteLLM reached Claude: {response.choices[0].message.content!r}")
    print(f"   Cost: ${litellm.completion_cost(response):.6f}")


async def check_agent() -> None:
    """Claude cannot guess the number, so a right answer proves the tool was used."""
    number = random.randint(100_000, 999_999)

    @function_tool
    def get_number() -> int:
        """Return the number the user is asking about."""
        return number

    agent = Agent(
        name="Connection check",
        instructions="Use the tool, then reply with only the number.",
        model=LitellmModel(model=MODEL),
        model_settings=ModelSettings(max_tokens=1024, include_usage=True),
        tools=[get_number],
    )
    result = await Runner.run(agent, "What is the number?", max_turns=3)
    if str(number) not in str(result.final_output).replace(",", ""):
        sys.exit(f"The agent did not use its tool. It said: {result.final_output!r}")

    usage = result.context_wrapper.usage
    print("2. The agent called a tool and read its answer.")
    print(f"   Tokens: {usage.input_tokens} in, {usage.output_tokens} out")


def main() -> None:
    missing = [name for name in SETTINGS if not os.environ.get(name)]
    if missing:
        sys.exit(f"Missing settings: {', '.join(missing)}")
    set_tracing_disabled(True)  # tracing needs an OpenAI key, which we add later
    check_litellm()
    asyncio.run(check_agent())


if __name__ == "__main__":
    main()
