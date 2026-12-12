
import asyncio
import json
import os
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


MCP_URL = os.getenv("MCP_URL", "http://127.0.0.1:8000/mcp")
MCP_TOKEN = os.getenv("MCP_INTEGRATION_TOKEN")

if not MCP_TOKEN:
    sys.exit("Error: Set MCP_INTEGRATION_TOKEN before running this script.")


def print_result(label, result):
    print(f"\n{'=' * 60}")
    print(label)
    print("=" * 60)

    if result.isError:
        print("TOOL ERROR:")
    else:
        print("SUCCESS:")

    if result.structuredContent:
        print(json.dumps(result.structuredContent, indent=2))
    else:
        for item in result.content:
            if hasattr(item, "text"):
                print(item.text)
            else:
                print(item)


async def main():
    headers = {
        "Authorization": f"Bearer {MCP_TOKEN}"
    }

    print(f"Connecting to: {MCP_URL}")

    async with streamablehttp_client(
        MCP_URL,
        headers=headers,
    ) as (read_stream, write_stream, get_session_id):

        async with ClientSession(read_stream, write_stream) as session:
            # Initialize MCP session
            await session.initialize()
            print("\nConnected successfully.")

            # 1. Discover available tools
            tools_response = await session.list_tools()

            print("\nAvailable MCP tools:")
            for tool in tools_response.tools:
                print(f"- {tool.name}: {tool.description}")

            expected_tools = {
                "propose_transfer",
                "get_transfer_status",
                "list_pending_transfers",
            }

            available_tools = {tool.name for tool in tools_response.tools}
            missing = expected_tools - available_tools

            if missing:
                raise RuntimeError(f"Missing MCP tools: {missing}")

            # 2. Create a simulated transfer proposal
            print("\nCreating a test transfer proposal...")

            proposal = await session.call_tool(
                "propose_transfer",
                arguments={
                    "beneficiary": "Jane Doe",
                    "account_reference": "TEST-12345678",
                    "amount": 25000.00,
                    "currency": "EUR",
                    "reference": "Local MCP integration test",
                },
            )

            print_result("PROPOSE TRANSFER", proposal)

            if proposal.isError:
                raise RuntimeError("Transfer proposal failed.")

            # Extract the proposal ID
            data = proposal.structuredContent or {}

            if not data.get("id"):
                for item in proposal.content:
                    if hasattr(item, "text"):
                        try:
                            data = json.loads(item.text)
                            break
                        except json.JSONDecodeError:
                            pass

            transfer_id = data.get("id")

            if not transfer_id:
                raise RuntimeError(
                    "Proposal succeeded, but no transfer ID was returned."
                )

            # 3. Retrieve the transfer status
            status = await session.call_tool(
                "get_transfer_status",
                arguments={"transfer_id": transfer_id},
            )

            print_result("TRANSFER STATUS", status)

            # 4. List pending transfers
            pending = await session.call_tool(
                "list_pending_transfers",
                arguments={},
            )

            print_result("PENDING TRANSFERS", pending)

            print("\n" + "=" * 60)
            print("ALL MCP TESTS COMPLETED")
            print(f"Created proposal ID: {transfer_id}")
            print("Expected status: pending")
            print("No real money has moved.")
            print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
