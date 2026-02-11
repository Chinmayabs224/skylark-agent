import asyncio
import os
from dotenv import load_dotenv
from monday_client import MondayClient

load_dotenv()

async def list_boards():
    client = MondayClient()
    if not client.is_configured():
        print("Monday.com client not configured. Check .env file.")
        return

    print("Fetching boards...")
    # Basic query to list boards
    query = """
    query {
        boards(limit: 50) {
            id
            name
        }
    }
    """
    try:
        data = await client._execute_query(query)
        boards = data.get("boards", [])
        print(f"Found {len(boards)} boards:")
        for board in boards:
            print(f"ID: {board['id']} | Name: {board['name']}")
    except Exception as e:
        print(f"Error fetching boards: {e}")

if __name__ == "__main__":
    asyncio.run(list_boards())
